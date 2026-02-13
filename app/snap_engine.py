"""
Advanced CAD-like object snapping engine.
Supports 10 snap types with distinct visual indicators and extension tracking.
"""
from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Optional, List, Tuple, Set
import math

from PySide6.QtCore import QPointF, QRectF, QLineF
from PySide6.QtWidgets import (QGraphicsLineItem, QGraphicsRectItem,
                               QGraphicsEllipseItem, QGraphicsPathItem,
                               QGraphicsItem, QGraphicsItemGroup)
from PySide6.QtGui import QPen, QColor, QPainterPath, QPolygonF
from app.shape_utils import ShapeUtils
from app.models import Shape


class SnapType(Enum):
    ENDPOINT = auto()
    MIDPOINT = auto()
    CENTER = auto()
    INTERSECTION = auto()
    PERPENDICULAR = auto()
    NEAREST = auto()
    TANGENT = auto()
    QUADRANT = auto()
    GRID = auto()
    EXTENSION = auto()


# Short labels for UI display
SNAP_LABELS = {
    SnapType.ENDPOINT: "Endpoint",
    SnapType.MIDPOINT: "Midpoint",
    SnapType.CENTER: "Center",
    SnapType.INTERSECTION: "Intersection",
    SnapType.PERPENDICULAR: "Perpendicular",
    SnapType.NEAREST: "Nearest",
    SnapType.TANGENT: "Tangent",
    SnapType.QUADRANT: "Quadrant",
    SnapType.GRID: "Grid",
    SnapType.EXTENSION: "Extension",
}

# Short abbreviations for snap indicator tooltips
SNAP_ABBREVS = {
    SnapType.ENDPOINT: "END",
    SnapType.MIDPOINT: "MID",
    SnapType.CENTER: "CEN",
    SnapType.INTERSECTION: "INT",
    SnapType.PERPENDICULAR: "PER",
    SnapType.NEAREST: "NEA",
    SnapType.TANGENT: "TAN",
    SnapType.QUADRANT: "QUA",
    SnapType.GRID: "GRD",
    SnapType.EXTENSION: "EXT",
}


@dataclass
class SnapResult:
    point: QPointF
    snap_type: SnapType
    distance: float
    # Extension tracking: if snap_type is EXTENSION, this holds the source endpoint
    extension_source: Optional[QPointF] = None


class SnapEngine:
    """
    Finds the best snap point near a given position based on enabled snap types.
    Uses Euclidean distance for accurate proximity detection.
    """
    def __init__(self):
        # All snaps enabled by default
        self.enabled_snaps: Set[SnapType] = set(SnapType)
        self.snap_threshold_px: int = 20  # user-configurable threshold in pixels

    def is_enabled(self, snap_type: SnapType) -> bool:
        return snap_type in self.enabled_snaps

    def toggle(self, snap_type: SnapType, enabled: bool):
        if enabled:
            self.enabled_snaps.add(snap_type)
        else:
            self.enabled_snaps.discard(snap_type)

    def set_all(self, enabled: bool):
        if enabled:
            self.enabled_snaps = set(SnapType)
        else:
            self.enabled_snaps.clear()

    def find_snap(self, pos: QPointF, scene, transform_m11: float,
                  temp_item=None, grid_size: float = 20,
                  start_point: Optional[QPointF] = None,
                  project_shapes: Optional[List[Shape]] = None) -> Optional[SnapResult]:
        """
        Find the best snap point near `pos`.
        """
        if not self.enabled_snaps:
            return None

        threshold = self.snap_threshold_px / max(transform_m11, 0.001)
        candidates: List[SnapResult] = []

        # Collect geometry from project shapes using ShapeUtils
        lines = []       # list of (QPointF, QPointF)
        rects = []        # list of QRectF
        circles = []      # list of (center: QPointF, rx: float, ry: float, is_circle: bool)
        path_segments = [] # list of (QPointF, QPointF) line segments from paths
        arc_infos = []     # list of (center, radius, start_angle_deg, span_angle_deg)

        if project_shapes:
            for shape in project_shapes:
                geoms = ShapeUtils.get_decomposed_geometry(shape)
                for g in geoms:
                    if g['type'] == 'line':
                        lines.append((g['p1'], g['p2']))
                    elif g['type'] == 'circle':
                        circles.append((g['center'], g['radius'], g['radius'], True))
                    elif g['type'] == 'arc':
                        circles.append((g['center'], g['radius'], g['radius'], True))
                        arc_infos.append((g['center'], g['radius'], g['start_angle'], g['span_angle']))
                    elif g['type'] == 'rect':
                        rects.append(g['rect'])
                    elif g['type'] == 'ellipse':
                        circles.append((g['center'], g['rx'], g['ry'], False))
                    elif g['type'] == 'path_segment':
                        path_segments.append((g['p1'], g['p2']))


        # Also still check scene for temporary/preview items if needed
        for item in scene.items():
            if item is temp_item:
                if isinstance(item, QGraphicsLineItem):
                    lines.append((item.line().p1(), item.line().p2()))
                elif isinstance(item, QGraphicsRectItem):
                    r = item.rect()
                    lines.append((r.topLeft(), r.topRight()))
                    lines.append((r.topRight(), r.bottomRight()))
                    lines.append((r.bottomRight(), r.bottomLeft()))
                    lines.append((r.bottomLeft(), r.topLeft()))
                    rects.append(r)
                elif isinstance(item, QGraphicsEllipseItem):
                    r = item.rect()
                    c = r.center()
                    rx = r.width() / 2
                    ry = r.height() / 2
                    circles.append((c, rx, ry, r.width() == r.height()))
                elif isinstance(item, QGraphicsPathItem):
                    path = item.path()
                    prev = None
                    for i in range(path.elementCount()):
                        el = path.elementAt(i)
                        p = QPointF(el.x, el.y)
                        if prev is not None:
                            path_segments.append((prev, p))
                        prev = p
                continue
            
            if isinstance(item, QGraphicsLineItem) and not item.data(0):
                 lines.append((item.line().p1(), item.line().p2()))


        # --- Endpoint ---
        if self.is_enabled(SnapType.ENDPOINT):
            for p1, p2 in lines:
                self._add_candidate(candidates, p1, pos, threshold, SnapType.ENDPOINT)
                self._add_candidate(candidates, p2, pos, threshold, SnapType.ENDPOINT)
            for r in rects:
                for p in [r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()]:
                    self._add_candidate(candidates, p, pos, threshold, SnapType.ENDPOINT)
            for p1, p2 in path_segments:
                self._add_candidate(candidates, p1, pos, threshold, SnapType.ENDPOINT)
                self._add_candidate(candidates, p2, pos, threshold, SnapType.ENDPOINT)

        # --- Arc Endpoints ---
        if self.is_enabled(SnapType.ENDPOINT):
            for center, radius, start_angle, span_angle in arc_infos:
                # Start point of arc
                sa_rad = math.radians(start_angle)
                ea_rad = math.radians(start_angle + span_angle)
                arc_start = QPointF(center.x() + radius * math.cos(sa_rad),
                                    center.y() - radius * math.sin(sa_rad))
                arc_end = QPointF(center.x() + radius * math.cos(ea_rad),
                                  center.y() - radius * math.sin(ea_rad))
                self._add_candidate(candidates, arc_start, pos, threshold, SnapType.ENDPOINT)
                self._add_candidate(candidates, arc_end, pos, threshold, SnapType.ENDPOINT)

        # --- Midpoint ---
        if self.is_enabled(SnapType.MIDPOINT):
            for p1, p2 in lines:
                mid = (p1 + p2) / 2
                self._add_candidate(candidates, mid, pos, threshold, SnapType.MIDPOINT)
            for r in rects:
                edges = [
                    (r.topLeft(), r.topRight()),
                    (r.topRight(), r.bottomRight()),
                    (r.bottomRight(), r.bottomLeft()),
                    (r.bottomLeft(), r.topLeft()),
                ]
                for ep1, ep2 in edges:
                    mid = (ep1 + ep2) / 2
                    self._add_candidate(candidates, mid, pos, threshold, SnapType.MIDPOINT)
            for p1, p2 in path_segments:
                mid = (p1 + p2) / 2
                self._add_candidate(candidates, mid, pos, threshold, SnapType.MIDPOINT)

        # --- Center ---
        if self.is_enabled(SnapType.CENTER):
            for c, rx, ry, _ in circles:
                self._add_candidate(candidates, c, pos, threshold, SnapType.CENTER)
            for r in rects:
                self._add_candidate(candidates, r.center(), pos, threshold, SnapType.CENTER)

        # --- Quadrant (0°, 90°, 180°, 270° on circles/ellipses) ---
        if self.is_enabled(SnapType.QUADRANT):
            for c, rx, ry, _ in circles:
                quads = [
                    QPointF(c.x() + rx, c.y()),        # 0°   (right)
                    QPointF(c.x(), c.y() - ry),         # 90°  (top)
                    QPointF(c.x() - rx, c.y()),          # 180° (left)
                    QPointF(c.x(), c.y() + ry),          # 270° (bottom)
                ]
                for qp in quads:
                    self._add_candidate(candidates, qp, pos, threshold, SnapType.QUADRANT)

        # --- Intersection (line-line) ---
        if self.is_enabled(SnapType.INTERSECTION):
            all_segs = lines + path_segments
            for r in rects:
                edges = [
                    (r.topLeft(), r.topRight()),
                    (r.topRight(), r.bottomRight()),
                    (r.bottomRight(), r.bottomLeft()),
                    (r.bottomLeft(), r.topLeft()),
                ]
                all_segs.extend(edges)
            
            for i in range(len(all_segs)):
                for j in range(i + 1, len(all_segs)):
                    ip = self._line_line_intersection(
                        all_segs[i][0], all_segs[i][1],
                        all_segs[j][0], all_segs[j][1]
                    )
                    if ip is not None:
                        self._add_candidate(candidates, ip, pos, threshold, SnapType.INTERSECTION)

            # Line-circle intersections
            for seg_p1, seg_p2 in lines + path_segments:
                for c, rx, ry, is_circle in circles:
                    if is_circle and rx > 0:
                        pts = self._line_circle_intersections(seg_p1, seg_p2, c, rx)
                        for ip in pts:
                            self._add_candidate(candidates, ip, pos, threshold, SnapType.INTERSECTION)

            # Circle-circle intersections
            for i in range(len(circles)):
                for j in range(i + 1, len(circles)):
                    c1, r1x, r1y, is_c1 = circles[i]
                    c2, r2x, r2y, is_c2 = circles[j]
                    if is_c1 and is_c2 and r1x > 0 and r2x > 0:
                        pts = self._circle_circle_intersections(c1, r1x, c2, r2x)
                        for ip in pts:
                            self._add_candidate(candidates, ip, pos, threshold, SnapType.INTERSECTION)

        # --- Extension (virtual extension of line segments beyond endpoints) ---
        if self.is_enabled(SnapType.EXTENSION):
            ext_threshold = threshold * 3  # larger capture zone for extensions
            for p1, p2 in lines + path_segments:
                ext_pts = self._extension_point(pos, p1, p2, ext_threshold)
                for ext_p, source_p in ext_pts:
                    d = _euclidean(ext_p, pos)
                    if d <= threshold:
                        candidates.append(SnapResult(ext_p, SnapType.EXTENSION, d, extension_source=source_p))

        # --- Perpendicular (from start_point to lines/edges) ---
        if self.is_enabled(SnapType.PERPENDICULAR) and start_point is not None:
            all_segs = lines + path_segments
            for r in rects:
                edges = [
                    (r.topLeft(), r.topRight()),
                    (r.topRight(), r.bottomRight()),
                    (r.bottomRight(), r.bottomLeft()),
                    (r.bottomLeft(), r.topLeft()),
                ]
                all_segs.extend(edges)

            for seg_p1, seg_p2 in all_segs:
                foot = self._perpendicular_foot(start_point, seg_p1, seg_p2)
                if foot is not None:
                    self._add_candidate(candidates, foot, pos, threshold, SnapType.PERPENDICULAR)

        # --- Tangent (from start_point to circles) ---
        if self.is_enabled(SnapType.TANGENT):
            for c, rx, ry, is_circle in circles:
                if is_circle and rx > 0:
                    if start_point is not None:
                        tps = self._tangent_points(start_point, c, rx)
                        for tp in tps:
                            self._add_candidate(candidates, tp, pos, threshold, SnapType.TANGENT)
                    else:
                        # Deferred Tangent Hint: Snap to nearest point on circle but label as TANGENT
                        np = self._nearest_on_circle(pos, c, rx)
                        self._add_candidate(candidates, np, pos, threshold, SnapType.TANGENT)

        # --- Nearest (closest point on any edge/curve) ---
        if self.is_enabled(SnapType.NEAREST):
            all_segs = lines + path_segments
            for r in rects:
                edges = [
                    (r.topLeft(), r.topRight()),
                    (r.topRight(), r.bottomRight()),
                    (r.bottomRight(), r.bottomLeft()),
                    (r.bottomLeft(), r.topLeft()),
                ]
                all_segs.extend(edges)

            for seg_p1, seg_p2 in all_segs:
                np = self._nearest_on_segment(pos, seg_p1, seg_p2)
                self._add_candidate(candidates, np, pos, threshold, SnapType.NEAREST)

            for c, rx, ry, is_circle in circles:
                if is_circle and rx > 0:
                    np = self._nearest_on_circle(pos, c, rx)
                    self._add_candidate(candidates, np, pos, threshold, SnapType.NEAREST)
                elif not is_circle and rx > 0 and ry > 0:
                    # Nearest on ellipse via angular projection
                    np = self._nearest_on_ellipse(pos, c, rx, ry)
                    self._add_candidate(candidates, np, pos, threshold, SnapType.NEAREST)

        # --- Grid ---
        if self.is_enabled(SnapType.GRID) and grid_size > 0:
            gx = round(pos.x() / grid_size) * grid_size
            gy = round(pos.y() / grid_size) * grid_size
            gp = QPointF(gx, gy)
            self._add_candidate(candidates, gp, pos, threshold, SnapType.GRID)

        # Pick the best candidate (smallest distance, with priority ordering for ties)
        if not candidates:
            return None

        # Priority: exact geometry snaps > computed snaps > grid
        priority = {
            SnapType.ENDPOINT: 0,
            SnapType.MIDPOINT: 1,
            SnapType.CENTER: 2,
            SnapType.INTERSECTION: 3,
            SnapType.QUADRANT: 4,
            SnapType.PERPENDICULAR: 5,
            SnapType.TANGENT: 6,
            SnapType.EXTENSION: 7,
            SnapType.NEAREST: 8,
            SnapType.GRID: 9,
        }

        # Sort: first by primary/secondary group, then by distance
        candidates.sort(key=lambda c: (1 if priority.get(c.snap_type, 99) >= 8 else 0, c.distance))
        return candidates[0]

    # -----------------------------------------------------------------------
    # Helpers
    # -----------------------------------------------------------------------

    @staticmethod
    def _add_candidate(candidates, point, cursor, threshold, snap_type):
        d = _euclidean(point, cursor)
        if d <= threshold:
            candidates.append(SnapResult(point, snap_type, d))

    @staticmethod
    def _line_line_intersection(a1, a2, b1, b2):
        """Find intersection of two finite line segments. Returns QPointF or None."""
        d1x = a2.x() - a1.x()
        d1y = a2.y() - a1.y()
        d2x = b2.x() - b1.x()
        d2y = b2.y() - b1.y()

        denom = d1x * d2y - d1y * d2x
        if abs(denom) < 1e-10:
            return None

        t = ((b1.x() - a1.x()) * d2y - (b1.y() - a1.y()) * d2x) / denom
        u = ((b1.x() - a1.x()) * d1y - (b1.y() - a1.y()) * d1x) / denom

        if 0 <= t <= 1 and 0 <= u <= 1:
            ix = a1.x() + t * d1x
            iy = a1.y() + t * d1y
            return QPointF(ix, iy)
        return None

    @staticmethod
    def _line_circle_intersections(p1, p2, center, radius):
        """Intersection points of a line-segment and a circle."""
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        fx = p1.x() - center.x()
        fy = p1.y() - center.y()

        a = dx * dx + dy * dy
        b = 2 * (fx * dx + fy * dy)
        c = fx * fx + fy * fy - radius * radius

        discriminant = b * b - 4 * a * c
        if discriminant < 0 or a < 1e-10:
            return []

        results = []
        disc_sqrt = math.sqrt(discriminant)
        for sign in (-1, 1):
            t = (-b + sign * disc_sqrt) / (2 * a)
            if 0 <= t <= 1:
                ix = p1.x() + t * dx
                iy = p1.y() + t * dy
                results.append(QPointF(ix, iy))
        return results

    @staticmethod
    def _circle_circle_intersections(c1, r1, c2, r2):
        """Intersection points of two circles. Returns list of QPointF (0, 1, or 2)."""
        dx = c2.x() - c1.x()
        dy = c2.y() - c1.y()
        d = math.sqrt(dx * dx + dy * dy)
        
        if d < 1e-10:
            return []  # concentric
        if d > r1 + r2 + 1e-10:
            return []  # too far apart
        if d < abs(r1 - r2) - 1e-10:
            return []  # one inside the other
        
        a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
        h_sq = r1 * r1 - a * a
        if h_sq < 0:
            h_sq = 0
        h = math.sqrt(h_sq)
        
        # Point on line between centers at distance a from c1
        mx = c1.x() + a * dx / d
        my = c1.y() + a * dy / d
        
        if h < 1e-10:
            # Tangent (single intersection)
            return [QPointF(mx, my)]
        
        # Two intersection points
        ox = h * dy / d
        oy = h * dx / d
        return [
            QPointF(mx + ox, my - oy),
            QPointF(mx - ox, my + oy),
        ]

    @staticmethod
    def _extension_point(cursor, p1, p2, ext_threshold):
        """
        Find points on the virtual extension of segment p1-p2 beyond
        both endpoints that are closest to the cursor.
        Returns list of (extension_point, source_endpoint).
        """
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        seg_len_sq = dx * dx + dy * dy
        if seg_len_sq < 1e-10:
            return []
        
        results = []
        seg_len = math.sqrt(seg_len_sq)
        ux, uy = dx / seg_len, dy / seg_len  # unit direction from p1 to p2
        
        # Extension beyond p2
        # Project cursor onto the infinite line
        t = ((cursor.x() - p1.x()) * dx + (cursor.y() - p1.y()) * dy) / seg_len_sq
        if t > 1.0:
            # Cursor is beyond p2
            proj = QPointF(p1.x() + t * dx, p1.y() + t * dy)
            # Check perpendicular distance from cursor to the line
            perp_dist = abs((cursor.x() - p1.x()) * (-dy) + (cursor.y() - p1.y()) * dx) / seg_len
            if perp_dist <= ext_threshold:
                results.append((proj, p2))
        
        # Extension beyond p1
        if t < 0.0:
            proj = QPointF(p1.x() + t * dx, p1.y() + t * dy)
            perp_dist = abs((cursor.x() - p1.x()) * (-dy) + (cursor.y() - p1.y()) * dx) / seg_len
            if perp_dist <= ext_threshold:
                results.append((proj, p1))
        
        return results

    @staticmethod
    def _perpendicular_foot(point, seg_p1, seg_p2):
        """Perpendicular foot from point onto segment. Returns QPointF or None if off segment."""
        dx = seg_p2.x() - seg_p1.x()
        dy = seg_p2.y() - seg_p1.y()
        len_sq = dx * dx + dy * dy
        if len_sq < 1e-10:
            return None

        t = ((point.x() - seg_p1.x()) * dx + (point.y() - seg_p1.y()) * dy) / len_sq
        if t < 0 or t > 1:
            return None

        return QPointF(seg_p1.x() + t * dx, seg_p1.y() + t * dy)

    @staticmethod
    def _nearest_on_segment(point, seg_p1, seg_p2):
        """Closest point on segment to point (clamped to segment endpoints)."""
        dx = seg_p2.x() - seg_p1.x()
        dy = seg_p2.y() - seg_p1.y()
        len_sq = dx * dx + dy * dy
        if len_sq < 1e-10:
            return QPointF(seg_p1)

        t = max(0, min(1, ((point.x() - seg_p1.x()) * dx + (point.y() - seg_p1.y()) * dy) / len_sq))
        return QPointF(seg_p1.x() + t * dx, seg_p1.y() + t * dy)

    @staticmethod
    def _nearest_on_circle(point, center, radius):
        """Closest point on circle to point."""
        dx = point.x() - center.x()
        dy = point.y() - center.y()
        dist = math.sqrt(dx * dx + dy * dy)
        if dist < 1e-10:
            return QPointF(center.x() + radius, center.y())
        return QPointF(
            center.x() + radius * dx / dist,
            center.y() + radius * dy / dist
        )

    @staticmethod
    def _nearest_on_ellipse(point, center, rx, ry):
        """
        Closest point on ellipse to point using iterative angular projection.
        More accurate than treating it as a circle.
        """
        dx = point.x() - center.x()
        dy = point.y() - center.y()
        
        # Initial angle estimate
        theta = math.atan2(dy * rx, dx * ry)
        
        # A few Newton-like iterations for convergence
        for _ in range(8):
            cos_t = math.cos(theta)
            sin_t = math.sin(theta)
            ex = rx * cos_t
            ey = ry * sin_t
            # Tangent direction
            tx = -rx * sin_t
            ty = ry * cos_t
            # Vector from ellipse point to target
            vx = dx - ex
            vy = dy - ey
            # Project onto tangent
            dot = vx * tx + vy * ty
            tang_len_sq = tx * tx + ty * ty
            if tang_len_sq < 1e-20:
                break
            dt = dot / tang_len_sq
            theta += dt
            if abs(dt) < 1e-10:
                break
        
        return QPointF(center.x() + rx * math.cos(theta),
                       center.y() + ry * math.sin(theta))

    @staticmethod
    def _tangent_points(external_point, center, radius):
        """Tangent points from external_point to circle."""
        dx = external_point.x() - center.x()
        dy = external_point.y() - center.y()
        d2 = dx * dx + dy * dy
        r2 = radius * radius

        if d2 <= r2:
            return []  # Point is inside or on the circle

        d = math.sqrt(d2)
        a = r2 / d2
        b = radius * math.sqrt(d2 - r2) / d2

        # Two tangent points
        t1 = QPointF(center.x() + a * dx + b * dy, center.y() + a * dy - b * dx)
        t2 = QPointF(center.x() + a * dx - b * dy, center.y() + a * dy + b * dx)
        return [t1, t2]


def _euclidean(p1: QPointF, p2: QPointF) -> float:
    dx = p1.x() - p2.x()
    dy = p1.y() - p2.y()
    return math.sqrt(dx * dx + dy * dy)


# Keep legacy alias for any code that might reference it
_manhattan = _euclidean


# ---------------------------------------------------------------------------
# Drawing helpers for snap indicators
# ---------------------------------------------------------------------------

def draw_snap_indicator(painter, point: QPointF, snap_type: SnapType, size: float):
    """
    Draw a distinct indicator at `point` for the given snap type.
    `size` should be pre-scaled for the current zoom level.
    """
    # Boost size slightly for better visibility
    size *= 1.2 
    pen = QPen(QColor(0, 255, 0), 2)
    painter.setPen(pen)
    painter.setBrush(QColor(0, 0, 0, 0))  # transparent fill

    s = size
    px, py = point.x(), point.y()

    if snap_type == SnapType.ENDPOINT:
        # Square
        painter.drawRect(QRectF(px - s/2, py - s/2, s, s))

    elif snap_type == SnapType.MIDPOINT:
        # Triangle pointing up
        poly = QPolygonF([
            QPointF(px, py - s/2),
            QPointF(px - s/2, py + s/2),
            QPointF(px + s/2, py + s/2),
        ])
        painter.drawPolygon(poly)

    elif snap_type == SnapType.CENTER:
        # Circle
        painter.drawEllipse(point, s/2, s/2)

    elif snap_type == SnapType.INTERSECTION:
        # X mark
        hs = s / 2
        painter.drawLine(QPointF(px - hs, py - hs), QPointF(px + hs, py + hs))
        painter.drawLine(QPointF(px - hs, py + hs), QPointF(px + hs, py - hs))

    elif snap_type == SnapType.PERPENDICULAR:
        # ⊥ symbol
        hs = s / 2
        painter.drawLine(QPointF(px - hs, py + hs), QPointF(px + hs, py + hs))  # horizontal
        painter.drawLine(QPointF(px, py - hs), QPointF(px, py + hs))             # vertical

    elif snap_type == SnapType.NEAREST:
        # Hourglass / bowtie
        hs = s / 2
        poly = QPolygonF([
            QPointF(px - hs, py - hs),
            QPointF(px + hs, py + hs),
            QPointF(px - hs, py + hs),
            QPointF(px + hs, py - hs),
        ])
        painter.drawPolygon(poly)

    elif snap_type == SnapType.TANGENT:
        # Circle with a tangent line (AutoCAD style)
        hs = s / 2
        painter.drawEllipse(point, hs*0.7, hs*0.7)
        # Small tangent line
        painter.drawLine(QPointF(px - hs, py - hs*0.7), QPointF(px + hs, py - hs*0.7))

    elif snap_type == SnapType.QUADRANT:
        # Filled diamond (smaller)
        hs = s / 3
        poly = QPolygonF([
            QPointF(px, py - hs),
            QPointF(px + hs, py),
            QPointF(px, py + hs),
            QPointF(px - hs, py),
        ])
        painter.setBrush(QColor(0, 255, 0))
        painter.drawPolygon(poly)
        painter.setBrush(QColor(0, 0, 0, 0))

    elif snap_type == SnapType.GRID:
        # Crosshair
        hs = s / 2
        painter.drawLine(QPointF(px - hs, py), QPointF(px + hs, py))
        painter.drawLine(QPointF(px, py - hs), QPointF(px, py + hs))

    elif snap_type == SnapType.EXTENSION:
        # Plus sign inside a circle
        hs = s / 2
        painter.drawEllipse(point, hs, hs)
        qs = s / 3
        painter.drawLine(QPointF(px - qs, py), QPointF(px + qs, py))
        painter.drawLine(QPointF(px, py - qs), QPointF(px, py + qs))

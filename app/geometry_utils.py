import math
from PySide6.QtCore import QPointF, QLineF, QRectF

class GeometryUtils:
    @staticmethod
    def distance(p1, p2):
        return math.sqrt((p1.x() - p2.x())**2 + (p1.y() - p2.y())**2)

    @staticmethod
    def distance_sq(p1, p2):
        return (p1.x() - p2.x())**2 + (p1.y() - p2.y())**2

    @staticmethod
    def point_on_line(p1, p2, t):
        return QPointF(p1.x() + (p2.x() - p1.x()) * t, p1.y() + (p2.y() - p1.y()) * t)

    @staticmethod
    def normalize_angle(angle):
        """Normalize angle to 0 - 360 degrees."""
        return angle % 360.0

    @staticmethod
    def angle_between_points(center, p):
        """Return angle in degrees (0-360) from center to p.
        Uses standard CCW convention (South is 270, North is 90)."""
        dx = p.x() - center.x()
        dy = p.y() - center.y()
        # Negate dy because screen Y increases downwards
        deg = math.degrees(math.atan2(-dy, dx))
        return deg % 360.0

    @staticmethod
    def line_line_intersection(p1, p2, p3, p4):
        """Intersection of infinite lines passing through (p1,p2) and (p3,p4).
        Returns point or None (parallel)."""
        d = (p1.x() - p2.x()) * (p3.y() - p4.y()) - (p1.y() - p2.y()) * (p3.x() - p4.x())
        if abs(d) < 1e-9: return None
        
        t = ((p1.x() - p3.x()) * (p3.y() - p4.y()) - (p1.y() - p3.y()) * (p3.x() - p4.x())) / d
        return QPointF(p1.x() + (p2.x() - p1.x()) * t, p1.y() + (p2.y() - p1.y()) * t)

    @staticmethod
    def line_segment_intersection(a1, a2, b1, b2):
        """Intersection of segments a1-a2 and b1-b2."""
        # Standard vector math
        d1x = a2.x() - a1.x()
        d1y = a2.y() - a1.y()
        d2x = b2.x() - b1.x()
        d2y = b2.y() - b1.y()
        
        denom = d1x * d2y - d1y * d2x
        if abs(denom) < 1e-9: return None
        
        t = ((b1.x() - a1.x()) * d2y - (b1.y() - a1.y()) * d2x) / denom
        u = ((b1.x() - a1.x()) * d1y - (b1.y() - a1.y()) * d1x) / denom
        
        if 0 <= t <= 1 and 0 <= u <= 1:
            return QPointF(a1.x() + t * d1x, a1.y() + t * d1y)
        return None

    @staticmethod
    def line_circle_intersection(p1, p2, center, radius):
        """Intersection of infinite line p1-p2 and circle."""
        dx = p2.x() - p1.x()
        dy = p2.y() - p1.y()
        
        if dx == 0 and dy == 0: return []
        
        fx = p1.x() - center.x()
        fy = p1.y() - center.y()
        
        a = dx*dx + dy*dy
        b = 2 * (fx*dx + fy*dy)
        c = fx*fx + fy*fy - radius*radius
        
        discriminant = b*b - 4*a*c
        if discriminant < 0: return []
        
        sq = math.sqrt(discriminant)
        t1 = (-b - sq) / (2*a)
        t2 = (-b + sq) / (2*a)
        
        res = []
        res.append(QPointF(p1.x() + t1*dx, p1.y() + t1*dy))
        if abs(t1 - t2) > 1e-9:
            res.append(QPointF(p1.x() + t2*dx, p1.y() + t2*dy))
            
        return res

    @staticmethod
    def segment_circle_intersection(p1, p2, center, radius):
        """Intersection of segment p1-p2 and circle."""
        intersections = GeometryUtils.line_circle_intersection(p1, p2, center, radius)
        results = []
        for p in intersections:
            # Check if p is on segment
            # Dot product check or min/max box check
            if min(p1.x(), p2.x()) - 1e-5 <= p.x() <= max(p1.x(), p2.x()) + 1e-5 and \
               min(p1.y(), p2.y()) - 1e-5 <= p.y() <= max(p1.y(), p2.y()) + 1e-5:
                results.append(p)
        return results

    @staticmethod
    def ray_line_intersection(ray_start, ray_vec, seg_p1, seg_p2):
        """Intersection of a ray (infinite in one direction) and a finite segment."""
        # Ray: P = ray_start + t * ray_vec, t >= 0
        # Segment: P = seg_p1 + u * (seg_p2 - seg_p1), 0 <= u <= 1
        
        v1 = ray_vec
        v2 = seg_p2 - seg_p1
        v3 = seg_p1 - ray_start
        
        cross = v1.x() * v2.y() - v1.y() * v2.x()
        if abs(cross) < 1e-9: return None # Parallel
        
        t = (v3.x() * v2.y() - v3.y() * v2.x()) / cross
        u = (v3.x() * v1.y() - v3.y() * v1.x()) / cross
        
        if t >= 0 and 0 <= u <= 1:
            return ray_start + v1 * t
            
        return None

    @staticmethod
    def ray_circle_intersection(ray_start, ray_vec, center, radius):
        """Intersection of ray and circle."""
        # Ray: P = O + tD
        # |P - C|^2 = r^2
        # |O + tD - C|^2 = r^2
        # Let L = O - C
        # |tD + L|^2 = r^2
        # t^2 |D|^2 + 2t(D . L) + |L|^2 - r^2 = 0
        # Assume D is normalized or not? Let's treat D as direction vector.
        
        dx = ray_vec.x()
        dy = ray_vec.y()
        # Ensure normalization for 't' to be distance? Not strictly necessary for finding point.
        
        lx = ray_start.x() - center.x()
        ly = ray_start.y() - center.y()
        
        a = dx*dx + dy*dy
        b = 2 * (dx*lx + dy*ly)
        c = lx*lx + ly*ly - radius*radius
        
        discriminant = b*b - 4*a*c
        if discriminant < 0 or a == 0: return []
        
        sq = math.sqrt(discriminant)
        t1 = (-b - sq) / (2*a)
        t2 = (-b + sq) / (2*a)
        
        res = []
        if t1 >= 1e-5: # Use tolerance to avoid self-intersection at start
             res.append(ray_start + ray_vec * t1)
        if t2 >= 1e-5 and abs(t2 - t1) > 1e-5:
             res.append(ray_start + ray_vec * t2)
             
        # Sort by distance (t)
        # return sorted(res, key=lambda p: GeometryUtils.distance_sq(ray_start, p))
        return res

    @staticmethod
    def circle_circle_intersection(c1, r1, c2, r2):
        """Intersection of two circles."""
        dx = c2.x() - c1.x()
        dy = c2.y() - c1.y()
        d2 = dx*dx + dy*dy
        d = math.sqrt(d2)
        
        if d > r1 + r2 or d < abs(r1 - r2) or d == 0:
            return [] # No intersection, one inside another, or coincident
            
        a = (r1*r1 - r2*r2 + d2) / (2 * d)
        h = math.sqrt(max(0, r1*r1 - a*a))
        
        x2 = c1.x() + a * (c2.x() - c1.x()) / d
        y2 = c1.y() + a * (c2.y() - c1.y()) / d
        
        # 1 or 2 points
        res = []
        p1 = QPointF(x2 + h * (c2.y() - c1.y()) / d, y2 - h * (c2.x() - c1.x()) / d)
        p2 = QPointF(x2 - h * (c2.y() - c1.y()) / d, y2 + h * (c2.x() - c1.x()) / d)
        
        res.append(p1)
        if h > 1e-9:
            res.append(p2)
            
        return res

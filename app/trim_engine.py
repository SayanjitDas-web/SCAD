import math
from PySide6.QtCore import QPointF, QRectF
from app.geometry_utils import GeometryUtils
from app.models import Line, Circle, Ellipse, Arc, Polyline, Rectangle
from app.shape_utils import ShapeUtils

class TrimEngine:
    @staticmethod
    def get_trim_segment(target, click_pos, cutters):
        """
        Identify the segment to be trimmed from the target shape.
        Returns:
            segment_geometry (tuple or object): Geometry to highlight.
            trim_info (dict): Data needed to perform the trim (e.g., interval).
        """
        # Dispatch based on shape TYPE
        if isinstance(target, Line):
            return TrimEngine._get_line_trim(target, click_pos, cutters)
        elif isinstance(target, (Circle, Arc)):
            return TrimEngine._get_circular_trim(target, click_pos, cutters)
        elif isinstance(target, (Rectangle, Polyline, Ellipse)):
             # Treat polyline/rect/ellipse as collection of lines
             return TrimEngine._get_polyline_trim(target, click_pos, cutters)
        return None, None

    @staticmethod
    def perform_trim(target, trim_info):
        """
        Execute the trim based on info from get_trim_segment.
        """
        if not trim_info: return []
        
        stype = trim_info.get('type')
        if stype == "line":
            return TrimEngine._perform_line_trim(target, trim_info)
        elif stype == "circular":
            return TrimEngine._perform_circular_trim(target, trim_info)
        elif stype == "polyline":
            return TrimEngine._perform_polyline_trim(target, trim_info)
        return []

    # -----------------------------------------------------------------------
    # LINE TRIM LOGIC
    # -----------------------------------------------------------------------
    @staticmethod
    def _get_line_trim(target, click_pos, cutters):
        p1 = QPointF(target.x1, target.y1)
        p2 = QPointF(target.x2, target.y2)
        vec = p2 - p1
        len_sq = vec.x()**2 + vec.y()**2
        if len_sq == 0: return None, None
        
        # Collect t values (0.0 to 1.0)
        t_values = {0.0, 1.0}
        
        # Intersect with all cutters
        for cutter in cutters:
            points = TrimEngine._intersect_shape_with_line(cutter, p1, p2)
            for ip in points:
                # Project ip onto line to get t
                t = ((ip.x() - p1.x()) * vec.x() + (ip.y() - p1.y()) * vec.y()) / len_sq
                if 0.0 < t < 1.0: # Only internal intersections
                    t_values.add(t)
                    
        sorted_t = sorted(list(t_values))
        
        # Find click t
        t_click = ((click_pos.x() - p1.x()) * vec.x() + (click_pos.y() - p1.y()) * vec.y()) / len_sq
        t_click = max(0.0, min(1.0, t_click))
        
        # Identify interval
        interval = None
        for i in range(len(sorted_t) - 1):
            if sorted_t[i] <= t_click <= sorted_t[i+1]:
                interval = (sorted_t[i], sorted_t[i+1])
                break
        
        if not interval: return None, None
        
        t1, t2 = interval
        sp = p1 + vec * t1
        ep = p1 + vec * t2
        
        return (sp, ep), {"type": "line", "interval": interval, "sorted_t": sorted_t}

    @staticmethod
    def _perform_line_trim(target, trim_info):
        p1 = QPointF(target.x1, target.y1)
        p2 = QPointF(target.x2, target.y2)
        vec = p2 - p1
        
        interval = trim_info['interval'] # The part to REMOVE
        sorted_t = trim_info['sorted_t']
        
        new_shapes = []
        
        # Create lines for all intervals EXCEPT the removed one
        for i in range(len(sorted_t) - 1):
            start_t = sorted_t[i]
            end_t = sorted_t[i+1]
            
            # Skip the removed interval
            if abs(start_t - interval[0]) < 1e-9 and abs(end_t - interval[1]) < 1e-9:
                continue
                
            if abs(end_t - start_t) < 1e-9: continue
            
            sp = p1 + vec * start_t
            ep = p1 + vec * end_t
            
            l = Line(x1=sp.x(), y1=sp.y(), x2=ep.x(), y2=ep.y())
            l.layer_id = target.layer_id
            new_shapes.append(l)
            
        return new_shapes

    # -----------------------------------------------------------------------
    # CIRCULAR TRIM LOGIC (Circle, Arc)
    # -----------------------------------------------------------------------
    @staticmethod
    def _get_circular_trim(target, click_pos, cutters):
        center = QPointF(target.cx, target.cy)
        radius = target.radius
        
        # Define valid angular range
        start_angle = 0.0
        span_angle = 360.0
        
        if isinstance(target, Arc):
            start_angle = target.start_angle
            span_angle = target.span_angle
            
        end_angle = start_angle + span_angle
        
        # Collect angles
        angles = set()
        if isinstance(target, Arc):
            angles.add(GeometryUtils.normalize_angle(start_angle))
            angles.add(GeometryUtils.normalize_angle(end_angle))
        
        # Intersect
        for cutter in cutters:
            points = TrimEngine._intersect_shape_with_circle(cutter, center, radius)
            for ip in points:
                # Get angle
                ang = GeometryUtils.angle_between_points(center, ip)
                # Check if strictly inside arc span (if Arc)
                if isinstance(target, Arc):
                    rel_ang = (ang - start_angle) % 360.0
                    if 0 < rel_ang < span_angle:
                        angles.add(ang)
                else:
                    angles.add(ang)

        sorted_angles = sorted(list(angles))
        if isinstance(target, Circle) and not sorted_angles:
             return None, None
             
        # Normalize click angle
        click_angle = GeometryUtils.angle_between_points(center, click_pos)
        
        remove_interval = None
        
        if isinstance(target, Arc):
            rel_click = (click_angle - start_angle) % 360.0
            rel_angles = sorted([(a - start_angle) % 360.0 for a in angles])
            
            for i in range(len(rel_angles) - 1):
                if rel_angles[i] <= rel_click <= rel_angles[i+1]:
                    remove_interval = (rel_angles[i], rel_angles[i+1]) # Relative!
                    break
        else: # Circle
            sorted_angles.sort()
            for i in range(len(sorted_angles)):
                a1 = sorted_angles[i]
                a2 = sorted_angles[(i+1) % len(sorted_angles)]
                
                diff = (a2 - a1) % 360.0
                if diff == 0: diff = 360.0
                
                click_diff = (click_angle - a1) % 360.0
                
                if click_diff < diff:
                    remove_interval = (a1, a2) # Absolute angles
                    break
        
        if not remove_interval: return None, None
        
        a1, a2 = remove_interval
        
        # Preview is an Arc
        if isinstance(target, Arc):
            start_abs = (a1 + start_angle) % 360.0 # a1 was relative
            span_abs = a2 - a1
        else:
            start_abs = a1
            span_abs = (a2 - a1) % 360.0
            if span_abs == 0: span_abs = 360.0
            
        preview_data = {"cx": center.x(), "cy": center.y(), "radius": radius, 
                        "start_angle": start_abs, "span_angle": span_abs}
        
        return preview_data, {"type": "circular", "remove": (start_abs, span_abs)}

    @staticmethod
    def _perform_circular_trim(target, trim_info):
        center = QPointF(target.cx, target.cy)
        radius = target.radius
        
        rem_start = trim_info['remove'][0]
        rem_span = trim_info['remove'][1]
        rem_end = (rem_start + rem_span) % 360.0
        
        new_shapes = []
        
        if isinstance(target, Circle):
            # Circle minus Arc(rem_start, rem_span) = Arc(rem_end, 360-rem_span)
            rem_span = max(0.001, rem_span) # Avoid 0
            if rem_span >= 360: return [] # Removed everything
            
            new_span = 360.0 - rem_span
            new_arc = Arc(cx=center.x(), cy=center.y(), radius=radius,
                          start_angle=rem_end, span_angle=new_span)
            new_arc.layer_id = target.layer_id
            new_shapes.append(new_arc)
            
        elif isinstance(target, Arc):
            t_start = target.start_angle
            t_end = (t_start + target.span_angle) % 360.0
            
            def to_rel(a): return (a - t_start) % 360.0
            
            r_rel_start = to_rel(rem_start)
            r_rel_end = (r_rel_start + rem_span)
            
            # Piece 1: 0 to r_rel_start
            if r_rel_start > 1e-5:
                a = Arc(cx=center.x(), cy=center.y(), radius=radius,
                        start_angle=t_start, span_angle=r_rel_start)
                a.layer_id = target.layer_id
                new_shapes.append(a)
                
            # Piece 2: r_rel_end to span
            if r_rel_end < target.span_angle - 1e-5:
                start = (t_start + r_rel_end) % 360.0
                span = target.span_angle - r_rel_end
                a = Arc(cx=center.x(), cy=center.y(), radius=radius,
                        start_angle=start, span_angle=span)
                a.layer_id = target.layer_id
                new_shapes.append(a)

        return new_shapes

    # -----------------------------------------------------------------------
    # POLYLINE/RECT TRIM LOGIC
    # -----------------------------------------------------------------------
    @staticmethod
    def _get_polyline_trim(target, click_pos, cutters):
        # Use ShapeUtils to get ALL lines from the target
        geoms = ShapeUtils.get_decomposed_geometry(target)
        if not geoms: return None, None
        
        # Find closest segment
        min_dist = float('inf')
        best_idx = -1
        
        for i, g in enumerate(geoms):
             if g['type'] == 'line':
                 p1 = g['p1']
                 p2 = g['p2']
                 # Distance to segment
                 vec = p2 - p1
                 l2 = vec.x()**2 + vec.y()**2
                 if l2 == 0: continue
                 
                 t = ((click_pos.x() - p1.x()) * vec.x() + (click_pos.y() - p1.y()) * vec.y()) / l2
                 t = max(0, min(1, t))
                 proj = p1 + vec * t
                 d = (click_pos.x() - proj.x())**2 + (click_pos.y() - proj.y())**2
                 
                 if d < min_dist:
                     min_dist = d
                     best_idx = i
                     
        if best_idx == -1 or min_dist > 400: return None, None
        
        # Create temp line for the segment
        g = geoms[best_idx]
        temp_line = Line(x1=g['p1'].x(), y1=g['p1'].y(), x2=g['p2'].x(), y2=g['p2'].y())
        
        # Get trim info for that line
        seg_geom, seg_info = TrimEngine._get_line_trim(temp_line, click_pos, cutters)
        
        if not seg_geom: return None, None
            
        return seg_geom, {"type": "polyline", "seg_idx": best_idx, "line_info": seg_info}

    @staticmethod
    def _perform_polyline_trim(target, trim_info):
        idx = trim_info['seg_idx']
        line_info = trim_info['line_info']
        
        new_shapes = []
        geoms = ShapeUtils.get_decomposed_geometry(target)
        
        # 1. Add segments BEFORE
        for i in range(len(geoms)):
            g = geoms[i]
            if g['type'] != 'line':
                continue
                
            if i == idx:
                # Process trimmed segment
                temp_line = Line(x1=g['p1'].x(), y1=g['p1'].y(), x2=g['p2'].x(), y2=g['p2'].y())
                trimmed_parts = TrimEngine._perform_line_trim(temp_line, line_info)
                new_shapes.extend(trimmed_parts)
            else:
                # Copy existing segment as a Line
                l = Line(x1=g['p1'].x(), y1=g['p1'].y(), x2=g['p2'].x(), y2=g['p2'].y())
                l.layer_id = target.layer_id
                new_shapes.append(l)
        
        return new_shapes

    # -----------------------------------------------------------------------
    # INTERSECTION HELPERS (USING SHAPE UTILS)
    # -----------------------------------------------------------------------
    @staticmethod
    def _intersect_shape_with_line(shape, p1, p2):
        res = []
        geoms = ShapeUtils.get_decomposed_geometry(shape)
        
        for g in geoms:
            if g['type'] == 'line':
                 ip = GeometryUtils.line_segment_intersection(p1, p2, g['p1'], g['p2'])
                 if ip: res.append(ip)
            elif g['type'] == 'circle' or g['type'] == 'arc':
                 c = g['center']
                 r = g['radius']
                 pts = GeometryUtils.segment_circle_intersection(p1, p2, c, r)
                 
                 if g['type'] == 'arc':
                     valid = []
                     for p in pts:
                         ang = GeometryUtils.angle_between_points(c, p)
                         rel = (ang - g['start_angle']) % 360.0
                         if rel <= g['span_angle']:
                             valid.append(p)
                     res.extend(valid)
                 else:
                     res.extend(pts)
        return res

    @staticmethod
    def _intersect_shape_with_circle(shape, center, radius):
        res = []
        geoms = ShapeUtils.get_decomposed_geometry(shape)
        
        for g in geoms:
            if g['type'] == 'line':
                # Segment vs Circle
                pts = GeometryUtils.segment_circle_intersection(g['p1'], g['p2'], center, radius)
                res.extend(pts)
            elif g['type'] == 'circle' or g['type'] == 'arc':
                pts = GeometryUtils.circle_circle_intersection(center, radius, g['center'], g['radius'])
                
                if g['type'] == 'arc':
                    valid = []
                    for p in pts:
                        ang = GeometryUtils.angle_between_points(g['center'], p)
                        rel = (ang - g['start_angle']) % 360.0
                        if rel <= g['span_angle']:
                            valid.append(p)
                    res.extend(valid)
                else:
                    res.extend(pts)
        return res

class ExtendEngine:
    @staticmethod
    def get_extend_candidate(target, click_pos, boundaries):
        """
        Find the extension candidate for target shape.
        Returns:
            preview_geom: Geometry to draw (dashed line).
            extend_info: Dict with details for perform_extend.
        """
        if isinstance(target, Line):
            return ExtendEngine._get_line_extend(target, click_pos, boundaries)
        # TODO: Arc extension
        return None, None

    @staticmethod
    def perform_extend(target, info):
        if info['type'] == 'line':
            new_line = Line(x1=info['new_p1'].x(), y1=info['new_p1'].y(), 
                            x2=info['new_p2'].x(), y2=info['new_p2'].y())
            new_line.layer_id = target.layer_id
            return [new_line]
        return []

    @staticmethod
    def _get_line_extend(target, click_pos, boundaries):
        p1 = QPointF(target.x1, target.y1)
        p2 = QPointF(target.x2, target.y2)
        
        # Determine which end to extend based on click
        dist1 = GeometryUtils.distance_sq(click_pos, p1)
        dist2 = GeometryUtils.distance_sq(click_pos, p2)
        
        if dist1 < dist2:
            start_pt = p2
            end_pt = p1
            direction = p1 - p2
            moving_p1 = True
        else:
            start_pt = p1
            end_pt = p2
            direction = p2 - p1
            moving_p1 = False
            
        closest_int = None
        min_dist = float('inf')
        
        for b in boundaries:
            geoms = ShapeUtils.get_decomposed_geometry(b)
            for g in geoms:
                ints = []
                if g['type'] == 'line':
                    ip = GeometryUtils.ray_line_intersection(end_pt, direction, g['p1'], g['p2'])
                    if ip: ints.append(ip)
                elif g['type'] in ('circle', 'arc'):
                    ip = GeometryUtils.ray_circle_intersection(end_pt, direction, g['center'], g['radius'])
                    
                    if g['type'] == 'arc':
                        valid = []
                        for p in ip:
                            ang = GeometryUtils.angle_between_points(g['center'], p)
                            rel = (ang - g['start_angle']) % 360.0
                            if rel <= g['span_angle']:
                                valid.append(p)
                        ints.extend(valid)
                    else:
                        ints.extend(ip)
                
                for ip in ints:
                    d = GeometryUtils.distance_sq(end_pt, ip)
                    if d < min_dist and d > 1e-5: # Avoid self
                        # Ray check: ray_line_intersection already ensures it's "forward"
                        # But double check distance implies it's not the start point
                        min_dist = d
                        closest_int = ip
                        
        if closest_int:
            if moving_p1:
                return (closest_int, end_pt), {'type': 'line', 'new_p1': closest_int, 'new_p2': start_pt}
            else:
                return (end_pt, closest_int), {'type': 'line', 'new_p1': start_pt, 'new_p2': closest_int}
                
        return None, None

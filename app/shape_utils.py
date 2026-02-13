from app.models import Line, Circle, Arc, Ellipse, Rectangle, Polyline, Group, BlockReference
from PySide6.QtCore import QPointF, QRectF
import math

class ShapeUtils:
    @staticmethod
    def get_decomposed_geometry(shape):
        """
        Decompose a high-level shape into a list of geometric primitives.
        Returns a list of dicts: {'type': 'line'|'arc'|'circle', 'params': ...}
        """
        geoms = []
        
        if isinstance(shape, Line):
            geoms.append({
                'type': 'line',
                'p1': QPointF(shape.x1, shape.y1),
                'p2': QPointF(shape.x2, shape.y2)
            })
            
        elif isinstance(shape, Rectangle):
            r = QRectF(shape.x, shape.y, shape.width, shape.height)
            geoms.append({'type': 'rect', 'rect': r})
            p1 = r.topLeft()
            p2 = r.topRight()
            p3 = r.bottomRight()
            p4 = r.bottomLeft()
            # 4 lines for trimming/nearest
            geoms.append({'type': 'line', 'p1': p1, 'p2': p2})
            geoms.append({'type': 'line', 'p1': p2, 'p2': p3})
            geoms.append({'type': 'line', 'p1': p3, 'p2': p4})
            geoms.append({'type': 'line', 'p1': p4, 'p2': p1})
            
        elif isinstance(shape, Polyline):
            pts = shape.points
            if pts and len(pts) > 1:
                # Add path marker for snapping?
                for i in range(len(pts) - 1):
                    p1 = QPointF(pts[i][0], pts[i][1])
                    p2 = QPointF(pts[i+1][0], pts[i+1][1])
                    geoms.append({'type': 'line', 'p1': p1, 'p2': p2})
                    
        elif isinstance(shape, Circle):
            geoms.append({
                'type': 'circle',
                'center': QPointF(shape.cx, shape.cy),
                'radius': shape.radius
            })
            
        elif isinstance(shape, Arc):
            geoms.append({
                'type': 'arc',
                'center': QPointF(shape.cx, shape.cy),
                'radius': shape.radius,
                'start_angle': shape.start_angle,
                'span_angle': shape.span_angle
            })

        elif isinstance(shape, Ellipse):
            # High-level ellipse for snapping
            geoms.append({
                'type': 'ellipse',
                'center': QPointF(shape.cx, shape.cy),
                'rx': shape.rx,
                'ry': shape.ry
            })
            # Approximate ellipse as polyline for trimming
            # x = cx + rx * cos(t), y = cy + ry * sin(t)
            steps = 72 # 5 degree increments
            prev_p = QPointF(shape.cx + shape.rx, shape.cy)
            for i in range(1, steps + 1):
                t = math.radians(i * (360.0 / steps))
                x = shape.cx + shape.rx * math.cos(t)
                y = shape.cy + shape.ry * math.sin(t)
                curr_p = QPointF(x, y)
                geoms.append({'type': 'line', 'p1': prev_p, 'p2': curr_p})
                prev_p = curr_p
            
        elif isinstance(shape, Group):
            for member in shape.members:
                geoms.extend(ShapeUtils.get_decomposed_geometry(member))
                
        # TODO: Handle BlockReference if needed (needs access to block definitions)
        
        return geoms
        
    @staticmethod
    def get_segments(shape):
        """Legacy helper for code demanding segments (SnapEngine)."""
        # Returns list of (p1, p2) or (center, radius) tuples? 
        # SNAP engine expects different lists for lines, rects, etc.
        # This might be better as a full abstraction.
        pass

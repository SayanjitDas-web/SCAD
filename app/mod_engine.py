import math
import copy
import uuid
from PySide6.QtCore import QPointF
from app.models import Line, Circle, Ellipse, Arc, Polyline, Rectangle, Group, BlockReference
from app.geometry_utils import GeometryUtils

class ModifyEngine:
    @staticmethod
    def copy_shape(shape, dx, dy):
        """
        Creates a copy of the shape translated by (dx, dy).
        """
        if isinstance(shape, Line):
            return shape.clone(x1=shape.x1 + dx, y1=shape.y1 + dy, 
                               x2=shape.x2 + dx, y2=shape.y2 + dy)
        elif isinstance(shape, (Circle, Arc, Ellipse)):
            return shape.clone(cx=shape.cx + dx, cy=shape.cy + dy)
        elif isinstance(shape, Rectangle):
            return shape.clone(x=shape.x + dx, y=shape.y + dy)
        elif isinstance(shape, Polyline):
            new_pts = [(p[0] + dx, p[1] + dy) for p in shape.points]
            return shape.clone(points=new_pts)
        elif isinstance(shape, Group):
            new_members = [ModifyEngine.copy_shape(m, dx, dy) for m in shape.members]
            return shape.clone(members=new_members)
        return shape.clone()

    @staticmethod
    def mirror_shape(shape, p1, p2):
        """
        Creates a copy of the shape mirrored across the axis defined by p1-p2.
        """
        def mirror_pt(x, y):
            dx = p2.x() - p1.x()
            dy = p2.y() - p1.y()
            mag_sq = dx*dx + dy*dy
            if mag_sq < 1e-10: return x, y
            t = ((x - p1.x()) * dx + (y - p1.y()) * dy) / mag_sq
            proj_x = p1.x() + t * dx
            proj_y = p1.y() + t * dy
            return 2 * proj_x - x, 2 * proj_y - y

        if isinstance(shape, Line):
            nx1, ny1 = mirror_pt(shape.x1, shape.y1)
            nx2, ny2 = mirror_pt(shape.x2, shape.y2)
            return shape.clone(x1=nx1, y1=ny1, x2=nx2, y2=ny2)
            
        elif isinstance(shape, Circle):
            ncx, ncy = mirror_pt(shape.cx, shape.cy)
            return shape.clone(cx=ncx, cy=ncy)
            
        elif isinstance(shape, Arc):
            ncx, ncy = mirror_pt(shape.cx, shape.cy)
            # Angle mirroring
            axis_ang = math.atan2(p2.y() - p1.y(), p2.x() - p1.x())
            axis_deg = math.degrees(axis_ang)
            
            # Mirroring an angle theta across axis alpha: 2*alpha - theta
            # However, mirroring flips orientations (CCW becomes CW).
            # Our Arcs are always CCW. So we mirror the start and end points,
            # then find the new start angle and span.
            old_end = shape.start_angle + shape.span_angle
            new_start = (2 * axis_deg - old_end) % 360
            return shape.clone(cx=ncx, cy=ncy, start_angle=new_start) # span remains same magnitude
            
        elif isinstance(shape, Rectangle):
            x1, y1 = mirror_pt(shape.x, shape.y)
            x2, y2 = mirror_pt(shape.x + shape.width, shape.y + shape.height)
            return shape.clone(x=min(x1, x2), y=min(y1, y2), 
                               width=abs(x1 - x2), height=abs(y1 - y2))
                               
        elif isinstance(shape, Polyline):
            new_pts = [mirror_pt(p[0], p[1]) for p in shape.points]
            return shape.clone(points=new_pts)
            
        elif isinstance(shape, Group):
            new_members = [ModifyEngine.mirror_shape(m, p1, p2) for m in shape.members]
            return shape.clone(members=new_members)
            
        return shape.clone()

    @staticmethod
    def offset_shape(shape, distance, side_point):
        """
        Creates a new shape offset by distance towards side_point.
        """
        if isinstance(shape, Line):
            p1 = QPointF(shape.x1, shape.y1)
            p2 = QPointF(shape.x2, shape.y2)
            dx = p2.x() - p1.x()
            dy = p2.y() - p1.y()
            length = math.sqrt(dx*dx + dy*dy)
            if length < 1e-10: return shape.clone()
            
            # Normal vector
            nx, ny = -dy / length, dx / length
            
            # Check which side side_point is on
            dot = (side_point.x() - p1.x()) * nx + (side_point.y() - p1.y()) * ny
            
            # If distance is 0, use dot magnitude as dynamic distance (Through mode)
            actual_dist = distance if distance > 0 else abs(dot)
            
            if dot < 0:
                nx, ny = -nx, -ny
            
            return shape.clone(x1=shape.x1 + nx * actual_dist, y1=shape.y1 + ny * actual_dist,
                               x2=shape.x2 + nx * actual_dist, y2=shape.y2 + ny * actual_dist)
            
        elif isinstance(shape, (Circle, Arc)):
            center = QPointF(shape.cx, shape.cy)
            dist_to_center = GeometryUtils.distance(center, side_point)
            
            actual_dist = distance if distance > 0 else abs(dist_to_center - shape.radius)
            
            new_radius = shape.radius
            if dist_to_center > shape.radius:
                new_radius += actual_dist
            else:
                new_radius = max(0, shape.radius - actual_dist)
            return shape.clone(radius=new_radius)
                
        elif isinstance(shape, Rectangle):
            rect = QRectF(shape.x, shape.y, shape.width, shape.height)
            
            # Dynamic distance calculation if Through mode
            if distance == 0:
                # Closest distance to any edge
                dx = min(abs(side_point.x() - shape.x), abs(side_point.x() - (shape.x + shape.width)))
                dy = min(abs(side_point.y() - shape.y), abs(side_point.y() - (shape.y + shape.height)))
                actual_dist = min(dx, dy)
            else:
                actual_dist = distance

            # Check if side_point is inside the rectangle
            # Assuming a contains method or similar logic
            is_inside = (side_point.x() >= shape.x and side_point.x() <= shape.x + shape.width and
                         side_point.y() >= shape.y and side_point.y() <= shape.y + shape.height)

            if is_inside: # if rect.contains(side_point):
                return shape.clone(x=shape.x + actual_dist, y=shape.y + actual_dist,
                                   width=max(0, shape.width - 2*actual_dist),
                                   height=max(0, shape.height - 2*actual_dist))
            else:
                return shape.clone(x=shape.x - actual_dist, y=shape.y - actual_dist,
                                   width=shape.width + 2*actual_dist,
                                   height=shape.height + 2*actual_dist)
                
        return shape.clone()

    @staticmethod
    def scale_shape(shape, base_point, factor):
        """
        Scales the shape relative to base_point by factor.
        """
        
        def scale_pt(x, y):
            nx = base_point.x() + (x - base_point.x()) * factor
            ny = base_point.y() + (y - base_point.y()) * factor
            return nx, ny

        if isinstance(shape, Line):
            nx1, ny1 = scale_pt(shape.x1, shape.y1)
            nx2, ny2 = scale_pt(shape.x2, shape.y2)
            return shape.clone(x1=nx1, y1=ny1, x2=nx2, y2=ny2)
            
        elif isinstance(shape, Circle):
            ncx, ncy = scale_pt(shape.cx, shape.cy)
            return shape.clone(cx=ncx, cy=ncy, radius=shape.radius * factor)
            
        elif isinstance(shape, Ellipse):
            ncx, ncy = scale_pt(shape.cx, shape.cy)
            return shape.clone(cx=ncx, cy=ncy, rx=shape.rx * factor, ry=shape.ry * factor)
            
        elif isinstance(shape, Arc):
            ncx, ncy = scale_pt(shape.cx, shape.cy)
            return shape.clone(cx=ncx, cy=ncy, radius=shape.radius * factor)
            
        elif isinstance(shape, Rectangle):
            nx, ny = scale_pt(shape.x, shape.y)
            return shape.clone(x=nx, y=ny, 
                               width=shape.width * factor, 
                               height=shape.height * factor)
                               
        elif isinstance(shape, Polyline):
            new_pts = [scale_pt(p[0], p[1]) for p in shape.points]
            return shape.clone(points=new_pts)
            
        elif isinstance(shape, Group):
            new_members = [ModifyEngine.scale_shape(m, base_point, factor) for m in shape.members]
            return shape.clone(members=new_members)
            
        elif isinstance(shape, BlockReference):
            nx, ny = scale_pt(shape.x, shape.y)
            return shape.clone(x=nx, y=ny, 
                               scale_x=shape.scale_x * factor, 
                               scale_y=shape.scale_y * factor)
            
        return shape.clone()

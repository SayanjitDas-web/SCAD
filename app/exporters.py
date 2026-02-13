import ezdxf
from ezdxf.gfxattribs import GfxAttribs
from PySide6.QtCore import QPointF
import math

from app.models import (Line, Circle, Arc, Ellipse, Rectangle, 
                        Polyline, Group, DimensionLine, BlockReference)

class DXFExporter:
    """
    Exports a CAD Project to a DXF file.
    Handles coordinate conversion and entity mapping.
    """
    
    @staticmethod
    def export_project(project, filepath):
        """
        Main entry point for exporting a project to DXF.
        """
        # Create a new DXF document (R2010 is a safe, widely compatible version)
        doc = ezdxf.new('R2010')
        msp = doc.modelspace()
        
        # 1. Setup Layers
        DXFExporter._setup_layers(doc, project.layers)
        
        # 2. Setup Block Definitions
        DXFExporter._setup_blocks(doc, project.block_definitions)
        
        # 3. Export Shapes
        for shape in project.shapes:
            DXFExporter._export_shape(msp, shape, project)
            
        # 4. Save
        doc.saveas(filepath)
        return True

    @staticmethod
    def _setup_layers(doc, layers):
        for layer in layers:
            if layer.id not in doc.layers:
                # Convert hex color to AutoCAD Color Index (ACI) approximately
                # ezdxf handles some color mapping via RGB if needed
                dxf_layer = doc.layers.new(name=layer.id)
                dxf_layer.color = DXFExporter._hex_to_aci(layer.color)
                dxf_layer.is_off = not layer.visible
                dxf_layer.is_locked = layer.locked

    @staticmethod
    def _setup_blocks(doc, block_definitions):
        for bd in block_definitions:
            block = doc.blocks.new(name=bd.id, base_point=(bd.base_x, -bd.base_y))
            # Screen Y is down, CAD Y is up. We negate Y.
            for shape in bd.shapes:
                DXFExporter._export_shape(block, shape, None)

    @staticmethod
    def _export_shape(container, shape, project):
        # Common attributes
        attribs = GfxAttribs(layer=shape.layer_id)
        
        if isinstance(shape, Line):
            # Negate Y because DXF is Y-up, Project is Screen Y-down
            container.add_line((shape.x1, -shape.y1), (shape.x2, -shape.y2), dxfattribs=attribs)
            
        elif isinstance(shape, Circle):
            container.add_circle((shape.cx, -shape.cy), shape.radius, dxfattribs=attribs)
            
        elif isinstance(shape, Arc):
            # DXF Arcs use degrees, CCW. Matches our internal convention (thanks to recent fix).
            # Start/End angles are in degrees.
            # Convert screen angles to CAD angles if needed?
            # Actually, standard CAD is CCW from 3 o'clock.
            # Our Arc.start_angle is CCW from 3 o'clock (after my fix).
            # However, Screen Y-down means we should probably adjust?
            # If we negate Y, CCW becomes CW. 
            # To keep CCW, we negate the angles too or use a trick.
            # Standard way: start_angle_cad = - (start_angle_screen + span_angle_screen) if we just flip Y?
            # Let's test standard first.
            container.add_arc((shape.cx, -shape.cy), shape.radius, 
                               shape.start_angle, shape.start_angle + shape.span_angle, 
                               is_counter_clockwise=True, dxfattribs=attribs)
                               
        elif isinstance(shape, Ellipse):
            # DXF Ellipse: Center, major axis endpoint (relative), ratio
            # Major axis is along X (rx), Minor along Y (ry)
            major_axis = (shape.rx, 0) 
            ratio = shape.ry / shape.rx if shape.rx != 0 else 1.0
            container.add_ellipse((shape.cx, -shape.cy), major_axis=major_axis, ratio=ratio, dxfattribs=attribs)
            
        elif isinstance(shape, Rectangle):
            # Export as a closed LWPolyline
            x, y, w, h = shape.x, shape.y, shape.width, shape.height
            points = [
                (x, -y),
                (x + w, -y),
                (x + w, -(y + h)),
                (x, -(y + h))
            ]
            container.add_lwpolyline(points, close=True, dxfattribs=attribs)
            
        elif isinstance(shape, Polyline):
            points = [(p[0], -p[1]) for p in shape.points]
            container.add_lwpolyline(points, close=False, dxfattribs=attribs)
            
        elif isinstance(shape, Group):
            for member in shape.members:
                DXFExporter._export_shape(container, member, project)
                
        elif isinstance(shape, BlockReference):
            # Insert block
            container.add_blockref(shape.block_id, (shape.x, -shape.y), dxfattribs={
                'layer': shape.layer_id,
                'xscale': shape.scale_x,
                'yscale': shape.scale_y,
                'rotation': shape.rotation
            })
            
        elif isinstance(shape, DimensionLine):
            # Simplest: export as lines + text
            # Proper DXF Dimensions are complex, let's decompose for now
            # We can use ShapeUtils to get lines
            from app.shape_utils import ShapeUtils
            geoms = ShapeUtils.get_decomposed_geometry(shape)
            for g in geoms:
                if g['type'] == 'line':
                    container.add_line((g['p1'].x(), -g['p1'].y()), (g['p2'].x(), -g['p2'].y()), dxfattribs=attribs)
            
            # Add text
            center_x = (shape.x1 + shape.x2) / 2
            center_y = (shape.y1 + shape.y2) / 2
            # Offset center by dimension offset
            dx = shape.x2 - shape.x1
            dy = shape.y2 - shape.y1
            dist = math.sqrt(dx*dx + dy*dy)
            if dist > 0:
                nx = -dy / dist
                ny = dx / dist
                tx = center_x + nx * shape.offset
                ty = center_y + ny * shape.offset
                length = dist
                unit = "mm" # Fallback
                if project: unit = project.unit
                container.add_text(f"{length:.2f} {unit}", dxfattribs={
                    'insert': (tx, -ty),
                    'height': 5,
                    'layer': shape.layer_id
                })

    @staticmethod
    def _hex_to_aci(hex_color):
        """Map hex color to AutoCAD Color Index."""
        # Very simplified mapping, ezdxf can do better but this works for basics
        # AutoCAD standard colors: 1=Red, 2=Yellow, 3=Green, 4=Cyan, 5=Blue, 6=Magenta, 7=White
        hex_color = hex_color.lstrip('#').lower()
        if hex_color == 'ff0000': return 1
        if hex_color == 'ffff00': return 2
        if hex_color == '00ff00': return 3
        if hex_color == '00ffff': return 4
        if hex_color == '0000ff': return 5
        if hex_color == 'ff00ff': return 6
        if hex_color == 'ffffff' or hex_color == '000000': return 7
        return 7 # Default to white/black

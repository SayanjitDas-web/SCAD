from PySide6.QtWidgets import (QGraphicsView, QGraphicsScene, QGraphicsLineItem, 
                             QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsPathItem,
                             QGraphicsItem, QGraphicsTextItem, QGraphicsItemGroup)
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtCore import Qt, QPointF, Signal, QRectF, QLineF
from PySide6.QtGui import QPen, QColor, QWheelEvent, QMouseEvent, QKeyEvent, QPainter, QPolygonF, QPainterPath, QFont, QBrush
import math

from app.snap_engine import SnapEngine, SnapResult, SnapType, SNAP_ABBREVS, draw_snap_indicator
from app.mod_engine import ModifyEngine
from app.models import Line, Circle, Rectangle, Ellipse, Arc, Polyline, Shape, BlockReference

class DimensionItem(QGraphicsItem):
    def __init__(self, p1, p2, unit="mm", format=1, precision=2, offset=40.0, parent=None):
        super().__init__(parent)
        self.p1 = p1
        self.p2 = p2
        self.unit = unit
        self.format = format
        self.precision = precision
        self.offset = offset
        self.pen = QPen(QColor("#00ff00"), 1)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable)

    def set_unit(self, unit, format=None, precision=None):
        self.prepareGeometryChange()
        self.unit = unit
        if format is not None: self.format = format
        if precision is not None: self.precision = precision
        self.update()

    def set_p2(self, p2):
        self.prepareGeometryChange()
        self.p2 = p2
        self.update()
        
    def set_offset(self, offset):
        self.prepareGeometryChange()
        self.offset = offset
        self.update()

    def boundingRect(self):
        # Return a bounding box that covers all parts
        return QRectF(self.p1, self.p2).normalized().adjusted(-100, -100, 100, 100)

    def shape(self):
        # Precise hit testing path (lines + text area)
        path = QPainterPath()
        
        dx = self.p2.x() - self.p1.x()
        dy = self.p2.y() - self.p1.y()
        length = math.sqrt(dx*dx + dy*dy)
        if length < 1e-10: return path
        
        ux, uy = dx/length, dy/length
        nx, ny = -uy, ux
        
        sp1 = self.p1 + QPointF(nx * self.offset, ny * self.offset)
        sp2 = self.p2 + QPointF(nx * self.offset, ny * self.offset)
        
        # Paths for lines (with some thickness for easier clicking)
        thickness = 5.0
        
        def add_thick_line(p_start, p_end):
            l_dx = p_end.x() - p_start.x()
            l_dy = p_end.y() - p_start.y()
            l_len = math.sqrt(l_dx**2 + l_dy**2)
            if l_len < 1e-10: return
            
            # Normal to line
            l_nx, l_ny = -l_dy/l_len * thickness, l_dx/l_len * thickness
            
            poly = QPolygonF([
                p_start + QPointF(l_nx, l_ny),
                p_end + QPointF(l_nx, l_ny),
                p_end - QPointF(l_nx, l_ny),
                p_start - QPointF(l_nx, l_ny)
            ])
            path.addPolygon(poly)
            
        add_thick_line(self.p1, sp1)
        add_thick_line(self.p2, sp2)
        add_thick_line(sp1, sp2)
        
        # Path for text (approximate)
        center = (sp1 + sp2) / 2
        path.addRect(QRectF(center.x()-30, center.y()-15, 60, 30))
        
        return path

    def paint(self, painter, option, widget=None):
        painter.save() # Protect global painter state
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Calculate Vectors
        dx = self.p2.x() - self.p1.x()
        dy = self.p2.y() - self.p1.y()
        length = math.sqrt(dx*dx + dy*dy)
        if length == 0:
            painter.restore()
            return

        # Perpendicular vector for offset
        ux = dx / length
        uy = dy / length
        nx = -uy
        ny = ux
        
        # Shifted Points
        sp1 = self.p1 + QPointF(nx * self.offset, ny * self.offset)
        sp2 = self.p2 + QPointF(nx * self.offset, ny * self.offset)
        
        dim_pen = QPen(QColor("#00ff00"), 1)
        ext_pen = QPen(QColor("#00aa00"), 1, Qt.PenStyle.DashLine)
        
        # 1. Extension Lines
        painter.setPen(ext_pen)
        painter.drawLine(self.p1, sp1)
        painter.drawLine(self.p2, sp2)
        
        # 2. Dimension Line
        painter.setPen(dim_pen)
        painter.drawLine(sp1, sp2)
        
        # 3. Arrows
        angle = math.atan2(sp2.y() - sp1.y(), sp2.x() - sp1.x())
        arrow_size = 10
        
        def draw_arrow(p, ang, pnt):
            d1 = ang + math.pi * 0.85
            d2 = ang - math.pi * 0.85
            p1 = p + QPointF(math.cos(d1) * arrow_size, math.sin(d1) * arrow_size)
            p2 = p + QPointF(math.cos(d2) * arrow_size, math.sin(d2) * arrow_size)
            pnt.drawPolyline([p1, p, p2])
            
        draw_arrow(sp1, angle + math.pi, painter)
        draw_arrow(sp2, angle, painter)
        
        # 4. Text with Mask
        from app.units import UnitEngine, UnitFormat
        text = UnitEngine.format_length(length, UnitFormat(self.format), self.precision, self.unit)
        painter.save()
        painter.setFont(QFont("Arial", 8))
        
        center = (sp1 + sp2) / 2
        painter.translate(center)
        
        # Flip text if it's upside down
        deg = math.degrees(angle)
        if deg > 90 or deg < -90:
            deg += 180
        painter.rotate(deg)
        
        # Calculate text rect for masking
        fm = painter.fontMetrics()
        tr = fm.boundingRect(text)
        mask_rect = QRectF(tr).adjusted(-5, -2, 5, 2)
        
        # Mask
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor("#1e1e1e")) # Same as background
        painter.drawRect(mask_rect)
        
        # Text
        painter.setPen(QColor("#ffffff"))
        painter.drawText(tr, Qt.AlignmentFlag.AlignCenter, text)
        painter.restore()
        
        painter.restore() # Final restore

class CADCanvas(QGraphicsView):
    shape_added = Signal(object)
    mouse_moved = Signal(QPointF)
    selection_changed = Signal(list)
    shape_deleted = Signal(str)  # Emits shape_id when deleting via eraser
    trim_requested = Signal(str, QPointF)  # (shape_id, click_point)
    extend_requested = Signal(str, QPointF)  # (shape_id, click_point)
    block_placed = Signal(str, QPointF) # Emits block_id, position
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene = QGraphicsScene(self)
        self.scene.setSceneRect(-10000, -10000, 20000, 20000) # Expansive for AutoCAD feel
        self.scene.selectionChanged.connect(self.handle_selection_changed)
        self.setScene(self.scene)
        
        # Hardware Acceleration & Performance
        self.setViewport(QOpenGLWidget())
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        # self.setOptimizationFlag(QGraphicsView.OptimizationFlag.DontSavePainterState) # Disabled for zoom stability
        self.setCacheMode(QGraphicsView.CacheModeFlag.CacheNone) # Caching can cause stale grid
        
        self.setRenderHint(QPainter.RenderHint.Antialiasing)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.DragMode.NoDrag)
        
        self.current_tool = None
        self.start_point = None
        self.temp_item = None
        self.ortho_mode = False
        self.polyline_points = []
        self._selecting_group = False # Recursion guard
        
        # AutoCAD Controls State
        self.panning = False
        self.dimension_stage = 0 # 0: none, 1: p1 set, 2: p2 set
        self.last_mouse_pos = None
        self.selection_box = None # QRectF
        self.selection_start = None
        self.current_mouse_scene_pos = None
        self.tool_args = {}
        self.mod_stage = 0
        self.mod_base_point = None
        self.mod_axis_point = None
        self.mod_items = [] # Stores model shapes
        
        # Grid settings
        self.show_grid = True
        self.grid_size = 50
        self.active_color = QColor("#ffffff")
        self.grid_size = 20
        
        # Snapping settings
        self.osnap_enabled = True
        self.snap_engine = SnapEngine()
        self.current_snap_result = None  # SnapResult or None
        # Legacy compat properties
        self.current_snap_point = None
        self.snap_type = None
        
        self.show_grid = True # Toggle for grid display

        # AutoCAD Power Cursor State
        self.crosshair_enabled = True
        self.pickbox_enabled = True
        
        # Block Insertion
        self.insert_block_id = None
        self.insert_block_ghost = None
        self.pickbox_size = 6  # Pixels
        self.crosshair_color = QColor(255, 255, 255, 120)
        self.view_mouse_pos = None # QPoint in viewport coords
        
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.BlankCursor)

    def get_cursor_config(self):
        return {
            'crosshair_enabled': self.crosshair_enabled,
            'pickbox_enabled': self.pickbox_enabled,
            'pickbox_size': self.pickbox_size,
            'crosshair_color': self.crosshair_color
        }

    def update_cursor_config(self, config):
        self.crosshair_enabled = config.get('crosshair_enabled', True)
        self.pickbox_enabled = config.get('pickbox_enabled', True)
        self.pickbox_size = config.get('pickbox_size', 6)
        self.crosshair_color = config.get('crosshair_color', QColor(255, 255, 255, 120))
        self.viewport().update()

    def drawBackground(self, painter: QPainter, rect: QRectF):
        # Draw dark background
        painter.fillRect(rect, QColor("#1e1e1e"))
        
        if not self.show_grid:
            return
            
        zoom = self.transform().m11()
        if zoom < 0.000001: return 

        # We want at least 60 pixels between grid lines for clarity
        target_pixels = 60
        ideal_spacing = target_pixels / zoom
        
        # Find the power of 10 just below ideal
        # e.g. if ideal is 45, log10 is 1.65, math.floor is 1, base is 10
        exponent = math.floor(math.log10(ideal_spacing))
        base_10 = 10**exponent
        
        # Pick the best factor: 1, 2, 5, or 10
        if base_10 * 1 >= ideal_spacing: spacing = base_10 * 1
        elif base_10 * 2 >= ideal_spacing: spacing = base_10 * 2
        elif base_10 * 5 >= ideal_spacing: spacing = base_10 * 5
        else: spacing = base_10 * 10
        
        # Snap to a multiple of grid_size if small
        if spacing < self.grid_size:
            spacing = self.grid_size

        # Draw Grid
        minor_pen = QPen(QColor(45, 45, 45), 0)
        major_pen = QPen(QColor(65, 65, 65), 0)
        
        # Major grid is every 10 minor grid lines
        major_spacing = spacing * 10
        
        self._draw_grid_lines(painter, rect, spacing, minor_pen, major_spacing)
        
        # Draw Axis Lines (X=0, Y=0)
        painter.setPen(QPen(QColor(100, 100, 100), 1))
        if rect.left() <= 0 <= rect.right():
            painter.drawLine(QLineF(0, rect.top(), 0, rect.bottom()))
        if rect.top() <= 0 <= rect.bottom():
            painter.drawLine(QLineF(rect.left(), 0, rect.right(), 0))

        # 3. UCS Icon (at Origin)
        self._draw_ucs_icon(painter, rect)

    def _draw_ucs_icon(self, painter, rect):
        """Draw a professional UCS (User Coordinate System) icon at (0,0)."""
        # Only draw if origin is potentially visible
        if not (rect.left() <= 50 and rect.right() >= -50 and rect.top() <= 50 and rect.bottom() >= -50):
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        zoom = self.transform().m11()
        icon_size = 40 / zoom # Constant size in pixels
        
        # Origin Marker
        painter.setPen(QPen(QColor("#ffffff"), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(-2/zoom, -2/zoom, 4/zoom, 4/zoom))
        
        # X Axis (Red)
        painter.setPen(QPen(QColor("#ff4d4d"), 2))
        painter.drawLine(QLineF(0, 0, icon_size, 0))
        
        # Y Axis (Green)
        painter.setPen(QPen(QColor("#4dff4d"), 2))
        painter.drawLine(QLineF(0, 0, 0, icon_size))
        
        # Labels
        font_size = max(1, int(10 / zoom))
        painter.setFont(QFont("Arial", font_size, QFont.Weight.Bold))
        
        painter.setPen(QColor("#ff4d4d"))
        painter.drawText(QPointF(icon_size + 5/zoom, 0), "X")
        
        painter.setPen(QColor("#4dff4d"))
        painter.drawText(QPointF(0, icon_size + 12/zoom), "Y")
        
        painter.restore()

    def _draw_grid_lines(self, painter, rect, spacing, pen, major_spacing):
        # Limit to scene rect to avoid drawing millions of lines
        s_rect = self.sceneRect()
        left = max(rect.left(), s_rect.left())
        right = min(rect.right(), s_rect.right())
        top = max(rect.top(), s_rect.top())
        bottom = min(rect.bottom(), s_rect.bottom())
        
        # Snap to grid
        left = math.floor(left / spacing) * spacing
        top = math.floor(top / spacing) * spacing
        
        minor_lines = []
        major_lines = []
        
        # Vertical
        x = left
        while x <= right:
            line = QLineF(x, top, x, bottom)
            # Check if this is a major grid line
            # using math.isclose for float safety
            if math.isclose(x % major_spacing, 0, abs_tol=spacing/2) or math.isclose(x % major_spacing, major_spacing, abs_tol=spacing/2):
                major_lines.append(line)
            else:
                minor_lines.append(line)
            x += spacing
            
        # Horizontal
        y = top
        while y <= bottom:
            line = QLineF(left, y, right, y)
            if math.isclose(y % major_spacing, 0, abs_tol=spacing/2) or math.isclose(y % major_spacing, major_spacing, abs_tol=spacing/2):
                major_lines.append(line)
            else:
                minor_lines.append(line)
            y += spacing
            
        if minor_lines:
            painter.setPen(pen)
            painter.drawLines(minor_lines)
        if major_lines:
            painter.setPen(QPen(QColor(65, 65, 65), 0))
            painter.drawLines(major_lines)

    def set_tool(self, tool_name, **kwargs):
        self.current_tool = tool_name
        self.tool_args = kwargs
        self.current_snap_point = None
        self.polyline_points = []
        self.dimension_stage = 0
        self.trim_preview = None
        self.mod_stage = 0
        self.mod_base_point = None
        self.mod_axis_point = None
        self.mod_items = []
        self.mod_preview_shapes = []
        if self.temp_item and self.temp_item.scene():
            self.scene.removeItem(self.temp_item)
        self.temp_item = None
        
        if tool_name == "pan":
            self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        elif tool_name == "select" or tool_name is None:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.set_items_selectable(True)
            self.setCursor(Qt.CursorShape.BlankCursor)
        elif tool_name in ["move", "copy", "mirror", "offset", "scale"]:
            # Modification tools: Keep current selection if any, and allow selection
            self.set_items_selectable(True)
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setCursor(Qt.CursorShape.BlankCursor)
            
            # Pre-selection handling
            selected = self.scene.selectedItems()
            if selected and tool_name != "offset":
                main_win = self.window()
                self.mod_items = []
                for item in selected:
                    sid = item.data(0)
                    if sid:
                        shape = next((s for s in main_win.project.shapes if s.id == sid), None)
                        if shape: self.mod_items.append(shape)
                
                if self.mod_items:
                    self.mod_stage = 1 # Move to base point stage
        elif tool_name == "insert_block":
            self.scene.clearSelection()
            self.set_items_selectable(False)
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setCursor(Qt.CursorShape.BlankCursor)
        else:
            # Drawing tools: Clear selection to avoid drift
            self.scene.clearSelection()
            self.set_items_selectable(False)
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.setCursor(Qt.CursorShape.BlankCursor)

    def handle_selection_changed(self):
        try:
            if self._selecting_group: return
            
            selected = self.scene.selectedItems()
            self.selection_changed.emit(list(selected))
            self._selecting_group = False
        except (RuntimeError, AttributeError):
            pass

    def find_snap_point(self, pos):
        """Find the best snap point near pos using the SnapEngine."""
        if not self.osnap_enabled:
            self.current_snap_result = None
            self.current_snap_point = None
            self.snap_type = None
            return None, None

        result = self.snap_engine.find_snap(
            pos, self.scene, self.transform().m11(),
            temp_item=self.temp_item,
            grid_size=self.grid_size,
            start_point=self.start_point,
            project_shapes=self.project.shapes if hasattr(self, 'project') and self.project else None
        )
        self.current_snap_result = result

        if result:
            self.current_snap_point = result.point
            self.snap_type = result.snap_type
            return result.point, result.snap_type
        else:
            self.current_snap_point = None
            self.snap_type = None
            return None, None

    def _draw_x_mark(self, painter, center, size):
        hs = size / 2
        painter.drawLine(center.x() - hs, center.y() - hs, center.x() + hs, center.y() + hs)
        painter.drawLine(center.x() - hs, center.y() + hs, center.x() + hs, center.y() - hs)

    def _draw_crosshairs(self, painter, rect):
        """Draw AutoCAD-style infinite crosshairs and pickbox."""
        if not self.crosshair_enabled or not self.view_mouse_pos:
            return

        painter.save()
        # We must draw in VIEWPORT coordinates for stable size,
        # but the snap point is in SCENE coordinates.
        if self.current_snap_result:
            scene_pos = self.current_snap_result.point
            p = self.mapFromScene(scene_pos)
        else:
            p = self.view_mouse_pos

        # Switch to viewport coordinates for drawing
        painter.setWorldMatrixEnabled(False)
        
        vw = self.viewport().width()
        vh = self.viewport().height()
        
        painter.setPen(QPen(self.crosshair_color, 1))
        
        # 1. Horizontal full-width line
        painter.drawLine(0, p.y(), vw, p.y())
        # 2. Vertical full-height line
        painter.drawLine(p.x(), 0, p.x(), vh)
        
        # 3. Pickbox (in selection mode or modify stage 0)
        in_selection_stage = (self.current_tool == "select" or self.current_tool is None) or \
                            (self.current_tool in ["move", "copy", "mirror", "offset"] and self.mod_stage == 0)
        
        if self.pickbox_enabled and in_selection_stage:
            s = self.pickbox_size
            painter.setPen(QPen(self.crosshair_color, 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(p.x() - s, p.y() - s, s * 2, s * 2)
            
        painter.restore()

    def drawForeground(self, painter: QPainter, rect: QRectF):
        # 1. Custom Crosshairs (View coordinates)
        self._draw_crosshairs(painter, rect)

        # 2. Existing standard foreground items
        super().drawForeground(painter, rect)
        
        # 3. Selection Highlights and Grips
        self._draw_selection_highlights(painter)
        self._draw_selection_grips(painter)
        
        # 4. Independent Visuals (Box, Previews)
        self._draw_selection_box(painter)
        self._draw_modify_previews(painter)
        self._draw_trim_preview(painter)
        
        # 5. Block Insertion Preview
        if self.current_tool == "insert_block" and self.insert_block_ghost:
            self.insert_block_ghost.is_ghost = True
            self._draw_model_shape(painter, self.insert_block_ghost)
            self.insert_block_ghost.is_ghost = False
        
        # 5. Snap Indicator
        if self.current_snap_result:
            s = 12 / self.transform().m11()
            p = self.current_snap_result.point
            snap_t = self.current_snap_result.snap_type
            
            draw_snap_indicator(painter, p, snap_t, s)
            
            # --- Extension Tracking Line ---
            if snap_t == SnapType.EXTENSION and self.current_snap_result.extension_source:
                painter.save()
                ext_pen = QPen(QColor(0, 255, 0, 150), 1, Qt.PenStyle.DashLine)
                painter.setPen(ext_pen)
                painter.drawLine(self.current_snap_result.extension_source, p)
                painter.restore()

            # Draw snap type label
            label = SNAP_ABBREVS.get(snap_t, "")
            if label:
                painter.save()
                font_size = max(1, int(8 / self.transform().m11()))
                painter.setFont(QFont("Arial", font_size))
                painter.setPen(QColor(0, 255, 0))
                painter.drawText(QPointF(p.x() + s, p.y() - s / 2), label)
                painter.restore()

    def _draw_selection_highlights(self, painter):
        """Draw a subtle glow/highlight around selected items."""
        selected = self.scene.selectedItems()
        if not selected:
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        highlight_color = QColor(0, 120, 215, 80) # Semi-transparent blue
        highlight_pen = QPen(highlight_color, 4)
        highlight_pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        highlight_pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        
        painter.setPen(highlight_pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        for item in selected:
            # We use the item's own shape to draw the highlight
            # We need to map the shape to scene coordinates
            path = item.shape()
            painter.setTransform(item.sceneTransform(), True)
            painter.drawPath(path)
            painter.setWorldMatrixEnabled(True) # Reset for next item
            
        painter.restore()

    def _draw_selection_grips(self, painter):
        """Draw AutoCAD-style grips (blue squares) for selected items."""
        selected = self.scene.selectedItems()
        if not selected:
            return

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False) # Grips look better sharp
        
        # Grip size in viewport pixels
        grip_px = 6
        grip_scene = grip_px / self.transform().m11()
        
        grip_pen = QPen(QColor("#ffffff"), 1)
        grip_brush = QBrush(QColor("#0078d7")) # Classic Windows/AutoCAD Blue
        
        painter.setPen(grip_pen)
        painter.setBrush(grip_brush)
        
        for item in selected:
            points = []
            
            # Extract control points based on item type
            if isinstance(item, QGraphicsLineItem):
                line = item.line()
                points = [line.p1(), line.p2(), (line.p1() + line.p2()) / 2]
            elif isinstance(item, QGraphicsRectItem):
                r = item.rect()
                points = [r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight(), r.center()]
            elif isinstance(item, QGraphicsEllipseItem):
                r = item.rect()
                points = [r.center(), 
                          QPointF(r.left(), r.center().y()), QPointF(r.right(), r.center().y()),
                          QPointF(r.center().x(), r.top()), QPointF(r.center().x(), r.bottom())]
            elif isinstance(item, QGraphicsPathItem):
                # For paths/polylines, we just show center for now 
                # (extracting all points from QPainterPath is complex)
                points = [item.boundingRect().center()]
            elif isinstance(item, DimensionItem):
                points = [item.p1, item.p2]
                # Midpoint of dimension line
                dx = item.p2.x() - item.p1.x()
                dy = item.p2.y() - item.p1.y()
                l = math.sqrt(dx**2 + dy**2)
                if l > 0:
                    nx, ny = -dy/l, dx/l
                    sp1 = item.p1 + QPointF(nx * item.offset, ny * item.offset)
                    sp2 = item.p2 + QPointF(nx * item.offset, ny * item.offset)
                    points.extend([sp1, sp2, (sp1+sp2)/2])
            
            # Draw grips
            for p in points:
                painter.drawRect(QRectF(p.x() - grip_scene/2, p.y() - grip_scene/2, grip_scene, grip_scene))
                
        painter.restore()

    def _draw_selection_box(self, painter):
        """Draw AutoCAD-style Window (Blue) or Crossing (Green) selection box."""
        if not (self.selection_box and self.selection_start and self.current_mouse_scene_pos):
            return

        painter.save()
        if self.current_mouse_scene_pos.x() > self.selection_start.x():
            # Window (Blue)
            fill_color = QColor(0, 120, 215, 60)
            border_color = QColor(0, 120, 215)
            pen = QPen(border_color, 1, Qt.PenStyle.SolidLine)
        else:
            # Crossing (Green)
            fill_color = QColor(0, 150, 0, 60)
            border_color = QColor(0, 200, 0)
            pen = QPen(border_color, 1, Qt.PenStyle.DashLine)
        
        painter.setBrush(fill_color)
        painter.setPen(pen)
        painter.drawRect(self.selection_box)
        painter.restore()

    def _draw_modify_previews(self, painter):
        """Draw previews for Copy, Move, Mirror, Offset."""
        if not hasattr(self, 'mod_preview_shapes') or not self.mod_preview_shapes:
            return

        painter.save()
        for shape in self.mod_preview_shapes:
            self._draw_model_shape(painter, shape)
        painter.restore()

    def _draw_trim_preview(self, painter):
        """Draw the red preview highlight for Trim/Extend."""
        if not hasattr(self, 'trim_preview') or not self.trim_preview:
            return

        painter.save()
        pen = QPen(QColor(255, 0, 0, 180), 3, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        
        data = self.trim_preview
        if isinstance(data, (tuple, list)) and len(data) == 2 and isinstance(data[0], QPointF):
            # Line Segment
            p1, p2 = data
            painter.drawLine(p1, p2)
            self._draw_x_mark(painter, p1, 10)
            self._draw_x_mark(painter, p2, 10)
        elif isinstance(data, dict):
            # Arc/Circle Segment
            rect = QRectF(data['cx'] - data['radius'], data['cy'] - data['radius'], 
                          data['radius']*2, data['radius']*2)
            start16 = int(data['start_angle'] * 16)
            span16 = int(data['span_angle'] * 16)
            painter.drawArc(rect, start16, span16)
        painter.restore()
                
                # Calculate endpoints for X marks? (Optional, skipping for simplicity)

    def _draw_x_mark(self, painter, center, size):
        hs = size / 2
        painter.drawLine(center.x() - hs, center.y() - hs, center.x() + hs, center.y() + hs)
        painter.drawLine(center.x() - hs, center.y() + hs, center.x() + hs, center.y() - hs)

    def _draw_model_shape(self, painter, shape):
        # Helper to draw a model shape using QPainter (for previews)
        is_ghost = getattr(shape, 'is_ghost', False)
        pen_color = QColor(self.active_color) if not is_ghost else QColor(100, 100, 100, 150)
        pen_style = Qt.PenStyle.SolidLine if not is_ghost else Qt.PenStyle.DashLine
        pen = QPen(pen_color, 1.5 if not is_ghost else 1, pen_style)
        painter.setPen(pen)
        if isinstance(shape, Line):
            painter.drawLine(QPointF(shape.x1, shape.y1), QPointF(shape.x2, shape.y2))
        elif isinstance(shape, Circle):
            rect = QRectF(shape.cx - shape.radius, shape.cy - shape.radius, shape.radius*2, shape.radius*2)
            painter.drawEllipse(rect)
        elif isinstance(shape, Rectangle):
            painter.drawRect(QRectF(shape.x, shape.y, shape.width, shape.height))
        elif isinstance(shape, Ellipse):
            rect = QRectF(shape.cx - shape.rx, shape.cy - shape.ry, shape.rx*2, shape.ry*2)
            painter.drawEllipse(rect)
        elif isinstance(shape, Arc):
            rect = QRectF(shape.cx - shape.radius, shape.cy - shape.radius, shape.radius*2, shape.radius*2)
            painter.drawArc(rect, int(shape.start_angle * 16), int(shape.span_angle * 16))
        elif isinstance(shape, Polyline):
            path = QPainterPath()
            if shape.points:
                path.moveTo(shape.points[0][0], shape.points[0][1])
                for p in shape.points[1:]:
                    path.lineTo(p[0], p[1])
            painter.drawPath(path)
        elif isinstance(shape, BlockReference):
            # For ghost preview, we need to find the definition
            main_win = self.window()
            if hasattr(main_win, "project"):
                bd = next((d for d in main_win.project.block_definitions if d.id == shape.block_id), None)
                if bd:
                    painter.save()
                    painter.translate(shape.x, shape.y)
                    painter.rotate(shape.rotation)
                    painter.scale(shape.scale_x, shape.scale_y)
                    
                    for sub_s in bd.shapes:
                        # Set ghost flag on sub-shapes
                        sub_s.is_ghost = True
                        self._draw_model_shape(painter, sub_s)
                        sub_s.is_ghost = False
                    painter.restore()

    def set_items_selectable(self, selectable):
        for item in self.scene.items():
            if not isinstance(item, (QGraphicsLineItem, QGraphicsRectItem, QGraphicsEllipseItem, 
                                   QGraphicsPathItem, DimensionItem, QGraphicsItemGroup)):
                continue
            item.setFlag(item.GraphicsItemFlag.ItemIsSelectable, bool(selectable))
            item.setFlag(item.GraphicsItemFlag.ItemIsMovable, bool(selectable))

    def toggle_ortho(self, enabled):
        self.ortho_mode = enabled

    def set_active_color(self, color):
        if isinstance(color, str):
            self.active_color = QColor(color)
        else:
            self.active_color = color

    def wheelEvent(self, event: QWheelEvent):
        # Scale factor
        zoom_in_factor = 1.25
        zoom_out_factor = 0.8
        
        # Scale the view - AnchorUnderMouse property handles the centering
        if event.angleDelta().y() > 0:
            self.scale(zoom_in_factor, zoom_in_factor)
        else:
            self.scale(zoom_out_factor, zoom_out_factor)
        
        self.viewport().update()

    def zoom_in(self):
        self.scale(1.25, 1.25)
        self.viewport().update()

    def zoom_out(self):
        self.scale(0.8, 0.8)
        self.viewport().update()

    def toggle_grid_display(self, show):
        self.show_grid = show
        self.viewport().update()

    def mousePressEvent(self, event: QMouseEvent):
        # Handle Right Click to finish selection or cancel
        if event.button() == Qt.MouseButton.RightButton:
            if self.current_tool in ["move", "copy", "mirror", "scale"] and self.mod_stage == 0:
                self._handle_modify_press(self.mapToScene(event.position().toPoint()), is_right_click=True)
                return
            elif self.current_tool == "polyline" and len(self.polyline_points) > 1:
                # Right click to finish polyline
                self.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return, Qt.KeyboardModifier.NoModifier))
                return
            else:
                # Default right click behavior: Clear Selection or Tool
                if self.scene.selectedItems():
                    self.scene.clearSelection()
                else:
                    self.set_tool(None)
                return

        if event.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(event.position().toPoint())
            if self.current_snap_point:
                pos = self.current_snap_point
            
            # 1. Selection Box Handling (Start)
            in_sel_tool = (self.current_tool == "select" or self.current_tool is None)
            in_mod_select = (self.current_tool in ["move", "copy", "mirror", "offset", "scale"] and self.mod_stage == 0)
            
            if in_sel_tool or in_mod_select:
                if not self.scene.itemAt(pos, self.transform()):
                    self.selection_start = pos
                    self.selection_box = QRectF(self.selection_start, self.selection_start)
                    self.current_mouse_scene_pos = pos
                    event.accept()
                    return

            # 2. Tool Handling
            if self.current_tool == "pick_point":
                callback = self.tool_args.get("callback")
                if callback: callback(pos)
                return

            if self.current_tool == "insert_block" and self.insert_block_id:
                self.block_placed.emit(self.insert_block_id, pos)
                return

            if self.current_tool == "eraser":
                item = self.scene.itemAt(pos, self.transform())
                if item and not isinstance(item, (QGraphicsTextItem,)):
                    shape_id = item.data(3) if item.data(3) else item.data(0)
                    if shape_id: self.shape_deleted.emit(shape_id)
                return

            if self.current_tool == "trim":
                item = self.scene.itemAt(pos, self.transform())
                if item and not isinstance(item, (QGraphicsTextItem,)):
                    shape_id = item.data(0)
                    if shape_id: self.trim_requested.emit(shape_id, pos)
                return

            if self.current_tool == "extend":
                item = self.scene.itemAt(pos, self.transform())
                if item and not isinstance(item, (QGraphicsTextItem,)):
                    shape_id = item.data(0)
                    if shape_id: self.extend_requested.emit(shape_id, pos)
                return

            if self.current_tool == "offset":
                self._handle_offset_press(pos)
                return

            if self.current_tool in ["move", "copy", "mirror", "scale"]:
                self._handle_modify_press(pos)
                return

            if self.current_tool == "insert_block":
                from app.models import BlockReference
                block_id = self.tool_args.get("block_id")
                layer_id = self.tool_args.get("layer_id", "0")
                if block_id:
                    ref = BlockReference(block_id=block_id, x=pos.x(), y=pos.y(), layer_id=layer_id)
                    self.shape_added.emit(ref)
                return

            # 3. Drawing Tools
            if self.current_tool in ["line", "rect", "circle", "ellipse", "arc", "polyline", "dimension"]:
                # Precision Input Handling
                if self.tool_args:
                    layer_id = self.tool_args.get("layer_id", "0")
                    if self.current_tool == "line":
                        length = self.tool_args.get("length")
                        angle = math.radians(self.tool_args.get("angle", 0))
                        p2 = pos + QPointF(math.cos(angle) * length, math.sin(angle) * length)
                        shape = Line(x1=pos.x(), y1=pos.y(), x2=p2.x(), y2=p2.y(), layer_id=layer_id)
                        self.shape_added.emit(shape)
                        return
                    elif self.current_tool == "rect":
                        w = self.tool_args.get("width"); h = self.tool_args.get("height")
                        self.shape_added.emit(Rectangle(x=pos.x(), y=pos.y(), width=w, height=h, layer_id=layer_id))
                        return
                    elif self.current_tool == "circle":
                        r = self.tool_args.get("radius")
                        self.shape_added.emit(Circle(cx=pos.x(), cy=pos.y(), radius=r, layer_id=layer_id))
                        return
                    elif self.current_tool == "ellipse":
                        rx = self.tool_args.get("rx"); ry = self.tool_args.get("ry")
                        self.shape_added.emit(Ellipse(cx=pos.x(), cy=pos.y(), rx=rx, ry=ry, layer_id=layer_id))
                        return

                if self.current_tool == "dimension":
                    if self.dimension_stage == 0:
                        self.start_point = pos
                        unit = self.window().project.unit if hasattr(self.window(), "project") else "mm"
                        fmt = self.window().project.linear_unit_format if hasattr(self.window(), "project") else 1
                        prec = self.window().project.linear_precision if hasattr(self.window(), "project") else 2
                        self.temp_item = DimensionItem(pos, pos, unit=unit, format=fmt, precision=prec, offset=0)
                        self.temp_item.setData(1, "dimension")
                        self.scene.addItem(self.temp_item)
                        self.dimension_stage = 1
                    elif self.dimension_stage == 1:
                        self.temp_item.set_p2(pos)
                        self.dimension_stage = 2
                    elif self.dimension_stage == 2:
                        self.shape_added.emit(self.temp_item)
                        self.temp_item = None; self.dimension_stage = 0
                    return

                if self.current_tool == "polyline":
                    self.polyline_points.append(pos)
                    if not self.temp_item:
                        self.temp_item = QGraphicsPathItem()
                        self.temp_item.setPen(QPen(self.active_color, 2))
                        self.temp_item.setData(1, "polyline")
                        self.scene.addItem(self.temp_item)
                    return

                # Normal Interactive Drawing
                self.start_point = pos
                pen = QPen(self.active_color, 2)
                if self.current_tool == "line": self.temp_item = QGraphicsLineItem()
                elif self.current_tool == "rect": self.temp_item = QGraphicsRectItem()
                elif self.current_tool == "circle" or self.current_tool == "ellipse": self.temp_item = QGraphicsEllipseItem()
                elif self.current_tool == "arc": self.temp_item = QGraphicsPathItem()
                
                if self.temp_item:
                    self.temp_item.setPen(pen)
                    self.temp_item.setData(1, self.current_tool)
                    self.scene.addItem(self.temp_item)
                
                event.accept()
                return
        elif event.button() == Qt.MouseButton.MiddleButton:
            self.panning = True
            self.last_mouse_pos = event.position().toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif event.button() == Qt.MouseButton.LeftButton:
            # Selection Box START
            in_sel_tool = (self.current_tool == "select" or self.current_tool is None)
            in_mod_select = (self.current_tool in ["move", "copy", "mirror", "offset", "scale"] and self.mod_stage == 0)
            
            if in_sel_tool or in_mod_select:
                pos = self.mapToScene(event.position().toPoint())
                if not self.scene.itemAt(pos, self.transform()):
                    self.selection_start = pos
                    self.selection_box = QRectF(self.selection_start, self.selection_start)
                    self.current_mouse_scene_pos = pos
                    event.accept()
                    return

        super().mousePressEvent(event)

    def mouseDoubleClickEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.MiddleButton:
            self.zoom_extents()
        super().mouseDoubleClickEvent(event)

    def zoom_extents(self):
        items_rect = self.scene.itemsBoundingRect()
        if items_rect.isEmpty():
            return
        self.fitInView(items_rect, Qt.AspectRatioMode.KeepAspectRatio)
        # Add a bit of padding
        self.scale(0.9, 0.9)

    def mouseMoveEvent(self, event: QMouseEvent):
        self.view_mouse_pos = event.position().toPoint()
        current_point = self.mapToScene(self.view_mouse_pos)
        self.current_snap_point, self.snap_type = self.find_snap_point(current_point)
        
        if self.current_snap_point:
            current_point = self.current_snap_point
        elif self.ortho_mode and self.start_point:
            dx = abs(current_point.x() - self.start_point.x())
            dy = abs(current_point.y() - self.start_point.y())
            if dx > dy:
                current_point.setY(self.start_point.y())
            else:
                current_point.setX(self.start_point.x())
                
        self.mouse_moved.emit(current_point)
        
        if self.temp_item:
            if self.current_tool == "line" and self.start_point:
                self.temp_item.setLine(self.start_point.x(), self.start_point.y(), current_point.x(), current_point.y())
            elif self.current_tool == "rect" and self.start_point:
                x = min(self.start_point.x(), current_point.x())
                y = min(self.start_point.y(), current_point.y())
                w = abs(self.start_point.x() - current_point.x())
                h = abs(self.start_point.y() - current_point.y())
                self.temp_item.setRect(x, y, w, h)
            elif self.current_tool == "circle" and self.start_point:
                center = self.start_point
                radius = ((current_point.x() - center.x())**2 + (current_point.y() - center.y())**2)**0.5
                self.temp_item.setRect(center.x() - radius, center.y() - radius, radius * 2, radius * 2)
            elif self.current_tool == "ellipse" and self.start_point:
                center = self.start_point
                rx = abs(current_point.x() - center.x())
                ry = abs(current_point.y() - center.y())
                self.temp_item.setRect(center.x() - rx, center.y() - ry, rx * 2, ry * 2)
            elif self.current_tool == "arc" and self.start_point:
                center = self.start_point
                radius = ((current_point.x() - center.x())**2 + (current_point.y() - center.y())**2)**0.5
                path = QPainterPath()
                # arcTo takes a rectangle and angles in degrees
                rect = QRectF(center.x() - radius, center.y() - radius, radius * 2, radius * 2)
                # By default 0-90
                path.arcMoveTo(rect, 0)
                path.arcTo(rect, 0, 90)
                self.temp_item.setPath(path)
                self.temp_item.setData(2, {"cx": center.x(), "cy": center.y(), "radius": radius, "start_angle": 0, "span_angle": 90})
            elif self.current_tool == "polyline" and self.polyline_points:
                path = QPainterPath()
                path.moveTo(self.polyline_points[0])
                for p in self.polyline_points[1:]:
                    path.lineTo(p)
                path.lineTo(current_point) # Preview current segment
                self.temp_item.setPath(path)
            elif self.current_tool == "dimension" and self.temp_item:
                if self.dimension_stage == 1:
                    self.temp_item.set_p2(current_point)
                elif self.dimension_stage == 2:
                    # Calculate perpendicular offset from the line p1-p2
                    p1 = self.temp_item.p1
                    p2 = self.temp_item.p2
                    
                    dx = p2.x() - p1.x()
                    dy = p2.y() - p1.y()
                    length = math.sqrt(dx*dx + dy*dy)
                    if length > 0:
                        # Vector p1->p2
                        ux = dx / length
                        uy = dy / length
                        # Normal vector (nx, ny)
                        nx, ny = -uy, ux
                        
                        # Vector p1->current
                        vpx = current_point.x() - p1.x()
                        vpy = current_point.y() - p1.y()
                        
                        # Dot product with normal gives perpendicular distance
                        offset = vpx * nx + vpy * ny
                        self.temp_item.set_offset(offset)
                
        if self.panning and self.last_mouse_pos:
            current_pos = event.position().toPoint()
            # Calculate scene delta directly for perfect 1:1 tracking
            p1 = self.mapToScene(self.last_mouse_pos)
            p2 = self.mapToScene(current_pos)
            delta = p2 - p1
            
            # Using scrollbars can be more stable than translate() for some anchor types
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - (current_pos.x() - self.last_mouse_pos.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - (current_pos.y() - self.last_mouse_pos.y()))
            
            self.last_mouse_pos = current_pos
            return

        if self.selection_start:
            self.current_mouse_scene_pos = current_point
            self.selection_box = QRectF(self.selection_start, self.current_mouse_scene_pos).normalized()
            self.viewport().update()
        else:
            # Hover Effect Logic (AutoCAD Style)
            if self.current_tool == "trim":
                if hasattr(self, 'project') and self.project:
                    from app.trim_engine import TrimEngine
                    
                    item = self.scene.itemAt(current_point, self.transform())
                    self.trim_preview = None
                    
                    if item and not isinstance(item, (QGraphicsTextItem,)):
                        sid = item.data(0)
                        target = next((s for s in self.project.shapes if s.id == sid), None)
                        if target:
                            cutters = [s for s in self.project.shapes if s.id != sid]
                            preview, _ = TrimEngine.get_trim_segment(target, current_point, cutters)
                            self.trim_preview = preview
            elif self.current_tool == "extend":
                if hasattr(self, 'project') and self.project:
                    from app.trim_engine import ExtendEngine
                    
                    item = self.scene.itemAt(current_point, self.transform())
                    self.trim_preview = None # Reuse trim_preview for convenience (it's just a geom)
                    
                    if item and not isinstance(item, (QGraphicsTextItem,)):
                        sid = item.data(0)
                        target = next((s for s in self.project.shapes if s.id == sid), None)
                        if target:
                            boundaries = [s for s in self.project.shapes if s.id != sid]
                            preview, _ = ExtendEngine.get_extend_candidate(target, current_point, boundaries)
                            self.trim_preview = preview
                
            # Precision Preview Handling
            if self.tool_args and self.current_tool in ["line", "rect", "circle", "ellipse"]:
                try:
                    if not self.temp_item or not hasattr(self.temp_item, "scene") or self.temp_item.scene() is None:
                        if self.current_tool == "line": self.temp_item = QGraphicsLineItem()
                        elif self.current_tool == "rect": self.temp_item = QGraphicsRectItem()
                        elif self.current_tool in ["circle", "ellipse"]: self.temp_item = QGraphicsEllipseItem()
                        
                        if self.temp_item:
                            pen = QPen(self.active_color, 1, Qt.PenStyle.DashLine)
                            self.temp_item.setPen(pen)
                            self.temp_item.setOpacity(0.6)
                            self.scene.addItem(self.temp_item)

                    if self.temp_item:
                        if self.current_tool == "line":
                            length = self.tool_args.get("length")
                            angle = math.radians(self.tool_args.get("angle", 0))
                            p2 = current_point + QPointF(math.cos(angle) * length, math.sin(angle) * length)
                            self.temp_item.setLine(QLineF(current_point, p2))
                        elif self.current_tool == "rect":
                            w = self.tool_args.get("width")
                            h = self.tool_args.get("height")
                            self.temp_item.setRect(current_point.x(), current_point.y(), w, h)
                        elif self.current_tool == "circle":
                            r = self.tool_args.get("radius")
                            self.temp_item.setRect(current_point.x() - r, current_point.y() - r, r * 2, r * 2)
                        elif self.current_tool == "ellipse":
                            rx = self.tool_args.get("rx")
                            ry = self.tool_args.get("ry")
                            self.temp_item.setRect(current_point.x() - rx, current_point.y() - ry, rx * 2, ry * 2)
                except RuntimeError:
                    # Handle "Internal C++ object already deleted" if scene was cleared mid-event
                    self.temp_item = None
            
            elif self.current_tool == "insert_block" and self.insert_block_id:
                if not self.insert_block_ghost:
                    self.insert_block_ghost = BlockReference(block_id=self.insert_block_id)
                self.insert_block_ghost.x = current_point.x()
                self.insert_block_ghost.y = current_point.y()
                self.scene.update()
            
            elif self.current_tool is None or self.current_tool == "select":
                try:
                    item = self.scene.itemAt(current_point, self.transform())
                    
                    # Restore previous hovered item if different
                    if hasattr(self, 'hovered_item') and self.hovered_item and self.hovered_item != item:
                        # Restore original pen
                        if hasattr(self.hovered_item, 'orig_pen') and hasattr(self.hovered_item, 'setPen'):
                            try:
                                self.hovered_item.setPen(self.hovered_item.orig_pen)
                            except KeyError: pass # or other pen attributes
                        self.hovered_item = None
                    
                    if item and not isinstance(item, (QGraphicsTextItem,)):
                        # Check if it's a selectable shape (has data)
                        if item.data(0):
                            if not hasattr(self, 'hovered_item') or self.hovered_item != item:
                                self.hovered_item = item
                                if hasattr(item, 'pen'):
                                    self.hovered_item.orig_pen = item.pen() if callable(item.pen) else item.pen
                                    highlight_pen = QPen(self.hovered_item.orig_pen)
                                    highlight_pen.setWidth(highlight_pen.width() + 2)
                                    if hasattr(item, 'setPen'):
                                        item.setPen(highlight_pen)
                except RuntimeError:
                    self.hovered_item = None

        self.viewport().update()
        # Modify Tool Previews
        if self.current_tool in ["move", "copy"] and self.mod_stage == 2:
            dx = current_point.x() - self.mod_base_point.x()
            dy = current_point.y() - self.mod_base_point.y()
            self.mod_preview_shapes = []
            for shape in self.mod_items:
                self.mod_preview_shapes.append(ModifyEngine.copy_shape(shape, dx, dy))
            self.scene.update()
            
        elif self.current_tool == "mirror":
            if self.mod_stage == 1:
                # No preview yet
                pass
            elif self.mod_stage == 2:
                # Previewing mirrored shapes
                self.mod_preview_shapes = []
                for shape in self.mod_items:
                    self.mod_preview_shapes.append(ModifyEngine.mirror_shape(shape, self.mod_base_point, current_point))
            self.scene.update()

        elif self.current_tool == "offset" and self.mod_stage == 2:
            dist = self.tool_args.get("distance", 10.0)
            self.mod_preview_shapes = []
            
            # Dual-side preview
            for shape in self.mod_items:
                # 1. Main Preview (closest to mouse)
                primary = ModifyEngine.offset_shape(shape, dist, current_point)
                primary.id = "prev_offset_main" # Temp ID for rendering logic if needed
                self.mod_preview_shapes.append(primary)
                
                # 2. Opposite Preview (ghosted)
                if dist > 0:
                    # To get opposite side, we can find a point far in the negative normal direction
                    # But for now, let's just use a trick: offset with a HUGE distance in "current" direction, 
                    # then find which side it ISN'T on.
                    # Simpler: find the normal and flip it.
                    # For now, let's just calculate a point on the other side of the 'shape' center.
                    opposite_point = current_point # Default
                    if isinstance(shape, Line):
                        p1 = QPointF(shape.x1, shape.y1)
                        p2 = QPointF(shape.x2, shape.y2)
                        # Project current_point on line
                        dx = p2.x() - p1.x()
                        dy = p2.y() - p1.y()
                        length = math.sqrt(dx*dx + dy*dy)
                        if length > 0:
                            ux, uy = dx/length, dy/length
                            vpx = current_point.x() - p1.x()
                            vpy = current_point.y() - p1.y()
                            proj_len = vpx * ux + vpy * uy
                            proj_pt = p1 + QPointF(ux * proj_len, uy * proj_len)
                            # Vector from Mouse to Projection
                            m_to_p = proj_pt - current_point
                            # Point on other side
                            opposite_point = proj_pt + m_to_p
                    elif isinstance(shape, (Circle, Arc)):
                        center = QPointF(shape.cx, shape.cy)
                        # Vector from mouse to center
                        m_to_c = center - current_point
                        # Point on other side
                        opposite_point = center + m_to_c
                    # ... add more if needed ...
                    
                    ghost = ModifyEngine.offset_shape(shape, dist, opposite_point)
                    ghost.is_ghost = True # Flag for renderer
                    self.mod_preview_shapes.append(ghost)
            self.scene.update()

        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.MiddleButton:
            self.panning = False
            self.setCursor(Qt.CursorShape.ArrowCursor)
            
        if event.button() == Qt.MouseButton.LeftButton and self.selection_start:
            current_scene_pos = self.mapToScene(event.position().toPoint())
            rect = QRectF(self.selection_start, current_scene_pos).normalized()
            
            # AutoCAD Selection Logic
            if current_scene_pos.x() > self.selection_start.x():
                mode = Qt.ItemSelectionMode.ContainsItemShape # Blue Window
            else:
                mode = Qt.ItemSelectionMode.IntersectsItemShape # Green Crossing
            
            path = QPainterPath()
            path.addRect(rect)
            
            # If Alt/Ctrl is held, maybe remove? For now just AddToSelection for cumulative selection
            op = Qt.ItemSelectionOperation.AddToSelection
            if rect.width() < 1 and rect.height() < 1:
                # Clicked on empty space: Clear Selection
                self.scene.clearSelection()
            else:
                self.scene.setSelectionArea(path, op, mode)
            
            self.selection_start = None
            self.selection_box = None
            self.current_mouse_scene_pos = None
            self.viewport().update()
            return # Consume

        if self.current_tool in ["line", "rect", "circle", "ellipse", "arc"] and self.start_point and self.temp_item:
            self.shape_added.emit(self.temp_item)
            self.temp_item = None
            self.start_point = None
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in [Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space]:
            if self.current_tool in ["move", "copy", "mirror", "scale"] and self.mod_stage == 0:
                self._handle_modify_press(self.current_mouse_scene_pos if self.current_mouse_scene_pos else QPointF(0,0), is_right_click=True)
                return
            
            if self.current_tool == "polyline" and self.temp_item:
                if len(self.polyline_points) > 1:
                    self.shape_added.emit(self.temp_item)
                else:
                    self.scene.removeItem(self.temp_item)
                self.temp_item = None
                self.polyline_points = []
                self.viewport().update()
        elif event.key() == Qt.Key.Key_Escape:
            # 1. Cancel current drawing operation
            if self.temp_item:
                self.scene.removeItem(self.temp_item)
                self.temp_item = None
            
            # 2. Reset Polyline
            self.polyline_points = []
            self.start_point = None
            
            # 3. Clear Selection if any
            if self.scene.selectedItems():
                self.scene.clearSelection()
            else:
                # 4. If no selection, Reset Tool to Default (Select)
                self.set_tool(None)
                # Also restore cursor
                self.setCursor(Qt.CursorShape.ArrowCursor)
                
            self.viewport().update()
        elif event.key() == Qt.Key.Key_Delete:
            # Use main window's delete logic to handle undo/groups
            main_win = self.window()
            if hasattr(main_win, "delete_selected"):
                main_win.delete_selected()
            else:
                for item in self.scene.selectedItems():
                    self.scene.removeItem(item)
        super().keyPressEvent(event)
    def _handle_modify_press(self, pos, is_right_click=False):
        if self.mod_stage == 0:
            # Stage 0: Selection
            if is_right_click:
                # Finish selection
                selected = self.scene.selectedItems()
                if not selected:
                    self.set_tool(None)
                    return
                
                self.mod_items = []
                main_win = self.window()
                for item in selected:
                    sid = item.data(0)
                    if sid:
                        shape = next((s for s in main_win.project.shapes if s.id == sid), None)
                        if shape: self.mod_items.append(shape)
                
                if self.mod_items:
                    self.mod_stage = 1 # Define Base Point
                    self.setCursor(Qt.CursorShape.CrossCursor)
                return

            # Left click: item selection is handled by QGraphicsScene automatically if selectable is True
            # We just need to wait for user to finish selection
            return
                
        elif self.mod_stage == 1:
            # Stage 1: Define Base Point
            self.mod_base_point = pos
            if self.current_tool == "mirror":
                self.mod_stage = 2 # Mirror needs another point for axis
            elif self.current_tool == "scale":
                from app.precision_dialogs import ScaleDialog
                dialog = ScaleDialog(self.window())
                if dialog.exec():
                    if dialog.result_mode == "factor":
                        factor = dialog.get_factor()
                        self._execute_scale(factor)
                        self.mod_stage = 0
                        self.set_tool(None)
                    else:
                        # Reference Mode
                        self.mod_stage = 3 # Define Reference Point 1
                else:
                    self.mod_stage = 0
                    self.set_tool(None)
            else:
                self.mod_stage = 2 # Move/Copy need displacement
            
        elif self.mod_stage == 2:
            if self.current_tool in ["move", "copy"]:
                # Execute
                dx = pos.x() - self.mod_base_point.x()
                dy = pos.y() - self.mod_base_point.y()
                
                for shape in self.mod_items:
                    new_shape = ModifyEngine.copy_shape(shape, dx, dy)
                    self.shape_added.emit(new_shape)
                
                if self.current_tool == "move":
                    main_win = self.window()
                    if hasattr(main_win, "delete_selected"):
                        main_win.delete_selected()
                    self.mod_stage = 0
                    self.set_tool(None)
            
            elif self.current_tool == "mirror":
                # Execute Mirror
                for shape in self.mod_items:
                    new_shape = ModifyEngine.mirror_shape(shape, self.mod_base_point, pos)
                    self.shape_added.emit(new_shape)
                
                self.mod_stage = 0
                self.set_tool(None)

        elif self.mod_stage == 3:
            # Reference Point 1
            self.mod_ref_p1 = pos
            self.mod_stage = 4
            
        elif self.mod_stage == 4:
            # Reference Point 2 (Defines Reference Length)
            self.mod_ref_p2 = pos
            self.mod_ref_len = math.sqrt((pos.x() - self.mod_ref_p1.x())**2 + (pos.y() - self.mod_ref_p1.y())**2)
            if self.mod_ref_len < 1e-9: self.mod_ref_len = 1.0 # Safety
            self.mod_stage = 5
            
        elif self.mod_stage == 5:
            # New Length / Point
            new_len = math.sqrt((pos.x() - self.mod_base_point.x())**2 + (pos.y() - self.mod_base_point.y())**2)
            factor = new_len / self.mod_ref_len
            self._execute_scale(factor)
            self.mod_stage = 0
            self.set_tool(None)

    def _execute_scale(self, factor):
        """Helper to apply scaling to selected items."""
        for shape in self.mod_items:
            new_shape = ModifyEngine.scale_shape(shape, self.mod_base_point, factor)
            self.shape_added.emit(new_shape)
        
        # Standard AutoCAD: SCALE is typically a transform, not a copy.
        # So we delete old ones.
        main_win = self.window()
        if hasattr(main_win, "delete_selected"):
            main_win.delete_selected()

    def _handle_offset_press(self, pos, is_right_click=False):
        if self.mod_stage == 0:
            # Distance is already in tool_args from ShapeDimensionDialog
            distance = self.tool_args.get("distance", 10.0)
            
            # Select object
            item = self.scene.itemAt(pos, self.transform())
            if item and item.data(0):
                main_win = self.window()
                sid = item.data(0)
                shape = next((s for s in main_win.project.shapes if s.id == sid), None)
                if shape:
                    self.mod_items = [shape]
                    self.mod_stage = 2 # Define Side
                    
        elif self.mod_stage == 2:
            # Execute Offset
            distance = self.tool_args.get("distance", 10.0)
            for shape in self.mod_items:
                new_shape = ModifyEngine.offset_shape(shape, distance, pos)
                self.shape_added.emit(new_shape)
            
            # Offset allows repeated clicks on different sides or same side.
            # Standard AutoCAD: Stay in "Select Object" mode for multiple offsets.
            self.mod_items = []
            self.mod_stage = 0
            # Ensure the pickbox is shown (handled by crosshair logic naturally)

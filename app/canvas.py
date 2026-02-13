from PySide6.QtWidgets import (QGraphicsView, QGraphicsScene, QGraphicsLineItem, 
                             QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsPathItem,
                             QGraphicsItem, QGraphicsTextItem)
from PySide6.QtOpenGLWidgets import QOpenGLWidget
from PySide6.QtCore import Qt, QPointF, Signal, QRectF, QLineF
from PySide6.QtGui import QPen, QColor, QWheelEvent, QMouseEvent, QKeyEvent, QPainter, QPolygonF, QPainterPath, QFont
import math

from app.snap_engine import SnapEngine, SnapResult, SnapType, SNAP_ABBREVS, draw_snap_indicator

class DimensionItem(QGraphicsItem):
    def __init__(self, p1, p2, unit="mm", offset=40.0, parent=None):
        super().__init__(parent)
        self.p1 = p1
        self.p2 = p2
        self.unit = unit
        self.offset = offset
        self.pen = QPen(QColor("#00ff00"), 1)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable)

    def set_unit(self, unit):
        self.prepareGeometryChange()
        self.unit = unit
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
        # Generous bounding box to include extension lines and text
        return QRectF(self.p1, self.p2).normalized().adjusted(-100, -100, 100, 100)

    def paint(self, painter, option, widget=None):
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Calculate Vectors
        dx = self.p2.x() - self.p1.x()
        dy = self.p2.y() - self.p1.y()
        length = math.sqrt(dx*dx + dy*dy)
        if length == 0: return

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
        
        def draw_arrow(p, ang):
            d1 = ang + math.pi * 0.85
            d2 = ang - math.pi * 0.85
            p1 = p + QPointF(math.cos(d1) * arrow_size, math.sin(d1) * arrow_size)
            p2 = p + QPointF(math.cos(d2) * arrow_size, math.sin(d2) * arrow_size)
            painter.drawPolyline([p1, p, p2])
            
        draw_arrow(sp1, angle + math.pi)
        draw_arrow(sp2, angle)
        
        # 4. Text with Mask
        text = f"{length:.2f} {self.unit}"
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

class CADCanvas(QGraphicsView):
    shape_added = Signal(object)
    mouse_moved = Signal(QPointF)
    selection_changed = Signal(list)
    shape_deleted = Signal(str)  # Emits shape_id when deleting via eraser
    trim_requested = Signal(str, QPointF)  # (shape_id, click_point)
    extend_requested = Signal(str, QPointF)  # (shape_id, click_point)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.scene = QGraphicsScene(self)
        self.scene.setSceneRect(-10000, -10000, 20000, 20000) # Expansive for AutoCAD feel
        self.scene.selectionChanged.connect(self.handle_selection_changed)
        self.setScene(self.scene)
        
        # Hardware Acceleration & Performance
        self.setViewport(QOpenGLWidget())
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setOptimizationFlag(QGraphicsView.OptimizationFlag.DontSavePainterState)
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
        if self.temp_item and self.temp_item.scene():
            self.scene.removeItem(self.temp_item)
        self.temp_item = None
        
        if tool_name == "pan":
            self.setDragMode(QGraphicsView.DragMode.ScrollHandDrag)
        elif tool_name == "select" or tool_name is None:
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.set_items_selectable(True)
        else:
            self.set_items_selectable(False)
            self.setDragMode(QGraphicsView.DragMode.NoDrag)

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

    def drawForeground(self, painter: QPainter, rect: QRectF):
        super().drawForeground(painter, rect)
        
        # Draw snap indicator
        if self.current_snap_result:
            s = 12 / self.transform().m11()
            p = self.current_snap_result.point
            snap_t = self.current_snap_result.snap_type
            
            draw_snap_indicator(painter, p, snap_t, s)
            
            # Draw snap type label
            label = SNAP_ABBREVS.get(snap_t, "")
            if label:
                painter.save()
                font_size = max(1, int(8 / self.transform().m11()))
                painter.setFont(QFont("Arial", font_size))
                painter.setPen(QColor(0, 255, 0))
                painter.drawText(QPointF(p.x() + s, p.y() - s / 2), label)
                painter.restore()
        
        # Draw Selection Box
        if self.selection_box and self.selection_start and self.current_mouse_scene_pos:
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
            
        # Draw Trim Preview
        if hasattr(self, 'trim_preview') and self.trim_preview:
            pen = QPen(QColor(255, 0, 0, 180), 3, Qt.PenStyle.DashLine)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            
            data = self.trim_preview
            if isinstance(data, (tuple, list)) and len(data) == 2 and isinstance(data[0], QPointF):
                # Line Segment
                p1, p2 = data
                painter.drawLine(p1, p2)
                
                # Draw X at ends
                self._draw_x_mark(painter, p1, 10)
                self._draw_x_mark(painter, p2, 10)
            elif isinstance(data, dict):
                # Arc/Circle Segment
                rect = QRectF(data['cx'] - data['radius'], data['cy'] - data['radius'], 
                              data['radius']*2, data['radius']*2)
                
                # Qt drawArc takes startAngle and spanAngle in 1/16th degrees
                start16 = int(data['start_angle'] * 16)
                span16 = int(data['span_angle'] * 16)
                painter.drawArc(rect, start16, span16)
                
                # Calculate endpoints for X marks? (Optional, skipping for simplicity)

    def _draw_x_mark(self, painter, center, size):
        hs = size / 2
        painter.drawLine(center.x() - hs, center.y() - hs, center.x() + hs, center.y() + hs)
        painter.drawLine(center.x() - hs, center.y() + hs, center.x() + hs, center.y() - hs)

    def set_items_selectable(self, selectable):
        for item in self.scene.items():
            if not isinstance(item, (QGraphicsLineItem, QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsPathItem, DimensionItem)):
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
        zoom_in_factor = 1.25
        zoom_out_factor = 0.8
        
        # Improved zoom centering
        old_pos = self.mapToScene(event.position().toPoint())
        
        if event.angleDelta().y() > 0:
            self.scale(zoom_in_factor, zoom_in_factor)
        else:
            self.scale(zoom_out_factor, zoom_out_factor)
            
        new_pos = self.mapToScene(event.position().toPoint())
        delta = new_pos - old_pos
        self.translate(delta.x(), delta.y())

    def zoom_in(self):
        self.scale(1.25, 1.25)

    def zoom_out(self):
        self.scale(0.8, 0.8)

    def toggle_grid_display(self, show):
        self.show_grid = show
        self.viewport().update()

    def mousePressEvent(self, event: QMouseEvent):
        # Pick Point Tool: Click to select a point
        if self.current_tool == "pick_point" and event.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(event.position().toPoint())
            # Use snap point if available
            if self.current_snap_point:
                pos = self.current_snap_point
            
            # Call the callback with the picked point
            callback = self.tool_args.get("callback")
            if callback:
                callback(pos)
            return
        
        # Eraser Tool: Click to delete shapes
        if self.current_tool == "eraser" and event.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(event.position().toPoint())
            item = self.scene.itemAt(pos, self.transform())
            
            if item and not isinstance(item, (QGraphicsTextItem,)):  # Don't erase text items
                # Get shape ID - check for group ID first
                shape_id = item.data(3) if item.data(3) else item.data(0)
                if shape_id:
                    self.shape_deleted.emit(shape_id)
            return
        
        # Trim Tool: Click to trim shapes at intersections
        if self.current_tool == "trim" and event.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(event.position().toPoint())
            item = self.scene.itemAt(pos, self.transform())
            
            if item and not isinstance(item, (QGraphicsTextItem,)):
                shape_id = item.data(0)
                if shape_id:
                    self.trim_requested.emit(shape_id, pos)
            return

        # Extend Tool
        if self.current_tool == "extend" and event.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(event.position().toPoint())
            item = self.scene.itemAt(pos, self.transform())
            
            if item and not isinstance(item, (QGraphicsTextItem,)):
                shape_id = item.data(0)
                if shape_id:
                    self.extend_requested.emit(shape_id, pos)
            return
        
        if self.current_tool in ["line", "rect", "circle", "ellipse", "arc", "polyline", "dimension", "insert_block"] and event.button() == Qt.MouseButton.LeftButton:
            pos = self.mapToScene(event.position().toPoint())
            if self.current_snap_point:
                pos = self.current_snap_point
            
            if self.current_tool == "insert_block":
                from app.models import BlockReference
                block_id = self.tool_args.get("block_id")
                layer_id = self.tool_args.get("layer_id", "0")
                if block_id:
                    ref = BlockReference(block_id=block_id, x=pos.x(), y=pos.y(), layer_id=layer_id)
                    self.shape_added.emit(ref)
                # Keep active for multiple insertions
                return

            pen = QPen(self.active_color, 2)
            
            if self.current_tool == "polyline":
                self.polyline_points.append(pos)
                if not self.temp_item:
                    self.temp_item = QGraphicsPathItem()
                    self.temp_item.setPen(pen)
                    self.temp_item.setData(1, self.current_tool)
                    self.scene.addItem(self.temp_item)
                return
            
            if self.current_tool == "dimension":
                if self.dimension_stage == 0:
                    self.start_point = pos
                    unit = "mm"
                    main_win = self.window()
                    if hasattr(main_win, "project"):
                        unit = main_win.project.unit
                    
                    self.temp_item = DimensionItem(self.start_point, self.start_point, unit=unit, offset=0)
                    self.temp_item.setData(1, "dimension")
                    self.scene.addItem(self.temp_item)
                    self.dimension_stage = 1
                elif self.dimension_stage == 1:
                    self.temp_item.set_p2(pos)
                    self.dimension_stage = 2
                elif self.dimension_stage == 2:
                    # Final click sets offset
                    self.shape_added.emit(self.temp_item)
                    self.temp_item = None
                    self.dimension_stage = 0
                return

            self.start_point = pos
            if self.current_tool == "line":
                self.temp_item = QGraphicsLineItem()
            elif self.current_tool == "rect":
                self.temp_item = QGraphicsRectItem()
            elif self.current_tool == "circle" or self.current_tool == "ellipse":
                self.temp_item = QGraphicsEllipseItem()
            elif self.current_tool == "arc":
                self.temp_item = QGraphicsPathItem()
            
            if self.temp_item:
                self.temp_item.setPen(pen)
                self.temp_item.setFlag(self.temp_item.GraphicsItemFlag.ItemIsSelectable, True)
                self.temp_item.setFlag(self.temp_item.GraphicsItemFlag.ItemIsMovable, True)
                self.temp_item.setData(1, self.current_tool)
                self.scene.addItem(self.temp_item)
        elif event.button() == Qt.MouseButton.RightButton and self.current_tool == "polyline":
            if len(self.polyline_points) > 1:
                self.shape_added.emit(self.temp_item)
            self.polyline_points = []
            self.temp_item = None
        elif event.button() == Qt.MouseButton.MiddleButton:
            self.panning = True
            self.last_mouse_pos = event.position().toPoint()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif event.button() == Qt.MouseButton.LeftButton and (self.current_tool == "select" or self.current_tool is None):
            # Only start selection if not clicking on an item
            if not self.scene.itemAt(self.mapToScene(event.position().toPoint()), self.transform()):
                self.selection_start = self.mapToScene(event.position().toPoint())
                self.selection_box = QRectF(self.selection_start, self.selection_start)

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
        current_point = self.mapToScene(event.position().toPoint())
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
            
            elif self.current_tool is None or self.current_tool == "select":
                item = self.scene.itemAt(current_point, self.transform())
                
                # Restore previous hovered item if different
                if hasattr(self, 'hovered_item') and self.hovered_item and self.hovered_item != item:
                    # Restore original pen
                    if hasattr(self.hovered_item, 'orig_pen'):
                        self.hovered_item.setPen(self.hovered_item.orig_pen)
                    self.hovered_item = None
                
                if item and not isinstance(item, (QGraphicsTextItem,)):
                    # Check if it's a selectable shape (has data)
                    if item.data(0):
                        if not hasattr(self, 'hovered_item') or self.hovered_item != item:
                            self.hovered_item = item
                            self.hovered_item.orig_pen = item.pen()
                            
                            # Thicker, brighter pen for highlight
                            highlight_pen = QPen(item.pen())
                            highlight_pen.setWidth(highlight_pen.width() + 2)
                            # highlight_pen.setColor(QColor("#00aaff")) # Azure highlight
                            # Keep Original Color but brighter? Or just thicker
                            item.setPen(highlight_pen)

        self.viewport().update()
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
                # Blue Window (Contained)
                mode = Qt.ItemSelectionMode.ContainsItemShape
            else:
                # Green Crossing (Intersects)
                mode = Qt.ItemSelectionMode.IntersectsItemShape
            
            path = QPainterPath()
            path.addRect(rect)
            # PySide6 requires selectionOperation if mode is provided
            self.scene.setSelectionArea(path, Qt.ItemSelectionOperation.ReplaceSelection, mode)
            
            self.selection_start = None
            self.selection_box = None
            self.current_mouse_scene_pos = None
            self.viewport().update()

        if self.current_tool in ["line", "rect", "circle", "ellipse", "arc"] and self.start_point and self.temp_item:
            self.shape_added.emit(self.temp_item)
            self.temp_item = None
            self.start_point = None
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event: QKeyEvent):
        if event.key() in [Qt.Key.Key_Return, Qt.Key.Key_Enter]:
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

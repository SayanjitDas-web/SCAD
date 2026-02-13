import sys
import json
import os
import uuid
import math
from PySide6.QtWidgets import (QMainWindow, QToolBar, QStatusBar, QVBoxLayout, 
                             QWidget, QDockWidget, QListWidget, QListWidgetItem, QFileDialog, 
                             QMessageBox, QInputDialog, QGraphicsLineItem, 
                             QGraphicsRectItem, QGraphicsEllipseItem, QGraphicsPathItem, QLineEdit,
                             QLabel, QHBoxLayout, QPushButton, QStackedWidget, QStyle, QComboBox,
                             QGraphicsItemGroup, QDialog, QFormLayout, QSpinBox, QDoubleSpinBox,
                             QMenu, QWidgetAction, QCheckBox)
from PySide6.QtGui import QAction, QIcon, QPen, QFont, QPainter, QColor, QPixmap, QPainterPath, QTransform
from PySide6.QtCore import Qt, QSize, QPointF, QRectF
from app.units import UnitFormat, AngleFormat, UnitEngine
import qdarkstyle

from app.canvas import CADCanvas, DimensionItem
from app.models import Project, Line, Rectangle, Circle, Ellipse, Arc, Polyline, DimensionLine
from app.ribbon import RibbonWidget
from app.database import Database
from app.home_screen import HomeScreen
from app.properties_panel import PropertiesPanel
from app.layer_panel import LayerPanel
from app.settings_dialog import CursorSettingsDialog
from app.precision_dialogs import ShapeDimensionDialog
from app.undo_redo import (UndoStack, AddShapeCommand, DeleteShapesCommand,
                           ModifyShapeCommand, GroupShapesCommand, UngroupShapesCommand,
                           ReplaceShapesCommand)
from app.snap_engine import SnapType, SNAP_LABELS
from app.snap_settings_dialog import SnapSettingsDialog
from app.ai_panel import AIChatPanel
from app.library_panel import BlockLibraryPanel

class UnitsSettingsDialog(QDialog):
    def __init__(self, project, parent=None):
        super().__init__(parent)
        self.project = project
        self.setWindowTitle("Drawing Units")
        self.setMinimumWidth(350)
        
        self.layout = QVBoxLayout(self)
        self.form = QFormLayout()
        
        # Length Units
        self.len_format_combo = QComboBox()
        self.len_format_combo.addItem("Decimal", UnitFormat.DECIMAL.value)
        self.len_format_combo.addItem("Architectural", UnitFormat.ARCHITECTURAL.value)
        self.len_format_combo.addItem("Engineering", UnitFormat.ENGINEERING.value)
        self.len_format_combo.addItem("Fractional", UnitFormat.FRACTIONAL.value)
        self.len_format_combo.addItem("Scientific", UnitFormat.SCIENTIFIC.value)
        self.len_format_combo.setCurrentIndex(self.len_format_combo.findData(project.linear_unit_format))
        
        self.len_prec_combo = QComboBox()
        self.update_prec_list(project.linear_unit_format)
        
        self.form.addRow("Length Format:", self.len_format_combo)
        self.form.addRow("Precision:", self.len_prec_combo)
        
        self.len_format_combo.currentIndexChanged.connect(self.on_format_changed)
        
        # Angle Units
        self.angle_format_combo = QComboBox()
        self.angle_format_combo.addItem("Decimal Degrees", AngleFormat.DECIMAL_DEGREES.value)
        self.angle_format_combo.addItem("Deg/Min/Sec", AngleFormat.DEG_MIN_SEC.value)
        self.angle_format_combo.addItem("Grads", AngleFormat.GRADS.value)
        self.angle_format_combo.addItem("Radians", AngleFormat.RADIANS.value)
        self.angle_format_combo.setCurrentIndex(self.angle_format_combo.findData(project.angle_unit_format))
        
        self.angle_prec_combo = QComboBox()
        for i in range(9): self.angle_prec_combo.addItem(f"0.{'0'*i}")
        self.angle_prec_combo.setCurrentIndex(project.angle_precision)
        
        self.form.addRow("Angle Format:", self.angle_format_combo)
        self.form.addRow("Angle Precision:", self.angle_prec_combo)
        
        self.layout.addLayout(self.form)
        
        # Sample Box
        self.sample_label = QLabel("Sample:\nLength: --\nAngle: --")
        self.sample_label.setStyleSheet("background: #333; padding: 10px; border: 1px solid #555;")
        self.layout.addWidget(self.sample_label)
        
        # Buttons
        self.btns = QHBoxLayout()
        self.ok_btn = QPushButton("OK")
        self.cancel_btn = QPushButton("Cancel")
        self.btns.addStretch()
        self.btns.addWidget(self.ok_btn)
        self.btns.addWidget(self.cancel_btn)
        self.layout.addLayout(self.btns)
        
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)
        self.update_sample()
        
        self.len_format_combo.currentIndexChanged.connect(self.update_sample)
        self.len_prec_combo.currentIndexChanged.connect(self.update_sample)
        self.angle_format_combo.currentIndexChanged.connect(self.update_sample)
        self.angle_prec_combo.currentIndexChanged.connect(self.update_sample)

    def on_format_changed(self):
        fmt = self.len_format_combo.currentData()
        self.update_prec_list(fmt)
        self.update_sample()

    def update_prec_list(self, fmt):
        self.len_prec_combo.clear()
        if fmt in [UnitFormat.ARCHITECTURAL.value, UnitFormat.FRACTIONAL.value]:
            for i in range(1, 9):
                self.len_prec_combo.addItem(f"1/{2**i}\"", i)
        else:
            for i in range(9):
                self.len_prec_combo.addItem(f"0.{'0'*i}", i)
        
        # Try to restore precision if possible
        idx = self.len_prec_combo.findData(self.project.linear_precision)
        if idx >= 0: self.len_prec_combo.setCurrentIndex(idx)
        else: self.len_prec_combo.setCurrentIndex(min(2, self.len_prec_combo.count()-1))

    def update_sample(self):
        l_fmt_raw = self.len_format_combo.currentData()
        if l_fmt_raw is None: return
        l_fmt = UnitFormat(l_fmt_raw)
        l_prec = self.len_prec_combo.currentData()
        if l_prec is None: l_prec = 2
        
        a_fmt_raw = self.angle_format_combo.currentData()
        if a_fmt_raw is None: return
        a_fmt = AngleFormat(a_fmt_raw)
        a_prec = self.angle_prec_combo.currentIndex()
        
        l_str = UnitEngine.format_length(18.5, l_fmt, l_prec, self.project.unit)
        a_str = UnitEngine.format_angle(45.1234, a_fmt, a_prec)
        self.sample_label.setText(f"Sample:\nLength: {l_str}\nAngle: {a_str}")

    def get_settings(self):
        return {
            "linear_format": self.len_format_combo.currentData(),
            "linear_precision": self.len_prec_combo.currentData(),
            "angle_format": self.angle_format_combo.currentData(),
            "angle_precision": self.angle_prec_combo.currentIndex()
        }

class ArrayDialog(QDialog):
    def __init__(self, parent=None, is_polar=False):
        super().__init__(parent)
        self.setWindowTitle("Rectangular Array" if not is_polar else "Polar Array")
        self.layout = QVBoxLayout(self)
        self.form = QFormLayout()
        self.is_polar = is_polar
        
        if not is_polar:
            self.rows = QSpinBox()
            self.rows.setRange(1, 100)
            self.rows.setValue(2)
            self.cols = QSpinBox()
            self.cols.setRange(1, 100)
            self.cols.setValue(2)
            self.row_spacing = QDoubleSpinBox()
            self.row_spacing.setRange(-10000, 10000)
            self.row_spacing.setValue(50)
            self.col_spacing = QDoubleSpinBox()
            self.col_spacing.setRange(-10000, 10000)
            self.col_spacing.setValue(50)
            
            self.form.addRow("Rows:", self.rows)
            self.form.addRow("Columns:", self.cols)
            self.form.addRow("Row Spacing:", self.row_spacing)
            self.form.addRow("Col Spacing:", self.col_spacing)
        else:
            self.count = QSpinBox()
            self.count.setRange(2, 360)
            self.count.setValue(6)
            
            self.center_x = QDoubleSpinBox()
            self.center_x.setRange(-10000, 10000)
            self.center_x.setDecimals(2)
            self.center_y = QDoubleSpinBox()
            self.center_y.setRange(-10000, 10000)
            self.center_y.setDecimals(2)
            
            self.radius = QDoubleSpinBox()
            self.radius.setRange(1, 10000)
            self.radius.setValue(100)
            self.radius.setDecimals(2)
            
            # Equal spacing checkbox
            from PySide6.QtWidgets import QCheckBox
            self.equal_spacing = QCheckBox("360° Equal Spacing")
            self.equal_spacing.setChecked(True)
            self.equal_spacing.toggled.connect(self.on_equal_spacing_toggled)
            
            self.total_angle = QDoubleSpinBox()
            self.total_angle.setRange(-360, 360)
            self.total_angle.setValue(360)
            self.total_angle.setEnabled(False)
            
            self.form.addRow("Number of items:", self.count)
            self.form.addRow("Center X:", self.center_x)
            self.form.addRow("Center Y:", self.center_y)
            self.form.addRow("Radius:", self.radius)
            self.form.addRow(self.equal_spacing)
            self.form.addRow("Total Angle:", self.total_angle)

        self.layout.addLayout(self.form)
        
        # Buttons
        self.btns = QHBoxLayout()
        self.ok_btn = QPushButton("OK")
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn = QPushButton("Cancel")
        self.cancel_btn.clicked.connect(self.reject)
        self.btns.addWidget(self.ok_btn)
        self.btns.addWidget(self.cancel_btn)
        self.layout.addLayout(self.btns)
    
    def on_equal_spacing_toggled(self, checked):
        """Enable/disable total angle based on equal spacing checkbox."""
        if hasattr(self, 'total_angle'):
            if checked:
                self.total_angle.setValue(360)
                self.total_angle.setEnabled(False)
            else:
                self.total_angle.setEnabled(True)

    def get_values(self):
        if not self.is_polar:
            return {
                "rows": self.rows.value(),
                "cols": self.cols.value(),
                "row_spacing": self.row_spacing.value(),
                "col_spacing": self.col_spacing.value()
            }
        else:
            return {
                "count": self.count.value(),
                "center_x": self.center_x.value(),
                "center_y": self.center_y.value(),
                "radius": self.radius.value(),
                "total_angle": self.total_angle.value()
            }

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Python 2D CAD Tool")
        self.resize(1200, 800)
        self.setMinimumSize(1000, 600)
        self.setMaximumSize(1920, 1080)
        
        self.db = Database()
        self.project = Project(name="Untitled Project")
        self.current_project_path = None
        
        # Undo/Redo Stack
        self.undo_stack = UndoStack(self)
        self.undo_stack.index_changed.connect(self._update_undo_redo_state)
        
        # Properties Panel
        self.props_panel = PropertiesPanel()
        self.props_panel.property_changed.connect(self.on_property_changed)
        
        # Layer Panel
        self.layer_panel = LayerPanel()
        self.layer_panel.layer_changed.connect(self.on_layer_config_changed)
        self.layer_panel.active_layer_changed.connect(self.on_active_layer_changed)
        
        # Stacked Widget for View Switching
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        
        # 1. Home Screen
        self.home_screen = HomeScreen(self.db)
        self.home_screen.new_project_requested.connect(self.new_project)
        self.home_screen.project_selected.connect(self.load_project_by_path)
        self.home_screen.project_deleted.connect(self.delete_project_record)
        self.home_screen.resume_btn.clicked.connect(self.show_editor)
        self.home_screen.open_btn.clicked.connect(self.load_project)
        self.stack.addWidget(self.home_screen)
        
        # 2. Editor Screen
        self.editor_container = QWidget()
        self.editor_layout = QVBoxLayout(self.editor_container)
        self.editor_layout.setContentsMargins(0, 0, 0, 0)
        self.editor_layout.setSpacing(0)
        
        self.ribbon = RibbonWidget()
        self.editor_layout.addWidget(self.ribbon, 0)
        
        self.canvas = CADCanvas()
        self.canvas.project = self.project # Inject project for advanced tools (Snap/Trim)
        self.canvas.shape_added.connect(self.on_shape_added)
        self.canvas.mouse_moved.connect(self.update_coords)
        self.canvas.selection_changed.connect(self.on_canvas_selection_changed)
        self.canvas.shape_deleted.connect(self.on_shape_deleted)
        self.canvas.trim_requested.connect(self.on_trim_requested)
        self.canvas.extend_requested.connect(self.on_extend_requested)
        self.editor_layout.addWidget(self.canvas, 1)
        
        self.setup_sidebar()
        self.setup_layer_dock()
        self.setup_command_line()
        self.setup_status_bar_widgets()
        self.stack.addWidget(self.editor_container)
        
        # Initial UI Setup
        self.create_actions()
        self.setup_menubar()
        self.setup_status_bar()
        self.setup_ribbon_content()
        self.layer_panel.set_project(self.project)
        
        # Connect sidebar selection to canvas
        self.list_widget.itemSelectionChanged.connect(self.on_sidebar_selection_changed)
        
        self.setStyleSheet(qdarkstyle.load_stylesheet_pyside6())

    def create_actions(self):
        # File Actions
        self.new_act = QAction("&New Project", self)
        self.new_act.setShortcut("Ctrl+N")
        self.new_act.triggered.connect(self.new_project)
        
        self.save_act = QAction("&Save Project", self)
        self.save_act.setShortcut("Ctrl+S")
        self.save_act.triggered.connect(self.save_project)
        
        self.save_as_act = QAction("Save Project &As...", self)
        self.save_as_act.setShortcut("Ctrl+Shift+S")
        self.save_as_act.triggered.connect(self.save_project_as)
        
        self.load_act = QAction("&Load Project", self)
        self.load_act.setShortcut("Ctrl+O")
        self.load_act.triggered.connect(self.load_project)
        
        self.export_dxf_act = QAction("&Export to DXF...", self)
        self.export_dxf_act.setShortcut("Ctrl+E")
        self.export_dxf_act.triggered.connect(self.on_export_dxf)
        
        self.exit_act = QAction("E&xit", self)
        self.exit_act.setShortcut("Alt+F4")
        self.exit_act.triggered.connect(self.close)
        
        self.home_act = QAction("&Home Screen", self)
        self.home_act.setShortcut("Ctrl+H")
        self.home_act.triggered.connect(self.show_home)

        # Tool Actions
        self.select_act = QAction("Select", self)
        self.select_act.setShortcut("S")
        self.select_act.triggered.connect(lambda: self.activate_tool("select"))
        
        self.line_act = QAction("Line", self)
        self.line_act.setShortcut("L")
        self.line_act.triggered.connect(lambda: self.activate_tool("line"))
        
        self.rect_act = QAction("Rectangle", self)
        self.rect_act.setShortcut("R")
        self.rect_act.triggered.connect(lambda: self.activate_tool("rect"))
        
        self.ellipse_act = QAction("Ellipse", self)
        self.ellipse_act.setShortcut("E")
        self.ellipse_act.triggered.connect(lambda: self.activate_tool("ellipse"))
        
        self.arc_act = QAction("Arc", self)
        self.arc_act.setShortcut("A")
        self.arc_act.triggered.connect(lambda: self.activate_tool("arc"))
        
        self.dim_act = QAction("Dimension", self)
        self.dim_act.triggered.connect(lambda: self.activate_tool("dimension"))
        
        self.poly_act = QAction("Polyline", self)
        self.poly_act.setShortcut("P")
        self.poly_act.triggered.connect(lambda: self.activate_tool("polyline"))
        
        self.circle_act = QAction("Circle", self)
        self.circle_act.setShortcut("C")
        self.circle_act.triggered.connect(lambda: self.activate_tool("circle"))
        
        self.pan_act = QAction("Pan", self)
        self.pan_act.setShortcut("Shift+P")
        self.pan_act.triggered.connect(lambda: self.canvas.set_tool("pan"))
        
        self.delete_act = QAction("Delete", self)
        self.delete_act.triggered.connect(self.delete_selected)

        # Group Actions
        self.group_act = QAction("Group", self)
        self.group_act.setShortcut("Ctrl+G")
        self.group_act.triggered.connect(self.group_selected)
        
        self.ungroup_act = QAction("Ungroup", self)
        self.ungroup_act.setShortcut("Ctrl+Shift+G")
        self.ungroup_act.triggered.connect(self.ungroup_selected)

        self.make_block_act = QAction("Create Block", self)
        self.make_block_act.triggered.connect(self.on_make_block)
        
        self.insert_block_act = QAction("Insert Block", self)
        self.insert_block_act.triggered.connect(self.on_insert_block)

        self.rect_array_act = QAction("Rectangular Array", self)
        self.rect_array_act.triggered.connect(self.on_rectangular_array)
        
        self.polar_array_act = QAction("Polar Array", self)
        self.polar_array_act.triggered.connect(self.on_polar_array)

        self.eraser_act = QAction("Eraser", self)
        self.eraser_act.setShortcut("E")
        self.eraser_act.triggered.connect(lambda: self.canvas.set_tool("eraser"))

        self.trim_act = QAction("Trim", self)
        self.trim_act.setShortcut("TR")
        self.trim_act.triggered.connect(lambda: self.canvas.set_tool("trim"))
        
        self.extend_act = QAction("Extend", self)
        self.extend_act.setShortcut("EX")
        self.extend_act.triggered.connect(lambda: self.canvas.set_tool("extend"))

        self.copy_act = QAction("Copy", self)
        self.copy_act.setShortcut("CO")
        self.copy_act.triggered.connect(lambda: self.activate_tool("copy"))
        
        self.mirror_act = QAction("Mirror", self)
        self.mirror_act.setShortcut("MI")
        self.mirror_act.triggered.connect(lambda: self.activate_tool("mirror"))
        
        self.offset_act = QAction("Offset", self)
        self.offset_act.setShortcut("O")
        self.offset_act.triggered.connect(lambda: self.activate_tool("offset"))

        self.move_act = QAction("Move", self)
        self.move_act.setShortcut("M")
        self.move_act.triggered.connect(lambda: self.activate_tool("move"))

        self.scale_act = QAction("Scale", self)
        self.scale_act.setShortcut("SC")
        self.scale_act.triggered.connect(lambda: self.activate_tool("scale"))

        # Snap Actions
        self.osnap_act = QAction("OSNAP", self)
        self.osnap_act.setCheckable(True)
        self.osnap_act.setChecked(True)
        self.osnap_act.setShortcut("F3")
        self.osnap_act.triggered.connect(self.toggle_osnap)
        
        self.snap_settings_act = QAction("Snap Settings", self)
        self.snap_settings_act.triggered.connect(self.open_snap_settings)

        # Undo/Redo Actions
        self.undo_act = QAction("&Undo", self)
        self.undo_act.setShortcut("Ctrl+Z")
        self.undo_act.triggered.connect(self.undo_stack.undo)
        self.undo_act.setEnabled(False)
        
        self.redo_act = QAction("&Redo", self)
        self.redo_act.setShortcut("Ctrl+Shift+Z")
        self.redo_act.triggered.connect(self.undo_stack.redo)
        self.redo_act.setEnabled(False)

        # View Actions
        self.zoom_in_act = QAction("Zoom In", self)
        self.zoom_in_act.triggered.connect(self.canvas.zoom_in)
        
        self.zoom_out_act = QAction("Zoom Out", self)
        self.zoom_out_act.triggered.connect(self.canvas.zoom_out)
        
        self.zoom_extents_act = QAction("Zoom Extents", self)
        self.zoom_extents_act.triggered.connect(self.canvas.zoom_extents)
        
        self.grid_act = QAction("Grid", self)
        self.grid_act.setCheckable(True)
        self.grid_act.setChecked(True)
        self.grid_act.triggered.connect(self.canvas.toggle_grid_display)

        self.browser_act = self.browser_dock.toggleViewAction()
        self.browser_act.setText("Project Browser")
        self.browser_act.setShortcut("Ctrl+B")

        self.props_act = self.props_dock.toggleViewAction()
        self.props_act.setText("Properties")
        self.props_act.setShortcut("Ctrl+I")

    def setup_menubar(self):
        menubar = self.menuBar()
        menubar.clear()
        
        # File Menu
        file_menu = menubar.addMenu("&File")
        file_menu.addAction(self.home_act)
        file_menu.addSeparator()
        file_menu.addAction(self.new_act)
        file_menu.addAction(self.save_act)
        file_menu.addAction(self.save_as_act)
        file_menu.addAction(self.load_act)
        file_menu.addAction(self.export_dxf_act)
        file_menu.addSeparator()
        file_menu.addAction(self.exit_act)
        
        # Edit Menu
        edit_menu = menubar.addMenu("&Edit")
        edit_menu.addAction(self.undo_act)
        edit_menu.addAction(self.redo_act)
        edit_menu.addSeparator()
        edit_menu.addAction(self.delete_act)
        
        # Draw Menu
        draw_menu = menubar.addMenu("&Draw")
        draw_menu.addAction(self.line_act)
        draw_menu.addAction(self.rect_act)
        draw_menu.addAction(self.poly_act)
        draw_menu.addAction(self.circle_act)
        draw_menu.addAction(self.ellipse_act)
        draw_menu.addAction(self.arc_act)
        draw_menu.addAction(self.dim_act)
        
        # View Menu
        view_menu = menubar.addMenu("&View")
        view_menu.addAction(self.pan_act)
        view_menu.addSeparator()
        view_menu.addAction(self.browser_act)
        view_menu.addAction(self.props_act)
        view_menu.addAction(self.layer_dock.toggleViewAction())

    def create_custom_icon(self, kind):
        pixmap = QPixmap(QSize(64, 64))
        pixmap.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pixmap)
        if not painter.isActive():
            return QIcon()
            
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        pen = QPen(QColor("#ffffff"), 3)
        painter.setPen(pen)
        
        if kind == "Line":
            painter.drawLine(10, 54, 54, 10)
        elif kind == "Rectangle":
            painter.drawRect(12, 12, 40, 40)
        elif kind == "Circle":
            painter.drawEllipse(12, 12, 40, 40)
        elif kind == "Select":
            # Arrow
            painter.drawLine(15, 15, 15, 45)
            painter.drawLine(15, 15, 40, 30)
            painter.drawLine(15, 45, 40, 30)
        elif kind == "Pan":
            # Hand shape skeleton
            painter.drawEllipse(22, 10, 20, 20)
            painter.drawLine(32, 30, 32, 50)
        elif kind == "Delete":
            painter.drawLine(15, 15, 49, 49)
            painter.drawLine(49, 15, 15, 49)
            painter.drawRect(15, 15, 34, 34)
        elif kind == "New Project":
            painter.drawRect(15, 10, 34, 44)
            painter.drawLine(35, 10, 49, 24)
        elif kind == "Dimension":
            painter.drawLine(10, 50, 54, 10)
            painter.drawLine(10, 45, 10, 55)
            painter.drawLine(54, 5, 54, 15)
            painter.drawText(20, 25, "1.0")
        elif kind == "Save Project":
            painter.drawRect(12, 12, 40, 40)
            painter.drawRect(22, 12, 20, 15)
        elif kind == "Load Project":
            painter.drawRect(10, 20, 44, 34)
            painter.drawLine(10, 20, 25, 10)
            painter.drawLine(25, 10, 40, 20)
        elif kind == "Home Screen":
            painter.drawLine(10, 32, 32, 10)
            painter.drawLine(32, 10, 54, 32)
            painter.drawRect(18, 32, 28, 22)
        elif kind == "Project Browser":
            painter.drawRect(10, 10, 44, 44)
            painter.drawLine(10, 20, 54, 20)
            painter.drawLine(25, 20, 25, 54)
        elif kind == "Ellipse":
            painter.drawEllipse(10, 20, 44, 24)
        elif kind == "Arc":
            painter.drawArc(10, 10, 44, 44, 30*16, 120*16)
        elif kind == "Polyline":
            painter.drawLine(10, 50, 20, 10)
            painter.drawLine(20, 10, 40, 40)
            painter.drawLine(40, 40, 50, 20)
        elif kind == "Zoom In":
            painter.drawEllipse(15, 15, 30, 30)
            painter.drawLine(40, 40, 55, 55)
            painter.drawLine(30, 22, 30, 38)
            painter.drawLine(22, 30, 38, 30)
        elif kind == "Zoom Out":
            painter.drawEllipse(15, 15, 30, 30)
            painter.drawLine(40, 40, 55, 55)
            painter.drawLine(22, 30, 38, 30)
        elif kind == "Zoom Extents":
            painter.drawEllipse(15, 15, 30, 30)
            painter.drawRect(8, 8, 48, 48)
        elif kind == "Grid":
            for i in range(10, 60, 15):
                painter.drawLine(10, i, 54, i)
                painter.drawLine(i, 10, i, 54)
        elif kind == "Group":
            painter.drawRect(15, 15, 20, 20)
            painter.drawRect(30, 30, 20, 20)
            painter.setPen(QPen(QColor("#0078d4"), 1, Qt.PenStyle.DashLine))
            painter.drawRect(12, 12, 40, 40)
        elif kind == "Ungroup":
            painter.setPen(QPen(QColor("#888"), 1, Qt.PenStyle.DashLine))
            painter.drawRect(12, 12, 40, 40)
            painter.setPen(QPen(QColor("#fff"), 2))
            painter.drawRect(15, 15, 20, 20)
            painter.drawRect(30, 30, 20, 20)
        elif kind == "Layers":
            painter.drawRect(10, 10, 30, 10)
            painter.drawRect(15, 25, 30, 10)
            painter.drawRect(20, 40, 30, 10)
        elif kind == "Create Block":
            painter.drawRect(10, 10, 30, 30)
            painter.setPen(QPen(QColor("#0f0"), 2))
            painter.drawText(QRectF(10, 10, 30, 30), Qt.AlignmentFlag.AlignCenter, "B")
        elif kind == "Insert Block":
            painter.drawRect(10, 10, 30, 30)
            painter.setPen(QPen(QColor("#0ff"), 1))
            painter.drawLine(10, 25, 40, 25)
            painter.drawLine(25, 10, 25, 40)
        elif kind == "Eraser":
            # Draw eraser shape
            painter.setBrush(QColor("#ff88aa"))
            painter.setPen(QPen(QColor("#fff"), 2))
            painter.drawRect(20, 15, 25, 18)
            # Motion lines
            painter.setPen(QPen(QColor("#888"), 1))
            painter.drawLine(12, 40, 18, 34)
            painter.drawLine(14, 44, 20, 38)
            painter.drawLine(16, 48, 22, 42)
        elif kind == "Trim":
            # Scissor-like or line cut
            painter.setPen(QPen(QColor("#fff"), 2))
            painter.drawLine(10, 10, 10, 54) # Vertical line
            painter.drawLine(40, 32, 54, 32) # Horizontal line to cut
            painter.setPen(QPen(QColor("#ff5555"), 2, Qt.PenStyle.DashLine))
            painter.drawLine(12, 32, 38, 32) # Dashed cut part
            # Scissor icon
            painter.setPen(QPen(QColor("#ddd"), 2))
            painter.drawLine(30, 20, 40, 44)
            painter.drawLine(40, 20, 30, 44)
            painter.drawLine(30, 20, 40, 44)
            painter.drawLine(40, 20, 30, 44)
        elif kind == "Extend":
            # Extend icon: Line extending to a boundary
            painter.setPen(QPen(QColor("#fff"), 2))
            painter.drawLine(48, 10, 48, 54) # Boundary
            painter.drawLine(10, 32, 40, 32) # Line
            painter.setPen(QPen(QColor("#0088ff"), 2, Qt.PenStyle.DashLine))
            painter.drawLine(40, 32, 48, 32) # Extension
            # Arrow head
            painter.drawLine(40, 32, 35, 27)
            painter.drawLine(40, 32, 35, 37)
        elif kind == "Undo":
            painter.drawArc(15, 15, 34, 34, 30*16, 260*16)
            # Arrow pointing left
            painter.drawLine(15, 30, 22, 22)
            painter.drawLine(15, 30, 24, 34)
        elif kind == "Redo":
            painter.drawArc(15, 15, 34, 34, -110*16, 260*16)
            # Arrow pointing right
            painter.drawLine(49, 30, 42, 22)
            painter.drawLine(49, 30, 40, 34)
        elif kind == "Snap Settings" or kind == "Settings":
            # Magnet shape
            painter.drawArc(15, 10, 34, 34, 0, 180*16)
            painter.drawLine(15, 27, 15, 50)
            painter.drawLine(49, 27, 49, 50)
        elif kind == "Snap On":
            # Magnet with a green check or just bright magnet
            painter.setPen(QPen(QColor("#00ff00"), 3))
            painter.drawArc(15, 10, 34, 34, 0, 180*16)
            painter.drawLine(15, 27, 15, 50)
            painter.drawLine(49, 27, 49, 50)
        elif kind == "Snap Off":
            # Magnet with a red X or faded
            painter.setPen(QPen(QColor("#666666"), 3))
            painter.drawArc(15, 10, 34, 34, 0, 180*16)
            painter.drawLine(15, 27, 15, 50)
            painter.drawLine(49, 27, 49, 50)
            painter.setPen(QPen(QColor("#ff0000"), 2))
            painter.drawLine(15, 15, 49, 50)
        elif kind == "Copy":
            painter.drawRect(15, 15, 25, 25)
            painter.setPen(QPen(QColor("#00ff00"), 2, Qt.PenStyle.DashLine))
            painter.drawRect(25, 25, 25, 25)
        elif kind == "Mirror":
            painter.setPen(QPen(QColor("#ffaa00"), 2, Qt.PenStyle.DashLine))
            painter.drawLine(32, 10, 32, 54) # Axis
            painter.setPen(QPen(QColor("#ffffff"), 2))
            painter.drawLine(15, 32, 25, 32)
            painter.drawLine(49, 32, 39, 32)
        elif kind == "Offset":
            painter.drawArc(15, 15, 34, 34, 0, 180*16)
            painter.drawArc(22, 22, 20, 20, 0, 180*16)
        elif kind == "Move":
            # 4-way arrow
            painter.drawLine(32, 15, 32, 49)
            painter.drawLine(15, 32, 49, 32)
            # heads
            painter.drawLine(32, 15, 27, 20); painter.drawLine(32, 15, 37, 20)
            painter.drawLine(32, 49, 27, 44); painter.drawLine(32, 49, 37, 44)
        elif kind == "Scale":
            # Scale icon: Small square and large square
            painter.drawRect(12, 32, 20, 20)
            painter.setPen(QPen(QColor("#0078d4"), 2, Qt.PenStyle.DashLine))
            painter.drawRect(12, 12, 40, 40)
            # Arrow from small to large
            painter.setPen(QPen(QColor("#0f0"), 2))
            painter.drawLine(25, 35, 45, 15)
            painter.drawLine(45, 15, 38, 15); painter.drawLine(45, 15, 45, 22)
        elif kind == "Export DXF":
            painter.drawRect(12, 12, 40, 40)
            painter.drawLine(20, 12, 20, 25)
            painter.drawLine(44, 12, 44, 25)
            # Arrow pointing out
            painter.setPen(QPen(QColor("#00ff00"), 3))
            painter.drawLine(32, 32, 54, 32)
            painter.drawLine(54, 32, 48, 26)
            painter.drawLine(54, 32, 48, 38)
            
        painter.end()
        return QIcon(pixmap)

    def _connect_ribbon_btn(self, btn, action):
        btn.clicked.connect(lambda checked=False, a=action: a.trigger())

    def setup_ribbon_content(self):
        # Tools with custom icons
        icons = {
            "Line": self.create_custom_icon("Line"),
            "Rectangle": self.create_custom_icon("Rectangle"),
            "Circle": self.create_custom_icon("Circle"),
            "Select": self.create_custom_icon("Select"),
            "Pan": self.create_custom_icon("Pan"),
            "Delete": self.create_custom_icon("Delete"),
            "New Project": self.create_custom_icon("New Project"),
            "Save Project": self.create_custom_icon("Save Project"),
            "Load Project": self.create_custom_icon("Load Project"),
            "Home Screen": self.create_custom_icon("Home Screen"),
            "Project Browser": self.create_custom_icon("Project Browser"),
            "Polyline": self.create_custom_icon("Polyline"),
            "Ellipse": self.create_custom_icon("Ellipse"),
            "Arc": self.create_custom_icon("Arc"),
            "Dimension": self.create_custom_icon("Dimension"),
            "Zoom In": self.create_custom_icon("Zoom In"),
            "Zoom Out": self.create_custom_icon("Zoom Out"),
            "Zoom Extents": self.create_custom_icon("Zoom Extents"),
            "Grid": self.create_custom_icon("Grid"),
            "Group": self.create_custom_icon("Group"),
            "Ungroup": self.create_custom_icon("Ungroup"),
            "Layers": self.create_custom_icon("Layers"),
            "Snap On": self.create_custom_icon("Snap On"),
            "Settings": self.create_custom_icon("Settings"),
            "Create Block": self.create_custom_icon("Create Block"),
            "Insert Block": self.create_custom_icon("Insert Block"),
            "Rect Array": self.create_custom_icon("Rect Array"),
            "Polar Array": self.create_custom_icon("Polar Array"),
            "Polar Array": self.create_custom_icon("Polar Array"),
            "Eraser": self.create_custom_icon("Eraser"),
            "Trim": self.create_custom_icon("Trim"),
            "Extend": self.create_custom_icon("Extend"),
            "Copy": self.create_custom_icon("Copy"),
            "Mirror": self.create_custom_icon("Mirror"),
            "Offset": self.create_custom_icon("Offset"),
            "Move": self.create_custom_icon("Move"),
            "Scale": self.create_custom_icon("Scale"),
            "Export to DXF": self.create_custom_icon("Export DXF")
        }

        # Home Tab -> Draw Group
        draw_grp = self.ribbon.home_tab.add_group("Draw")
        draw_tools = [
            ("Line", self.line_act),
            ("Rectangle", self.rect_act),
            ("Polyline", self.poly_act),
            ("Circle", self.circle_act),
            ("Ellipse", self.ellipse_act),
            ("Arc", self.arc_act),
            ("Dimension", self.dim_act)
        ]
        for name, act in draw_tools:
            btn = self.ribbon.create_ribbon_button(name)
            btn.setIcon(icons.get(name, QIcon()))
            # btn.clicked.connect(lambda checked=False, a=act: a.trigger()) # Use a better connection
            self._connect_ribbon_btn(btn, act)
            draw_grp.addWidget(btn)
            
        # Home Tab -> Modify Group
        modify_grp = self.ribbon.home_tab.add_group("Modify")
        modify_tools = [
            ("Pan", self.pan_act),
            ("Delete", self.delete_act),
            ("Eraser", self.eraser_act),
            ("Trim", self.trim_act),
            ("Extend", self.extend_act),
            ("Copy", self.copy_act),
            ("Mirror", self.mirror_act),
            ("Offset", self.offset_act),
            ("Move", self.move_act),
            ("Scale", self.scale_act),
            ("Group", self.group_act),
            ("Ungroup", self.ungroup_act),
            ("Rect Array", self.rect_array_act),
            ("Polar Array", self.polar_array_act)
        ]
        for name, act in modify_tools:
            btn = self.ribbon.create_ribbon_button(name)
            btn.setIcon(icons.get(name, QIcon()))
            self._connect_ribbon_btn(btn, act)
            modify_grp.addWidget(btn)
        
        # Home Tab -> Undo/Redo Group
        undo_grp = self.ribbon.home_tab.add_group("History")
        self.undo_btn = self.ribbon.create_ribbon_button("Undo")
        self.undo_btn.setIcon(self.create_custom_icon("Undo"))
        self.undo_btn.setEnabled(False)
        self._connect_ribbon_btn(self.undo_btn, self.undo_act)
        undo_grp.addWidget(self.undo_btn)
        
        self.redo_btn = self.ribbon.create_ribbon_button("Redo")
        self.redo_btn.setIcon(self.create_custom_icon("Redo"))
        self.redo_btn.setEnabled(False)
        self._connect_ribbon_btn(self.redo_btn, self.redo_act)
        undo_grp.addWidget(self.redo_btn)

        # Home Tab -> Layers Group
        layer_grp = self.ribbon.home_tab.add_group("Layers")
        self.layer_combo = QComboBox()
        self.update_layer_combo()
        self.layer_combo.currentIndexChanged.connect(self.on_layer_combo_changed)
        self.layer_combo.setStyleSheet("color: white; background: #333; padding: 5px; min-width: 100px;")
        layer_grp.addWidget(self.layer_combo)

        # Home Tab -> Snap Group
        snap_grp = self.ribbon.home_tab.add_group("Snap")
        
        self.osnap_btn = self.ribbon.create_ribbon_button("OSNAP (F3)")
        self.osnap_btn.setCheckable(True)
        self.osnap_btn.setChecked(True)
        self.osnap_btn.setIcon(self.create_custom_icon("Snap On"))
        self.osnap_btn.clicked.connect(self.osnap_act.trigger)
        snap_grp.addWidget(self.osnap_btn)
        
        settings_btn = self.ribbon.create_ribbon_button("Settings")
        settings_btn.setIcon(self.create_custom_icon("Settings"))
        settings_btn.clicked.connect(self.snap_settings_act.trigger)
        snap_grp.addWidget(settings_btn)
        
        layer_prop_btn = self.ribbon.create_ribbon_button("Layer Props")
        layer_prop_btn.setIcon(icons.get("Layers", QIcon()))
        layer_prop_btn.clicked.connect(self.layer_dock.show)
        layer_grp.addWidget(layer_prop_btn)
            
        # Home Tab -> Blocks Group
        blocks_grp = self.ribbon.home_tab.add_group("Blocks")
        for name, act in [("Create Block", self.make_block_act), ("Insert Block", self.insert_block_act)]:
            btn = self.ribbon.create_ribbon_button(name)
            btn.setIcon(icons.get(name, QIcon()))
            self._connect_ribbon_btn(btn, act)
            blocks_grp.addWidget(btn)
        
        # Library Toggle
        self.lib_btn = self.ribbon.create_ribbon_button("Block Library")
        self.lib_btn.setCheckable(True)
        self.lib_btn.setIcon(icons.get("Insert Block", QIcon())) # Reuse icon
        self.lib_btn.clicked.connect(self.toggle_library_panel)
        blocks_grp.addWidget(self.lib_btn)
        
        # Home Tab -> AI Designer Group
        ai_grp = self.ribbon.home_tab.add_group("AI Designer")
        self.ai_toggle_btn = self.ribbon.create_ribbon_button("AI Agent")
        self.ai_toggle_btn.setCheckable(True)
        self.ai_toggle_btn.setIcon(self.create_custom_icon("AI Agent"))
        self.ai_toggle_btn.clicked.connect(self.toggle_ai_panel)
        ai_grp.addWidget(self.ai_toggle_btn)
            
        # Project Tab -> Manage Group
        proj_manage = self.ribbon.project_tab.add_group("Manage")
        project_actions = [self.home_act, self.new_act, self.save_act, self.save_as_act, self.load_act, self.export_dxf_act, self.browser_act]
        for act in project_actions:
            name = act.text().replace("&", "").replace("...", "")
            btn = self.ribbon.create_ribbon_button(name)
            btn.setIcon(icons.get(name, QIcon()))
            btn.clicked.connect(lambda checked=False, a=act: a.trigger())
            proj_manage.addWidget(btn)
            
        # Project Tab -> Units Group
        units_grp = self.ribbon.project_tab.add_group("Units")
        self.unit_combo = QComboBox()
        self.unit_combo.addItems(["mm", "cm", "m", "inch", "ft"])
        self.unit_combo.setCurrentText(self.project.unit)
        self.unit_combo.currentTextChanged.connect(self.on_unit_changed)
        self.unit_combo.setStyleSheet("color: white; background: #333; padding: 5px;")
        units_grp.addWidget(QLabel("Project Units:"))
        units_grp.addWidget(self.unit_combo)
        
        self.units_btn = QPushButton("Advanced Units...")
        self.units_btn.clicked.connect(self.open_units_settings)
        units_grp.addWidget(self.units_btn)

        # View Tab -> Zoom Group
        zoom_grp = self.ribbon.view_tab.add_group("Zoom")
        for name, act in [("Zoom In", self.zoom_in_act), ("Zoom Out", self.zoom_out_act), ("Zoom Extents", self.zoom_extents_act)]:
            btn = self.ribbon.create_ribbon_button(name)
            btn.setIcon(icons.get(name, QIcon()))
            self._connect_ribbon_btn(btn, act)
            zoom_grp.addWidget(btn)
            
        # View Tab -> Display Group
        display_grp = self.ribbon.view_tab.add_group("Display")
        
        # Grid Button
        grid_btn = self.ribbon.create_ribbon_button("Grid")
        grid_btn.setCheckable(True)
        grid_btn.setChecked(True)
        grid_btn.setIcon(icons.get("Grid", QIcon()))
        grid_btn.toggled.connect(self.grid_act.setChecked)
        grid_btn.toggled.connect(self.canvas.toggle_grid_display)
        display_grp.addWidget(grid_btn)
        
        # Snap Button
        snap_btn = self.ribbon.create_ribbon_button("Snap")
        snap_btn.setCheckable(True)
        snap_btn.setChecked(self.snap_btn.isChecked())
        snap_btn.toggled.connect(self.snap_btn.setChecked) # Sync with status bar
        display_grp.addWidget(snap_btn)
        
        # Ortho Button
        ortho_btn = self.ribbon.create_ribbon_button("Ortho")
        ortho_btn.setCheckable(True)
        ortho_btn.toggled.connect(self.ortho_btn.setChecked) # Sync with status bar
        display_grp.addWidget(ortho_btn)

        # Cursor Settings Button
        cursor_btn = self.ribbon.create_ribbon_button("Cursor")
        cursor_btn.setIcon(icons.get("Select", QIcon())) # Placeholder icon
        cursor_btn.clicked.connect(self.on_cursor_settings)
        display_grp.addWidget(cursor_btn)
        
        # View Tab -> Windows Group
        win_grp = self.ribbon.view_tab.add_group("Windows")
        browser_btn = self.ribbon.create_ribbon_button("Show Browser")
        browser_btn.setIcon(icons.get("Project Browser", QIcon()))
        browser_btn.clicked.connect(lambda: self.browser_dock.show())
        win_grp.addWidget(browser_btn)

        props_btn = self.ribbon.create_ribbon_button("Properties")
        props_btn.setIcon(icons.get("Select", QIcon())) # Using Select icon as placeholder for Properties
        props_btn.clicked.connect(lambda: self.props_dock.show())
        win_grp.addWidget(props_btn)

        lib_view_btn = self.ribbon.create_ribbon_button("Show Library")
        lib_view_btn.setIcon(icons.get("Insert Block", QIcon()))
        lib_view_btn.clicked.connect(lambda: self.library_dock.show())
        win_grp.addWidget(lib_view_btn)

    def setup_layer_dock(self):
        self.layer_dock = QDockWidget("Layers", self)
        self.layer_dock.setWidget(self.layer_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.layer_dock)
        self.layer_dock.hide()

    def update_layer_combo(self):
        if not hasattr(self, "layer_combo"): return
        self.layer_combo.blockSignals(True)
        self.layer_combo.clear()
        for layer in self.project.layers:
            self.layer_combo.addItem(layer.name, layer.id)
            if layer.id == self.project.active_layer_id:
                self.layer_combo.setCurrentIndex(self.layer_combo.count() - 1)
        self.layer_combo.blockSignals(False)

    def on_layer_combo_changed(self, index):
        if index < 0: return
        layer_id = self.layer_combo.itemData(index)
        self.project.active_layer_id = layer_id
        
        # Sync color to canvas
        layer = next((l for l in self.project.layers if l.id == layer_id), None)
        if layer:
            self.canvas.set_active_color(layer.color)
            
        self.layer_panel.refresh()

    def on_layer_config_changed(self):
        self.update_layer_combo()
        self.render_project()

    def activate_tool(self, tool_name):
        if tool_name in ["line", "rect", "circle", "ellipse", "offset"]:
            dialog = ShapeDimensionDialog(tool_name, self)
            if dialog.exec():
                dims = dialog.get_dimensions()
                if dims:
                    self.canvas.set_tool(tool_name, **dims)
                else:
                    # Manual mode selected in dialog
                    self.canvas.set_tool(tool_name)
            else:
                # Cancelled: don't change tool or go to select? 
                # Standards suggest cancelling the whole operation.
                pass
        else:
            self.canvas.set_tool(tool_name)

    def on_cursor_settings(self):
        config = self.canvas.get_cursor_config()
        dialog = CursorSettingsDialog(config, self)
        if dialog.exec():
            new_config = dialog.get_config()
            self.canvas.update_cursor_config(new_config)

    def on_active_layer_changed(self, layer_id):
        self.update_layer_combo()
        layer = next((l for l in self.project.layers if l.id == layer_id), None)
        if layer:
            self.canvas.set_active_color(layer.color)

    def group_selected(self):
        items = self.canvas.scene.selectedItems()
        if len(items) < 2:
            self.statusBar().showMessage("Select at least 2 items to group", 3000)
            return
            
        # 1. Identify unique top-level shapes in models
        shapes_to_group = []
        seen_ids = set()
        
        from app.models import Group
        
        for item in items:
            sid = item.data(0)
            gid = item.data(3)
            
            # Target ID is either the group ID (if item is in a group) or its own ID
            target_id = gid if gid else sid
            
            if target_id and target_id not in seen_ids:
                # Find the shape at the top level of the project
                shape = next((s for s in self.project.shapes if s.id == target_id), None)
                if shape:
                    shapes_to_group.append(shape)
                    seen_ids.add(target_id)
        
        if len(shapes_to_group) < 2:
            self.statusBar().showMessage("Items are already in the same group or not enough top-level items selected", 3000)
            return
            
        # 2. Create Group and push as undoable command
        new_group = Group(members=shapes_to_group, layer_id=self.project.active_layer_id)
        cmd = GroupShapesCommand(self.project, shapes_to_group, new_group, self._refresh_after_undo)
        self.undo_stack.push(cmd)
        self.statusBar().showMessage(f"Grouped {len(shapes_to_group)} top-level items", 3000)

    def on_make_block(self):
        selected_items = self.canvas.scene.selectedItems()
        if not selected_items:
            self.statusBar().showMessage("Select objects to create a block", 3000)
            return
            
        name, ok = QInputDialog.getText(self, "Create Block", "Enter Block Name:")
        if not ok or not name:
            return
            
        # 1. Determine bounding rect of items
        rect = QRectF()
        for item in selected_items:
            rect = rect.united(item.sceneBoundingRect())
        base_point = rect.center()
        
        # 2. Identify unique top-level shapes
        shapes_to_block = []
        seen_ids = set()
        
        from app.models import BlockDefinition, BlockReference
        
        for item in selected_items:
            sid = item.data(0)
            gid = item.data(3)
            target_id = gid if gid else sid
            
            if target_id and target_id not in seen_ids:
                shape = next((s for s in self.project.shapes if s.id == target_id), None)
                if shape:
                    shapes_to_block.append(shape)
                    seen_ids.add(target_id)
        
        if not shapes_to_block:
            return
            
        # 3. Create Definition
        bd = BlockDefinition(name=name, base_x=base_point.x(), base_y=base_point.y(), shapes=shapes_to_block)
        self.project.block_definitions.append(bd)
        
        # 4. Remove original shapes from Project
        for s in shapes_to_block:
            self.project.shapes.remove(s)
            
        # 5. Replace with Reference at the center
        ref = BlockReference(block_id=bd.id, x=base_point.x(), y=base_point.y(), layer_id=self.project.active_layer_id)
        self.project.shapes.append(ref)
        
        # 6. Refresh
        self.render_project()
        self.statusBar().showMessage(f"Block '{name}' created and placed", 3000)

    def on_insert_block(self):
        if not self.project.block_definitions:
            self.statusBar().showMessage("No blocks defined in this project", 3000)
            return
            
        # Select block
        names = [bd.name for bd in self.project.block_definitions]
        name, ok = QInputDialog.getItem(self, "Insert Block", "Select Block:", names, 0, False)
        if ok and name:
            bd = next((d for d in self.project.block_definitions if d.name == name), None)
            if bd:
                # Enter "insert mode" on canvas
                self.canvas.set_tool("insert_block", block_id=bd.id, layer_id=self.project.active_layer_id)
                self.statusBar().showMessage(f"Click to place block: {name}", 3000)

    def on_rectangular_array(self):
        selected_items = self.canvas.scene.selectedItems()
        if not selected_items:
            self.statusBar().showMessage("Select objects for array", 3000)
            return
            
        dlg = ArrayDialog(self, is_polar=False)
        if dlg.exec():
            vals = dlg.get_values()
            
            # Identify unique model shapes to clone
            base_shapes = self._get_selected_model_shapes(selected_items)
            if not base_shapes: return
            
            for r in range(vals["rows"]):
                for c in range(vals["cols"]):
                    if r == 0 and c == 0: continue # Skip original (we keep it)
                    
                    dx = c * vals["col_spacing"]
                    dy = r * vals["row_spacing"]
                    
                    for shape in base_shapes:
                        cloned = shape.clone()
                        self._apply_offset(cloned, dx, dy)
                        self.project.shapes.append(cloned)
            
            self.render_project()
            self.statusBar().showMessage(f"Created {vals['rows'] * vals['cols']} item array", 3000)

    def on_polar_array(self):
        selected_items = self.canvas.scene.selectedItems()
        if not selected_items:
            self.statusBar().showMessage("Select objects for array", 3000)
            return
            
        dlg = ArrayDialog(self, is_polar=True)
        # Default center at origin (0,0) 
        dlg.center_x.setValue(0)
        dlg.center_y.setValue(0)
        
        if dlg.exec():
            vals = dlg.get_values()
            base_shapes = self._get_selected_model_shapes(selected_items)
            if not base_shapes: return
            
            cx, cy = vals["center_x"], vals["center_y"]
            count = vals["count"]
            radius = vals["radius"]
            step_angle = vals["total_angle"] / count
            
            # Move original shape(s) to radius position (angle 0)
            for shape in base_shapes:
                # Calculate offset from center to radius position
                orig_x = getattr(shape, 'cx', getattr(shape, 'x', None))
                orig_y = getattr(shape, 'cy', getattr(shape, 'y', None))
                if orig_x is not None and orig_y is not None:
                    dx = (cx + radius) - orig_x
                    dy = cy - orig_y
                    self._apply_offset(shape, dx, dy)
            
            # Create copies at angular intervals
            for i in range(1, count):
                angle_deg = i * step_angle
                angle_rad = math.radians(angle_deg)
                
                # Position at radius from center
                target_x = cx + radius * math.cos(angle_rad)
                target_y = cy + radius * math.sin(angle_rad)
                
                for shape in base_shapes:
                    cloned = shape.clone()
                    # Get original position (which is now at radius, angle 0)
                    orig_x = getattr(cloned, 'cx', getattr(cloned, 'x', None))
                    orig_y = getattr(cloned, 'cy', getattr(cloned, 'y', None))
                    if orig_x is not None and orig_y is not None:
                        dx = target_x - orig_x
                        dy = target_y - orig_y
                        self._apply_offset(cloned, dx, dy)
                    self.project.shapes.append(cloned)
                    
            self.render_project()
            self.update_sidebar()
            self.statusBar().showMessage(f"Created {count} item polar array", 3000)

    def _get_selected_model_shapes(self, selected_items):
        seen_ids = set()
        shapes = []
        for item in selected_items:
            sid = item.data(0)
            gid = item.data(3)
            target_id = gid if gid else sid
            
            if target_id and target_id not in seen_ids:
                shape = next((s for s in self.project.shapes if s.id == target_id), None)
                if shape:
                    shapes.append(shape)
                    seen_ids.add(target_id)
        return shapes

    def _apply_offset(self, shape, dx, dy):
        from app.models import Line, Rectangle, Circle, Ellipse, Arc, Polyline, DimensionLine, BlockReference, Group
        if isinstance(shape, Line):
            shape.x1 += dx; shape.y1 += dy; shape.x2 += dx; shape.y2 += dy
        elif isinstance(shape, (Rectangle, BlockReference)):
            shape.x += dx; shape.y += dy
        elif isinstance(shape, (Circle, Ellipse, Arc)):
            shape.cx += dx; shape.cy += dy
        elif isinstance(shape, Polyline):
            shape.points = [[p[0]+dx, p[1]+dy] for p in shape.points]
        elif isinstance(shape, DimensionLine):
             shape.x1 += dx; shape.y1 += dy; shape.x2 += dx; shape.y2 += dy
        elif isinstance(shape, Group):
            for m in shape.members:
                self._apply_offset(m, dx, dy)

    def _apply_polar_transform(self, shape, cx, cy, angle_deg):
        # Rotate point (x, y) around (cx, cy)
        def rotate_pt(x, y, angle_d):
            rad = math.radians(angle_d)
            nx = cx + (x - cx) * math.cos(rad) - (y - cy) * math.sin(rad)
            ny = cy + (x - cx) * math.sin(rad) + (y - cy) * math.cos(rad)
            return nx, ny

        from app.models import Line, Rectangle, Circle, Ellipse, Arc, Polyline, DimensionLine, BlockReference, Group
        if isinstance(shape, Line):
            shape.x1, shape.y1 = rotate_pt(shape.x1, shape.y1, angle_deg)
            shape.x2, shape.y2 = rotate_pt(shape.x2, shape.y2, angle_deg)
        elif isinstance(shape, (Rectangle, BlockReference)):
            shape.x, shape.y = rotate_pt(shape.x, shape.y, angle_deg)
            if hasattr(shape, "rotation"):
                 shape.rotation += angle_deg
        elif isinstance(shape, (Circle, Ellipse, Arc)):
            shape.cx, shape.cy = rotate_pt(shape.cx, shape.cy, angle_deg)
            if isinstance(shape, (Ellipse, Arc)):
                # Note: True polar array usually rotates the object too
                # For now just position, maybe rotation if model supports it
                pass
        elif isinstance(shape, Polyline):
            new_pts = []
            for p in shape.points:
                new_pts.append(list(rotate_pt(p[0], p[1], angle_deg)))
            shape.points = new_pts
        elif isinstance(shape, Group):
            for m in shape.members:
                self._apply_polar_transform(m, cx, cy, angle_deg)

    def ungroup_selected(self):
        items = self.canvas.scene.selectedItems()
        ungrouped_count = 0
        for item in items:
            sid = item.data(0)
            from app.models import Group
            for idx, shape in enumerate(self.project.shapes):
                if shape.id == sid and isinstance(shape, Group):
                    cmd = UngroupShapesCommand(self.project, shape, idx, self._refresh_after_undo)
                    self.undo_stack.push(cmd)
                    ungrouped_count += 1
                    break
        
        if ungrouped_count > 0:
            self.statusBar().showMessage(f"Ungrouped {ungrouped_count} groups", 3000)

    def on_trim_requested(self, target_id, click_pos):
        """Handle trim request: cut target shape against all other shapes."""
        from app.trim_engine import TrimEngine
        
        # 1. Find target shape
        target = next((s for s in self.project.shapes if s.id == target_id), None)
        if not target: return
        
        # 2. Get Trim Info
        cutters = [s for s in self.project.shapes if s.id != target_id]
        preview, trim_info = TrimEngine.get_trim_segment(target, click_pos, cutters)
        
        if not trim_info:
            self.statusBar().showMessage("No boundary found to trim.", 2000)
            return
            
        # 3. Perform Trim
        new_shapes = TrimEngine.perform_trim(target, trim_info)
        
        if new_shapes is None: return
        
        if not new_shapes:
            # If trim results in empty list, it means the whole object is gone (or specific error)
            # Usually we replace with empty list = delete
            cmd = DeleteShapesCommand(self.project, [(self.project.shapes.index(target), target)], self._refresh_after_undo)
        else:
            # Assign IDs
            for s in new_shapes:
                s.id = str(uuid.uuid4())
            
            cmd = ReplaceShapesCommand(self.project, [target], new_shapes, self._refresh_after_undo)
            
        self.undo_stack.push(cmd)
        self.statusBar().showMessage("Trimmed shape", 1000)

    def on_extend_requested(self, target_id, click_pos):
        """Handle extend request: extend target shape to nearest boundary."""
        from app.trim_engine import ExtendEngine
        
        # 1. Find target shape
        target = next((s for s in self.project.shapes if s.id == target_id), None)
        if not target: return
        
        # 2. Get Extend Info
        boundaries = [s for s in self.project.shapes if s.id != target_id]
        preview, extend_info = ExtendEngine.get_extend_candidate(target, click_pos, boundaries)
        
        if not extend_info:
            self.statusBar().showMessage("No boundary found to extend to.", 2000)
            return
            
        # 3. Perform Extend
        new_shapes = ExtendEngine.perform_extend(target, extend_info)
        
        if not new_shapes: return
        
        # Assign IDs
        import uuid
        for s in new_shapes:
            s.id = str(uuid.uuid4())
        
        # Replace original with new extended version
        cmd = ReplaceShapesCommand(self.project, [target], new_shapes, self._refresh_after_undo)
        self.undo_stack.push(cmd)
        self.statusBar().showMessage("Extended shape", 1000)

    def toggle_ortho(self, checked):
        if hasattr(self, 'canvas'):
            self.canvas.ortho_mode = checked
            state = "ON" if checked else "OFF"
            self.statusBar().showMessage(f"Ortho: {state}", 2000)
            self.ortho_btn.setText(f"Ortho: {state}")

    def setup_status_bar(self):
        self.status_bar = QStatusBar(self)
        self.setStatusBar(self.status_bar)
        
        self.coord_label = QLabel("X: 0, Y: 0")
        self.status_bar.addPermanentWidget(self.coord_label)
        
        self.snap_btn = QPushButton("SNAP ON")
        self.snap_btn.setCheckable(True)
        self.snap_btn.setChecked(True)
        self.snap_btn.toggled.connect(self.toggle_snap)
        self.status_bar.addPermanentWidget(self.snap_btn)
        
        # Snap Settings Button (dropdown with checkboxes for each snap type)
        self.snap_settings_btn = QPushButton("⚙ Snap Settings")
        self.snap_settings_btn.setFixedHeight(22)
        self.snap_settings_btn.clicked.connect(self._show_snap_settings_menu)
        self.status_bar.addPermanentWidget(self.snap_settings_btn)

        self.ortho_btn = QPushButton("ORTHO OFF")
        self.ortho_btn.setCheckable(True)
        self.ortho_btn.toggled.connect(self.toggle_ortho)
        self.status_bar.addPermanentWidget(self.ortho_btn)

    def setup_command_line(self):
        cmd_widget = QWidget()
        cmd_layout = QHBoxLayout(cmd_widget)
        cmd_layout.setContentsMargins(5, 5, 5, 5)
        
        self.cmd_input = QLineEdit()
        self.cmd_input.setPlaceholderText("Type a command (LINE, RECT, CIRCLE, SELECT, DELETE)...")
        self.cmd_input.returnPressed.connect(self.process_command)
        
        cmd_layout.addWidget(QLabel("Command:"))
        cmd_layout.addWidget(self.cmd_input)
        self.editor_layout.addWidget(cmd_widget)

    def process_command(self):
        cmd = self.cmd_input.text().upper().strip()
        self.cmd_input.clear()
        
        if cmd == "LINE":
            self.line_act.trigger()
        elif cmd == "RECT":
            self.rect_act.trigger()
        elif cmd == "CIRCLE":
            self.circle_act.trigger()
        elif cmd in ["SELECT", "SEL"]:
            self.select_act.trigger()
        elif cmd == "PAN":
            self.pan_act.trigger()
        elif cmd == "DELETE":
            self.delete_act.trigger()
        elif cmd == "ORTHO":
            self.ortho_btn.toggle()
        elif cmd == "SNAP":
            self.snap_btn.toggle()
        elif cmd == "UNDO":
            self.undo_stack.undo()
        elif cmd == "REDO":
            self.undo_stack.redo()
        elif cmd == "HOME":
            self.show_home()
        elif cmd in ["DIM", "DIMENSION"]:
            self.dim_act.trigger()
        elif cmd == "AI":
            self.toggle_ai_panel(True)
        else:
            self.statusBar().showMessage(f"Unknown command: {cmd}", 3000)

    def delete_selected(self):
        selected = self.canvas.scene.selectedItems()
        if not selected:
            # If nothing on canvas, check sidebar selection
            sidebar_selected = self.list_widget.selectedItems()
            if sidebar_selected:
                shape_id = sidebar_selected[0].data(Qt.ItemDataRole.UserRole)
                # Find the item on canvas
                for item in self.canvas.scene.items():
                    if item.data(0) == shape_id:
                        selected = [item]
                        break
            
        if not selected:
            self.statusBar().showMessage("No item selected to delete", 3000)
            return
        
        # Collect shapes with their indices for undo
        shapes_with_indices = []
        for item in selected:
            shape_id = item.data(0)
            if shape_id:
                for idx, s in enumerate(self.project.shapes):
                    if s.id == shape_id:
                        shapes_with_indices.append((idx, s))
                        break
        
        if shapes_with_indices:
            shapes_with_indices.sort(key=lambda x: x[0])
            cmd = DeleteShapesCommand(self.project, shapes_with_indices, self._refresh_after_undo)
            self.undo_stack.push(cmd)
            self.statusBar().showMessage(f"Deleted {len(shapes_with_indices)} item(s)", 2000)
    
    def on_shape_deleted(self, shape_id):
        """Handle shape deletion from eraser tool."""
        # Find the shape and its index for undo
        for idx, s in enumerate(self.project.shapes):
            if s.id == shape_id:
                cmd = DeleteShapesCommand(self.project, [(idx, s)], self._refresh_after_undo)
                self.undo_stack.push(cmd)
                self.statusBar().showMessage("Shape erased", 1000)
                return
        
        # Fallback if shape not found in top-level (shouldn't happen)
        self.project.shapes = [s for s in self.project.shapes if s.id != shape_id]
        self.render_project()
        self.update_sidebar()
        self.props_panel.clear_properties()
        self.statusBar().showMessage("Shape erased", 1000)
            
    def update_coords(self, pos):
        # Use UnitEngine to format coordinates
        l_fmt = UnitFormat(self.project.linear_unit_format)
        l_prec = self.project.linear_precision
        
        x_str = UnitEngine.format_length(pos.x(), l_fmt, l_prec, self.project.unit)
        y_str = UnitEngine.format_length(pos.y(), l_fmt, l_prec, self.project.unit)
        
        self.coord_label.setText(f"X: {x_str}, Y: {y_str}")

    def on_unit_changed(self, unit):
        self.project.unit = unit
        self.statusBar().showMessage(f"Units changed to {unit}", 3000)
        # Refresh sidebar to update labels if needed
        self.props_panel.refresh_selection(self.canvas.scene.selectedItems())
        # Update dimension items on canvas
        for item in self.canvas.scene.items():
            if hasattr(item, "set_unit"): # DimensionItem
                item.set_unit(unit, self.project.linear_unit_format, self.project.linear_precision)
        self.canvas.viewport().update()

    def open_units_settings(self):
        dialog = UnitsSettingsDialog(self.project, self)
        if dialog.exec():
            settings = dialog.get_settings()
            self.project.linear_unit_format = settings["linear_format"]
            self.project.linear_precision = settings["linear_precision"]
            self.project.angle_unit_format = settings["angle_format"]
            self.project.angle_precision = settings["angle_precision"]
            
            self.statusBar().showMessage("Units settings updated.", 3000)
            self.on_unit_changed(self.project.unit) # Refresh visuals


    def toggle_ortho(self, enabled):
        self.canvas.toggle_ortho(enabled)
        self.ortho_btn.setText("ORTHO ON" if enabled else "ORTHO OFF")

    def toggle_snap(self, enabled):
        self.canvas.osnap_enabled = enabled
        self.snap_btn.setText("SNAP ON" if enabled else "SNAP OFF")

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.select_act.trigger()
        super().keyPressEvent(event)

    def show_home(self, checked=False):
        self.home_screen.refresh_recent_projects()
        # Enable resume if there's any work on canvas or a project name set
        has_session = len(self.project.shapes) > 0 or self.project.name != "Untitled Project"
        self.home_screen.set_resume_available(has_session)
        self.stack.setCurrentIndex(0)

    def delete_project_record(self, path):
        reply = QMessageBox.question(self, 'Delete Project', 
                                    f"Are you sure you want to PERMANENTLY delete '{os.path.basename(path)}' and all associated files from disk?\nThis action cannot be undone.",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.db.delete_project(path)
            self.home_screen.refresh_recent_projects()

    def show_editor(self, checked=False):
        self.stack.setCurrentIndex(1)

    def setup_sidebar(self):
        # 1. Project Browser Dock
        self.browser_dock = QDockWidget("Project Browser", self)
        self.list_widget = QListWidget()
        self.browser_dock.setWidget(self.list_widget)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.browser_dock)
        
        # 2. Properties Panel Dock
        self.props_dock = QDockWidget("Properties", self)
        self.props_dock.setWidget(self.props_panel)
        # Dock it below the browser dock by default
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.props_dock)
        
        # 3. AI Designer Dock (Hidden by default)
        self.setup_ai_dock()
        
        # 4. Standard Block Library Dock (Hidden by default)
        self.setup_library_dock()
        
        self.update_sidebar()

    def update_sidebar(self):
        self.list_widget.blockSignals(True)
        self.list_widget.clear()
        
        # Project header
        header = QListWidgetItem(f"PROJECT: {self.project.name}")
        header.setFlags(header.flags() & ~Qt.ItemFlag.ItemIsSelectable)
        header.setBackground(QColor("#333"))
        self.list_widget.addItem(header)

    def setup_ai_dock(self):
        self.ai_dock = QDockWidget("AI CAD Designer", self)
        self.ai_panel = AIChatPanel(self)
        
        # Load API Key from DB
        api_key = self.db.get_setting("gemini_api_key")
        if api_key:
            self.ai_panel.ai.reconfigure(api_key)
            
        self.ai_panel.shapes_generated.connect(self.on_ai_shapes_generated)
        self.ai_dock.setWidget(self.ai_panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.ai_dock)
        self.ai_dock.hide()

    def toggle_ai_panel(self, checked):
        if checked:
            # Refresh API Key just in case it was changed on Home Screen
            api_key = self.db.get_setting("gemini_api_key")
            if api_key:
                self.ai_panel.ai.reconfigure(api_key)
                
            self.ai_dock.show()
            self.ai_dock.raise_()
        else:
            self.ai_dock.hide()
        if hasattr(self, 'ai_toggle_btn'):
            self.ai_toggle_btn.setChecked(checked)

    def setup_library_dock(self):
        self.library_dock = QDockWidget("Block Library", self)
        self.library_panel = BlockLibraryPanel(self)
        self.library_panel.block_selected.connect(self.on_insert_library_block)
        self.canvas.block_placed.connect(self.finalize_block_placement)
        
        self.library_dock.setWidget(self.library_panel)
        self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.library_dock)
        self.library_dock.hide()

    def toggle_library_panel(self, checked):
        if checked:
            self.library_dock.show()
            self.library_dock.raise_()
        else:
            self.library_dock.hide()

    def on_insert_library_block(self, block_id):
        """User clicked 'Insert' in the Library Panel."""
        from app.standard_library import get_block_by_id
        from app.models import BlockReference, BlockDefinition
        
        lib_block = get_block_by_id(block_id)
        if not lib_block: return
        
        # 1. Register definition if missing
        exists = any(bd.id == block_id for bd in self.project.block_definitions)
        if not exists:
            bd_shapes = self.ai_panel.ai.parse_shapes(lib_block["shapes"])
            new_bd = BlockDefinition(id=block_id, name=lib_block["name"], shapes=bd_shapes)
            self.project.block_definitions.append(new_bd)
            
        # 2. Trigger Canvas Insertion Tool
        self.canvas.insert_block_id = block_id
        self.canvas.insert_block_ghost = None # Reset ghost
        self.canvas.set_tool("insert_block")
        
        self.statusBar().showMessage(f"Click on canvas to place {lib_block['name']}.", 5000)

    def finalize_block_placement(self, block_id, point):
        """Called when user clicks on canvas to place a library block."""
        from app.models import BlockReference
        
        new_ref = BlockReference(
            block_id=block_id,
            x=point.x(), y=point.y(),
            layer_id=self.project.active_layer_id
        )
        
        cmd = AddShapeCommand(self.project, new_ref, self._refresh_after_undo)
        self.undo_stack.push(cmd)
        
        # Optionally return to selection tool
        self.canvas.set_tool(None)
        self.canvas.insert_block_id = None
        self.canvas.insert_block_ghost = None
        
        self.statusBar().showMessage(f"Placed block at ({point.x():.1f}, {point.y():.1f})", 3000)
        self.render_project()

    def on_ai_shapes_generated(self, shapes):
        """Adds shapes generated by AI to the project with undo support."""
        if not shapes: return
        
        from app.standard_library import get_block_by_id
        from app.models import BlockReference, Group, BlockDefinition
        
        # 1. Register any needed BlockDefinitions first
        for shape in shapes:
            if isinstance(shape, BlockReference):
                # Check if block exists
                exists = any(bd.id == shape.block_id for bd in self.project.block_definitions)
                if not exists:
                    lib_block = get_block_by_id(shape.block_id)
                    if lib_block:
                        # Register the standard block
                        bd_shapes = self.ai_panel.ai.parse_shapes(lib_block["shapes"])
                        new_bd = BlockDefinition(id=shape.block_id, name=lib_block["name"], shapes=bd_shapes)
                        self.project.block_definitions.append(new_bd)
        
        # 2. Add shapes to project with undo support
        # We block signals to avoid multiple refreshes
        self.list_widget.blockSignals(True)
        
        for shape in shapes:
            cmd = AddShapeCommand(self.project, shape, self._refresh_after_undo)
            self.undo_stack.push(cmd)
            
        self.statusBar().showMessage(f"AI generated and added {len(shapes)} professional shapes.", 3000)
        
        # 3. Refresh Sidebar
        self.list_widget.clear()
        self.list_widget.addItem(QListWidgetItem("--- PROJECT SHAPES ---"))
        for i, shape in enumerate(self.project.shapes):
            if shape.type == "block_ref":
                bd = next((d for d in self.project.block_definitions if d.id == shape.block_id), None)
                label = bd.name if bd else "Block Ref"
                item_text = f"Block: {label} [{i+1}]"
            elif shape.type == "group":
                item_text = f"Group {i+1}"
            else:
                item_text = f"{shape.type.capitalize()} {i+1}"
                
            item = QListWidgetItem(item_text)
            item.setData(Qt.ItemDataRole.UserRole, shape.id)
            self.list_widget.addItem(item)
            
        self.list_widget.blockSignals(False)

    def on_sidebar_selection_changed(self):
        selected_items = self.list_widget.selectedItems()
        if not selected_items:
            return
            
        shape_id = selected_items[0].data(Qt.ItemDataRole.UserRole)
        if not shape_id: # Header selected
            return

        self.canvas.scene.blockSignals(True)
        self.canvas.scene.clearSelection()
        
        for item in self.canvas.scene.items():
            # Match either unique ID (data 0) OR Parent ID (data 3)
            # This ensures selecting a Block/Group in sidebar selects all its items on canvas
            if item.data(0) == shape_id or item.data(3) == shape_id:
                item.setSelected(True)
        self.canvas.scene.blockSignals(False)
        # Manually trigger properties panel since we blocked signals
        self.props_panel.refresh_selection(self.canvas.scene.selectedItems())

    def on_canvas_selection_changed(self, items):
        # Update Properties Panel
        self.props_panel.refresh_selection(items)
        
        # Update Sidebar Selection
        if not items:
            self.list_widget.blockSignals(True)
            self.list_widget.clearSelection()
            self.list_widget.blockSignals(False)
            return

        item = items[0]
        shape_id = item.data(0)
        
        self.list_widget.blockSignals(True)
        for i in range(self.list_widget.count()):
            list_item = self.list_widget.item(i)
            if list_item.data(Qt.ItemDataRole.UserRole) == shape_id:
                list_item.setSelected(True)
                self.list_widget.scrollToItem(list_item)
                break
        self.list_widget.blockSignals(False)

    def on_shape_added(self, item):
        from app.models import Shape
        if isinstance(item, Shape):
            shape = item
            cmd = AddShapeCommand(self.project, shape, self._refresh_after_undo)
            self.undo_stack.push(cmd)
            return

        tool = item.data(1)
        if isinstance(item, QGraphicsLineItem):
            line = item.line()
            shape = Line(x1=line.x1(), y1=line.y1(), x2=line.x2(), y2=line.y2())
        elif isinstance(item, QGraphicsRectItem):
            rect = item.rect()
            shape = Rectangle(x=rect.x(), y=rect.y(), width=rect.width(), height=rect.height())
        elif isinstance(item, QGraphicsEllipseItem):
            rect = item.rect()
            if tool == "circle":
                shape = Circle(cx=rect.center().x(), cy=rect.center().y(), radius=rect.width()/2)
            elif tool == "ellipse":
                shape = Ellipse(cx=rect.center().x(), cy=rect.center().y(), rx=rect.width()/2, ry=rect.height()/2)
            elif tool == "arc":
                shape = Arc(cx=rect.center().x(), cy=rect.center().y(), radius=rect.width()/2,
                          start_angle=item.startAngle()/16.0, span_angle=item.spanAngle()/16.0)
            else: # Fallback
                shape = Circle(cx=rect.center().x(), cy=rect.center().y(), radius=rect.width()/2)
        elif isinstance(item, QGraphicsPathItem):
            if tool == "arc":
                data = item.data(2)
                if data:
                    shape = Arc(cx=data['cx'], cy=data['cy'], radius=data['radius'],
                                start_angle=data['start_angle'], span_angle=data['span_angle'])
                else:
                    shape = Arc()
            else:
                path = QPainterPath()
                points = []
                for i in range(path.elementCount()):
                    el = path.elementAt(i)
                    points.append((el.x, el.y))
                shape = Polyline(points=points)
        elif isinstance(item, DimensionItem):
            shape = DimensionLine(x1=item.p1.x(), y1=item.p1.y(), x2=item.p2.x(), y2=item.p2.y(), offset=item.offset)
        else:
            return
        
        shape.id = str(uuid.uuid4())
        shape.layer_id = self.project.active_layer_id
        
        # Push as undoable command (this calls render_project which recreates all items)
        cmd = AddShapeCommand(self.project, shape, self._refresh_after_undo)
        self.undo_stack.push(cmd)

    def new_project(self, checked=False):
        self.project = Project(name="New Project")
        self.canvas.project = self.project # Sync for snap/trim tools
        self.undo_stack.clear()
        self.current_project_path = None
        self.update_layer_combo()
        self.render_project()
        self.show_editor()
        self.statusBar().showMessage("New project created", 3000)

    def save_project(self, checked=False):
        if self.current_project_path:
            self._save_to_path(self.current_project_path)
        else:
            self.save_project_as()

    def save_project_as(self, checked=False):
        # Suggest project name as filename
        default_filename = f"{self.project.name}.json"
        path, _ = QFileDialog.getSaveFileName(self, "Save Project As", default_filename, "Project Files (*.json)")
        if path:
            self._save_to_path(path)

    def _save_to_path(self, path):
        try:
            print(f"[DEBUG] Starting save to: {path}")
            print(f"[DEBUG] Project has {len(self.project.shapes)} shapes")
            print(f"[DEBUG] Project has {len(self.project.block_definitions)} block definitions")
            
            # Create Backup
            if os.path.exists(path):
                bak_path = path + ".bak"
                import shutil
                shutil.copy2(path, bak_path)
                print(f"[DEBUG] Created backup at: {bak_path}")
            
            project_data = self.project.to_dict()
            print(f"[DEBUG] Serialized project data. Keys: {list(project_data.keys())}")
            print(f"[DEBUG] Serialized {len(project_data.get('shapes', []))} shapes")
            
            json_content = json.dumps(project_data, indent=4)
            print(f"[DEBUG] JSON content length: {len(json_content)} characters")
            
            with open(path, 'w') as f:
                f.write(json_content)
            print(f"[DEBUG] Successfully wrote to file")
                
            # Generate Thumbnail
            try:
                # Calculate scene bounding rect or use a default size
                rect = self.canvas.scene.itemsBoundingRect()
                if rect.isEmpty():
                    rect = QRectF(0, 0, 100, 100)
                
                # Create a pixmap for the thumbnail
                thumb_size = QSize(200, 150)
                pixmap = QPixmap(thumb_size)
                pixmap.fill(QColor("#1e1e1e"))
                
                painter = QPainter(pixmap)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                # Render scene to fit thumb_size
                self.canvas.scene.render(painter, QRectF(pixmap.rect()), rect)
                painter.end()
                
                pixmap.save(path + ".png")
            except Exception as e:
                print(f"Thumbnail generation failed: {e}")

            self.current_project_path = path
            self.db.add_or_update_project(self.project.name, path, content=json_content)
            self.statusBar().showMessage(f"Project saved to {os.path.basename(path)} (Backup & Preview updated)", 3000)
            self.home_screen.refresh_recent_projects()
        except Exception as e:
            QMessageBox.critical(self, "Save Error", f"Could not save project: {str(e)}")

    def load_project(self, checked=False):
        path, _ = QFileDialog.getOpenFileName(self, "Load Project", "", "Project Files (*.json)")
        if path:
            self.load_project_by_path(path)

    def on_export_dxf(self, checked=False):
        path, _ = QFileDialog.getSaveFileName(self, "Export to DXF", "", "DXF Files (*.dxf)")
        if not path:
            return
            
        try:
            from app.exporters import DXFExporter
            DXFExporter.export_project(self.project, path)
            self.statusBar().showMessage(f"Successfully exported to {os.path.basename(path)}", 5000)
        except Exception as e:
            from PySide6.QtWidgets import QMessageBox
            QMessageBox.critical(self, "Export Error", f"Failed to export DXF: {str(e)}")
            self.statusBar().showMessage("DXF Export failed", 3000)

    def load_project_by_path(self, path):
        print(f"[DEBUG] Loading project from: {path}")
        if not os.path.exists(path):
            QMessageBox.warning(self, "Error", f"File not found: {path}")

            self.db.delete_project(path)
            self.home_screen.refresh_recent_projects()
            return
            
        with open(path, 'r') as f:
            data = json.load(f)
            print(f"[DEBUG] Loaded JSON with {len(data.get('shapes', []))} shapes")
            print(f"[DEBUG] Loaded JSON with {len(data.get('block_definitions', []))} block definitions")
            
            self.project = Project.from_dict(data)
            self.canvas.project = self.project # Sync for snap/trim tools
            self.undo_stack.clear()
            print(f"[DEBUG] Deserialized project: {self.project.name}")
            print(f"[DEBUG] Project now has {len(self.project.shapes)} shapes")
            
            self.layer_panel.set_project(self.project)
            self.update_layer_combo()
            
            # Sync active layer color to canvas
            active_layer = next((l for l in self.project.layers if l.id == self.project.active_layer_id), None)
            if active_layer:
                self.canvas.set_active_color(active_layer.color)
                
            self.current_project_path = path
            
            # Update Unit UI
            if hasattr(self, 'unit_combo'):
                self.unit_combo.setCurrentText(self.project.unit)
                
            self.render_project()
            print(f"[DEBUG] Rendered {len(self.canvas.scene.items())} items on canvas")
        self.db.add_or_update_project(self.project.name, path)
        self.statusBar().showMessage(f"Project loaded from {path}", 3000)
        self.update_sidebar()
        self.show_editor()

    def render_project(self):
        # Capture current selection IDs before clearing
        selected_ids = set()
        for item in self.canvas.scene.selectedItems():
            sid = item.data(0)
            if sid: selected_ids.add(sid)
            
        self.canvas.scene.clear()
        
        def render_shape(shape, parent_group=None, selectable=True):
            # Check layer visibility
            layer = next((l for l in self.project.layers if l.id == shape.layer_id), None)
            if not layer: # Fallback to default layer if ID invalid
                layer = next((l for l in self.project.layers if l.id == "0"), None)
            
            if layer and not layer.visible:
                return None

            item = None
            pen = QPen(QColor(layer.color if layer else "#ffffff"), 2)
            
            from app.models import Group
            if isinstance(shape, Group):
                group_item = QGraphicsItemGroup()
                for member in shape.members:
                    # Individual members within a group shouldn't be selectable
                    child_item = render_shape(member, shape, selectable=False)
                    if child_item:
                        group_item.addToGroup(child_item)
                
                item = group_item

            if isinstance(shape, Line):
                item = QGraphicsLineItem(shape.x1, shape.y1, shape.x2, shape.y2)
            elif isinstance(shape, Rectangle):
                item = QGraphicsRectItem(shape.x, shape.y, shape.width, shape.height)
            elif isinstance(shape, Circle):
                item = QGraphicsEllipseItem(shape.cx - shape.radius, shape.cy - shape.radius, shape.radius * 2, shape.radius * 2)
            elif isinstance(shape, Ellipse):
                item = QGraphicsEllipseItem(shape.cx - shape.rx, shape.cy - shape.ry, shape.rx * 2, shape.ry * 2)
            elif isinstance(shape, Arc):
                path = QPainterPath()
                r = shape.radius
                rect = QRectF(shape.cx - r, shape.cy - r, r*2, r*2)
                # CCW: Qt arcMoveTo/arcTo use degrees, 0 at East, CCW positive.
                path.arcMoveTo(rect, shape.start_angle)
                path.arcTo(rect, shape.start_angle, shape.span_angle)
                item = QGraphicsPathItem(path)
            elif isinstance(shape, Polyline):
                path = QPainterPath()
                if shape.points:
                    path.moveTo(QPointF(shape.points[0][0], shape.points[0][1]))
                    for p in shape.points[1:]:
                        path.lineTo(p[0], p[1])
                item = QGraphicsPathItem(path)
            elif isinstance(shape, DimensionLine):
                item = DimensionItem(QPointF(shape.x1, shape.y1), QPointF(shape.x2, shape.y2), 
                                     self.project.unit, self.project.linear_unit_format, self.project.linear_precision,
                                     offset=shape.offset)
            elif hasattr(shape, "type") and shape.type == "block_ref":
                # Render Block Reference
                from app.models import BlockReference
                if isinstance(shape, BlockReference):
                    # Find definition
                    bd = next((d for d in self.project.block_definitions if d.id == shape.block_id), None)
                    if bd:
                        group_item = QGraphicsItemGroup()
                        for member in bd.shapes:
                            # Render child relative to block base point, not selectable
                            m_item = render_shape(member, selectable=False)
                            if m_item:
                                # First, move item relative to block base point
                                m_item.moveBy(-bd.base_x, -bd.base_y)
                                group_item.addToGroup(m_item)
                        
                        # Apply Block Transformations
                        group_item.setPos(shape.x, shape.y)
                        group_item.setRotation(shape.rotation)
                        
                        t = QTransform()
                        t.scale(shape.scale_x, shape.scale_y)
                        group_item.setTransform(t)
                        
                        item = group_item
            
            if item:
                if hasattr(item, 'setPen'):
                    item.setPen(pen)
                item.setData(0, shape.id)
                item.setData(1, shape.type)
                item.setData(4, shape.layer_id)
                
                # Locked layer check
                is_locked = layer.locked if layer else False
                item.setFlag(item.GraphicsItemFlag.ItemIsSelectable, selectable)
                item.setFlag(item.GraphicsItemFlag.ItemIsMovable, selectable and not is_locked)
                
                # Restore selection state
                if shape.id in selected_ids:
                    item.setSelected(True)

                self.canvas.scene.addItem(item)
                return item
            return None

        for shape in self.project.shapes:
            render_shape(shape)
            
        self.update_sidebar()
        self.canvas.viewport().update()

    def on_property_changed(self, key, value):
        selected = self.canvas.scene.selectedItems()
        if not selected:
            return
            
        item = selected[0]
        # Resolve target ID: Parent ID (data 3) takes precedence for Blocks/Groups
        parent_id = item.data(3)
        shape_id = parent_id if parent_id else item.data(0)
        
        # Find model shape
        shape = next((s for s in self.project.shapes if s.id == shape_id), None)
        if not shape:
            return

        # Record old value for undo
        if hasattr(shape, key):
            old_val = getattr(shape, key)
            cmd = ModifyShapeCommand(
                self.project, shape_id,
                {key: old_val}, {key: value},
                self._refresh_after_undo
            )
            self.undo_stack.push(cmd)
            return  # The command handles setting the value and rendering
            
        # Update canvas item directly for visual feedback (rare edge case)
        if isinstance(item, QGraphicsLineItem):
            l = item.line()
            p1, p2 = l.p1(), l.p2()
            if key == 'x1': p1.setX(value)
            elif key == 'y1': p1.setY(value)
            elif key == 'x2': p2.setX(value)
            elif key == 'y2': p2.setY(value)
            l.setP1(p1)
            l.setP2(p2)
            item.setLine(l)
        elif isinstance(item, QGraphicsRectItem):
            r = item.rect()
            if key == 'x': r.moveLeft(value)
            elif key == 'y': r.moveTop(value)
            elif key == 'width': r.setWidth(value)
            elif key == 'height': r.setHeight(value)
            item.setRect(r)
        elif isinstance(item, QGraphicsEllipseItem):
            r = item.rect()
            c = r.center()
            if key == 'cx': c.setX(value)
            elif key == 'cy': c.setY(value)
            elif key == 'radius':
                r.setWidth(value * 2)
                r.setHeight(value * 2)
            elif key == 'rx':
                r.setWidth(value * 2)
            elif key == 'ry':
                r.setHeight(value * 2)
            elif key == 'start_angle':
                item.setStartAngle(value * 16)
            elif key == 'span_angle':
                item.setSpanAngle(value * 16)
            
            if key in ['cx', 'cy', 'radius', 'rx', 'ry']:
                r.moveCenter(c)
                item.setRect(r)
        elif isinstance(item, QGraphicsPathItem):
            stype = item.data(1)
            if stype == "arc":
                # Get current arc data
                data = item.data(2)
                if not data: return
                
                # Update data
                if key == 'cx': data['cx'] = value
                elif key == 'cy': data['cy'] = value
                elif key == 'radius': data['radius'] = value
                elif key == 'start_angle': data['start_angle'] = value
                elif key == 'span_angle': data['span_angle'] = value
                
                # Update path
                path = QPainterPath()
                rect = QRectF(data['cx'] - data['radius'], data['cy'] - data['radius'], 
                               data['radius'] * 2, data['radius'] * 2)
                path.arcMoveTo(rect, data['start_angle'])
                path.arcTo(rect, data['start_angle'], data['span_angle'])
                item.setPath(path)
                item.setData(2, data)
            
        self.canvas.viewport().update()

    # -----------------------------------------------------------------------
    # Undo/Redo & Snap Settings helpers
    # -----------------------------------------------------------------------

    def _refresh_after_undo(self):
        """Common callback used by all undo/redo commands to re-render everything."""
        self.canvas.project = self.project # Ensure sync
        self.render_project()
        self.update_sidebar()
        self.update_layer_combo()
        # Refresh properties to reflect undone changes (with persistent selection)
        self.props_panel.refresh_selection(self.canvas.scene.selectedItems())

    def _update_undo_redo_state(self):
        """Update enabled state of undo/redo actions and buttons."""
        can_undo = self.undo_stack.can_undo()
        can_redo = self.undo_stack.can_redo()
        self.undo_act.setEnabled(can_undo)
        self.redo_act.setEnabled(can_redo)
        if hasattr(self, 'undo_btn'):
            self.undo_btn.setEnabled(can_undo)
        if hasattr(self, 'redo_btn'):
            self.redo_btn.setEnabled(can_redo)
        
        # Update tooltip with command description
        undo_text = self.undo_stack.undo_text()
        redo_text = self.undo_stack.redo_text()
        self.undo_act.setText(f"&Undo {undo_text}" if undo_text else "&Undo")
        self.redo_act.setText(f"&Redo {redo_text}" if redo_text else "&Redo")

    def _show_snap_settings_menu(self):
        """Show a dropdown menu with checkboxes for each snap type."""
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background: #2b2b2b; border: 1px solid #444; padding: 5px; }
            QMenu::item { padding: 4px 20px; color: #ddd; }
            QMenu::item:selected { background: #0078d4; }
        """)
        
        # "All On" / "All Off" actions
        all_on_action = menu.addAction("✓ Enable All")
        all_on_action.triggered.connect(lambda: self._set_all_snaps(True))
        all_off_action = menu.addAction("✗ Disable All")
        all_off_action.triggered.connect(lambda: self._set_all_snaps(False))
        menu.addSeparator()
        
        for snap_type in SnapType:
            action = menu.addAction(SNAP_LABELS[snap_type])
            action.setCheckable(True)
            action.setChecked(self.canvas.snap_engine.is_enabled(snap_type))
            action.toggled.connect(lambda checked, st=snap_type: self.canvas.snap_engine.toggle(st, checked))
        
        # Show menu below the button
        menu.exec(self.snap_settings_btn.mapToGlobal(
            self.snap_settings_btn.rect().bottomLeft()
        ))

    def _set_all_snaps(self, enabled):
        """Enable or disable all snap types."""
        self.canvas.snap_engine.set_all(enabled)
    def setup_status_bar_widgets(self):
        self.osnap_status_label = QLabel(" SNAP ")
        self.osnap_status_label.setToolTip("Object Snap (F3)")
        self.osnap_status_label.setStyleSheet("color: #00ff00; font-weight: bold; border: 1px solid #444; padding: 2px;")
        self.statusBar().addPermanentWidget(self.osnap_status_label)
        
    def toggle_osnap(self, checked):
        self.canvas.osnap_enabled = checked
        
        # Guard against deleted C++ objects during UI transitions
        try:
            if hasattr(self, "osnap_btn") and self.osnap_btn:
                self.osnap_btn.setChecked(checked)
                self.osnap_btn.setIcon(self.create_custom_icon("Snap On" if checked else "Snap Off"))
        except RuntimeError:
            pass
            
        try:
            if hasattr(self, "osnap_status_label") and self.osnap_status_label:
                if checked:
                    self.osnap_status_label.setStyleSheet("color: #00ff00; font-weight: bold; border: 1px solid #444; padding: 2px;")
                    self.osnap_status_label.setText(" SNAP ")
                else:
                    self.osnap_status_label.setStyleSheet("color: #666; font-weight: normal; border: 1px solid #444; padding: 2px;")
                    self.osnap_status_label.setText(" snap ")
        except RuntimeError:
            pass
                
        self.statusBar().showMessage(f"OSNAP {'ON' if checked else 'OFF'}", 2000)

    def open_snap_settings(self):
        dict_dlg = SnapSettingsDialog(self.canvas.snap_engine, self)
        if dict_dlg.exec():
            self.canvas.viewport().update()

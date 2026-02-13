from PySide6.QtWidgets import (QWidget, QVBoxLayout, QLabel, QLineEdit, 
                             QFormLayout, QDoubleSpinBox, QGroupBox, QComboBox)
from PySide6.QtCore import Signal, Qt
from app.units import UnitFormat, AngleFormat, UnitEngine

class PropertiesPanel(QWidget):
    property_changed = Signal(str, object) # property_name, new_value

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(5, 5, 5, 5)
        
        self.group_box = QGroupBox("Properties")
        self.form_layout = QFormLayout(self.group_box)
        self.layout.addWidget(self.group_box)
        self.layout.addStretch()
        
        self.current_item = None
        self.fields = {}

    def clear_properties(self):
        while self.form_layout.count():
            child = self.form_layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
        self.fields = {}

    def refresh_selection(self, items):
        self.clear_properties()
        if not items:
            self.group_box.setTitle("No Selection")
            return

        if len(items) > 1:
            # Check if all items belong to the same parent (Block or Group)
            parent_id = self.get_common_parent_id(items)
            if parent_id:
                # Find the parent in project
                main_win = self.window()
                shape = next((s for s in main_win.project.shapes if s.id == parent_id), None)
                if shape:
                    self.current_item = items[0] # Use first item as proxy for data
                    self.group_box.setTitle(f"Properties: {shape.type.capitalize()}")
                    self.populate_consolidated_properties(shape, items)
                    return

            self.group_box.setTitle(f"Selected: {len(items)} items")
            self.form_layout.addRow(QLabel("Multiple items selected."))
            self.form_layout.addRow(QLabel("Edit individually for details."))
            return

        item = items[0]
        self.current_item = item
        
        # Check if it's a block/group item itself
        stype = item.data(1)
        if stype in ["block_ref", "group"] or item.data(3):
            parent_id = item.data(3) if item.data(3) else item.data(0)
            main_win = self.window()
            shape = next((s for s in main_win.project.shapes if s.id == parent_id), None)
            if shape:
                self.group_box.setTitle(f"Properties: {shape.type.capitalize()}")
                self.populate_consolidated_properties(shape, items)
                return

        self.group_box.setTitle(f"Properties: {type(item).__name__}")
        
        # Layer Selection in Properties
        main_win = self.window()
        if hasattr(main_win, "project"):
            layer_combo = QComboBox()
            for layer in main_win.project.layers:
                layer_combo.addItem(layer.name, layer.id)
            
            # Set current layer
            current_layer_id = item.data(4)
            idx = layer_combo.findData(current_layer_id)
            if idx >= 0:
                layer_combo.setCurrentIndex(idx)
            
            layer_combo.currentTextChanged.connect(lambda: self.on_layer_changed(layer_combo))
            self.form_layout.addRow("Layer", layer_combo)
            self.fields["layer_id"] = layer_combo

        if hasattr(item, "line"): # QGraphicsLineItem
            line = item.line()
            self.add_spinbox("X1", line.x1(), "x1")
            self.add_spinbox("Y1", line.y1(), "y1")
            self.add_spinbox("X2", line.x2(), "x2")
            self.add_spinbox("Y2", line.y2(), "y2")
        elif hasattr(item, "rect") and not hasattr(item, "path"): # QGraphicsRectItem / EllipseItem
            rect = item.rect()
            stype = item.data(1)
            if stype == "circle":
                self.add_spinbox("Center X", rect.center().x(), "cx")
                self.add_spinbox("Center Y", rect.center().y(), "cy")
                self.add_spinbox("Radius", rect.width() / 2, "radius")
            elif stype == "ellipse":
                self.add_spinbox("Center X", rect.center().x(), "cx")
                self.add_spinbox("Center Y", rect.center().y(), "cy")
                self.add_spinbox("Radius X", rect.width() / 2, "rx")
                self.add_spinbox("Radius Y", rect.height() / 2, "ry")
            else: # Fallback to Rectangle
                self.add_spinbox("X", rect.x(), "x")
                self.add_spinbox("Y", rect.y(), "y")
                self.add_spinbox("Width", rect.width(), "width")
                self.add_spinbox("Height", rect.height(), "height")
        elif hasattr(item, "path"): # QGraphicsPathItem (Polyline or Arc)
            stype = item.data(1)
            if stype == "arc":
                data = item.data(2)
                if data:
                    self.add_spinbox("Center X", data['cx'], "cx")
                    self.add_spinbox("Center Y", data['cy'], "cy")
                    self.add_spinbox("Radius", data['radius'], "radius")
                    self.add_spinbox("Start Angle", data['start_angle'], "start_angle")
                    self.add_spinbox("Span Angle", data['span_angle'], "span_angle")
            else: # Polyline
                path = item.path()
                self.form_layout.addRow(QLabel(f"Type: Polyline"))
                self.form_layout.addRow(QLabel(f"Points: {path.elementCount()}"))

    def add_spinbox(self, label, value, key):
        # Add unit to label if it's a coordinate or dimension
        main_window = self.window()
        unit_str = ""
        
        if hasattr(main_window, "project"):
            p = main_window.project
            if key in ["start_angle", "span_angle"]:
                formatted = UnitEngine.format_angle(value, AngleFormat(p.angle_unit_format), p.angle_precision)
                unit_str = f" [{formatted}]"
            else:
                formatted = UnitEngine.format_length(value, UnitFormat(p.linear_unit_format), p.linear_precision, p.unit)
                unit_str = f" [{formatted}]"
            
        spin = QDoubleSpinBox()
        spin.setRange(-100000, 100000)
        spin.setValue(value)
        
        # Set precision based on project settings if it's a decimal format
        if hasattr(main_window, "project"):
            if key in ["start_angle", "span_angle"]:
                spin.setDecimals(main_window.project.angle_precision)
            else:
                l_fmt = main_window.project.linear_unit_format
                if l_fmt in [UnitFormat.DECIMAL.value, UnitFormat.ENGINEERING.value, UnitFormat.SCIENTIFIC.value]:
                    spin.setDecimals(main_window.project.linear_precision)
                else:
                    spin.setDecimals(4) # More decimals for fractional conversion visibility
        else:
            spin.setDecimals(2)
            
        spin.setSingleStep(1.0)
        spin.setFixedHeight(25)
        spin.setStyleSheet("""
            QDoubleSpinBox { background: #333; border: 1px solid #444; padding: 2px; }
            QDoubleSpinBox:focus { border: 1px solid #0078d4; }
        """)
        spin.valueChanged.connect(lambda val, k=key: self.property_changed.emit(k, val))
        self.form_layout.addRow(label + unit_str, spin)
        self.fields[key] = spin

    def on_layer_changed(self, combo):
        layer_id = combo.currentData()
        self.property_changed.emit("layer_id", layer_id)

    def get_common_parent_id(self, items):
        if not items: return None
        parent_id = items[0].data(3)
        if not parent_id: return None
        for item in items[1:]:
            if item.data(3) != parent_id:
                return None
        return parent_id

    def populate_consolidated_properties(self, shape, items):
        # Layer Selection
        main_win = self.window()
        layer_combo = QComboBox()
        for layer in main_win.project.layers:
            layer_combo.addItem(layer.name, layer.id)
        idx = layer_combo.findData(shape.layer_id)
        if idx >= 0: layer_combo.setCurrentIndex(idx)
        layer_combo.currentTextChanged.connect(lambda: self.on_layer_changed(layer_combo))
        self.form_layout.addRow("Layer", layer_combo)
        
        if shape.type == "block_ref":
            self.add_spinbox("Position X", shape.x, "x")
            self.add_spinbox("Position Y", shape.y, "y")
            self.add_spinbox("Scale X", shape.scale_x, "scale_x")
            self.add_spinbox("Scale Y", shape.scale_y, "scale_y")
            self.add_spinbox("Rotation", shape.rotation, "rotation")
        elif shape.type == "group":
            self.form_layout.addRow(QLabel(f"Group with {len(shape.members)} members"))

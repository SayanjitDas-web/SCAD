from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                              QPushButton, QFormLayout, QDoubleSpinBox)
from PySide6.QtCore import Qt

class ShapeDimensionDialog(QDialog):
    def __init__(self, tool_name, parent=None):
        super().__init__(parent)
        self.tool_name = tool_name
        self.setWindowTitle(f"{tool_name.capitalize()} Dimensions")
        self.setMinimumWidth(250)
        
        self.layout = QVBoxLayout(self)
        self.form = QFormLayout()
        
        self.inputs = {}
        
        if tool_name == "line":
            self.add_input("length", "Length:", 100.0)
            self.add_input("angle", "Angle (deg):", 0.0, min_val=-360.0, max_val=360.0)
        elif tool_name == "rect":
            self.add_input("width", "Width:", 100.0)
            self.add_input("height", "Height:", 50.0)
        elif tool_name == "circle":
            self.add_input("radius", "Radius:", 25.0)
        elif tool_name == "ellipse":
            self.add_input("rx", "Radius X:", 50.0)
            self.add_input("ry", "Radius Y:", 25.0)
        elif tool_name == "offset":
            self.add_input("distance", "Distance:", 10.0, min_val=0.0) # Allow 0 for Through
            self.through_btn = QPushButton("Through Point")
            self.form.addRow("", self.through_btn)
            self.through_btn.clicked.connect(self.on_through)
        
        self.layout.addLayout(self.form)
        
        # Buttons
        self.btn_layout = QHBoxLayout()
        self.manual_btn = QPushButton("Manual Draw")
        self.ok_btn = QPushButton("Use Dimensions")
        self.cancel_btn = QPushButton("Cancel")
        
        self.btn_layout.addWidget(self.manual_btn)
        self.btn_layout.addStretch()
        self.btn_layout.addWidget(self.ok_btn)
        self.btn_layout.addWidget(self.cancel_btn)
        self.layout.addLayout(self.btn_layout)
        
        if self.tool_name == "offset":
            self.manual_btn.hide()
            
        self.manual_btn.clicked.connect(self.on_manual)
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)
        
        self.result_mode = "dimensions" # or "manual"

    def add_input(self, key, label, default_val, min_val=0.001, max_val=100000.0):
        sb = QDoubleSpinBox()
        sb.setRange(min_val, max_val)
        sb.setValue(default_val)
        sb.setDecimals(3)
        self.form.addRow(label, sb)
        self.inputs[key] = sb

    def on_through(self):
        self.inputs["distance"].setValue(0.0)
        self.accept()

    def on_manual(self):
        self.result_mode = "manual"
        self.accept()

    def get_dimensions(self):
        if self.result_mode == "manual":
            return None
        return {k: v.value() for k, v in self.inputs.items()}

class ScaleDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Scale Factor")
        self.setMinimumWidth(300)
        self.layout = QVBoxLayout(self)
        self.form = QFormLayout()
        
        self.factor_sb = QDoubleSpinBox()
        self.factor_sb.setRange(0.0001, 100000.0)
        self.factor_sb.setValue(1.0)
        self.factor_sb.setDecimals(4)
        self.form.addRow("Specify scale factor:", self.factor_sb)
        
        self.layout.addLayout(self.form)
        
        # Buttons
        self.btn_layout = QHBoxLayout()
        self.reference_btn = QPushButton("Reference")
        self.ok_btn = QPushButton("OK")
        self.cancel_btn = QPushButton("Cancel")
        
        self.btn_layout.addWidget(self.reference_btn)
        self.btn_layout.addStretch()
        self.btn_layout.addWidget(self.ok_btn)
        self.btn_layout.addWidget(self.cancel_btn)
        self.layout.addLayout(self.btn_layout)
        
        self.reference_btn.clicked.connect(self.on_reference)
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)
        
        self.result_mode = "factor" # or "reference"

    def on_reference(self):
        self.result_mode = "reference"
        self.accept()

    def get_factor(self):
        return self.factor_sb.value()

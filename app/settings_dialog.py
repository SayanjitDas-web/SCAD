from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QCheckBox, 
                              QSlider, QLabel, QPushButton, QColorDialog, QFormLayout, QSpinBox)
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor

class CursorSettingsDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Advanced Cursor Settings")
        self.setMinimumWidth(300)
        
        self.config = config.copy()
        self.layout = QVBoxLayout(self)
        
        self.form = QFormLayout()
        
        # 1. Crosshair Display
        self.crosshair_cb = QCheckBox("Show Infinite Crosshairs")
        self.crosshair_cb.setChecked(self.config.get('crosshair_enabled', True))
        self.form.addRow("Crosshairs:", self.crosshair_cb)
        
        # 2. Pickbox Display
        self.pickbox_cb = QCheckBox("Show Selection Pickbox")
        self.pickbox_cb.setChecked(self.config.get('pickbox_enabled', True))
        self.form.addRow("Pickbox:", self.pickbox_cb)
        
        # 3. Pickbox Size
        self.pickbox_sb = QSpinBox()
        self.pickbox_sb.setRange(2, 30)
        self.pickbox_sb.setValue(self.config.get('pickbox_size', 6))
        self.form.addRow("Pickbox Size:", self.pickbox_sb)
        
        # 4. Color
        self.color_btn = QPushButton()
        self.current_color = QColor(self.config.get('crosshair_color', QColor(255, 255, 255, 120)))
        self._update_color_button()
        self.color_btn.clicked.connect(self.on_choose_color)
        self.form.addRow("Cursor Color:", self.color_btn)
        
        # 5. Opacity
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(0, 255)
        self.opacity_slider.setValue(self.current_color.alpha())
        self.opacity_slider.valueChanged.connect(self.on_opacity_changed)
        self.form.addRow("Opacity:", self.opacity_slider)
        
        self.layout.addLayout(self.form)
        
        # Buttons
        self.btn_layout = QHBoxLayout()
        self.ok_btn = QPushButton("Apply")
        self.cancel_btn = QPushButton("Cancel")
        self.btn_layout.addStretch()
        self.btn_layout.addWidget(self.ok_btn)
        self.btn_layout.addWidget(self.cancel_btn)
        self.layout.addLayout(self.btn_layout)
        
        self.ok_btn.clicked.connect(self.accept)
        self.cancel_btn.clicked.connect(self.reject)

    def _update_color_button(self):
        style = f"background-color: {self.current_color.name()}; min-height: 20px;"
        self.color_btn.setStyleSheet(style)

    def on_choose_color(self):
        color = QColorDialog.getColor(self.current_color, self, "Select Cursor Color")
        if color.isValid():
            # Keep existing alpha
            alpha = self.current_color.alpha()
            self.current_color = color
            self.current_color.setAlpha(alpha)
            self._update_color_button()

    def on_opacity_changed(self, value):
        self.current_color.setAlpha(value)

    def get_config(self):
        return {
            'crosshair_enabled': self.crosshair_cb.isChecked(),
            'pickbox_enabled': self.pickbox_cb.isChecked(),
            'pickbox_size': self.pickbox_sb.setValue(self.pickbox_sb.value()) or self.pickbox_sb.value(),
            'crosshair_color': self.current_color
        }

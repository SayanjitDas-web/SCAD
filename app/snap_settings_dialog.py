from PySide6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QLabel, 
                              QPushButton, QCheckBox, QGridLayout, QSlider, QGroupBox)
from PySide6.QtCore import Qt
from app.snap_engine import SnapType, SNAP_LABELS

class SnapSettingsDialog(QDialog):
    def __init__(self, snap_engine, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Drafting Settings - Objects Snap")
        self.setMinimumWidth(350)
        self.snap_engine = snap_engine
        
        layout = QVBoxLayout(self)
        
        # Snap Modes Group
        modes_group = QGroupBox("Object Snap Modes")
        grid = QGridLayout(modes_group)
        self.checkboxes = {}
        
        # Display in 2 columns
        snaps = list(SnapType)
        for i, snap in enumerate(snaps):
            if snap == SnapType.GRID: continue # Grid is usually separate in CAD
            
            cb = QCheckBox(SNAP_LABELS.get(snap, str(snap)))
            cb.setChecked(snap in self.snap_engine.enabled_snaps)
            self.checkboxes[snap] = cb
            grid.addWidget(cb, i // 2, i % 2)
        
        layout.addWidget(modes_group)
        
        # Sensitivity Group
        sens_group = QGroupBox("Snap Sensitivity")
        sens_layout = QVBoxLayout(sens_group)
        
        self.radius_label = QLabel(f"Snap Radius: {self.snap_engine.snap_threshold_px} px")
        sens_layout.addWidget(self.radius_label)
        
        self.radius_slider = QSlider(Qt.Orientation.Horizontal)
        self.radius_slider.setRange(5, 50)
        self.radius_slider.setValue(self.snap_engine.snap_threshold_px)
        self.radius_slider.valueChanged.connect(self.on_radius_changed)
        sens_layout.addWidget(self.radius_slider)
        
        layout.addWidget(sens_group)
        
        # Buttons
        btn_layout = QHBoxLayout()
        select_all_btn = QPushButton("Select All")
        select_all_btn.clicked.connect(self.select_all)
        clear_all_btn = QPushButton("Clear All")
        clear_all_btn.clicked.connect(self.clear_all)
        
        ok_btn = QPushButton("OK")
        ok_btn.setDefault(True)
        ok_btn.clicked.connect(self.accept)
        
        btn_layout.addWidget(select_all_btn)
        btn_layout.addWidget(clear_all_btn)
        btn_layout.addStretch()
        btn_layout.addWidget(ok_btn)
        
        layout.addLayout(btn_layout)

    def on_radius_changed(self, value):
        self.radius_label.setText(f"Snap Radius: {value} px")
        self.snap_engine.snap_threshold_px = value

    def select_all(self):
        for cb in self.checkboxes.values():
            cb.setChecked(True)

    def clear_all(self):
        for cb in self.checkboxes.values():
            cb.setChecked(False)

    def accept(self):
        # Update snap engine
        for snap, cb in self.checkboxes.items():
            self.snap_engine.toggle(snap, cb.isChecked())
        super().accept()

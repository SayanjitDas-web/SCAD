from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QPushButton, 
                             QTableWidget, QTableWidgetItem, QHeaderView, QColorDialog,
                             QAbstractItemView)
from PySide6.QtCore import Signal, Qt
from PySide6.QtGui import QColor, QIcon

class LayerPanel(QWidget):
    layer_changed = Signal() # Emitted when visibility, color, or locks change
    active_layer_changed = Signal(str) # Emitted when a new active layer is set

    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(5, 5, 5, 5)
        
        # Toolbar for Layer operations
        self.toolbar_layout = QHBoxLayout()
        self.add_btn = QPushButton("+ Layer")
        self.del_btn = QPushButton("- Layer")
        self.toolbar_layout.addWidget(self.add_btn)
        self.toolbar_layout.addWidget(self.del_btn)
        self.toolbar_layout.addStretch()
        self.layout.addLayout(self.toolbar_layout)
        
        # Table for Layers
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["V", "L", "Color", "Name"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.setColumnWidth(0, 25)
        self.table.setColumnWidth(1, 25)
        self.table.setColumnWidth(2, 50)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.layout.addWidget(self.table)
        
        self.table.cellClicked.connect(self.on_cell_clicked)
        self.table.itemChanged.connect(self.on_item_changed)
        self.add_btn.clicked.connect(self.on_add_layer)
        self.del_btn.clicked.connect(self.on_del_layer)
        
        self.project = None
        self._updating = False

    def set_project(self, project):
        self.project = project
        self.refresh()

    def refresh(self):
        if not self.project: return
        self._updating = True
        self.table.setRowCount(0)
        for layer in self.project.layers:
            row = self.table.rowCount()
            self.table.insertRow(row)
            
            # Visible
            vis_item = QTableWidgetItem("👁" if layer.visible else "◌")
            vis_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            vis_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table.setItem(row, 0, vis_item)
            
            # Locked
            lock_item = QTableWidgetItem("🔒" if layer.locked else "🔓")
            lock_item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            lock_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table.setItem(row, 1, lock_item)
            
            # Color
            color_item = QTableWidgetItem()
            color_item.setBackground(QColor(layer.color))
            color_item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.table.setItem(row, 2, color_item)
            
            # Name
            name_item = QTableWidgetItem(layer.name)
            if layer.id == self.project.active_layer_id:
                font = name_item.font()
                font.setBold(True)
                name_item.setFont(font)
                name_item.setText(layer.name + " (Active)")
            self.table.setItem(row, 3, name_item)
            
            # Store ID in data
            name_item.setData(Qt.ItemDataRole.UserRole, layer.id)
            
        self._updating = False

    def on_cell_clicked(self, row, col):
        if not self.project: return
        layer_id = self.table.item(row, 3).data(Qt.ItemDataRole.UserRole)
        layer = next((l for l in self.project.layers if l.id == layer_id), None)
        if not layer: return
        
        if col == 0: # Toggle Visible
            layer.visible = not layer.visible
            self.refresh()
            self.layer_changed.emit()
        elif col == 1: # Toggle Lock
            layer.locked = not layer.locked
            self.refresh()
            self.layer_changed.emit()
        elif col == 2: # Set Color
            color = QColorDialog.getColor(QColor(layer.color), self)
            if color.isValid():
                layer.color = color.name()
                self.refresh()
                self.layer_changed.emit()
        elif col == 3: # Set Active
            self.project.active_layer_id = layer.id
            self.refresh()
            self.active_layer_changed.emit(layer.id)

    def on_item_changed(self, item):
        if self._updating or not self.project: return
        if item.column() == 3: # Name changed
            row = item.row()
            layer_id = item.data(Qt.ItemDataRole.UserRole)
            layer = next((l for l in self.project.layers if l.id == layer_id), None)
            if layer:
                new_name = item.text().replace(" (Active)", "")
                layer.name = new_name
                self.layer_changed.emit()

    def on_add_layer(self):
        if not self.project: return
        from app.models import Layer
        new_layer = Layer(name=f"Layer {len(self.project.layers)}")
        self.project.layers.append(new_layer)
        self.refresh()
        self.layer_changed.emit()

    def on_del_layer(self):
        if not self.project: return
        row = self.table.currentRow()
        if row < 0: return
        layer_id = self.table.item(row, 3).data(Qt.ItemDataRole.UserRole)
        
        if layer_id == "0": # Cannot delete default layer
            return
            
        self.project.layers = [l for l in self.project.layers if l.id != layer_id]
        if self.project.active_layer_id == layer_id:
            self.project.active_layer_id = "0"
            
        self.refresh()
        self.layer_changed.emit()
        self.active_layer_changed.emit(self.project.active_layer_id)

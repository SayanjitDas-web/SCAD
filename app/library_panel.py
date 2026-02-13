from PySide6.QtWidgets import (QWidget, QVBoxLayout, QTreeWidget, QTreeWidgetItem, 
                             QPushButton, QLabel, QHBoxLayout)
from PySide6.QtCore import Qt, Signal
from app.standard_library import BLOCK_LIBRARY

class BlockLibraryPanel(QWidget):
    block_selected = Signal(str) # Emits block_id
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        
        self.header = QLabel("<b>Standard Block Library</b>")
        self.header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.layout.addWidget(self.header)
        
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setColumnCount(1)
        self.layout.addWidget(self.tree)
        
        self.populate_library()
        
        self.insert_btn = QPushButton("Insert Block")
        self.insert_btn.setEnabled(False)
        self.insert_btn.clicked.connect(self.on_insert_clicked)
        self.layout.addWidget(self.insert_btn)
        
        self.tree.itemSelectionChanged.connect(self.on_selection_changed)
        
    def populate_library(self):
        self.tree.clear()
        for category, blocks in BLOCK_LIBRARY.items():
            cat_item = QTreeWidgetItem([category.capitalize()])
            cat_item.setFlags(cat_item.flags() & ~Qt.ItemFlag.ItemIsSelectable)
            self.tree.addTopLevelItem(cat_item)
            
            for block_id, info in blocks.items():
                block_item = QTreeWidgetItem([info["name"]])
                block_item.setData(0, Qt.ItemDataRole.UserRole, block_id)
                cat_item.addChild(block_item)
        
        self.tree.expandAll()
        
    def on_selection_changed(self):
        selected = self.tree.selectedItems()
        if selected and selected[0].data(0, Qt.ItemDataRole.UserRole):
            self.insert_btn.setEnabled(True)
        else:
            self.insert_btn.setEnabled(False)
            
    def on_insert_clicked(self):
        selected = self.tree.selectedItems()
        if selected:
            block_id = selected[0].data(0, Qt.ItemDataRole.UserRole)
            if block_id:
                self.block_selected.emit(block_id)

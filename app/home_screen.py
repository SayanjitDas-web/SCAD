from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel, 
                             QPushButton, QListWidget, QListWidgetItem, QFrame, QLineEdit)
from PySide6.QtCore import Qt, Signal, QSize
from PySide6.QtGui import QFont, QIcon, QPixmap
import os

class ProjectItemWidget(QWidget):
    delete_requested = Signal(str)
    
    def __init__(self, name, path, timestamp, parent=None):
        super().__init__(parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(15)
        
        # Thumbnail
        self.thumb_label = QLabel()
        self.thumb_label.setFixedSize(120, 90)
        self.thumb_label.setStyleSheet("background: #1e1e1e; border: 1px solid #444; border-radius: 3px;")
        self.thumb_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        import os
        thumb_path = path + ".png"
        if os.path.exists(thumb_path):
            pixmap = QPixmap(thumb_path)
            self.thumb_label.setPixmap(pixmap.scaled(self.thumb_label.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        else:
            self.thumb_label.setText("No Preview")
            self.thumb_label.setStyleSheet("background: #1e1e1e; border: 1px solid #444; border-radius: 3px; color: #555; font-size: 10px;")

        layout.addWidget(self.thumb_label)
        
        info_layout = QVBoxLayout()
        name_label = QLabel(name)
        name_label.setStyleSheet("font-weight: bold; font-size: 14px; color: #fff;")
        
        # Format timestamp nicely
        try:
            from datetime import datetime
            time_obj = datetime.fromisoformat(timestamp)
            time_str = time_obj.strftime("%Y-%m-%d %H:%M")
        except:
            time_str = timestamp

        meta_label = QLabel(f"Path: {path}  |  Last Updated: {time_str}")
        meta_label.setStyleSheet("color: #888; font-size: 10px;")
        
        info_layout.addWidget(name_label)
        info_layout.addWidget(meta_label)
        layout.addLayout(info_layout)
        
        layout.addStretch()
        
        self.open_btn = QPushButton("Open")
        self.open_btn.setFixedWidth(80)
        self.open_btn.setStyleSheet("""
            QPushButton { background: #0078d4; color: white; border: none; padding: 5px; border-radius: 3px; }
            QPushButton:hover { background: #006abc; }
        """)
        
        self.del_btn = QPushButton("Delete")
        self.del_btn.setFixedWidth(80)
        self.del_btn.setStyleSheet("""
            QPushButton { background: #444; color: #ccc; border: none; padding: 5px; border-radius: 3px; }
            QPushButton:hover { background: #c42b1c; color: white; }
        """)
        self.del_btn.clicked.connect(lambda checked=False: self.delete_requested.emit(path))
        
        layout.addWidget(self.open_btn)
        layout.addWidget(self.del_btn)

class HomeScreen(QWidget):
    project_selected = Signal(str)  # Emits path
    project_deleted = Signal(str)   # Emits path
    new_project_requested = Signal()

    def __init__(self, database, parent=None):
        super().__init__(parent)
        self.db = database
        self.layout = QHBoxLayout(self)
        self.layout.setContentsMargins(50, 50, 50, 50)
        self.layout.setSpacing(40)
        
        self.setup_left_panel()
        self.setup_right_panel()
        
        self.refresh_recent_projects()

    def setup_left_panel(self):
        left_panel = QFrame()
        left_layout = QVBoxLayout(left_panel)
        left_layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        title = QLabel("SCAD")
        title.setFont(QFont("Segoe UI", 32, QFont.Weight.Bold))
        title.setStyleSheet("color: #0078d4; margin-bottom: 20px;")
        
        subtitle = QLabel("Design. Professional. Fast.")
        subtitle.setStyleSheet("color: #aaa; margin-bottom: 40px;")
        
        self.new_btn = QPushButton("New Project")
        self.new_btn.setFixedHeight(50)
        self.new_btn.setFixedWidth(200)
        self.new_btn.clicked.connect(self.new_project_requested.emit)
        
        self.resume_btn = QPushButton("Resume Current Drawing")
        self.resume_btn.setFixedHeight(50)
        self.resume_btn.setFixedWidth(200)
        self.resume_btn.setVisible(False)
        self.resume_btn.setStyleSheet("""
            QPushButton { background: #2d2d2d; border: 1px solid #0078d4; color: #0078d4; font-weight: bold; }
            QPushButton:hover { background: #0078d4; color: white; }
        """)
        
        self.open_btn = QPushButton("Open Project...")
        self.open_btn.setFixedHeight(50)
        self.open_btn.setFixedWidth(200)
        
        left_layout.addWidget(title)
        left_layout.addWidget(subtitle)
        left_layout.addWidget(self.resume_btn)
        left_layout.addWidget(self.new_btn)
        left_layout.addWidget(self.open_btn)
        
        left_layout.addSpacing(40)
        self.setup_api_key_section(left_layout)
        
        left_layout.addStretch()
        
        self.layout.addWidget(left_panel, 1)

    def setup_api_key_section(self, layout):
        api_frame = QFrame()
        api_frame.setStyleSheet("""
            QFrame { 
                background: #2d2d2d; 
                border: 1px solid #444; 
                border-radius: 5px; 
                padding: 10px;
                max-width: 250px;
            }
        """)
        api_layout = QVBoxLayout(api_frame)
        
        api_label = QLabel("Gemini AI API Key")
        api_label.setStyleSheet("color: #aaa; font-size: 11px; font-weight: bold;")
        
        self.api_input = QLineEdit()
        self.api_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_input.setPlaceholderText("Enter API Key...")
        
        # Load existing key
        existing_key = self.db.get_setting("gemini_api_key", "")
        self.api_input.setText(existing_key)
        
        self.api_input.setStyleSheet("""
            QLineEdit { 
                background: #1e1e1e; 
                border: 1px solid #555; 
                color: #fff; 
                padding: 5px; 
                border-radius: 3px;
            }
            QLineEdit:focus { border: 1px solid #0078d4; }
        """)
        self.api_input.textChanged.connect(self.on_api_key_changed)
        
        api_layout.addWidget(api_label)
        api_layout.addWidget(self.api_input)
        
        layout.addWidget(api_frame, 0, Qt.AlignmentFlag.AlignCenter)

    def on_api_key_changed(self, text):
        self.db.set_setting("gemini_api_key", text.strip())

    def set_resume_available(self, available):
        self.resume_btn.setVisible(available)

    def setup_right_panel(self):
        right_panel = QFrame()
        right_layout = QVBoxLayout(right_panel)
        
        recent_label = QLabel("Recent Works")
        recent_label.setFont(QFont("Segoe UI", 18, QFont.Weight.Bold))
        recent_label.setStyleSheet("color: #ddd; margin-bottom: 15px;")
        
        self.recent_list = QListWidget()
        self.recent_list.setStyleSheet("""
            QListWidget { background: #2d2d2d; border: 1px solid #444; border-radius: 5px; outline: none; }
            QListWidget::item { border-bottom: 1px solid #333; }
            QListWidget::item:selected { background: transparent; }
        """)
        
        right_layout.addWidget(recent_label)
        right_layout.addWidget(self.recent_list)
        
        self.layout.addWidget(right_panel, 2)

    def refresh_recent_projects(self):
        self.recent_list.clear()
        projects = self.db.get_recent_projects()
        for name, path, timestamp in projects:
            item = QListWidgetItem(self.recent_list)
            widget = ProjectItemWidget(name, path, timestamp)
            widget.open_btn.clicked.connect(lambda checked=False, p=path: self.project_selected.emit(p))
            widget.delete_requested.connect(self.project_deleted.emit)
            item.setSizeHint(widget.sizeHint())
            self.recent_list.addItem(item)
            self.recent_list.setItemWidget(item, widget)

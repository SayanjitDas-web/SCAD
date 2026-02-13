from PySide6.QtWidgets import (QTabWidget, QWidget, QHBoxLayout, QToolButton, 
                             QSizePolicy, QVBoxLayout, QLabel, QScrollArea)
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon

class RibbonTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        
        # Main layout for the tab widget
        self.main_layout = QVBoxLayout(self)
        self.main_layout.setContentsMargins(0, 0, 0, 0)
        self.main_layout.setSpacing(0)

        # Scroll Area to handle horizontal overflow
        self.scroll_area = QScrollArea()
        self.scroll_area.setWidgetResizable(True)
        self.scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scroll_area.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll_area.setFrameShape(QScrollArea.Shape.NoFrame)
        self.scroll_area.setStyleSheet("background: transparent; border: none;")

        # Container widget for ribbon groups
        self.content_widget = QWidget()
        self.content_widget.setStyleSheet("background: transparent;")
        self.content_layout = QHBoxLayout(self.content_widget)
        self.content_layout.setContentsMargins(2, 2, 2, 8) # Added more bottom margin for scrollbar
        self.content_layout.setSpacing(3)
        self.content_layout.setAlignment(Qt.AlignmentFlag.AlignLeft)
        
        # Style the scrollbar to be thin and non-obtrusive
        self.scroll_area.horizontalScrollBar().setStyleSheet("""
            QScrollBar:horizontal {
                height: 6px;
                background: #2b2b2b;
                margin: 0px 0px 0px 0px;
            }
            QScrollBar::handle:horizontal {
                background: #555;
                min-width: 20px;
                border-radius: 3px;
            }
            QScrollBar::handle:horizontal:hover {
                background: #0078d4;
            }
            QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {
                width: 0px;
            }
        """)

        self.scroll_area.setWidget(self.content_widget)
        self.main_layout.addWidget(self.scroll_area)

    def add_group(self, label):
        group_widget = QWidget()
        group_layout = QVBoxLayout(group_widget)
        group_layout.setContentsMargins(0, 0, 0, 0)
        group_layout.setSpacing(2)
        
        buttons_layout = QHBoxLayout()
        buttons_layout.setSpacing(5)
        
        group_layout.addLayout(buttons_layout)
        
        group_label = QLabel(label)
        group_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        group_label.setStyleSheet("font-size: 10px; color: #888;")
        group_layout.addWidget(group_label)
        
        self.content_layout.addWidget(group_widget)
        
        # Vertical separator
        separator = QWidget()
        separator.setFixedWidth(1)
        separator.setStyleSheet("background-color: #444;")
        self.content_layout.addWidget(separator)
        
        return buttons_layout

class RibbonWidget(QTabWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(130) # Increased from 120 to accommodate scrollbar
        self.setStyleSheet("""
            QTabWidget::pane { border-top: 1px solid #333; background: #2b2b2b; top: -1px; }
            QTabBar::tab { 
                background: #333; color: #aaa; padding: 6px 25px; 
                border: 1px solid #444; border-bottom: none;
                border-top-left-radius: 4px; border-top-right-radius: 4px;
                margin-right: 2px;
            }
            QTabBar::tab:selected { background: #2b2b2b; color: #fff; border-bottom: 2px solid #0078d4; }
            QTabBar::tab:hover { background: #444; }
        """)
        
        self.setup_tabs()

    def setup_tabs(self):
        # Home Tab
        self.home_tab = RibbonTab()
        self.addTab(self.home_tab, "Home")
        
        # View Tab
        self.view_tab = RibbonTab()
        self.addTab(self.view_tab, "View")
        
        # Project Tab
        self.project_tab = RibbonTab()
        self.addTab(self.project_tab, "Project")

    def create_ribbon_button(self, name, icon_char=None):
        button = QToolButton()
        button.setText(name)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        button.setIconSize(QSize(24, 24))
        button.setFixedSize(58, 80)
        
        # We can use QStyle or unicode for placeholders if icons missing
        if icon_char:
            # We'll handle icons in main window for now
            pass

        button.setStyleSheet("""
            QToolButton { 
                border: 1px solid transparent; background: transparent; 
                padding: 8px; color: #ddd; font-size: 10px;
            }
            QToolButton:hover { background: #444; border: 1px solid #555; border-radius: 4px; }
            QToolButton:pressed { background: #555; }
            QToolButton:checked { background: #0078d4; color: white; }
        """)
        return button

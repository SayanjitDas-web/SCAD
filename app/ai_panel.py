from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, 
                             QLineEdit, QPushButton, QLabel, QFrame, QScrollArea, QComboBox)
from PySide6.QtCore import Signal, Qt, QThread
from app.ai_engine import AIEngine, DesignMode, DesignSegment

class AILoaderThread(QThread):
    """Background thread to handle multi-step AI planning and iterative drafting."""
    step_finished = Signal(str, int, int) # task_desc, current_step, total_steps
    finished = Signal(dict)
    
    def __init__(self, ai_engine, prompt, mode, segment, unit):
        super().__init__()
        self.ai = ai_engine
        self.prompt = prompt
        self.mode = mode
        self.segment = segment
        self.unit = unit
        self._is_running = True
        
    def run(self):
        import time
        all_shapes = []
        
        # 1. PLANNING PHASE
        plan_result = self.ai.create_design_plan(self.prompt, self.mode, self.segment, self.unit)
        if "error" in plan_result:
            self.finished.emit(plan_result)
            return
            
        plan = plan_result.get("plan", [])
        if not plan:
            self.finished.emit({"error": "AI could not generate a design plan."})
            return
            
        # 2. EXECUTION PHASE (Iterative)
        total_steps = len(plan)
        for i, task in enumerate(plan):
            if not self._is_running: break
            
            self.step_finished.emit(task, i + 1, total_steps)
            
            # Generate Spatial Context for token-efficiency
            spatial_context = self.ai.summarize_geometry(all_shapes)
            
            # Execute sub-task
            result = self.ai.generate_subtask_geometry(
                task, plan, spatial_context, self.mode, self.segment, self.unit
            )
            
            if "error" in result:
                self.finished.emit({"error": f"Step {i+1} Failed: {result['error']}"})
                return
                
            all_shapes.extend(result.get("shapes", []))
            
            # RATE LIMITING: 8 rpm = 1 call every 7.5 seconds
            # Wait unless it's the last step
            if i < total_steps - 1:
                time.sleep(7.5) 
        
        self.finished.emit({"shapes": all_shapes, "plan": plan})

    def stop(self):
        self._is_running = False

class AIChatPanel(QWidget):
    shapes_generated = Signal(list) # List of shape objects
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.ai = AIEngine()
        self.generated_shapes = []
        self.loader_thread = None
        
        self.layout = QVBoxLayout(self)
        self.layout.setContentsMargins(10, 10, 10, 10)
        self.layout.setSpacing(10)
        
        # Header
        header = QLabel("AI CAD Designer Pro")
        header.setStyleSheet("font-size: 16px; font-weight: bold; color: #0078d4;")
        self.layout.addWidget(header)

        # Mode & Unit Selection
        selection_frame = QFrame()
        selection_frame.setStyleSheet("background: #2d2d2d; border-radius: 4px; border: 1px solid #3d3d3d;")
        selection_layout = QVBoxLayout(selection_frame)
        selection_layout.setSpacing(5)

        # Mode Selector
        mode_row = QHBoxLayout()
        mode_row.addWidget(QLabel("Design Mode:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItem("General CAD", DesignMode.GENERAL)
        self.mode_combo.addItem("Architectural", DesignMode.ARCHITECTURAL)
        self.mode_combo.addItem("Mechanical", DesignMode.MECHANICAL)
        self.mode_combo.addItem("Electrical", DesignMode.ELECTRICAL)
        self.mode_combo.currentIndexChanged.connect(self.on_mode_changed)
        mode_row.addWidget(self.mode_combo)
        selection_layout.addLayout(mode_row)

        # Segment Selector
        segment_row = QHBoxLayout()
        segment_row.addWidget(QLabel("Design Segment:"))
        self.segment_combo = QComboBox()
        segment_row.addWidget(self.segment_combo)
        selection_layout.addLayout(segment_row)

        # Unit Selector
        unit_row = QHBoxLayout()
        unit_row.addWidget(QLabel("Operating Unit:"))
        self.unit_combo = QComboBox()
        self.unit_combo.addItems(["mm", "cm", "m", "inch", "ft"])
        unit_row.addWidget(self.unit_combo)
        selection_layout.addLayout(unit_row)

        self.layout.addWidget(selection_frame)
        
        # Initial population of segments
        self.on_mode_changed(0)
        
        # Chat History
        self.chat_history = QTextEdit()
        self.chat_history.setReadOnly(True)
        self.chat_history.setStyleSheet("""
            QTextEdit { 
                background: #252526; 
                border: 1px solid #333; 
                border-radius: 4px;
                color: #ddd;
                font-family: 'Segoe UI', sans-serif;
            }
        """)
        self.layout.addWidget(self.chat_history, 1)
        
        # Input Area
        input_container = QVBoxLayout()
        input_container.setSpacing(5)
        
        self.input_field = QLineEdit()
        self.input_field.setPlaceholderText("Describe your design...")
        self.input_field.setStyleSheet("""
            QLineEdit { 
                background: #333; 
                border: 1px solid #444; 
                border-radius: 4px; 
                padding: 8px;
                color: white;
            }
            QLineEdit:focus { border: 1px solid #0078d4; }
        """)
        self.input_field.returnPressed.connect(self.on_generate)
        input_container.addWidget(self.input_field)
        
        # Buttons
        btn_layout = QHBoxLayout()
        
        self.generate_btn = QPushButton("Generate")
        self.generate_btn.setStyleSheet("""
            QPushButton { 
                background: #0078d4; 
                color: white; 
                border: none; 
                padding: 8px 15px; 
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton:hover { background: #0086f0; }
            QPushButton:disabled { background: #444; color: #888; }
        """)
        self.generate_btn.clicked.connect(self.on_generate)
        
        self.clear_btn = QPushButton("Clear")
        self.clear_btn.setStyleSheet("background: #444; color: white; border: none; padding: 8px 15px; border-radius: 4px;")
        self.clear_btn.clicked.connect(self.on_clear)
        
        btn_layout.addWidget(self.generate_btn)
        btn_layout.addWidget(self.clear_btn)
        input_container.addLayout(btn_layout)
        
        self.layout.addLayout(input_container)
        
        # Action
        self.apply_btn = QPushButton("Apply to Drawing")
        self.apply_btn.setEnabled(False)
        self.apply_btn.setStyleSheet("""
            QPushButton { 
                background: #28a745; 
                color: white; 
                border: none; 
                padding: 10px; 
                border-radius: 4px;
            }
            QPushButton:disabled { background: #333; color: #666; }
        """)
        self.apply_btn.clicked.connect(self.on_apply)
        self.layout.addWidget(self.apply_btn)

        self.add_message("System", "Ready for professional design generation.")

    def on_mode_changed(self, index):
        mode = self.mode_combo.currentData()
        self.segment_combo.clear()
        
        if mode == DesignMode.ARCHITECTURAL:
            self.unit_combo.setCurrentText("inch")
            self.segment_combo.addItem("Full Floor Plan", DesignSegment.ARCH_PLAN)
            self.segment_combo.addItem("Walls & Structure Only", DesignSegment.ARCH_WALLS)
            self.segment_combo.addItem("Interior Furniture", DesignSegment.ARCH_FURNITURE)
            self.segment_combo.addItem("Dimensions & Labels", DesignSegment.ARCH_ANNOTATION)
        elif mode == DesignMode.MECHANICAL:
            self.unit_combo.setCurrentText("mm")
            self.segment_combo.addItem("Full Component Design", DesignSegment.MECH_FULL)
            self.segment_combo.addItem("Profile/Outline Only", DesignSegment.MECH_PROFILE)
            self.segment_combo.addItem("Holes & Feature Pattern", DesignSegment.MECH_HOLES)
        elif mode == DesignMode.ELECTRICAL:
            self.unit_combo.setCurrentText("mm")
            self.segment_combo.addItem("Full Circuit Schematic", DesignSegment.ELEC_SCHEMATIC)
            self.segment_combo.addItem("Component Placement Only", DesignSegment.ELEC_COMPONENTS)
            self.segment_combo.addItem("Wiring/Netlist Only", DesignSegment.ELEC_WIRING)
        else:
            self.segment_combo.addItem("Full Professional Design", DesignSegment.FULL_DESIGN)
            self.segment_combo.addItem("Outline/Outer Boundary Only", DesignSegment.OUTLINE_ONLY)

    def add_message(self, sender, text):
        color = "#0078d4" if sender == "You" else "#28a745" if sender == "AI" else "#888"
        self.chat_history.append(f"<b style='color: {color}'>{sender}:</b> {text}")
        sb = self.chat_history.verticalScrollBar()
        sb.setValue(sb.maximum())

    def on_generate(self):
        prompt = self.input_field.text().strip()
        if not prompt: return
        
        if not self.ai.is_configured():
            self.add_message("System", "Error: Gemini API Key not found.")
            return

        mode = self.mode_combo.currentData()
        segment = self.segment_combo.currentData()
        unit = self.unit_combo.currentText()
        
        self.add_message("You", f"[{mode.value} | {segment.value}] {prompt}")
        self.input_field.clear()
        self.generate_btn.setEnabled(False)
        self.apply_btn.setEnabled(False)
        
        self.add_message("AI", "Creating focused design plan...")
        
        # Start background thread
        self.loader_thread = AILoaderThread(self.ai, prompt, mode, segment, unit)
        self.loader_thread.step_finished.connect(self.on_step_started)
        self.loader_thread.finished.connect(self.handle_generation_result)
        self.loader_thread.start()

    def on_step_started(self, task, current, total):
        self.add_message("AI", f"<b>Step {current}/{total}:</b> {task}...")

    def handle_generation_result(self, result):
        """Processes the final result from the multi-step background thread."""
        if "error" in result:
            self.add_message("AI", f"Error: {result['error']}")
        else:
            shapes_data = result.get("shapes", [])
            # Convert raw types to model objects
            self.generated_shapes = self.ai.parse_shapes(shapes_data)
            
            if self.generated_shapes:
                msg = f"Completed focused design with {len(self.generated_shapes)} professional shapes."
                self.add_message("AI", msg)
                self.apply_btn.setEnabled(True)
            else:
                self.add_message("AI", "Could not generate focused geometry. Please refine your request.")
        
        self.generate_btn.setEnabled(True)
        self.loader_thread = None

    def on_apply(self):
        if self.generated_shapes:
            self.shapes_generated.emit(self.generated_shapes)
            self.add_message("System", "Shapes applied to active project.")
            self.generated_shapes = []
            self.apply_btn.setEnabled(False)

    def on_clear(self):
        self.chat_history.clear()
        self.generated_shapes = []
        self.apply_btn.setEnabled(False)
        self.add_message("System", "History cleared.")

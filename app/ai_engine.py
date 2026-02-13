import os
import json
from google import genai
from app.models import Line, Rectangle, Circle, Ellipse, Arc, Polyline, Project
from enum import Enum
from app.standard_library import BLOCK_LIBRARY, get_all_blocks_flat

class DesignMode(Enum):
    GENERAL = "General CAD"
    ARCHITECTURAL = "Architectural"
    MECHANICAL = "Mechanical"
    ELECTRICAL = "Electrical"

class DesignSegment(Enum):
    # General
    FULL_DESIGN = "Full Professional Design"
    OUTLINE_ONLY = "Outer Boundary/Outline Only"
    
    # Architectural
    ARCH_PLAN = "Full Floor Plan (Walls, Doors, Windows)"
    ARCH_WALLS = "Walls & Structure Only"
    ARCH_FURNITURE = "Interior Furniture Layout"
    ARCH_ANNOTATION = "Dimensions & Labels"
    
    # Mechanical
    MECH_FULL = "Full Component Design"
    MECH_PROFILE = "Inner/Outer Profile Only"
    MECH_HOLES = "Feature Pattern (Holes/Slots/Bolts)"
    
    # Electrical
    ELEC_SCHEMATIC = "Full Circuit Schematic"
    ELEC_COMPONENTS = "Component Placement Only"
    ELEC_WIRING = "Wiring/Netlist Only"


class AIEngine:
    def __init__(self, api_key=None):
        self.client = None
        self.api_key = None
        self.model_name = 'gemini-2.5-flash' # Upgraded to latest 2.0
        self.reconfigure(api_key or os.environ.get("GEMINI_API_KEY"))

    def reconfigure(self, api_key):
        if api_key:
            self.api_key = api_key
            self.client = genai.Client(api_key=self.api_key)

    def is_configured(self):
        return self.api_key is not None

    def summarize_geometry(self, shapes_data):
        """Converts raw shape data into a compact text summary for spatial awareness."""
        summary = []
        for s in shapes_data:
            stype = s.get("type")
            try:
                if stype == "line":
                    summary.append(f"L({s['x1']},{s['y1']}|{s['x2']},{s['y2']})")
                elif stype == "rect":
                    summary.append(f"R({s['x']},{s['y']}|{s['width']}x{s['height']})")
                elif stype == "circle":
                    summary.append(f"C({s['cx']},{s['cy']}|r{s['radius']})")
                elif stype == "polyline":
                    # Just start and end for brevity
                    pts = s.get("points", [])
                    if pts: summary.append(f"PL({pts[0]}-{pts[-1]})")
                # Arcs and Ellipses can be summarized by center/radius if needed
            except: continue
        return " ".join(summary) if summary else "None (Empty Canvas)"

    def _get_formatted_block_list(self):
        """Generates a clean, categorized list of blocks for the system prompt."""
        output = []
        for category, blocks in BLOCK_LIBRARY.items():
            ids = ", ".join([f'"{bid}"' for bid in blocks.keys()])
            output.append(f"- {category}: {ids}")
        return "\n".join(output)

    def get_system_prompt(self, mode=DesignMode.GENERAL, segment=DesignSegment.FULL_DESIGN, unit="mm"):
        base_prompt = f"""
You are an ELITE {mode.value} Design AI Agent with decades of experience in CAD engineering. 
Your current focus is: **{segment.value}**.

Your goal is to generate HIGH-DETAIL, professional 2D CAD geometry in JSON format.
Output ONLY a valid JSON array. No text, no markdown.

CORE COMPETENCIES:
- If the user provides a basic or vague prompt, use your professional judgment to generate a COMPLETE and FUNCTIONAL design.
- Infer missing details: windows for rooms, mounting holes for parts, wiring for schematics.
- Apply high-precision spatial reasoning and professional industry standards by default.

SUPPORTED SHAPES (JSON Schema):
- Line: {{"type": "line", "x1": float, "y1": float, "x2": float, "y2": float}}
- Rectangle: {{"type": "rect", "x": float, "y": float, "width": float, "height": float}}
- Circle: {{"type": "circle", "cx": float, "cy": float, "radius": float}}
- Ellipse: {{"type": "ellipse", "cx": float, "cy": float, "rx": float, "ry": float}}
- Arc: {{"type": "arc", "cx": float, "cy": float, "radius": float, "start_angle": float, "span_angle": float}}
- Polyline: {{"type": "polyline", "points": [[float, float], ...]}}
- Block Reference: {{"type": "block_ref", "block_name": str, "x": float, "y": float, "scale_x": optional float, "scale_y": optional float, "rotation": optional float}}
- Group: {{"type": "group", "members": [objects], "layer": str}}

PROFESSIONAL DRAFTING ENVIRONMENT:
- Coordinate System: Cartesian, Origin (0,0).
- Precise Tools Available: 
    * SCALE, OFFSET, MIRROR, TRIM, EXTEND.
- Quality Goal: High-precision engineering drafting.

DRAFTING STANDARDS (STRICT):
1. VERTEX MATCHING: If two lines/shapes meet at a corner, their coordinates MUST be IDENTICAL (e.g., Line1 x2=100.0, Line2 x1=100.0). No gaps allowed.
2. CLOSED LOOPS: Always prefer closed Polylines or Rectangles for room boundaries or part outlines.
3. COMPONENTIZATION: Use `block_ref` for standard symbols (Doors, Windows, Hardware). Do NOT draw these line-by-line.
4. LAYERING: Assign logical layer names: "WALLS", "FURNITURE", "HARDWARE", "WIRING".

STRICT BLOCK USAGE POLICY:
- You MUST ONLY use the `block_id` values listed below. 
- If the user requests a symbol or component (e.g., specific furniture, appliance, mechanical part) that is NOT in this library, you MUST OMIT it.
- DO NOT invent new block names. 
- DO NOT draw complex components using lines/rects if they are meant to be standard parts; if the part isn't in the library, don't draw it at all.

BUILT-IN BLOCK LIBRARY:
{self._get_formatted_block_list()}

CRITICAL CONTEXT:
- Operating Units: {unit}
- Scale: Generate designs at a realistic human/engineering scale.
- **SEGMENT TARGET**: Strictly focus on {segment.value}. 
- **SPATIAL AWARENESS**: DO NOT OVERLAP with existing geometry provided in prompts. Use shared boundaries (edges/points) only when logical for connections.

"""
        segment_rules = {
            DesignSegment.OUTLINE_ONLY: "STRICT: Generate ONLY the outer boundary/profile. No internal features, holes, or furniture.",
            DesignSegment.ARCH_WALLS: "STRICT: Generate ONLY walls and structural boundaries. Do NOT add doors, windows, furniture, or dimensions.",
            DesignSegment.ARCH_FURNITURE: "STRICT: Focus purely on interior furniture placement. Assume walls already exist.",
            DesignSegment.MECH_HOLES: "STRICT: Focus ONLY on hole/slot patterns. Do not generate the plate boundary unless essential for context.",
            DesignSegment.ELEC_WIRING: "STRICT: Focus ONLY on wire connections. Assume components are already placed."
        }
        
        base_prompt += f"\n{{segment_rules.get(segment, '')}}\n"
        mode_prompts = {
            DesignMode.ARCHITECTURAL: f"""
PROFESSIONAL GUIDELINES (ARCHITECTURAL - Senior Level):
1. SPATIAL REASONING: When designing rooms, always include external wall thickness (usually 6" or 150mm offset). 
2. INFERENCE: If the user asks for a 'room', add at least one door (32" or 800mm) and one window (default 36" or 900mm wide).
3. STANDARDS: Furniture should be at standard scales: Bed (60"x80"), Desk (30"x60"), Chair (18"x18").
4. CONVERSIONS: If input is in feet/inches (e.g. 10'6"), strictly convert to {unit} (10'6" = 126 inches).
5. LAYOUT: Center furniture logically. Place windows on logical 'exterior' walls.
6. **STRICT PART POLICY**: If a specific furniture or appliance (e.g., "Fridge", "Oven") is requested but is NOT in the library above, OMIT IT.
""",
            DesignMode.MECHANICAL: f"""
PROFESSIONAL GUIDELINES (MECHANICAL - Senior Level):
1. ENGINEERING PRECISION: Use exact decimals. Holes must be perfectly centered on faces or reference circles.
2. AUTOMATED FEATURES: If asked for a 'plate' or 'mount', add a hole pattern by default (e.g. 4 holes at corners).
3. BOLT CIRCLES: For circular parts, arrange features (holes/slots) on a Bolt Circle Diameter (BCD) using polar coordinates converted to x,y.
4. STANDARDS: Use standard clearance for bolts. M10 hole = 11mm diameter (5.5mm radius).
5. CLEARANCE: Ensure central holes exist for shafts or connectors in mounting plates.
6. **STRICT PART POLICY**: If a specific fastener or hardware (e.g., "M12 Bolt", "NEMA Mount") is requested but NOT in the library, OMIT IT.
""",
            DesignMode.ELECTRICAL: """
PROFESSIONAL GUIDELINES (ELECTRICAL - Senior Level):
1. SYMBOLOGY: Use professional schematic representations. 
   - Resistor: 10x4 rect or zigzag polyline.
   - Switch: A Line at a 30-degree angle from the wire.
   - Load/Outlet: A circle (radius 5) with internal features.
2. NETLIST LOGIC: If asked for a 'circuit', draw the source (battery/supply), the load, and connecting lines as wires. 
3. GRID ALIGNMENT: Align all components to a 10-unit grid for professional schematic neatness.
4. LABELS: Represent labels symbolically using small rectangles or distinct line patterns.
5. **STRICT PART POLICY**: If a specific symbol (e.g., "LED", "Inductor") is requested but NOT in the library, OMIT IT.
""",
            DesignMode.GENERAL: "Generate a detailed, multi-component CAD drawing based on the prompt. Don't be minimal; be comprehensive."
        }
        return base_prompt + mode_prompts.get(mode, "")

    def _repair_json_string(self, text):
        """Attempts to repair advanced JSON malformations from LLMs."""
        import re
        text = text.strip()
        
        # Remove thinking blocks
        if "<think>" in text:
            text = text.split("</think>")[-1].strip()
        
        # Remove markdown code blocks
        if text.startswith("```"):
            lines = text.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].startswith("```"):
                lines = lines[:-1]
            text = "\n".join(lines).strip()
            
        # FIX: Missing commas between objects: } { -> }, {
        text = re.sub(r'\}\s*\{', '}, {', text)
        
        # FIX: Trailing commas: , ] -> ] or , } -> }
        text = re.sub(r',\s*\]', ']', text)
        text = re.sub(r',\s*\}', '}', text)
        
        # Basic balance check/repair for truncated JSON
        if not text.endswith("]"):
            if text.endswith(","):
                text = text[:-1]
            if "{" in text and "}" not in text:
                text += "}"
            if "[" in text and "]" not in text:
                text += "]"
        
        return text

    def _regex_fallback_parse(self, text):
        """
        If json.loads fails, try to extract all individual { "type": ... } objects 
        using regex to salvage as much geometry as possible.
        """
        import re
        # Find everything between { and } that looks like a JSON object
        # This is a heuristic but often works for broken LLM output
        pattern = r'\{[^{}]*\}'
        matches = re.findall(pattern, text)
        
        extracted_shapes = []
        for match in matches:
            try:
                obj = json.loads(match)
                if "type" in obj:
                    extracted_shapes.append(obj)
            except:
                continue # Skip truly malformed segments
        return extracted_shapes

    def create_design_plan(self, prompt, mode=DesignMode.GENERAL, segment=DesignSegment.FULL_DESIGN, unit="mm"):
        """Analyzes a complex prompt and returns a list of logical sub-tasks."""
        if not self.client: return {"error": "API Key not configured."}
        
        planning_prompt = f"""
        You are a Senior CAD Project Planner. Break down the following request into a logical sequence of 2D CAD drafting steps (max 6 steps).
Input: "{prompt}"
Mode: {mode.value}
Segment/Focus: {segment.value}
Units: {unit}

PROFESSIONAL ENVIRONMENT:
- You have access to professional tools: SCALE (with Reference), OFFSET, MIRROR, TRIM, and EXTEND.
- Incorporate these terms into the drafting steps where logically appropriate (e.g., "Mirror the layout for symmetry", "Offset walls for thickness", "Scale the assembly to fit").

Output ONLY a JSON array of strings. Each string is a clear drafting task.
Example: ["Draw the outer foundation walls", "Offset walls for thickness", "Mirror the room layout for symmetry", "Scale the entire assembly for printing"]
"""
        try:
            response = self.client.models.generate_content(
                model=self.model_name,
                contents=planning_prompt,
                config={'response_mime_type': 'application/json'}
            )
            plan = json.loads(self._repair_json_string(response.text))
            return {"plan": plan}
        except Exception as e:
            return {"error": f"Planning Failed: {str(e)}"}

    def generate_subtask_geometry(self, subtask, full_plan, spatial_context, mode=DesignMode.GENERAL, segment=DesignSegment.FULL_DESIGN, unit="mm"):
        """Generates geometry for a specific step in a multi-step design plan."""
        if not self.client: return {"error": "API Key not configured."}
        
        system_prompt = self.get_system_prompt(mode, segment, unit)
        execution_prompt = f"""
PROJECT PLAN: {{json.dumps(full_plan)}}
CURRENT STEP: "{{subtask}}"
FOCUS SEGMENT: "{{segment.value}}"
SPATIAL CONTEXT (EXISTING OBJECTS): {spatial_context}

Your task is to generate ONLY the geometry for the CURRENT STEP. 
Ensure it aligns perfectly with the overall project plan and strictly respects the focus segment.
STRICT: DO NOT OVERLAP with the objects listed in SPATIAL CONTEXT. Use them as references for placement.
Output ONLY a valid JSON array of shapes.
"""
        return self.generate_design(execution_prompt, mode, segment, unit)

    def generate_design(self, prompt, mode=DesignMode.GENERAL, segment=DesignSegment.FULL_DESIGN, unit="mm"):
        if not self.client:
            return {"error": "API Key not configured."}

        system_prompt = self.get_system_prompt(mode, segment, unit)
        system_prompt += "\nIMPORTANT: Ensure the JSON array is complete and ALL commas and brackets are correctly placed. Do not truncate the output."
        
        for attempt in range(2): # 2 attempts
            try:
                response = self.client.models.generate_content(
                    model=self.model_name,
                    contents=prompt,
                    config={
                        'system_instruction': system_prompt,
                        'response_mime_type': 'application/json',
                        'max_output_tokens': 8192
                    }
                )
                
                raw_text = response.text
                text = self._repair_json_string(raw_text)
                
                try:
                    shapes_data = json.loads(text)
                    if not isinstance(shapes_data, list):
                        # Force it into a list if it returned a single object
                        shapes_data = [shapes_data]
                    return {"shapes": shapes_data}
                except json.JSONDecodeError:
                    # JSON failed, try Regex Fallback to salvage objects
                    salvaged = self._regex_fallback_parse(text)
                    if salvaged:
                        return {"shapes": salvaged, "warning": "Recovered from malformed JSON."}
                    
                    if attempt == 0:
                        prompt += " (IMPORTANT: Your previous response had a JSON format error. Please be extremely careful with commas and closing brackets.)"
                        continue
                    raise # Rethrow for the final error message
                    
            except Exception as e:
                if attempt == 1:
                    return {"error": f"Design Generation Failed: {str(e)}"}
        
        return {"error": "Failed to generate valid design after retries."}

    def parse_shapes(self, shapes_data, layer_id="0"):
        from app.models import Group, BlockReference
        shapes = []
        for data in shapes_data:
            stype = data.get("type")
            try:
                layer = data.get("layer", layer_id)
                if stype == "line":
                    shapes.append(Line(x1=data['x1'], y1=data['y1'], x2=data['x2'], y2=data['y2'], layer_id=layer))
                elif stype == "rect":
                    shapes.append(Rectangle(x=data['x'], y=data['y'], width=data['width'], height=data['height'], layer_id=layer))
                elif stype == "circle":
                    shapes.append(Circle(cx=data['cx'], cy=data['cy'], radius=data['radius'], layer_id=layer))
                elif stype == "ellipse":
                    shapes.append(Ellipse(cx=data['cx'], cy=data['cy'], rx=data['rx'], ry=data['ry'], layer_id=layer))
                elif stype == "arc":
                    shapes.append(Arc(cx=data['cx'], cy=data['cy'], radius=data['radius'], 
                                      start_angle=data['start_angle'], span_angle=data['span_angle'], layer_id=layer))
                elif stype == "polyline":
                    pts = [tuple(p) for p in data['points']]
                    shapes.append(Polyline(points=pts, layer_id=layer))
                elif stype == "block_ref":
                    shapes.append(BlockReference(
                        block_id=data['block_name'], # We use name-as-ID for standard blocks
                        x=data['x'], y=data['y'],
                        scale_x=data.get('scale_x', 1.0),
                        scale_y=data.get('scale_y', 1.0),
                        rotation=data.get('rotation', 0.0),
                        layer_id=layer
                    ))
                elif stype == "group":
                    members = self.parse_shapes(data.get("members", []), layer_id=layer)
                    if members:
                        shapes.append(Group(members=members, layer_id=layer))
            except (KeyError, ValueError):
                continue
        return shapes

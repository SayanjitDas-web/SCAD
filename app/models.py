from dataclasses import dataclass, field, asdict
from typing import List, Optional
import uuid
from app.units import UnitFormat, AngleFormat

@dataclass
class Layer:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "Layer 0"
    color: str = "#ffffff"
    visible: bool = True
    locked: bool = False

    def to_dict(self):
        return asdict(self)

@dataclass
class Shape:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    type: str = "shape"
    layer_id: str = "0" # "0" is default layer
    
    def to_dict(self):
        return asdict(self)

    def clone(self, **overrides):
        """Create a copy of this shape with a new ID."""
        from dataclasses import replace
        return replace(self, id=str(uuid.uuid4()), **overrides)

@dataclass
class Line(Shape):
    type: str = "line"
    x1: float = 0
    y1: float = 0
    x2: float = 0
    y2: float = 0

@dataclass
class Rectangle(Shape):
    type: str = "rectangle"
    x: float = 0
    y: float = 0
    width: float = 0
    height: float = 0

@dataclass
class Circle(Shape):
    type: str = "circle"
    cx: float = 0
    cy: float = 0
    radius: float = 0

@dataclass
class Ellipse(Shape):
    type: str = "ellipse"
    cx: float = 0
    cy: float = 0
    rx: float = 0
    ry: float = 0

@dataclass
class Arc(Shape):
    type: str = "arc"
    cx: float = 0
    cy: float = 0
    radius: float = 0
    start_angle: float = 0  # degrees
    span_angle: float = 90  # degrees

@dataclass
class Polyline(Shape):
    type: str = "polyline"
    points: List[tuple] = field(default_factory=list) # List of (x, y)

@dataclass
class DimensionLine(Shape):
    type: str = "dimension"
    x1: float = 0
    y1: float = 0
    x2: float = 0
    y2: float = 0
    text: Optional[str] = None # Custom text if set, otherwise auto-calculate
    offset: float = 40.0 # Distance from measured line

@dataclass
class Group(Shape):
    type: str = "group"
    members: List[Shape] = field(default_factory=list)

    def to_dict(self):
        d = asdict(self)
        d["members"] = [m.to_dict() for m in self.members]
        return d
        
    def clone(self, **overrides):
        """Deep clone of the group and all its members."""
        new_members = [m.clone() for m in self.members]
        from dataclasses import replace
        return replace(self, id=str(uuid.uuid4()), members=new_members, **overrides)

@dataclass
class BlockDefinition:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = "New Block"
    base_x: float = 0
    base_y: float = 0
    shapes: List[Shape] = field(default_factory=list)

    def to_dict(self):
        d = asdict(self)
        d["shapes"] = [s.to_dict() for s in self.shapes]
        return d

@dataclass
class BlockReference(Shape):
    type: str = "block_ref"
    block_id: str = ""
    x: float = 0
    y: float = 0
    scale_x: float = 1.0
    scale_y: float = 1.0
    rotation: float = 0.0 # degrees

    def to_dict(self):
        return asdict(self)

@dataclass
class Project:
    name: str
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    unit: str = "mm"
    linear_unit_format: int = UnitFormat.DECIMAL.value
    linear_precision: int = 2
    angle_unit_format: int = AngleFormat.DECIMAL_DEGREES.value
    angle_precision: int = 2
    shapes: List[Shape] = field(default_factory=list)
    layers: List[Layer] = field(default_factory=list)
    block_definitions: List[BlockDefinition] = field(default_factory=list)
    active_layer_id: str = "0"
    
    def __post_init__(self):
        if not self.layers:
            # Always ensure a default layer exists
            self.layers.append(Layer(id="0", name="0", color="#ffffff"))

    def to_dict(self):
        return {
            "name": self.name,
            "id": self.id,
            "unit": self.unit,
            "linear_unit_format": self.linear_unit_format,
            "linear_precision": self.linear_precision,
            "angle_unit_format": self.angle_unit_format,
            "angle_precision": self.angle_precision,
            "active_layer_id": self.active_layer_id,
            "layers": [l.to_dict() for l in self.layers],
            "block_definitions": [bd.to_dict() for bd in self.block_definitions],
            "shapes": [s.to_dict() for s in self.shapes]
        }

    @classmethod
    def from_dict(cls, data):
        project = cls(
            name=data["name"], 
            id=data["id"], 
            unit=data.get("unit", "mm"),
            linear_unit_format=data.get("linear_unit_format", UnitFormat.DECIMAL.value),
            linear_precision=data.get("linear_precision", 2),
            angle_unit_format=data.get("angle_unit_format", AngleFormat.DECIMAL_DEGREES.value),
            angle_precision=data.get("angle_precision", 2),
            active_layer_id=data.get("active_layer_id", "0")
        )
        # Load layers
        project.layers = []
        for l_data in data.get("layers", []):
            project.layers.append(Layer(**l_data))
        if not project.layers:
            project.layers.append(Layer(id="0", name="0", color="#ffffff"))

        type_map = {
            "line": Line,
            "rectangle": Rectangle,
            "circle": Circle,
            "ellipse": Ellipse,
            "arc": Arc,
            "polyline": Polyline,
            "dimension": DimensionLine,
            "group": Group,
            "block_ref": BlockReference
        }

        def load_shape(s_data):
            s_type = s_data.get("type")
            cls_type = type_map.get(s_type)
            if not cls_type: return None
            
            # Recursive load for groups
            if s_type == "group":
                members_data = s_data.get("members", [])
                members = []
                for m_data in members_data:
                    m = load_shape(m_data)
                    if m: members.append(m)
                # Filter out type and members for dataclass init
                clean_data = {k: v for k, v in s_data.items() if k not in ["type", "members"]}
                return cls_type(members=members, **clean_data)
            else:
                clean_data = {k: v for k, v in s_data.items() if k != "type"}
                return cls_type(**clean_data)

        def load_bd(bd_data):
            shapes_data = bd_data.get("shapes", [])
            shapes = []
            for s_data in shapes_data:
                s = load_shape(s_data)
                if s: shapes.append(s)
            clean_data = {k: v for k, v in bd_data.items() if k != "shapes"}
            return BlockDefinition(shapes=shapes, **clean_data)
        
        project.block_definitions = [load_bd(bd_data) for bd_data in data.get("block_definitions", [])]

        for s_data in data.get("shapes", []):
            shape = load_shape(s_data)
            if shape:
                project.shapes.append(shape)
        return project

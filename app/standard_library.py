"""
Standard Library of Professional CAD Blocks.
Organized by design mode for use by both AI and manual insertion UI.
"""

BLOCK_LIBRARY = {
    "ARCHITECTURAL": {
        "ARCH_DOOR_SINGLE": {
            "name": "Single Door (32\")",
            "shapes": [
                {"type": "line", "x1": 0, "y1": 0, "x2": 32, "y2": 0},
                {"type": "arc", "cx": 0, "cy": 0, "radius": 32, "start_angle": 0, "span_angle": 90}
            ],
            "base": (0, 0)
        },
        "ARCH_WINDOW_BASIC": {
            "name": "Basic Window (36\")",
            "shapes": [
                {"type": "rect", "x": 0, "y": -2, "width": 36, "height": 4},
                {"type": "line", "x1": 0, "y1": 0, "x2": 36, "y2": 0}
            ],
            "base": (0, 0)
        },
        "ARCH_CHAIR_OFFICE": {
            "name": "Office Chair",
            "shapes": [
                {"type": "rect", "x": -9, "y": -9, "width": 18, "height": 18},
                {"type": "arc", "cx": 0, "cy": 9, "radius": 9, "start_angle": 0, "span_angle": 180}
            ],
            "base": (0, 0)
        },
        "ARCH_DESK_STANDARD": {
            "name": "Standard Desk (30\"x60\")",
            "shapes": [
                {"type": "rect", "x": -30, "y": -15, "width": 60, "height": 30}
            ],
            "base": (0, 0)
        },
        "ARCH_BED_QUEEN": {
            "name": "Queen Bed (60\"x80\")",
            "shapes": [
                {"type": "rect", "x": 0, "y": 0, "width": 60, "height": 80},
                {"type": "rect", "x": 5, "y": 5, "width": 25, "height": 15},
                {"type": "rect", "x": 30, "y": 5, "width": 25, "height": 15}
            ],
            "base": (30, 0)
        },
        "ARCH_TOILET": {
            "name": "Standard Toilet",
            "shapes": [
                {"type": "rect", "x": -9, "y": 0, "width": 18, "height": 8},
                {"type": "circle", "cx": 0, "cy": 16, "radius": 8}
            ],
            "base": (0, 0)
        },
        "ARCH_SINK_KITCHEN": {
            "name": "Kitchen Sink",
            "shapes": [
                {"type": "rect", "x": -15, "y": -12, "width": 30, "height": 24},
                {"type": "rect", "x": -13, "y": -10, "width": 26, "height": 20},
                {"type": "circle", "cx": 0, "cy": 0, "radius": 2}
            ],
            "base": (0, 0)
        }
    },
    "MECHANICAL": {
        "MECH_HOLE_M10": {
            "name": "M10 Clearing Hole",
            "shapes": [{"type": "circle", "cx": 0, "cy": 0, "radius": 5.5}],
            "base": (0, 0)
        },
        "MECH_HOLE_M8": {
            "name": "M8 Clearing Hole",
            "shapes": [{"type": "circle", "cx": 0, "cy": 0, "radius": 4.5}],
            "base": (0, 0)
        },
        "MECH_HOLE_M5": {
            "name": "M5 Clearing Hole",
            "shapes": [{"type": "circle", "cx": 0, "cy": 0, "radius": 2.75}],
            "base": (0, 0)
        },
        "MECH_BOLT_HEX_M10": {
            "name": "M10 Hex Bolt Head",
            "shapes": [
                {"type": "polyline", "points": [
                    [17, 0], [8.5, 14.7], [-8.5, 14.7], [-17, 0], [-8.5, -14.7], [8.5, -14.7], [17, 0]
                ]},
                {"type": "circle", "cx": 0, "cy": 0, "radius": 5}
            ],
            "base": (0, 0)
        },
        "MECH_SLOT_10x40": {
            "name": "Standard Slot (10x40)",
            "shapes": [
                {"type": "line", "x1": -15, "y1": 5, "x2": 15, "y2": 5},
                {"type": "line", "x1": -15, "y1": -5, "x2": 15, "y2": -5},
                {"type": "arc", "cx": -15, "cy": 0, "radius": 5, "start_angle": 90, "span_angle": 180},
                {"type": "arc", "cx": 15, "cy": 0, "radius": 5, "start_angle": 270, "span_angle": 180}
            ],
            "base": (0, 0)
        }
    },
    "ELECTRICAL": {
        "ELEC_RESISTOR": {
            "name": "Resistor (Schematic)",
            "shapes": [
                {"type": "rect", "x": -10, "y": -4, "width": 20, "height": 8},
                {"type": "line", "x1": -20, "y1": 0, "x2": -10, "y2": 0},
                {"type": "line", "x1": 10, "y1": 0, "x2": 20, "y2": 0}
            ],
            "base": (0, 0)
        },
        "ELEC_CAPACITOR": {
            "name": "Capacitor (Schematic)",
            "shapes": [
                {"type": "line", "x1": -5, "y1": -10, "x2": -5, "y2": 10},
                {"type": "line", "x1": 5, "y1": -10, "x2": 5, "y2": 10},
                {"type": "line", "x1": -20, "y1": 0, "x2": -5, "y2": 0},
                {"type": "line", "x1": 5, "y1": 0, "x2": 20, "y2": 0}
            ],
            "base": (0, 0)
        },
        "ELEC_GROUND": {
            "name": "Ground Symbol",
            "shapes": [
                {"type": "line", "x1": 0, "y1": 0, "x2": 0, "y2": -10},
                {"type": "line", "x1": -10, "y1": 0, "x2": 10, "y2": 0},
                {"type": "line", "x1": -6, "y1": 4, "x2": 6, "y2": 4},
                {"type": "line", "x1": -2, "y1": 8, "x2": 2, "y2": 8}
            ],
            "base": (0, 0)
        },
        "ELEC_SOURCE_AC": {
            "name": "AC Voltage Source",
            "shapes": [
                {"type": "circle", "cx": 0, "cy": 0, "radius": 15},
                {"type": "polyline", "points": [
                    [-8, 0], [-4, 4], [0, 0], [4, -4], [8, 0]
                ]}
            ],
            "base": (0, 0)
        }
    }
}

def get_block_by_id(block_id):
    """Searches across all categories for a block ID."""
    for category in BLOCK_LIBRARY.values():
        if block_id in category:
            return category[block_id]
    return None

def get_all_blocks_flat():
    """Returns a flat dictionary of all blocks for AI usage."""
    flat = {}
    for category in BLOCK_LIBRARY.values():
        flat.update(category)
    return flat

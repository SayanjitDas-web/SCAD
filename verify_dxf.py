import sys
import os
import ezdxf
from PySide6.QtCore import QPointF

# Add project root to path
sys.path.append(os.getcwd())

from app.models import Project, Line, Circle, Arc, Ellipse, Rectangle, Polyline, Layer
from app.exporters import DXFExporter

def verify_dxf_export():
    print("Starting DXF Export Verification...")
    
    # 1. Create a dummy project with all supported shapes
    p = Project(name="Test Project")
    p.layers = [
        Layer(id="L1", name="Layer 1", color="#ff0000"), # Red
        Layer(id="L2", name="Layer 2", color="#00ff00")  # Green
    ]
    
    p.shapes = [
        Line(x1=0, y1=0, x2=100, y2=100, layer_id="L1"),
        Circle(cx=50, cy=50, radius=30, layer_id="L2"),
        Arc(cx=150, cy=150, radius=40, start_angle=0, span_angle=90, layer_id="L1"),
        Ellipse(cx=200, cy=50, rx=50, ry=25, layer_id="L2"),
        Rectangle(x=10, y=150, width=50, height=30, layer_id="L1"),
        Polyline(points=[(0,0), (10,10), (20,0)], layer_id="L2")
    ]
    
    export_path = "test_verify.dxf"
    if os.path.exists(export_path):
        os.remove(export_path)
        
    print(f"Exporting to {export_path}...")
    DXFExporter.export_project(p, export_path)
    
    if not os.path.exists(export_path):
        print("FAIL: Export file not created.")
        return False
        
    # 2. Verify with ezdxf
    print("Reading back DXF for verification...")
    doc = ezdxf.readfile(export_path)
    msp = doc.modelspace()
    
    # Check counts
    # Lines: 1 Line + 4 Lines for Rectangle = 5? 
    # Wait, Rectangle is exported as LWPolyline. So 1 Line.
    # LWPolylines: 1 Polyline + 1 Rectangle = 2.
    # Circles: 1.
    # Arcs: 1.
    # Ellipses: 1.
    
    counts = {
        'LINE': 0,
        'LWPOLYLINE': 0,
        'CIRCLE': 0,
        'ARC': 0,
        'ELLIPSE': 0
    }
    
    for entity in msp:
        counts[entity.dxftype()] = counts.get(entity.dxftype(), 0) + 1
        print(f"  Found {entity.dxftype()} on layer {entity.dxf.layer} with color index {doc.layers.get(entity.dxf.layer).color}")

    expected = {'LINE': 1, 'LWPOLYLINE': 2, 'CIRCLE': 1, 'ARC': 1, 'ELLIPSE': 1}
    success = True
    for k, v in expected.items():
        if counts.get(k, 0) != v:
            print(f"FAIL: Expected {v} {k}, found {counts.get(k, 0)}")
            success = False
        else:
            print(f"PASS: Found {v} {k}")
            
    # Check layer colors
    if doc.layers.get("L1").color != 1: # Red
        print(f"FAIL: Layer L1 color index expected 1, found {doc.layers.get('L1').color}")
        success = False
        
    if doc.layers.get("L2").color != 3: # Green
        print(f"FAIL: Layer L2 color index expected 3, found {doc.layers.get('L2').color}")
        success = False

    if success:
        print("\nDXF EXPORT VERIFICATION PASSED.")
    else:
        print("\nDXF EXPORT VERIFICATION FAILED.")
        
    return success

if __name__ == "__main__":
    if verify_dxf_export():
        sys.exit(0)
    else:
        sys.exit(1)

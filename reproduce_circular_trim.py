import sys
import os
import traceback

# Add project root to path
sys.path.append(os.getcwd())

from PySide6.QtCore import QPointF
from app.models import Project, Line, Circle, Arc, Ellipse
from app.trim_engine import TrimEngine
from app.geometry_utils import GeometryUtils

def verify_circular_trim():
    with open("trim_debug.log", "w", buffering=1) as f:
        # Redirect stdout and stderr using a custom writer or just replace sys.stdout
        sys.stdout = f
        sys.stderr = f
        
        print("Setting up project for Circular Trim verification...")
        
        try:
            # 1. Circle Trimmed by Line
            # Circle at (0,0) radius 100
            # Line from (-150, 0) to (150, 0) -> Cuts circle at (-100,0) and (100,0)
            c1 = Circle(cx=0, cy=0, radius=100)
            l1 = Line(x1=-150, y1=0, x2=150, y2=0)
            print("Created circle and line")
            
            print("\n--- Test 1: Circle Trimmed by Line ---")
            # Click top half (0, 100) -> Should remove top arc (0 to 180 degrees)
            click_pos = QPointF(0, 50) # Top half
            print(f"Clicking at {click_pos}")
            
            preview, info = TrimEngine.get_trim_segment(c1, click_pos, [l1])
            print(f"Result: {preview}, {info}")
            
            if not info:
                print("FAIL: No trim segment found for Test 1")
            else:
                print(f"Info type: {info.get('type')}")
                remove = info.get('remove')
                print(f"Remove Interval: {remove}")
                
                # Perform trim
                res = TrimEngine.perform_trim(c1, info)
                print(f"Result shapes: {len(res)}")
                if len(res) == 1 and isinstance(res[0], Arc):
                    print(f"Result Arc: Start {res[0].start_angle}, Span {res[0].span_angle}")
                else:
                    print("FAIL: Result shape count or type incorrect")

            # 2. Arc Trimmed by Line
            print("\n--- Test 2: Arc Trimmed by Line ---")
            a1 = Arc(cx=0, cy=0, radius=100, start_angle=0, span_angle=180)
            l2 = Line(x1=0, y1=0, x2=0, y2=-200) # Vertical line upwards
            
            # Click at (50, -50) -> Angle 45 (North-East).
            click_pos_a = QPointF(50, -50)
            print(f"Clicking Arc at {click_pos_a}")
            
            preview_a, info_a = TrimEngine.get_trim_segment(a1, click_pos_a, [l2])
            print(f"Result Arc: {preview_a}, {info_a}")
            
            if not info_a:
                print("FAIL: No trim segment found for Test 2")
            else:
                remove = info_a.get('remove')
                print(f"Remove Interval: {remove}")
                if abs(remove[0] - 0) < 1 and abs(remove[1] - 90) < 1:
                    print("PASS: Identified correct interval (0, 90)")
                else:
                     print("FAIL: Interval incorrect")
                     
            # 3. Ellipse Trim?
            print("\n--- Test 3: Ellipse Trim ---")
            e1 = Ellipse(cx=0, cy=0, rx=100, ry=50)
            l3 = Line(x1=0, y1=-100, x2=0, y2=100) # Vertical cut
            
            # Click at (100, 0) -> Exact edge.
            click_pos_e = QPointF(100, 0)
            print(f"Clicking Ellipse at {click_pos_e}")
            
            preview_e, info_e = TrimEngine.get_trim_segment(e1, click_pos_e, [l3])
            if info_e:
                print(f"Ellipse Trim Info: {info_e}")
                print(f"Info type: {info_e.get('type')}")
                # Perform trim verification
                res = TrimEngine.perform_trim(e1, info_e)
                print(f"Result shapes: {len(res)}")
                # Should return lines (polyline logic)
                if len(res) > 0:
                     print("PASS: Ellipse trimmed into segments")
                else:
                     print("FAIL: Ellipse trim returned empty")
            else:
                print("Ellipse Trim: No candidate found (FAIL)")

            # 4. Circle Trimmed by Circle
            print("\n--- Test 4: Circle Trimmed by Circle ---")
            c3 = Circle(cx=0, cy=0, radius=100)
            c4 = Circle(cx=150, cy=0, radius=100)
            
            # Intersection at x=75. Angles +/- 41.4 deg.
            click_pos_cc = QPointF(100, 0) # Angle 0
            
            preview_cc, info_cc = TrimEngine.get_trim_segment(c3, click_pos_cc, [c4])
            if info_cc:
                print(f"Circle-Circle Trim Info: {info_cc}")
                remove = info_cc.get('remove')
                print(f"Remove Interval: {remove}")
                # Expect start ~318.6, span ~82.8
                if abs(remove[1] - 82.8) < 1:
                    print("PASS: Circle-Circle intersection correctly identified interval")
                else:
                    print("FAIL: Circle-Circle interval incorrect")
            else:
                print("FAIL: Circle-Circle trim no candidate found")

        except Exception as e:
            print(f"CRASH: {e}")
            traceback.print_exc()

if __name__ == "__main__":
    verify_circular_trim()

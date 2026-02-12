"""
Quick test to verify save functionality.
Run this after creating some shapes/arrays/blocks in the app and saving.
"""
import json
import sys

if len(sys.argv) < 2:
    print("Usage: python test_save.py <path-to-saved-project.json>")
    sys.exit(1)

project_path = sys.argv[1]

try:
    with open(project_path, 'r') as f:
        data = json.load(f)
    
    print("✓ JSON file is valid and readable")
    print(f"\nProject Name: {data.get('name', 'N/A')}")
    print(f"Number of Shapes: {len(data.get('shapes', []))}")
    print(f"Number of Layers: {len(data.get('layers', []))}")
    print(f"Number of Block Definitions: {len(data.get('block_definitions', []))}")
    
    print("\n=== Shapes ===")
    for i, shape in enumerate(data.get('shapes', [])):
        print(f"{i+1}. Type: {shape.get('type', 'unknown')}, ID: {shape.get('id', 'N/A')[:8]}...")
    
    print("\n=== Block Definitions ===")
    for bd in data.get('block_definitions', []):
        print(f"- {bd.get('name', 'Unnamed')} (ID: {bd.get('id', 'N/A')[:8]}..., {len(bd.get('shapes', []))} shapes)")
    
    print("\n✓ Save appears to be working correctly!")
    
except FileNotFoundError:
    print(f"✗ File not found: {project_path}")
    print("Make sure you've saved the project from the app first.")
except json.JSONDecodeError as e:
    print(f"✗ JSON parsing error: {e}")
    print("The file may be corrupted or not a valid JSON file.")
except Exception as e:
    print(f"✗ Unexpected error: {e}")

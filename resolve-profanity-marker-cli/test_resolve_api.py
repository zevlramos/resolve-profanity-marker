"""
Test script to verify DaVinci Resolve scripting API access.

Run this script while DaVinci Resolve Studio is open with a project and timeline loaded.
"""

import sys
import os

def test_resolve_api():
    """Test connection to DaVinci Resolve scripting API."""
    print("Testing DaVinci Resolve API access...\n")

    # Step 1: Check if scripting module path exists
    resolve_script_path = (
        r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules"
    )
    print(f"1. Checking scripting module path: {resolve_script_path}")
    if os.path.exists(resolve_script_path):
        print("   [OK] Path exists\n")
    else:
        print("   [FAIL] Path not found. DaVinci Resolve Studio may not be installed.\n")
        return False

    # Step 2: Try to import the module
    print("2. Importing DaVinciResolveScript module...")
    try:
        if resolve_script_path not in sys.path:
            sys.path.append(resolve_script_path)
        import DaVinciResolveScript as dvr
        print("   [OK] Module imported successfully\n")
    except ImportError as e:
        print(f"   [FAIL] Failed to import: {e}\n")
        return False

    # Step 3: Connect to Resolve
    print("3. Connecting to DaVinci Resolve...")
    try:
        resolve = dvr.scriptapp("Resolve")
        if resolve is None:
            print("   [FAIL] Connection failed (returned None)")
            print("   Make sure Resolve is OPEN and a project is loaded.\n")
            return False
        print("   [OK] Connected successfully\n")
    except Exception as e:
        print(f"   [FAIL] Connection error: {e}\n")
        return False

    # Step 4: Check project
    print("4. Checking for open project...")
    try:
        project_manager = resolve.GetProjectManager()
        project = project_manager.GetCurrentProject()
        if project is None:
            print("   [FAIL] No project open")
            print("   Open a project in Resolve and try again.\n")
            return False
        print("   [OK] Project found\n")
    except Exception as e:
        print(f"   [FAIL] Error: {e}\n")
        return False

    # Step 5: Check timeline
    print("5. Checking for active timeline...")
    try:
        timeline = project.GetCurrentTimeline()
        if timeline is None:
            print("   [FAIL] No timeline active")
            print("   Create or select a timeline and try again.\n")
            return False
        print("   [OK] Timeline found\n")
    except Exception as e:
        print(f"   [FAIL] Error: {e}\n")
        return False

    # Step 6: Get timeline details
    print("6. Retrieving timeline details...")
    try:
        timeline_name = timeline.GetName()
        fps = float(timeline.GetSetting("timelineFrameRate"))
        print(f"   Timeline name: {timeline_name}")
        print(f"   Frame rate: {fps} fps")
        print("   [OK] Details retrieved\n")
    except Exception as e:
        print(f"   [FAIL] Error: {e}\n")
        return False

    return True

if __name__ == "__main__":
    success = test_resolve_api()
    if success:
        print("=" * 50)
        print("[SUCCESS] All tests passed! API access is working.")
        print("=" * 50)
        sys.exit(0)
    else:
        print("=" * 50)
        print("[FAILED] Tests failed. Please check the issues above.")
        print("=" * 50)
        sys.exit(1)

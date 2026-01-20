"""
Resolve Profanity Marker

Reads an SRT subtitle file, detects profanity using better-profanity,
and adds red markers to the current DaVinci Resolve timeline at each detection point.

Usage:
    python resolve_profanity_marker.py [srt_file]

If no srt_file is provided, defaults to 'subtitles.srt' in the same directory.
"""

import sys
import os
import argparse
import json
from better_profanity import profanity
import re


def load_profanity_config(script_dir: str) -> dict:
    """
    Load profanity configuration from profanity_config.json.
    Returns config dict with 'enabled', 'remove_words', 'add_words'.
    """
    config_path = os.path.join(script_dir, "profanity_config.json")

    # Default config
    default_config = {
        "enabled": True,
        "remove_words": [],
        "add_words": []
    }

    if not os.path.exists(config_path):
        return default_config

    try:
        with open(config_path, "r", encoding="utf-8") as f:
            config = json.load(f)
        return {
            "enabled": config.get("enabled", True),
            "remove_words": config.get("remove_words", []),
            "add_words": config.get("add_words", [])
        }
    except Exception as e:
        print(f"Warning: Could not load config from {config_path}: {e}")
        return default_config


def initialize_profanity(config: dict):
    """Initialize profanity detector with custom config."""
    profanity.load_censor_words()

    # Remove words from the default list
    if config.get("remove_words"):
        for word in config["remove_words"]:
            if word in profanity.CENSOR_WORDSET:
                profanity.CENSOR_WORDSET.remove(word)

    # Add custom words to detect
    if config.get("add_words"):
        profanity.add_censor_words(config["add_words"])


def parse_srt(srt_path: str) -> list:
    """
    Parse SRT subtitle file and return list of (start_time, text) tuples.
    SRT format: index, timecode range, text, blank line
    """
    detections = []

    try:
        with open(srt_path, "r", encoding="utf-8") as f:
            content = f.read()
    except FileNotFoundError:
        return []

    # Split by double newlines to get subtitle blocks
    blocks = content.strip().split("\n\n")

    for block in blocks:
        lines = block.strip().split("\n")
        if len(lines) < 3:
            continue

        # Extract timecode (format: HH:MM:SS,mmm --> HH:MM:SS,mmm)
        timecode_line = lines[1]
        match = re.match(r"(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+\d{2}:\d{2}:\d{2},\d{3}", timecode_line)
        if not match:
            continue

        start_time = match.group(1)
        # Text is everything from line 2 onwards
        text = " ".join(lines[2:])

        # Detect profanity in this subtitle
        detected_words = detect_profanity(text)
        for word in detected_words:
            detections.append({
                "word": word,
                "start_time": start_time,
                "confidence": "high",
                "context": text[:100]  # First 100 chars of context
            })

    return detections


def detect_profanity(text: str) -> list:
    """
    Detect profanity words in text using better-profanity.
    Returns list of unique profanity words found.
    """
    words = text.split()
    detected = []

    for word in words:
        # Check if word contains profanity
        if profanity.contains_profanity(word):
            detected.append(word)

    return list(set(detected))  # Remove duplicates


def get_resolve_script_path() -> str:
    """
    Get the DaVinci Resolve scripting module path.

    Priority:
    1. RESOLVE_SCRIPT_API environment variable (official Blackmagic method)
    2. Default path for the current OS
    """
    import platform

    # Check for environment variable first (official method for custom installs)
    env_path = os.environ.get("RESOLVE_SCRIPT_API")
    if env_path:
        modules_path = os.path.join(env_path, "Modules")
        if os.path.exists(modules_path):
            return modules_path
        # Maybe they pointed directly to Modules folder
        if os.path.exists(env_path):
            return env_path

    # Fall back to default paths per OS
    system = platform.system()

    if system == "Windows":
        return r"C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules"
    elif system == "Darwin":  # macOS
        return "/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules"
    elif system == "Linux":
        # Standard installation path
        standard_path = "/opt/resolve/Developer/Scripting/Modules"
        # Alternative path for some Linux installations
        home_path = "/home/resolve/Developer/Scripting/Modules"
        if os.path.exists(standard_path):
            return standard_path
        elif os.path.exists(home_path):
            return home_path
        return standard_path  # Default to standard path
    else:
        raise RuntimeError(f"Unsupported operating system: {system}")


def get_resolve():
    """Connect to DaVinci Resolve via the scripting API."""
    resolve_script_path = get_resolve_script_path()

    try:
        if resolve_script_path not in sys.path:
            sys.path.append(resolve_script_path)

        import DaVinciResolveScript as dvr

        resolve = dvr.scriptapp("Resolve")
        if resolve is None:
            print("Error: Could not connect to DaVinci Resolve.")
            print("Make sure Resolve is open and a project is loaded.")
            sys.exit(1)
        return resolve
    except ImportError:
        print("Error: Could not import DaVinciResolveScript.")
        print(f"Expected module at: {resolve_script_path}")
        print("Make sure DaVinci Resolve is installed.")
        sys.exit(1)


def timecode_to_seconds(timecode: str) -> float:
    """
    Convert SRT timecode to seconds.
    Format: HH:MM:SS,mmm (e.g., '00:05:23,400')
    """
    timecode = timecode.replace(",", ".")
    parts = timecode.split(":")
    hours = int(parts[0])
    minutes = int(parts[1])
    seconds = float(parts[2])
    return hours * 3600 + minutes * 60 + seconds


def seconds_to_frames(seconds: float, fps: float) -> int:
    """Convert seconds to frame number."""
    return int(seconds * fps)


def add_markers(timeline, detections: list, buffer_seconds: float, fps: float):
    """Add red markers to the timeline for each detection."""
    added = 0
    skipped = 0

    for detection in detections:
        word = detection.get("word", "profanity")
        start_time = detection.get("start_time", "")
        confidence = detection.get("confidence", "unknown")
        context = detection.get("context", "")

        if not start_time:
            print(f"  Skipping detection with no start_time: {word}")
            skipped += 1
            continue

        # Convert to seconds and apply buffer
        seconds = timecode_to_seconds(start_time)
        buffered_seconds = max(0, seconds - buffer_seconds)

        # Convert to frames
        frame = seconds_to_frames(buffered_seconds, fps)

        # Build marker note
        note_parts = [f"Confidence: {confidence}"]
        if context:
            note_parts.append(f"Context: \"{context}\"")
        note = " | ".join(note_parts)

        # Add marker (Red color)
        # Resolve marker colors: Blue, Cyan, Green, Yellow, Red, Pink, Purple, Fuchsia, Rose, Lavender, Sky, Mint, Lemon, Sand, Cocoa, Cream
        success = timeline.AddMarker(
            frame,           # frameId
            "Red",           # color
            word,            # name
            note,            # note
            1,               # duration (frames)
            ""               # customData
        )

        if success:
            print(f"  Added marker at frame {frame}: '{word}' ({confidence})")
            added += 1
        else:
            print(f"  Failed to add marker at frame {frame}: '{word}' (may already exist)")
            skipped += 1

    return added, skipped


def main():
    parser = argparse.ArgumentParser(
        description="Add profanity markers to DaVinci Resolve timeline from SRT file"
    )
    parser.add_argument(
        "srt_file",
        nargs="?",
        default="subtitles.srt",
        help="Path to SRT subtitle file (default: subtitles.srt)"
    )
    parser.add_argument(
        "--buffer",
        type=float,
        default=0.3,
        help="Buffer time in seconds before profanity timestamp (default: 0.3)"
    )
    args = parser.parse_args()

    # Get script directory for relative path resolution
    script_dir = os.path.dirname(os.path.abspath(__file__))

    # Load profanity configuration
    print("Loading profanity configuration...")
    config = load_profanity_config(script_dir)
    if config.get("enabled"):
        initialize_profanity(config)
        print(f"  Removed words: {config['remove_words']}")
        print(f"  Added words: {config['add_words']}")
    else:
        print("  Profanity detection is disabled in config")

    # Resolve srt path relative to script location if not absolute
    if not os.path.isabs(args.srt_file):
        srt_path = os.path.join(script_dir, args.srt_file)
    else:
        srt_path = args.srt_file

    # Load and parse SRT file
    if not os.path.exists(srt_path):
        print(f"Error: SRT file not found: {srt_path}")
        sys.exit(1)

    print(f"\nParsing subtitles from: {srt_path}")
    detections = parse_srt(srt_path)
    buffer_seconds = args.buffer

    if not detections:
        print("No profanity detected in SRT file.")
        sys.exit(0)

    print(f"Found {len(detections)} profanity detection(s), buffer: {buffer_seconds}s")

    # Connect to Resolve
    print("Connecting to DaVinci Resolve...")
    resolve = get_resolve()

    project_manager = resolve.GetProjectManager()
    project = project_manager.GetCurrentProject()
    if project is None:
        print("Error: No project is currently open in Resolve.")
        sys.exit(1)

    timeline = project.GetCurrentTimeline()
    if timeline is None:
        print("Error: No timeline is currently open in Resolve.")
        sys.exit(1)

    timeline_name = timeline.GetName()
    fps = float(timeline.GetSetting("timelineFrameRate"))

    print(f"Timeline: '{timeline_name}' at {fps} fps")
    print("Adding markers...")

    added, skipped = add_markers(timeline, detections, buffer_seconds, fps)

    print(f"\nDone! Added {added} marker(s), skipped {skipped}.")


if __name__ == "__main__":
    main()

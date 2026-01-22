#!/usr/bin/env python
"""
Profanity Marker - DaVinci Resolve Plugin

Scans timeline subtitles for profanity and adds red markers.
Run from: Workspace -> Scripts -> Comp -> Profanity Marker
"""

import os
import sys
import json

# Add plugin directory to path for bundled better_profanity
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

from better_profanity import profanity

CONFIG_PATH = os.path.join(SCRIPT_DIR, "profanity_config.json")

DEFAULT_CONFIG = {
    "buffer_seconds": 0.3,
    "remove_words": [],
    "add_words": []
}


def load_config():
    """Load config from JSON file, return defaults if not found."""
    if not os.path.exists(CONFIG_PATH):
        return DEFAULT_CONFIG.copy()
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        return {
            "buffer_seconds": config.get("buffer_seconds", 0.3),
            "remove_words": config.get("remove_words", []),
            "add_words": config.get("add_words", [])
        }
    except (json.JSONDecodeError, IOError, OSError):
        return DEFAULT_CONFIG.copy()


def save_config(config):
    """Save config to JSON file."""
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
    except (IOError, OSError):
        pass  # Silently fail - settings won't persist but plugin continues


def initialize_profanity(config):
    """Initialize profanity detector with custom config."""
    profanity.load_censor_words()

    # Remove words from default list
    if config.get("remove_words"):
        for word in config["remove_words"]:
            if word in profanity.CENSOR_WORDSET:
                profanity.CENSOR_WORDSET.remove(word)

    # Add custom words
    if config.get("add_words"):
        profanity.add_censor_words(config["add_words"])


def detect_profanity_in_text(text):
    """Return list of profanity words found in text."""
    words = text.split()
    detected = []
    for word in words:
        if profanity.contains_profanity(word):
            detected.append(word)
    return list(set(detected))


def get_subtitle_tracks(timeline):
    """Return list of (index, name) for all subtitle tracks."""
    tracks = []
    count = timeline.GetTrackCount("subtitle")
    for i in range(1, count + 1):
        name = timeline.GetTrackName("subtitle", i)
        tracks.append((i, name or f"Subtitle {i}"))
    return tracks


def read_subtitles_from_track(timeline, track_index):
    """
    Read all subtitles from a track.
    Returns list of dicts with 'start_frame', 'text'.
    """
    subtitles = []
    items = timeline.GetItemListInTrack("subtitle", track_index)

    if not items:
        return subtitles

    for item in items:
        start_frame = item.GetStart()
        text = item.GetName()  # Subtitle text is in GetName()
        if text:
            subtitles.append({
                "start_frame": start_frame,
                "text": text
            })

    return subtitles


def scan_subtitles_for_profanity(subtitles):
    """
    Scan subtitles for profanity.
    Returns list of detections with word, frame, context.
    """
    detections = []

    for sub in subtitles:
        words = detect_profanity_in_text(sub["text"])
        for word in words:
            detections.append({
                "word": word,
                "frame": sub["start_frame"],
                "context": sub["text"][:100]
            })

    return detections


def add_markers(timeline, detections, buffer_seconds):
    """Add red markers for each detection."""
    fps = float(timeline.GetSetting("timelineFrameRate"))
    buffer_frames = int(buffer_seconds * fps)

    added = 0
    for detection in detections:
        frame = max(0, detection["frame"] - buffer_frames)
        word = detection["word"]
        context = detection.get("context", "")

        note = f"Context: \"{context}\""

        success = timeline.AddMarker(
            frame,      # frameId
            "Red",      # color
            word,       # name
            note,       # note
            1,          # duration (frames)
            ""          # customData
        )

        if success:
            added += 1

    return added


def show_error(fusion, message):
    """Show error dialog."""
    fusion.AskUser("Profanity Marker - Error", {
        1: {"Msg": "Text", "Name": message, "ReadOnly": True, "Lines": 3}
    })


def show_settings_dialog(fusion, config):
    """Show settings dialog, return updated config or None if cancelled."""
    dialog = fusion.AskUser("Profanity Marker - Settings", {
        1: {
            "Buffer": "Slider",
            "Name": "Buffer (seconds)",
            "Default": config["buffer_seconds"],
            "Min": 0.0,
            "Max": 2.0
        },
        2: {
            "RemoveWords": "Text",
            "Name": "Remove words (comma-separated)",
            "Default": ", ".join(config["remove_words"]),
            "Lines": 2
        },
        3: {
            "AddWords": "Text",
            "Name": "Add words (comma-separated)",
            "Default": ", ".join(config["add_words"]),
            "Lines": 2
        }
    })

    if dialog is None:
        return None

    # Parse results
    remove_words = [w.strip() for w in dialog.get("RemoveWords", "").split(",") if w.strip()]
    add_words = [w.strip() for w in dialog.get("AddWords", "").split(",") if w.strip()]

    return {
        "buffer_seconds": dialog.get("Buffer", 0.3),
        "remove_words": remove_words,
        "add_words": add_words
    }


def show_track_selector(fusion, tracks):
    """Show track selection dialog if multiple tracks. Returns track index."""
    if len(tracks) == 1:
        return tracks[0][0]

    options = {str(i): name for i, name in tracks}

    dialog = fusion.AskUser("Profanity Marker - Select Track", {
        1: {
            "Track": "Dropdown",
            "Name": "Subtitle Track",
            "Options": options,
            "Default": 0
        }
    })

    if dialog is None:
        return None

    selected_key = dialog.get("Track", "1")
    return int(selected_key)


def show_main_dialog(fusion, detection_count, config):
    """
    Show main dialog with detection count.
    Returns: 'add' to add markers, 'settings' to open settings, None if cancelled.
    """
    dialog = fusion.AskUser("Profanity Marker", {
        1: {
            "Msg": "Text",
            "Name": f"Found {detection_count} profanity instance(s).",
            "ReadOnly": True,
            "Lines": 2
        },
        2: {
            "Action": "Dropdown",
            "Name": "Action",
            "Options": {"add": "Add Markers", "settings": "Settings"},
            "Default": 0
        }
    })

    if dialog is None:
        return None

    return dialog.get("Action", "add")


def main():
    """Main entry point for the plugin."""
    # Get Resolve objects (globally available in Resolve scripts)
    resolve = fusion.GetResolve()

    if not resolve:
        show_error(fusion, "Could not connect to DaVinci Resolve.")
        return

    project = resolve.GetProjectManager().GetCurrentProject()
    if not project:
        show_error(fusion, "No project is currently open.")
        return

    timeline = project.GetCurrentTimeline()
    if not timeline:
        show_error(fusion, "No timeline is currently open.")
        return

    # Load config
    config = load_config()

    # Get subtitle tracks
    tracks = get_subtitle_tracks(timeline)
    if not tracks:
        show_error(fusion, "No subtitle tracks found in timeline.")
        return

    # Select track if multiple
    track_index = show_track_selector(fusion, tracks)
    if track_index is None:
        return  # User cancelled

    # Initialize profanity detector with current config
    initialize_profanity(config)

    # Main loop (allows returning to main dialog from settings)
    while True:
        # Read and scan subtitles
        subtitles = read_subtitles_from_track(timeline, track_index)
        detections = scan_subtitles_for_profanity(subtitles)

        # Show main dialog
        action = show_main_dialog(fusion, len(detections), config)

        if action is None:
            return  # User cancelled

        if action == "settings":
            new_config = show_settings_dialog(fusion, config)
            if new_config:
                config = new_config
                save_config(config)
                initialize_profanity(config)  # Only reinitialize when config changes
            continue  # Return to main dialog

        if action == "add":
            if detections:
                added = add_markers(timeline, detections, config["buffer_seconds"])
                print(f"Profanity Marker: Added {added} marker(s)")
            else:
                print("Profanity Marker: No profanity detected")
            return


# Run the plugin
main()
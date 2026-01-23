#!/usr/bin/env python
"""
Profanity Marker - DaVinci Resolve Plugin

Scans timeline subtitles for profanity and adds red markers.
Run from: Workspace -> Scripts -> Comp -> Profanity Marker

Works on both Resolve Free (no UI) and Studio (with UI dialogs).

Global objects available in Resolve scripts:
- fusion: The Fusion application object
- bmd: Blackmagic Design module (provides UIDispatcher for dialogs)
"""

import os
import sys
import json

# Build paths based on OS
if sys.platform == "win32":
    RESOLVE_SUPPORT = os.path.join(os.environ.get("APPDATA", ""), "Blackmagic Design", "DaVinci Resolve", "Support", "Fusion")
elif sys.platform == "darwin":
    RESOLVE_SUPPORT = os.path.expanduser("~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion")
else:
    RESOLVE_SUPPORT = os.path.expanduser("~/.local/share/DaVinci Resolve/Fusion")

SCRIPT_DIR = os.path.join(RESOLVE_SUPPORT, "Scripts", "Comp")
MODULES_DIR = os.path.join(RESOLVE_SUPPORT, "Modules", "ProfanityMarker")

sys.path.insert(0, MODULES_DIR)

from _better_profanity import profanity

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
    """Add red markers for each detection, combining multiple words at same frame."""
    fps = float(timeline.GetSetting("timelineFrameRate"))
    buffer_frames = int(buffer_seconds * fps)

    # Group detections by frame (after buffer adjustment)
    frame_groups = {}
    for detection in detections:
        frame = max(0, detection["frame"] - buffer_frames)
        if frame not in frame_groups:
            frame_groups[frame] = {"words": [], "context": detection.get("context", "")}
        frame_groups[frame]["words"].append(detection["word"])

    added = 0
    for frame, data in frame_groups.items():
        words = ", ".join(data["words"])
        note = f"Context: \"{data['context']}\""

        success = timeline.AddMarker(
            frame,      # frameId
            "Red",      # color
            words,      # name (combined words)
            note,       # note
            1,          # duration (frames)
            ""          # customData
        )

        if success:
            added += 1

    return added


# =============================================================================
# UI Manager Classes (Studio version with dialogs)
# =============================================================================

class UIManager:
    """Handles UI dialogs using Resolve's UIManager (Studio only)."""

    def __init__(self, fusion):
        self.fusion = fusion
        self.ui = fusion.UIManager
        self.disp = bmd.UIDispatcher(self.ui)
        self.result = None

    def show_error(self, message):
        """Show error dialog."""
        win = self.disp.AddWindow(
            {"ID": "ErrorWin", "WindowTitle": "Profanity Marker - Error", "Geometry": [100, 100, 400, 150]},
            [
                self.ui.VGroup([
                    self.ui.Label({"Text": message, "WordWrap": True}),
                    self.ui.HGroup([
                        self.ui.Button({"ID": "OkBtn", "Text": "OK"})
                    ])
                ])
            ]
        )

        def on_close(ev):
            self.disp.ExitLoop()

        win.On.ErrorWin.Close = on_close
        win.On.OkBtn.Clicked = on_close
        win.Show()
        self.disp.RunLoop()
        win.Hide()

    def show_main_dialog(self, detection_count, tracks, config):
        """
        Show main dialog with detection count and options.
        Returns: ('add', track_index), ('settings', None), or (None, None) if cancelled.
        """
        self.result = (None, None)

        # Build track options for dropdown
        track_options = {str(idx): name for idx, name in tracks}

        win = self.disp.AddWindow(
            {"ID": "MainWin", "WindowTitle": "Profanity Marker", "Geometry": [100, 100, 450, 250]},
            [
                self.ui.VGroup({"Spacing": 10}, [
                    self.ui.Label({"Text": f"Found {detection_count} profanity instance(s).", "Font": self.ui.Font({"PixelSize": 14})}),
                    self.ui.HGroup([
                        self.ui.Label({"Text": "Subtitle Track:"}),
                        self.ui.ComboBox({"ID": "TrackCombo"})
                    ]),
                    self.ui.HGroup([
                        self.ui.Label({"Text": f"Buffer: {config['buffer_seconds']}s"})
                    ]),
                    self.ui.VGap(10),
                    self.ui.HGroup({"Spacing": 10}, [
                        self.ui.Button({"ID": "AddBtn", "Text": "Add Markers"}),
                        self.ui.Button({"ID": "SettingsBtn", "Text": "Settings"}),
                        self.ui.Button({"ID": "CancelBtn", "Text": "Cancel"})
                    ])
                ])
            ]
        )

        # Populate track dropdown
        for idx, name in tracks:
            win.Find("TrackCombo").AddItem(name)
        win.Find("TrackCombo").CurrentIndex = 0

        def on_add(ev):
            combo = win.Find("TrackCombo")
            track_idx = tracks[combo.CurrentIndex][0]
            self.result = ("add", track_idx)
            self.disp.ExitLoop()

        def on_settings(ev):
            self.result = ("settings", None)
            self.disp.ExitLoop()

        def on_cancel(ev):
            self.result = (None, None)
            self.disp.ExitLoop()

        win.On.MainWin.Close = on_cancel
        win.On.AddBtn.Clicked = on_add
        win.On.SettingsBtn.Clicked = on_settings
        win.On.CancelBtn.Clicked = on_cancel

        win.Show()
        self.disp.RunLoop()
        win.Hide()

        return self.result

    def show_settings_dialog(self, config):
        """Show settings dialog. Returns updated config or None if cancelled."""
        self.result = None

        win = self.disp.AddWindow(
            {"ID": "SettingsWin", "WindowTitle": "Profanity Marker - Settings", "Geometry": [100, 100, 450, 300]},
            [
                self.ui.VGroup({"Spacing": 10}, [
                    self.ui.HGroup([
                        self.ui.Label({"Text": "Buffer (seconds):", "MinimumSize": [150, 20]}),
                        self.ui.SpinBox({"ID": "BufferSpin", "Value": config["buffer_seconds"], "Minimum": 0.0, "Maximum": 2.0, "SingleStep": 0.1, "Decimals": 1})
                    ]),
                    self.ui.HGroup([
                        self.ui.Label({"Text": "Remove words:", "MinimumSize": [150, 20]}),
                        self.ui.LineEdit({"ID": "RemoveEdit", "Text": ", ".join(config["remove_words"]), "PlaceholderText": "comma-separated"})
                    ]),
                    self.ui.HGroup([
                        self.ui.Label({"Text": "Add words:", "MinimumSize": [150, 20]}),
                        self.ui.LineEdit({"ID": "AddEdit", "Text": ", ".join(config["add_words"]), "PlaceholderText": "comma-separated"})
                    ]),
                    self.ui.VGap(10),
                    self.ui.HGroup({"Spacing": 10}, [
                        self.ui.Button({"ID": "SaveBtn", "Text": "Save"}),
                        self.ui.Button({"ID": "CancelBtn", "Text": "Cancel"})
                    ])
                ])
            ]
        )

        def on_save(ev):
            remove_text = win.Find("RemoveEdit").Text
            add_text = win.Find("AddEdit").Text
            self.result = {
                "buffer_seconds": win.Find("BufferSpin").Value,
                "remove_words": [w.strip() for w in remove_text.split(",") if w.strip()],
                "add_words": [w.strip() for w in add_text.split(",") if w.strip()]
            }
            self.disp.ExitLoop()

        def on_cancel(ev):
            self.result = None
            self.disp.ExitLoop()

        win.On.SettingsWin.Close = on_cancel
        win.On.SaveBtn.Clicked = on_save
        win.On.CancelBtn.Clicked = on_cancel

        win.Show()
        self.disp.RunLoop()
        win.Hide()

        return self.result


# =============================================================================
# Main Entry Point
# =============================================================================

def run_with_ui(fusion, resolve, timeline, config):
    """Run plugin with UI dialogs (Studio version)."""
    ui_mgr = UIManager(fusion)

    tracks = get_subtitle_tracks(timeline)
    if not tracks:
        ui_mgr.show_error("No subtitle tracks found in timeline.")
        return

    # Initialize profanity detector
    initialize_profanity(config)

    while True:
        # Scan all tracks to get total count for display
        all_detections = []
        for track_idx, _ in tracks:
            subtitles = read_subtitles_from_track(timeline, track_idx)
            all_detections.extend(scan_subtitles_for_profanity(subtitles))

        action, track_index = ui_mgr.show_main_dialog(len(all_detections), tracks, config)

        if action is None:
            return  # User cancelled

        if action == "settings":
            new_config = ui_mgr.show_settings_dialog(config)
            if new_config:
                config = new_config
                save_config(config)
                initialize_profanity(config)
            continue

        if action == "add":
            # Get detections for selected track only
            subtitles = read_subtitles_from_track(timeline, track_index)
            detections = scan_subtitles_for_profanity(subtitles)
            if detections:
                added = add_markers(timeline, detections, config["buffer_seconds"])
                print(f"Profanity Marker: Added {added} marker(s)")
            else:
                print("Profanity Marker: No profanity detected in selected track")
            return


def run_without_ui(resolve, timeline, config):
    """Run plugin without UI (Free version) - uses first subtitle track and config file."""
    print("Profanity Marker: Running in no-UI mode (edit profanity_config.json for settings)")

    tracks = get_subtitle_tracks(timeline)
    if not tracks:
        print("Profanity Marker ERROR: No subtitle tracks found in timeline.")
        return

    # Use first track
    track_index = tracks[0][0]
    print(f"Profanity Marker: Using track '{tracks[0][1]}'")

    # Initialize and scan
    initialize_profanity(config)
    subtitles = read_subtitles_from_track(timeline, track_index)
    detections = scan_subtitles_for_profanity(subtitles)

    if not detections:
        print("Profanity Marker: No profanity detected.")
        return

    print(f"Profanity Marker: Found {len(detections)} instance(s)")
    added = add_markers(timeline, detections, config["buffer_seconds"])
    print(f"Profanity Marker: Added {added} marker(s)")


def main():
    """Main entry point - auto-detects UI availability."""
    # Get Resolve objects
    resolve = fusion.GetResolve()
    if not resolve:
        print("Profanity Marker ERROR: Could not connect to DaVinci Resolve.")
        return

    project = resolve.GetProjectManager().GetCurrentProject()
    if not project:
        print("Profanity Marker ERROR: No project is currently open.")
        return

    timeline = project.GetCurrentTimeline()
    if not timeline:
        print("Profanity Marker ERROR: No timeline is currently open.")
        return

    # Load config
    config = load_config()

    # Check if UIManager is available (Studio version)
    has_ui = hasattr(fusion, 'UIManager') and fusion.UIManager is not None

    if has_ui:
        try:
            run_with_ui(fusion, resolve, timeline, config)
        except Exception as e:
            print(f"Profanity Marker: UI failed ({e}), falling back to no-UI mode")
            run_without_ui(resolve, timeline, config)
    else:
        run_without_ui(resolve, timeline, config)


# Run the plugin
try:
    main()
except Exception as e:
    # Log to file for debugging (console may not be visible)
    import traceback
    error_msg = f"Profanity Marker ERROR: {e}\n{traceback.format_exc()}"
    print(error_msg)
    try:
        log_path = os.path.expanduser("~/Desktop/profanity_marker_error.log")
        with open(log_path, "w", encoding="utf-8") as f:
            f.write(error_msg)
    except:
        pass
# In-App Plugin Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Status:** Completed

**Goal:** Create a DaVinci Resolve plugin that reads subtitles from the timeline, detects profanity, and adds markers via a GUI dialog.

**Architecture:** Single Python script with bundled `better-profanity` library. Uses Fusion's `AskUser()` for dialogs. Reads subtitle tracks via Resolve API, reuses detection/marker logic from CLI version.

**Tech Stack:** Python 3.10+ (Resolve's embedded Python), better-profanity library (bundled), Fusion scripting API

---

## Task 1: Create Plugin Directory Structure

**Files:**
- Create: `resolve-profanity-marker-plugin/`
- Create: `resolve-profanity-marker-plugin/Profanity Marker.py` (empty placeholder)

**Step 1: Create directory**

```bash
mkdir resolve-profanity-marker-plugin
```

**Step 2: Create empty main script**

Create `resolve-profanity-marker-plugin/Profanity Marker.py`:
```python
#!/usr/bin/env python
"""
Profanity Marker - DaVinci Resolve Plugin

Scans timeline subtitles for profanity and adds red markers.
Run from: Workspace -> Scripts -> Comp -> Profanity Marker
"""

# Placeholder - implementation follows in subsequent tasks
print("Profanity Marker plugin loaded")
```

**Step 3: Commit**

```bash
git add resolve-profanity-marker-plugin/
git commit -m "feat(plugin): create plugin directory structure"
```

---

## Task 2: Bundle better-profanity Library

**Files:**
- Create: `resolve-profanity-marker-plugin/better_profanity/` (copy from pip)

**Step 1: Locate better-profanity source**

Find where pip installed better-profanity:
```bash
python -c "import better_profanity; print(better_profanity.__file__)"
```

**Step 2: Copy the library folder**

Copy the entire `better_profanity` folder (including `__init__.py`, `profanity.py`, and any data files) to `resolve-profanity-marker-plugin/better_profanity/`.

**Step 3: Verify structure**

```
resolve-profanity-marker-plugin/
├── Profanity Marker.py
└── better_profanity/
    ├── __init__.py
    ├── profanity.py
    ├── profanity_wordlist.txt (or similar data file)
    └── ...
```

**Step 4: Commit**

```bash
git add resolve-profanity-marker-plugin/better_profanity/
git commit -m "feat(plugin): bundle better-profanity library"
```

---

## Task 3: Implement Config Loading and Saving

**Files:**
- Modify: `resolve-profanity-marker-plugin/Profanity Marker.py`

**Step 1: Add config functions**

Add to `Profanity Marker.py`:
```python
import os
import sys
import json

# Add plugin directory to path for bundled better_profanity
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, SCRIPT_DIR)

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
    except Exception:
        return DEFAULT_CONFIG.copy()


def save_config(config):
    """Save config to JSON file."""
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2)
```

**Step 2: Commit**

```bash
git add resolve-profanity-marker-plugin/
git commit -m "feat(plugin): add config loading and saving"
```

---

## Task 4: Implement Profanity Detection

**Files:**
- Modify: `resolve-profanity-marker-plugin/Profanity Marker.py`

**Step 1: Add profanity detection functions**

Add to `Profanity Marker.py`:
```python
from better_profanity import profanity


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
```

**Step 2: Commit**

```bash
git add resolve-profanity-marker-plugin/
git commit -m "feat(plugin): add profanity detection functions"
```

---

## Task 5: Implement Subtitle Reading from Timeline

**Files:**
- Modify: `resolve-profanity-marker-plugin/Profanity Marker.py`

**Step 1: Add subtitle reading functions**

Add to `Profanity Marker.py`:
```python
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
```

**Step 2: Commit**

```bash
git add resolve-profanity-marker-plugin/
git commit -m "feat(plugin): add subtitle reading from timeline"
```

---

## Task 6: Implement Marker Adding

**Files:**
- Modify: `resolve-profanity-marker-plugin/Profanity Marker.py`

**Step 1: Add marker functions**

Add to `Profanity Marker.py`:
```python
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
```

**Step 2: Commit**

```bash
git add resolve-profanity-marker-plugin/
git commit -m "feat(plugin): add marker placement functions"
```

---

## Task 7: Implement Main Dialog

**Files:**
- Modify: `resolve-profanity-marker-plugin/Profanity Marker.py`

**Step 1: Add main dialog and entry point**

Add to `Profanity Marker.py`:
```python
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

    # Main loop (allows returning to main dialog from settings)
    while True:
        # Initialize profanity detector with current config
        initialize_profanity(config)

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
            continue  # Return to main dialog

        if action == "add":
            if detections:
                added = add_markers(timeline, detections, config["buffer_seconds"])
                print(f"Profanity Marker: Added {added} marker(s)")
            return


# Run the plugin
main()
```

**Step 2: Commit**

```bash
git add resolve-profanity-marker-plugin/
git commit -m "feat(plugin): add main dialog and entry point"
```

---

## Task 8: Write Installation README

**Files:**
- Create: `resolve-profanity-marker-plugin/README.md`

**Step 1: Create README**

Create `resolve-profanity-marker-plugin/README.md`:
```markdown
# Profanity Marker - DaVinci Resolve Plugin

Automatically detects profanity in your timeline's subtitles and adds red markers for easy review.

## Installation

1. **Download** this folder (`resolve-profanity-marker-plugin`)

2. **Copy contents** to DaVinci Resolve's Scripts folder:

   | OS | Path |
   |----|------|
   | Windows | `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Comp\` |
   | macOS | `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Comp/` |
   | Linux | `~/.local/share/DaVinci Resolve/Fusion/Scripts/Comp/` |

3. **Restart** DaVinci Resolve

## Usage

1. Open a project with a timeline containing subtitles
2. Go to **Workspace** > **Scripts** > **Comp** > **Profanity Marker**
3. Select subtitle track (if multiple)
4. Review detection count and click **Add Markers**

## Settings

Click **Settings** in the main dialog to configure:

- **Buffer time** - Seconds before profanity to place marker (default: 0.3)
- **Remove words** - Words to exclude from detection (e.g., "damn, hell")
- **Add words** - Custom words to flag

Settings are saved to `profanity_config.json` in the plugin folder.

## Requirements

- DaVinci Resolve 18+ (Free or Studio)
- No additional installation required (all dependencies bundled)
```

**Step 2: Commit**

```bash
git add resolve-profanity-marker-plugin/README.md
git commit -m "docs(plugin): add installation README"
```

---

## Task 9: Test Plugin in Resolve

**Files:**
- None (manual testing)

**Step 1: Copy plugin to Resolve Scripts folder**

Windows:
```bash
xcopy /E /I resolve-profanity-marker-plugin "%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Comp\Profanity Marker"
```

**Step 2: Test in Resolve**

1. Open DaVinci Resolve
2. Open/create a project with subtitles on a subtitle track
3. Go to Workspace > Scripts > Comp > Profanity Marker
4. Verify:
   - Dialog appears with detection count
   - Settings dialog opens and saves
   - Markers are added to timeline

**Step 3: Fix any issues found during testing**

Debug by checking Resolve's console output for errors.

---

## Task 10: Create Pull Request

**Step 1: Push branch**

```bash
git push -u origin add-plugin-implementation
```

**Step 2: Create PR**

```bash
gh pr create --title "Add in-app Resolve plugin" --body "## Summary
- Adds DaVinci Resolve plugin for profanity detection
- Reads subtitles directly from timeline
- Bundles better-profanity library (no pip needed)
- Settings dialog for buffer time and word customization

## Test plan
- [ ] Install plugin in Resolve Scripts folder
- [ ] Test with timeline containing subtitle track
- [ ] Verify markers are added at correct positions
- [ ] Verify settings persist between runs"
```

---

## Summary

| Task | Description |
|------|-------------|
| 1 | Create plugin directory structure |
| 2 | Bundle better-profanity library |
| 3 | Implement config loading/saving |
| 4 | Implement profanity detection |
| 5 | Implement subtitle reading |
| 6 | Implement marker adding |
| 7 | Implement main dialog and entry point |
| 8 | Write installation README |
| 9 | Test plugin in Resolve |
| 10 | Create pull request |

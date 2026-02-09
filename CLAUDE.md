# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Profanity detection and timeline marker tool for DaVinci Resolve. Three implementations share the same core workflow (detect profanity in subtitles → place timeline markers → optionally refine to word-level timing via VOSK).

---

## Standalone App (`profanity-marker-app/`)

PySide6 GUI that connects to Resolve via IPC. Adds audio refinement using `pyav` + VOSK to get word-level marker placement. Refinement runs in a `QThread` to keep UI responsive.

### Setup
```bash
cd profanity-marker-app
python setup.py
```
This creates `venv/`, installs deps from `requirements.txt`, downloads the VOSK model to `models/`, and generates a launcher stub (`Profanity Marker (External).py`) in Resolve's `Scripts/Comp/` folder.

### Uninstall
```bash
cd profanity-marker-app
python uninstall.py
```
Removes `venv/`, `models/`, and the Resolve launcher stub.

### Run
```bash
# From command line
profanity-marker-app/venv/Scripts/python profanity-marker-app/app/main.py

# From Resolve
# Workspace > Scripts > Comp > Profanity Marker (External)
```

### Tests
```bash
profanity-marker-app/venv/Scripts/python -m pytest profanity-marker-app/tests/ -v
```
Tests cover `config.py`, `detection.py`, `vosk_refiner.py`, and `resolve_api.py` (mocked). No Resolve instance needed.

### Config
`profanity-marker-app/config.json` — created on first run. Keys: `buffer_seconds`, `remove_words`, `add_words`.

---

## CLI Tool (`resolve-profanity-marker-cli/`)

Single-script CLI. Parses SRT files, detects profanity, connects to Resolve via `DaVinciResolveScript` to place markers. No audio refinement.

### Setup
```bash
pip install -r resolve-profanity-marker-cli/requirements.txt
```
Only dependency is `better-profanity`. Also requires DaVinci Resolve running (for the scripting API).

### Run
```bash
python resolve-profanity-marker-cli/resolve_profanity_marker.py subtitles.srt --buffer 0.5
```

### Notes
The `test_*.py` files in this directory are manual diagnostic scripts that require a running Resolve instance — not automated tests.

---

## In-App Plugin (`resolve-profanity-marker-plugin/`)

Fusion script that runs inside Resolve's script environment. Bundles `_better_profanity` so no pip install is needed. Works on both Resolve Free (console output) and Studio (UI dialogs).

### Setup
1. Copy `Profanity Marker.py` to Resolve's `Scripts/Comp/` folder
2. Copy `_better_profanity/` to Resolve's `Modules/ProfanityMarker/` folder

Platform paths:
| OS | Scripts | Modules |
|----|---------|---------|
| Windows | `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Comp\` | `...\Modules\ProfanityMarker\` |
| macOS | `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Comp/` | `.../Modules/ProfanityMarker/` |
| Linux | `~/.local/share/DaVinci Resolve/Fusion/Scripts/Comp/` | `.../Modules/ProfanityMarker/` |

### Run
Workspace > Scripts > Comp > Profanity Marker

### Config
`profanity_config.json` in the `Scripts/Comp/` folder. Keys: `buffer_seconds`, `remove_words`, `add_words`.

---

## Architecture

### Resolve API Integration

All three implementations connect via `DaVinciResolveScript` (IPC). The module lives in Resolve's install directory under `Developer/Scripting/Modules/`. Connection pattern:

```python
import DaVinciResolveScript as dvr
resolve = dvr.scriptapp("Resolve")
```

The plugin variant gets `resolve` from the global `fusion` object (`fusion.GetResolve()`).

### Marker Metadata Convention

Markers store JSON in Resolve's `customData` field:
```json
{"words": ["damn"], "subtitle_range": {"start_frame": 100, "end_frame": 200, "start_seconds": 4.0, "end_seconds": 8.0}, "status": "pending"}
```

Status flow: `pending` (Red marker) → `refined` (Green) or `not_found` (Yellow).

### Source Timing Math (Audio Refinement)

Converting timeline position to source file position for audio extraction:
```
source_frame = left_offset + (timeline_frame - clip_start)
```

Where `left_offset = item.GetLeftOffset()` accounts for trimmed/moved clips. This is critical for correct audio segment extraction in `resolve_api.get_source_info()` and the `RefineWorker`.

### Plugin Bundled Dependencies

The plugin bundles `_better_profanity` in `resolve-profanity-marker-plugin/` because Resolve's script environment can't pip install. The standalone app uses pip-installed `better-profanity` instead.

## Outstanding Tasks

Check `TASKS.md` at the start of every conversation and remind the user of any pending tasks.

## Key Conventions

- VOSK models go in `profanity-marker-app/models/` (gitignored)
- Audio extraction produces 16kHz mono 16-bit WAV; the VOSK refiner handles 24-bit and stereo conversion internally
- Resolve API calls are not thread-safe — the `RefineWorker` makes Resolve API calls from its thread which works in practice but is worth noting

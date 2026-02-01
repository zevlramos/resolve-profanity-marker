# External GUI App - Implementation Plan

**Status:** Completed

## Goal
Standalone Python GUI app that connects to DaVinci Resolve via IPC, detects profanity in subtitles, places markers, and refines them to word-level timing using VOSK + pyav audio extraction. No manual audio export needed.

## Decisions
- **Location**: `profanity-marker-app/` (new folder in repo, separate from plugin)
- **Old plugin**: Kept as-is in its own folder. Both coexist.
- **GUI**: PyQt/PySide6
- **Dependencies**: pip-installed in venv (vosk, av, PySide6, better-profanity)
- **Resolve connection**: DaVinciResolveScript (external IPC, works on Free + Studio)
- **Launcher**: Thin stub in Resolve's Scripts/Comp/ that `subprocess.Popen`s the app

## Project Structure
```
profanity-marker-app/
├── setup.py              # One-time bootstrapper (venv, deps, model, launcher)
├── requirements.txt      # vosk, av, PySide6, better-profanity
├── config.json           # User settings (created on first run)
├── README.md
├── app/
│   ├── __init__.py
│   ├── main.py           # Entry point
│   ├── gui.py            # PySide6 main window + dialogs
│   ├── resolve_api.py    # DaVinciResolveScript wrapper
│   ├── detection.py      # Profanity detection (reuses better-profanity)
│   ├── audio.py          # pyav extraction + source timing math
│   ├── vosk_refiner.py   # VOSK transcription + word finding
│   └── config.py         # Config load/save
├── models/               # VOSK model (downloaded by setup)
├── logs/                 # App logs
└── venv/                 # Created by setup
```

## Marker Color Coding
- **Red** = Coarse (subtitle-level, pending refinement)
- **Green** = Refined (word-level, audio-verified)
- **Yellow** = Not found in audio (needs manual review)

---

## Implementation Phases

### Phase 1: Project Scaffolding
- Create folder structure
- Write `requirements.txt`: `vosk`, `av`, `PySide6`, `better-profanity`
- Write `setup.py`: creates venv, pip installs, downloads VOSK model, generates Resolve launcher stub
- Write `app/__init__.py`

### Phase 2: Config + Resolve API
**config.py** — port from plugin lines 36-65:
- `load()` / `save()` with defaults: buffer=0.3, remove_words=[], add_words=[], vosk_model name

**resolve_api.py** — port from plugin lines 93-196 + CLI connection pattern:
- `connect()` via DaVinciResolveScript
- `get_subtitle_tracks()`, `read_subtitles()`, `add_marker()`, `delete_marker()`, `get_markers()`
- `get_timeline_items()` for media access
- Source timing math: `source_frame = left_offset + (marker_frame - clip_start)`

### Phase 3: Detection
**detection.py** — port from plugin lines 68-145:
- Initialize better-profanity with config (custom add/remove words)
- `detect_in_text(text)` → list of profanity words
- `scan_subtitles(subtitles)` → list of detections with frames + context

### Phase 4: Audio Extraction
**audio.py** — new, uses pyav:
- `extract_segment(source_path, start_sec, end_sec)` → temp WAV path (16-bit mono)
- `get_source_timing(timeline_item, timeline_frame, fps)` → {file_path, source_seconds}
- Uses `item.GetMediaPoolItem().GetClipProperty("File Path")` and `GetLeftOffset()`
- Handles cut/moved clips via offset math (tested in tools/test_media_access.py)

### Phase 5: VOSK Refinement
**vosk_refiner.py** — port from plugin lines 228-326 + tools/vosk_prototype.py:
- `load_model(path)` → bool
- `transcribe(wav_path)` → [{word, start, end, conf}, ...]
- `find_word(transcript, target)` → {start, end, confidence} or None
- Handles 24-bit→16-bit conversion, stereo→mono

### Phase 6: GUI (PySide6)
**gui.py** — new, replaces Resolve UIManager:

Main window:
- Connection status indicator (connected/disconnected to Resolve)
- Subtitle track dropdown + "Scan" button
- Detection count label
- "Add Markers" button
- "Refine with Audio" button (enabled when red markers exist + VOSK loaded)
- Progress bar (during refinement)
- "Settings" button
- Status bar for messages

Settings dialog:
- Buffer seconds (spinbox)
- Remove words (text field, comma-separated)
- Add words (text field, comma-separated)
- Save / Cancel

Refinement runs in QThread to keep UI responsive.

### Phase 7: Main Entry Point
**main.py**:
- Setup logging to `logs/app.log`
- Load config
- Connect to Resolve (show error dialog if fails)
- Init detector, audio extractor, VOSK refiner
- Launch GUI with all dependencies injected

### Phase 8: Launcher + Documentation
- `setup.py` generates `Profanity Marker (External).py` in Resolve's Scripts/Comp/
- Launcher uses venv python to `subprocess.Popen` the app
- Write README with install steps and usage

---

## Key Workflows

### Scan & Mark
1. User selects subtitle track → clicks Scan
2. App reads subtitles via Resolve API → runs detection
3. Shows count → user clicks Add Markers
4. RED markers placed with customData JSON (words, subtitle_range, status=pending)

### Refine with Audio (seamless, no export needed)
1. User clicks Refine
2. For each RED marker with status=pending:
   a. Read customData for subtitle time range + words
   b. Find timeline item at that position
   c. Get source file path + calculate source timing (offset math)
   d. pyav extracts audio segment → temp WAV
   e. VOSK transcribes → find each word's timing
   f. Delete RED marker → create GREEN marker at word position (or YELLOW if not found)
3. Progress bar updates throughout
4. Summary: "Refined X markers, Y not found"

---

## Critical Files to Port From

| Source | What to reuse |
|--------|---------------|
| `resolve-profanity-marker-plugin/Profanity Marker.py` | Detection (68-145), subtitles (93-125), markers (148-196), VOSK (228-411) |
| `resolve-profanity-marker-cli/resolve_profanity_marker.py` | DaVinciResolveScript connection pattern |
| `tools/vosk_prototype.py` | Audio format handling, 24-bit conversion |
| `tools/test_media_access.py` | Source timing offset math |

## Files to Create

| File | Description |
|------|-------------|
| `profanity-marker-app/setup.py` | Bootstrapper |
| `profanity-marker-app/requirements.txt` | Dependencies |
| `profanity-marker-app/app/main.py` | Entry point |
| `profanity-marker-app/app/gui.py` | PySide6 UI |
| `profanity-marker-app/app/resolve_api.py` | Resolve IPC wrapper |
| `profanity-marker-app/app/detection.py` | Profanity detection |
| `profanity-marker-app/app/audio.py` | pyav audio extraction |
| `profanity-marker-app/app/vosk_refiner.py` | VOSK transcription |
| `profanity-marker-app/app/config.py` | Config management |
| `profanity-marker-app/README.md` | Documentation |

---

## Verification

1. **Setup**: Run `setup.py` → venv created, deps installed, model downloaded
2. **Connection**: Launch app → shows "Connected to [timeline name]"
3. **Scan**: Select track → shows detection count
4. **Markers**: Add markers → RED markers appear on timeline with customData
5. **Refine**: Click refine → GREEN markers at word positions, RED markers removed
6. **Not found**: Word missing from audio → YELLOW marker
7. **Settings**: Change config → persists across restarts
8. **Launcher**: Run from Resolve menu → app window opens

## Risks

| Risk | Mitigation |
|------|------------|
| Source file moved/deleted | Skip marker, log warning, continue others |
| pyav can't decode format | Show error for that clip, continue others |
| VOSK can't find word | YELLOW marker, user reviews manually |
| Resolve not running | Clear error dialog on launch |
| Large files | Extract only subtitle-range segment, not whole file |

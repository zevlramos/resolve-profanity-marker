# Profanity Marker - External GUI App

Standalone PySide6 app that connects to DaVinci Resolve via IPC to detect profanity in subtitles, place timeline markers, and refine them to word-level timing using VOSK speech recognition.

## Setup

```bash
python setup.py
```

This will:
1. Create a virtual environment
2. Install dependencies (vosk, av, PySide6, better-profanity)
3. Download the VOSK speech model (~1.8GB)
4. Create a launcher in Resolve's Scripts/Utility/ folder

All files except the launcher stay inside this project folder (venv, models, config, logs). The launcher placed in Resolve's Scripts/Utility/ folder is the only file outside the project directory.

> **Note:** The launcher contains hardcoded absolute paths to this project folder. If you move or rename the project directory, the launcher will break. Re-run `python setup.py` to regenerate it with the correct paths.

## Uninstall

```bash
python uninstall.py
```

Removes the virtual environment, VOSK models directory, and the Resolve launcher stub.

## Usage

### From Resolve
Workspace > Scripts > Utility > **Profanity Marker (External)**

### From command line
```bash
venv/Scripts/python -m app.main    # Windows
venv/bin/python -m app.main        # macOS/Linux
```

## Workflow

1. **Scan** - Select a subtitle track and scan for profanity
2. **Add Markers** - Place red markers at each detection point
3. **Refine with Audio** - VOSK analyzes source audio to find exact word timing

### Marker Colors
- **Red** - Coarse position (subtitle-level, pending refinement)
- **Green** - Refined position (word-level, audio-verified)
- **Yellow** - Word not found in audio (needs manual review)

## Settings

- **Buffer seconds** - Time offset before subtitle start for marker placement
- **Remove words** - Words to exclude from the default profanity list
- **Add words** - Custom words to flag as profanity

## Requirements

- **Python 3.10+** — Must be installed and available on your system PATH before running setup. Python is not bundled. Download from [python.org](https://www.python.org/downloads/) if needed.
- DaVinci Resolve (Free or Studio) running
- Timeline with subtitle track(s)

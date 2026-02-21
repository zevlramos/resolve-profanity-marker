# Resolve Profanity Marker

Profanity detection and timeline marker tools for DaVinci Resolve. Scans subtitles for profanity and places markers on your timeline so you can quickly find and censor flagged words.

Three implementations are available depending on your needs:

| Project | Description | Audio Refinement | Install |
|---------|-------------|:---:|---------|
| [External GUI App](profanity-marker-app/) | Standalone PySide6 window with word-level audio refinement via VOSK | Yes | `python setup.py` |
| [CLI Tool](resolve-profanity-marker-cli/) | Single-script CLI that parses SRT files | No | `pip install -r requirements.txt` |
| [In-App Plugin](resolve-profanity-marker-plugin/) | Fusion script that runs inside Resolve (no pip needed) | No | Copy files to Resolve folders |

## Quick Start

### External GUI App (recommended)

```bash
cd profanity-marker-app
python setup.py
```

This creates a virtual environment, installs dependencies, downloads the VOSK speech model, and generates a launcher in Resolve's Scripts/Utility/ folder. Launch from Resolve via **Workspace > Scripts > Utility > Profanity Marker (External)**.

To uninstall: `python uninstall.py` (removes venv, models, and the Resolve launcher).

### CLI Tool

```bash
cd resolve-profanity-marker-cli
pip install -r requirements.txt
python resolve_profanity_marker.py subtitles.srt
```

### In-App Plugin

Copy `Profanity Marker.py` and the `_better_profanity/` folder to the appropriate Resolve directories. See the [plugin README](resolve-profanity-marker-plugin/README.md) for platform-specific paths.

## How It Works

1. **Scan** subtitle tracks (or an SRT file) for profanity using `better-profanity`
2. **Place red markers** on the Resolve timeline at each detection
3. *(GUI app only)* **Refine markers** using VOSK speech recognition to get exact word-level timing

### Marker Colors (GUI App)

- **Red** — Coarse position (subtitle-level, pending refinement)
- **Green** — Refined position (word-level, audio-verified)
- **Yellow** — Word not found in audio (needs manual review)

## Requirements

- DaVinci Resolve (Free or Studio) running with a timeline open
- Python 3.10+

## License

MIT License

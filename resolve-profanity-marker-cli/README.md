# Resolve Profanity Marker

Automatically add markers to your DaVinci Resolve timeline at profanity timestamps. Designed for content creators who need to identify and censor profanity in VODs for YouTube or other platforms.

## How It Works

1. Export an SRT subtitle file from your video (via Resolve, YouTube, or other transcription tool)
2. Run the script - it automatically detects profanity and adds red markers to your Resolve timeline
3. Review the markers and censor as needed

The script uses the `better-profanity` library to scan subtitle text and identify profanity, then connects to DaVinci Resolve's scripting API to place markers at the detected timestamps.

## Requirements

- **DaVinci Resolve** (free or Studio version - both support the scripting API)
- **Python 3.10+** (tested with 3.12)
- A project open in Resolve with an active timeline

## Installation

### 1. Install Python

**Windows:**
```powershell
winget install Python.Python.3.12
```

**macOS:**
```bash
brew install python@3.12
```

**Linux (Debian/Ubuntu):**
```bash
sudo apt update && sudo apt install python3 python3-pip
```

Restart your terminal after installation.

### 2. Clone this repository

```bash
git clone https://github.com/zevlramos/resolve-profanity-marker.git
cd resolve-profanity-marker/resolve-profanity-marker-cli
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Verify Python is working

```bash
python --version
```

## Usage

### Basic Usage

1. Open DaVinci Resolve
2. Open your project and navigate to the timeline you want to mark
3. Place your SRT subtitle file in the project directory
4. Run the script:

```bash
python resolve_profanity_marker.py your_subtitles.srt
```

Red markers will appear on your timeline at each detected profanity.

### Command-Line Options

```bash
# Use default SRT file (subtitles.srt)
python resolve_profanity_marker.py

# Specify a custom SRT file
python resolve_profanity_marker.py my_video.srt

# Adjust the buffer time (default: 0.3 seconds)
python resolve_profanity_marker.py my_video.srt --buffer 0.5
```

The buffer places markers slightly before the profanity word starts, giving you time to apply censoring effects.

## Customizing Profanity Detection

The script uses a `profanity_config.json` file to customize which words are detected. Create this file in the same directory as the script:

```json
{
  "enabled": true,
  "remove_words": [
    "damn",
    "hell"
  ],
  "add_words": [
    "custom_word"
  ]
}
```

### Configuration Options

| Field | Description |
|-------|-------------|
| `enabled` | Set to `false` to disable profanity detection entirely |
| `remove_words` | Words to exclude from detection (e.g., mild profanity you allow) |
| `add_words` | Custom words to add to the detection list |

The `better-profanity` library includes 916 built-in profanity words. Use `remove_words` to exclude words you consider acceptable for your content.

## What Gets Added to Resolve

Each detected profanity creates a marker with:
- **Color:** Red
- **Name:** The flagged word
- **Note:** Confidence level and surrounding context
- **Frame:** Placed at the timestamp minus the buffer time

## Troubleshooting

### "Could not connect to DaVinci Resolve"
- Make sure Resolve is open
- Make sure a project is loaded
- Make sure Resolve is running (both free and Studio versions support scripting)

### "Could not import DaVinciResolveScript"
The script looks for Resolve's scripting module in the default location for your OS:

| OS | Default Path |
|----|--------------|
| Windows | `C:\ProgramData\Blackmagic Design\DaVinci Resolve\Support\Developer\Scripting\Modules` |
| macOS | `/Library/Application Support/Blackmagic Design/DaVinci Resolve/Developer/Scripting/Modules` |
| Linux | `/opt/resolve/Developer/Scripting/Modules` |

**Custom installation?** Set the `RESOLVE_SCRIPT_API` environment variable to your Resolve scripting path:

```bash
# Example for custom install (point to the Scripting folder, not Modules)
export RESOLVE_SCRIPT_API="/custom/path/to/Developer/Scripting"
```

### "No timeline is currently open"
- Open a timeline in Resolve before running the script

### "SRT file not found"
- Ensure the SRT file path is correct
- Use absolute paths or place the SRT in the same directory as the script

### Markers not appearing
- Check that the timestamps in your SRT match your timeline's duration
- Ensure the timeline frame rate matches your source footage
- Verify profanity was actually detected (check console output)

## Exporting SRT Files

### From DaVinci Resolve
1. Right-click your timeline → **Timelines** → **Export** → **Subtitles**
2. Choose SRT format

### From YouTube
1. Go to **Video Manager** → Select video → **Subtitles/CC**
2. Download the auto-generated or uploaded subtitles as SRT

### Using Third-Party Tools
- [Whisper](https://github.com/openai/whisper) - Open-source transcription
- [Rev.com](https://www.rev.com/) - Professional transcription service
- [Otter.ai](https://otter.ai/) - AI transcription service

## Files

| File | Purpose |
|------|---------|
| `resolve_profanity_marker.py` | Main script that detects profanity and adds markers |
| `profanity_config.json` | Optional configuration for customizing word detection |
| `test_resolve_api.py` | Diagnostic script to verify Resolve API connection |

## License

MIT License - feel free to use and modify for your projects.

## Contributing

Issues and pull requests are welcome! If you encounter bugs or have feature suggestions, please open an issue on GitHub.

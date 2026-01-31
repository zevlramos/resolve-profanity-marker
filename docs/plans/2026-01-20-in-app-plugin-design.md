# In-App Plugin Design

**Date:** 2026-01-20
**Status:** Completed

## Overview

A DaVinci Resolve plugin that detects profanity in timeline subtitles and adds red markers. Runs directly from Resolve's Scripts menu with no command line required.

## User Workflow

1. Open Resolve with a project/timeline containing subtitles
2. Run from **Workspace → Scripts → Comp → Profanity Marker**
3. If multiple subtitle tracks exist, select which one to scan
4. Plugin scans and shows: "Found X profanity instances. Add markers?"
5. Click **Add Markers** to place red markers on timeline
6. Markers show word name and context (same format as CLI version)

## Main Dialog

**Elements:**
- Detection count message (e.g., "Found 7 profanity instances")
- **Add Markers** button - primary action, adds markers and closes
- **Settings** button - opens settings dialog
- **Cancel** button - closes without action

**Subtitle track handling:**
- No tracks: Show error message, exit
- One track: Use automatically
- Multiple tracks: Show dropdown to select

## Settings Dialog

Opens from Settings button on main dialog. Changes persist to config file.

**Fields:**
- **Buffer time** - Numeric input, default 0.3 seconds. Markers placed this many seconds before the profanity timestamp.
- **Remove words** - Words to exclude from detection (e.g., "damn", "hell")
- **Add words** - Custom words to add to detection

**Buttons:** Save, Cancel

## Config File

Location: Same folder as plugin script
Filename: `profanity_config.json`

```json
{
  "enabled": true,
  "buffer_seconds": 0.3,
  "remove_words": [],
  "add_words": []
}
```

## Technical Implementation

### Reading Subtitles from Timeline

- Use `timeline.GetItemListInTrack("subtitle", trackIndex)` to get subtitle items
- Extract start time and text content from each item
- Convert timecodes to frames using timeline's frame rate

### Profanity Detection

- Use bundled `better-profanity` library (same as CLI)
- Apply config: remove excluded words, add custom words
- Return list of detections with word, timestamp, context

### Adding Markers

- Same logic as CLI version
- Red markers with word as name
- Note contains confidence and context
- Frame position = (subtitle start - buffer) converted to frames

### Dependencies

- `better-profanity` library bundled directly in plugin folder
- No pip install required
- Uses Resolve's built-in `resolve` and `fusion` globals

## File Structure

```
resolve-profanity-marker/
├── resolve-profanity-marker-cli/      # Existing CLI tool
│   └── ...
├── resolve-profanity-marker-plugin/   # New plugin
│   ├── Profanity Marker.py            # Main plugin script
│   ├── profanity_config.json          # Config (created on first save)
│   ├── better_profanity/              # Bundled library
│   │   ├── __init__.py
│   │   ├── profanity.py
│   │   └── ...
│   └── README.md                      # Installation instructions
```

## Installation

Users copy the `resolve-profanity-marker-plugin/` contents to:

| OS | Path |
|----|------|
| Windows | `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Comp\` |
| macOS | `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Comp/` |
| Linux | `~/.local/share/DaVinci Resolve/Fusion/Scripts/Comp/` |

No Python installation or pip commands required.

## Future Enhancements

- Editable detection list before confirming (uncheck items to skip)

## References

- CLI implementation: `resolve-profanity-marker-cli/resolve_profanity_marker.py`
- better-profanity: https://pypi.org/project/better-profanity/

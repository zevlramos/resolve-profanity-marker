# Profanity Marker - DaVinci Resolve Plugin

Automatically detects profanity in your timeline's subtitles and adds red markers for easy review.

## Installation

1. **Download** this folder (`resolve-profanity-marker-plugin`)

2. **Copy `Profanity Marker.py`** to the Scripts folder:

   | OS | Path |
   |----|------|
   | Windows | `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Scripts\Comp\` |
   | macOS | `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Scripts/Comp/` |
   | Linux | `~/.local/share/DaVinci Resolve/Fusion/Scripts/Comp/` |

3. **Copy `_better_profanity/` folder** to the Modules folder (create `ProfanityMarker` folder if needed):

   | OS | Path |
   |----|------|
   | Windows | `%APPDATA%\Blackmagic Design\DaVinci Resolve\Support\Fusion\Modules\ProfanityMarker\` |
   | macOS | `~/Library/Application Support/Blackmagic Design/DaVinci Resolve/Fusion/Modules/ProfanityMarker/` |
   | Linux | `~/.local/share/DaVinci Resolve/Fusion/Modules/ProfanityMarker/` |

4. **Restart** DaVinci Resolve

## Usage

1. Open a project with a timeline containing subtitles
2. Go to **Workspace** > **Scripts** > **Comp** > **Profanity Marker**

**Resolve Studio:** Dialog shows detection count, track selector, and settings button.

**Resolve Free:** Runs automatically using first subtitle track and config file settings. Check console for output.

## Settings

**Resolve Studio:** Click **Settings** in the main dialog to configure.

**Resolve Free:** Edit `profanity_config.json` in the Scripts/Comp folder directly.

Options:
- **buffer_seconds** - Seconds before profanity to place marker (default: 0.3)
- **remove_words** - Words to exclude from detection (e.g., `["damn", "hell"]`)
- **add_words** - Custom words to flag (e.g., `["customword"]`)

## Requirements

- DaVinci Resolve 18+ (Free or Studio)
- No additional installation required (all dependencies bundled)

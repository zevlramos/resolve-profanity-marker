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

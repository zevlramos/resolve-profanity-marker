#!/usr/bin/env python
"""
Profanity Marker - DaVinci Resolve Plugin

Scans timeline subtitles for profanity and adds red markers.
Run from: Workspace -> Scripts -> Comp -> Profanity Marker
"""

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
    except (json.JSONDecodeError, IOError, OSError):
        return DEFAULT_CONFIG.copy()


def save_config(config):
    """Save config to JSON file."""
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
    except (IOError, OSError):
        pass  # Silently fail - settings won't persist but plugin continues

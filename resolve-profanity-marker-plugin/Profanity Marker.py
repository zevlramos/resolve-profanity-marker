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

from better_profanity import profanity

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

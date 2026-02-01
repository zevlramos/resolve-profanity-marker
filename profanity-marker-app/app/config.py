"""Configuration management for Profanity Marker app."""

import json
import os

DEFAULT_CONFIG = {
    "buffer_seconds": 0.3,
    "remove_words": [],
    "add_words": [],
    "vosk_model": "vosk-model-small-en-us-0.15"
}


def get_config_path():
    """Return path to config.json next to the app folder."""
    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(app_dir, "config.json")


def load():
    """Load config from JSON file, return defaults if not found."""
    path = get_config_path()
    if not os.path.exists(path):
        return DEFAULT_CONFIG.copy()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {k: data.get(k, v) for k, v in DEFAULT_CONFIG.items()}
    except (json.JSONDecodeError, IOError, OSError):
        return DEFAULT_CONFIG.copy()


def save(config):
    """Save config to JSON file."""
    path = get_config_path()
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(config, f, indent=2)
    except (IOError, OSError):
        pass

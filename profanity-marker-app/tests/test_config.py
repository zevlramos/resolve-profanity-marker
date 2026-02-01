"""Tests for app.config module."""

import json
import os
from unittest.mock import patch

from app import config


class TestLoad:
    """Tests for config.load()."""

    def test_returns_defaults_when_no_file(self, tmp_path):
        """Should return default config when config.json doesn't exist."""
        with patch.object(config, "get_config_path", return_value=str(tmp_path / "missing.json")):
            result = config.load()

        assert result == config.DEFAULT_CONFIG
        assert result["buffer_seconds"] == 0.3
        assert result["remove_words"] == []
        assert result["add_words"] == []

    def test_loads_existing_config(self, tmp_path):
        """Should read values from existing config file."""
        cfg = {"buffer_seconds": 0.5, "remove_words": ["darn"], "add_words": ["yikes"], "vosk_model": "custom-model"}
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps(cfg))

        with patch.object(config, "get_config_path", return_value=str(config_file)):
            result = config.load()

        assert result["buffer_seconds"] == 0.5
        assert result["remove_words"] == ["darn"]
        assert result["add_words"] == ["yikes"]
        assert result["vosk_model"] == "custom-model"

    def test_fills_missing_keys_with_defaults(self, tmp_path):
        """Should use defaults for any keys missing from the file."""
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps({"buffer_seconds": 1.0}))

        with patch.object(config, "get_config_path", return_value=str(config_file)):
            result = config.load()

        assert result["buffer_seconds"] == 1.0
        assert result["remove_words"] == []  # default
        assert result["vosk_model"] == "vosk-model-small-en-us-0.15"  # default

    def test_returns_defaults_on_corrupt_json(self, tmp_path):
        """Should fall back to defaults if config file is invalid JSON."""
        config_file = tmp_path / "config.json"
        config_file.write_text("{not valid json!!!")

        with patch.object(config, "get_config_path", return_value=str(config_file)):
            result = config.load()

        assert result == config.DEFAULT_CONFIG

    def test_returns_copy_not_reference(self):
        """Should return a new dict each call, not a reference to DEFAULT_CONFIG."""
        with patch.object(config, "get_config_path", return_value="/nonexistent/path.json"):
            result1 = config.load()
            result2 = config.load()

        result1["buffer_seconds"] = 999
        assert result2["buffer_seconds"] == 0.3


class TestSave:
    """Tests for config.save()."""

    def test_saves_config_to_file(self, tmp_path):
        """Should write config as JSON to the config path."""
        config_file = tmp_path / "config.json"
        cfg = {"buffer_seconds": 0.7, "remove_words": ["heck"], "add_words": [], "vosk_model": "test"}

        with patch.object(config, "get_config_path", return_value=str(config_file)):
            config.save(cfg)

        saved = json.loads(config_file.read_text())
        assert saved["buffer_seconds"] == 0.7
        assert saved["remove_words"] == ["heck"]

    def test_overwrites_existing_file(self, tmp_path):
        """Should overwrite previous config on save."""
        config_file = tmp_path / "config.json"
        config_file.write_text(json.dumps({"buffer_seconds": 0.1}))

        with patch.object(config, "get_config_path", return_value=str(config_file)):
            config.save({"buffer_seconds": 2.0, "remove_words": [], "add_words": [], "vosk_model": "x"})

        saved = json.loads(config_file.read_text())
        assert saved["buffer_seconds"] == 2.0

    def test_silently_fails_on_bad_path(self):
        """Should not raise when the path is not writable."""
        with patch.object(config, "get_config_path", return_value="/nonexistent/dir/config.json"):
            config.save({"buffer_seconds": 0.3})  # should not raise

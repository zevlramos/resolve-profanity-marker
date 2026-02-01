"""Tests for app.vosk_refiner module."""

import os

from app import vosk_refiner


class TestFindWord:
    """Tests for vosk_refiner.find_word() - no model needed."""

    def test_finds_exact_match(self, sample_transcript):
        """Should find a word that matches exactly."""
        result = vosk_refiner.find_word(sample_transcript, "hell")
        assert result is not None
        assert result["start"] == 1.1
        assert result["end"] == 1.4
        assert result["confidence"] == 0.92

    def test_case_insensitive(self, sample_transcript):
        """Should match regardless of case."""
        result = vosk_refiner.find_word(sample_transcript, "HELL")
        assert result is not None

    def test_strips_whitespace(self, sample_transcript):
        """Should strip leading/trailing whitespace from target."""
        result = vosk_refiner.find_word(sample_transcript, "  hell  ")
        assert result is not None

    def test_ignores_non_alphanumeric(self, sample_transcript):
        """Should strip punctuation when matching."""
        result = vosk_refiner.find_word(sample_transcript, "hell!")
        assert result is not None

    def test_returns_none_for_missing_word(self, sample_transcript):
        """Should return None when word is not in transcript."""
        result = vosk_refiner.find_word(sample_transcript, "banana")
        assert result is None

    def test_empty_transcript(self):
        """Should return None for empty transcript."""
        result = vosk_refiner.find_word([], "hello")
        assert result is None

    def test_empty_target(self, sample_transcript):
        """Should return None for empty target word."""
        result = vosk_refiner.find_word(sample_transcript, "")
        assert result is None

    def test_finds_first_word(self, sample_transcript):
        """Should find the first word in transcript."""
        result = vosk_refiner.find_word(sample_transcript, "what")
        assert result is not None
        assert result["start"] == 0.5

    def test_finds_last_word(self, sample_transcript):
        """Should find the last word in transcript."""
        result = vosk_refiner.find_word(sample_transcript, "on")
        assert result is not None
        assert result["start"] == 2.1


class TestIsLoaded:
    """Tests for vosk_refiner.is_loaded()."""

    def test_not_loaded_initially(self):
        """Model should not be loaded when module first imported (no model path given)."""
        # Reset internal state
        vosk_refiner._model = None
        assert vosk_refiner.is_loaded() is False


class TestGetModelPath:
    """Tests for vosk_refiner.get_model_path()."""

    def test_returns_none_when_no_models_dir(self, tmp_path):
        """Should return None if models/ directory doesn't exist."""
        result = vosk_refiner.get_model_path(str(tmp_path))
        assert result is None

    def test_finds_preferred_model(self, tmp_path):
        """Should find vosk-model-small-en-us-0.15 first."""
        models_dir = tmp_path / "models"
        models_dir.mkdir()
        (models_dir / "vosk-model-small-en-us-0.15").mkdir()
        (models_dir / "vosk-model-en-us").mkdir()

        result = vosk_refiner.get_model_path(str(tmp_path))
        assert result.endswith("vosk-model-small-en-us-0.15")

    def test_falls_back_to_any_vosk_model(self, tmp_path):
        """Should find any vosk-model-* directory as fallback."""
        models_dir = tmp_path / "models"
        models_dir.mkdir()
        (models_dir / "vosk-model-custom-v2").mkdir()

        result = vosk_refiner.get_model_path(str(tmp_path))
        assert result is not None
        assert "vosk-model-custom-v2" in result

    def test_ignores_non_vosk_dirs(self, tmp_path):
        """Should not match directories that don't start with vosk-model."""
        models_dir = tmp_path / "models"
        models_dir.mkdir()
        (models_dir / "some-other-model").mkdir()

        result = vosk_refiner.get_model_path(str(tmp_path))
        assert result is None

    def test_empty_models_dir(self, tmp_path):
        """Should return None if models/ exists but is empty."""
        (tmp_path / "models").mkdir()
        result = vosk_refiner.get_model_path(str(tmp_path))
        assert result is None


class TestLoadModel:
    """Tests for vosk_refiner.load_model()."""

    def test_returns_false_for_nonexistent_path(self):
        """Should return False when model path doesn't exist."""
        result = vosk_refiner.load_model("/nonexistent/model/path")
        assert result is False

    def test_returns_false_when_vosk_not_installed(self, tmp_path, monkeypatch):
        """Should return False when vosk import fails."""
        model_dir = tmp_path / "model"
        model_dir.mkdir()

        # Force ImportError on vosk
        import builtins
        real_import = builtins.__import__

        def mock_import(name, *args, **kwargs):
            if name == "vosk":
                raise ImportError("No module named 'vosk'")
            return real_import(name, *args, **kwargs)

        monkeypatch.setattr(builtins, "__import__", mock_import)
        vosk_refiner._model = None
        result = vosk_refiner.load_model(str(model_dir))
        assert result is False


class TestTranscribe:
    """Tests for vosk_refiner.transcribe()."""

    def test_returns_empty_when_no_model(self):
        """Should return empty list when no model is loaded."""
        vosk_refiner._model = None
        result = vosk_refiner.transcribe("any_path.wav")
        assert result == []

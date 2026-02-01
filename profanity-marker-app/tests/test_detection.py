"""Tests for app.detection module."""

from app import detection


class TestInitialize:
    """Tests for detection.initialize()."""

    def test_initializes_with_default_config(self, sample_config):
        """Should load default censor words without error."""
        detection.initialize(sample_config)

    def test_add_words_detected(self):
        """Custom add_words should be flagged as profanity."""
        detection.initialize({"remove_words": [], "add_words": ["fluffernutter"]})
        result = detection.detect_in_text("that is fluffernutter")
        assert "fluffernutter" in result

    def test_remove_words_ignored(self):
        """Words in remove_words should not be detected."""
        detection.initialize({"remove_words": ["hell"], "add_words": []})
        result = detection.detect_in_text("what the hell")
        assert "hell" not in result


class TestDetectInText:
    """Tests for detection.detect_in_text()."""

    def setup_method(self):
        """Re-initialize with defaults before each test."""
        detection.initialize({"remove_words": [], "add_words": []})

    def test_detects_profanity(self):
        """Should find known profanity words."""
        result = detection.detect_in_text("what the hell is this")
        assert len(result) > 0

    def test_clean_text_returns_empty(self):
        """Should return empty list for clean text."""
        result = detection.detect_in_text("hello world this is fine")
        assert result == []

    def test_empty_string(self):
        """Should handle empty string input."""
        result = detection.detect_in_text("")
        assert result == []

    def test_returns_unique_words(self):
        """Should not return duplicates if the same word appears twice."""
        result = detection.detect_in_text("hell hell hell")
        assert len(result) == 1


class TestScanSubtitles:
    """Tests for detection.scan_subtitles()."""

    def setup_method(self):
        detection.initialize({"remove_words": [], "add_words": []})

    def test_finds_profanity_in_subtitles(self, sample_subtitles):
        """Should return detections for subtitles containing profanity."""
        results = detection.scan_subtitles(sample_subtitles)
        assert len(results) > 0
        # The second subtitle has profanity
        assert any(d["frame"] == 300 for d in results)

    def test_clean_subtitles_no_detections(self):
        """Should return empty list when no profanity found."""
        subs = [{"start_frame": 0, "end_frame": 100, "text": "This is clean"}]
        results = detection.scan_subtitles(subs)
        assert results == []

    def test_empty_list(self):
        """Should handle empty subtitle list."""
        results = detection.scan_subtitles([])
        assert results == []

    def test_detection_contains_expected_fields(self, sample_subtitles):
        """Each detection should have word, frame, end_frame, context."""
        results = detection.scan_subtitles(sample_subtitles)
        for det in results:
            assert "word" in det
            assert "frame" in det
            assert "end_frame" in det
            assert "context" in det

    def test_context_truncated_to_100_chars(self):
        """Context should be limited to 100 characters."""
        long_text = "hell " + "a" * 200
        subs = [{"start_frame": 0, "end_frame": 100, "text": long_text}]
        results = detection.scan_subtitles(subs)
        assert len(results) > 0
        assert len(results[0]["context"]) <= 100

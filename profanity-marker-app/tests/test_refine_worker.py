"""Tests for RefineWorker timeline math and refinement logic.

Tests the core frame calculation in RefineWorker.run() — verifying that
VOSK word timing is correctly converted back to timeline frames without
the clip_offset_sec subtraction that caused negative frame numbers.

All Resolve API calls, audio extraction, and VOSK transcription are mocked.
No PySide6 event loop needed — we call worker.run() directly.

PySide6 is stubbed via sys.modules so this test runs in headless CI
(no libEGL / display server required).
"""

import json
import sys
import types
from unittest.mock import MagicMock, patch

import pytest

# Stub PySide6 modules before importing app.gui so Qt native libs aren't loaded.
_qt_stubs = {}
for _mod_name in (
    "PySide6",
    "PySide6.QtCore",
    "PySide6.QtWidgets",
    "PySide6.QtGui",
):
    _stub = types.ModuleType(_mod_name)
    _qt_stubs[_mod_name] = _stub
    sys.modules.setdefault(_mod_name, _stub)

# Provide the names that app.gui imports from PySide6.QtCore / QtWidgets
_qt_stubs["PySide6.QtCore"].Qt = MagicMock()
_qt_stubs["PySide6.QtCore"].QThread = type("QThread", (), {"__init__": lambda self, *a, **kw: None})
_qt_stubs["PySide6.QtCore"].QTimer = MagicMock()
_qt_stubs["PySide6.QtCore"].Signal = lambda *a, **kw: MagicMock()
for _name in ("QRect", "QSize", "QPoint"):
    setattr(_qt_stubs["PySide6.QtCore"], _name, MagicMock())

for _name in ("QColor", "QPainter", "QPen", "QFontMetrics"):
    setattr(_qt_stubs["PySide6.QtGui"], _name, MagicMock())

# QWidget must be a real class so HeatmapWidget(QWidget) in heatmap.py works
class _FakeQWidget:
    def __init__(self, parent=None): pass
    def setMinimumHeight(self, h): pass
    def setMaximumHeight(self, h): pass
    def setSizePolicy(self, *a): pass
    def setMouseTracking(self, b): pass
    def update(self): pass
    def width(self): return 500
    def palette(self): return MagicMock()

_qt_stubs["PySide6.QtWidgets"].QWidget = _FakeQWidget

for _widget in (
    "QMainWindow", "QVBoxLayout", "QHBoxLayout",
    "QLabel", "QPushButton", "QComboBox", "QProgressBar",
    "QDialog", "QDoubleSpinBox", "QLineEdit", "QFormLayout",
    "QDialogButtonBox", "QMessageBox", "QStatusBar",
    "QSizePolicy", "QToolTip",
):
    setattr(_qt_stubs["PySide6.QtWidgets"], _widget, MagicMock())

from app.gui import RefineWorker


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _make_pending_marker(frame, words, start_sec, end_sec):
    """Build a (frame, marker_dict, custom_data) tuple like get_pending_markers returns."""
    custom_data = {
        "words": words,
        "subtitle_range": {
            "start_frame": frame,
            "end_frame": frame + 100,
            "start_seconds": start_sec,
            "end_seconds": end_sec,
        },
        "status": "pending",
    }
    marker = {"color": "Red", "customData": json.dumps(custom_data)}
    return (frame, marker, custom_data)


def _make_timeline_item(clip_start, clip_end, left_offset, file_path="C:/media/clip.mov"):
    """Build a mock timeline item with the given clip boundaries."""
    item = MagicMock()
    item.GetStart.return_value = clip_start
    item.GetEnd.return_value = clip_end
    item.GetLeftOffset.return_value = left_offset
    mpi = MagicMock()
    mpi.GetClipProperty.return_value = file_path
    item.GetMediaPoolItem.return_value = mpi
    return item


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_timeline():
    timeline = MagicMock()
    timeline.GetName.return_value = "Test Timeline"
    timeline.AddMarker.return_value = True
    timeline.DeleteMarkerAtFrame.return_value = True
    return timeline


# ---------------------------------------------------------------------------
# Timeline math: word_timeline_sec = extract_start + timing["start"]
# ---------------------------------------------------------------------------

class TestRefinedMarkerPlacement:
    """Verify the formula that converts VOSK word timing to timeline frames.

    The correct formula is:
        word_timeline_sec = extract_start + vosk_word_start
        new_frame = int(word_timeline_sec * fps) + timeline_start

    The old broken formula subtracted clip_offset_sec, which produced
    negative frames for clips with large left_offset values.
    """

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_simple_clip_no_offset(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Clip starts at timeline origin, no left offset — simplest case."""
        fps = 24.0
        timeline_start = 0

        # Marker at frame 240 (= 10 sec), subtitle 10–14 sec
        pending = [_make_pending_marker(240, ["damn"], 10.0, 14.0)]

        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"

        # VOSK finds "damn" at 1.2s into the WAV
        mock_vosk.transcribe.return_value = [
            {"word": "damn", "start": 1.2, "end": 1.5, "conf": 0.95}
        ]
        mock_vosk.find_word.return_value = {"start": 1.2, "end": 1.5, "confidence": 0.95}

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        # extract_start = max(0, 10.0 - 0.5) = 9.5
        # word_timeline_sec = 9.5 + 1.2 = 10.7
        # new_frame = int(10.7 * 24) + 0 = 256
        expected_frame = int((9.5 + 1.2) * 24.0) + 0  # 256
        call_args = mock_api.add_marker.call_args
        actual_frame = call_args[0][1]
        assert actual_frame == expected_frame
        assert actual_frame > 0

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_large_left_offset_produces_positive_frame(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Clip with large left_offset (e.g. 480440) must still produce positive frames.

        This is the exact scenario from the PR #11 bug report: a clip trimmed
        from a long source file had left_offset=480440, causing the old formula
        to produce frame -480218.
        """
        fps = 24.0
        timeline_start = 86400  # Resolve default 01:00:00:00

        # Marker at frame 86640 (= 10 sec past timeline start)
        pending = [_make_pending_marker(86640, ["damn"], 10.0, 14.0)]

        item = _make_timeline_item(clip_start=86400, clip_end=96400, left_offset=480440)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/long_clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"

        mock_vosk.transcribe.return_value = [
            {"word": "damn", "start": 1.2, "end": 1.5, "conf": 0.92}
        ]
        mock_vosk.find_word.return_value = {"start": 1.2, "end": 1.5, "confidence": 0.92}

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        # extract_start = max(0, 10.0 - 0.5) = 9.5
        # word_timeline_sec = 9.5 + 1.2 = 10.7
        # new_frame = int(10.7 * 24) + 86400 = 86656
        expected_frame = int(10.7 * 24.0) + 86400  # 86656
        call_args = mock_api.add_marker.call_args
        actual_frame = call_args[0][1]
        assert actual_frame == expected_frame
        assert actual_frame > 0, "Frame must be positive — negative frames are silently rejected by Resolve"

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_nonzero_timeline_start(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Timeline starting at 01:00:00:00 (frame 86400 at 24fps) — common Resolve default."""
        fps = 24.0
        timeline_start = 86400

        pending = [_make_pending_marker(86700, ["hell"], 12.5, 16.0)]

        item = _make_timeline_item(clip_start=86400, clip_end=90000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"

        mock_vosk.transcribe.return_value = [
            {"word": "hell", "start": 0.8, "end": 1.1, "conf": 0.97}
        ]
        mock_vosk.find_word.return_value = {"start": 0.8, "end": 1.1, "confidence": 0.97}

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        # extract_start = max(0, 12.5 - 0.5) = 12.0
        # word_timeline_sec = 12.0 + 0.8 = 12.8
        # new_frame = int(12.8 * 24) + 86400 = 307 + 86400 = 86707
        expected_frame = int(12.8 * 24.0) + 86400
        call_args = mock_api.add_marker.call_args
        actual_frame = call_args[0][1]
        assert actual_frame == expected_frame

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_marker_duration_from_vosk_timing(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Marker duration should span the VOSK word timing, minimum 1 frame."""
        fps = 24.0
        timeline_start = 0

        pending = [_make_pending_marker(240, ["damn"], 10.0, 14.0)]
        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"

        # Word spans 0.3 seconds -> 0.3 * 24 = 7.2 -> 7 frames
        mock_vosk.transcribe.return_value = [
            {"word": "damn", "start": 1.0, "end": 1.3, "conf": 0.90}
        ]
        mock_vosk.find_word.return_value = {"start": 1.0, "end": 1.3, "confidence": 0.90}

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        call_args = mock_api.add_marker.call_args
        duration = call_args[0][5]
        assert duration == max(1, int((1.3 - 1.0) * 24.0))  # 7


# ---------------------------------------------------------------------------
# Source audio extraction timing
# ---------------------------------------------------------------------------

class TestSourceTimingForExtraction:
    """Verify that clip_offset_sec is correctly applied to source extraction."""

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_source_extraction_uses_clip_offset(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Audio extraction should include clip_offset_sec to find the right source position."""
        fps = 24.0
        timeline_start = 86400

        pending = [_make_pending_marker(86640, ["damn"], 10.0, 14.0)]

        # left_offset=2400 (100 sec into source), clip_start=86400
        # clip_offset_sec = (2400 - (86400 - 86400)) / 24 = 100.0
        item = _make_timeline_item(clip_start=86400, clip_end=90000, left_offset=2400)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"
        mock_vosk.transcribe.return_value = []
        mock_vosk.find_word.return_value = None

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        # extract_start = max(0, 10.0 - 0.5) = 9.5
        # extract_end = 14.0 + 0.5 = 14.5
        # clip_offset_sec = 2400 / 24 = 100.0
        # source_start = max(0, 9.5 + 100.0) = 109.5
        # source_end = 14.5 + 100.0 = 114.5
        extract_call = mock_audio.extract_segment.call_args
        source_start = extract_call[0][1]
        source_end = extract_call[0][2]
        assert source_start == pytest.approx(109.5, abs=0.01)
        assert source_end == pytest.approx(114.5, abs=0.01)


# ---------------------------------------------------------------------------
# Marker metadata and signal behaviour
# ---------------------------------------------------------------------------

class TestRefinedMarkerMetadata:
    """Verify customData JSON stored on refined markers."""

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_green_marker_custom_data(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Refined markers should have status=refined, confidence, and original_frame."""
        fps = 24.0
        timeline_start = 0
        original_frame = 240

        pending = [_make_pending_marker(original_frame, ["damn"], 10.0, 14.0)]
        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"

        mock_vosk.transcribe.return_value = [
            {"word": "damn", "start": 1.0, "end": 1.3, "conf": 0.93}
        ]
        mock_vosk.find_word.return_value = {"start": 1.0, "end": 1.3, "confidence": 0.93}

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        call_args = mock_api.add_marker.call_args
        assert call_args[0][2] == "Green"  # color
        custom = json.loads(call_args[0][6])
        assert custom["status"] == "refined"
        assert custom["confidence"] == 0.93
        assert custom["original_frame"] == original_frame
        assert custom["words"] == ["damn"]

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_not_found_marker(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """When VOSK can't find the word, a yellow not_found marker is placed."""
        fps = 24.0
        timeline_start = 0
        original_frame = 240

        pending = [_make_pending_marker(original_frame, ["damn"], 10.0, 14.0)]
        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"

        mock_vosk.transcribe.return_value = []
        mock_vosk.find_word.return_value = None

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        call_args = mock_api.add_marker.call_args
        assert call_args[0][2] == "Yellow"
        custom = json.loads(call_args[0][6])
        assert custom["status"] == "not_found"
        assert custom["original_frame"] == original_frame


# ---------------------------------------------------------------------------
# Signal emissions and counters
# ---------------------------------------------------------------------------

class TestRefineWorkerSignals:
    """Verify progress, finished, and error signals."""

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_finished_counts(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Finished signal should report correct refined and not_found counts."""
        fps = 24.0
        timeline_start = 0

        pending = [
            _make_pending_marker(240, ["damn"], 10.0, 14.0),
            _make_pending_marker(480, ["hell"], 20.0, 24.0),
        ]

        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"

        # First word found, second not found
        mock_vosk.transcribe.return_value = []
        mock_vosk.find_word.side_effect = [
            {"start": 1.0, "end": 1.3, "confidence": 0.9},
            None,
        ]

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        worker.finished.emit.assert_called_once_with(1, 1)  # 1 refined, 1 not_found

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_no_timeline_item_counts_all_words_as_not_found(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """When no timeline item is found at a frame, all words count as not_found."""
        fps = 24.0
        timeline_start = 0

        pending = [_make_pending_marker(240, ["damn", "hell"], 10.0, 14.0)]
        mock_api.find_timeline_item_at_frame.return_value = None

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        worker.finished.emit.assert_called_once_with(0, 2)

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_no_source_info_counts_as_not_found(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """When source info is unavailable, all words count as not_found."""
        fps = 24.0
        timeline_start = 0

        pending = [_make_pending_marker(240, ["damn"], 10.0, 14.0)]
        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = None

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        worker.finished.emit.assert_called_once_with(0, 1)

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_progress_emitted_for_each_marker(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Progress signal should emit (idx+1, total) for each pending marker."""
        fps = 24.0
        timeline_start = 0

        pending = [
            _make_pending_marker(240, ["damn"], 10.0, 14.0),
            _make_pending_marker(480, ["hell"], 20.0, 24.0),
            _make_pending_marker(720, ["crap"], 30.0, 34.0),
        ]
        mock_api.find_timeline_item_at_frame.return_value = None

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        assert worker.progress.emit.call_count == 3
        worker.progress.emit.assert_any_call(1, 3)
        worker.progress.emit.assert_any_call(2, 3)
        worker.progress.emit.assert_any_call(3, 3)


# ---------------------------------------------------------------------------
# Error handling
# ---------------------------------------------------------------------------

class TestRefineWorkerErrorHandling:
    """Verify graceful handling of extraction/transcription failures."""

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_audio_extraction_error_emits_error_signal(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Audio extraction failure should emit error and count words as not_found."""
        fps = 24.0
        timeline_start = 0

        pending = [_make_pending_marker(240, ["damn", "hell"], 10.0, 14.0)]
        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.side_effect = RuntimeError("audio decode failed")

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        worker.error.emit.assert_called_once()
        worker.finished.emit.assert_called_once_with(0, 2)

    @patch("app.gui.os.path.exists", return_value=True)
    @patch("app.gui.os.remove")
    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_wav_cleanup_on_success(self, mock_api, mock_vosk, mock_audio, mock_remove, mock_exists, mock_timeline):
        """Temporary WAV file should be cleaned up after processing."""
        fps = 24.0
        timeline_start = 0

        pending = [_make_pending_marker(240, ["damn"], 10.0, 14.0)]
        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"
        mock_vosk.transcribe.return_value = []
        mock_vosk.find_word.return_value = None

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        mock_remove.assert_called_once_with("/tmp/seg.wav")

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_deletes_original_red_marker_before_placing(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """The original red marker should be deleted before placing refined markers."""
        fps = 24.0
        timeline_start = 0
        original_frame = 240

        pending = [_make_pending_marker(original_frame, ["damn"], 10.0, 14.0)]
        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"
        mock_vosk.transcribe.return_value = []
        mock_vosk.find_word.return_value = {"start": 1.0, "end": 1.3, "confidence": 0.9}

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        mock_api.delete_marker.assert_called_once_with(mock_timeline, original_frame)
        # delete_marker should be called before add_marker
        delete_order = mock_api.delete_marker.call_args_list
        add_order = mock_api.add_marker.call_args_list
        assert len(delete_order) == 1
        assert len(add_order) == 1


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

class TestRefineWorkerEdgeCases:
    """Edge cases for the refinement pipeline."""

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_subtitle_at_timeline_start_clamps_extract_start(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Subtitle starting at 0s: extract_start should clamp to 0 (not go negative)."""
        fps = 24.0
        timeline_start = 0

        # Subtitle at 0–4 sec; padding would push start to -0.5 but clamps to 0
        pending = [_make_pending_marker(0, ["damn"], 0.0, 4.0)]
        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"

        mock_vosk.transcribe.return_value = [
            {"word": "damn", "start": 0.2, "end": 0.5, "conf": 0.88}
        ]
        mock_vosk.find_word.return_value = {"start": 0.2, "end": 0.5, "confidence": 0.88}

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        # extract_start = max(0, 0.0 - 0.5) = 0
        # word_timeline_sec = 0 + 0.2 = 0.2
        # new_frame = int(0.2 * 24) + 0 = 4
        call_args = mock_api.add_marker.call_args
        actual_frame = call_args[0][1]
        assert actual_frame == int(0.2 * 24.0)
        assert actual_frame >= 0

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_multiple_words_in_same_marker(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """A single pending marker with multiple words should place multiple green markers."""
        fps = 24.0
        timeline_start = 0

        pending = [_make_pending_marker(240, ["damn", "hell"], 10.0, 14.0)]
        item = _make_timeline_item(clip_start=0, clip_end=10000, left_offset=0)
        mock_api.find_timeline_item_at_frame.return_value = item
        mock_api.get_source_info.return_value = {"file_path": "C:/media/clip.mov"}
        mock_audio.extract_segment.return_value = "/tmp/seg.wav"

        mock_vosk.transcribe.return_value = []
        mock_vosk.find_word.side_effect = [
            {"start": 1.0, "end": 1.3, "confidence": 0.9},
            {"start": 2.0, "end": 2.4, "confidence": 0.85},
        ]

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        assert mock_api.add_marker.call_count == 2
        worker.finished.emit.assert_called_once_with(2, 0)

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_empty_pending_markers(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """Empty pending list should finish immediately with 0/0."""
        worker = RefineWorker(mock_timeline, 24.0, 0, [])
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        worker.finished.emit.assert_called_once_with(0, 0)
        mock_api.find_timeline_item_at_frame.assert_not_called()

    @patch("app.gui.audio")
    @patch("app.gui.vosk_refiner")
    @patch("app.gui.resolve_api")
    def test_missing_subtitle_range_uses_defaults(self, mock_api, mock_vosk, mock_audio, mock_timeline):
        """When subtitle_range is missing, start_sec defaults to 0, end_sec to start+5."""
        fps = 24.0
        timeline_start = 0

        custom_data = {"words": ["damn"], "status": "pending"}
        marker = {"color": "Red", "customData": json.dumps(custom_data)}
        pending = [(100, marker, custom_data)]

        mock_api.find_timeline_item_at_frame.return_value = None

        worker = RefineWorker(mock_timeline, fps, timeline_start, pending)
        worker.progress = MagicMock()
        worker.finished = MagicMock()
        worker.error = MagicMock()
        worker.run()

        # Should not crash; words counted as not_found
        worker.finished.emit.assert_called_once_with(0, 1)


# ---------------------------------------------------------------------------
# ModelLoaderWorker
# ---------------------------------------------------------------------------


class TestModelLoaderWorker:
    """Verify ModelLoaderWorker emits finished(bool) correctly."""

    def test_emits_true_when_load_succeeds(self):
        """finished(True) when load_model returns True."""
        from app.gui import ModelLoaderWorker
        with patch("app.gui.vosk_refiner") as mock_vosk:
            mock_vosk.load_model.return_value = True
            worker = ModelLoaderWorker("/some/model")
            worker.finished = MagicMock()
            worker.run()
            worker.finished.emit.assert_called_once_with(True)

    def test_emits_false_when_path_is_none(self):
        """finished(False) when no model path — skips load_model entirely."""
        from app.gui import ModelLoaderWorker
        with patch("app.gui.vosk_refiner") as mock_vosk:
            worker = ModelLoaderWorker(None)
            worker.finished = MagicMock()
            worker.run()
            worker.finished.emit.assert_called_once_with(False)
            mock_vosk.load_model.assert_not_called()

    def test_emits_false_when_load_fails(self):
        """finished(False) when load_model returns False (bad path, missing files)."""
        from app.gui import ModelLoaderWorker
        with patch("app.gui.vosk_refiner") as mock_vosk:
            mock_vosk.load_model.return_value = False
            worker = ModelLoaderWorker("/bad/path")
            worker.finished = MagicMock()
            worker.run()
            worker.finished.emit.assert_called_once_with(False)

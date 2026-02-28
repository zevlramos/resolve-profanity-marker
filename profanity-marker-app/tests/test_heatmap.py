"""Tests for app.heatmap.HeatmapWidget — pure math and data loading.

Qt is stubbed so no display server is required.  All tests exercise the
pure Python methods (_frame_to_x, _x_to_frame, _compute_stats, etc.) by
constructing a widget directly and controlling its width() via a mock.
"""

import json
import sys
import types
from unittest.mock import MagicMock

import pytest

# ---------------------------------------------------------------------------
# Stub PySide6 before importing app.heatmap
# ---------------------------------------------------------------------------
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

# QtCore stubs
_qt_stubs["PySide6.QtCore"].Qt = MagicMock()
for _name in ("QRect", "QSize", "QPoint"):
    setattr(_qt_stubs["PySide6.QtCore"], _name, MagicMock())

# QtGui stubs
for _name in ("QColor", "QPainter", "QPen", "QFontMetrics"):
    setattr(_qt_stubs["PySide6.QtGui"], _name, MagicMock())

# QWidget must be a real subclassable type
class _FakeQWidget:
    def __init__(self, parent=None):
        pass
    def setMinimumHeight(self, h): pass
    def setMaximumHeight(self, h): pass
    def setSizePolicy(self, *a): pass
    def setMouseTracking(self, b): pass
    def update(self): pass
    def width(self): return 500
    def palette(self): return MagicMock()

_qt_stubs["PySide6.QtWidgets"].QWidget = _FakeQWidget
_qt_stubs["PySide6.QtWidgets"].QSizePolicy = MagicMock()
_qt_stubs["PySide6.QtWidgets"].QToolTip = MagicMock()

from app.heatmap import HeatmapWidget  # noqa: E402  (must come after stubs)


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

def _make_widget(width=500):
    """Return a HeatmapWidget with a controlled width()."""
    w = HeatmapWidget()
    w.width = MagicMock(return_value=width)
    return w


def _detection(word, frame, end_frame=None):
    return {"word": word, "frame": frame, "end_frame": end_frame or frame + 50, "context": "..."}


def _marker(words, color, status):
    cd = json.dumps({"words": words, "status": status})
    return {"color": color, "name": ", ".join(words), "note": "", "customData": cd}


# ---------------------------------------------------------------------------
# _frame_to_x
# ---------------------------------------------------------------------------

class TestFrameToX:
    """Convert absolute frame number to pixel x position."""

    def test_start_frame_maps_to_zero(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=86400, timeline_end=88200, fps=24.0)
        assert w._frame_to_x(86400) == 0

    def test_end_frame_maps_to_width_minus_one(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=86400, timeline_end=88200, fps=24.0)
        assert w._frame_to_x(88200) == 499

    def test_midpoint_frame_maps_to_half_width(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=0, timeline_end=1000, fps=24.0)
        # ratio = 500/1000 = 0.5; x = int(0.5 * 499) = 249
        assert w._frame_to_x(500) == 249

    def test_frame_before_start_clamped_to_zero(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=100, timeline_end=1100, fps=24.0)
        assert w._frame_to_x(50) == 0

    def test_frame_after_end_clamped_to_width_minus_one(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=0, timeline_end=1000, fps=24.0)
        assert w._frame_to_x(9999) == 499

    def test_standard_resolve_start_offset(self):
        """86400 start (01:00:00:00 at 24fps), tick 10 seconds in."""
        w = _make_widget(width=500)
        # 75-second timeline at 24fps: 86400 to 88200 (1800 frames)
        w.set_detections([], timeline_start=86400, timeline_end=88200, fps=24.0)
        # frame 86640: 240 frames in out of 1800 -> ratio 0.1333 -> x = int(0.1333 * 499)
        expected = int(240 / 1800 * 499)
        assert w._frame_to_x(86640) == expected


# ---------------------------------------------------------------------------
# _x_to_frame
# ---------------------------------------------------------------------------

class TestXToFrame:
    """Convert pixel x position to absolute frame number (the seek direction)."""

    def test_x_zero_returns_timeline_start(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=86400, timeline_end=88200, fps=24.0)
        assert w._x_to_frame(0) == 86400

    def test_x_full_width_returns_timeline_end(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=86400, timeline_end=88200, fps=24.0)
        # ratio = 500/500 = 1.0 (clamped); frame = 86400 + int(1.0 * 1800) = 88200
        assert w._x_to_frame(500) == 88200

    def test_x_midpoint_returns_midpoint_frame(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=0, timeline_end=1000, fps=24.0)
        # ratio = 250/500 = 0.5; frame = 0 + int(0.5 * 1000) = 500
        assert w._x_to_frame(250) == 500

    def test_x_clamped_below_zero(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=100, timeline_end=1100, fps=24.0)
        assert w._x_to_frame(-10) == 100

    def test_x_clamped_above_width(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=0, timeline_end=1000, fps=24.0)
        assert w._x_to_frame(9999) == 1000

    def test_roundtrip_within_pixel_tolerance(self):
        """frame -> x -> frame should recover the original frame within a few frames."""
        w = _make_widget(width=1000)
        w.set_detections([], timeline_start=0, timeline_end=2400, fps=24.0)
        for frame in [0, 100, 600, 1200, 2399]:
            x = w._frame_to_x(frame)
            recovered = w._x_to_frame(x)
            # Pixel quantization at 1000px for 2400 frames: ~2.4 frames per pixel,
            # so round-trip error can be up to ~5 frames.
            assert abs(recovered - frame) <= 5


# ---------------------------------------------------------------------------
# set_detections
# ---------------------------------------------------------------------------

class TestSetDetections:
    """Load pre-marker scan results."""

    def test_populates_ticks_as_red(self):
        w = _make_widget()
        w.set_detections(
            [_detection("hell", 86500), _detection("damn", 86700)],
            timeline_start=86400, timeline_end=88200, fps=24.0
        )
        assert len(w._ticks) == 2
        assert all(t["color"] == "Red" for t in w._ticks)

    def test_tick_frames_match_detection_frames(self):
        w = _make_widget()
        w.set_detections([_detection("hell", 86500)], timeline_start=86400, timeline_end=88200, fps=24.0)
        assert w._ticks[0]["frame"] == 86500

    def test_tick_label_is_word(self):
        w = _make_widget()
        w.set_detections([_detection("hell", 86500)], timeline_start=86400, timeline_end=88200, fps=24.0)
        assert w._ticks[0]["label"] == "hell"

    def test_empty_detections_no_ticks(self):
        w = _make_widget()
        w.set_detections([], timeline_start=0, timeline_end=1000, fps=24.0)
        assert w._ticks == []

    def test_stores_timeline_bounds(self):
        w = _make_widget()
        w.set_detections([], timeline_start=86400, timeline_end=88200, fps=24.0)
        assert w._timeline_start == 86400
        assert w._timeline_end == 88200
        assert w._fps == 24.0

    def test_degenerate_same_start_end_guarded(self):
        """Same start and end should not cause div-by-zero."""
        w = _make_widget()
        w.set_detections([], timeline_start=0, timeline_end=0, fps=24.0)
        assert w._timeline_end == 1  # guarded to 1


# ---------------------------------------------------------------------------
# set_markers
# ---------------------------------------------------------------------------

class TestSetMarkers:
    """Load live Resolve marker data."""

    def test_loads_red_green_yellow_ticks(self):
        w = _make_widget()
        markers = {
            86500: _marker(["hell"], "Red", "pending"),
            86700: _marker(["damn"], "Green", "refined"),
            86900: _marker(["crap"], "Yellow", "not_found"),
        }
        w.set_markers(markers, timeline_start=86400, timeline_end=88200, fps=24.0)
        colors = {t["color"] for t in w._ticks}
        assert colors == {"Red", "Green", "Yellow"}

    def test_tick_frames_match_marker_keys(self):
        w = _make_widget()
        markers = {86500: _marker(["hell"], "Red", "pending")}
        w.set_markers(markers, timeline_start=86400, timeline_end=88200, fps=24.0)
        assert w._ticks[0]["frame"] == 86500

    def test_label_extracted_from_custom_data_words(self):
        w = _make_widget()
        markers = {86500: _marker(["fuck", "shit"], "Red", "pending")}
        w.set_markers(markers, timeline_start=86400, timeline_end=88200, fps=24.0)
        assert "fuck" in w._ticks[0]["label"]
        assert "shit" in w._ticks[0]["label"]

    def test_bad_json_custom_data_falls_back_to_name(self):
        w = _make_widget()
        marker = {"color": "Red", "name": "fallback", "note": "", "customData": "{{bad json"}
        w.set_markers({86500: marker}, timeline_start=86400, timeline_end=88200, fps=24.0)
        assert w._ticks[0]["label"] == "fallback"

    def test_empty_markers_dict_produces_no_ticks(self):
        w = _make_widget()
        w.set_markers({}, timeline_start=0, timeline_end=1000, fps=24.0)
        assert w._ticks == []

    def test_stores_timeline_bounds(self):
        w = _make_widget()
        w.set_markers({}, timeline_start=86400, timeline_end=88200, fps=24.0)
        assert w._timeline_start == 86400
        assert w._timeline_end == 88200


# ---------------------------------------------------------------------------
# clear
# ---------------------------------------------------------------------------

class TestClear:
    """clear() resets all widget state."""

    def test_clears_ticks(self):
        w = _make_widget()
        w.set_detections([_detection("hell", 100)], timeline_start=0, timeline_end=1000, fps=24.0)
        w.clear()
        assert w._ticks == []

    def test_clears_stats_text(self):
        w = _make_widget()
        w.set_detections([_detection("hell", 100)], timeline_start=0, timeline_end=1000, fps=24.0)
        w.clear()
        assert w._stats_text == ""

    def test_resets_timeline_bounds(self):
        w = _make_widget()
        w.set_detections([], timeline_start=86400, timeline_end=88200, fps=24.0)
        w.clear()
        assert w._timeline_start == 0
        assert w._timeline_end == 1


# ---------------------------------------------------------------------------
# _compute_stats
# ---------------------------------------------------------------------------

class TestComputeStats:
    """Stats summary string generation."""

    def test_empty_ticks_returns_empty_string(self):
        w = _make_widget()
        w._ticks = []
        assert w._compute_stats() == ""

    def test_single_detection_singular_form(self):
        w = _make_widget()
        w._ticks = [{"frame": 100, "color": "Red", "label": "hell"}]
        stats = w._compute_stats()
        assert "1 profanity" in stats
        assert "1 unique" in stats
        assert "hell\u00d71" in stats

    def test_multiple_detections_plural_form(self):
        w = _make_widget()
        w._ticks = [
            {"frame": 100, "color": "Red", "label": "hell"},
            {"frame": 200, "color": "Red", "label": "hell"},
            {"frame": 300, "color": "Red", "label": "damn"},
        ]
        stats = w._compute_stats()
        assert "3 profanities" in stats
        assert "2 unique" in stats

    def test_most_common_word_listed_first(self):
        w = _make_widget()
        w._ticks = [
            {"frame": 100, "color": "Red", "label": "hell"},
            {"frame": 200, "color": "Red", "label": "hell"},
            {"frame": 300, "color": "Red", "label": "damn"},
        ]
        stats = w._compute_stats()
        assert stats.index("hell") < stats.index("damn")

    def test_at_most_three_top_words_shown(self):
        w = _make_widget()
        words = ["ass", "bitch", "crap", "damn", "eff"]
        w._ticks = [{"frame": i * 100, "color": "Red", "label": words[i]} for i in range(5)]
        stats = w._compute_stats()
        shown = [word for word in words if f"{word}\u00d7" in stats]
        assert len(shown) <= 3

    def test_multi_word_label_counts_each_word(self):
        w = _make_widget()
        w._ticks = [{"frame": 100, "color": "Red", "label": "fuck, shit"}]
        stats = w._compute_stats()
        assert "2 unique" in stats


# ---------------------------------------------------------------------------
# _tick_at_x
# ---------------------------------------------------------------------------

class TestTickAtX:
    """Find nearest tick to a given pixel x."""

    def test_finds_tick_within_tolerance(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=0, timeline_end=1000, fps=24.0)
        # Tick at frame 500 maps to x = int(0.5 * 499) = 249
        w._ticks = [{"frame": 500, "color": "Red", "label": "hell"}]
        tick = w._tick_at_x(251, tolerance=4)
        assert tick is not None
        assert tick["label"] == "hell"

    def test_returns_none_when_outside_tolerance(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=0, timeline_end=1000, fps=24.0)
        w._ticks = [{"frame": 500, "color": "Red", "label": "hell"}]
        tick = w._tick_at_x(10, tolerance=4)
        assert tick is None

    def test_returns_nearest_when_multiple_ticks(self):
        w = _make_widget(width=500)
        w.set_detections([], timeline_start=0, timeline_end=1000, fps=24.0)
        # tick A at frame 400 -> x~199; tick B at frame 500 -> x~249
        w._ticks = [
            {"frame": 400, "color": "Red", "label": "A"},
            {"frame": 500, "color": "Red", "label": "B"},
        ]
        tick = w._tick_at_x(248, tolerance=10)
        assert tick["label"] == "B"

    def test_empty_ticks_returns_none(self):
        w = _make_widget()
        assert w._tick_at_x(100) is None


# ---------------------------------------------------------------------------
# set_seek_callback
# ---------------------------------------------------------------------------

class TestSeekCallback:
    """seek callback is stored and available."""

    def test_callback_stored(self):
        w = _make_widget()
        fn = MagicMock()
        w.set_seek_callback(fn)
        assert w._seek_callback is fn

    def test_default_callback_is_none(self):
        w = _make_widget()
        assert w._seek_callback is None

"""Tests for MainWindow._check_timeline, _on_disconnected, and _on_project_changed.

Covers the top-down polling logic added in the stale-project-reference fix:
  - _check_timeline detects disconnection and calls _on_disconnected
  - _check_timeline detects reconnect/project-switch and calls _on_project_changed
  - _check_timeline detects same project and refreshes self.project + checks timeline
  - _on_disconnected sets _disconnected=True and disables buttons
  - _on_project_changed clears _disconnected and updates self.project

All Resolve API objects are mocked.  No PySide6 event loop is needed — we
bypass MainWindow.__init__ entirely and only set the instance attributes that
the methods under test actually read.

PySide6 is stubbed via sys.modules.  QMainWindow is given a real (no-op) class
so that ``class MainWindow(QMainWindow)`` in gui.py produces an actual Python
type that supports ``object.__new__``.  All other Qt widgets that are only
*instantiated* inside __init__ (which we skip) can remain as MagicMocks.
"""

import sys
import types
from unittest.mock import MagicMock, patch

import pytest

# ---------------------------------------------------------------------------
# Stub PySide6 before importing app.gui
# ---------------------------------------------------------------------------

# We need QMainWindow to be a real class so that `class MainWindow(QMainWindow)`
# in gui.py creates an actual Python type, not a MagicMock.  Everything else
# that gui.py uses only as instances (widgets, layouts, etc.) can stay as
# MagicMock since __init__ is bypassed in all of our tests.

class _FakeQMainWindow:
    """Minimal stand-in for QMainWindow — real class, no Qt bindings."""
    def __init__(self, *args, **kwargs):
        pass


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

_qt_stubs["PySide6.QtCore"].Qt = MagicMock()
_qt_stubs["PySide6.QtCore"].QThread = type(
    "QThread", (), {"__init__": lambda self, *a, **kw: None}
)
_qt_stubs["PySide6.QtCore"].QTimer = MagicMock()
_qt_stubs["PySide6.QtCore"].Signal = lambda *a, **kw: MagicMock()
for _name in ("QRect", "QSize", "QPoint"):
    setattr(_qt_stubs["PySide6.QtCore"], _name, MagicMock())

for _name in ("QColor", "QPainter", "QPen", "QFontMetrics"):
    setattr(_qt_stubs["PySide6.QtGui"], _name, MagicMock())

# QMainWindow and QWidget must be real classes so gui.py and heatmap.py
# class definitions work when the module is imported.
_qt_stubs["PySide6.QtWidgets"].QMainWindow = _FakeQMainWindow


class _FakeQWidget:
    """Stand-in for QWidget — must expose all methods called in HeatmapWidget.__init__."""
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
    "QVBoxLayout", "QHBoxLayout",
    "QLabel", "QPushButton", "QComboBox", "QProgressBar",
    "QDialog", "QDoubleSpinBox", "QLineEdit", "QFormLayout",
    "QDialogButtonBox", "QMessageBox", "QStatusBar",
    "QSizePolicy", "QToolTip",
):
    setattr(_qt_stubs["PySide6.QtWidgets"], _widget, MagicMock())

from app.gui import MainWindow, _is_placeholder_project  # noqa: E402


# ---------------------------------------------------------------------------
# Helper: build a minimal MainWindow without running __init__
# ---------------------------------------------------------------------------

def _make_window(project_name="My Project"):
    """Return a MainWindow instance with __init__ bypassed.

    Only the attributes read by _check_timeline / _on_disconnected /
    _on_project_changed are set.  Qt widgets are replaced with MagicMocks so
    attribute access and method calls on them never raise.
    """
    win = object.__new__(MainWindow)

    # Resolve-side mocks
    win.project = MagicMock()
    win.project.GetName.return_value = project_name

    win.timeline = MagicMock()
    win.timeline.GetName.return_value = "Main Timeline"

    win.resolve = MagicMock()
    pm = MagicMock()
    win.resolve.GetProjectManager.return_value = pm
    # Default: the same project comes back from polling
    pm.GetCurrentProject.return_value = win.project

    win._disconnected = False
    win.refine_worker = None
    win.detections = []
    win.config = {"buffer_seconds": 0.3, "remove_words": [], "add_words": []}

    # Qt widget mocks — all calls are silently accepted
    win.status_label = MagicMock()
    win.track_combo = MagicMock()
    win.detection_label = MagicMock()
    win.scan_btn = MagicMock()
    win.add_btn = MagicMock()
    win.refine_btn = MagicMock()

    # Heatmap widget mock — absorbs clear(), set_detections(), etc.
    win.heatmap = MagicMock()

    # statusBar() returns a mock with showMessage
    _status_bar = MagicMock()
    win.statusBar = MagicMock(return_value=_status_bar)

    return win


# ---------------------------------------------------------------------------
# Tests: _check_timeline — disconnection path
# ---------------------------------------------------------------------------

class TestCheckTimelineDisconnect:
    """_check_timeline when GetCurrentProject() returns None."""

    def test_calls_on_disconnected_when_project_is_none(self):
        """_on_disconnected should be called when GetCurrentProject returns None."""
        win = _make_window()
        win.resolve.GetProjectManager().GetCurrentProject.return_value = None

        with patch.object(win, "_on_disconnected") as mock_disc:
            win._check_timeline()
            mock_disc.assert_called_once()

    def test_disconnected_flag_set_true_when_project_none(self):
        """After _check_timeline with no project, _disconnected must be True."""
        win = _make_window()
        win.resolve.GetProjectManager().GetCurrentProject.return_value = None

        win._check_timeline()

        assert win._disconnected is True

    def test_buttons_disabled_when_project_none(self):
        """scan_btn, add_btn, and refine_btn must be disabled on disconnect."""
        win = _make_window()
        win.resolve.GetProjectManager().GetCurrentProject.return_value = None

        win._check_timeline()

        win.scan_btn.setEnabled.assert_called_with(False)
        win.add_btn.setEnabled.assert_called_with(False)
        win.refine_btn.setEnabled.assert_called_with(False)

    def test_no_double_disconnect_call(self):
        """_on_disconnected is NOT called again if already _disconnected."""
        win = _make_window()
        win._disconnected = True  # already disconnected
        win.resolve.GetProjectManager().GetCurrentProject.return_value = None

        with patch.object(win, "_on_disconnected") as mock_disc:
            win._check_timeline()
            mock_disc.assert_not_called()


# ---------------------------------------------------------------------------
# Tests: _check_timeline — reconnect / project-change path
# ---------------------------------------------------------------------------

class TestCheckTimelineReconnect:
    """_check_timeline when previously disconnected and project returns."""

    def test_on_project_changed_called_after_reconnect(self):
        """_on_project_changed should be called when reconnecting from _disconnected."""
        win = _make_window()
        win._disconnected = True

        new_project = MagicMock()
        new_project.GetName.return_value = "My Project"
        new_project.GetCurrentTimeline.return_value = MagicMock()
        win.resolve.GetProjectManager().GetCurrentProject.return_value = new_project

        with patch.object(win, "_on_project_changed") as mock_change:
            win._check_timeline()
            mock_change.assert_called_once_with(new_project)

    def test_disconnected_cleared_after_reconnect(self):
        """_disconnected must be False after _on_project_changed is called."""
        win = _make_window()
        win._disconnected = True

        new_project = MagicMock()
        new_project.GetName.return_value = "My Project"
        win.resolve.GetProjectManager().GetCurrentProject.return_value = new_project

        with patch.object(win, "_on_project_changed") as mock_opc:
            win._check_timeline()
        # Now call the real method to verify the side effect
        with patch.object(win, "_on_timeline_changed"):
            win._on_project_changed(new_project)

        assert win._disconnected is False

    def test_project_updated_after_reconnect(self):
        """self.project must be updated to the new project object on reconnect."""
        win = _make_window()
        win._disconnected = True

        new_project = MagicMock()
        new_project.GetName.return_value = "Reopened Project"
        win.resolve.GetProjectManager().GetCurrentProject.return_value = new_project

        with patch.object(win, "_on_project_changed") as mock_opc:
            win._check_timeline()
        with patch.object(win, "_on_timeline_changed"):
            win._on_project_changed(new_project)

        assert win.project is new_project


# ---------------------------------------------------------------------------
# Tests: _check_timeline — project name change path
# ---------------------------------------------------------------------------

class TestCheckTimelineProjectSwitch:
    """_check_timeline when project name differs from the stored name."""

    def test_on_project_changed_called_on_name_change(self):
        """_on_project_changed should be called when the project name differs."""
        win = _make_window(project_name="Old Project")

        switched_project = MagicMock()
        switched_project.GetName.return_value = "New Project"
        switched_project.GetCurrentTimeline.return_value = MagicMock()
        win.resolve.GetProjectManager().GetCurrentProject.return_value = switched_project

        with patch.object(win, "_on_project_changed") as mock_change:
            win._check_timeline()
            mock_change.assert_called_once_with(switched_project)

    def test_project_updated_on_name_change(self):
        """self.project should point to the switched project after the call."""
        win = _make_window(project_name="Old Project")

        switched_project = MagicMock()
        switched_project.GetName.return_value = "New Project"
        switched_project.GetCurrentTimeline.return_value = MagicMock()
        win.resolve.GetProjectManager().GetCurrentProject.return_value = switched_project

        win._check_timeline()

        assert win.project is switched_project


# ---------------------------------------------------------------------------
# Tests: _check_timeline — same project, live reference update
# ---------------------------------------------------------------------------

class TestCheckTimelineSameProject:
    """_check_timeline when project name matches — self.project refreshed."""

    @patch("app.gui.resolve_api")
    def test_project_reference_updated_on_same_name(self, mock_api):
        """self.project must be updated to the fresh reference even when name is unchanged."""
        mock_api.get_subtitle_tracks.return_value = []
        mock_api.get_pending_markers.return_value = []

        win = _make_window(project_name="My Project")
        old_project_obj = win.project

        fresh_project = MagicMock()
        fresh_project.GetName.return_value = "My Project"
        # Return the same timeline name so no timeline-change branch fires
        same_tl = MagicMock()
        same_tl.GetName.return_value = "Main Timeline"
        fresh_project.GetCurrentTimeline.return_value = same_tl

        win.resolve.GetProjectManager().GetCurrentProject.return_value = fresh_project

        win._check_timeline()

        assert win.project is fresh_project
        assert win.project is not old_project_obj

    @patch("app.gui.resolve_api")
    def test_no_project_changed_called_on_same_name(self, mock_api):
        """_on_project_changed must NOT be called when the project name matches."""
        mock_api.get_subtitle_tracks.return_value = []
        mock_api.get_pending_markers.return_value = []

        win = _make_window(project_name="My Project")

        fresh_project = MagicMock()
        fresh_project.GetName.return_value = "My Project"
        same_tl = MagicMock()
        same_tl.GetName.return_value = "Main Timeline"
        fresh_project.GetCurrentTimeline.return_value = same_tl
        win.resolve.GetProjectManager().GetCurrentProject.return_value = fresh_project

        with patch.object(win, "_on_project_changed") as mock_change:
            win._check_timeline()
            mock_change.assert_not_called()


# ---------------------------------------------------------------------------
# Tests: _on_disconnected
# ---------------------------------------------------------------------------

class TestOnDisconnected:
    """Unit tests for _on_disconnected in isolation."""

    def test_sets_disconnected_flag(self):
        """_disconnected must be True after _on_disconnected."""
        win = _make_window()
        assert win._disconnected is False
        win._on_disconnected()
        assert win._disconnected is True

    def test_disables_scan_button(self):
        """scan_btn must be disabled."""
        win = _make_window()
        win._on_disconnected()
        win.scan_btn.setEnabled.assert_called_with(False)

    def test_disables_add_button(self):
        """add_btn must be disabled."""
        win = _make_window()
        win._on_disconnected()
        win.add_btn.setEnabled.assert_called_with(False)

    def test_disables_refine_button(self):
        """refine_btn must be disabled."""
        win = _make_window()
        win._on_disconnected()
        win.refine_btn.setEnabled.assert_called_with(False)

    def test_clears_detections(self):
        """detections list must be cleared."""
        win = _make_window()
        win.detections = [{"word": "damn"}]
        win._on_disconnected()
        assert win.detections == []

    def test_updates_status_label(self):
        """status_label.setText should be called with a message about no project."""
        win = _make_window()
        win._on_disconnected()
        win.status_label.setText.assert_called()
        text_arg = win.status_label.setText.call_args[0][0]
        assert "No project" in text_arg or "no project" in text_arg.lower()


# ---------------------------------------------------------------------------
# Tests: _on_project_changed
# ---------------------------------------------------------------------------

class TestOnProjectChanged:
    """Unit tests for _on_project_changed in isolation."""

    def test_clears_disconnected_flag(self):
        """_disconnected must be False after _on_project_changed."""
        win = _make_window()
        win._disconnected = True

        new_proj = MagicMock()
        new_proj.GetName.return_value = "Fresh Project"
        new_tl = MagicMock()
        new_tl.GetName.return_value = "Timeline A"
        new_proj.GetCurrentTimeline.return_value = new_tl

        with patch.object(win, "_on_timeline_changed"):
            win._on_project_changed(new_proj)

        assert win._disconnected is False

    def test_updates_self_project(self):
        """self.project must point to new_project after the call."""
        win = _make_window()
        old = win.project

        new_proj = MagicMock()
        new_proj.GetName.return_value = "Fresh Project"
        new_tl = MagicMock()
        new_tl.GetName.return_value = "Timeline A"
        new_proj.GetCurrentTimeline.return_value = new_tl

        with patch.object(win, "_on_timeline_changed"):
            win._on_project_changed(new_proj)

        assert win.project is new_proj
        assert win.project is not old

    def test_calls_on_timeline_changed_when_timeline_exists(self):
        """_on_timeline_changed must be called when the new project has a timeline."""
        win = _make_window()

        new_proj = MagicMock()
        new_proj.GetName.return_value = "Fresh Project"
        new_tl = MagicMock()
        new_tl.GetName.return_value = "Timeline A"
        new_proj.GetCurrentTimeline.return_value = new_tl

        with patch.object(win, "_on_timeline_changed") as mock_tl_changed:
            win._on_project_changed(new_proj)
            mock_tl_changed.assert_called_once_with(new_tl)

    def test_no_timeline_changed_when_project_has_no_timeline(self):
        """_on_timeline_changed must NOT be called when new project has no timeline."""
        win = _make_window()

        new_proj = MagicMock()
        new_proj.GetName.return_value = "Empty Project"
        new_proj.GetCurrentTimeline.return_value = None

        with patch.object(win, "_on_timeline_changed") as mock_tl_changed:
            win._on_project_changed(new_proj)
            mock_tl_changed.assert_not_called()

    def test_buttons_disabled_when_new_project_has_no_timeline(self):
        """When new project has no timeline, action buttons must be disabled."""
        win = _make_window()

        new_proj = MagicMock()
        new_proj.GetName.return_value = "Empty Project"
        new_proj.GetCurrentTimeline.return_value = None

        win._on_project_changed(new_proj)

        win.scan_btn.setEnabled.assert_called_with(False)
        win.add_btn.setEnabled.assert_called_with(False)
        win.refine_btn.setEnabled.assert_called_with(False)

    def test_timeline_set_to_none_when_project_has_no_timeline(self):
        """self.timeline must be None when the new project has no open timeline."""
        win = _make_window()

        new_proj = MagicMock()
        new_proj.GetName.return_value = "Empty Project"
        new_proj.GetCurrentTimeline.return_value = None

        win._on_project_changed(new_proj)

        assert win.timeline is None


# ---------------------------------------------------------------------------
# Tests: _is_placeholder_project
# ---------------------------------------------------------------------------

class TestIsPlaceholderProject:
    """Unit tests for the _is_placeholder_project helper."""

    def test_untitled_project_with_zero_timelines_is_placeholder(self):
        proj = MagicMock()
        proj.GetName.return_value = "Untitled Project"
        proj.GetTimelineCount.return_value = 0
        assert _is_placeholder_project(proj) is True

    def test_untitled_project_with_timelines_is_not_placeholder(self):
        proj = MagicMock()
        proj.GetName.return_value = "Untitled Project"
        proj.GetTimelineCount.return_value = 1
        assert _is_placeholder_project(proj) is False

    def test_named_project_with_zero_timelines_is_not_placeholder(self):
        proj = MagicMock()
        proj.GetName.return_value = "My Project"
        proj.GetTimelineCount.return_value = 0
        assert _is_placeholder_project(proj) is False

    def test_exception_in_get_name_returns_false(self):
        proj = MagicMock()
        proj.GetName.side_effect = Exception("IPC error")
        assert _is_placeholder_project(proj) is False


# ---------------------------------------------------------------------------
# Tests: _check_timeline — placeholder project (Resolve version compat.)
# ---------------------------------------------------------------------------

class TestCheckTimelinePlaceholderProject:
    """_check_timeline when GetCurrentProject() returns an 'Untitled Project' proxy."""

    def _make_placeholder(self):
        proj = MagicMock()
        proj.GetName.return_value = "Untitled Project"
        proj.GetTimelineCount.return_value = 0
        return proj

    def test_calls_on_disconnected_for_placeholder(self):
        win = _make_window()
        win.resolve.GetProjectManager().GetCurrentProject.return_value = self._make_placeholder()

        with patch.object(win, "_on_disconnected") as mock_disc:
            win._check_timeline()
            mock_disc.assert_called_once()

    def test_disconnected_flag_set_for_placeholder(self):
        win = _make_window()
        win.resolve.GetProjectManager().GetCurrentProject.return_value = self._make_placeholder()

        win._check_timeline()

        assert win._disconnected is True

    def test_no_double_disconnect_for_placeholder(self):
        win = _make_window()
        win._disconnected = True
        win.resolve.GetProjectManager().GetCurrentProject.return_value = self._make_placeholder()

        with patch.object(win, "_on_disconnected") as mock_disc:
            win._check_timeline()
            mock_disc.assert_not_called()

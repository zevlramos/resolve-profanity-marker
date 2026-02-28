"""Interactive timeline heatmap widget for visualizing profanity marker positions."""

import json
from collections import Counter

from PySide6.QtCore import Qt, QRect, QSize
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget, QSizePolicy, QToolTip


_COLOR_MAP = {
    "Red":    QColor(210, 55,  55),
    "Green":  QColor(65,  185, 75),
    "Yellow": QColor(215, 185, 50),
}
_TRACK_COLOR  = QColor(55,  55,  55)
_BORDER_COLOR = QColor(85,  85,  85)
_BAR_HEIGHT   = 28   # px: the dark horizontal track
_STATS_HEIGHT = 18   # px: one-line text above the bar
_TOTAL_HEIGHT = _STATS_HEIGHT + 4 + _BAR_HEIGHT + 4   # 54px, fits in 70px budget
_TICK_WIDTH   = 3    # px
_TICK_MARGIN  = 3    # px above/below bar edges where ticks extend


class HeatmapWidget(QWidget):
    """
    Compact interactive heatmap showing profanity positions across the timeline.

    Usage:
        widget.set_detections(detections, start, end, fps)  # after scan
        widget.set_markers(markers, start, end, fps)        # after add/refine
        widget.clear()                                      # on timeline change
        widget.set_seek_callback(fn)                        # fn(frame: int)
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(_TOTAL_HEIGHT)
        self.setMaximumHeight(_TOTAL_HEIGHT)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMouseTracking(True)

        self._ticks = []            # [{"frame": int, "color": str, "label": str}]
        self._timeline_start = 0
        self._timeline_end = 1      # avoid div-by-zero
        self._fps = 24.0
        self._stats_text = ""
        self._seek_callback = None

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_seek_callback(self, callback):
        """Register callable(frame: int) invoked when user clicks the heatmap."""
        self._seek_callback = callback

    def set_detections(self, detections, timeline_start, timeline_end, fps):
        """
        Load in-memory scan results as Red preview ticks (before markers placed).

        detections: list of {"word": str, "frame": int, ...}
        """
        self._timeline_start = timeline_start
        self._timeline_end = max(timeline_end, timeline_start + 1)
        self._fps = fps
        self._ticks = [
            {"frame": d["frame"], "color": "Red", "label": d.get("word", "?")}
            for d in detections
        ]
        self._stats_text = self._compute_stats()
        self.update()

    def set_markers(self, markers, timeline_start, timeline_end, fps):
        """
        Load live Resolve markers from resolve_api.get_markers() return value.

        markers: {frame: {"color": str, "name": str, "customData": str, ...}}
        """
        self._timeline_start = timeline_start
        self._timeline_end = max(timeline_end, timeline_start + 1)
        self._fps = fps
        self._ticks = []
        for frame, marker in markers.items():
            color = marker.get("color", "Red")
            label = marker.get("name", "?")
            cd_str = marker.get("customData", "")
            if cd_str:
                try:
                    cd = json.loads(cd_str)
                    words = cd.get("words", [])
                    if words:
                        label = ", ".join(words)
                except (json.JSONDecodeError, TypeError):
                    pass
            self._ticks.append({"frame": frame, "color": color, "label": label})
        self._stats_text = self._compute_stats()
        self.update()

    def clear(self):
        """Remove all ticks and reset the widget."""
        self._ticks = []
        self._stats_text = ""
        self._timeline_start = 0
        self._timeline_end = 1
        self.update()

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _compute_stats(self):
        """Return one-line summary string from current ticks."""
        if not self._ticks:
            return ""
        total = len(self._ticks)
        word_list = []
        for tick in self._ticks:
            for w in tick["label"].split(", "):
                w = w.strip()
                if w and w != "?":
                    word_list.append(w.lower())
        counts = Counter(word_list)
        unique = len(counts)
        top_parts = [f"{w}\u00d7{n}" for w, n in counts.most_common(3)]
        suffix = "y" if total == 1 else "ies"
        parts = [f"{total} profanit{suffix}", f"{unique} unique"]
        if top_parts:
            parts.append("top: " + ", ".join(top_parts))
        return " \u00b7 ".join(parts)

    def _frame_to_x(self, frame):
        """Convert absolute frame number to pixel x within the widget."""
        duration = self._timeline_end - self._timeline_start
        if duration <= 0:
            return 0
        ratio = (frame - self._timeline_start) / duration
        ratio = max(0.0, min(1.0, ratio))
        return int(ratio * (self.width() - 1))

    def _x_to_frame(self, x):
        """Convert pixel x to absolute frame number."""
        w = self.width()
        if w <= 0:
            return self._timeline_start
        ratio = max(0.0, min(1.0, x / w))
        duration = self._timeline_end - self._timeline_start
        return self._timeline_start + int(ratio * duration)

    def _tick_at_x(self, x, tolerance=5):
        """Return the tick nearest to pixel x within tolerance pixels, or None."""
        best = None
        best_dist = tolerance + 1
        for tick in self._ticks:
            tx = self._frame_to_x(tick["frame"])
            dist = abs(tx - int(x))
            if dist < best_dist:
                best_dist = dist
                best = tick
        return best

    # ------------------------------------------------------------------
    # Qt event overrides
    # ------------------------------------------------------------------

    def sizeHint(self):
        return QSize(400, _TOTAL_HEIGHT)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, False)
        w = self.width()

        # Stats text row
        stats_rect = QRect(2, 0, w - 4, _STATS_HEIGHT)
        painter.fillRect(stats_rect, self.palette().window().color())
        if self._stats_text:
            painter.setPen(self.palette().text().color())
            font = painter.font()
            font.setPointSize(max(7, font.pointSize() - 2))
            painter.setFont(font)
            painter.drawText(stats_rect, Qt.AlignLeft | Qt.AlignVCenter, self._stats_text)

        # Track bar
        bar_y = _STATS_HEIGHT + 4
        bar_rect = QRect(0, bar_y, w, _BAR_HEIGHT)
        painter.fillRect(bar_rect, _TRACK_COLOR)
        painter.setPen(QPen(_BORDER_COLOR, 1))
        painter.drawRect(bar_rect.adjusted(0, 0, -1, -1))

        # Ticks
        tick_top = bar_y - _TICK_MARGIN
        tick_bot = bar_y + _BAR_HEIGHT + _TICK_MARGIN - 1

        for tick in self._ticks:
            x = self._frame_to_x(tick["frame"])
            color = _COLOR_MAP.get(tick["color"], _COLOR_MAP["Red"])
            painter.setPen(QPen(color, _TICK_WIDTH))
            painter.drawLine(x, tick_top, x, tick_bot)

        painter.end()

    def mouseMoveEvent(self, event):
        if not self._ticks:
            QToolTip.hideText()
            return
        pos = event.position() if hasattr(event, "position") else event.posF()
        x = int(pos.x())
        tick = self._tick_at_x(x, tolerance=6)
        if tick:
            from app import resolve_api
            tc = resolve_api.frames_to_timecode(tick["frame"], self._fps)
            gpos = event.globalPosition().toPoint() if hasattr(event, "globalPosition") else event.globalPos()
            QToolTip.showText(gpos, f"{tick['label']}  [{tc}]", self)
        else:
            QToolTip.hideText()

    def mousePressEvent(self, event):
        if event.button() != Qt.LeftButton:
            return
        pos = event.position() if hasattr(event, "position") else event.posF()
        frame = self._x_to_frame(int(pos.x()))
        if self._seek_callback:
            self._seek_callback(frame)

    def leaveEvent(self, event):
        QToolTip.hideText()

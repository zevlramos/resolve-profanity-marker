"""PySide6 GUI for Profanity Marker app."""

import json
import logging
import os
import tempfile

from PySide6.QtCore import Qt, QThread, QTimer, Signal
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QLabel, QPushButton, QComboBox, QProgressBar,
    QDialog, QDoubleSpinBox, QLineEdit, QFormLayout,
    QDialogButtonBox, QMessageBox, QStatusBar
)

from app import resolve_api, detection, audio, vosk_refiner
from app.heatmap import HeatmapWidget

logger = logging.getLogger(__name__)


class RefineWorker(QThread):
    """Background thread for audio refinement."""
    progress = Signal(int, int)  # current, total
    finished = Signal(int, int)  # refined, not_found
    error = Signal(str)

    def __init__(self, timeline, fps, timeline_start, pending_markers):
        super().__init__()
        self.timeline = timeline
        self.fps = fps
        self.timeline_start = timeline_start
        self.pending_markers = pending_markers

    def run(self):
        refined = 0
        not_found = 0
        total = len(self.pending_markers)

        for idx, (frame, marker, custom_data) in enumerate(self.pending_markers):
            self.progress.emit(idx + 1, total)

            words_to_find = custom_data.get("words", [])
            subtitle_range = custom_data.get("subtitle_range", {})
            start_sec = subtitle_range.get("start_seconds", 0)
            end_sec = subtitle_range.get("end_seconds", start_sec + 5)

            # Find the timeline item at this frame
            item = resolve_api.find_timeline_item_at_frame(self.timeline, frame)
            if item is None:
                logger.warning("No timeline item at frame %d", frame)
                not_found += len(words_to_find)
                continue

            # Get source file info
            source_info = resolve_api.get_source_info(item, frame, self.fps)
            if source_info is None:
                logger.warning("Could not get source info for frame %d", frame)
                not_found += len(words_to_find)
                continue

            # Extract audio segment
            wav_path = None
            try:
                padding = 0.5
                extract_start = max(0, start_sec - padding)
                extract_end = end_sec + padding

                # Calculate source-relative times
                clip_start = item.GetStart()
                left_offset = item.GetLeftOffset()
                clip_offset_sec = (left_offset - (clip_start - self.timeline_start)) / self.fps

                source_start = extract_start + clip_offset_sec
                source_end = extract_end + clip_offset_sec

                logger.debug("Refine frame=%d: subtitle_range=[%.2fs, %.2fs] "
                             "clip_start=%d left_offset=%d timeline_start=%d "
                             "clip_offset_sec=%.3f source=[%.2fs, %.2fs]",
                             frame, start_sec, end_sec,
                             clip_start, left_offset, self.timeline_start,
                             clip_offset_sec, source_start, source_end)

                wav_path = audio.extract_segment(
                    source_info["file_path"],
                    max(0, source_start),
                    source_end
                )

                # Transcribe
                transcript = vosk_refiner.transcribe(wav_path)
                logger.debug("VOSK transcript: %s", transcript)

                # Delete original red marker
                resolve_api.delete_marker(self.timeline, frame)

                # Find and place refined markers
                for word in words_to_find:
                    timing = vosk_refiner.find_word(transcript, word)
                    logger.debug("find_word(%r) -> %s", word, timing)

                    if timing:
                        # Convert back to timeline frames
                        # VOSK timing is relative to the extracted WAV, which
                        # starts at extract_start in timeline seconds
                        word_timeline_sec = extract_start + timing["start"]
                        new_frame = int(word_timeline_sec * self.fps) + self.timeline_start
                        duration = max(1, int((timing["end"] - timing["start"]) * self.fps))

                        logger.debug("Placing green marker: word_timeline_sec=%.3f "
                                     "new_frame=%d duration=%d fps=%.2f",
                                     word_timeline_sec, new_frame, duration, self.fps)

                        new_custom = json.dumps({
                            "words": [word],
                            "status": "refined",
                            "confidence": timing["confidence"],
                            "original_frame": frame
                        })

                        result = resolve_api.add_marker(
                            self.timeline, new_frame, "Green", word,
                            f"Refined (conf: {timing['confidence']:.0%})",
                            duration, new_custom
                        )
                        logger.debug("add_marker returned: %s", result)
                        refined += 1
                    else:
                        new_custom = json.dumps({
                            "words": [word],
                            "status": "not_found",
                            "original_frame": frame
                        })
                        resolve_api.add_marker(
                            self.timeline, frame, "Yellow",
                            f"{word} (NOT FOUND)",
                            "Word not detected in audio",
                            1, new_custom
                        )
                        not_found += 1

            except Exception as e:
                logger.error("Error refining frame %d: %s", frame, e)
                self.error.emit(f"Error at frame {frame}: {e}")
                not_found += len(words_to_find)
            finally:
                if wav_path and os.path.exists(wav_path):
                    try:
                        os.remove(wav_path)
                    except OSError:
                        pass

        self.finished.emit(refined, not_found)


class ModelLoaderWorker(QThread):
    """Background thread for loading the VOSK model."""
    finished = Signal(bool)  # True = loaded successfully

    def __init__(self, model_path):
        super().__init__()
        self.model_path = model_path

    def run(self):
        if self.model_path:
            success = vosk_refiner.load_model(self.model_path)
        else:
            success = False
        self.finished.emit(success)


class SettingsDialog(QDialog):
    """Settings dialog for profanity detection config."""

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Settings")
        self.setMinimumWidth(400)

        layout = QFormLayout(self)

        self.buffer_spin = QDoubleSpinBox()
        self.buffer_spin.setRange(0.0, 2.0)
        self.buffer_spin.setSingleStep(0.1)
        self.buffer_spin.setDecimals(1)
        self.buffer_spin.setValue(config.get("buffer_seconds", 0.3))
        layout.addRow("Buffer (seconds):", self.buffer_spin)

        self.remove_edit = QLineEdit(", ".join(config.get("remove_words", [])))
        self.remove_edit.setPlaceholderText("comma-separated words to ignore")
        layout.addRow("Remove words:", self.remove_edit)

        self.add_edit = QLineEdit(", ".join(config.get("add_words", [])))
        self.add_edit.setPlaceholderText("comma-separated words to add")
        layout.addRow("Add words:", self.add_edit)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)

    def get_config(self):
        """Return updated config dict."""
        return {
            "buffer_seconds": self.buffer_spin.value(),
            "remove_words": [w.strip() for w in self.remove_edit.text().split(",") if w.strip()],
            "add_words": [w.strip() for w in self.add_edit.text().split(",") if w.strip()]
        }


def _is_placeholder_project(project):
    """Return True if project is the ghost 'Untitled Project' Resolve returns when
    at the Project Manager (no project actually open).  Some Resolve versions return
    None in this state; others return a proxy named 'Untitled Project' with no timelines.
    """
    try:
        return project.GetName() == "Untitled Project" and project.GetTimelineCount() == 0
    except Exception:
        return False


class MainWindow(QMainWindow):
    """Main application window."""

    def __init__(self, resolve, project, config, config_save_fn, model_path=None):
        super().__init__()
        self.resolve = resolve
        self.project = project
        self._disconnected = False
        self.timeline = project.GetCurrentTimeline()
        self.config = config
        self.config_save_fn = config_save_fn
        self.refine_worker = None

        self.setWindowTitle("Profanity Marker")
        self.setMinimumSize(500, 300)

        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)

        # Connection status
        timeline_name = self.timeline.GetName() if self.timeline else "Not connected"
        self.status_label = QLabel(f"Connected: {timeline_name}")
        self.status_label.setStyleSheet("font-weight: bold;")
        layout.addWidget(self.status_label)

        # Track selection
        track_row = QHBoxLayout()
        track_row.addWidget(QLabel("Subtitle Track:"))
        self.track_combo = QComboBox()
        track_row.addWidget(self.track_combo, 1)
        self.scan_btn = QPushButton("Scan")
        self.scan_btn.clicked.connect(self.on_scan)
        track_row.addWidget(self.scan_btn)
        layout.addLayout(track_row)

        # Detection count
        self.detection_label = QLabel("")
        layout.addWidget(self.detection_label)

        # Heatmap navigator
        self.heatmap = HeatmapWidget()
        self.heatmap.set_seek_callback(self._on_heatmap_seek)
        layout.addWidget(self.heatmap)

        # Action buttons
        btn_row = QHBoxLayout()
        self.add_btn = QPushButton("Add Markers")
        self.add_btn.setEnabled(False)
        self.add_btn.clicked.connect(self.on_add_markers)
        btn_row.addWidget(self.add_btn)

        self.refine_btn = QPushButton("Refine with Audio")
        self.refine_btn.setEnabled(False)
        self.refine_btn.clicked.connect(self.on_refine)
        btn_row.addWidget(self.refine_btn)

        self.settings_btn = QPushButton("Settings")
        self.settings_btn.clicked.connect(self.on_settings)
        btn_row.addWidget(self.settings_btn)
        layout.addLayout(btn_row)

        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)

        # VOSK status
        self.vosk_label = QLabel()
        self.vosk_label.setStyleSheet("color: gray;")
        layout.addWidget(self.vosk_label)

        layout.addStretch()

        # Status bar
        self.setStatusBar(QStatusBar())

        # Populate tracks
        self._load_tracks()
        self._update_refine_button()

        # Initialize detector
        detection.initialize(self.config)
        self.detections = []

        # Poll for timeline changes
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._check_timeline)
        self._poll_timer.start(1500)

        # Start background model loading
        self._model_loader = None
        if model_path:
            self.refine_btn.setText("Loading VOSK model...")
            self._model_loader = ModelLoaderWorker(model_path)
            self._model_loader.finished.connect(self._on_model_loaded)
            self._model_loader.start()
        else:
            self.vosk_label.setText("VOSK model not available")

    def _load_tracks(self):
        self.track_combo.clear()
        self.tracks = resolve_api.get_subtitle_tracks(self.timeline)
        for idx, name in self.tracks:
            self.track_combo.addItem(name, idx)

    def _update_refine_button(self):
        pending = resolve_api.get_pending_markers(self.timeline)
        has_pending = len(pending) > 0
        self.refine_btn.setEnabled(has_pending and vosk_refiner.is_loaded())

    def _check_timeline(self):
        """Poll Resolve for project and timeline changes."""
        if self.refine_worker and self.refine_worker.isRunning():
            return
        try:
            current_project = self.resolve.GetProjectManager().GetCurrentProject()

            if current_project is None or _is_placeholder_project(current_project):
                if not self._disconnected:
                    self._on_disconnected()
                return

            if self._disconnected:
                self._on_project_changed(current_project)
                return

            # Check for project switch
            if current_project.GetName() != self.project.GetName():
                self._on_project_changed(current_project)
                return

            # Same project — refresh self.project to live reference
            self.project = current_project

            # Check for timeline switch
            new_tl = current_project.GetCurrentTimeline()
            if new_tl is None:
                return
            if self.timeline is None or new_tl.GetName() != self.timeline.GetName():
                self._on_timeline_changed(new_tl)
        except Exception:
            pass

    def _on_disconnected(self):
        """Handle project closed / no project open."""
        self._disconnected = True
        self.status_label.setText("No project open")
        self.track_combo.clear()
        self.detections = []
        self.detection_label.setText("")
        self.scan_btn.setEnabled(False)
        self.add_btn.setEnabled(False)
        self.refine_btn.setEnabled(False)
        self.heatmap.clear()
        self.statusBar().showMessage("Disconnected: no project open in Resolve")
        logger.info("Disconnected: no project open")

    def _on_project_changed(self, new_project):
        """Handle project switch or reconnect after close/reopen."""
        self._disconnected = False
        self.project = new_project
        new_tl = new_project.GetCurrentTimeline()
        if new_tl is not None:
            self.timeline = new_tl
            self._on_timeline_changed(new_tl)
        else:
            self.timeline = None
            self.track_combo.clear()
            self.detections = []
            self.detection_label.setText("")
            self.scan_btn.setEnabled(False)
            self.add_btn.setEnabled(False)
            self.refine_btn.setEnabled(False)
        name = new_project.GetName()
        self.status_label.setText(f"Connected: {self.timeline.GetName() if self.timeline else name}")
        self.statusBar().showMessage(f"Project changed: {name}")
        logger.info("Project changed: %s", name)

    def _on_timeline_changed(self, new_timeline):
        """Handle timeline switch in Resolve."""
        self.scan_btn.setEnabled(True)
        self.timeline = new_timeline
        name = new_timeline.GetName()
        self.status_label.setText(f"Connected: {name}")
        self._load_tracks()
        self.detections = []
        self.detection_label.setText("")
        self.add_btn.setEnabled(False)
        self._update_refine_button()
        self.heatmap.clear()
        self.statusBar().showMessage(f"Timeline changed: {name}")
        logger.info("Timeline changed: %s", name)

    def _on_heatmap_seek(self, frame):
        """Called by HeatmapWidget on click — seeks Resolve's playhead."""
        if self.timeline is None or self._disconnected:
            return
        fps = resolve_api.get_timeline_fps(self.timeline)
        success = resolve_api.seek_to_frame(self.timeline, frame, fps)
        if success:
            tc = resolve_api.frames_to_timecode(frame, fps)
            self.statusBar().showMessage(f"Seeked to {tc}")
        else:
            self.statusBar().showMessage("Seek failed — ensure Resolve is focused")

    def _refresh_heatmap_from_markers(self):
        """Pull live markers from Resolve and repaint the heatmap."""
        if self.timeline is None:
            return
        markers = resolve_api.get_markers(self.timeline)
        start = resolve_api.get_timeline_start(self.timeline)
        end = resolve_api.get_timeline_end(self.timeline)
        fps = resolve_api.get_timeline_fps(self.timeline)
        self.heatmap.set_markers(markers, start, end, fps)

    def _show_scan_preview(self):
        """Show pre-marker scan results as Red preview ticks on the heatmap."""
        if self.timeline is None:
            return
        start = resolve_api.get_timeline_start(self.timeline)
        end = resolve_api.get_timeline_end(self.timeline)
        fps = resolve_api.get_timeline_fps(self.timeline)
        self.heatmap.set_detections(self.detections, start, end, fps)

    def _on_model_loaded(self, success):
        """Called when background model loading completes."""
        self.refine_btn.setText("Refine with Audio")
        if success:
            self.vosk_label.setText("")
            logger.info("VOSK model loaded successfully")
        else:
            self.vosk_label.setText("VOSK model not available")
            logger.warning("VOSK model failed to load")
        self._update_refine_button()

    def on_scan(self):
        if not self.tracks:
            self.statusBar().showMessage("No subtitle tracks found.")
            return

        track_idx = self.track_combo.currentData()
        subtitles = resolve_api.read_subtitles(self.timeline, track_idx)
        self.detections = detection.scan_subtitles(subtitles)

        count = len(self.detections)
        self.detection_label.setText(f"Found {count} profanity instance(s)")
        self.add_btn.setEnabled(count > 0)
        self.statusBar().showMessage(f"Scan complete: {count} detection(s)")
        self._update_refine_button()
        if count > 0:
            self._show_scan_preview()
        else:
            self.heatmap.clear()

    def on_add_markers(self):
        if not self.detections:
            return

        added = resolve_api.add_profanity_markers(
            self.timeline, self.detections, self.config["buffer_seconds"]
        )
        self.statusBar().showMessage(f"Added {added} marker(s)")
        self.add_btn.setEnabled(False)
        self._update_refine_button()
        self._refresh_heatmap_from_markers()

    def on_refine(self):
        pending = resolve_api.get_pending_markers(self.timeline)
        if not pending:
            self.statusBar().showMessage("No pending markers to refine.")
            return

        fps = resolve_api.get_timeline_fps(self.timeline)
        timeline_start = resolve_api.get_timeline_start(self.timeline)

        self.progress_bar.setVisible(True)
        self.progress_bar.setMaximum(len(pending))
        self.progress_bar.setValue(0)
        self.refine_btn.setEnabled(False)
        self.scan_btn.setEnabled(False)
        self.add_btn.setEnabled(False)

        self.refine_worker = RefineWorker(self.timeline, fps, timeline_start, pending)
        self.refine_worker.progress.connect(self._on_refine_progress)
        self.refine_worker.finished.connect(self._on_refine_finished)
        self.refine_worker.error.connect(self._on_refine_error)
        self.refine_worker.start()

    def _on_refine_progress(self, current, total):
        self.progress_bar.setValue(current)
        self.statusBar().showMessage(f"Refining {current}/{total}...")

    def _on_refine_finished(self, refined, not_found):
        self.progress_bar.setVisible(False)
        self.scan_btn.setEnabled(True)
        self._update_refine_button()
        self._refresh_heatmap_from_markers()

        msg = f"Refined: {refined} marker(s), Not found: {not_found}"
        self.statusBar().showMessage(msg)
        QMessageBox.information(self, "Refinement Complete", msg)

    def _on_refine_error(self, message):
        logger.error("Refinement error: %s", message)

    def on_settings(self):
        dlg = SettingsDialog(self.config, self)
        if dlg.exec() == QDialog.Accepted:
            new_config = dlg.get_config()
            self.config.update(new_config)
            self.config_save_fn(self.config)
            detection.initialize(self.config)
            self.statusBar().showMessage("Settings saved.")

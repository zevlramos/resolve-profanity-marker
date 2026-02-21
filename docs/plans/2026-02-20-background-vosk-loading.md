# Background VOSK Model Loading Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Move VOSK model loading off the main thread so the app window appears immediately instead of blocking for ~20 seconds.

**Architecture:** Add `ModelLoaderWorker(QThread)` to `gui.py` (matching the existing `RefineWorker` pattern). `main.py` computes the model path and passes it to `MainWindow`, which starts the worker in `__init__` and updates the VOSK status label via a signal when done.

**Tech Stack:** PySide6 (`QThread`, `Signal`), existing `vosk_refiner.load_model()` / `vosk_refiner.is_loaded()`, pytest with `unittest.mock`.

---

### Task 1: Write failing tests for `ModelLoaderWorker`

**Files:**
- Modify: `profanity-marker-app/tests/test_refine_worker.py`

The existing file already stubs PySide6 at module level and imports from `app.gui`. Add a new test class at the bottom.

**Step 1: Add the test class**

Append to the bottom of `test_refine_worker.py` (after all existing classes):

```python
# ---------------------------------------------------------------------------
# ModelLoaderWorker
# ---------------------------------------------------------------------------

from unittest.mock import patch as _patch  # already imported above as `patch`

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
```

Note: `patch` and `MagicMock` are already imported at the top of the file — do not re-import them. The inner `from app.gui import ModelLoaderWorker` is inside the test methods so it picks up the already-stubbed `sys.modules`.

**Step 2: Run the tests to confirm they fail**

```
profanity-marker-app/venv/Scripts/python -m pytest profanity-marker-app/tests/test_refine_worker.py::TestModelLoaderWorker -v
```

Expected: `ImportError: cannot import name 'ModelLoaderWorker' from 'app.gui'`

**Step 3: Commit the failing tests**

```bash
git add profanity-marker-app/tests/test_refine_worker.py
git commit -m "test: add failing tests for ModelLoaderWorker"
```

---

### Task 2: Add `ModelLoaderWorker` to `gui.py`

**Files:**
- Modify: `profanity-marker-app/app/gui.py`

**Step 1: Add the class after `RefineWorker` (after line 152, before `class SettingsDialog`)**

```python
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
```

**Step 2: Run the tests to confirm they pass**

```
profanity-marker-app/venv/Scripts/python -m pytest profanity-marker-app/tests/test_refine_worker.py::TestModelLoaderWorker -v
```

Expected: all 3 tests PASS.

**Step 3: Run the full test suite to confirm nothing is broken**

```
profanity-marker-app/venv/Scripts/python -m pytest profanity-marker-app/tests/ -v
```

Expected: all tests PASS.

**Step 4: Commit**

```bash
git add profanity-marker-app/app/gui.py
git commit -m "feat: add ModelLoaderWorker QThread for background VOSK loading"
```

---

### Task 3: Update `MainWindow` to accept `model_path` and start the loader

**Files:**
- Modify: `profanity-marker-app/app/gui.py`

**Step 1: Update `MainWindow.__init__` signature**

Change line 197 from:
```python
def __init__(self, project, config, config_save_fn):
```
to:
```python
def __init__(self, project, config, config_save_fn, model_path=None):
```

**Step 2: Replace the static VOSK label with a dynamic one**

Find and replace this block (around lines 255–259):
```python
        # VOSK status
        if not vosk_refiner.is_loaded():
            vosk_label = QLabel("VOSK model not loaded - audio refinement disabled")
            vosk_label.setStyleSheet("color: gray;")
            layout.addWidget(vosk_label)
```

Replace with:
```python
        # VOSK status
        self.vosk_label = QLabel()
        self.vosk_label.setStyleSheet("color: gray;")
        layout.addWidget(self.vosk_label)
```

**Step 3: Add model loader startup at the end of `__init__`** (after `self._poll_timer.start(1500)` and before the closing of `__init__`):

```python
        # Start background model loading
        self._model_loader = None
        if model_path:
            self.vosk_label.setText("Loading VOSK model...")
            self._model_loader = ModelLoaderWorker(model_path)
            self._model_loader.finished.connect(self._on_model_loaded)
            self._model_loader.start()
        else:
            self.vosk_label.setText("VOSK model not available")
```

**Step 4: Add the `_on_model_loaded` slot** (add after `_on_timeline_changed`, before `on_scan`):

```python
    def _on_model_loaded(self, success):
        """Called when background model loading completes."""
        if success:
            self.vosk_label.setText("")
            logger.info("VOSK model loaded successfully")
        else:
            self.vosk_label.setText("VOSK model not loaded - audio refinement disabled")
            logger.warning("VOSK model failed to load")
        self._update_refine_button()
```

**Step 5: Run the full test suite**

```
profanity-marker-app/venv/Scripts/python -m pytest profanity-marker-app/tests/ -v
```

Expected: all tests PASS (the GUI tests don't instantiate `MainWindow`, so no new test required here).

**Step 6: Commit**

```bash
git add profanity-marker-app/app/gui.py
git commit -m "feat: wire ModelLoaderWorker into MainWindow.__init__"
```

---

### Task 4: Update `main.py` to pass `model_path` and remove synchronous loading

**Files:**
- Modify: `profanity-marker-app/app/main.py`

**Step 1: Remove the synchronous model loading block**

Remove lines 48–57:
```python
    # Load VOSK model
    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_path = vosk_refiner.get_model_path(app_dir)
    if model_path:
        if vosk_refiner.load_model(model_path):
            logger.info("VOSK model loaded: %s", model_path)
        else:
            logger.warning("Failed to load VOSK model at %s", model_path)
    else:
        logger.warning("No VOSK model found in models/ directory")
```

**Step 2: Add model path discovery before the `MainWindow` call, and pass it in**

After the Resolve connection block (after line 46), add:
```python
    # Discover VOSK model path (loading happens in background thread inside MainWindow)
    app_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    model_path = vosk_refiner.get_model_path(app_dir)
    if model_path:
        logger.info("VOSK model found: %s", model_path)
    else:
        logger.warning("No VOSK model found in models/ directory")
```

Then update the `MainWindow` instantiation (line 60) from:
```python
    window = MainWindow(project, cfg, config.save)
```
to:
```python
    window = MainWindow(project, cfg, config.save, model_path)
```

**Step 3: Run the full test suite**

```
profanity-marker-app/venv/Scripts/python -m pytest profanity-marker-app/tests/ -v
```

Expected: all tests PASS.

**Step 4: Commit**

```bash
git add profanity-marker-app/app/main.py
git commit -m "feat: move VOSK loading to background thread, window now shows immediately (#14)"
```

---

### Task 5: Close the GitHub issue

**Step 1: Close issue #14**

```bash
gh issue close 14 --repo zevlramos/resolve-profanity-marker --comment "Implemented in background via ModelLoaderWorker QThread. Window now shows immediately; VOSK label updates to 'Ready' or 'Not available' when loading completes."
```

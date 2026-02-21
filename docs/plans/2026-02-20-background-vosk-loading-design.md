# Design: Background VOSK Model Loading

**Date:** 2026-02-20
**Issue:** #14 — Load VOSK model in background thread

## Problem

`vosk_refiner.load_model()` is called synchronously in `main()` before `window.show()`, blocking the UI from appearing for ~20 seconds.

## Solution

Move model loading into a `ModelLoaderWorker(QThread)` in `gui.py`, started from `MainWindow.__init__`. The window shows immediately; the VOSK status label updates when loading completes.

## Changes

### `main.py`
- Remove `load_model()` call and surrounding log statements
- Compute `model_path` (already done via `vosk_refiner.get_model_path()`)
- Pass `model_path` to `MainWindow`

### `gui.py`

**New class `ModelLoaderWorker(QThread)`:**
```python
class ModelLoaderWorker(QThread):
    finished = Signal(bool)  # True = loaded, False = failed/not found

    def __init__(self, model_path):
        super().__init__()
        self.model_path = model_path

    def run(self):
        success = vosk_refiner.load_model(self.model_path) if self.model_path else False
        self.finished.emit(success)
```

**`MainWindow.__init__` changes:**
- Accept `model_path` parameter
- Replace static conditional `vosk_label` with persistent `self.vosk_label`
- Initialize label text to `"Loading VOSK model..."` (if path exists) or `"VOSK model not available"`
- Start `ModelLoaderWorker`, connect `finished` signal to `_on_model_loaded()`

**New slot `_on_model_loaded(success: bool)`:**
- Clears label on success
- Sets `"VOSK model not loaded - audio refinement disabled"` on failure
- Calls `_update_refine_button()`

### `vosk_refiner.py`
No changes — `load_model()` and `is_loaded()` work as-is.

## Testing

Add `ModelLoaderWorker` tests (mock `vosk_refiner.load_model`):
- Emits `True` when model loads successfully
- Emits `False` when `model_path` is `None`
- Emits `False` when `load_model()` returns `False`

## Non-goals

- No progress indicator (VOSK `Model()` exposes no progress API)
- Workers stay in `gui.py` (only two small workers; split when file exceeds ~600 lines)

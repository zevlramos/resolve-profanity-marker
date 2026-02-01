"""VOSK-based audio transcription and word-level timing refinement."""

import json
import os
import struct
import wave

_model = None


def load_model(model_path):
    """Load VOSK model. Returns True if successful."""
    global _model
    try:
        from vosk import Model, SetLogLevel
        SetLogLevel(-1)
        if not os.path.exists(model_path):
            return False
        _model = Model(model_path)
        return True
    except (ImportError, Exception):
        return False


def is_loaded():
    """Return True if a VOSK model is currently loaded."""
    return _model is not None


def get_model_path(app_dir):
    """Find VOSK model in the models/ directory. Returns path or None."""
    models_dir = os.path.join(app_dir, "models")
    if not os.path.exists(models_dir):
        return None
    candidates = [
        "vosk-model-small-en-us-0.15",
        "vosk-model-small-en-us",
        "vosk-model-en-us"
    ]
    for name in candidates:
        path = os.path.join(models_dir, name)
        if os.path.exists(path):
            return path
    # Fall back to any vosk-model directory
    for entry in os.listdir(models_dir):
        full = os.path.join(models_dir, entry)
        if os.path.isdir(full) and entry.startswith("vosk-model"):
            return full
    return None


def transcribe(wav_path):
    """
    Transcribe a WAV file using VOSK.

    Returns list of dicts: [{word, start, end, conf}, ...]
    """
    if _model is None:
        return []

    from vosk import KaldiRecognizer

    wf = wave.open(wav_path, "rb")
    sample_rate = wf.getframerate()
    sample_width = wf.getsampwidth()
    n_channels = wf.getnchannels()
    audio_data = wf.readframes(wf.getnframes())
    wf.close()

    # Convert stereo to mono
    if n_channels == 2:
        if sample_width == 2:
            samples = struct.unpack(f"{len(audio_data) // 2}h", audio_data)
            samples = samples[::2]
            audio_data = struct.pack(f"{len(samples)}h", *samples)
        elif sample_width == 3:
            n_samples = len(audio_data) // 6
            samples = []
            for i in range(n_samples):
                b = audio_data[i * 6:i * 6 + 3]
                val = int.from_bytes(b, byteorder="little", signed=True)
                samples.append(val >> 8)
            audio_data = struct.pack(f"{len(samples)}h", *samples)
            sample_width = 2

    # Convert 24-bit to 16-bit
    if sample_width == 3:
        n_samples = len(audio_data) // 3
        samples = []
        for i in range(n_samples):
            b = audio_data[i * 3:(i + 1) * 3]
            val = int.from_bytes(b, byteorder="little", signed=True)
            samples.append(val >> 8)
        audio_data = struct.pack(f"{len(samples)}h", *samples)

    rec = KaldiRecognizer(_model, sample_rate)
    rec.SetWords(True)

    chunk_size = 8000
    for i in range(0, len(audio_data), chunk_size):
        rec.AcceptWaveform(audio_data[i:i + chunk_size])

    result = json.loads(rec.FinalResult())
    words = []
    if "result" in result:
        for wd in result["result"]:
            words.append({
                "word": wd["word"],
                "start": wd["start"],
                "end": wd["end"],
                "conf": wd.get("conf", 0)
            })
    return words


def find_word(transcript, target):
    """
    Find timing for a specific word in transcript.

    Returns {start, end, confidence} or None.
    """
    target_alpha = "".join(c for c in target.lower().strip() if c.isalnum())

    for wd in transcript:
        word_alpha = "".join(c for c in wd["word"].lower() if c.isalnum())
        if word_alpha == target_alpha:
            return {
                "start": wd["start"],
                "end": wd["end"],
                "confidence": wd["conf"]
            }
    return None

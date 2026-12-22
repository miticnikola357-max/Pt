"""Speech to text with Whisper, running on this computer."""

import os
import threading
from collections.abc import Iterator

# tiny, base, small, medium, large-v3 or turbo: bigger is more accurate but slower.
MODEL_SIZE = os.environ.get("WHISPER_MODEL", "small")

_model = None
_lock = threading.Lock()


def _get_model():
    global _model
    with _lock:
        if _model is None:
            from faster_whisper import WhisperModel

            # The first use downloads the model; later uses read it from disk.
            _model = WhisperModel(MODEL_SIZE, device="auto", compute_type="int8")
        return _model


def transcribe(path: str) -> Iterator[tuple[float, float, str]]:
    """Yield (start second, fraction of the recording done, text) as speech is recognized."""
    segments, info = _get_model().transcribe(path, vad_filter=True)
    for s in segments:
        done = min(s.end / info.duration, 1.0) if info.duration else 1.0
        yield s.start, done, s.text.strip()

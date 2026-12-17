"""Speech recognition service combining audio decoding and Whisper."""

import logging
import threading
from typing import Callable

from app.asr.audio import (
    decode_audio,
    has_speech,
    AudioUnreadable,
)
from app.asr.whisper_engine import (
    WhisperEngine,
    TranscriptionResult,
)

logger = logging.getLogger("isl.asr")


class ASRService:
    def __init__(
        self,
        engine: WhisperEngine | None = None,
        decoder: Callable = decode_audio,
    ) -> None:
        self.engine = engine or WhisperEngine()
        self.decoder = decoder
        self._loading = False
        self._load_error: str | None = None
        self._lock = threading.Lock()

    @property
    def ready(self) -> bool:
        return self.engine.ready

    @property
    def loading(self) -> bool:
        return self._loading

    @property
    def error(self) -> str | None:
        return self._load_error

    def start_loading(self) -> None:
        with self._lock:
            if self._loading or self.engine.ready:
                return

            self._loading = True

        thread = threading.Thread(
            target=self._load_model,
            daemon=True,
            name="whisper-model-loader",
        )
        thread.start()

    def _load_model(self) -> None:
        try:
            self.engine.load()
            self._load_error = None
        except Exception:
            logger.exception("Whisper model loading failed.")
            self._load_error = (
                "Speech recognition model could not be loaded."
            )
        finally:
            with self._lock:
                self._loading = False

    def transcribe(self, audio_bytes: bytes) -> TranscriptionResult:
        if not self.engine.ready:
            raise RuntimeError(
                "Speech recognition is not ready yet."
            )

        decoded = self.decoder(audio_bytes)

        if not has_speech(decoded.samples):
            raise AudioUnreadable(
                "No speech was detected. Please speak clearly and try again."
            )

        return self.engine.transcribe(
            decoded.samples,
            decoded.sample_rate,
        )
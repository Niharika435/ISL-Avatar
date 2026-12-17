"""Local Whisper model loading and transcription."""

import logging
import math
from dataclasses import dataclass
from typing import Callable

from faster_whisper import WhisperModel

from app.core.config import LOW_CONFIDENCE_BELOW, WHISPER_MODEL

logger = logging.getLogger("isl.asr")


class RecognizerNotReady(RuntimeError):
    """Raised when the Whisper model is not ready."""


class NoSpeechRecognized(ValueError):
    """Raised when no usable speech is recognized."""


@dataclass
class TranscriptionResult:
    text: str
    language: str
    confidence: float
    low_confidence: bool


class WhisperEngine:
    def __init__(
        self,
        model_loader: Callable | None = None,
    ) -> None:
        self._model: WhisperModel | None = None
        self._model_loader = model_loader or WhisperModel

    @property
    def ready(self) -> bool:
        return self._model is not None

    def load(self) -> None:
        if self.ready:
            return

        logger.info("Loading Whisper model: %s", WHISPER_MODEL)

        self._model = self._model_loader(
            WHISPER_MODEL,
            device="cpu",
            compute_type="int8",
        )

        logger.info("Whisper model loaded successfully.")

    def transcribe(self, samples, sample_rate: int) -> TranscriptionResult:
        if not self.ready:
            raise RecognizerNotReady(
                "The speech recognition model is not ready."
            )

        if sample_rate != 16000:
            raise ValueError("Audio must have a sample rate of 16000 Hz.")

        segments, info = self._model.transcribe(
            samples,
            language="en",
            beam_size=5,
            vad_filter=True,
        )

        segment_list = list(segments)

        valid_segments = [
            segment
            for segment in segment_list
            if segment.text.strip()
        ]

        if not valid_segments:
            raise NoSpeechRecognized(
                "No speech could be recognized."
            )

        text = " ".join(
            segment.text.strip()
            for segment in valid_segments
        ).strip()

        total_duration = sum(
            max(0.0, segment.end - segment.start)
            for segment in valid_segments
        )

        if total_duration <= 0:
            raise NoSpeechRecognized(
                "No usable speech could be recognized."
            )

        weighted_confidence = sum(
            math.exp(segment.avg_logprob)
            * max(0.0, segment.end - segment.start)
            for segment in valid_segments
        ) / total_duration

        confidence = max(0.0, min(1.0, weighted_confidence))

        return TranscriptionResult(
            text=text,
            language=info.language,
            confidence=confidence,
            low_confidence=confidence < LOW_CONFIDENCE_BELOW,
        )
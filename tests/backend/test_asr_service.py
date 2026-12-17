
from types import SimpleNamespace

import numpy as np
import pytest

from app.asr.audio import AudioUnreadable
from app.asr.service import ASRService
from app.asr.whisper_engine import TranscriptionResult


class FakeEngine:
    def __init__(self):
        self.ready = False
        self.transcribe_calls = []

    def load(self):
        self.ready = True

    def transcribe(self, samples, sample_rate):
        self.transcribe_calls.append((samples, sample_rate))
        return TranscriptionResult(
            text="hello",
            language="en",
            confidence=0.95,
            low_confidence=False,
        )


def make_decoder(samples):
    return lambda _: SimpleNamespace(
        samples=samples,
        sample_rate=16000,
    )


def test_service_rejects_transcription_when_model_not_ready():
    engine = FakeEngine()
    service = ASRService(engine=engine)

    with pytest.raises(RuntimeError, match="not ready"):
        service.transcribe(b"audio")


def test_service_rejects_silent_audio():
    engine = FakeEngine()
    engine.ready = True

    silence = np.zeros(16000, dtype=np.float32)

    service = ASRService(
        engine=engine,
        decoder=make_decoder(silence),
    )

    with pytest.raises(AudioUnreadable, match="No speech"):
        service.transcribe(b"audio")

    assert engine.transcribe_calls == []


def test_service_passes_valid_audio_to_engine():
    engine = FakeEngine()
    engine.ready = True

    samples = np.full(16000, 0.1, dtype=np.float32)

    service = ASRService(
        engine=engine,
        decoder=make_decoder(samples),
    )

    result = service.transcribe(b"audio")

    assert result.text == "hello"
    assert result.language == "en"
    assert len(engine.transcribe_calls) == 1
    assert engine.transcribe_calls[0][1] == 16000


def test_model_loading_error_is_recorded():
    class BrokenEngine:
        ready = False

        def load(self):
            raise RuntimeError("Model download failed")

    service = ASRService(engine=BrokenEngine())
    service._loading = True

    service._load_model()

    assert service.loading is False
    assert service.ready is False
    assert service.error == (
        "Speech recognition model could not be loaded."
    )


def test_successful_model_loading_clears_previous_error():
    engine = FakeEngine()
    service = ASRService(engine=engine)

    service._load_error = "Previous error"
    service._loading = True

    service._load_model()

    assert service.ready is True
    assert service.loading is False
    assert service.error is None

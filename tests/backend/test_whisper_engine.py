import math
from types import SimpleNamespace

import pytest

from app.asr.whisper_engine import (
    WhisperEngine,
    RecognizerNotReady,
    NoSpeechRecognized,
)


class FakeModel:
    def __init__(self, segments):
        self.segments = segments

    def transcribe(self, samples, **kwargs):
        info = SimpleNamespace(language="en")
        return iter(self.segments), info


def create_segment(text, start, end, avg_logprob=-0.2):
    return SimpleNamespace(
        text=text,
        start=start,
        end=end,
        avg_logprob=avg_logprob,
    )


def test_engine_is_not_ready_before_loading():
    engine = WhisperEngine()

    assert engine.ready is False

    with pytest.raises(RecognizerNotReady):
        engine.transcribe([0.1], 16000)


def test_engine_loads_model():
    calls = []

    def fake_loader(*args, **kwargs):
        calls.append((args, kwargs))
        return FakeModel([])

    engine = WhisperEngine(model_loader=fake_loader)

    engine.load()

    assert engine.ready is True
    assert len(calls) == 1

    engine.load()

    assert len(calls) == 1


def test_transcribe_returns_text_and_confidence():
    segments = [
        create_segment("Hello", 0.0, 1.0, -0.2),
        create_segment("world", 1.0, 3.0, -0.1),
    ]

    engine = WhisperEngine(
        model_loader=lambda *args, **kwargs: FakeModel(segments)
    )
    engine.load()

    result = engine.transcribe([0.1], 16000)

    expected = (
        math.exp(-0.2) * 1.0
        + math.exp(-0.1) * 2.0
    ) / 3.0

    assert result.text == "Hello world"
    assert result.language == "en"
    assert result.confidence == pytest.approx(expected)
    assert result.low_confidence is False


def test_transcribe_rejects_empty_speech():
    segments = [
        create_segment("   ", 0.0, 1.0),
    ]

    engine = WhisperEngine(
        model_loader=lambda *args, **kwargs: FakeModel(segments)
    )
    engine.load()

    with pytest.raises(NoSpeechRecognized):
        engine.transcribe([0.1], 16000)


def test_transcribe_rejects_invalid_sample_rate():
    engine = WhisperEngine(
        model_loader=lambda *args, **kwargs: FakeModel([])
    )
    engine.load()

    with pytest.raises(ValueError, match="16000"):
        engine.transcribe([0.1], 44100)
import io
import wave

import numpy as np
import pytest

from app.asr.audio import (
    AudioTooLong,
    AudioUnreadable,
    decode_audio,
    has_speech,
)


def create_wav(duration: float, amplitude: int = 10000) -> bytes:
    """Generate a test WAV file containing a simple audio signal."""

    sample_rate = 16000
    sample_count = int(sample_rate * duration)

    time = np.arange(sample_count) / sample_rate
    signal = amplitude * np.sin(2 * np.pi * 440 * time)

    samples = signal.astype(np.int16)

    buffer = io.BytesIO()

    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(sample_rate)
        wav.writeframes(samples.tobytes())

    return buffer.getvalue()


def test_decode_valid_audio():
    decoded = decode_audio(create_wav(1.0))

    assert decoded.sample_rate == 16000
    assert decoded.duration_seconds == pytest.approx(1.0, abs=0.02)
    assert decoded.samples.dtype == np.float32
    assert decoded.samples.ndim == 1


def test_reject_empty_audio():
    with pytest.raises(AudioUnreadable):
        decode_audio(b"")


def test_reject_audio_that_is_too_short():
    with pytest.raises(AudioUnreadable):
        decode_audio(create_wav(0.1))


def test_reject_audio_that_is_too_long():
    with pytest.raises(AudioTooLong):
        decode_audio(create_wav(31.0))


def test_detect_speech():
    decoded = decode_audio(create_wav(1.0))

    assert has_speech(decoded.samples) is True


def test_detect_silence():
    silence = np.zeros(16000, dtype=np.float32)

    assert has_speech(silence) is False
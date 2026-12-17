"""Audio decoding and validation for speech transcription."""

from dataclasses import dataclass
import io

import av
import numpy as np

from app.core.config import MAX_AUDIO_SECONDS, MIN_AUDIO_SECONDS

SAMPLE_RATE = 16000


class AudioTooLong(ValueError):
    """Raised when uploaded audio exceeds the duration limit."""


class AudioUnreadable(ValueError):
    """Raised when uploaded audio cannot be decoded."""


@dataclass
class DecodedAudio:
    samples: np.ndarray
    sample_rate: int
    duration_seconds: float


def decode_audio(data: bytes) -> DecodedAudio:
    """Decode audio into mono, 16 kHz float32 samples."""

    if not data:
        raise AudioUnreadable("The uploaded audio is empty.")

    container = None

    try:
        container = av.open(io.BytesIO(data), mode="r")

        audio_stream = next(
            (stream for stream in container.streams if stream.type == "audio"),
            None,
        )

        if audio_stream is None:
            raise AudioUnreadable("No audio stream was found.")

        resampler = av.AudioResampler(
            format="fltp",
            layout="mono",
            rate=SAMPLE_RATE,
        )

        chunks = []
        total_samples = 0
        max_samples = int(MAX_AUDIO_SECONDS * SAMPLE_RATE)

        for frame in container.decode(audio_stream):
            for output_frame in resampler.resample(frame):
                chunk = output_frame.to_ndarray().reshape(-1)
                total_samples += len(chunk)

                if total_samples > max_samples:
                    raise AudioTooLong("The audio recording is too long.")

                chunks.append(chunk)

        for output_frame in resampler.resample(None):
            chunk = output_frame.to_ndarray().reshape(-1)
            total_samples += len(chunk)

            if total_samples > max_samples:
                raise AudioTooLong("The audio recording is too long.")

            chunks.append(chunk)

        if not chunks:
            raise AudioUnreadable("No audio samples were found.")

        samples = np.concatenate(chunks).astype(np.float32)

    except (AudioTooLong, AudioUnreadable):
        raise
    except Exception as exc:
        raise AudioUnreadable(
            "The uploaded audio could not be decoded."
        ) from exc
    finally:
        if container is not None:
            container.close()

    duration = len(samples) / SAMPLE_RATE

    if duration < MIN_AUDIO_SECONDS:
        raise AudioUnreadable("The audio recording is too short.")

    if not np.isfinite(samples).all():
        raise AudioUnreadable("The audio contains invalid samples.")

    return DecodedAudio(
        samples=samples,
        sample_rate=SAMPLE_RATE,
        duration_seconds=duration,
    )


def has_speech(samples: np.ndarray) -> bool:
    """Reject silent or nearly silent recordings."""

    if samples.size == 0 or not np.isfinite(samples).all():
        return False

    rms = float(np.sqrt(np.mean(np.square(samples))))

    return rms >= 0.005
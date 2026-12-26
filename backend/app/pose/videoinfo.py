"""Reads basic facts about a video file (frame count, rate, size) with PyAV."""

from pathlib import Path
from typing import Any


def video_info(path: Path | str) -> dict[str, Any]:
    import av

    path = Path(path)
    try:
        with av.open(str(path)) as container:
            stream = next((s for s in container.streams if s.type == "video"), None)
            if stream is None:
                return {"readable": False, "reason": "no video stream"}
            fps = float(stream.average_rate) if stream.average_rate else None
            duration = float(container.duration / 1_000_000) if container.duration else None
            frames = int(stream.frames) if stream.frames else 0
            estimated = False
            if frames == 0 and fps and duration:
                frames, estimated = round(fps * duration), True
            return {"readable": True, "width": stream.codec_context.width, "height": stream.codec_context.height, "fps": fps,
                    "frames": frames, "frames_estimated": estimated, "duration_seconds": round(duration, 3) if duration else None,
                    "codec": stream.codec_context.name}
    except Exception as exc:
        return {"readable": False, "reason": f"{type(exc).__name__}: {exc}"}

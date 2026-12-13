
"""Reads animation clip names and lengths straight out of a GLB file."""

import json
import struct
from pathlib import Path


def list_glb_clips(path: Path | str) -> dict[str, float]:
    """Returns {clip name: duration in seconds} for every animation in a GLB file."""

    data = Path(path).read_bytes()

    if data[:4] != b"glTF":
        raise ValueError(f"not a GLB file: {path}")

    json_length = struct.unpack("<I", data[12:16])[0]
    gltf = json.loads(data[20 : 20 + json_length])

    accessors = gltf.get("accessors", [])
    clips: dict[str, float] = {}

    for animation in gltf.get("animations", []):
        longest = 0.0

        for sampler in animation.get("samplers", []):
            longest = max(
                longest,
                accessors[sampler["input"]]["max"][0],
            )

        clips[animation["name"]] = longest

    return clips

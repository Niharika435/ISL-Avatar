"""Measurements on a loaded landmark sequence. Everything here is computed from the file, nothing is assumed."""

from typing import Any

import numpy as np

from .loaders import LandmarkSequence

PRESENT_IF_AT_LEAST = 0.5  # a group counts as "present" in a frame if at least half its points are valid
CONFIDENT_SCORE = 0.3


def valid_points(arr: np.ndarray) -> np.ndarray:
    """(frames, points) bool: a point is valid if its x and y are finite and not both exactly zero."""
    xy = arr[..., :2]
    return np.isfinite(xy).all(-1) & (np.abs(xy) > 1e-9).any(-1)


def present_frames(arr: np.ndarray) -> np.ndarray:
    """(frames,) bool: the group is present in this frame."""
    return valid_points(arr).mean(axis=1) >= PRESENT_IF_AT_LEAST


def guess_units(seq: LandmarkSequence) -> str:
    """'normalized' if all x/y values sit in about 0..1, else 'pixels'. A guess from the value range."""
    values = np.concatenate([a[..., :2][valid_points(a)].reshape(-1) for a in seq.groups.values()] or [np.zeros(0)])
    if values.size == 0:
        return "unknown"
    return "normalized" if values.min() >= -0.5 and values.max() <= 1.5 else "pixels"


def group_stats(seq: LandmarkSequence, name: str) -> dict[str, Any]:
    arr = seq.groups[name]
    t, k, _ = arr.shape
    xy = arr[..., :2]
    finite = np.isfinite(xy).all(-1)
    valid = valid_points(arr)
    result: dict[str, Any] = {
        "points": k,
        "frames": t,
        "present_pct": round(100 * float(present_frames(arr).mean()), 1),
        "nan_point_pct": round(100 * float((~finite).mean()), 1),
        "exact_zero_point_pct": round(100 * float((finite & ~valid).mean()), 1),
    }
    if valid.any():
        good = xy[valid]
        result["x_range"] = [round(float(good[:, 0].min()), 3), round(float(good[:, 0].max()), 3)]
        result["y_range"] = [round(float(good[:, 1].min()), 3), round(float(good[:, 1].max()), 3)]
    idx = seq.score_index
    if idx is not None:
        score = arr[..., idx]
        usable = valid & np.isfinite(score)
        counts = usable.sum(axis=1)
        totals = np.where(usable, score, 0.0).sum(axis=1)
        mean_score = np.divide(totals, counts, out=np.zeros(t), where=counts > 0)  # frames with no valid point score 0
        result["confident_frames_pct"] = round(100 * float((mean_score >= CONFIDENT_SCORE).mean()), 1)
        result["score_range"] = [round(float(np.nanmin(score)), 3), round(float(np.nanmax(score)), 3)] if np.isfinite(score).any() else None
    return result


def sequence_stats(seq: LandmarkSequence) -> dict[str, Any]:
    return {
        "source": seq.source, "layout": seq.layout, "frames": seq.n_frames, "channels": list(seq.channels),
        "units_guess": guess_units(seq), "fps_in_file": seq.fps,
        "groups": {name: group_stats(seq, name) for name in seq.groups},
    }

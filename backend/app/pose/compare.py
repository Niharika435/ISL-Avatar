"""Compares two landmark sources and checks the assumptions made about one source's layout."""

from typing import Any

import numpy as np

from .layouts import JOINTS
from .loaders import LandmarkSequence
from .stats import guess_units, present_frames, valid_points


def _joint(seq: LandmarkSequence, joint: str) -> np.ndarray | None:
    spec = JOINTS.get(seq.source)
    if spec is None or spec["group"] not in seq.groups:
        return None
    pts = seq.groups[spec["group"]]
    idx = spec[joint]
    if idx >= pts.shape[1]:
        return None
    xy = pts[:, idx, :2].astype(np.float64).copy()
    xy[~valid_points(pts)[:, idx]] = np.nan
    return xy


def _to_pixel_like(seq: LandmarkSequence, xy: np.ndarray, aspect: float | None) -> np.ndarray:
    """Normalized x runs 0..1 across the width and y 0..1 down the height, so x is stretched by the aspect ratio."""
    if guess_units(seq) == "normalized" and aspect:
        out = xy.copy()
        out[:, 0] *= aspect
        return out
    return xy


def normalized_wrists(seq: LandmarkSequence, aspect: float | None = None) -> dict[str, np.ndarray] | None:
    """Wrist paths centred on the shoulders and scaled by shoulder width, so different sources can be compared."""
    parts = {j: _joint(seq, j) for j in ("left_shoulder", "right_shoulder", "left_wrist", "right_wrist")}
    if any(v is None for v in parts.values()):
        return None
    parts = {j: _to_pixel_like(seq, v, aspect) for j, v in parts.items()}
    centre = (parts["left_shoulder"] + parts["right_shoulder"]) / 2
    width = np.linalg.norm(parts["left_shoulder"] - parts["right_shoulder"], axis=1)
    scale = np.nanmedian(width) if np.isfinite(width).any() else np.nan
    if not np.isfinite(scale) or scale <= 0:
        return None
    return {"left": (parts["left_wrist"] - centre) / scale, "right": (parts["right_wrist"] - centre) / scale}


def _corr(a: np.ndarray, b: np.ndarray) -> float | None:
    ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 5 or np.std(a[ok]) < 1e-9 or np.std(b[ok]) < 1e-9:
        return None
    return round(float(np.corrcoef(a[ok], b[ok])[0, 1]), 3)


def verify_hand_assignment(seq: LandmarkSequence, aspect: float | None = None) -> dict[str, Any]:
    """Checks the assumed group order: each hand's wrist point should sit on the body wrist of the SAME side.

    Reports the typical distance (in shoulder widths) for the assumed pairing and for the swapped pairing.
    A clearly smaller assumed distance supports the layout; a smaller swapped distance means left/right are exchanged.
    """
    body = {s: _joint(seq, f"{s}_wrist") for s in ("left", "right")}
    shoulders = normalized_wrists(seq, aspect)
    if any(v is None for v in body.values()) or shoulders is None or "left_hand" not in seq.groups or "right_hand" not in seq.groups:
        return {"checked": False, "reason": "needs body wrists, shoulders and both hand groups"}

    shoulder_l, shoulder_r = _joint(seq, "left_shoulder"), _joint(seq, "right_shoulder")
    scale = np.nanmedian(np.linalg.norm(_to_pixel_like(seq, shoulder_l, aspect) - _to_pixel_like(seq, shoulder_r, aspect), axis=1))
    hand_wrist = {}
    for side in ("left", "right"):
        pts = seq.groups[f"{side}_hand"]
        xy = pts[:, 0, :2].astype(np.float64).copy()
        xy[~valid_points(pts)[:, 0]] = np.nan
        hand_wrist[side] = _to_pixel_like(seq, xy, aspect)
    wrist = {s: _to_pixel_like(seq, body[s], aspect) for s in body}

    def median_dist(a: np.ndarray, b: np.ndarray) -> float | None:
        d = np.linalg.norm(a - b, axis=1) / scale
        d = d[np.isfinite(d)]
        return round(float(np.median(d)), 3) if d.size >= 3 else None

    assumed = [median_dist(hand_wrist["left"], wrist["left"]), median_dist(hand_wrist["right"], wrist["right"])]
    swapped = [median_dist(hand_wrist["left"], wrist["right"]), median_dist(hand_wrist["right"], wrist["left"])]
    verdict = "inconclusive"
    if all(v is not None for v in assumed + swapped):
        if max(assumed) < 0.5 and sum(assumed) < sum(swapped) * 0.7:
            verdict = "supports the assumed layout and left/right assignment"
        elif sum(swapped) < sum(assumed) * 0.7:
            verdict = "left and right look SWAPPED"
        else:
            verdict = "does not clearly support the assumed layout"
    return {"checked": True, "assumed_left_right_shoulder_widths": assumed, "swapped_left_right_shoulder_widths": swapped, "verdict": verdict}


def compare_sequences(a: LandmarkSequence, b: LandmarkSequence, aspect: float | None = None) -> dict[str, Any]:
    """Frame counts, hand detection agreement and wrist-path similarity between two sources."""
    result: dict[str, Any] = {"a": f"{a.source}:{a.layout}", "b": f"{b.source}:{b.layout}",
                              "frames": [a.n_frames, b.n_frames], "frame_count_equal": a.n_frames == b.n_frames}
    n = min(a.n_frames, b.n_frames)
    result["frames_compared"] = n
    if a.n_frames != b.n_frames:
        result["warning"] = "Frame counts differ: compared the first %d frames of each, which may not line up in time." % n

    agree: dict[str, Any] = {}
    for side in ("left_hand", "right_hand"):
        if side in a.groups and side in b.groups:
            pa, pb = present_frames(a.groups[side])[:n], present_frames(b.groups[side])[:n]
            agree[side] = {"both_pct": round(100 * float((pa & pb).mean()), 1), "only_a_pct": round(100 * float((pa & ~pb).mean()), 1),
                           "only_b_pct": round(100 * float((~pa & pb).mean()), 1), "neither_pct": round(100 * float((~pa & ~pb).mean()), 1)}
    result["hand_detection_agreement"] = agree

    wa, wb = normalized_wrists(a, aspect), normalized_wrists(b, aspect)
    if wa is None or wb is None:
        result["wrist_paths"] = {"compared": False, "reason": "could not locate shoulders and wrists in both sources"}
        return result

    paths: dict[str, Any] = {"compared": True, "aspect_used": aspect, "same_side": {}, "opposite_side": {}}
    for label, pairs in (("same_side", (("left", "left"), ("right", "right"))), ("opposite_side", (("left", "right"), ("right", "left")))):
        for sa, sb in pairs:
            xa, xb = wa[sa][:n], wb[sb][:n]
            d = np.linalg.norm(xa - xb, axis=1)
            d = d[np.isfinite(d)]
            paths[label][f"{sa}_vs_{sb}"] = {"corr_x": _corr(xa[:, 0], xb[:, 0]), "corr_y": _corr(xa[:, 1], xb[:, 1]),
                                             "median_distance_shoulder_widths": round(float(np.median(d)), 3) if d.size else None}
    result["wrist_paths"] = paths
    return result

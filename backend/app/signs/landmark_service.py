from pathlib import Path

import numpy as np

from app.pose.loaders import PoseDataError, load_npy

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_ROOT = PROJECT_ROOT / "data" / "isl500"

POSE_ROOT = (
    DATA_ROOT
    / "Landmarks"
    / "Pose"
    / "User001"
    / "Round1"
)


def list_landmark_signs() -> list[str]:
    """Names of every sign that has a landmark clip and can be requested."""
    names = {path.name.split("__")[0] for path in POSE_ROOT.glob("*__*.npy")}

    return sorted(name for name in names if name.isalnum())


def load_sign_landmarks(sign_name: str) -> dict[str, object]:
    if not sign_name.isalnum():
        raise ValueError("Invalid sign name")

    pose_files = sorted(POSE_ROOT.glob(f"{sign_name}__*.npy"))

    if not pose_files:
        raise FileNotFoundError(
            f"No MMPose landmark file found for {sign_name}"
        )

    # Use one deterministic clip for each sign.
    path = pose_files[0]

    try:
        sequence = load_npy(
            path,
            layout="coco_wholebody_133",
        )
    except PoseDataError as exc:
        raise ValueError(str(exc)) from exc

    required_groups = (
        "body",
        "left_hand",
        "right_hand",
    )

    for group in required_groups:
        if group not in sequence.groups:
            raise ValueError(
                f"Missing landmark group: {group}"
            )

    body = sequence.groups["body"]
    left_hand = sequence.groups["left_hand"]
    right_hand = sequence.groups["right_hand"]

    if not all(
        np.isfinite(group).all()
        for group in (body, left_hand, right_hand)
    ):
        raise ValueError("Landmark data contains invalid values")

    return {
        "sign": sign_name,
        "source": "mmpose",
        "layout": sequence.layout,
        "frames": sequence.n_frames,
        "fps": sequence.fps,
        "clip": path.name,
        "body": body.tolist(),
        "left_hand": left_hand.tolist(),
        "right_hand": right_hand.tolist(),
        "notes": sequence.notes,
    }

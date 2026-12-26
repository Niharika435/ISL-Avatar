"""Known landmark layouts. A layout says which slice of a landmark array is body, hands, face.

IMPORTANT: for files that hold all groups in ONE array, the group ORDER is an assumption taken from the
common convention of each toolkit. The tools in this package check that assumption against the data
(see compare.verify_hand_assignment) and say so in their reports. Never treat it as proven.
"""

from dataclasses import dataclass

import numpy as np

HAND_NAMES = (
    "wrist", "thumb_cmc", "thumb_mcp", "thumb_ip", "thumb_tip", "index_mcp", "index_pip", "index_dip", "index_tip",
    "middle_mcp", "middle_pip", "middle_dip", "middle_tip", "ring_mcp", "ring_pip", "ring_dip", "ring_tip",
    "pinky_mcp", "pinky_pip", "pinky_dip", "pinky_tip",
)
HAND_CONNECTIONS = (
    (0, 1), (1, 2), (2, 3), (3, 4), (0, 5), (5, 6), (6, 7), (7, 8), (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16), (13, 17), (0, 17), (17, 18), (18, 19), (19, 20),
)

MP_POSE_NAMES = (
    "nose", "left_eye_inner", "left_eye", "left_eye_outer", "right_eye_inner", "right_eye", "right_eye_outer",
    "left_ear", "right_ear", "mouth_left", "mouth_right", "left_shoulder", "right_shoulder", "left_elbow",
    "right_elbow", "left_wrist", "right_wrist", "left_pinky", "right_pinky", "left_index", "right_index",
    "left_thumb", "right_thumb", "left_hip", "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle",
    "left_heel", "right_heel", "left_foot_index", "right_foot_index",
)
MP_POSE_CONNECTIONS = (
    (11, 12), (11, 13), (13, 15), (12, 14), (14, 16), (11, 23), (12, 24), (23, 24),
    (15, 17), (15, 19), (15, 21), (16, 18), (16, 20), (16, 22), (23, 25), (25, 27), (24, 26), (26, 28),
)

COCO_BODY_NAMES = (
    "nose", "left_eye", "right_eye", "left_ear", "right_ear", "left_shoulder", "right_shoulder", "left_elbow",
    "right_elbow", "left_wrist", "right_wrist", "left_hip", "right_hip", "left_knee", "right_knee",
    "left_ankle", "right_ankle",
)
COCO_BODY_CONNECTIONS = (
    (5, 6), (5, 7), (7, 9), (6, 8), (8, 10), (5, 11), (6, 12), (11, 12), (11, 13), (13, 15), (12, 14), (14, 16),
)

# Joint indices used to compare sources: group name and indices of shoulders and wrists.
JOINTS = {
    "mediapipe": {"group": "pose", "left_shoulder": 11, "right_shoulder": 12, "left_wrist": 15, "right_wrist": 16},
    "mmpose": {"group": "body", "left_shoulder": 5, "right_shoulder": 6, "left_wrist": 9, "right_wrist": 10},
}

GROUP_CONNECTIONS = {
    "pose": MP_POSE_CONNECTIONS,
    "body": COCO_BODY_CONNECTIONS,
    "left_hand": HAND_CONNECTIONS,
    "right_hand": HAND_CONNECTIONS,
    "hand": HAND_CONNECTIONS,
    "hand_0": HAND_CONNECTIONS,
    "hand_1": HAND_CONNECTIONS,
}

@dataclass(frozen=True)
class Layout:
    name: str
    source: str  # "mediapipe", "mmpose" or "unknown"
    groups: tuple[tuple[str, int, int], ...]  # (group name, first index, one past last index)
    order_is_assumed: bool = True

    @property
    def n_points(self) -> int:
        return max((stop for _, _, stop in self.groups), default=0)

    def split(self, frames: np.ndarray) -> dict[str, np.ndarray]:
        return {name: frames[:, a:b, :] for name, a, b in self.groups}


LAYOUTS: dict[int, list[Layout]] = {
    543: [Layout("mediapipe_holistic_543", "mediapipe", (("pose", 0, 33), ("face", 33, 501), ("left_hand", 501, 522), ("right_hand", 522, 543)))],
    133: [Layout("coco_wholebody_133", "mmpose", (("body", 0, 17), ("feet", 17, 23), ("face", 23, 91), ("left_hand", 91, 112), ("right_hand", 112, 133)))],
    75: [Layout("mediapipe_pose_hands_75", "mediapipe", (("pose", 0, 33), ("left_hand", 33, 54), ("right_hand", 54, 75)))],
    33: [Layout("mediapipe_pose_33", "mediapipe", (("pose", 0, 33),), order_is_assumed=False)],
    21: [Layout("single_hand_21", "unknown", (("hand", 0, 21),), order_is_assumed=False)],
    17: [Layout("coco_body_17", "mmpose", (("body", 0, 17),), order_is_assumed=False)],
}


def layouts_for(k: int) -> list[Layout]:
    """Layouts that have exactly k landmarks. If none match, a single 'all' group is used and nothing is claimed."""
    return LAYOUTS.get(k) or [Layout(f"unknown_{k}_points", "unknown", (("all", 0, k),), order_is_assumed=False)]

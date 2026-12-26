"""Reads landmark files (.h5 and .npy) without assuming their structure.

Every function that has to guess says so in ``LandmarkSequence.notes``. If the structure is ambiguous the loader
raises AmbiguousStructure and lists what it found, instead of picking something silently.
"""

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

from .layouts import Layout, layouts_for

NPY_MAGIC = b"\x93NUMPY"
KNOWN_K = (543, 133, 75, 33, 21, 17)
FPS_ATTR_NAMES = ("fps", "FPS", "frame_rate", "framerate", "frame_rate_hz")


class PoseDataError(Exception):
    """The file cannot be used. The message says why and is safe to show."""


def _check_npy_header(path: Path) -> None:
    """A real .npy file starts with a fixed header. Without it NumPy would try to read the bytes as a pickle,
    which would give a misleading message (and is the unsafe path), so check first."""
    try:
        with open(path, "rb") as f:
            head = f.read(len(NPY_MAGIC))
    except OSError as exc:
        raise PoseDataError(f"{path.name} could not be opened ({exc}).") from exc
    if head != NPY_MAGIC:
        raise PoseDataError(f"{path.name} is not a valid .npy file (it does not start with the NumPy header). It may be corrupt or a different format.")


class AmbiguousStructure(PoseDataError):
    """More than one reading is possible. The message lists the choices so the caller can pick one."""


@dataclass
class LandmarkSequence:
    path: Path
    source: str  # "mediapipe", "mmpose" or "unknown"
    layout: str
    groups: dict[str, np.ndarray]  # group name -> (frames, points, channels) float32
    channels: tuple[str, ...]
    fps: float | None = None
    notes: list[str] = field(default_factory=list)  # every guess made while loading, with its evidence

    @property
    def n_frames(self) -> int:
        return next(iter(self.groups.values())).shape[0]

    @property
    def score_index(self) -> int | None:
        for name in ("score", "visibility"):
            if name in self.channels:
                return self.channels.index(name)
        return None


# ---------- describing files (no interpretation) ----------

def describe_h5(path: Path | str) -> dict[str, Any]:
    """Lists every group and dataset in an HDF5 file with its shape, type and attributes."""
    import h5py

    items: list[dict[str, Any]] = []
    try:
        with h5py.File(path, "r") as f:
            root_attrs = {k: _plain(v) for k, v in f.attrs.items()}

            def visit(name: str, obj: Any) -> None:
                if isinstance(obj, h5py.Dataset):
                    items.append({"path": name, "kind": "dataset", "shape": list(obj.shape), "dtype": str(obj.dtype),
                                  "attrs": {k: _plain(v) for k, v in obj.attrs.items()}})
                else:
                    items.append({"path": name, "kind": "group", "attrs": {k: _plain(v) for k, v in obj.attrs.items()}})

            f.visititems(visit)
    except OSError as exc:
        raise PoseDataError(f"{Path(path).name} is not a readable HDF5 file ({exc}).") from exc
    return {"format": "hdf5", "attrs": root_attrs, "items": items}


def describe_npy(path: Path | str, allow_pickle: bool = False) -> dict[str, Any]:
    """Describes a .npy file. Pickled files are NOT opened unless allow_pickle is True (they can run code)."""
    _check_npy_header(Path(path))
    try:
        arr = np.load(path, allow_pickle=allow_pickle)
    except ValueError as exc:
        if "pickle" in str(exc).lower() or "object arrays" in str(exc).lower():
            return {"format": "npy", "pickled": True, "loaded": False,
                    "note": "Holds Python objects (pickle). Not opened, because pickled files can run code. Re-run with --allow-pickle only if you trust the file."}
        raise PoseDataError(f"{Path(path).name} is not a readable .npy file ({exc}).") from exc
    except Exception as exc:
        raise PoseDataError(f"{Path(path).name} is not a readable .npy file ({exc}).") from exc

    if arr.dtype == object:
        return {"format": "npy", "pickled": True, "loaded": True, "structure": describe_object(arr.item() if arr.ndim == 0 else arr.tolist())}
    return {"format": "npy", "pickled": False, "shape": list(arr.shape), "dtype": str(arr.dtype)}


def describe_object(obj: Any, depth: int = 0) -> str:
    """A short text description of a nested Python object (used for pickled files)."""
    if depth > 3:
        return "..."
    if isinstance(obj, np.ndarray):
        return f"ndarray{list(obj.shape)} {obj.dtype}"
    if isinstance(obj, dict):
        return "{" + ", ".join(f"{k!r}: {describe_object(v, depth + 1)}" for k, v in list(obj.items())[:12]) + "}"
    if isinstance(obj, (list, tuple)):
        return f"{type(obj).__name__}[{len(obj)}] of " + (describe_object(obj[0], depth + 1) if obj else "nothing")
    return type(obj).__name__


def _plain(value: Any) -> Any:
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, np.ndarray):
        return value.tolist() if value.size <= 16 else f"array{list(value.shape)}"
    return value


# ---------- turning arrays into (frames, points, channels) ----------

def _to_tkc(arr: np.ndarray, notes: list[str], person: int | None) -> np.ndarray:
    if arr.ndim == 2:
        t, width = arr.shape
        matches = [(k, c) for c in (3, 2, 4) for k in KNOWN_K if k * c == width]
        if not matches:
            raise PoseDataError(f"Cannot interpret a 2-D array of shape {arr.shape}: {width} is not a known landmark count times 2, 3 or 4.")
        k, c = matches[0]
        if len(matches) > 1:
            notes.append(f"Width {width} fits several (points x values) readings {matches}; used {k} x {c}. Verify.")
        notes.append(f"Reshaped ({t}, {width}) to ({t}, {k}, {c}) because {width} = {k} x {c}.")
        return arr.reshape(t, k, c)
    if arr.ndim == 4:
        t, people = arr.shape[0], arr.shape[1]
        if people == 1:
            notes.append("Array had a people axis of size 1; removed it.")
            arr = arr[:, 0]
        elif person is not None:
            notes.append(f"Array holds {people} people per frame; used person {person} as asked.")
            arr = arr[:, person]
        else:
            raise AmbiguousStructure(f"Array {arr.shape} holds {people} people per frame. Choose one with person=0..{people - 1}.")
    if arr.ndim != 3:
        raise PoseDataError(f"Expected (frames, points, values); got shape {arr.shape}.")
    if arr.shape[-1] not in (2, 3, 4):
        raise PoseDataError(f"The last axis has {arr.shape[-1]} values per landmark; expected 2, 3 or 4. Shape {arr.shape}.")
    return arr


def _channel_names(arr: np.ndarray, notes: list[str]) -> tuple[str, ...]:
    c = arr.shape[-1]
    if c == 2:
        return ("x", "y")
    if c == 4:
        notes.append("4 values per landmark: assumed x, y, z, visibility (MediaPipe convention). Verify.")
        return ("x", "y", "z", "visibility")
    third = arr[..., 2]
    finite = third[np.isfinite(third)]
    if finite.size and finite.min() < 0:
        notes.append("Third value has negative numbers, so it is treated as z (depth).")
        return ("x", "y", "z")
    if finite.size and finite.max() <= 1.0:
        notes.append("Third value always lies in [0, 1], so it is treated as a confidence score. It could also be depth. Verify.")
        return ("x", "y", "score")
    notes.append("Third value is treated as z (depth).")
    return ("x", "y", "z")


def _find_fps(attrs: dict[str, Any]) -> float | None:
    for name in FPS_ATTR_NAMES:
        value = attrs.get(name)
        if isinstance(value, (int, float)) and value > 0:
            return float(value)
    return None


def _group_hint(name: str) -> str | None:
    low = name.lower().split("/")[-1]
    if "left" in low and "hand" in low or low in ("lh", "left_hand", "lefthand"):
        return "left_hand"
    if "right" in low and "hand" in low or low in ("rh", "right_hand", "righthand"):
        return "right_hand"
    if "face" in low:
        return "face"
    if "pose" in low or "body" in low:
        return "pose"
    return None


def _build(path: Path, groups: dict[str, np.ndarray], layout: Layout, source: str, fps: float | None, notes: list[str]) -> LandmarkSequence:
    first = next(iter(groups.values()))
    return LandmarkSequence(path=path, source=source, layout=layout.name, groups=groups,
                            channels=_channel_names(first, notes), fps=fps, notes=notes)


def _sequence_from_array(path: Path, arr: np.ndarray, source_hint: str, fps: float | None, notes: list[str],
                         person: int | None, layout: str | None) -> LandmarkSequence:
    frames = _to_tkc(np.asarray(arr), notes, person).astype(np.float32)
    options = layouts_for(frames.shape[1])
    chosen = next((o for o in options if o.name == layout), None) if layout else options[0]
    if chosen is None:
        raise PoseDataError(f"No layout called {layout!r} has {frames.shape[1]} points. Options: {[o.name for o in options]}.")
    if chosen.source == "unknown" and not chosen.name.startswith("single_hand"):
        notes.append(f"{frames.shape[1]} landmarks matches no known layout; kept as one unlabelled group.")
    source = chosen.source if chosen.source != "unknown" else source_hint
    if chosen.order_is_assumed:
        notes.append(f"Group order for {chosen.name} is ASSUMED from the toolkit's usual convention (see layouts.py).")
    return _build(path, chosen.split(frames), chosen, source, fps, notes)

def _is_isl500_two_hand_array(name: str, arr: np.ndarray) -> bool:
    return (
        name.split("/")[-1].lower() == "intermediate"
        and arr.ndim == 4
        and arr.shape[1] == 2
        and arr.shape[2] == 21
        and arr.shape[3] in (2, 3, 4)
    )


def _sequence_from_two_hands(
    path: Path,
    arr: np.ndarray,
    fps: float | None,
    notes: list[str],
    person: int | None,
    layout: str | None,
) -> LandmarkSequence:
    expected_layout = "mediapipe_two_hands_21x2"

    if person is not None:
        raise PoseDataError(
            "The ISL500 intermediate dataset contains two hand tracks, "
            "not a selectable people axis. Do not use --person."
        )

    if layout is not None and layout != expected_layout:
        raise PoseDataError(
            f"This dataset uses {expected_layout!r}; "
            f"the requested layout {layout!r} does not apply."
        )

    arr = np.asarray(arr)

    if not np.issubdtype(arr.dtype, np.number):
        raise PoseDataError("The ISL500 hand dataset must contain numeric values.")

    frames = arr.astype(np.float32)

    # Convert (T, 2, 21, C) into (T, 42, C), preserving track order.
    flattened = np.concatenate([frames[:, 0], frames[:, 1]], axis=1)

    chosen = Layout(
        expected_layout,
        "mediapipe",
        (("hand_0", 0, 21), ("hand_1", 21, 42)),
        order_is_assumed=False,
    )

    notes.append(
        "Recognized the ISL500 'intermediate' structure: "
        "(frames, 2 hand tracks, 21 landmarks, channels). "
        "Tracks are labelled hand_0 and hand_1; anatomical left/right "
        "assignment has NOT been established."
    )

    return _build(
        path,
        chosen.split(flattened),
        chosen,
        "mediapipe",
        fps,
        notes,
    )

# ---------- public loaders ----------


def load_h5(
    path: Path | str,
    key: str | None = None,
    person: int | None = None,
    layout: str | None = None,
) -> LandmarkSequence:
    import h5py

    path = Path(path)
    notes: list[str] = []

    try:
        with h5py.File(path, "r") as f:
            fps = _find_fps({k: _plain(v) for k, v in f.attrs.items()})
            numeric: dict[str, np.ndarray] = {}

            def visit(name: str, obj: Any) -> None:
                if (
                    isinstance(obj, h5py.Dataset)
                    and obj.dtype.kind in "fiu"
                    and obj.ndim in (2, 3, 4)
                    and obj.size > 0
                ):
                    numeric[name] = obj[()]
                    fps_here = _find_fps(
                        {k: _plain(v) for k, v in obj.attrs.items()}
                    )
                    if fps_here:
                        numeric.setdefault("__fps__", np.array(fps_here))

            f.visititems(visit)

    except OSError as exc:
        raise PoseDataError(
            f"{path.name} is not a readable HDF5 file ({exc})."
        ) from exc

    fps = (
        float(numeric.pop("__fps__"))
        if "__fps__" in numeric and fps is None
        else fps
    )
    numeric.pop("__fps__", None)

    if not numeric:
        raise PoseDataError(
            f"{path.name} contains no numeric 2-4 dimensional datasets."
        )

    # Explicit dataset selection
    if key is not None:
        if key not in numeric:
            raise PoseDataError(
                f"No dataset {key!r} in {path.name}. Found: {sorted(numeric)}."
            )

        if _is_isl500_two_hand_array(key, numeric[key]):
            return _sequence_from_two_hands(
                path, numeric[key], fps, notes, person, layout
            )

        return _sequence_from_array(
            path, numeric[key], "mediapipe", fps, notes, person, layout
        )

    # Recognize datasets by their names
    hinted = {name: _group_hint(name) for name in numeric}
    named = {
        hint: name for name, hint in hinted.items() if hint
    }

    if len(named) >= 2 and len(named) == sum(
        1 for h in hinted.values() if h
    ):
        arrays = {
            group: _to_tkc(numeric[name], notes, person).astype(np.float32)
            for group, name in named.items()
        }

        if len({array.shape[0] for array in arrays.values()}) == 1:
            notes.append(
                "Assembled from separate datasets by name: "
                + ", ".join(
                    f"{name} -> {group}"
                    for group, name in named.items()
                )
                + ". Verify the names mean what they seem to."
            )

            ignored = [
                name for name, hint in hinted.items() if not hint
            ]
            if ignored:
                notes.append(
                    f"Ignored datasets with no recognised group name: {ignored}."
                )

            return _build(
                path,
                arrays,
                Layout(
                    "named_datasets",
                    "mediapipe",
                    tuple(
                        (group, 0, array.shape[1])
                        for group, array in arrays.items()
                    ),
                ),
                "mediapipe",
                fps,
                notes,
            )

    # Use the only numeric dataset if there is just one
    if len(numeric) == 1:
        (only,) = numeric
        notes.append(f"Used the only numeric dataset, {only!r}.")

        if _is_isl500_two_hand_array(only, numeric[only]):
            return _sequence_from_two_hands(
                path, numeric[only], fps, notes, person, layout
            )

        return _sequence_from_array(
            path, numeric[only], "mediapipe", fps, notes, person, layout
        )

    listing = "; ".join(
        f"{name} {list(array.shape)}"
        for name, array in numeric.items()
    )

    raise AmbiguousStructure(
        f"{path.name} has several numeric datasets and no recognisable "
        f"group names: {listing}. Choose one with key=..."
    )


def load_npy(path: Path | str, person: int | None = None, layout: str | None = None, allow_pickle: bool = False) -> LandmarkSequence:
    path = Path(path)
    notes: list[str] = []
    _check_npy_header(path)
    try:
        arr = np.load(path, allow_pickle=allow_pickle)
    except ValueError as exc:
        if "pickle" in str(exc).lower() or "object arrays" in str(exc).lower():
            raise PoseDataError(f"{path.name} holds pickled Python objects, which are not opened by default because they can run code. Use allow_pickle=True only for files you trust.") from exc
        raise PoseDataError(f"{path.name} is not a readable .npy file ({exc}).") from exc
    except Exception as exc:
        raise PoseDataError(f"{path.name} is not a readable .npy file ({exc}).") from exc

    if arr.dtype == object:
        obj = arr.item() if arr.ndim == 0 else arr.tolist()
        arr = _array_from_object(obj, notes, path.name)
    return _sequence_from_array(path, arr, "mmpose", None, notes, person, layout)


def _array_from_object(obj: Any, notes: list[str], name: str) -> np.ndarray:
    """Understands two common pickled shapes. Anything else is described and refused."""
    if isinstance(obj, dict) and "keypoints" in obj:
        pts = np.asarray(obj["keypoints"], dtype=np.float32)
        scores = next((obj[k] for k in ("keypoint_scores", "scores") if k in obj), None)
        if scores is not None:
            scores = np.asarray(scores, dtype=np.float32)
            if scores.shape == pts.shape[:-1]:
                notes.append("Pickled dict: appended 'scores' as a third value.")
                return np.concatenate([pts, scores[..., None]], axis=-1)
        notes.append("Pickled dict: used 'keypoints'.")
        return pts
    if isinstance(obj, list) and obj and isinstance(obj[0], dict) and "keypoints" in obj[0]:
        pts = np.stack([np.asarray(frame["keypoints"], dtype=np.float32) for frame in obj])
        notes.append("Pickled list of per-frame dicts: stacked their 'keypoints'.")
        return pts
    raise AmbiguousStructure(f"{name} is a pickled object with a structure this loader does not know: {describe_object(obj)}")


def load_landmarks(path: Path | str, allow_pickle: bool = False, **options: Any) -> LandmarkSequence:
    """Loads .h5/.hdf5 or .npy by extension. Options: key, person, layout."""
    path = Path(path)
    suffix = path.suffix.lower()
    if suffix in (".h5", ".hdf5"):
        return load_h5(path, **options)
    if suffix == ".npy":
        options.pop("key", None)
        return load_npy(path, allow_pickle=allow_pickle, **options)
    raise PoseDataError(f"Unsupported file type {suffix!r} for {path.name}.")

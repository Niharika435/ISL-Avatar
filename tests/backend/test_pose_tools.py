"""Tests for the landmark tools. ALL landmark data here is SYNTHETIC, built inside the tests to check the code.
It is not ISL500 data and says nothing about the real files."""

import json
import re
import shutil
import subprocess

import h5py
import numpy as np
import pytest

from app.pose import dataset_report, viewer
from app.pose.compare import compare_sequences, normalized_wrists, verify_hand_assignment
from app.pose.layouts import layouts_for
from app.pose.loaders import (AmbiguousStructure, PoseDataError, describe_h5, describe_npy, load_h5, load_landmarks,
                              load_npy)
from app.pose.stats import guess_units, present_frames, sequence_stats
from app.pose.videoinfo import video_info

T = 40


def hand_points(wrist_xy: np.ndarray, spread: float) -> np.ndarray:
    """(T, 21, 2): a wrist plus 20 points scattered around it."""
    offsets = np.linspace(-1, 1, 20)[:, None] * np.array([spread, spread * 0.5])
    pts = np.concatenate([wrist_xy[:, None, :], wrist_xy[:, None, :] + offsets[None]], axis=1)
    return pts


def make_world(t: int = T):
    """Shoulders, wrists and hands of an imaginary signer, in normalized image coordinates."""
    s = np.linspace(0, 2 * np.pi, t)
    lw = np.stack([0.65 + 0.05 * np.sin(s), 0.45 - 0.15 * np.cos(s)], axis=1)
    rw = np.stack([0.35 + 0.04 * np.cos(s), 0.55 - 0.10 * np.sin(s)], axis=1)
    return lw, rw


def holistic_like(t: int = T, swap_hands: bool = False) -> np.ndarray:
    lw, rw = make_world(t)
    arr = np.zeros((t, 543, 3), np.float32)
    arr[:, 11, :2], arr[:, 12, :2] = [0.60, 0.35], [0.40, 0.35]
    arr[:, 15, :2], arr[:, 16, :2] = lw, rw
    arr[:, 33:501, :2] = np.random.default_rng(1).uniform(0.4, 0.6, (t, 468, 2))
    left, right = (rw, lw) if swap_hands else (lw, rw)
    arr[:, 501:522, :2] = hand_points(left, 0.03)
    arr[:, 522:543, :2] = hand_points(right, 0.03)
    arr[:, :, 2] = -0.1
    return arr


def wholebody_like(t: int = T, width: int = 1280, height: int = 720) -> np.ndarray:
    lw, rw = make_world(t)
    px = np.array([width, height], np.float32)
    arr = np.zeros((t, 133, 3), np.float32)
    arr[:, 5, :2], arr[:, 6, :2] = np.array([0.60, 0.35]) * px, np.array([0.40, 0.35]) * px
    arr[:, 9, :2], arr[:, 10, :2] = lw * px, rw * px
    arr[:, 91:112, :2] = hand_points(lw, 0.03) * px
    arr[:, 112:133, :2] = hand_points(rw, 0.03) * px
    arr[:, :, 2] = 0.9
    return arr


# ---------- layouts ----------

def test_layouts_cover_exactly_their_point_counts():
    for k in (543, 133, 75, 33, 21, 17):
        layout = layouts_for(k)[0]
        assert layout.n_points == k
        assert sum(stop - start for _, start, stop in layout.groups) == k


def test_unknown_point_count_is_not_labelled():
    layout = layouts_for(99)[0]
    assert layout.source == "unknown" and [g[0] for g in layout.groups] == ["all"]


# ---------- loading .h5 ----------

def test_h5_single_dataset_is_read_and_split(tmp_path):
    path = tmp_path / "a.h5"
    with h5py.File(path, "w") as f:
        f.create_dataset("landmarks", data=holistic_like())
        f.attrs["fps"] = 25
    seq = load_h5(path)
    assert seq.source == "mediapipe" and seq.layout == "mediapipe_holistic_543"
    assert {g: a.shape[1] for g, a in seq.groups.items()} == {"pose": 33, "face": 468, "left_hand": 21, "right_hand": 21}
    assert seq.n_frames == T and seq.fps == 25
    assert any("ASSUMED" in n for n in seq.notes)


def test_h5_named_datasets_are_assembled(tmp_path):
    arr = holistic_like()
    path = tmp_path / "a.h5"
    with h5py.File(path, "w") as f:
        f["pose"], f["left_hand"], f["right_hand"] = arr[:, :33], arr[:, 501:522], arr[:, 522:543]
        f["timestamps"] = np.arange(T, dtype=np.float32)[:, None]
    seq = load_h5(path)
    assert set(seq.groups) == {"pose", "left_hand", "right_hand"}
    assert any("Assembled from separate datasets" in n for n in seq.notes)


def test_h5_with_several_unnamed_datasets_is_refused_and_lists_them(tmp_path):
    path = tmp_path / "a.h5"
    with h5py.File(path, "w") as f:
        f["alpha"], f["beta"] = holistic_like(), wholebody_like()
    with pytest.raises(AmbiguousStructure, match="alpha.*beta|beta.*alpha"):
        load_h5(path)
    assert load_h5(path, key="beta").layout == "coco_wholebody_133"


def test_flattened_2d_array_is_reshaped_with_evidence(tmp_path):
    path = tmp_path / "a.h5"
    with h5py.File(path, "w") as f:
        f["x"] = holistic_like().reshape(T, -1)
    seq = load_h5(path)
    assert seq.layout == "mediapipe_holistic_543"
    assert any("543 x 3" in n for n in seq.notes)


def test_four_values_are_labelled_as_an_assumption(tmp_path):
    arr = np.concatenate([holistic_like(), np.ones((T, 543, 1), np.float32)], axis=-1)
    path = tmp_path / "a.h5"
    with h5py.File(path, "w") as f:
        f["x"] = arr
    seq = load_h5(path)
    assert seq.channels == ("x", "y", "z", "visibility") and any("Verify" in n for n in seq.notes)


def test_h5_errors_are_clear(tmp_path):
    bad = tmp_path / "bad.h5"
    bad.write_bytes(b"not an hdf5 file")
    with pytest.raises(PoseDataError, match="not a readable HDF5"):
        load_h5(bad)
    empty = tmp_path / "empty.h5"
    with h5py.File(empty, "w") as f:
        f["names"] = np.array([b"a", b"b"])
    with pytest.raises(PoseDataError, match="no numeric"):
        load_h5(empty)


def test_describe_h5_lists_datasets_and_attributes(tmp_path):
    path = tmp_path / "a.h5"
    with h5py.File(path, "w") as f:
        f.create_dataset("g/d", data=np.zeros((3, 21, 3), np.float32)).attrs["fps"] = 30
    items = {i["path"]: i for i in describe_h5(path)["items"]}
    assert items["g/d"]["shape"] == [3, 21, 3] and items["g/d"]["attrs"]["fps"] == 30 and items["g"]["kind"] == "group"


# ---------- loading .npy ----------

def test_npy_wholebody_is_read_with_score_channel(tmp_path):
    path = tmp_path / "a.npy"
    np.save(path, wholebody_like())
    seq = load_npy(path)
    assert seq.source == "mmpose" and seq.layout == "coco_wholebody_133" and seq.channels == ("x", "y", "score")
    assert {g: a.shape[1] for g, a in seq.groups.items()} == {"body": 17, "feet": 6, "face": 68, "left_hand": 21, "right_hand": 21}


def test_npy_with_one_person_axis_is_squeezed_and_several_people_are_refused(tmp_path):
    one, many = tmp_path / "one.npy", tmp_path / "many.npy"
    np.save(one, wholebody_like()[:, None])
    np.save(many, np.stack([wholebody_like(), wholebody_like()], axis=1))
    assert load_npy(one).n_frames == T
    with pytest.raises(AmbiguousStructure, match="2 people"):
        load_npy(many)
    assert load_npy(many, person=1).n_frames == T


def test_pickled_npy_is_refused_by_default_and_opened_only_on_request(tmp_path):
    path = tmp_path / "p.npy"
    np.save(path, np.array({"keypoints": wholebody_like()[..., :2], "keypoint_scores": wholebody_like()[..., 2]}, dtype=object), allow_pickle=True)
    with pytest.raises(PoseDataError, match="pickled"):
        load_npy(path)
    assert describe_npy(path)["loaded"] is False
    seq = load_npy(path, allow_pickle=True)
    assert seq.channels == ("x", "y", "score") and seq.layout == "coco_wholebody_133"


def test_unknown_pickled_structure_is_described_not_guessed(tmp_path):
    path = tmp_path / "p.npy"
    np.save(path, np.array({"weird": [1, 2, 3]}, dtype=object), allow_pickle=True)
    with pytest.raises(AmbiguousStructure, match="weird"):
        load_npy(path, allow_pickle=True)


def test_unknown_extension_and_corrupt_npy(tmp_path):
    (tmp_path / "a.txt").write_text("x")
    with pytest.raises(PoseDataError, match="Unsupported"):
        load_landmarks(tmp_path / "a.txt")
    (tmp_path / "bad.npy").write_bytes(b"garbage")
    with pytest.raises(PoseDataError, match="not a valid .npy"):
        load_landmarks(tmp_path / "bad.npy")
    with pytest.raises(PoseDataError, match="not a valid .npy"):
        describe_npy(tmp_path / "bad.npy")


def test_corrupt_npy_is_never_called_pickled_and_never_unpickled(tmp_path):
    import pickle

    sentinel = tmp_path / "ran.txt"

    class Evil:
        def __reduce__(self):
            return (open, (str(sentinel), "w"))

    path = tmp_path / "evil.npy"
    path.write_bytes(pickle.dumps(Evil()))      # a raw pickle with no NumPy header
    with pytest.raises(PoseDataError, match="not a valid .npy"):
        load_npy(path)
    with pytest.raises(PoseDataError, match="not a valid .npy"):
        load_npy(path, allow_pickle=True)       # even when pickles are allowed, a headerless file is not opened
    assert not sentinel.exists()                # the pickle's code never ran


# ---------- statistics ----------

def test_presence_and_zero_and_nan_are_counted_separately(tmp_path):
    arr = holistic_like()
    arr[10:20, 501:522, :2] = 0.0          # left hand missing, stored as zeros
    arr[30:40, 522:543, :2] = np.nan       # right hand missing, stored as NaN
    path = tmp_path / "a.npy"
    np.save(path, arr)
    st = sequence_stats(load_npy(path))["groups"]
    assert st["left_hand"]["present_pct"] == 75.0 and st["left_hand"]["exact_zero_point_pct"] == 25.0
    assert st["right_hand"]["present_pct"] == 75.0 and st["right_hand"]["nan_point_pct"] == 25.0


def test_units_are_guessed_from_value_range(tmp_path):
    a, b = tmp_path / "n.npy", tmp_path / "p.npy"
    np.save(a, holistic_like())
    np.save(b, wholebody_like())
    assert guess_units(load_npy(a)) == "normalized" and guess_units(load_npy(b)) == "pixels"


def test_score_channel_statistics(tmp_path):
    path = tmp_path / "a.npy"
    np.save(path, wholebody_like())
    gs = sequence_stats(load_npy(path))["groups"]["left_hand"]
    assert gs["confident_frames_pct"] == 100.0 and gs["score_range"] == [0.9, 0.9]


# ---------- comparison and checks ----------

def test_same_movement_in_two_sources_matches_when_aspect_is_given(tmp_path):
    a, b = tmp_path / "a.npy", tmp_path / "b.npy"
    np.save(a, holistic_like())
    np.save(b, wholebody_like())
    c = compare_sequences(load_npy(a), load_npy(b), aspect=1280 / 720)
    pair = c["wrist_paths"]["same_side"]["left_vs_left"]
    assert pair["corr_x"] > 0.99 and pair["corr_y"] > 0.99 and pair["median_distance_shoulder_widths"] < 0.05
    assert c["hand_detection_agreement"]["left_hand"]["both_pct"] == 100.0 and c["frame_count_equal"]


def test_frame_count_mismatch_is_reported(tmp_path):
    a, b = tmp_path / "a.npy", tmp_path / "b.npy"
    np.save(a, holistic_like(40))
    np.save(b, wholebody_like(35))
    c = compare_sequences(load_npy(a), load_npy(b))
    assert c["frame_count_equal"] is False and c["frames_compared"] == 35 and "differ" in c["warning"]


def test_hand_assignment_check_supports_correct_order_and_catches_a_swap(tmp_path):
    good, swapped = tmp_path / "g.npy", tmp_path / "s.npy"
    np.save(good, holistic_like())
    np.save(swapped, holistic_like(swap_hands=True))
    assert "supports" in verify_hand_assignment(load_npy(good))["verdict"]
    assert "SWAPPED" in verify_hand_assignment(load_npy(swapped))["verdict"]


def test_checks_say_so_when_they_cannot_run(tmp_path):
    path = tmp_path / "h.npy"
    np.save(path, np.random.default_rng(0).uniform(0, 1, (T, 21, 3)).astype(np.float32))
    seq = load_npy(path)
    assert verify_hand_assignment(seq)["checked"] is False
    assert normalized_wrists(seq) is None


# ---------- video ----------

def make_video(path, frames=12, fps=25, w=64, h=48):
    import av

    try:
        with av.open(str(path), "w") as out:
            stream = out.add_stream("mpeg4", rate=fps)
            ctx = stream.codec_context
            ctx.width, ctx.height, ctx.pix_fmt = w, h, "yuv420p"
            for i in range(frames):
                frame = av.VideoFrame.from_ndarray(np.full((h, w, 3), (i * 10) % 255, np.uint8), format="rgb24")
                for packet in stream.encode(frame):
                    out.mux(packet)
            for packet in stream.encode(None):
                out.mux(packet)
    except Exception:
        pytest.skip("no mpeg4 encoder in this PyAV build")


def test_video_info_reads_size_rate_and_frames(tmp_path):
    path = tmp_path / "v.mp4"
    make_video(path)
    info = video_info(path)
    assert info["readable"] and (info["width"], info["height"]) == (64, 48) and info["fps"] == 25 and info["frames"] == 12


def test_unreadable_video_is_reported(tmp_path):
    (tmp_path / "v.mp4").write_bytes(b"not a video")
    assert video_info(tmp_path / "v.mp4")["readable"] is False


# ---------- report and viewer on a synthetic folder ----------

@pytest.fixture
def folder(tmp_path):
    root = tmp_path / "isl500"
    root.mkdir()
    with h5py.File(root / "Hello_mediapipe.h5", "w") as f:
        f.create_dataset("landmarks", data=holistic_like())
    np.save(root / "Hello_mmpose.npy", wholebody_like())
    make_video(root / "Hello.mp4", frames=T, fps=25, w=1280 // 20, h=720 // 20)
    np.save(root / "Thanks_mmpose.npy", wholebody_like())
    return root


def test_files_are_grouped_by_sign(folder):
    found = dataset_report.discover(folder)
    assert sorted(found) == ["hello", "thanks"]
    assert [len(found["hello"][k]) for k in ("h5", "npy", "mp4")] == [1, 1, 1]


def test_report_covers_structure_stats_comparison_and_warnings(folder):
    report = dataset_report.build_report(folder, "hello", {}, False)
    s = report["signs"]["hello"]
    assert s["h5"]["loaded"]["layout"] == "mediapipe_holistic_543" and s["npy"]["loaded"]["layout"] == "coco_wholebody_133"
    assert s["comparison"]["wrist_paths"]["compared"] and s["video"]["readable"]
    assert report["incomplete_signs"] == {}      # hello has all three file types
    assert dataset_report.build_report(folder, None, {}, False)["incomplete_signs"] == {"thanks": ["h5", "mp4"]}
    text = dataset_report.render_markdown(report)
    for needle in ("## hello", "Inference:", "present %", "MediaPipe .h5 vs MMPose .npy", "Layout check", "using the video's aspect ratio"):
        assert needle in text


def test_report_survives_a_file_that_cannot_be_read(folder):
    (folder / "Hello_mediapipe.h5").write_bytes(b"corrupt")
    s = dataset_report.build_report(folder, "hello", {}, False)["signs"]["hello"]
    assert "error" in s["h5"] and "loaded" in s["npy"]
    assert "Could not be loaded" in dataset_report.render_markdown(dataset_report.build_report(folder, "hello", {}, False))


def test_report_cli_writes_files_and_fails_cleanly(folder, tmp_path, capsys):
    out = tmp_path / "out"
    assert dataset_report.main(["--root", str(folder), "--sign", "hello", "--out", str(out)]) == 0
    assert (out / "inspection_report_hello.md").exists() and json.loads((out / "inspection_report_hello.json").read_text())["signs_inspected"] == ["hello"]
    assert dataset_report.main(["--root", str(folder), "--sign", "nothing", "--out", str(out)]) == 1
    assert dataset_report.main(["--root", str(tmp_path / "missing")]) == 1


def test_viewer_embeds_real_values_and_valid_script(folder, tmp_path):
    out = tmp_path / "out"
    assert viewer.main(["--sign", "hello", "--root", str(folder), "--out", str(out)]) == 0
    html = (out / "hello_viewer.html").read_text(encoding="utf-8")
    data = json.loads(re.search(r'<script id="data" type="application/json">(.*?)</script>', html, re.S).group(1).replace("<\\/", "</"))
    assert data["fps"] == 25 and data["fpsSource"] == "video" and data["videoSrc"].endswith("Hello.mp4")
    mp = next(s for s in data["sources"] if s["source"] == "mediapipe")
    assert mp["nFrames"] == T and "face" not in [g["name"] for g in mp["groups"]]
    pose = next(g for g in mp["groups"] if g["name"] == "pose")
    expected = round(float(holistic_like()[5, 15, 0]), 4)
    assert pose["frames"][5][15 * 2] == expected      # the viewer shows the file's own number
    if shutil.which("node"):
        script = re.findall(r"<script>(.*?)</script>", html, re.S)[-1]
        (tmp_path / "s.js").write_text(script, encoding="utf-8")
        assert subprocess.run(["node", "--check", str(tmp_path / "s.js")], capture_output=True).returncode == 0


def test_viewer_refuses_ambiguous_or_missing_signs(folder, tmp_path):
    assert viewer.main(["--sign", "nothing", "--root", str(folder), "--out", str(tmp_path)]) == 1
    assert viewer.main(["--sign", "h", "--root", str(folder), "--out", str(tmp_path)]) == 1  # "h" is in hello and thanks

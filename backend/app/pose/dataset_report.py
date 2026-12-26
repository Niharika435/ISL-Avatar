"""Finds the ISL500 files, inspects them, and writes a report.

Run from the ``backend`` folder:
    python -m app.pose.dataset_report                 # every sign found
    python -m app.pose.dataset_report --sign hello    # one sign
Files are never modified. Pickled .npy files are not opened unless --allow-pickle is given.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from .compare import compare_sequences, verify_hand_assignment
from .loaders import LandmarkSequence, PoseDataError, describe_h5, describe_npy, load_landmarks
from .stats import sequence_stats
from .videoinfo import video_info

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_ROOT = PROJECT_ROOT / "data" / "isl500"
DEFAULT_OUT = PROJECT_ROOT / "docs" / "research" / "isl500"

KINDS = {".h5": "h5", ".hdf5": "h5", ".npy": "npy", ".mp4": "mp4"}
NOISE_TOKENS = {"mediapipe", "mmpose", "holistic", "landmarks", "landmark", "keypoints", "keypoint", "kp", "pose", "h5",
                "hdf5", "npy", "mp4", "video", "rgb", "wholebody"}


def sign_key(path: Path) -> str:
    """Groups files of one sign: the file name without words that name the data kind (e.g. 'mediapipe')."""
    tokens = [t for t in re.split(r"[^a-z0-9]+", path.stem.lower()) if t]
    kept = [t for t in tokens if t not in NOISE_TOKENS]
    return "_".join(kept) or path.stem.lower()


def discover(root: Path) -> dict[str, dict[str, list[Path]]]:
    found: dict[str, dict[str, list[Path]]] = {}
    for path in sorted(root.rglob("*")):
        kind = KINDS.get(path.suffix.lower())
        if path.is_file() and kind:
            found.setdefault(sign_key(path), {"h5": [], "npy": [], "mp4": []})[kind].append(path)
    return found


def _inspect_sign(files: dict[str, list[Path]], options: dict[str, Any], allow_pickle: bool) -> dict[str, Any]:
    out: dict[str, Any] = {"files": {k: [p.name for p in v] for k, v in files.items()}, "warnings": []}
    for kind in ("h5", "npy", "mp4"):
        if len(files[kind]) > 1:
            out["warnings"].append(f"{len(files[kind])} {kind} files matched this sign; only the first was inspected.")

    sequences: dict[str, LandmarkSequence] = {}
    for kind, label in (("h5", "h5"), ("npy", "npy")):
        if not files[kind]:
            out["warnings"].append(f"No .{kind} file found for this sign.")
            continue
        path = files[kind][0]
        entry: dict[str, Any] = {"file": path.name, "size_bytes": path.stat().st_size}
        try:
            entry["structure"] = describe_h5(path) if kind == "h5" else describe_npy(path, allow_pickle)
            seq = load_landmarks(path, allow_pickle=allow_pickle, **{k: v for k, v in options.items() if v is not None})
            sequences[label] = seq
            entry["loaded"] = sequence_stats(seq)
            entry["notes"] = seq.notes
            entry["hand_check"] = verify_hand_assignment(seq)
        except PoseDataError as exc:
            entry["error"] = str(exc)
        out[label] = entry

    if files["mp4"]:
        out["video"] = {"file": files["mp4"][0].name, **video_info(files["mp4"][0])}
    else:
        out["video"] = None

    video = out["video"] or {}
    aspect = video["width"] / video["height"] if video.get("readable") and video.get("height") else None
    if "h5" in sequences and "npy" in sequences:
        out["comparison"] = compare_sequences(sequences["h5"], sequences["npy"], aspect)
        out["hand_check_with_aspect"] = {k: verify_hand_assignment(sequences[k], aspect) for k in sequences}
    if video.get("readable"):
        for label, seq in sequences.items():
            if video.get("frames") and seq.n_frames != video["frames"]:
                out["warnings"].append(f"{label}: {seq.n_frames} landmark frames but the video has {video['frames']}"
                                       f"{' (estimated)' if video.get('frames_estimated') else ''}.")
    return out


def build_report(root: Path, sign: str | None, options: dict[str, Any], allow_pickle: bool) -> dict[str, Any]:
    found = discover(root)
    selected = {k: v for k, v in found.items() if not sign or sign.lower() in k}
    report: dict[str, Any] = {
        "root": str(root),
        "totals": {kind: sum(len(v[kind]) for v in found.values()) for kind in ("h5", "npy", "mp4")},
        "signs_found": sorted(found),
        "signs_inspected": sorted(selected),
        "signs": {k: _inspect_sign(v, options, allow_pickle) for k, v in selected.items()},
    }
    incomplete = {k: [kind for kind, paths in v.items() if not paths] for k, v in found.items() if any(not p for p in v.values())}
    report["incomplete_signs"] = {k: missing for k, missing in incomplete.items() if k in selected or not sign}
    return report


def render_markdown(report: dict[str, Any]) -> str:
    L: list[str] = ["# ISL500 dataset inspection", "", f"Folder: `{report['root']}`", "",
                    f"Files found: {report['totals']['h5']} .h5, {report['totals']['npy']} .npy, {report['totals']['mp4']} .mp4. "
                    f"Signs (by file name): {len(report['signs_found'])}.", ""]
    if report["incomplete_signs"]:
        L += ["Signs missing a file type: " + "; ".join(f"{k} (no {', '.join(m)})" for k, m in sorted(report["incomplete_signs"].items())), ""]
    for sign, s in report["signs"].items():
        L += [f"## {sign}", "", "Files: " + "; ".join(f"{k}: {', '.join(v) or 'none'}" for k, v in s["files"].items()), ""]
        for w in s["warnings"]:
            L.append(f"- WARNING: {w}")
        for label, title in (("h5", "MediaPipe .h5 (by file type)"), ("npy", "MMPose .npy (by file type)")):
            e = s.get(label)
            if not e:
                continue
            L += ["", f"### {title}: `{e['file']}` ({e['size_bytes']:,} bytes)", ""]
            st = e.get("structure", {})
            if st.get("format") == "hdf5":
                L += ["Contents:"] + [f"- `{i['path']}` {i['kind']}" + (f" shape {i['shape']} {i['dtype']}" if i["kind"] == "dataset" else "") for i in st["items"]]
                if st["attrs"]:
                    L.append(f"- file attributes: {st['attrs']}")
            elif st:
                L.append("Contents: " + json.dumps({k: v for k, v in st.items() if k != "format"}))
            if "error" in e:
                L += ["", f"**Could not be loaded:** {e['error']}"]
                continue
            ld = e["loaded"]
            L += ["", f"Read as `{ld['layout']}` (source {ld['source']}): {ld['frames']} frames, values {ld['channels']}, coordinates look {ld['units_guess']}"
                  + (f", fps in file {ld['fps_in_file']}" if ld["fps_in_file"] else ", no fps in file"), ""]
            for n in e["notes"]:
                L.append(f"- Inference: {n}")
            L += ["", "| group | points | present % | NaN points % | zero points % | x range | y range | confident frames % |", "|---|---|---|---|---|---|---|---|"]
            for g, gs in ld["groups"].items():
                L.append(f"| {g} | {gs['points']} | {gs['present_pct']} | {gs['nan_point_pct']} | {gs['exact_zero_point_pct']} | {gs.get('x_range', '-')} | {gs.get('y_range', '-')} | {gs.get('confident_frames_pct', '-')} |")
            hc = e["hand_check"]
            L += ["", "Layout check (hand wrist vs body wrist, no video aspect): " + (hc["verdict"] if hc["checked"] else f"not run ({hc['reason']})")
                  + (f". Distances in shoulder widths: assumed {hc['assumed_left_right_shoulder_widths']}, swapped {hc['swapped_left_right_shoulder_widths']}." if hc["checked"] else "")]
            with_aspect = s.get("hand_check_with_aspect", {}).get(label)
            if with_aspect and with_aspect["checked"]:
                L.append(f"Same check using the video's aspect ratio (more accurate for normalized coordinates): {with_aspect['verdict']}. "
                         f"Assumed {with_aspect['assumed_left_right_shoulder_widths']}, swapped {with_aspect['swapped_left_right_shoulder_widths']}.")
        v = s.get("video")
        if v:
            L += ["", f"### Video `{v['file']}`", "", (f"{v['width']}x{v['height']}, {v['frames']} frames{' (estimated)' if v['frames_estimated'] else ''}, {v['fps']} fps, "
                  f"{v['duration_seconds']} s, codec {v['codec']}" if v.get("readable") else f"Not readable: {v.get('reason')}")]
        c = s.get("comparison")
        if c:
            L += ["", "### MediaPipe .h5 vs MMPose .npy", "", f"Frames: {c['frames']} (equal: {c['frame_count_equal']})." + (f" {c['warning']}" if "warning" in c else "")]
            for side, a in c["hand_detection_agreement"].items():
                L.append(f"- {side} detected in: both {a['both_pct']}%, only .h5 {a['only_a_pct']}%, only .npy {a['only_b_pct']}%, neither {a['neither_pct']}%")
            wp = c["wrist_paths"]
            if wp["compared"]:
                L += ["", f"Wrist paths (centred on shoulders, in shoulder widths; video aspect used: {wp['aspect_used']}):", "", "| pairing | corr x | corr y | median distance |", "|---|---|---|---|"]
                for label in ("same_side", "opposite_side"):
                    for pair, m in wp[label].items():
                        L.append(f"| {label.replace('_', ' ')}: {pair.replace('_', ' ')} | {m['corr_x']} | {m['corr_y']} | {m['median_distance_shoulder_widths']} |")
            else:
                L.append(f"Wrist paths not compared: {wp['reason']}")
        L.append("")
    L += ["---", "Notes: group order inside single-array files is an assumption from each toolkit's convention and is checked above, not proven. "
          "Correlations compare paths, not whether either source is correct. Verify visually with the viewer before relying on any file."]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Inspect the ISL500 landmark files.")
    p.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    p.add_argument("--sign", help="only signs whose name contains this text, e.g. hello")
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--allow-pickle", action="store_true", help="open pickled .npy files (only if you trust them)")
    p.add_argument("--key", help="HDF5 dataset to use when a file has several")
    p.add_argument("--person", type=int, help="which person to use when files hold several")
    p.add_argument("--layout", help="force a layout name (see layouts.py)")
    args = p.parse_args(argv)

    if not args.root.is_dir():
        print(f"ERROR: folder not found: {args.root}")
        return 1
    report = build_report(args.root, args.sign, {"key": args.key, "person": args.person, "layout": args.layout}, args.allow_pickle)
    if not report["signs_inspected"]:
        print(f"ERROR: no matching signs. Signs found: {report['signs_found'][:20]}")
        return 1

    args.out.mkdir(parents=True, exist_ok=True)
    suffix = f"_{args.sign.lower()}" if args.sign else ""
    markdown = render_markdown(report)
    (args.out / f"inspection_report{suffix}.md").write_text(markdown, encoding="utf-8")
    (args.out / f"inspection_report{suffix}.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(markdown)
    print(f"\nWritten: {args.out / f'inspection_report{suffix}.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

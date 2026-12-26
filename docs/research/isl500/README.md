# ISL500 landmark research tools (PRD Phase 7: research only)

These tools READ the dataset in `data/isl500/` and never change it. Nothing here is used by the live app.

## Setup (once)
    .venv\Scripts\activate
    pip install h5py
    python -m pytest tests\backend\test_pose_tools.py -q      (expect: 30 passed)

## 1. Inspect the real files
    cd backend
    python -m app.pose.dataset_report --sign hello

Writes `docs\research\isl500\inspection_report_hello.md` (and .json). It lists every dataset inside the
files, what layout the tool inferred and on what evidence, how many frames/landmarks, how often each hand is
detected, the video's size/fps/frame count, and how MediaPipe and MMPose compare.
If a file has several datasets or people, the tool stops and lists them: re-run with `--key NAME` or `--person N`.
If a .npy holds pickled objects it is NOT opened (pickles can run code); add `--allow-pickle` only if you trust it.

## 2. Look at the real movement
    python -m app.pose.viewer --sign hello
Open `docs\research\isl500\hello_viewer.html` in Chrome or Edge. Landmarks from each file are drawn beside the
original video; "Overlay on video" draws them on top of the video. If they sit on the signer's hands, the layout
reading is right. If left/right look swapped, tick "Mirror landmarks". Add `--include-face` for face points.

## Cautions
* Layout order inside single-array files is ASSUMED from each toolkit's convention and is checked, not proven.
* Check the dataset's LICENCE before using or sharing it (PRD Section 14). `data/isl500/` is git-ignored on purpose.
* Landmarks are research data. They are not validated ISL signs and must not be shown to users as such.

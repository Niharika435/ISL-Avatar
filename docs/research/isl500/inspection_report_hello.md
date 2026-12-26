# ISL500 dataset inspection

Folder: `C:\dev\ISL-Avatar\data\isl500`

Files found: 20 .h5, 20 .npy, 5 .mp4. Signs (by file name): 20.

## hello_session101_clip021

Files: h5: Hello__session101__clip021.h5; npy: Hello__session101__clip021.npy; mp4: Hello__session101__clip021.mp4

- WARNING: h5: 160 landmark frames but the video has 172.
- WARNING: npy: 160 landmark frames but the video has 172.

### MediaPipe .h5 (by file type): `Hello__session101__clip021.h5` (21,621 bytes)

Contents:
- `intermediate` dataset shape [160, 2, 21, 3] float32
- file attributes: {'native_fps': 30.0, 'num_frames': 160, 'shape': '(160, 2, 21, 3)', 'target_fps': 30.0}

Read as `mediapipe_two_hands_21x2` (source mediapipe): 160 frames, values ['x', 'y', 'score'], coordinates look normalized, no fps in file

- Inference: Used the only numeric dataset, 'intermediate'.
- Inference: Recognized the ISL500 'intermediate' structure: (frames, 2 hand tracks, 21 landmarks, channels). Tracks are labelled hand_0 and hand_1; anatomical left/right assignment has NOT been established.
- Inference: Third value always lies in [0, 1], so it is treated as a confidence score. It could also be depth. Verify.

| group | points | present % | NaN points % | zero points % | x range | y range | confident frames % |
|---|---|---|---|---|---|---|---|
| hand_0 | 21 | 0.0 | 0.0 | 100.0 | - | - | 0.0 |
| hand_1 | 21 | 26.9 | 0.0 | 73.1 | [0.261, 0.53] | [-0.023, 0.562] | 0.0 |

Layout check (hand wrist vs body wrist, no video aspect): not run (needs body wrists, shoulders and both hand groups)

### MMPose .npy (by file type): `Hello__session101__clip021.npy` (255,488 bytes)

Contents: {"pickled": false, "shape": [160, 133, 3], "dtype": "float32"}

Read as `coco_wholebody_133` (source mmpose): 160 frames, values ['x', 'y', 'z'], coordinates look pixels, no fps in file

- Inference: Group order for coco_wholebody_133 is ASSUMED from the toolkit's usual convention (see layouts.py).
- Inference: Third value is treated as z (depth).

| group | points | present % | NaN points % | zero points % | x range | y range | confident frames % |
|---|---|---|---|---|---|---|---|
| body | 17 | 100.0 | 0.0 | 0.0 | [-31.088, 2137.114] | [-661.296, 2151.901] | - |
| feet | 6 | 100.0 | 0.0 | 0.0 | [-31.088, 2135.343] | [-81.747, 2151.901] | - |
| face | 68 | 100.0 | 0.0 | 0.0 | [1067.303, 1614.829] | [119.2, 629.349] | - |
| left_hand | 21 | 100.0 | 0.0 | 0.0 | [366.032, 2137.114] | [-687.091, 2151.901] | - |
| right_hand | 21 | 100.0 | 0.0 | 0.0 | [193.583, 1467.48] | [-462.47, 1894.512] | - |

Layout check (hand wrist vs body wrist, no video aspect): supports the assumed layout and left/right assignment. Distances in shoulder widths: assumed [0.0, 0.067], swapped [1.969, 2.062].
Same check using the video's aspect ratio (more accurate for normalized coordinates): supports the assumed layout and left/right assignment. Assumed [0.0, 0.067], swapped [1.969, 2.062].

### Video `Hello__session101__clip021.mp4`

2560x1440, 172 frames, 29.60990669436379 fps, 5.412 s, codec hevc

### MediaPipe .h5 vs MMPose .npy

Frames: [160, 160] (equal: True).
Wrist paths not compared: could not locate shoulders and wrists in both sources

---
Notes: group order inside single-array files is an assumption from each toolkit's convention and is checked above, not proven. Correlations compare paths, not whether either source is correct. Verify visually with the viewer before relying on any file.
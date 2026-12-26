"""Builds a standalone HTML page that plays real landmark data beside the original video.

Run from the ``backend`` folder:
    python -m app.pose.viewer --sign hello
Open the written .html file in Chrome or Edge. Nothing is invented: every dot is a value from the file.
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from .dataset_report import DEFAULT_OUT, DEFAULT_ROOT, discover
from .layouts import GROUP_CONNECTIONS
from .loaders import LandmarkSequence, PoseDataError, load_landmarks
from .stats import guess_units, valid_points
from .videoinfo import video_info

COLORS = {
    "pose": "#4f9dff",
    "body": "#4f9dff",
    "left_hand": "#2fbf71",
    "right_hand": "#ff9f43",
    "hand": "#2fbf71",
    "hand_0": "#2fbf71",
    "hand_1": "#ff9f43",
    "face": "#9aa3b2",
    "feet": "#b07cff",
    "all": "#4f9dff",
}


def _group_payload(name: str, arr, ndigits: int) -> dict[str, Any]:
    xy, ok = arr[..., :2], valid_points(arr)
    frames = []
    for t in range(arr.shape[0]):
        row: list[float | None] = []
        for k in range(arr.shape[1]):
            row += [round(float(xy[t, k, 0]), ndigits), round(float(xy[t, k, 1]), ndigits)] if ok[t, k] else [None, None]
        frames.append(row)
    return {"name": name, "color": COLORS.get(name, "#4f9dff"), "conn": [list(c) for c in GROUP_CONNECTIONS.get(name, ())], "frames": frames}


def source_payload(seq: LandmarkSequence, label: str, include_face: bool) -> dict[str, Any]:
    units = guess_units(seq)
    digits = 4 if units == "normalized" else 1
    return {"label": label, "source": seq.source, "layout": seq.layout, "units": units, "nFrames": seq.n_frames,
            "groups": [_group_payload(n, a, digits) for n, a in seq.groups.items() if include_face or n != "face"]}


def build_viewer_html(sources: list[dict[str, Any]], title: str, video_src: str | None, fps: float, fps_source: str) -> str:
    data = json.dumps({"title": title, "videoSrc": video_src, "fps": fps, "fpsSource": fps_source, "sources": sources}, allow_nan=False)
    return TEMPLATE.replace("__TITLE__", title.replace("<", "&lt;")).replace("__DATA__", data.replace("</", "<\\/"))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="Build a landmark + video viewer for one sign.")
    p.add_argument("--sign", required=True, help="sign name (part of the file name), e.g. hello")
    p.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    p.add_argument("--out", type=Path, default=DEFAULT_OUT)
    p.add_argument("--include-face", action="store_true", help="also draw the face points (larger file)")
    p.add_argument("--allow-pickle", action="store_true")
    p.add_argument("--key", help="HDF5 dataset to use when a file has several")
    p.add_argument("--person", type=int, help="which person to use when files hold several")
    p.add_argument("--layout", help="force a layout name (see layouts.py)")
    args = p.parse_args(argv)

    matches = {k: v for k, v in discover(args.root).items() if args.sign.lower() in k}
    if not matches:
        print(f"ERROR: no sign matching {args.sign!r} under {args.root}")
        return 1
    if len(matches) > 1:
        print(f"ERROR: {args.sign!r} matches several signs: {sorted(matches)}. Be more specific.")
        return 1
    (name, files), = matches.items()

    options = {k: v for k, v in {"key": args.key, "person": args.person, "layout": args.layout}.items() if v is not None}
    sources, loaded = [], []
    for kind, label in (("h5", "MediaPipe (.h5)"), ("npy", "MMPose (.npy)")):
        if not files[kind]:
            print(f"Note: no .{kind} file for {name}.")
            continue
        try:
            seq = load_landmarks(files[kind][0], allow_pickle=args.allow_pickle, **options)
        except PoseDataError as exc:
            print(f"Could not load {files[kind][0].name}: {exc}")
            continue
        loaded.append(seq)
        sources.append(source_payload(seq, label, args.include_face))
    if not sources:
        print("ERROR: nothing could be loaded. Run dataset_report first to see why.")
        return 1

    video_path = files["mp4"][0] if files["mp4"] else None
    info = video_info(video_path) if video_path else {}
    if info.get("readable") and info.get("fps"):
        fps, fps_source = info["fps"], "video"
    elif next((s.fps for s in loaded if s.fps), None):
        fps, fps_source = next(s.fps for s in loaded if s.fps), "landmark file"
    else:
        fps, fps_source = 30.0, "ASSUMED 30 (no fps found)"

    args.out.mkdir(parents=True, exist_ok=True)
    target = args.out / f"{name}_viewer.html"
    rel = os.path.relpath(video_path, args.out).replace("\\", "/") if video_path else None
    target.write_text(build_viewer_html(sources, f"ISL500: {name}", rel, fps, fps_source), encoding="utf-8")
    print(f"Written: {target}\nSources: {[s['label'] for s in sources]} | video: {rel} | fps {fps} ({fps_source})")
    return 0


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<style>
 body{font-family:system-ui,sans-serif;margin:0;padding:12px;background:#10131a;color:#e6e9f2;font-size:16px}
 h1{font-size:1.2rem;margin:0 0 8px}
 #stage{display:flex;flex-wrap:wrap;gap:12px;align-items:flex-start}
 .panel{background:#1b2030;border-radius:8px;padding:8px}
 .panel h2{font-size:1rem;margin:0 0 6px}
 #videoWrap{position:relative;display:inline-block}
 #video{max-width:420px;max-height:420px;display:block}
 #overlay{position:absolute;left:0;top:0;pointer-events:none}
 #controls{margin:10px 0;display:flex;flex-wrap:wrap;gap:12px;align-items:center}
 button,select,input{font-size:1rem}
 #slider{width:min(560px,90vw)}
 #info{font-size:.95rem;color:#b8bdc9}
 label{margin-right:8px}
 .swatch{display:inline-block;width:.8em;height:.8em;border-radius:50%;margin-right:4px}
</style></head><body>
<h1>__TITLE__</h1>
<p id="info"></p>
<div id="controls">
 <button id="play">Play</button>
 <input id="slider" type="range" min="0" max="0" value="0" aria-label="Frame">
 <span id="frameLabel"></span>
 <label>Speed <select id="speed"><option value="0.25">0.25x</option><option value="0.5">0.5x</option><option value="1" selected>1x</option></select></label>
 <label><input id="mirror" type="checkbox"> Mirror landmarks</label>
 <label id="overlayWrap"><input id="overlayOn" type="checkbox" checked> Overlay on video: <select id="overlaySource"></select></label>
</div>
<div id="layers"></div>
<div id="stage"></div>
<script id="data" type="application/json">__DATA__</script>
<script>
(function () {
  var D = JSON.parse(document.getElementById('data').textContent);
  var stage = document.getElementById('stage'), layersEl = document.getElementById('layers');
  var slider = document.getElementById('slider'), playBtn = document.getElementById('play');
  var frameLabel = document.getElementById('frameLabel'), info = document.getElementById('info');
  var mirrorBox = document.getElementById('mirror'), speedSel = document.getElementById('speed');
  var overlayOn = document.getElementById('overlayOn'), overlaySel = document.getElementById('overlaySource');
  var N = 0, fps = D.fps || 30, frame = 0, playing = false, rate = 1, lastTs = 0, video = null, overlay = null;
  var visible = {}, panels = [];

  D.sources.forEach(function (s) { N = Math.max(N, s.nFrames); });
  slider.max = String(Math.max(N - 1, 0));
  info.textContent = 'Frame-to-time mapping uses ' + fps + ' fps (from: ' + D.fpsSource + '). ' +
    D.sources.map(function (s) { return s.label + ': ' + s.nFrames + ' frames, layout ' + s.layout + ', coordinates look ' + s.units; }).join(' | ') +
    (D.videoSrc ? '' : ' | No video file found.');

  function bounds(src) {
    var b = { x0: Infinity, x1: -Infinity, y0: Infinity, y1: -Infinity };
    src.groups.forEach(function (g) {
      g.frames.forEach(function (f) {
        for (var k = 0; k + 1 < f.length; k += 2) {
          if (f[k] === null) continue;
          if (f[k] < b.x0) b.x0 = f[k]; if (f[k] > b.x1) b.x1 = f[k];
          if (f[k + 1] < b.y0) b.y0 = f[k + 1]; if (f[k + 1] > b.y1) b.y1 = f[k + 1];
        }
      });
    });
    if (!isFinite(b.x0)) b = { x0: 0, x1: 1, y0: 0, y1: 1 };
    return b;
  }

  function drawSkeleton(ctx, src, i, mapX, mapY, lineW, dotR) {
    src.groups.forEach(function (g) {
      if (!visible[g.name]) return;
      var f = g.frames[Math.min(i, g.frames.length - 1)];
      if (!f) return;
      ctx.strokeStyle = g.color; ctx.fillStyle = g.color; ctx.lineWidth = lineW;
      g.conn.forEach(function (c) {
        var a = c[0] * 2, b = c[1] * 2;
        if (f[a] === null || f[b] === null || f[a] === undefined || f[b] === undefined) return;
        ctx.beginPath(); ctx.moveTo(mapX(f[a]), mapY(f[a + 1])); ctx.lineTo(mapX(f[b]), mapY(f[b + 1])); ctx.stroke();
      });
      for (var k = 0; k + 1 < f.length; k += 2) {
        if (f[k] === null) continue;
        ctx.beginPath(); ctx.arc(mapX(f[k]), mapY(f[k + 1]), dotR, 0, 6.2832); ctx.fill();
      }
    });
  }

  function drawPanel(p, i) {
    var cv = p.canvas, ctx = cv.getContext('2d'), b = p.bounds, pad = 20;
    ctx.clearRect(0, 0, cv.width, cv.height);
    var w = (b.x1 - b.x0) || 1, h = (b.y1 - b.y0) || 1;
    var sc = Math.min((cv.width - 2 * pad) / w, (cv.height - 2 * pad) / h);
    var ox = pad + ((cv.width - 2 * pad) - w * sc) / 2, oy = pad + ((cv.height - 2 * pad) - h * sc) / 2;
    var mx = function (x) { return ((mirrorBox.checked ? (b.x1 - x) : (x - b.x0)) * sc) + ox; };
    var my = function (y) { return (y - b.y0) * sc + oy; };
    drawSkeleton(ctx, p.src, i, mx, my, 2, 3);
    ctx.fillStyle = '#b8bdc9'; ctx.font = '13px system-ui';
    ctx.fillText(i >= p.src.nFrames ? 'no data for this frame' : 'frame ' + i + ' of ' + p.src.nFrames, 8, 14);
  }

  function drawOverlay(i) {
    if (!overlay || !video) return;
    var ctx = overlay.getContext('2d');
    overlay.width = video.clientWidth; overlay.height = video.clientHeight;
    ctx.clearRect(0, 0, overlay.width, overlay.height);
    if (!overlayOn.checked || !video.videoWidth) return;
    var src = D.sources[Number(overlaySel.value)];
    var kx = src.units === 'normalized' ? overlay.width : overlay.width / video.videoWidth;
    var ky = src.units === 'normalized' ? overlay.height : overlay.height / video.videoHeight;
    var mx = function (x) { return mirrorBox.checked ? overlay.width - x * kx : x * kx; };
    var my = function (y) { return y * ky; };
    drawSkeleton(ctx, src, i, mx, my, 2, 3);
  }

  function render() {
    slider.value = String(frame);
    frameLabel.textContent = 'frame ' + frame + ' / ' + Math.max(N - 1, 0) + '  (' + (frame / fps).toFixed(2) + ' s)';
    panels.forEach(function (p) { drawPanel(p, frame); });
    drawOverlay(frame);
  }

  function tick(ts) {
    if (video && D.videoSrc && !video.paused) {
      frame = Math.min(Math.max(N - 1, 0), Math.round(video.currentTime * fps));
    } else if (playing && !D.videoSrc) {
      if (lastTs) frame += (ts - lastTs) / 1000 * fps * rate;
      if (frame >= N) frame = 0;
      frame = Math.floor(frame);
    }
    lastTs = ts;
    render();
    requestAnimationFrame(tick);
  }

  // layers
  var names = [];
  D.sources.forEach(function (s) { s.groups.forEach(function (g) { if (names.indexOf(g.name) < 0) names.push(g.name); }); });
  names.forEach(function (n) {
    visible[n] = true;
    var lab = document.createElement('label'), cb = document.createElement('input'), sw = document.createElement('span');
    cb.type = 'checkbox'; cb.checked = true; cb.addEventListener('change', function () { visible[n] = cb.checked; render(); });
    sw.className = 'swatch'; sw.style.background = '#888';
    lab.appendChild(cb); lab.appendChild(sw); lab.appendChild(document.createTextNode(n));
    layersEl.appendChild(lab);
  });

  // landmark panels
  D.sources.forEach(function (s, idx) {
    var box = document.createElement('div'), h = document.createElement('h2'), cv = document.createElement('canvas');
    box.className = 'panel'; h.textContent = s.label; cv.width = 360; cv.height = 480;
    box.appendChild(h); box.appendChild(cv); stage.appendChild(box);
    panels.push({ src: s, canvas: cv, bounds: bounds(s) });
    var opt = document.createElement('option'); opt.value = String(idx); opt.textContent = s.label; overlaySel.appendChild(opt);
  });

  // video
  if (D.videoSrc) {
    var box = document.createElement('div'), h = document.createElement('h2'), wrap = document.createElement('div');
    box.className = 'panel'; h.textContent = 'Original video'; wrap.id = 'videoWrap';
    video = document.createElement('video'); video.id = 'video'; video.src = D.videoSrc; video.controls = false; video.muted = true; video.playsInline = true;
    overlay = document.createElement('canvas'); overlay.id = 'overlay';
    wrap.appendChild(video); wrap.appendChild(overlay); box.appendChild(h); box.appendChild(wrap); stage.insertBefore(box, stage.firstChild);
    video.addEventListener('loadedmetadata', render);
    video.addEventListener('ended', function () { playBtn.textContent = 'Play'; });
  } else {
    document.getElementById('overlayWrap').style.display = 'none';
  }

  playBtn.addEventListener('click', function () {
    if (video && D.videoSrc) {
      if (video.paused) { video.playbackRate = rate; video.play(); playBtn.textContent = 'Pause'; } else { video.pause(); playBtn.textContent = 'Play'; }
    } else { playing = !playing; playBtn.textContent = playing ? 'Pause' : 'Play'; }
  });
  slider.addEventListener('input', function () {
    frame = Number(slider.value);
    if (video && D.videoSrc) video.currentTime = frame / fps;
    render();
  });
  speedSel.addEventListener('change', function () { rate = Number(speedSel.value); if (video) video.playbackRate = rate; });
  [mirrorBox, overlayOn, overlaySel].forEach(function (el) { el.addEventListener('change', render); });

  render();
  requestAnimationFrame(tick);
})();
</script></body></html>
"""

if __name__ == "__main__":
    sys.exit(main())

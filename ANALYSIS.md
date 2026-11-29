# Analysis (Unmodified Baseline)

## Environment
- OS/CPU: Arch Linux, Intel Core i7-10610U (4C/8T @ 1.80GHz), 30 GB RAM, CPU-only (`CUDA_VISIBLE_DEVICES=""`)
- Python: 3.12.16 (`.venv`), `onnxruntime==1.31.1`, `onnx==1.23.2`, `opencv-python-headless==4.14.0.94`, `numpy==2.3.5`, `psutil==7.2.2`

## Data Flow & Entrypoints
- `run.py`: parses `--source`, `--config`, `--out`; loads `config.json`, initializes `Detector`, `Embedder`, `Store`, `Pipeline`, `VideoSource`, runs `vcount.pipeline.run()`, writes `out/metrics.json`.
- `vcount/source.py`: `VideoSource` wraps `cv2.VideoCapture` (file or `rtsp://`). `Prefetcher` reads frames in a background thread into a `queue.Queue(maxsize=48)`.
- `vcount/pipeline.py`: `Pipeline.process(frame, t)` skips frames via `(frame_idx - 1) % detection_frame_skip`. On active frames:
  1. `Detector.detect(frame)` (YOLOv8n-face ONNX, 640x640, `INTER_AREA` resize). If 0 detections, runs `detect()` a second time on horizontally flipped frame (`unmirror`).
  2. `Tracker.update(dets, t)` (greedy IoU matching, `max_age_s=1.0`).
  3. For every `matched + new` track: `align_face` -> `face_quality` -> `Embedder.embed` (ArcFace `w600k_mbf`) -> `Gallery.match` -> `Visits.seen` -> `Store.add_event` + `Store.save_frame`.
  4. `Visits.expire(t)` -> `Store.add_event` + `Store.save_frame`, then `Store.flush()`.
- `eval.py`: runs `run.py` as a subprocess, measures FPS, p50/p95/max latency, CPU-s, RSS, and validates `events.jsonl` / `visitors.db` / `events.log` / crops.

## Suspected Bottlenecks
1. **Detector session recreated per frame (`vcount/detector.py:51`)**: `ort.InferenceSession(self.model_path, ...)` is instantiated inside `detect()` on every single call!
2. **Double detection on empty frames (`vcount/pipeline.py:61`)**: `unmirror` runs a full second YOLO inference whenever `dets` is empty.
3. **Redundant recognition on every matched track (`vcount/pipeline.py:70-71`)**: `align_face` + `Embedder.embed` runs on every tracked face every detection frame, even when `tr.face_id` is already known with high confidence.
4. **No `grab()` on skipped frames**: `Prefetcher` decodes every frame with `VideoCapture.read()` even when `detection_frame_skip > 1`.
5. **Unbatched embedding & per-frame allocations**: `Embedder.embed` runs batch=1; `crop_face` copies arrays even when not needed; ORT/OpenCV thread counts default to 0.
6. **Synchronous I/O & crash risk**: `Store.save_frame` / `flush()` runs inline in the hot loop; non-atomic crop writes and SQLite/log writes can desync on `kill -9`.

## Risks
- Changing `unmirror` or frame skipping without tracker bridging can shift entry/exit timestamps > ±0.5s or miss brief side-profile faces.
- Skipping re-embedding on matched tracks could miss ID switches if tracks cross; must keep a low-confidence/quality re-check or periodic refresh.

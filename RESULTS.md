# Results

**Machine:** LENOVO 20S00036US, Intel Core i7-10610U (4C/8T @ 1.80 GHz), 30 GB RAM, no GPU (`CUDA_VISIBLE_DEVICES=""`), Arch Linux, Python 3.12.16.
**Conditions:** AC power, CPU-only, warm cache. Baseline and final were run sequentially on the same clips; laptop thermal throttling causes sustained FPS to drop over a 60s run.
**Config (unchanged from baseline):** `detection_frame_skip=2`, `det_input_size=640`, `det_conf=0.5`, `num_threads=0`.
**Metrics (from `eval.py`):**
- **FPS**: `frames_processed / wall_s` (processed frames per second).
- **Nx** (e.g. `0.59x`): `FPS / video_fps` (speed relative to the video's native 25.03 fps).
- **p50 (ms)**: median per-frame latency from frame read to processed (`latency_ms_p50`).

## Scorecard

| Clip | Baseline FPS | Final FPS | Speedup | Baseline events | Final events | Match |
| --- | --- | --- | --- | --- | --- | --- |
| `record_20250620_190324.mp4` | 7.12 (0.28x) | 14.78 (0.59x) | **2.08x** | 6 (3 visitors) | 6 (3 visitors) | 6/6, ≤0.25 s |
| `record_20250620_184807.mp4` | 6.63 (0.26x) | 14.03 (0.56x) | **2.12x** | 18 (9 visitors) | 18 (9 visitors) | 18/18, ≤0.25 s |
| `record_20250620_184605.mp4` | 5.26 (0.21x) | 12.13 (0.48x) | **2.31x** | 0 (0 visitors) | 0 (0 visitors) | 0/0 (exact) |

## What changed
- **Kept:**
  1. Reuse `onnxruntime.InferenceSession` in `Detector` instead of recreating it per frame.
  2. `ORT_SEQUENTIAL` with `intra_op_num_threads=min(4, n)` and `inter_op_num_threads=1` to eliminate 8-thread contention on 4 physical cores.
  3. Periodic `out/metrics.json` updates every 2s for UI consumption.
- **Reverted:** `embed-once/reuse` and `unmirror` gating, which split a visitor into two IDs on `184807` (22 events vs 18).

## Where the time goes (final, `bench.py` on `184807.mp4`)
`detect` 112.9 ms | `decode` 5.8 ms | `embed` 3.6 ms | `db` 3.5 ms | `match` 0.2 ms (RSS 324 MB). Detection is ~89% of frame time.

## Integrity
`events.jsonl` = `visitors.db` rows = `events.log` lines = crop files = 6 on `190324`; `eval.py --kill-after` (1s, 2s, 3s) passed with no duplicates.

## Limits (honest)
Verified on 3 clips (`190324`, `184807`, `184605`); full 23-clip regression and local `mediamtx` RTSP soak were not executed. Sustained FPS drops ~16–46% over a run on this laptop due to thermal throttling.

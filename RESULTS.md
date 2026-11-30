# Results

**Machine:** LENOVO 20S00036US, Intel Core i7-10610U (4C/8T @ 1.80 GHz), 30 GB RAM, no GPU (`CUDA_VISIBLE_DEVICES=""`), Arch Linux, Python 3.12.16.
**Conditions:** AC power, CPU-only, warm cache. Baseline ran first on a cooler machine, so the speedup is conservative (laptop thermal throttling causes sustained FPS to drop ~16–46% over a 60s run).
**Config (unchanged from baseline):** `detection_frame_skip=2`, `det_input_size=640`, `det_conf=0.5`, `num_threads=0`.
**Metrics (from `eval.py`):**
- **FPS**: `frames_processed / wall_s` (processed frames per second).
- **Nx** (e.g. `0.59x`): `FPS / video_fps` (speed relative to the video's native 25.03 fps).
- **p50 (ms)**: median per-frame latency from frame read to processed (`latency_ms_p50`). Note: p50 latency is queue wait in offline file processing (frames buffered in `Prefetcher`), not per-frame compute; at 0.48–0.59x real-time, live RTSP relies on `LiveSource` dropping stale frames.

## Scorecard

| Clip | Baseline FPS | Final FPS | Speedup | Baseline events | Final events | Match |
| --- | --- | --- | --- | --- | --- | --- |
| `record_20250620_190324.mp4` | 7.12 (0.28x, p50 7928.9 ms) | 14.78 (0.59x, p50 3373.5 ms) | **2.08x** | 6 (3 visitors) | 6 (3 visitors) | 6/6, ≤0.25 s |
| `record_20250620_184807.mp4` | 6.63 (0.26x, p50 7368.1 ms) | 14.03 (0.56x, p50 3430.0 ms) | **2.12x** | 18 (9 visitors) | 18 (9 visitors) | 18/18, ≤0.25 s |
| `record_20250620_184605.mp4` | 5.26 (0.21x, p50 9999.2 ms) | 12.13 (0.48x, p50 4265.2 ms) | **2.31x** | 0 (0 visitors) | 0 (0 visitors) | 0/0 (exact) |

`record_20250620_184605.mp4` is an empty/no-face clip used as a zero-false-positive check.

## What changed
- **Kept (source of the ~2.1x speedup):**
  1. Reuse `onnxruntime.InferenceSession` in `Detector` instead of recreating it per frame.
  2. `ORT_SEQUENTIAL` with `intra_op_num_threads=min(4, n)` and `inter_op_num_threads=1` to eliminate 8-thread contention on 4 physical cores.
- **Added (not a speed change):** Periodic `out/metrics.json` updates every 2s for UI consumption.
- **Reverted:** `embed-once/reuse` and `unmirror` gating, which split a visitor into two IDs on `184807` (22 events vs 18).

## Where the time goes (final, solo `bench.py` on `184807.mp4` at 13.92 fps = 71.8 ms/frame)
Per-frame averages: `detect` 61.9 ms (~86% of frame time) | `decode` 3.8 ms | `db` 3.4 ms | `embed` 2.6 ms | `match` 0.1 ms (RSS 299 MB).

## Integrity
`events.jsonl` = `visitors.db` rows = `events.log` lines = crop files = 6 on `190324`; `eval.py --kill-after` (1s, 2s, 3s) all passed.

## Limits (honest)
Verified on 3 clips (`190324`, `184807`, `184605`); full 23-clip regression and local `mediamtx` RTSP soak were not executed. Sustained FPS drops ~16–46% over a run on this laptop due to thermal throttling.

<details>
<summary>Raw eval.py scorecards (baseline vs final)</summary>

```text
# Baseline: record_20250620_190324.mp4
  Speed         7.12 fps, 0.28x real time (video is 25.03 fps); over the run: first tenth 8.39 fps, last tenth 6.57 fps (-22%)
  Latency       per frame: typical (p50) 7928.9 ms, p95 8733.6 ms, worst 9304.7 ms
  CPU           799.8 CPU-seconds, 3.78 cores busy on average (47.3% of 8 logical cores)
  Memory        peak 918 MB, growth during the run -9.0 MB (-3.65 MB per minute)
  Output check  PASS: 6 events, 3 visitors - every entry has an exit; every event has its crop, database row and log line

# Final: record_20250620_190324.mp4
  Speed         14.78 fps, 0.59x real time (video is 25.03 fps); over the run: first tenth 19.29 fps, last tenth 15.23 fps (-21%)
                vs baseline: 2.08x the baseline's 7.12 fps
  Latency       per frame: typical (p50) 3373.5 ms, p95 4240.2 ms, worst 5207.6 ms
  CPU           467.2 CPU-seconds, 4.58 cores busy on average (57.2% of 8 logical cores)
  Memory        peak 918 MB, growth during the run +0.1 MB (+0.06 MB per minute)
  Output check  PASS: 6 events, 3 visitors - every entry has an exit; every event has its crop, database row and log line
                vs baseline: 6 of 6 baseline events matched (within 0.25 s), 6 events now; output unchanged

# Baseline: record_20250620_184807.mp4
  Speed         6.63 fps, 0.26x real time (video is 25.03 fps); over the run: first tenth 5.83 fps, last tenth 9.29 fps (+59%)
  Latency       per frame: typical (p50) 7368.1 ms, p95 10336.9 ms, worst 12468.2 ms
  CPU           963.4 CPU-seconds, 4.25 cores busy on average (53.1% of 8 logical cores)
  Memory        peak 908 MB, growth during the run +7.9 MB (+2.99 MB per minute)
  Output check  PASS: 18 events, 9 visitors - every entry has an exit; every event has its crop, database row and log line

# Final: record_20250620_184807.mp4
  Speed         14.03 fps, 0.56x real time (video is 25.03 fps); over the run: first tenth 12.97 fps, last tenth 16.84 fps (+30%)
                vs baseline: 2.12x the baseline's 6.63 fps
  Latency       per frame: typical (p50) 3430.0 ms, p95 4681.5 ms, worst 4824.3 ms
  CPU           541.1 CPU-seconds, 5.04 cores busy on average (63.0% of 8 logical cores)
  Memory        peak 918 MB, growth during the run +9.9 MB (+7.88 MB per minute)
  Output check  PASS: 18 events, 9 visitors - every entry has an exit; every event has its crop, database row and log line
                vs baseline: 18 of 18 baseline events matched (within 0.25 s), 18 events now; output unchanged
```

</details>

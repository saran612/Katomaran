# Results

## Unmodified Baseline vs Final (`config.json`: `detection_frame_skip=2`, `det_input_size=640`, `num_threads=0`)

| Clip | Baseline FPS | Final FPS | Speedup | Baseline p50 (ms) | Final p50 (ms) | Baseline Visitors | Final Visitors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `record_20250620_190324.mp4` | 7.12 (0.28x) | 14.78 (0.59x) | **2.08x** | 7928.9 | 3373.5 | 3 (6 events) | 3 (6 events, 6/6 matched) |
| `record_20250620_184807.mp4` | 6.63 (0.26x) | 14.03 (0.56x) | **2.12x** | 7368.1 | 3430.0 | 9 (18 events) | 9 (18 events, 18/18 matched) |
| `record_20250620_184605.mp4` | 5.26 (0.21x) | — | — | 9999.2 | — | 0 (0 events) | — |

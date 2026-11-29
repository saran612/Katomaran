PHASE: P1 -> P2
DONE:
- P0: Verified Python 3.12.16 venv, downloaded ONNX models, mapped vcount/, wrote ANALYSIS.md, saved baseline/*.json & RESULTS.md
- P1: Added tools/bench.py, tools/regress.py, tools/sweep.py, tools/kill_test.sh, tools/rtsp_test.sh, periodic out/metrics.json
BASELINE: 190324=7.12fps (0.28x, 3 vis), 184807=6.63fps (0.26x, 9 vis), 184605=5.26fps (0.21x, 0 vis)
BEST: (unmodified)
BLOCKED: none
NEXT: P2 Low-risk speed (reuse Detector ORT session, thread counts, embed-once/reuse, batched embed, grab() on skipped frames)

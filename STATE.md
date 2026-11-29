PHASE: P0 -> P1
DONE:
- P0: Verified Python 3.12.16 venv, downloaded ONNX models, mapped vcount/, wrote ANALYSIS.md
- P0: Ran unmodified baseline on 3 clips (184605, 190324, 184807), saved baseline/*.json & RESULTS.md
BASELINE: 190324=7.12fps (0.28x, 3 vis), 184807=6.63fps (0.26x, 9 vis), 184605=5.26fps (0.21x, 0 vis)
BEST: (unmodified)
BLOCKED: none
NEXT: P1 Harness (tools/bench.py, tools/regress.py, tools/sweep.py, tools/kill_test.sh, tools/rtsp_test.sh, out/metrics.json)

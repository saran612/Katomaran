#!/usr/bin/env bash
set -euo pipefail

PY="${1:-.venv/bin/python}"
VIDEO="${2:-data/record_20250620_190324.mp4}"
DURATION="${3:-15}"

if ! command -v ffmpeg >/dev/null 2>&1; then
    echo "SKIP: ffmpeg not found"
    exit 0
fi

if ! command -v mediamtx >/dev/null 2>&1; then
    echo "SKIP: mediamtx not found (install mediamtx for local RTSP test)"
    exit 0
fi

OUT="out_rtsp_test"
rm -rf "$OUT"

mediamtx >/dev/null 2>&1 &
MTX_PID=$!
trap 'kill $MTX_PID $FF_PID 2>/dev/null || true' EXIT
sleep 1

ffmpeg -re -stream_loop -1 -i "$VIDEO" -c copy -f rtsp rtsp://127.0.0.1:8554/test >/dev/null 2>&1 &
FF_PID=$!
sleep 2

timeout "$DURATION" "$PY" run.py --source rtsp://127.0.0.1:8554/test --config config.json --out "$OUT" || true
echo "RTSP_TEST DONE (out=$OUT)"

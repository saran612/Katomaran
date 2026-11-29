#!/usr/bin/env bash
set -euo pipefail

PY="${1:-.venv/bin/python}"
VIDEO="${2:-data/record_20250620_190324.mp4}"
OUT="out_kill_test"
rm -rf "$OUT"

echo "[kill_test] Starting run.py on $VIDEO..."
CUDA_VISIBLE_DEVICES="" "$PY" run.py --source "$VIDEO" --config config.json --out "$OUT" &
PID=$!

# Wait until at least 1 event is written or 15s max
for _ in $(seq 1 30); do
    if [ -f "$OUT/events.jsonl" ] && [ -s "$OUT/events.jsonl" ]; then
        break
    fi
    sleep 0.5
done

echo "[kill_test] Sending SIGKILL (-9) to PID $PID..."
kill -9 "$PID" 2>/dev/null || true
wait "$PID" 2>/dev/null || true

echo "[kill_test] Restarting run.py into $OUT..."
CUDA_VISIBLE_DEVICES="" "$PY" run.py --source "$VIDEO" --config config.json --out "$OUT"

echo "[kill_test] Verifying consistency..."
CUDA_VISIBLE_DEVICES="" "$PY" - << 'EOF'
import json, sqlite3, sys
from pathlib import Path

out = Path("out_kill_test")
events_jsonl = [json.loads(l) for l in (out / "events.jsonl").read_text().splitlines() if l.strip()]
log_lines = [l for l in (out / "events.log").read_text().splitlines() if "EVENT " in l]
db = sqlite3.connect(out / "visitors.db")
db_rows = db.execute("SELECT face_id, event, video_time_s, crop_path FROM events").fetchall()
db.close()

crops_ok = all((out / e["crop"]).exists() for e in events_jsonl)
keys = [(e["face_id"], e["event"], round(e["video_time_s"], 3)) for e in events_jsonl]
no_dups = len(keys) == len(set(keys))

print(f"jsonl={len(events_jsonl)} db={len(db_rows)} log={len(log_lines)} crops_ok={crops_ok} no_dups={no_dups}")
if not (len(events_jsonl) == len(db_rows) == len(log_lines) and crops_ok and no_dups):
    sys.exit(1)
print("KILL_TEST PASS")
EOF

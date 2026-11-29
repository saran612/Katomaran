"""Compare out/events.jsonl against baseline events.jsonl: counts, unique IDs, time <= ±0.5s, crop exists."""
import argparse
import json
import sys
from pathlib import Path


def load_events(path):
    p = Path(path)
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True, help="output dir containing events.jsonl")
    ap.add_argument("--baseline", required=True, help="baseline events.jsonl path")
    ap.add_argument("--tol", type=float, default=0.5, help="time tolerance in seconds")
    args = ap.parse_args()

    out_dir = Path(args.out)
    got = load_events(out_dir / "events.jsonl")
    ref = load_events(args.baseline)

    got_entries = [e for e in got if e["event"] == "entry"]
    got_exits = [e for e in got if e["event"] == "exit"]
    ref_entries = [e for e in ref if e["event"] == "entry"]
    ref_exits = [e for e in ref if e["event"] == "exit"]

    got_ids = {e["face_id"] for e in got}
    ref_ids = {e["face_id"] for e in ref}

    errs = []
    if len(got_entries) != len(ref_entries) or len(got_exits) != len(ref_exits):
        errs.append(f"counts got=({len(got_entries)}e/{len(got_exits)}x) ref=({len(ref_entries)}e/{len(ref_exits)}x)")
    if len(got_ids) != len(ref_ids):
        errs.append(f"unique_ids got={len(got_ids)} ref={len(ref_ids)}")

    missing_crops = [e["crop"] for e in got if not (out_dir / e["crop"]).exists()]
    if missing_crops:
        errs.append(f"missing_crops={len(missing_crops)}")

    # Match events by (event_type, order) within tolerance if counts match
    if len(got_entries) == len(ref_entries) and len(got_exits) == len(ref_exits):
        for kind, g_list, r_list in [("entry", got_entries, ref_entries), ("exit", got_exits, ref_exits)]:
            g_sorted = sorted(g_list, key=lambda x: x["video_time_s"])
            r_sorted = sorted(r_list, key=lambda x: x["video_time_s"])
            for g, r in zip(g_sorted, r_sorted):
                dt = abs(g["video_time_s"] - r["video_time_s"])
                if dt > args.tol:
                    errs.append(f"{kind} dt={dt:.2f}s > {args.tol}s (got={g['video_time_s']:.2f} ref={r['video_time_s']:.2f})")
                    break

    if errs:
        print(f"REGRESS FAIL: {'; '.join(errs)}")
        sys.exit(1)
    print(f"REGRESS PASS: {len(got_entries)} entries, {len(got_exits)} exits, {len(got_ids)} unique IDs, all crops ok (tol={args.tol}s)")
    sys.exit(0)


if __name__ == "__main__":
    main()

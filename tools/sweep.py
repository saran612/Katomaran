"""Config grid sweep across >=5 varied videos: outputs table of speed vs regress result."""
import argparse
import itertools
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--videos", nargs="+", default=[
        "data/record_20250620_190324.mp4",
        "data/record_20250620_184807.mp4",
        "data/record_20250620_184605.mp4",
        "data/record_20250620_190525.mp4",
        "data/record_20250620_191129.mp4",
    ])
    ap.add_argument("--skips", nargs="+", type=int, default=[2, 3, 4])
    ap.add_argument("--sizes", nargs="+", type=int, default=[640, 480, 320])
    ap.add_argument("--confs", nargs="+", type=float, default=[0.4, 0.5])
    args = ap.parse_args()

    base_cfg = json.loads(Path(args.config).read_text())
    py = sys.executable

    print(f"{'skip':>4} {'size':>4} {'conf':>5} | {'avg_fps':>7} | {'regress'}")
    print("-" * 45)
    for skip, size, conf in itertools.product(args.skips, args.sizes, args.confs):
        cfg = dict(base_cfg)
        cfg["detection_frame_skip"] = skip
        cfg["det_input_size"] = size
        cfg["det_conf"] = conf
        # Resolve model paths relative to repo root
        cfg["models"] = {k: str(Path(v).resolve()) for k, v in base_cfg["models"].items()}

        with tempfile.TemporaryDirectory() as tmp:
            cfg_path = Path(tmp) / "cfg.json"
            cfg_path.write_text(json.dumps(cfg))
            fps_list = []
            all_pass = True
            for v in args.videos:
                vpath = Path(v)
                out_dir = Path(tmp) / vpath.stem
                t0 = time.perf_counter()
                r = subprocess.run(
                    [py, "run.py", "--source", str(vpath), "--config", str(cfg_path), "--out", str(out_dir)],
                    capture_output=True, text=True
                )
                dt = time.perf_counter() - t0
                if r.returncode != 0:
                    all_pass = False
                    continue
                m = json.loads((out_dir / "metrics.json").read_text())
                fps_list.append(m.get("fps", 0.0))
                # Check baseline if available
                stem_id = vpath.stem.split("_")[-1]
                base_ev = Path("baseline") / f"{stem_id}.events.jsonl"
                if base_ev.exists():
                    reg = subprocess.run([py, "tools/regress.py", "--out", str(out_dir), "--baseline", str(base_ev)], capture_output=True)
                    if reg.returncode != 0:
                        all_pass = False
            avg_fps = sum(fps_list) / len(fps_list) if fps_list else 0.0
            print(f"{skip:>4} {size:>4} {conf:>5.2f} | {avg_fps:>7.2f} | {'PASS' if all_pass else 'FAIL'}")


if __name__ == "__main__":
    main()

"""Per-stage benchmark for vcount pipeline (decode, detect, track, embed, match, crop_io, db)."""
import argparse
import os
import shutil
import time
from pathlib import Path

import psutil

from run import load_config
from vcount.align import align_face, face_quality
from vcount.models import load_models
from vcount.pipeline import Pipeline, crop_face, unmirror
from vcount.source import open_source
from vcount.store import Store


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", required=True)
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--out", default="out_bench")
    args = ap.parse_args()

    out_dir = Path(args.out)
    if out_dir.exists():
        shutil.rmtree(out_dir)

    cfg = load_config(args.config)
    store = Store(str(out_dir))
    detector, embedder = load_models(cfg)
    pipeline = Pipeline(cfg, detector, embedder, store)
    source = open_source(args.source)

    timers = {k: 0.0 for k in ("decode", "detect", "track", "embed", "match", "crop_io", "db")}
    proc = psutil.Process(os.getpid())
    cpu0 = proc.cpu_times()
    t_start = time.perf_counter()
    frames = 0

    try:
        while True:
            t0 = time.perf_counter()
            item = source.read(timeout=0.5)
            timers["decode"] += time.perf_counter() - t0
            if item is None:
                if source.ended:
                    break
                continue
            frame, t, _ = item
            frames += 1
            pipeline.frame_idx += 1
            if (pipeline.frame_idx - 1) % pipeline.skip:
                continue

            t0 = time.perf_counter()
            dets = pipeline.detector.detect(frame)
            if not dets:
                import numpy as np
                dets = unmirror(pipeline.detector.detect(np.ascontiguousarray(frame[:, ::-1])), frame.shape[1])
            dets = [d for d in dets if d.size >= pipeline.min_face_px]
            timers["detect"] += time.perf_counter() - t0

            t0 = time.perf_counter()
            matched, new, removed = pipeline.tracker.update(dets, t)
            timers["track"] += time.perf_counter() - t0

            for tr in new:
                t0 = time.perf_counter()
                tr.first_crop = crop_face(frame, tr.det.bbox)
                timers["crop_io"] += time.perf_counter() - t0

            for tr in matched + new:
                t0 = time.perf_counter()
                aligned = align_face(frame, tr.det)
                quality = face_quality(tr.det, aligned)
                if quality >= pipeline.registration_min_quality:
                    emb = pipeline.embedder.embed(aligned)
                    timers["embed"] += time.perf_counter() - t0

                    t0 = time.perf_counter()
                    best_id, sim = pipeline.gallery.match(emb)
                    if tr.face_id is None:
                        if best_id is not None:
                            tr.face_id = best_id
                        else:
                            t_db = time.perf_counter()
                            tr.face_id = pipeline.store.add_face(emb, t)
                            timers["db"] += time.perf_counter() - t_db
                            pipeline.gallery.add(tr.face_id, emb)
                    else:
                        own = pipeline.gallery.similarity(tr.face_id, emb)
                        if best_id is not None and best_id != tr.face_id and own < pipeline.gallery.threshold:
                            tr.face_id = best_id
                            tr.first_t, tr.first_bbox, tr.first_crop = t, tr.det.bbox.copy(), crop_face(frame, tr.det.bbox)
                        elif own >= pipeline.gallery.threshold:
                            pipeline.gallery.add(tr.face_id, emb)
                    timers["match"] += time.perf_counter() - t0
                else:
                    timers["embed"] += time.perf_counter() - t0

                if tr.face_id is None:
                    continue
                t0 = time.perf_counter()
                ev = pipeline.visits.seen(
                    tr.face_id, t, tr.det.bbox.copy(), crop_face(frame, tr.det.bbox), tr.first_t, tr.first_bbox, tr.first_crop
                )
                timers["crop_io"] += time.perf_counter() - t0
                if ev:
                    t0 = time.perf_counter()
                    pipeline.store.add_event(ev)
                    pipeline.store.save_frame(frame, ev)
                    timers["db"] += time.perf_counter() - t0

            for ev in pipeline.visits.expire(t):
                t0 = time.perf_counter()
                pipeline.store.add_event(ev)
                pipeline.store.save_frame(frame, ev)
                timers["db"] += time.perf_counter() - t0

            t0 = time.perf_counter()
            pipeline.store.flush()
            timers["db"] += time.perf_counter() - t0

        pipeline.finish()
    finally:
        source.close()
        store.close()

    wall = time.perf_counter() - t_start
    cpu1 = proc.cpu_times()
    cpu_s = (cpu1.user - cpu0.user) + (cpu1.system - cpu0.system)
    rss_mb = proc.memory_info().rss / (1024 * 1024)
    fps = frames / wall if wall > 0 else 0.0
    stages = " ".join(f"{k}={v*1000/max(1,frames):.1f}ms" for k, v in timers.items())
    print(f"BENCH {Path(args.source).name}: {frames}f {wall:.2f}s {fps:.2f}fps rss={rss_mb:.0f}MB cpu={cpu_s:.1f}s ({cpu_s/wall*100:.0f}%) | {stages}")


if __name__ == "__main__":
    main()

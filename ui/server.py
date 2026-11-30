"""Read-only HTTP monitoring server for the visitor counter."""
import argparse
import json
import sqlite3
import time
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

STATIC_HTML = Path(__file__).resolve().parent / "static" / "index.html"


def _read_json_safe(path: Path):
    if not path.exists():
        return None, None
    try:
        mtime = path.stat().st_mtime
        data = json.loads(path.read_text(encoding="utf-8"))
        return data, mtime
    except Exception:
        return None, None


def _tail_jsonl(path: Path, limit: int = 100):
    if not path.exists():
        return []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return []
    out = []
    for line in lines[-limit:]:
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except Exception:
            continue  # tolerate partial last line
    return out


def _count_db_rows(db_path: Path):
    if not db_path.exists():
        return None
    try:
        uri = f"file:{db_path.resolve()}?mode=ro"
        conn = sqlite3.connect(uri, uri=True, timeout=0.5)
        try:
            row = conn.execute("SELECT COUNT(*) FROM events").fetchone()
            return int(row[0]) if row else 0
        finally:
            conn.close()
    except Exception:
        return None


def make_handler(out_dir: Path, logs_dir: Path, db_path: Path):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, fmt, *args):
            pass  # keep stdout clean

        def _send_json(self, obj, status=HTTPStatus.OK):
            body = json.dumps(obj).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = unquote(self.path.split("?", 1)[0])
            if path == "/" or path == "/index.html":
                body = STATIC_HTML.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if path == "/api/metrics":
                data, mtime = _read_json_safe(out_dir / "metrics.json")
                if data is None:
                    self._send_json({"status": "waiting"})
                    return
                age = time.time() - mtime
                status = "stale" if age > 5.0 else "running"
                data["status"] = status
                data["age_s"] = round(age, 1)
                self._send_json(data)
                return

            if path == "/api/events":
                events = _tail_jsonl(out_dir / "events.jsonl", limit=100)
                events.reverse()  # newest first
                self._send_json({"events": events})
                return

            if path == "/api/integrity":
                events = _tail_jsonl(out_dir / "events.jsonl", limit=10000)
                jsonl_count = len(events)
                keys = {(e.get("face_id"), e.get("event"), round(float(e.get("video_time_s", 0.0)), 3)) for e in events}
                dups = jsonl_count - len(keys)
                db_count = _count_db_rows(db_path)
                log_file = out_dir / "events.log"
                log_count = 0
                if log_file.exists():
                    try:
                        log_count = sum(1 for l in log_file.read_text(encoding="utf-8", errors="replace").splitlines() if l.strip())
                    except Exception:
                        pass
                crop_base = logs_dir if logs_dir.exists() else (out_dir / "logs")
                crop_count = len(list(crop_base.rglob("*.jpg"))) if crop_base.exists() else 0
                ok = (jsonl_count == db_count == crop_count) and (dups == 0)
                self._send_json({
                    "ok": ok,
                    "jsonl": jsonl_count,
                    "db": db_count,
                    "log": log_count,
                    "crops": crop_count,
                    "duplicates": dups,
                })
                return

            if path == "/api/scorecard":
                res = Path("RESULTS.md")
                text = res.read_text(encoding="utf-8", errors="replace") if res.exists() else "RESULTS.md not found"
                self._send_json({"raw": text[:16384]})
                return

            if path == "/api/source":
                cfg_p = Path("config.json")
                cfg = json.loads(cfg_p.read_text()) if cfg_p.exists() else {}
                data, _ = _read_json_safe(out_dir / "metrics.json")
                self._send_json({
                    "out": str(out_dir),
                    "config": cfg,
                    "reconnects": (data or {}).get("reconnects", 0),
                })
                return

            if path.startswith("/crops/"):
                rel = path[len("/crops/"):].lstrip("/")
                base = (out_dir / "logs").resolve()
                if not base.exists() and logs_dir.exists():
                    base = logs_dir.resolve()
                # Support both "logs/entries/..." and "entries/..."
                if rel.startswith("logs/"):
                    rel = rel[len("logs/"):]
                target = (base / rel).resolve()
                if not str(target).startswith(str(base)) or not target.is_file() or target.suffix.lower() != ".jpg":
                    self.send_error(HTTPStatus.NOT_FOUND)
                    return
                body = target.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            self.send_error(HTTPStatus.NOT_FOUND)

    return Handler


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--out", default="out")
    ap.add_argument("--logs", default="out/logs")
    ap.add_argument("--db", default="")
    args = ap.parse_args()

    out_dir = Path(args.out)
    logs_dir = Path(args.logs)
    db_path = Path(args.db) if args.db else (out_dir / "visitors.db")

    srv = ThreadingHTTPServer((args.host, args.port), make_handler(out_dir, logs_dir, db_path))
    print(f"UI listening on http://{args.host}:{args.port} (read-only, out={out_dir})")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()

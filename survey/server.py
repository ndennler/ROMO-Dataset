"""Run the ROMO surveys on this computer and save the responses here.

Needs only Python 3.8+, with no packages to install and no internet connection.

Each submitted page is appended to survey/responses/{ranking,perception}.jsonl,
and the CSV files in the same folder are then rebuilt (see export.py).

Usage:
    python survey/server.py                   # this computer only
    python survey/server.py --port 8080
    python survey/server.py --host 0.0.0.0    # also other devices on your network
"""
import argparse
import csv
import json
import re
import threading
from collections import Counter
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import export

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MAX_BODY = 1_000_000
LOCK = threading.Lock()


def load_robots(path=ROOT / "data" / "robots.csv"):
    """Robots the surveys can show. Each one's ID is its image's file name."""
    with open(path, newline="", encoding="utf-8") as f:
        return [{"id": Path(r["image"].strip()).stem, "name": r["name"].strip(), "image": r["image"].strip()}
                for r in csv.DictReader(f)]


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, folder, **kwargs):
        self.folder = folder
        super().__init__(*args, directory=str(HERE / "public"), **kwargs)

    def translate_path(self, path):
        # Robot images come from the dataset instead of being copied. The path is resolved
        # first, so "/images/../" cannot reach other files, such as the responses.
        resolved = Path(super().translate_path(path))
        images = HERE / "public" / "images"
        return str(ROOT / "images" / resolved.name) if resolved.parent == images else str(resolved)

    def end_headers(self):
        if not self.path.startswith("/images/"):
            self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format, *args):
        pass

    def send_json(self, value, status=200):
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def counts(self):
        path = self.folder / "robot_counts.json"
        return json.loads(path.read_text()) if path.exists() else {}

    def do_GET(self):
        path = self.path.split("?")[0]
        match = re.fullmatch(r"/api/counts/(ranking|perception)", path)
        if match:
            with LOCK:
                return self.send_json(self.counts().get(match[1], {}))
        if path == "/robots.json":
            return self.send_json(load_robots())
        super().do_GET()

    def do_POST(self):
        match = re.fullmatch(r"/api/(counts|responses)/(ranking|perception)", self.path)
        if not match:
            return self.send_json({"error": "not found"}, 404)
        # Other websites cannot send JSON here without permission, so they cannot add responses.
        if self.headers.get_content_type() != "application/json":
            return self.send_json({"error": "expected JSON"}, 415)
        length = int(self.headers.get("Content-Length") or 0)
        if not 0 < length <= MAX_BODY:
            return self.send_json({"error": "bad request size"}, 413)
        try:
            body = json.loads(self.rfile.read(length))
            if not isinstance(body, dict):
                raise ValueError
            robot_ids = [str(i) for i in body["robotIds"]] if match[1] == "counts" else None
        except (ValueError, KeyError, TypeError):
            return self.send_json({"error": "invalid data"}, 400)

        with LOCK:
            if match[1] == "counts":
                counts = self.counts()
                counts[match[2]] = dict(Counter(counts.get(match[2], {})) + Counter(robot_ids))
                (self.folder / "robot_counts.json").write_text(json.dumps(counts, indent=1))
            else:
                self.save(match[2], body)
        self.send_json({"ok": True})

    def save(self, study, body):
        body["submittedAt"] = datetime.now(timezone.utc).isoformat()
        with open(self.folder / f"{study}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(body, ensure_ascii=False) + "\n")
        print(f"Saved a {study} page from participant {str(body.get('uid'))[:8]}")
        try:
            export.write_csvs(study, export.read_local(study, self.folder), self.folder)
        except Exception as err:   # the response itself is already safe in the .jsonl file
            print(f"  Could not update the CSV files ({err}). Run `python survey/export.py` later.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--responses", type=Path, default=HERE / "responses", help="folder to save responses in")
    args = parser.parse_args()
    args.responses.mkdir(parents=True, exist_ok=True)

    server = ThreadingHTTPServer((args.host, args.port), partial(Handler, folder=args.responses))
    address = f"http://localhost:{args.port}"
    print(f"Ranking survey:     {address}/\nPerception survey:  {address}/perception.html\n"
          f"Saving responses in {args.responses}\nPress Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()

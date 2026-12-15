"""
Agent Server — the endpoint the Android app (and any browser) connects to.

  python3 agent_server.py                 # binds 0.0.0.0:8765
  python3 agent_server.py --port 9000 --host 127.0.0.1

API (JSON):
  GET  /api/health          {"ok": true, "agents": [...ids]}
  GET  /api/agents          [{"id", "title", "kind", "access"}]
  POST /api/run             {"id": "alpha-stealth", "full": false} -> {"job": "<id>"}
  GET  /api/jobs/<id>       {"id", "agent", "status", "exit_code", "output" (tail)}
  GET  /api/jobs            [job summaries]
  GET  /                    tiny status page

Execution model: allowlist only — jobs run registry agents from
agent_codebase.REGISTRY, local ones with quick args by default ("full": true
for full budgets). External (study/install) entries are not executed server-side.

WARNING: no authentication. Run this only on a network you trust (your LAN /
emulator / tailnet). Anyone who can reach the port can run your local agents.
Terminal alternative: same agents, no server involved, via agent_codebase.py.
"""

import argparse
import json
import subprocess
import sys
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from agent_codebase import REGISTRY, by_id  # noqa: E402

JOBS = {}
LOCK = threading.Lock()


def run_job(job_id, entry, full):
    args = list(entry["full"] if full else entry["quick"])
    with LOCK:
        JOBS[job_id].update(status="running", started=time.time())
    try:
        proc = subprocess.run([sys.executable, str(ROOT / entry["path"]), *args],
                              cwd=ROOT, capture_output=True, text=True, timeout=900)
        out, code = proc.stdout + proc.stderr, proc.returncode
    except subprocess.TimeoutExpired:
        out, code = "TIMEOUT after 900s", -1
    with LOCK:
        JOBS[job_id].update(status="done", exit_code=code,
                            output=out[-20000:], finished=time.time())


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # quiet; jobs carry the output that matters
        pass

    def _json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self):
        if self.path == "/api/health":
            self._json(200, {"ok": True, "agents": [e["id"] for e in REGISTRY]})
        elif self.path == "/api/agents":
            self._json(200, [{"id": e["id"], "title": e["title"], "kind": e["kind"],
                               "access": e.get("access", "runnable")} for e in REGISTRY])
        elif self.path == "/api/jobs":
            with LOCK:
                jobs = [{k: v for k, v in j.items() if k != "output"} for j in JOBS.values()]
            self._json(200, jobs)
        elif self.path.startswith("/api/jobs/"):
            job_id = self.path.split("/")[-1]
            with LOCK:
                job = JOBS.get(job_id)
            self._json(200, job) if job else self._json(404, {"error": "no such job"})
        elif self.path == "/":
            body = b"<h1>Agent Server</h1><p>Use the Android app or: GET /api/agents, POST /api/run {id}</p>"
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self):
        if self.path != "/api/run":
            return self._json(404, {"error": "not found"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            req = json.loads(self.rfile.read(length) or b"{}")
        except Exception:
            return self._json(400, {"error": "invalid JSON body"})
        entry = by_id(req.get("id", ""))
        if not entry:
            return self._json(404, {"error": f"unknown agent id: {req.get('id')}"})
        if entry["kind"] != "local":
            return self._json(400, {"error": f"external agent '{entry['id']}' is {entry['access']}-access; not executed server-side",
                                    "note": entry.get("note", "")})
        job_id = uuid.uuid4().hex[:12]
        with LOCK:
            JOBS[job_id] = {"id": job_id, "agent": entry["id"], "status": "queued",
                            "exit_code": None, "output": "", "started": time.time(), "finished": None}
        threading.Thread(target=run_job, args=(job_id, entry, bool(req.get("full"))), daemon=True).start()
        self._json(202, {"job": job_id, "agent": entry["id"]})


def main():
    ap = argparse.ArgumentParser(description="Agent server for the Android app")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8765)
    args = ap.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"agent server listening on http://{args.host}:{args.port}  (no auth — trusted networks only)")
    print(f"agents: {[e['id'] for e in REGISTRY]}")
    server.serve_forever()


if __name__ == "__main__":
    main()

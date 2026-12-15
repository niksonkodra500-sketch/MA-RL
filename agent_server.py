"""
Agent Server — the endpoint the Android app (and any browser) connects to.

  python3 agent_server.py                 # binds 0.0.0.0:8765
  python3 agent_server.py --port 9000 --host 127.0.0.1

API (JSON):
  GET  /api/health          {"ok": true, "service": "agent-codebase", "agents": [...ids]}
  GET  /api/agents          [{"id", "title", "kind", "access"}]
  UDP  8766 (discovery)     send "AGENT_CODEBASE_DISCOVER_V1" -> {"service": "agent-codebase", "url": "http://<lan-ip>:8765"}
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
import socket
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

SERVICE_NAME = "agent-codebase"
DISCOVERY_MAGIC = b"AGENT_CODEBASE_DISCOVER_V1"
DISCOVERY_PORT_DEFAULT = 8766


def preferred_lan_ip():
    """Best LAN IPv4 for phone URLs (no payload is sent for the UDP route probe)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            probe.connect(("8.8.8.8", 80))
            ip = probe.getsockname()[0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    try:
        infos = socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET, socket.SOCK_DGRAM)
        for info in infos:
            ip = info[4][0]
            if ip and not ip.startswith("127."):
                return ip
    except OSError:
        pass
    return "127.0.0.1"


def discovery_responder(http_host, http_port, discovery_port):
    """UDP LAN discovery: the APK broadcasts DISCOVERY_MAGIC and gets the HTTP URL back."""
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        sock.bind(("0.0.0.0", discovery_port))
        sock.settimeout(1.0)
    except OSError as ex:
        print(f"discovery responder disabled (UDP {discovery_port}: {ex})")
        return
    host_for_url = http_host if http_host not in ("0.0.0.0", "::", "") else preferred_lan_ip()
    url = f"http://{host_for_url}:{http_port}"
    print(f"discovery responder on UDP {discovery_port} -> {url}")
    try:
        while True:
            try:
                data, addr = sock.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                break
            if DISCOVERY_MAGIC not in data:
                continue
            payload = {
                "service": SERVICE_NAME,
                "url": url,
                "host": host_for_url,
                "port": http_port,
                "discovery_port": discovery_port,
                "agents": [e["id"] for e in REGISTRY],
            }
            try:
                sock.sendto(json.dumps(payload).encode(), addr)
            except OSError:
                pass
    finally:
        sock.close()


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
            self._json(200, {"ok": True, "service": SERVICE_NAME, "agent_count": len(REGISTRY),
                             "agents": [e["id"] for e in REGISTRY]})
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
    sys.stdout.reconfigure(line_buffering=True)
    ap = argparse.ArgumentParser(description="Agent server for the Android app")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--discovery-port", type=int, default=DISCOVERY_PORT_DEFAULT)
    ap.add_argument("--no-discovery", action="store_true", help="disable UDP LAN discovery for the APK")
    args = ap.parse_args()
    server = ThreadingHTTPServer((args.host, args.port), Handler)
    print(f"agent server listening on http://{args.host}:{args.port}  (no auth — trusted networks only)")
    host_for_url = args.host if args.host not in ("0.0.0.0", "::", "") else preferred_lan_ip()
    print(f"phone/browser URL: http://{host_for_url}:{args.port}")
    print("APK: tap Connect this agent (same Wi-Fi/LAN discovery, or emulator 10.0.2.2)")
    print(f"agents: {[e['id'] for e in REGISTRY]}")
    if not args.no_discovery:
        threading.Thread(
            target=discovery_responder,
            args=(args.host, args.port, args.discovery_port),
            daemon=True,
        ).start()
    server.serve_forever()


if __name__ == "__main__":
    main()

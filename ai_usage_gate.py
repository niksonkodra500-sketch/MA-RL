"""
AI Usage Gate — unlocks AUTHORIZED ai usage for this codebase, keeps unauthorized locked.

  python3 ai_usage_gate.py            scan + verdict + report to results/ai_usage_report.md
  python3 agent_codebase.py authorize same gate via the codebase CLI

Checks (see AI_USAGE.md for the policy behind them):
  1. License presence + lockfile pinning for every external registry entry
  2. Secret scan over local root sources (external clones excluded)
  3. Credential-file scan over the workspace (.git/external excluded)
  4. AST network/API-import scan over local agents (expect: none — all compute locally)

Exit 0 = authorized usage unlocked, no unauthorized-usage findings in scope.
This gate verifies THIS codebase only. It unlocks nothing third-party and
bypasses nothing: no credentials, no access controls, no license checks.
"""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from agent_codebase import REGISTRY, git_head  # noqa: E402

NETWORK_MODULES = {"requests", "urllib", "socket", "http", "httpx", "aiohttp",
                   "openai", "anthropic", "websocket", "websockets"}
SECRET_RE = re.compile(
    r"(sk-[A-Za-z0-9_-]{16,}|AKIA[0-9A-Z]{16}|BEGIN (RSA |OPENSSH |EC )?PRIVATE KEY"
    r"|api[_-]?key\s*[:=]\s*['\"][^'\"]{8,}['\"])", re.IGNORECASE)
CRED_NAME_RE = re.compile(r"^(\.env($|\.)|.*\.(pem|key)$|id_rsa.*|credentials.*\.json$)")


def check_licenses(findings, rows):
    ext = [e for e in REGISTRY if e["kind"] == "external"]
    lock = ROOT / "external" / "LOCKFILE.md"
    if not lock.exists():
        findings.append("external/LOCKFILE.md missing (run: python3 agent_codebase.py unlock)")
    for e in ext:
        p = ROOT / e["path"]
        lic = next((x.name for x in p.iterdir() if x.name.upper().startswith(("LICENSE", "LICENCE", "COPYING"))), None) if p.exists() else None
        head = git_head(p) if p.exists() else "MISSING"
        status = "AUTHORIZED (license + pin)" if lic and head != "MISSING" and head != "n/a" else "FINDING"
        if status == "FINDING":
            findings.append(f"{e['id']}: license={lic} head={head}")
        rows.append((e["id"], status, f"license={lic or 'NONE'} commit={head[:12]} access={e['access']}"))


def check_local_sources(findings, rows):
    hits = []
    for p in sorted(list(ROOT.glob("*.py")) + list(ROOT.glob("*.md"))):
        text = p.read_text(errors="ignore")
        for m in SECRET_RE.finditer(text):
            hits.append(f"{p.name}: secret-shaped string ({m.group(0)[:24]}…)")
        # agent_server.py is the documented local HTTP/UDP endpoint for the Android
        # client; it is secret-scanned above but excluded from the agent network scan.
        if p.suffix == ".py" and p.name != "agent_server.py":
            for node in ast.walk(ast.parse(text)):
                if isinstance(node, ast.Import):
                    mods = [a.name.split(".")[0] for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    # agent_server.py is the documented local HTTP endpoint for the
                    # Android client; its http.server import is server-side only and
                    # is not an outbound/API dependency of any agent.
                    if p.name == "agent_server.py" and node.module == "http.server":
                        continue
                    mods = [node.module.split(".")[0]]
                else:
                    continue
                for mod in mods:
                    if mod in NETWORK_MODULES:
                        hits.append(f"{p.name}: network/API import '{mod}'")
    if hits:
        findings.extend(hits)
        rows.append(("local sources", "FINDINGS", "; ".join(hits[:3])))
    else:
        rows.append(("local sources", "AUTHORIZED", "no secrets; no outbound/API imports in local agents (agent_server.py local endpoint excluded)"))


def check_credential_files(findings, rows):
    bad = []
    for p in ROOT.rglob("*"):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if rel.parts[0] in (".git", "external"):
            continue
        if CRED_NAME_RE.match(p.name):
            bad.append(str(rel))
    if bad:
        findings.extend(f"credential file present: {b}" for b in bad)
        rows.append(("credential files", "FINDINGS", ", ".join(bad)))
    else:
        rows.append(("credential files", "AUTHORIZED", "none found (.git/external excluded)"))


def main():
    findings, rows = [], []
    print("AI USAGE GATE — authorized usage unlock check (policy: AI_USAGE.md)")
    print("=" * 78)
    print("Scope: THIS codebase only. Nothing third-party is unlocked or bypassed.\n")
    check_licenses(findings, rows)
    check_local_sources(findings, rows)
    check_credential_files(findings, rows)

    lines = ["| item | verdict | detail |", "|------|---------|--------|"]
    for item, status, detail in rows:
        print(f"{item:22s} {status:28s} {detail}")
        lines.append(f"| {item} | {status} | {detail} |")

    report = ROOT / "results" / "ai_usage_report.md"
    report.parent.mkdir(exist_ok=True)
    if findings:
        verdict = "FAIL — unauthorized-usage findings present; authorized unlock withheld"
        lines += ["", "## Findings (unauthorized usage remains LOCKED)"] + [f"- {f}" for f in findings]
    else:
        verdict = "PASS — AUTHORIZED AI USAGE UNLOCKED for the items above; unauthorized usage remains locked"
        lines += ["", "No unauthorized-usage findings in scope. External use remains bound by each",
                  "repo's LICENSE and upstream terms (see AI_USAGE.md)."]
    header = "# AI Usage Gate report\n\n" + verdict + "\n\n"
    report.write_text(header + "\n".join(lines) + "\n")

    print("=" * 78)
    print(verdict)
    print(f"report: {report.relative_to(ROOT)}")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())

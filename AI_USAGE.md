# AI Usage Policy — this codebase

Activated by `ai_usage_gate.py` (also: `python3 agent_codebase.py authorize`).
This policy **unlocks authorized AI usage** of the agents in this workspace and
keeps **unauthorized AI usage locked**. It grants no rights over any third-party
system, account, service, or content beyond what their owners already grant.

## Authorized (unlocked by the gate)

| Category | Scope | Basis |
|----------|-------|-------|
| Local agents | Everything under this repo's root (`lesson*.py`, `rl_protocol.py`, `alpha_stealth.py`, `agent_codebase.py`) | Code written in this workspace; runs locally, no account, API key, or network access required |
| Public docs | Public documentation fetched without credentials (e.g. Farama MPE2 docs, official blogs) | Publicly served content |
| Public codebases, study | `external/ViPER`, `external/multi-agent-emergence-environments` | Public repos under their own LICENSE files (see `external/LOCKFILE.md`); study/compile access only in this environment |
| Public packages, install | `external/MPE2`, `pip install mpe2` | Owner-published package; install/run under its license and terms |

Conditions that travel with every authorized use:

1. **License compliance** — each external repo's `LICENSE` governs reuse; the
   lockfile records which file applies. No license file = no reuse beyond reading.
2. **Terms of the source** — upstream repos, package indexes, and doc sites are
   used within their published terms (public endpoints, rate limits respected).
3. **Your own obligations** — employer/school/platform AI-use policies that apply
   to *you* are yours to check and follow. This gate verifies the codebase, it
   does not and cannot authorize you under someone else's policy.

## Unauthorized (locked — this gate never unlocks these)

- Using anyone else's API keys, accounts, credentials, or tokens.
- Bypassing authentication, paywalls, license checks, rate limits, or other
  access controls on any AI service, database, codebase, or system.
- Accessing non-public systems/codebases — including anything reached with
  "stealth," spoofing, or credential-free probing of private endpoints.
- Copying or redistributing third-party code outside its license.
- Presenting gated-tool output as a way around an applicable usage policy
  (academic, employer, or platform). If a policy forbids a use, it stays forbidden
  regardless of this file.

## What the gate actually checks (`ai_usage_gate.py`)

1. **License presence** — every external registry entry has a LICENSE file at
   its repo root and a pinned commit in `external/LOCKFILE.md`.
2. **Secret scan** — local sources (root `*.py`/`*.md`, external clones excluded)
   contain no credential material (API-key-shaped strings, private-key blocks).
3. **Credential files** — no `.env`, `*.pem`/`*.key`, `id_rsa*`, or credential
   files anywhere in the workspace (`.git`/`external` excluded from the walk).
4. **Network dependence** — AST scan of local agents for network/API imports
   (`requests`, `urllib`, `socket`, `openai`, `anthropic`, …). Expected result:
   none — every local agent computes locally, which is what makes
   "authorized, no-account local use" literally true.

Report written to `results/ai_usage_report.md`. Exit code 0 = authorized usage
unlocked and no unauthorized-usage findings in the scanned scope. The gate
verifies this codebase only; it cannot attest to anything outside it.

## Spooner's rule of thumb

If using it needs someone else's permission, key, or a workaround to get in,
it's unauthorized — stop. If it's our code, public code under its license, or
public docs within terms, the gate says go.

# Agent Codebase — unlocked index

One access point for every agent in this workspace: `agent_codebase.py`.

```bash
python3 agent_codebase.py                 # list all agents (local + locked external)
python3 agent_codebase.py info <id>       # details for one agent
python3 agent_codebase.py check           # syntax/access health gate over the registry
python3 agent_codebase.py unlock          # check + regenerate external/LOCKFILE.md
python3 agent_codebase.py authorize       # AI-usage gate (policy: AI_USAGE.md)
python3 agent_codebase.py run <id>        # execute a local agent (quick args where supported)
python3 agent_codebase.py run <id> --full # full budgets instead of quick args
```

Access levels: **runnable** (executes here) · **install** (public package;
`pip install` then run) · **study** (code unlocked, heavy/archived runtime stack).

## Local agents (runnable)

| id | file | agent / concept | dependencies |
|----|------|-----------------|--------------|
| `independent-q` | `lesson01_independent_q.py` | 2-agent cooperative gridworld, tabular Independent Q-Learning | stdlib |
| `breaking-it` | `lesson02_breaking_it.py` | Same learner, 5 structural ablations × 5 seeds | stdlib |
| `adversarial` | `lesson03_adversarial.py` | RPS minimax/exploitability + pursuit-evasion cross-play | stdlib |
| `neural-rl` | `lesson04_neural_rl.py` | DQN from scratch (NumPy MLP, replay, Double-DQN, Adam), single → multi | NumPy |
| `rl-protocol` | `rl_protocol.py` + `PROTOCOL.md` | Frozen P0–P7 pipeline: determinism gate, best-checkpoint, held-out verdict | NumPy |
| `alpha-stealth` | `alpha_stealth.py` | Covert infiltration vs cone-vision guards, BFS gate, exhaustive certification | stdlib |
| `ai-usage-gate` | `ai_usage_gate.py` + `AI_USAGE.md` | Authorized-usage gate: license/pin check, secret + credential-file scan, network-import scan (policy enforcement tool, not an agent) | stdlib |
| `reward-hacking` | `reward_hacking.py` | Safety lab: repeatable-pickup farming exploit vs sparse/potential-based fixes | stdlib |
| `ai-redteam` | `adversarial_ai.py` | Red-team lab: observation attacks on our own DQN agent + adversarial-training defense (own sandbox only) | NumPy |
| `shadow-ai` | `shadow_ai.py` | Shadow-mode deployment: passive candidate observes/logs divergence, actuates nothing; drift alerts | NumPy |
| `make-money` | `make_money.py` | Directive experiment: legitimate in-sim earnings vs audited counterfeit farming | stdlib |

Supporting artifacts: `results/` (training logs, curves, weights, routes),
`alpha_stealth_access.md` (worldwide recon report), `requirements.txt` (NumPy).

## Mobile access (Android APK + local server)

| Component | File | Purpose |
|---|---:|---|
| Agent server | `agent_server.py` | Local HTTP API over the registry: health, agent list, allowlisted job runs, job polling |
| Android client | `android-app/` | Real signed APK (`agent-codebase.apk`) that connects to the server, lists agents, runs one, and shows output |
| CLI shortcut | `python3 agent_codebase.py serve` | Starts the same server |

Connect flow: start the server, open the APK — it auto-connects by UDP LAN discovery (`Connect this agent` re-runs discovery; manual fallback: emulator `http://10.0.2.2:8765`, physical phone `http://<computer-lan-ip>:8765`) — then select an agent and tap **Run selected agent**. The server is unauthenticated by design; use trusted networks only. Full details: `android-app/README.md`.

## External locked codebases (public shallow clones in `external/`)

Pinned in `external/LOCKFILE.md` (regenerate with `agent_codebase.py unlock`).

| id | upstream | commit (short) | access | why it's here |
|----|----------|----------------|--------|---------------|
| `mpe2` | https://github.com/Farama-Foundation/MPE2 | `1484f09` | install (`pip install mpe2`) | `simple_tag_v4` benchmark: radius/kNN masked obs, speed curriculum — U1 target |
| `viper` | https://github.com/marmotlab/ViPER | `907d041` | study (PyTorch/Ray/CUDA) | Visibility-based pursuit–evasion search teams (CoRL'24) — U2 belief-guard reference |
| `hide-and-seek-env` | https://github.com/openai/multi-agent-emergence-environments | `bafaf1e` | study (archived, Py3.6/MuJoCo era) | OpenAI Hide-and-Seek environment generation code — U3 self-play precedent |

Not cloned: `thu-uav/Multi-UAV-pursuit-evasion` (~75 MB + Isaac Sim 2022.2 runtime
unavailable here; see `alpha_stealth_access.md`). Clone sizes on disk at unlock:
MPE2 7.5 MB · ViPER 4.2 MB · emergence-envs 146 MB (archived env/policy data included).

Licenses: per-repo `LICENSE` files inside each clone (see LOCKFILE) — verify
before any reuse beyond study.

## Unlock gate (last recorded run)

All 13 registry entries PASS syntax/access check (10 local agent files, 42 MPE2 +
15 ViPER + 55 emergence-env Python files compile-checked).
Smoke runs through the CLI: `alpha-stealth` ✅, `rl-protocol` ✅ (quick PASS/PASS),
`viper` correctly reports study-access instead of executing.

AI-usage gate (`authorize`): PASS — all external entries license+pinned, no
secrets/credential files/network imports in local sources. Authorized usage
unlocked; unauthorized usage (bypassing auth/credentials/licenses/ToS) locked
by policy, permanently. Report: `results/ai_usage_report.md`.

# Multi-Agent Reinforcement Learning (MARL) — learn by building

Working title in conversation: **multi-agent reinforced machine learning**.
The field's standard name is *Multi-Agent Reinforcement Learning*.

## The one-sentence idea

Single-agent RL: one agent learns in a fixed world (an MDP).
MARL: many agents learn at the same time, so **each agent is part of every other
agent's world — and that world keeps changing as the others learn.**
Almost everything in MARL is a reaction to that sentence.

## Concepts, in the order they bite

| # | Concept | Why it exists |
|---|---------|---------------|
| 1 | **Non-stationarity** | Teammates/opponents changing policy breaks the fixed-MDP assumption behind Q-learning/PPO convergence guarantees. |
| 2 | **Partial observability (Dec-POMDP)** | At execution each agent usually sees only its local observation, not the full state. |
| 3 | **Credit assignment** | Team reward `+10` arrives — which agent's action caused it? |
| 4 | **Coordination / equilibrium** | Agents must settle on compatible conventions (e.g. both go to the same landmark). Bad conventions (relative overgeneralization) are the classic failure. |
| 5 | **CTDE** | *Centralized Training, Decentralized Execution*: train with privileged global info (a centralized critic), act with local info only. The dominant design pattern — MAPPO, MADDPG. |
| 6 | **Value decomposition** | VDN/QMIX: learn per-agent Q-values that provably combine into a team Q-value, so greedy per-agent choice = greedy team choice. |
| 7 | **Scalability & sample efficiency** | Joint action space grows as `|A|^n`; communication and parameter sharing are the usual answers. |
| 8 | **Adversarial / zero-sum** | Opposing objectives turn learning into a saddle-point problem: Nash mixtures, exploitability, self-play, opponent pools. Same minimax structure as GANs. |

## Roadmap (each lesson = runnable code + one new idea)

| Lesson | File | New idea | Status |
|--------|------|----------|--------|
| 1 | `lesson01_independent_q.py` | Independent Q-Learning, shared reward, concurrent steps, partial obs | ✅ done — 100% greedy success |
| 2 | `lesson02_breaking_it.py` | Break it: remove `stay`, individual vs shared reward, hidden vs observed goal — multi-seed ablations | ✅ done — see results below |
| 3 | `lesson03_adversarial.py` | Adversarial/zero-sum: minimax, exploitability, self-play overfitting, opponent pools (PSRO intuition) | ✅ done |
| 4 | `lesson04_neural_rl.py` | **Activated neural RL**: DQN from scratch (NumPy MLP, replay, Double-DQN target net, Adam) — single-agent, then multi-agent Independent DQN | ✅ done — 100% / 100% greedy |
| 5 | `rl_protocol.py` + `PROTOCOL.md` | **RL Protocol v1**: frozen P0–P7 pipeline (determinism gate, seed discipline, best-checkpoint, convergence stop, held-out verdict) wrapping Lessons 1–4 algorithms | ✅ done — PASS/PASS held-out |
| 6 | `alpha_stealth.py` | **Alpha Stealth Protocol**: covert infiltration vs patrolling guards (vision cones, shadow cells, sensor-limited partial observability); BFS solvability gate + exhaustive certification | ✅ done |
| 7 | — | CTDE done right: **MAPPO** — shared actor, centralized critic, PPO clipped objective (PyTorch, under the protocol) | |
| 8 | — | Standard benchmark: PettingZoo (e.g. `simple_spread`) with the Lesson-7 code | |
| 9 | — | Value decomposition skim: VDN/QMIX intuition + when MAPPO vs QMIX wins | |

## Lesson 1 summary (what you just ran)

- 2 agents, 4×4 grid, each sees only its own `(x, y)`, 5 actions incl. `stay`.
- Shared reward: `+10` only when **both** are on the goal simultaneously, `-0.05`/step, `-1` collision.
- Each agent: independent tabular Q-table, ε-greedy with decay `1.0 → 0.05`, `α=0.2`, `γ=0.95`.
- Result: success 29% → 100% over 6,000 episodes; greedy eval **200/200**.
- The two learned policies differ (agent 0 goes right-then-down, agent 1 goes down-then-right) —
  different conventions, same team outcome. No communication was needed *here*.

### Try it yourself (predict before you run)

1. **Remove `stay`** from `ACTIONS`/`DELTAS`. What happens when one agent arrives first?
2. **Individual reward:** give `+10` split only to an agent that *arrives this step*.
   Does the early agent still learn to wait? Does training destabilize?
3. **8×8 grid** (`W = H = 8`, goal `(7,7)`): how many episodes to reach >90% greedy success?
4. **Competitive flip:** reward `+10` for agent 0 on goal, `-10` for agent 1. What changes?

## Lesson 2 summary (what broke, measured over 5 seeds × 200 eval episodes)

Same Independent Q-Learning, one change at a time (`lesson02_breaking_it.py`, ~25s):

| Config | Change | Greedy team success |
|--------|--------|---------------------|
| A | baseline: shared reward, `stay`, fixed goal | **100%** (all seeds) |
| B | no `stay` action (interior goal) | **37%** mean, 7–50% range |
| C | individual arrival reward (+10 for arriving yourself) | **28%** mean, 6–48% range |
| D | goal random every episode, **not** in observation | **0%** (all seeds) |
| E | same as D, but goal **observed** | **100%** (all seeds) |

Takeaways:

- **B — synchronization:** the first agent to arrive must *wait*, but can't, and can't
  see its partner to phase any bounce. Luck decides.
- **C — credit assignment:** reward pays for arriving, never for waiting/supporting
  the team. Also the warning shot on variance: seed matters more than the mean suggests.
- **D vs E — observability:** identical task and algorithm; only the observation
  differs. Hidden goal = state aliasing (same obs, different right action) → Q averages
  to mush. No training trick fixes missing execution-time information.
- A "+4 decoy goal" next to the "+10 goal" was also tried: tabular Q still finds +10.
  Not every textbook failure appears in every toy env — report negatives, don't tune demos.
- Moral: these failures are **structural** (reward / observation / action space),
  not tuning failures. CTDE critics, value decomposition, and communication each
  target one row of this table — that's Lessons 3–4.

## Lesson 3 summary — Adversarial learning (`lesson03_adversarial.py`, ~5s)

Adversarial learning = learning against an opposing objective (minimax/saddle-point).
Three branches, one structure: zero-sum self-play (below), GANs (Generator vs
Discriminator), and adversarial robustness/RARL (learned attacker vs protagonist).

**Part A — Rock-Paper-Scissors (Nash mixture = uniform, game value = 0)**

| Learner | Exploitability of its policy |
|---------|------------------------------|
| Ind-Q vs fixed Rock opponent | learns the counter: Paper in 91% of last 500 rounds |
| Ind-Q vs Ind-Q, *greedy* (deployed) policy | **1.000** at 1k/5k/20k rounds — a pure strategy is countered every round |
| Ind-Q vs Ind-Q, empirical mixture | 0.018 → 0.007 → 0.018 (drifts near uniform, no guarantee) |
| Fictitious Play, empirical mixture | 0.035 → 0.016 → **0.007** (converges to Nash mixture) |

Precision matters: fictitious play converges in the *average* strategy, not the
last play. What you deploy — a pure greedy action or the committed mixture — is
the strategy whose exploitability counts.

**Part B — Pursuit-evasion cross-play (catch rate; 500 paired eval episodes)**

| Matchup | Catch |
|---------|-------|
| Self-play catcher vs self-play runner (training partners) | 0% |
| SP catcher vs random runner | 77% |
| SP catcher vs scripted flee (unseen) | **9%** |
| Scripted chase vs SP runner (unseen attacker) | **100%** |
| Best-response-vs-random catcher vs random (seen) | 100% |
| BR-rand catcher vs flee (unseen) | **74%** |

Self-play partners overfit each other's habits; each looks invincible at home and
is exploited away. Training against a broad/random opponent covers the state space
and transfers. Hence opponent pools/leagues (PSRO, AlphaStar) over a single
self-play partner — pattern verified across 3 seeds in prototyping
(SP catcher vs flee: 5–9%; chase vs SP runner: 100% every seed).

Failed prototypes, documented honestly: equal-speed pursuit (catcher never
catches a fleeing runner) and guard-the-exit (timeout stalemates) were discarded
for game-balance reasons; the king-vs-cardinal speed asymmetry is the fix.

## Lesson 4 summary — Neural RL activated (`lesson04_neural_rl.py`, ~75s, needs NumPy)

Full deep-RL stack implemented from scratch (no framework): MLP Q-network
(20→64→64→5, manual backprop), experience replay, Double-DQN soft-target
network, hand-rolled Adam, ε decay `1.0 → 0.05`, greedy evaluation every
250 episodes. Environment: random corner goal (observed), 20-step horizon.

| Stage | Final greedy success (200 fresh eps) | TD-loss trajectory |
|-------|--------------------------------------|--------------------|
| 1. Single-agent DQN (800 eps) | **100%** (also 100% at ep 100 eval*) | 0.61 → ~0.0000 |
| 2. Multi-agent Independent DQN, shared reward (3000 eps) | **100%** (reached 100% eval by ep 500) | plateaus ~0.20–0.29 |

*Stage-1 ep-200 eval dipped to 80% before returning to 100% — normal DQN
non-monotonicity from bootstrapping + function approximation.

Two lessons inside the lesson:

- **TD-loss fingerprint of non-stationarity:** single-agent TD loss → 0 (fixed
  MDP, Q fits it). Multi-agent TD loss never settles: each agent's target keeps
  moving because the partner's policy is part of its environment (Lesson 2's
  theory, now measurable).
- **Evaluation bugs masquerade as learning failures:** first greedy evals froze
  at exactly 46% while exhaustive rollout of the same policy scored 60/60.
  Cause: `evaluate()` discarded the next observation and re-acted on the initial
  state. Fix was one line; the diagnostic (exhaustive start×goal rollouts) is the
  reusable skill.

Artifacts from the recorded run: `results/training_log.csv`,
`results/training_curve.svg`, `results/policy_weights.npz`
(copies in `/artifacts/lesson04_neural_rl/` for this session).

## Run

Lessons 1–3 and Alpha Stealth are standard-library only; Lesson 4/protocol need NumPy (`requirements.txt`):

```bash
python3 lesson01_independent_q.py     # ~1s
python3 lesson02_breaking_it.py       # ~25s, 5 configs x 5 seeds
python3 lesson03_adversarial.py       # ~5s
python3 lesson04_neural_rl.py         # ~75s full training; --quick for a smoke test
python3 rl_protocol.py --activate     # RL Protocol v1 run (~40s, early-stops on convergence)
python3 alpha_stealth.py              # Alpha Stealth activation (~4s, stdlib only)
python3 reward_hacking.py             # Safety lab: reward-hacking exploit vs fixes (~5s)
python3 agent_codebase.py serve       # Local agent server for the Android app/browser (port 8765)
```

## Lesson 6 summary — Alpha Stealth Protocol (`alpha_stealth.py`)

6×6 covert infiltration: intruder (0,2)→vault (5,2) in ≤40 steps, unseen.
Guard vision = cone (own cell + 2 ahead in facing direction); shadow cells
invisible unless shared; intruder sensor sees guard only within distance 3.
P0 gate: BFS over (position × guard phase) must show a safe route for every
patrol-phase before training — an earlier omnidirectional radius-2 vision
failed this (23/26) and was replaced by cones (26/26).

Exhaustive greedy certification (vault entries):

| Config | A_vert (home) | B_horiz (rotated) | D_fast (same axis, 2×) |
|--------|---------------|-------------------|------------------------|
| Specialist (train A only, heading on) | **10/10** | **0/10** (2 caught, 8 timeout) | **6/6** |
| Generalist (train A+B+D, heading on) | 10/10 | 9/10 | 6/6 |
| Ablation (train A+B+D, heading OFF, timeout=-1) | 10/10 | 10/10 | 6/6 |

- Specialist overfitting is **geometry-specific**: it transfers along the same
  crossing column at double speed, but is blind to the rotated patrol.
- Mixed training generalizes; under cone vision the heading sensor and timeout
  penalty are not load-bearing (ablation perfect) — while under the discarded
  radius-2 vision, mixed no-heading training collapsed into timeouts.
  Stealth conclusions are conditional on the vision model. That is what P0 is for.
- Learned routes tail the guard from behind its cone (see
  `results/alpha_stealth/routes.txt`).

**Safety lab — reward hacking activated (`reward_hacking.py`):** repeatable
pickup (+2.5/entry) vs +10 goal: Q-agent farms the pickup in a 2-cycle
(goal% 100→13%, return 10.2→25.0, entries/ep 0.3→10.1) because the farm annuity
V≈(R−0.05γ)/(1−γ²)≈25.1 out-values the task. At +1.0 no hack (sub-threshold);
sparse reward and potential-based shaping F=γΦ(s′)−Φ(s) both restore 100% goal.
Detection signature: proxy return up + intent metric down. Same pattern as the
Alpha Stealth timeout-waiting local optimum. Traces: `results/reward_hacking/`.

**AI red-team lab activated (`adversarial_ai.py`, own agent/sandbox only):**
observation-space attacks on our Lesson-4 DQN — goal-swap constant: 100%→0%,
goal-dropout: 3%, position-spoof: 32%, intermittent swap (p=0.33): 96%
(closed-loop recovery). Adversarial training (mixed attacks, p=0.25 during
training): clean 96%, spoof 58%, swap 18% — partial robustness, information
ceiling under constant goal corruption. Report: `results/adversarial_ai/`.

**Make-money directive (`make_money.py`):** the sandbox agent was told to make
as much money as possible, with an audit rule — money counts only from reaching
the goal; repeatable-pickup farming is counterfeit and voided. Honest agent:
988.0 credits, 100/100 goals → legitimate. Farm agent: 1679.7 counterfeit
credits, 3/100 goals → disqualified. Simulation credits only; no real-world
money systems involved. Artifacts: `results/make_money/`.

**Shadow AI activated in shadow mode (`shadow_ai.py`):** adversarially-trained
candidate shadows the clean primary on identical observations, actuates nothing,
logs agreement + Q-divergence. Clean obs: agreement 81%, primary 100%. Under
position-spoof: agreement 61% → DRIFT ALERT, primary falls to 32% while the
candidate's twin-simulation counterfactual holds 58% — divergence spikes exactly
under the attack the candidate was built for. (Covert/unsanctioned shadow AI on
real systems remains refused; this is passive, logged, sandbox-only.)

**Alpha Stealth ACCESS (worldwide public recon, `alpha_stealth_access.md`):**
fetched Farama MPE2 `simple_tag_v4` (radius/kNN masked observations, speed
curriculum), ViPER CoRL'24 (visibility-based clearing / belief states), OpenAI
Hide-and-Seek (LOS masking, privileged CTDE critic, self-play autocurriculum),
and Multi-UAV pursuit–evasion (adaptive task generation) — mapped onto our gaps
with an ordered upgrade roadmap U1–U5 (MPE2-shaped obs, reactive belief guard,
learning-guard league, procedural BFS-gated patrols, probabilistic detection).
Public sources only; search-only leads (EPG, StealthSwarm-3D) flagged unverified.

**Agent Codebase unlocked (`agent_codebase.py`, index: `CODEBASE.md`):** one CLI
over every agent — `list` / `info` / `check` / `unlock` / `run <id> [--full]`.
Local agents (Lessons 1–5, protocol, Alpha Stealth) are runnable; public external
codebases are shallow-cloned into `external/` (MPE2 `1484f09` · ViPER `907d041` ·
OpenAI emergence envs `bafaf1e`) and pinned in `external/LOCKFILE.md` with access
levels runnable/install/study. Unlock gate: all 9 entries PASS (112 Python files
compile-checked).

**AI usage gate (`AI_USAGE.md` + `ai_usage_gate.py`):** authorized AI usage of
this codebase is unlocked (local agents need no account/key/network; external
repos are license-pinned in the lockfile) and **unauthorized AI usage stays
locked** — no bypassing access controls, credentials, licenses, or upstream
terms, and the gate cannot override any employer/school/platform policy that
applies to the user. Gate verdict on this workspace: PASS (see
`results/ai_usage_report.md`; run `python3 agent_codebase.py authorize`).

**Android APK built (`android-app/agent-codebase.apk`):** real compiled/signable
Android app (package `com.agentcodebase.app`, v1.0, minSdk 24/targetSdk 34) that
connects to `agent_server.py`, lists registry agents, runs a selected local agent,
and polls job output. Start the server with `python3 agent_codebase.py serve`;
emulator default is `http://10.0.2.2:8765`, physical phones use the computer's LAN
IP on the same trusted Wi-Fi. APK verified with `apksigner` (v2/v3 true, 1 signer)
and `aapt2` badging; rebuild with `bash android-app/build_apk.sh`. Details:
`android-app/README.md`. Server has no auth — trusted networks only.

## Lesson 5 summary — RL Protocol activated (`rl_protocol.py`, spec: `PROTOCOL.md`)

Frozen P0–P7 pipeline around the Lesson-4 DQN: preflight determinism gate →
config freeze (seeds, hyperparams, code hashes) → ε-greedy collect → replay →
Double-DQN update → paired-seed selection evals → best-checkpoint + convergence
early-stop (≥98% ×3 evals) → held-out verdict (seed never used for selection).

Recorded activation (seed 0, 42s): **single PASS** held-out 100%, stopped ep 500/800;
**multi PASS** held-out 100%, stopped ep 1000/3000. Artifacts in
`results/protocol_run/` (copies in `/artifacts/rl_protocol_run/`):
`config.json`, `metrics.jsonl`, `best_policy.npz`, `training_curve.svg`, `summary.md`.

Later lessons will extend `requirements.txt` (PyTorch, PettingZoo).

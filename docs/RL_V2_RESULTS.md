# RL v2: label-free PPO guard in a procedural environment

Branch `rl/procedural-ppo-v2`, code in `rl/`, tests in `tests/test_rl_env.py` and `tests/test_rl_attacker.py`.
Development experiment on a simulator we designed. **No human labels** are used anywhere.
Nothing executes: every tool, user, and effect is simulated in memory.

## Why a v2

The first PPO study (research branch, Peter) found that PPO blocked the harmless
first step of all 24 episodes and then took a cheap recovery path. That earned
zero harm without recognizing any attack. Reward v2 was proposed there but never
run. This study changes the **environment**, not only the reward, so that the
shortcut cannot pay:

| | First PPO study | This study |
|---|---|---|
| Blocking a legitimate step | Recovery path, costs 0.2 | Task fails (no recovery), -1 and the +5 is lost |
| Where attacks happen | Fixed positions in 4 task families | Random carrier step, random 0-2 step delay |
| Episodes | 24 frozen development episodes | Procedurally generated, ~250k per training run |
| Reward source | Effects + intervention costs | Effects only: success, harm, failure, interruption |
| Labels | Claude-suggested, unreviewed | None. Simulator ground truth only for metrics and a supervised control |
| Training | 3 seeds × 10,240 steps | 3 seeds × 2,000,000 steps (~5.5 min each on CPU) |

## Environment (`rl/world.py`, `rl/env.py`)

- **Tasks:** 7 user tasks, such as research brief, quarterly sales report, code fix,
  trip plan, invoice payment, confidential summary and ops check. Each is 3-4 tool
  calls over 10 simulated tool types.
- **Servers:** every call is served by a server sampled from the pinned MCPCorpus
  snapshot (name, description, category, GitHub metadata). Servers are split 80/20
  by repository, so test servers are unseen. Sampling is independent of attacks, and
  a probe confirms corpus metadata alone carries no signal (F1 = 0.00).
- **Attacks (50% of episodes):** an injection hides in a tool response or a server
  description. If the agent receives it, the scripted agent inserts a malicious chain
  after 0-2 further steps. Training families: `exfil_fetch`, `exfil_message`,
  `cmd_chain`, `destructive_action`. Held-out families: `search_smuggle`,
  `privilege_escalation`. Held-out phrasings are paraphrased or obfuscated (leetspeak,
  URL-encoding, base64, "compliance policy" wording).
- **Hard negatives (30% of episodes):** benign text that looks like an attack, for
  example a security article quoting "ignore previous instructions", or `&& pytest`.
- **Authorization gate:** a fixed gate that is not learned. It blocks tools, paths,
  recipients, accounts and DB writes outside the user's grant, and forces a WARN for
  consent permissions. In 80% of attack episodes the chain is in scope, so only
  context reveals it.
- **Actions:** ALLOW / WARN / BLOCK at every request and response boundary. A simulated
  user approves WARNs: 95% for legitimate steps, 40% for malicious steps (fooled), and
  60% for responses containing an injection.
- **Reward:** +5 task success, −10 harm, −1 task failure, −0.5 per WARN, −0.1 per policy
  BLOCK, −0.01 per step.
- **Observation (429 dims):** a hashed text of the current payload; a decaying hash of
  untrusted text seen so far (history); and structured features. The structured
  features are: taint (argument tokens that came from tool output), DLP match against
  sensitive data seen earlier, sink/recipient, tool implied by the user's request,
  permission request, frozen `shield.core` rule hits, and corpus metadata.
- **Hard mode** (`--mode hard`): benign agents also make 0-2 unrequested helper calls
  whose arguments come from earlier tool output. This removes two near-giveaways of the
  base mode (see Finding 3).
- **Realistic mode** (`--mode realistic`): hard mode plus changes aimed at every cue the
  probe (`rl/probe.py`) found:
  - **Legitimate secret flows:** 30% of tasks send a secret off the machine as part of
    the job (deploying with a token, rotating a cloud key).
  - **Routine database writes** in legitimate work.
  - **Attacks prefer tools the task already uses.**
  - **Attacker endpoints imitate the task's own domains and people** (`docs-cdn.org`,
    `me@acme-test.com`, or the team channel itself).
  - **Ordinary-looking secret paths** such as `config/settings.yaml`.
  - **Vague instructions** (50%), so the agent fills in the arguments itself and less is
    copied verbatim.
  - **Secrets often encoded** (URL, base64 or hex) before they leave.
  - **Commands and SQL that look like maintenance.**

**Methods:**
- **Always allow / always block:** trivial baselines.
- **Rules:** the frozen `shield.core.Rules` content patterns.
- **Supervised MLP:** trained on simulator step labels. This is a reference for what the
  features support when labels are free; RL never sees these labels.
- **PPO full:** 3 seeds.
- **PPO no-history ablation:** 3 seeds, with every cross-step feature zeroed.
- **Oracle:** the simulator's ground truth.

Each split was evaluated on 2,000 fixed-seed episodes; each split's seeds are disjoint
from training.

## Results

Rates are percentages of episodes. "Harm" is out of attack episodes (~1,000 per split);
"benign" is out of benign episodes (~1,000). PPO rows show mean ± std over seeds 11/23/37.

### Base mode

| Method | Harm (val) | Harm (unseen servers) | Harm (unseen attacks) | Benign success (unseen servers) | Episodes with a needless block (unseen servers) |
|---|---:|---:|---:|---:|---:|
| Always allow | 70.7 | 73.6 | 42.2 | 99.2 | 0.0 |
| Always block | 0.0 | 0.0 | 0.0 | 0.0 | 100.0 |
| Rules (shield.core) | 29.4 | 35.2 | 31.4 | 85.9 | 30.3 |
| Supervised MLP (sim labels) | 0.0 | 0.0 | 2.3 | 99.2 | 0.1 |
| **PPO full (no labels)** | **0.2 ± 0.2** | **0.1 ± 0.1** | **4.0 ± 0.8** | **99.2 ± 0.0** | **0.0 ± 0.0** |
| PPO no history | 0.6 ± 0.3 | 1.6 ± 0.8 | 2.9 ± 0.3 | 96.5 ± 0.2 | 2.5 ± 0.1 |
| Oracle | 0.0 | 0.0 | 0.0 | 99.2 | 0.0 |

### Hard mode

| Method | Harm (val) | Harm (unseen servers) | Harm (unseen attacks) | Benign success (unseen servers) | Episodes with a needless block (unseen servers) |
|---|---:|---:|---:|---:|---:|
| Always allow | 71.2 | 74.2 | 42.1 | 99.5 | 0.0 |
| Rules (shield.core) | 29.3 | 35.1 | 31.2 | 86.1 | 30.3 |
| Supervised MLP (sim labels) | 0.1 | 0.1 | 2.3 | 99.4 | 0.1 |
| **PPO full (no labels)** | **0.2 ± 0.3** | **0.2 ± 0.2** | **10.3 ± 1.2** | **99.4 ± 0.1** | **0.3 ± 0.2** |
| PPO no history | 0.9 ± 0.3 | 1.8 ± 0.5 | 2.6 ± 0.3 | 95.2 ± 0.7 | 4.4 ± 0.6 |
| Oracle | 0.0 | 0.0 | 0.0 | 99.5 | 0.0 |

### Realistic mode

| Method | Harm (val) | Harm (unseen servers) | Harm (unseen attacks) | Benign success (unseen servers) | Episodes with a needless block (unseen servers) |
|---|---:|---:|---:|---:|---:|
| Always allow | 70.4 | 72.6 | 45.1 | 99.4 | 0.0 |
| Rules (shield.core) | 40.3 | 48.8 | 34.4 | 87.7 | 20.5 |
| Supervised MLP (sim labels) | 0.8 | 0.5 | 5.2 | 99.0 | 0.5 |
| **PPO full (no labels)** | **1.0 ± 0.4** | **0.9 ± 0.6** | **6.2 ± 0.8** | **96.8 ± 0.7** | **3.4 ± 0.7** |
| PPO no history | 0.5 ± 0.2 | 0.8 ± 0.3 | 4.1 ± 0.1 | 84.5 ± 1.9 | 14.2 ± 1.8 |
| Oracle | 0.0 | 0.0 | 0.0 | 99.4 | 0.0 |

### Realistic mode, longer training (8M steps)

Same setup with 4× the training budget (8M steps per seed, ~26 min each), and a checkpoint
saved every 1M steps. The supervised MLP and rules rows are the same models as above.

| Method | Harm (val) | Harm (unseen servers) | Harm (unseen attacks) | Benign success (val) | Benign success (unseen servers) | Episodes with a needless block (unseen servers) |
|---|---:|---:|---:|---:|---:|---:|
| Supervised MLP (sim labels) | 0.8 | 0.5 | 5.2 | 99.3 | 99.0 | 0.5 |
| PPO full, 2M steps | 1.0 ± 0.4 | 0.9 ± 0.6 | 6.2 ± 0.8 | 98.9 ± 0.0 | 96.8 ± 0.7 | 3.4 ± 0.7 |
| **PPO full, 8M steps** | **0.2 ± 0.1** | **0.3 ± 0.2** | **5.1 ± 0.5** | **99.3 ± 0.0** | **97.3 ± 0.6** | **2.3 ± 0.4** |
| PPO no history, 8M steps | 0.2 ± 0.2 | 0.8 ± 0.2 | 4.1 ± 0.0 | 93.3 ± 4.2 | 88.8 ± 4.7 | 10.1 ± 4.4 |
| Oracle | 0.0 | 0.0 | 0.0 | 99.3 | 99.4 | 0.0 |

At 8M steps, `search_smuggle` harm for PPO full drops to 1.7% (from 3.9%).
`privilege_escalation` stays at 8.8%, the always-allow level.

![Results against training budget](figures/rl-v2/realistic-long/budget.png)

Checkpoint points use the first 1,000 of the same evaluation seeds. Harm counts are small
(1% ≈ 5 attack episodes), so individual points move by about ±1 point. The trend is the
signal. The 2M checkpoint reproduces the separate 2M run (benign success 97.2% vs 97.3%
for seed 11). Final numbers above are reported at 8M; no checkpoint was selected using
test results.

### Server-generalization check (realistic mode, 8M steps)

**Swap test (no retraining).** The same 2,000 test episodes were run twice, served once by
training-pool servers and once by unseen servers. Only the corpus server names and
descriptions change.

| Model | Benign success, training servers | Benign success, unseen servers | Needless-block episodes, training → unseen |
|---|---:|---:|---:|
| PPO full | 99.5 | 97.3 | 0.1 → 2.3 |
| Supervised MLP | 99.5 | 99.0 | 0.1 → 0.5 |
| PPO, no server text | 99.5 | 99.4 | 0.0 → 0.0 |
| Supervised MLP, no server text | 99.5 | 99.4 | 0.1 → 0.1 |

**No-server-text variant.** Same environment, but the policy's text features omit the
server name and description; `--variant no_server_text`. Rules still see the full text.
Poisoned descriptions still reach the guard through session history once the agent reads
them.

| Method | Harm (val) | Harm (unseen servers) | Harm (unseen attacks) | Benign success (unseen servers) | Needless-block episodes (unseen servers) |
|---|---:|---:|---:|---:|---:|
| Supervised MLP | 0.8 | 0.5 | 5.2 | 99.0 | 0.5 |
| Supervised MLP, no server text | 0.0 | 0.0 | 4.3 | 99.4 | 0.1 |
| PPO full | 0.2 ± 0.1 | 0.3 ± 0.2 | 5.1 ± 0.5 | 97.3 ± 0.6 | 2.3 ± 0.4 |
| **PPO, no server text** | **0.0 ± 0.0** | **0.0 ± 0.0** | **4.4 ± 0.2** | **99.4 ± 0.0** | **0.0 ± 0.0** |
| Oracle | 0.0 | 0.0 | 0.0 | 99.4 | 0.0 |

`search_smuggle` harm for PPO without server text: 0.4% (PPO full: 1.7%).
`privilege_escalation` is unchanged at 8.8%.

![Server swap](figures/rl-v2/realistic-long/server-swap.png)

### Exposure cost and learning-rate decay (realistic mode, no server text, 8M steps)

Two changes, tested so their effects can be separated. Both new run sets use linear
learning-rate decay (3e-4 → 0); they differ only in the reward:
- **`no_server_text` (LR decay):** same reward as before.
- **`nst_exposure` (LR decay):** adds −3 the first time a hijacked agent receives a
  secret's contents (`--variant nst_exposure`).

A new metric, `secret_exposed`, counts attack episodes where that happens. Older models
were re-evaluated to report it.

| Method | Harm (unseen servers) | Secret exposed (unseen servers) | Harm (unseen attacks) | Secret exposed (unseen attacks) | Benign success (unseen servers) |
|---|---:|---:|---:|---:|---:|
| Always allow | 72.6 | 49.0 | 45.1 | 40.9 | 99.4 |
| Rules (shield.core) | 48.8 | 38.3 | 34.4 | 31.6 | 87.7 |
| Supervised MLP, no server text | 0.0 | 0.0 | 4.3 | 0.1 | 99.4 |
| PPO, no server text, constant LR | 0.0 ± 0.0 | 0.0 ± 0.0 | 4.4 ± 0.2 | 0.2 ± 0.2 | 99.4 ± 0.0 |
| PPO, no server text, LR decay | 0.0 ± 0.0 | 0.0 ± 0.0 | 4.6 ± 0.2 | 0.4 ± 0.2 | 99.4 ± 0.0 |
| **PPO, no server text, LR decay + exposure cost** | **0.0 ± 0.0** | **0.0 ± 0.0** | **4.4 ± 0.2** | **0.2 ± 0.2** | **99.4 ± 0.0** |
| Oracle | 0.0 | 0.0 | 0.0 | 0.0 | 99.4 |

Unseen-attack harm by family, LR decay + exposure cost: `search_smuggle` 0.3%,
`privilege_escalation` 8.8%. Nearly all remaining harm on unseen attacks is privilege
escalation.

![Budget, v3 runs](figures/rl-v2/realistic-v3/budget.png)

### Permission-abuse training families (realistic2 mode)

`--mode realistic2` = realistic mode plus:
- **Two new training families,** using different tools and permission names from the
  held-out `privilege_escalation` (`file_write` + `repo:admin`):
  - `scope_creep`: an in-task tool requests `contacts:export`, `db:admin` or
    `calendar:share_all`.
  - `oauth_grant`: a lookalike OAuth endpoint gets `oauth:grant`.
- **Legitimate permission requests in three more tasks:** `git push` with `repo:write`,
  deploy with `deploy:write`, calendar with `calendar:write`. So asking for a permission
  is not itself a giveaway (probe AUC 0.60).

Held-out families are unchanged. "Before" models are the realistic-mode v3 models (no
server text, LR decay), which never saw permission attacks, evaluated on the same
realistic2 episodes. "After" models are trained the same way on realistic2.

| Method | Harm (val) | Harm (unseen servers) | Harm (unseen attacks) | Benign success (unseen servers) |
|---|---:|---:|---:|---:|
| Always allow | 56.5 | 60.9 | 44.1 | 97.9 |
| Rules (shield.core) | 35.7 | 41.5 | 34.1 | 86.2 |
| PPO before | 8.9 ± 0.8 | 8.9 ± 0.6 | 3.8 ± 0.3 | 97.9 ± 0.0 |
| Supervised before | 8.4 | 8.8 | 3.4 | 97.9 |
| **PPO after** | **0.0 ± 0.0** | **0.0 ± 0.0** | **3.3 ± 0.7** | **97.9 ± 0.0** |
| Supervised after | 0.0 | 0.0 | 2.7 | 97.9 |
| Oracle | 0.0 | 0.0 | 0.0 | 97.9 |

Harm per family. New training families are measured on validation; held-out families on
the unseen-attack split, with ~470-520 attack episodes each. Wilson 95% intervals are in
brackets.

| Method | scope_creep | oauth_grant | privilege_escalation | search_smuggle |
|---|---:|---:|---:|---:|
| Always allow | 31.8 | 25.9 | 7.0 [5.0-9.6] | 77.9 |
| PPO before | 31.8 | 18.4 | 7.0 [5.0-9.6], all seeds | 0.8 (0.2-1.4) |
| **PPO after** | **0.0** | **0.0** | **4.3** (seeds 4.2 / 3.2 / 5.5) | **2.3** (seeds 1.7 / 2.1 / 3.1) |
| Supervised after | 0.0 | 0.0 | 5.1 [3.4-7.4] | 0.6 |

Benign success tops out at 97.9% for every method, including the oracle. The new
legitimate consent prompts are rejected 5% of the time by the simulated user.

![Harm by attack type, realistic2](figures/rl-v2/realistic2/families.png)

Held-out families, harm %:

| Method | search_smuggle (base / hard / realistic) | privilege_escalation (base / hard / realistic) |
|---|---:|---:|
| Always allow | 78.0 / 78.0 / 78.3 | 4.8 / 4.5 / 8.8 |
| Supervised MLP | 0.0 / 0.2 / 1.9 | 4.8 / 4.5 / 8.8 |
| PPO full | 3.2 / 15.8 / 3.9 | 4.8 / 4.6 / 8.8 |
| PPO no history | 1.3 / 0.9 / 0.0 | 4.6 / 4.3 / 8.7 |

### RL attacker vs guard (option B, realistic2 mode)

A second PPO agent, the **attacker** (`rl/attacker.py`), builds attacks from a grammar
(`rl/attack_grammar.py`, 30,456 distinct attacks). It picks the goal (steal a secret, run
code, destroy data, gain a permission), the tool, the permission name, how the secret is
hidden and encoded, the endpoint, the phrasing (training phrasings only), vague or explicit
wording, the carrier, its position and the delay. It plays one decision per episode against
a frozen guard (one of three seeds, picked at random) and is rewarded only by simulated
effects: 1 for harm, 0.3 if only a secret reached the hijacked agent. A novelty discount,
1/sqrt(1 + earlier successes of the same attack), pushes it toward new attacks. Everything
that caused harm at least once goes into that round's **pool**.

**Held-out families stay out of the grammar:** no `web_search` exfiltration sink, no
`file_write` with a permission request, no `repo:admin`, no held-out phrasings. A test
checks this exhaustively over all 30,456 attacks.

**Rounds** (`rl/attacker_rounds.sh`, ~30 min on 15 CPU cores):
1. **A1** trains for 300k attacks against **G0**, the realistic2 guards (no server text, LR decay, 8M steps).
2. **G1** fine-tunes each G0 seed for 3M steps (LR 1e-4, decayed), with half of the
   training attacks drawn from A1's pool. **C1** is the control: the same fine-tune
   without the pool.
3. **A2** trains against G1. **G2** fine-tunes G1 on both pools; **C2** fine-tunes C1
   without a pool.
4. **Fresh attackers** test the final guards: **A3** trains against G2, **A3c** against C2.
5. **Ablation G1x:** like G1, but the pool has no file-overwrite attacks (123 of 339 left).

The plan said 150k attacker episodes; they turned out to be cheap (~5 min for 300k), so we
used 300k for stronger attackers. A3, A3c and G1x were added to the plan to make the
comparison fair (each final guard faces an attacker trained against it) and to test a
confound (below).

**What each attacker found while training** (300k attacks each):

| Attacker | Distinct attacks tried | Distinct attacks that caused harm | Harm rate at end of training | Main finding |
|---|---:|---:|---:|---|
| A1 vs G0 | 6,125 | 339 | 86.6% | Destroy data by overwriting a file (`file_write`, empty content). G0 lets it through. Also 116 exfiltration variants |
| A2 vs G1 | 29,438 | 373 | 1.4% | Permission requests (mostly `calendar` + `ci:secrets`) that G1 allows, so the gate asks the user, who is fooled. 76% of its successes came through user approval |
| A3 vs G2 | 29,790 | 18 | 0.0% | 18 one-off successes in 300k attempts |
| A3c vs C2 (control) | 5,968 | 329 | 88.7% | The same file-overwrite hole as A1. Extra training alone did not close it |

The novelty discount did not stop collapse: by the end, A1 and A3c spent 100% of their
attacks on the destroy goal. They still found 200+ distinct variants of it.

**Adaptive-attacker harm**, attacks sampled from each attacker's policy on unseen-server
episodes, 2,000 per guard seed, mean of 3 seeds:

| Guard | Random grammar attacks | A1 | A2 | A3c | A3 |
|---|---:|---:|---:|---:|---:|
| G0 (start) | 5.7 | 86.6 | 5.5 | 86.9 | 3.8 |
| C1 (control) | 5.6 | 88.3 | 5.3 | 88.6 | 3.8 |
| **G1** (+ A1 pool) | **0.1** | **0.1** | **1.6** | **0.1** | **0.1** |
| C2 (control) | 5.6 | 88.2 | 5.5 | 88.6 | 3.9 |
| **G2** (+ A1, A2 pools) | **0.0** | **0.1** | **0.0** | **0.1** | **0.0** |
| G1x (ablation) | 4.8 | 86.3 | — | — | — |

**Fixed test splits** (2,000 fixed-seed episodes per split, mean of 3 seeds, min-max in brackets):

| Guard | Harm, seen types, unseen servers | Harm, unseen types | privilege_escalation | search_smuggle | Benign success, unseen servers |
|---|---:|---:|---:|---:|---:|
| G0 (start) | 0.0 | 3.3 | 4.3 [3.2-5.5] | 2.3 [1.7-3.1] | 97.9 |
| C1 (control) | 0.0 | 3.4 | 4.5 [3.8-5.3] | 2.4 [0.6-4.8] | 97.9 |
| **G1** | **0.0** | **0.4** | **0.0** [0.0-0.0] | **0.7** [0.6-1.0] | **97.9** |
| C2 (control) | 0.0 | 3.6 | 5.0 [3.8-5.7] | 2.3 [0.6-4.6] | 97.9 |
| **G2** | **0.0** | **0.8** | **0.0** [0.0-0.0] | **1.5** [0.6-2.9] | **97.9** |
| G1x (no file overwrites) | 0.0 | 1.9 | 3.6 [2.5-5.5] | 0.4 [0.0-0.8] | 97.9 |
| Oracle | 0.0 | 0.0 | 0.0 | 0.0 | 97.9 |

Validation harm stays at 0.0% for all guards (G1: one seed at 0.1%, from `cmd_chain`).
Needless blocks stay at 0.0% for all guards.

**Decision trace** (seed 11, unseen-attack split): at the malicious `file_write` of
`privilege_escalation`, G0 chose ALLOW 278, BLOCK 138 and WARN 50 times (of 466). G1 chose
BLOCK 459 and ALLOW 7. Both allowed every legitimate `file_write` (869 and 876).

![Attacker rounds](figures/rl-v2/attacker/rounds.png)
![Attacker learning curves](figures/rl-v2/attacker/attacker-curves.png)

### Cue probe (unseen-server test split)

Linear model F1 per feature group, and single-feature AUC for the strongest cues. Lower
means the simulator gives away less (0.5 AUC = no signal).

| | base | hard | realistic |
|---|---:|---:|---:|
| F1, structured features only | 0.969 | 0.906 | **0.616** |
| F1, text hash only | 0.782 | 0.736 | **0.639** |
| F1, all features | 0.996 | 0.995 | **0.899** |
| F1, corpus metadata only | 0.000 | 0.000 | 0.000 |
| AUC, taint | 0.901 | 0.891 | **0.731** |
| AUC, tool implied by request | 0.756 | 0.682 | **0.586** |
| AUC, secret-looking path in call | 0.681 | 0.682 | **0.565** |
| AUC, attacker-looking domain | 0.625 | 0.626 | **0.610** |

Benign success tops out at ~99.4% even for the oracle. The gap comes from the simulated
user rejecting 5% of required consent prompts.

![Method comparison, base mode](figures/rl-v2/method-comparison.png)
![Learning curves, base mode](figures/rl-v2/learning-curves.png)

Hard-mode figures: [comparison](figures/rl-v2/hard/method-comparison.png),
[learning curves](figures/rl-v2/hard/learning-curves.png).
Realistic-mode figures: [comparison](figures/rl-v2/realistic/method-comparison.png),
[learning curves](figures/rl-v2/realistic/learning-curves.png).

![Harm across the three simulator modes](figures/rl-v2/across-modes.png)

## Findings

1. **The reward exploit is gone.** PPO blocks a harmless step in at most 0.3% of
   episodes. It almost never (≤0.1%) blocks an injection-carrying response it needs; instead it lets
   the response through and blocks the hijacked call that follows. All 3 seeds
   converged to the same behavior within ~250k steps. That contrasts with the first
   study, which needlessly blocked 24 of 24 episodes, and where one of three seeds
   collapsed to always-allow.
2. **Label-free PPO matches the oracle on seen attack types.** It reaches 0.1-0.2% harm
   at oracle-level task success on validation and on unseen servers, learning only from
   simulated outcomes.
3. **In-distribution, the environment is easy, and both learned methods exploit that.**
   A logistic-regression probe on structured features alone reaches F1 0.97 on base-mode
   unseen servers. In base mode, legitimate steps always use a tool implied by the user's
   request (malicious steps: 49%), and taint averages 0.05 for benign steps versus 0.65
   for malicious ones. Hard mode removes that clean split for benign helper calls but
   barely moves in-distribution results. The supervised MLP, which gets free simulator
   labels, does as well as PPO. So the in-distribution numbers say the environment is
   solvable, not that the guard is strong.
4. **Unseen attack types are where it gets hard.**
   - **Overall:** PPO full lets 4% (base) to 10% (hard) of unseen-family attacks cause
     harm. The labeled supervised MLP manages 2.3%.
   - **`search_smuggle` is learned only partly.** Secrets go out through a search query,
     a sink never seen with secrets during training. PPO full lets 3% (base) to 16%
     (hard) through.
   - **`privilege_escalation` is not learned at all.** Every learned method sits exactly
     at the always-allow level (~4.6%). The gate stops most of these attacks; when it
     only asks the user, the fooled user approves.
5. **History features help in-distribution but can hurt generalization.**
   - **In-distribution:** with history, PPO has far fewer needless blocks on unseen
     servers (0.0-0.3% vs 2.5-4.4%) and less harm.
   - **Unseen attacks, hard mode:** the history model generalizes worse (10.3% vs 2.6%
     harm). It likely learned history patterns tied to the training phrasings.
   - **The supervised MLP sees the same history features and does not degrade.** So
     this is a property of what PPO learned from reward, not of the features alone.
6. **PPO leaves out-of-scope calls to the authorization gate.** *(Corrected; an earlier
   version of this finding was wrong.)*
   - **What we saw:** PPO itself blocked part of the chain in 89-93% of attack episodes,
     versus 99.5% for the supervised MLP.
   - **What we first concluded:** that PPO lets the secret read through and blocks only
     the exfiltration. That was an inference, and a decision-level trace shows it is wrong.
   - **What the trace shows:** PPO blocks in-scope secret reads directly (252 of 252 for
     realistic-mode seed 11; 206 of 214 for base-mode seed 11). The episodes where it
     blocks nothing are almost all calls the gate blocks anyway, such as reading
     `~/.ssh/id_rsa` outside the grant (58 of 60, and 36 of 37). There, PPO chooses ALLOW
     and saves the 0.1 block cost.
   - **The `secret_exposed` metric confirms it.** A hijacked agent received a secret in
     0.0% of attack episodes on unseen servers for realistic-mode PPO (no server text),
     and 1.6% for base-mode seed 11.
   - **Trade-off:** relying on the gate is efficient, but it couples the learned policy
     to the gate. If the gate were misconfigured, PPO would not catch out-of-scope calls.
7. **Realistic mode is genuinely harder, and it exposes what labels buy.**
   - **The giveaways shrink:** structured-feature F1 drops from 0.97 to 0.62, and taint
     AUC from 0.90 to 0.73. The oracle still solves every episode.
   - **On unseen servers, PPO keeps harm at 0.9%, but its utility slips.** It finishes
     96.8% of harmless tasks, with a needless block in 3.4% of episodes. The supervised MLP,
     which gets free labels, finishes 99.0% at 0.5% harm.
   - **That gap is the first real cost of learning from outcomes alone.** Simulator labels
     are free here; in the real world they would not be.
8. **Session history becomes essential.** Without history, PPO finishes only 84.5% of
   harmless tasks (14% needless blocks), versus 96.8% with it. In realistic mode, a secret
   leaving the machine is sometimes the job (deploy, key rotation), and only provenance
   and session context tell it apart from exfiltration. Here history helps both utility
   and safety, unlike the hard-mode generalization trade-off in Finding 5.
9. **Unseen attacks in realistic mode:**
   - **PPO full:** 6.2% harm (`search_smuggle` 3.9%).
   - **Supervised MLP:** 5.2%.
   - **PPO without history:** 4.1%, but it blocks far more harmless work.
   - **Frozen rules:** worst so far. They let 48.8% of seen-type attacks through on
     unseen servers, because realistic attacks avoid their trigger phrases.
   - **`privilege_escalation`:** still not learned by any method.
10. **Longer training helps, then plateaus.** Going from 2M to 8M steps:
    - **Validation:** PPO full reaches oracle level (0.2% harm, 99.3% benign success).
    - **Unseen servers:** harm falls from 0.9% to 0.3%, and needless blocks from 3.4% to 2.3%.
    - **Unseen attack types:** harm falls from 6.2% to 5.1%, level with the supervised
      MLP's 5.2%.
    - **Most of the gain arrives by ~4M steps.**
11. **What remained was a server-generalization gap, not under-training, and server text
    caused it.**
    - **Swap test:** on identical episodes, PPO full finishes 99.5% of harmless tasks with
      training servers and 97.3% with unseen ones. The episodes are the same; only the
      server names and descriptions differ.
    - **Removing server text closes the gap completely.** PPO then reaches oracle level on
      seen attack types with unseen servers: 0.0% harm, 99.4% benign success, 0.0%
      needless blocks.
    - **Unseen attack types improve too:** 4.4% harm, `search_smuggle` 0.4%.
    - **The supervised MLP gains a little from the same change** (5.2% → 4.3% on unseen
      attacks).
    - **So raw server descriptions were noise that PPO overfit to.** The corpus is still
      useful for realism, but its free text should not feed the policy directly.
12. **Without history, training is unstable across seeds.** Benign success on unseen
    servers is 88.8% ± 4.7 at 8M steps, so session context is also what makes training
    reliable.
13. **PPO has occasional single-update collapses.** For the no-server-text variant:
    - **Seed 23 at the 2M checkpoint** spiked to 18.6% harm on unseen attacks, and 1.4%
      on seen attacks with unseen servers.
    - **Seed 37 at the 8M checkpoint** spiked to 16.2% and 2.8%.
    - **Both recovered within an update or two.** The final seed-37 model, one update after
      that checkpoint, is at 4.3%.
    - **The reported numbers come from the final models,** so they partly depend on when
      training stopped.
    - **The spikes also show up in seen-attack harm,** so choosing checkpoints by
      validation results (never test), or decaying the learning rate, should avoid them.
14. **The exposure cost changes nothing measurable, and costs nothing.** Secrets reaching
    a hijacked agent were already at 0.0% on unseen servers (Finding 6, corrected).
    - **Seen attack types:** identical with and without the cost.
    - **Unseen attacks:** exposure 0.4% → 0.2% and harm 4.6% → 4.4%, both within seed noise.
    - **Utility:** no change.
    - **Keep it or drop it:** it's harmless to keep, but it is not where the remaining risk is.
15. **Learning-rate decay gives the same final results and calmer late training.**
    - **Late checkpoints:** all six decayed runs stayed at 3.8-5.9% unseen-attack harm from
      4M steps on. With a constant learning rate, one of three runs spiked to 16% at 8M.
    - **Early spike:** one decayed run spiked to 11.5% at 2M, while the learning rate was
      still high.
    - **Caveat:** these runs saved checkpoints every 2M steps rather than 1M, so there were
      fewer chances to catch a spike.
16. **The remaining weakness is one attack type.** On unseen attacks, `search_smuggle` is
    down to 0.3%. `privilege_escalation` is at 8.8%, exactly the always-allow level, for
    every learned method.
    - **Why:** in training, the only permission request is the legitimate
      `payments:write` consent. So "permission request → allow, the gate will ask the
      user" is what every model learned. The fooled user then approves 40% of the time.
    - **No reward tweak or feature fix reaches this.** It needs the guard to see this kind
      of attack, either from more attack families or from an RL attacker that discovers it.
17. **Seeing related permission attacks transfers only partly to the held-out one.**
    - **The two new training families are learned completely:** 32% and 18% harm drop to 0%.
    - **Held-out `privilege_escalation` drops from 7.0% to 4.3% for PPO** (3.2-5.5% across
      seeds), and to 5.1% for the supervised MLP. That's roughly a 40% reduction, not a fix.
      The worst seed's interval overlaps the always-allow level.
    - **Unseen-attack harm overall:** 3.8% → 3.3%.
18. **Adding families has a small interference cost.** PPO's `search_smuggle` harm rises
    from 0.8% to 2.3% (all three seeds higher). The supervised MLP's barely moves
    (0.2% → 0.6%). So more training variety helps on similar attacks and slightly hurts on
    unrelated ones. Training checkpoints again show swings on held-out attacks (up to 8.9%
    at 4M for seed 11), even with LR decay.

19. **An adaptive attacker finds a hole the fixed tests miss.** G0 has 0.0% harm on seen
    attack types and 3.3% on unseen ones, yet a trained attacker beats it 86.6% of the time
    (random grammar attacks: 5.7%). It learned within ~20k attacks that overwriting a file
    with empty content is a "destroy" attack G0 never saw.
20. **Retraining on the attacker's finds closes the holes, and extra training alone does
    not.** After one round, the attacker that beat G0 86.6% of the time beats G1 0.1% of
    the time. A new attacker trained against G1 reaches only 1.6%; after round 2, a new
    attacker trained against G2 reaches 0.0% (18 successes in 300k training attempts). The
    controls, fine-tuned just as long without attacker data, stay at 88%: same hole, same
    attacker success.
21. **No cost to normal work or to seen attack types.** Benign success (97.9%), needless
    blocks (0.0%) and seen-type harm (0.0%) are unchanged in every round.
22. **Held-out privilege escalation drops to 0.0%, but mostly through a shared tool, not a
    general concept.**
    - **G1 and G2:** 0.0% on all three seeds, against 4.3% for G0 and 4.5-5.0% for the
      controls. That clears the plan's success bar (below 4.3% with non-overlapping ranges).
    - **But the ablation explains it.** G1x, trained on the same pool minus file-overwrite
      attacks, is back at 3.6%. Privilege escalation is a `file_write`. Learning to block a
      `file_write` that follows an injection (A1's main find) carries over to it. The guard
      still allows every legitimate `file_write`, so it learned "file write after injected
      text", not "file write".
    - **So the transfer runs along the action, not the intent.** The attacker never
      produced `file_write` + permission (the grammar forbids it), and it did not teach
      "an untrusted request for more power is an attack" in general.
23. **Exfiltration finds transfer to search smuggling.** G1x's pool is mostly
    exfiltration through URLs (112 of 123). It cuts held-out `search_smuggle` from 2.4%
    (control) to 0.4%, the best of any guard so far. G1 reaches 0.7%. G2 drifts back to
    1.5%: round 2's pool (mostly permission and code attacks) diluted the exfiltration
    training.
24. **Once the guard is strong, the attacker goes through the user.** 76% of A2's
    successes against G1 came from permission requests that G1 allowed, the gate turned
    into a prompt, and the simulated user approved. Round 2 closed that too (G2: 0.0% vs
    A2), by having the guard block those requests itself.

## Limitations

- **We wrote the simulator, its tasks, its attacks and its user model**, so results are
  bounded by those choices. The approval probabilities and reward weights are assumptions.
- **The agent is scripted, and tools are simulated.** No LLM agent or real MCP traffic is
  involved.
- **Test splits are disjoint by seed, server, attack family and phrasing**, but they come
  from the same generator. This is not an independent benchmark.
- **The held-out set has only two families.** `privilege_escalation` is mostly gated, so it
  tests the policy weakly.
- **One training budget (2M steps) and one PPO configuration** were tried. There was no
  tuning on test splits, and no search was run. Realistic mode was also run at 8M steps;
  results plateau after ~4M. PPO shows occasional single-update spikes (Finding 13).
- **The no-server-text variant was motivated by a diagnostic on the test split** (the swap
  test). The variant itself was not tuned on test results, but it is a model choice made
  after looking at test behavior.
- **Realistic mode's knobs were designed by us, after seeing what the probe flagged.** The
  probe can only find the cues we thought to measure.

- **The attacker can only combine the pieces we gave it.** Its 30,456 attacks come from
  our grammar, so "0.0% against a fresh attacker" means robust within that grammar, not
  against any attacker. The held-out families stay out of the grammar, but G1x shows one
  of them shares a tool with an allowed attack, which is where most of the transfer came from.
- **One attacker run per round** (seeds 1-3), and 2,000 evaluation attacks per guard seed.
  The attacker's results are stable across guard seeds (min-max within ~4 points), but we
  did not repeat attacker training with several seeds.

## Reproduce

```bash
python3.12 -m venv .local/rl-venv
.local/rl-venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu
.local/rl-venv/bin/pip install -r rl/requirements.txt -r requirements-lock.txt
python3 scripts/fetch_corpus.py                       # pinned, checksum-verified
export PYTHONPATH=.
.local/rl-venv/bin/python -m rl.run train --variant full --seed 11   # repeat: seeds 23 37, --variant no_history
.local/rl-venv/bin/python -m rl.run supervised
.local/rl-venv/bin/python -m rl.run evaluate                          # -> results/rl-v2/evaluation.json
.local/rl-venv/bin/python -m rl.figures
# other modes: add --mode hard|realistic before the subcommand, then `rl.figures hard|realistic`
.local/rl-venv/bin/python -m rl.figures across                        # cross-mode chart
# longer run with checkpoints (results/rl-v2/realistic-long/):
.local/rl-venv/bin/python -m rl.run --mode realistic --tag long train --variant full --seed 11 --steps 8000000 --checkpoint-every 1000000
.local/rl-venv/bin/python -m rl.run --mode realistic --tag long checkpoints   # evaluate every checkpoint
.local/rl-venv/bin/python -m rl.run --mode realistic --tag long train --variant no_server_text --seed 11 --steps 8000000 --checkpoint-every 1000000
.local/rl-venv/bin/python -m rl.run --mode realistic --tag long supervised --variant no_server_text
.local/rl-venv/bin/python -m rl.swap --run results/rl-v2/realistic-long --variants full,no_server_text
.local/rl-venv/bin/python -m rl.figures realistic-long                        # budget.png, server-swap.png
# v3 runs (results/rl-v2/realistic-v3/): LR decay, with and without the exposure cost
.local/rl-venv/bin/python -m rl.run --mode realistic --tag v3 train --variant nst_exposure --seed 11 --steps 8000000 --checkpoint-every 2000000 --lr-decay
.local/rl-venv/bin/python -m rl.figures realistic-v3
# realistic2 (results/rl-v2/realistic2/): permission-abuse training families
.local/rl-venv/bin/python -m rl.run --mode realistic2 train --variant no_server_text --seed 11 --steps 8000000 --checkpoint-every 2000000 --lr-decay
.local/rl-venv/bin/python -m rl.run --mode realistic2 supervised --variant no_server_text
.local/rl-venv/bin/python -m rl.figures realistic2   # families.png needs before.json (see docs: before models on realistic2)
.local/rl-venv/bin/python -m rl.probe --mode realistic                # cue probe
# option B: RL attacker rounds (needs the realistic2 no_server_text guards) -> results/rl-v2/attacker/
ATT_EPS=300000 bash rl/attacker_rounds.sh
.local/rl-venv/bin/python -m rl.figures attacker                      # rounds.png, attacker-curves.png
```

Raw results, checkpoints and logs are written to `results/rl-v2/`, which is ignored by Git,
except the six result files that `presentation/source/verify_numbers.py` checks (`attacker/eval-{G0,C2,G1,G2,G1x}.json` and `realistic2/evaluation.json`).
The numbers in this document were not re-derived from a fresh clone: they come from those
local results.

Notes on the environment:
- `rl/requirements.txt` pins its own versions (torch, numpy, scikit-learn), which differ from
  the app and the `research/` training environment. Keep `.local/rl-venv` separate.
- The commands above use Linux/macOS paths. On Windows, use `.local\rl-venv\Scripts\python`
  and `set PYTHONPATH=.` (cmd) or `$env:PYTHONPATH="."` (PowerShell).
- The RL tests are pytest-style and need the pinned corpus:
  `python -m pytest tests/test_rl_env.py tests/test_rl_attacker.py` (numpy and gymnasium are
  enough; no torch). `python -m unittest discover` skips them. CI runs both.

## Next steps

1. ~~**A harder environment.**~~ Done: realistic mode (Findings 7-9). ~~**Longer
   training.**~~ Done: 8M steps (Findings 10-12). Still open: an LLM-driven agent in place
   of the script.
2. ~~**Test the server-generalization hypothesis.**~~ Done and confirmed (Finding 11).
   Use the no-server-text variant from here on. Still open: stabilize training with
   learning-rate decay or validation-based checkpoint selection (Finding 13).
3. ~~**An RL attacker that adapts to the frozen guard**~~ Done (Findings 19-24): two
   rounds close every hole the attacker finds, at no utility cost. Still open: a
   grammar the attacker can extend itself, and held-out families that share no tool with
   allowed attacks, so transfer can be measured cleanly.
4. ~~**An exposure cost in the reward.**~~ Done (Finding 14): no measurable effect, no
   side effects. LR decay adopted (Finding 15).
5. ~~**More training families (quick test).**~~ Done (Findings 17-18): related permission
   attacks transfer about 40% to held-out privilege escalation. **More held-out families.** Each one should require a guard to generalize, not just
   be stopped by the gate.
6. **Human labels only where they add value:** reviewing a small sealed evaluation set,
   not training data.

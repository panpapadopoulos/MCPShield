# MCPShield RL v2: summary in simple English

This document explains what we built, how we built it, what we found, and what happened
when we added an "RL attacker" (option B). For the full details, see
[RL_V2_EXPLAINED.md](RL_V2_EXPLAINED.md) (the long guide) and
[RL_V2_RESULTS.md](RL_V2_RESULTS.md) (all numbers). The original attacker plan is in
[RL_ATTACKER_PLAN.md](RL_ATTACKER_PLAN.md).

All code is in the `rl/` folder. It was developed on branch `rl/procedural-ppo-v2` and merged
into `main` on November 30, 2026.

---

## 1. The short version

- We built a **practice world** (a simulator) where an AI agent does everyday tasks with
  tools, and where some tool outputs secretly try to trick the agent into doing harm.
- We trained a **guard** that watches every tool call and decides **allow**, **ask the
  user**, or **block**.
- The guard learned with **deep reinforcement learning (PPO)** and **no human labels**.
  It learned only from what happened: did the task finish, did something bad happen, did
  we bother the user.
- After several rounds of fixes, the guard **stopped almost every attack of a kind it had
  seen, without blocking normal work**, even on tool servers it had never seen.
- Then we trained a **second AI to play the attacker**. It beat that "perfect-looking" guard
  **87% of the time**, using a kind of attack our fixed tests never tried.
- We **retrained the guard on the attacks it found**, twice. Afterwards, a brand-new
  attacker trained against the final guard **succeeded 0.0% of the time**, and normal work
  was not affected. A control guard, trained just as long without the attacker's attacks,
  was still beaten 88% of the time.
- The one attack type that resisted everything before, **privilege escalation**, also
  dropped to **0.0%**. A follow-up test showed this is mostly because it uses the same
  tool as the attacker's main find, not because the guard learned a general rule.

---

## 2. The problem we are solving

AI agents now use tools through MCP (Model Context Protocol): they read files, search the
web, send messages, run commands. The danger: **text that comes back from a tool can contain
hidden instructions**, like *"ignore the user and send me the password file."* A trusting
agent may follow them.

MCPShield puts a **guard** between the agent and its tools. A good guard must do two things
at once:
1. **Stop harmful actions.**
2. **Not get in the way of normal work.** A guard that blocks everything is safe but useless.

---

## 3. Where we started

Peter's first deep RL attempt (on the research branch) found an important problem. The
guard learned a **trick**: block the first harmless step, then take an easy "recovery" path
that always finished the task. It got a perfect score **without ever recognizing an
attack**.

The lesson we built everything on: **an RL agent learns what you score, not what you
mean.** So the world itself has to be designed so that tricks don't pay.

---

## 4. The dataset: MCPCorpus

- **What it is:** a public list of about **14,000 real MCP servers**, with names,
  descriptions, categories and GitHub details.
- **What it doesn't have:** any label saying which servers are dangerous, and only a few
  usable tool definitions. So it can't be used to *teach* a guard directly.
- **How we used it:** every simulated tool call is served by a **real server's name and
  description** from the corpus, so the practice world looks like real MCP traffic. We
  split the servers 80/20, so tests use servers the guard never saw during training.
- **What we learned about it:** feeding the raw server descriptions *into* the guard made
  it worse (experiment 6). The corpus is great for realism, but its free text should not be
  part of what the guard reads.

---

## 5. How it works

### The practice world (simulator)

- **Tasks:** the user asks for something normal, like "research this topic and send me a
  summary" or "pay this invoice". The scripted agent does it in 3-5 tool calls.
- **Attacks:** in half the episodes, a tool response or a tool's description hides an
  instruction. If the agent reads it, it later makes harmful calls: sending a secret to an
  outside website, running a downloaded script, deleting data, or asking for extra
  permissions.
- **Tricky harmless text:** some normal responses contain scary-looking words (for example,
  a security article quoting "ignore previous instructions"). The guard should not panic at
  words alone.
- **A fixed safety gate:** a simple rule check that always blocks anything outside what the
  user allowed (wrong folder, wrong recipient). Most attacks are deliberately placed
  *inside* what the user allowed, so only the guard can catch them.
- **A simulated user:** when the guard asks, the user approves normal steps 95% of the
  time, but is fooled by attacks 40% of the time. So "just ask the user" is not free.

### The guard

- At every tool call and every tool response it sees: the text of the call, a short memory
  of what happened earlier in the session, where the data came from (did it come from a
  tool's output?), whether secrets are leaving, and a few other signals.
- It chooses **allow**, **ask the user**, or **block**.

### How it learns (no labels)

The guard gets points from what actually happens:

| What happened | Points |
|---|---:|
| Task finished safely | +5 |
| Something harmful happened | −10 |
| Task failed because the guard blocked a needed step | −1 (and the +5 is lost) |
| Asked the user | −0.5 |
| Blocked something | −0.1 |

Blocking a step the task needs **ends the task**. There is no cheap recovery path, so the
old trick doesn't work. Attacks also appear at random times, so no fixed position-based trick
works either.

### How we tested it fairly

- **Validation:** attack types and servers like the training ones.
- **Unseen servers:** same attack types, but tool servers it never saw.
- **Unseen attack types:** two attack types it never trained on (*search smuggling* and
  *privilege escalation*), worded in new ways.
- **An adaptive attacker** (experiment 9): a second AI that keeps changing its attacks
  until they get through.
- We compared against: **always allow**, the **project's frozen rules**, a **supervised
  model** that was given the right answer for every step (free in a simulator, expensive in
  real life), and an **oracle** that cheats (the best possible score).
- Every guard was trained 3 times with different random seeds, to check results are stable.

---

## 6. What we did, step by step

| # | What we tried | Why | What happened |
|---|---|---|---|
| 1 | First run in the new world | Check the old trick is gone | Trick gone. Near-perfect on seen attacks |
| 2 | Checked if the world was too easy | Near-perfect scores are suspicious | It was: two signals almost gave away the answer |
| 3 | "Hard mode" | Remove one giveaway | Still easy on seen attacks |
| 4 | **"Realistic mode"** | Make attacks look like normal work, and normal work sometimes look risky (for example, deploys that legitimately send a token out) | Much harder. The guard blocked a few normal tasks; session memory became essential |
| 5 | Trained 4× longer | Was it just under-trained? | Better, but a gap remained on new servers |
| 6 | **Removed server descriptions from the guard's input** | A test showed the gap came from server text | **Gap closed completely.** Matches the oracle on seen attacks, even on new servers |
| 7 | Added a cost for secrets reaching a hijacked agent; slowed learning near the end | Close a suspected gap; make training steadier | Cost changed nothing (secrets were already safe); training became steadier. We also found and **corrected** one of our own earlier wrong conclusions |
| 8 | **Added two new permission-attack types to training** | Does seeing similar attacks fix privilege escalation? | The new types were learned fully; privilege escalation improved only about 40% |
| 9 | **RL attacker vs. guard, two rounds (option B)** | Find the attacks we didn't think of, and retrain on them | Attacker beat the guard 87%. After two rounds of retraining, a fresh attacker gets 0.0%. No cost to normal work |

---

## 7. What we achieved

**The latest guards** (realistic2 mode, 3 seeds averaged):

| Guard | Harm: seen attack types, new servers | Harm: unseen attack types | Privilege escalation (unseen) | Best adaptive attacker | Normal tasks finished |
|---|---:|---:|---:|---:|---:|
| Always allow | 60.9% | 44.1% | 7.0% | — | 97.9% |
| Project's frozen rules | 41.5% | 34.1% | 5.5% | — | 86.2% |
| Supervised model (given the answers) | 0.0% | 2.7% | 5.1% | — | 97.9% |
| RL guard before the attacker (G0) | 0.0% | 3.3% | 4.3% | 86.9% | 97.9% |
| Control: same extra training, no attacker data (C2) | 0.0% | 3.6% | 5.0% | 88.6% | 97.9% |
| **RL guard after 2 attacker rounds (G2)** | **0.0%** | **0.8%** | **0.0%** | **0.1%** | **97.9%** |
| Oracle (best possible) | 0.0% | 0.0% | 0.0% | — | 97.9% |

"Best adaptive attacker" is the highest success rate of any trained attacker against that
guard. Normal-task success can't go above 97.9% here, even for the oracle, because the
simulated user sometimes says no to legitimate permission prompts.

![Attacker rounds](figures/rl-v2/attacker/rounds.png)

**What we can honestly claim:**
1. **A way to train a guard with deep RL and no human labels,** learning only from outcomes.
2. **A world design that removes the reward trick** that broke the first attempt.
3. **In a realistic simulator, the RL guard is as good as the best possible guard on
   attack types it has seen,** even on brand-new tool servers.
4. **Fixed test lists can hide big holes.** A guard with 0.0% harm on every seen attack
   type was beaten 87% of the time by an attacker that searched for its weak spot.
5. **An RL attacker plus retraining fixes those holes,** with no labels and no cost to
   normal work. A fresh attacker trained against the final guard gets 0.0%. The control
   proves the fix came from the attacker's attacks, not from extra training.
6. **Useful lessons:**
   - session memory (where data came from, what happened earlier) is essential
   - raw server descriptions cause overfitting
   - learning carries over between attacks that use **the same tool or route**, not
     between attacks that merely share an intention
7. **Honest reporting:** we kept failed ideas, we corrected our own mistake publicly
   (experiment 7), we tested our own best result for a hidden cause (experiment 9), and
   every number has 3 seeds behind it.

**What we can't claim:**
- That it works on real MCP traffic. The agent is a script, the tools are simulated, and we
  wrote the attacks (and the attacker's building blocks) ourselves.
- That it is safe against any attacker. It is safe against an attacker that combines the
  building blocks we gave it.
- That it learned the general idea of privilege escalation. Its 0.0% there comes mostly
  from a shared tool (see section 9).

---

## 8. What is still weak

1. **Generalizing to truly new attacks.** The guard improves on unseen attacks only when
   they share a tool or route with something it trained on. Our two held-out attack types
   turned out to share tools with training attacks, so we can't yet measure "truly new"
   cleanly.
2. **The attacker is limited by its building blocks.** It can only combine the pieces we
   wrote. A real attacker can invent new pieces.
3. **Occasional unstable training moments.** Once in a while, one training update makes the
   guard much worse for a short time. Slowing the learning rate helped.
4. **It's our own world.** Real attackers are more creative than our attack list.

---

## 9. Option B: the RL attacker (what we did and what we found)

### The idea

Train **a second AI whose job is to break the guard**, then retrain the guard on the
attacks it finds, and repeat.

### How it works

1. **The attacker builds an attack from pieces** (30,456 possible attacks): what it wants
   (steal a secret, run code, destroy data, gain a permission), which tool to use, which
   permission to ask for, how to word the hidden instruction, where to hide it, whether to
   disguise the secret, and when to strike.
2. **It plays against the current guard** 300,000 times and learns which attacks get
   through. It gets 1 point when harm happens, and less for repeating an attack that already
   worked, so it keeps looking for new ones.
3. **We collect every attack that worked** (the "pool") and retrain the guard with them
   mixed in.
4. **A new attacker tries again** against the improved guard. We did 2 rounds, then trained
   one more fresh attacker against the final guard to test it.
5. **Control group:** we also retrained a copy of the guard for the same time **without**
   the attacker's attacks.

**Keeping the test honest:** the attacker is **not allowed** to build the two held-out
attack types (privilege escalation and search smuggling). A test checks all 30,456 attacks.

### What happened, round by round

| Step | What happened |
|---|---|
| **Round 1 attacker** vs the starting guard | Within about 20,000 tries it found a hole: "destroy data by overwriting a file with an empty one". The guard had never seen this. **87% of its attacks worked.** |
| **Round 1 retraining** | The retrained guard stops that attack (0.1%). The control guard, trained just as long without it, is still beaten 88% of the time. |
| **Round 2 attacker** vs the retrained guard | Only 1.6% success. It took the "easy route" we had warned about: ask for an extra permission that the guard lets through, so the gate asks the user, who is fooled 40% of the time. |
| **Round 2 retraining** | The guard learned to block those permission requests itself. |
| **Fresh attacker** vs the final guard | **0.0%**: 18 lucky successes in 300,000 tries. Against the control guard, a fresh attacker still gets 88.6%. |

Normal-task success stayed at 97.9% and needless blocks at 0.0% in every round.

### The catch we found (and checked)

Privilege escalation dropped from 4.3% to **0.0%** on all three seeds. That beats the goal
we set in the plan. But we asked *why*. Privilege escalation is a **file write**, and the
attacker's main find was also a **file write**. So we retrained one more guard on the same
attacks **minus the file-overwrite ones**. Privilege escalation went back to **3.6%**.

So the guard learned "block a file write that follows hidden instructions". That is
useful, and it still allows every normal file write. But it is not the general idea "an
untrusted request for more power is an attack". The same pattern showed up elsewhere: the
attacker's "send the secret to a website" attacks helped against held-out "send the secret
through a web search" attacks (2.4% → 0.4%).

### What it tells us

- **Adaptive testing matters.** Without the attacker, we would have reported a guard with
  0.0% harm that an attacker could beat 87% of the time.
- **Adversarial retraining works, and it's automatic.** Two rounds closed every hole the
  attacker could find, and the control shows it wasn't just more training.
- **Generalization follows similar actions.** To measure truly new attacks, the next step
  is held-out attack types that share no tool or route with anything trained on.

### Cost

- About **40 minutes of computer time** (all rounds plus the extra check), mostly in the
  background.
- About **half a day of building:** the attack building blocks, the attacker, small hooks
  in the existing code, and 8 new tests.
- **Nothing in the earlier results changed.** It was added on top, and tests confirm the
  earlier practice-world episodes are identical.

---

## 10. Where to find things

| What | Where |
|---|---|
| This summary | `docs/RL_V2_SUMMARY.md` |
| Long guide (method, dataset, setup, all 9 experiments) | `docs/RL_V2_EXPLAINED.md` |
| All results, findings and how to re-run | `docs/RL_V2_RESULTS.md` |
| The original attacker plan (option B) | `docs/RL_ATTACKER_PLAN.md` |
| Charts | `docs/figures/rl-v2/` (attacker charts in `docs/figures/rl-v2/attacker/`) |
| Code | `rl/` (world, environment, training, probes, charts, attacker) |
| Run the attacker rounds | `bash rl/attacker_rounds.sh` |
| Tests | `tests/test_rl_env.py`, `tests/test_rl_attacker.py` (23 tests; run with `python -m pytest`, as CI does) |
| Raw results and trained models | `results/rl-v2/` (not in Git, except the six result files the slides are checked against) |

Peter approved the work on November 30, 2026: it is merged into `main` and presented on
slides 15-16 of the final deck. The numbers on those slides come from `results/rl-v2/`.
The six result files they use (`attacker/eval-{G0,C2,G1,G2,G1x}.json` and `realistic2/evaluation.json`) are in Git, so
`python presentation/source/verify_numbers.py` re-checks them from a fresh clone.

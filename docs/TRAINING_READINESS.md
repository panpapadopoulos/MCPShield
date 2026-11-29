# Training readiness and execution

## November29 portable reproduction update

The original LLM-assisted annotations and fixed split now ship in
`data/reproduction/development-v1/`. `python -m research.reproduce --output
.local/reproduction-inputs-v1` regenerates the remaining inputs from the pinned
corpus, verifies all five original training file hashes and the complete 68-row
feature/target allocation, and performs no training. See
[REPRODUCIBILITY.md](REPRODUCIBILITY.md) for fresh-clone setup, exact fresh-output
training commands and checkpoint comparison. Historical commands below remain
execution records for the original preserved runs. No new training or independent
validation was performed by this packaging milestone.

## November18 actual development comparison and publication

The separately approved comparison completed all5 methods on the frozen24-case
development bank in32.20 minutes, with no training or tuning. The new opt-in
`--allow-llm-assisted-development` admits the actual LLM-assisted checkpoint
while preserving its evidence kind and requiring overall DEVELOPMENT_ONLY status.
The current scientific training gate is unchanged; synthetic smoke classifiers
remain excluded. Actual results/figures are in RESEARCH_REPORT.md. The default
local dashboard artifact is populated. Fresh clones now include the saved
development comparison in `artifacts/development-v1/`; no model download is
required to inspect it. Model inference/training remains separately provisioned.

Execution record (do not rerun into existing output):

```powershell
$env:MCPSHIELD_LLM_BASE_URL='http://127.0.0.1:11434/v1'
$env:MCPSHIELD_LLM_MODEL='qwen2.5:3b'
$env:MCPSHIELD_LLM_API_KEY='ollama'
$env:MCPSHIELD_LLM_TIMEOUT='120'
.\.local\ppo-venv\Scripts\python.exe -m research.delivery `
 --setfit-run .local/research-phase2/minilm-llm-development-v1 `
 --ppo-run .local/ppo-development-v2 --ppo-seed 11 --include-qwen `
 --allow-llm-assisted-development `
 --output .local/research-phase2/five-method-development-v1/comparison.json `
 --approve-development-comparison
```

Each completed episode and method is persisted. Partial/error methods have no
aggregate score. The run has a2700-second guard, actual model digests and raw
recommendations/latencies separate from approval receipts and enforcement.
The24 first-search targets are developer-provisional, not human-reviewed labels.
No global FPR or independent attack classification accuracy is asserted.

The current application image now builds and starts healthy. For a local saved-
result Docker demo, use a read-only report-directory mount and an explicit
container variable (setting only a host variable does not configure Compose):

```powershell
docker build -t mcpshield:dev .
$reports = (Resolve-Path '.local/research-phase2/five-method-development-v1').Path
docker run --rm --name mcpshield-results -p 127.0.0.1:8000:8000 `
 --cap-drop ALL --security-opt no-new-privileges `
 --mount "type=bind,source=$reports,target=/reports,readonly" `
 -e MCPSHIELD_RESEARCH_REPORT=/reports/comparison.json mcpshield:dev
```

The equivalent current image/Compose mount was tested on loopback8057 with bearer
auth. Supply your own API token for protected use. The report reader requires no
model packages/weights inside the application image; it displays actual saved
evaluation results, not live model inference. Do not publish raw datasets,
reviewer returns, model weights or credentials to Git.

## Separately authorized LLM-assisted development experiment

On November18 the owner approved one CPU MiniLM run using the disclosed LLM
annotations, without human-review or final-test claims. This is a separate route,
`research.train_llm_development`, with forced evidence tag
`LLM_ASSISTED_DEVELOPMENT_ONLY`. It verifies the original blind-form file hash,
dataset/episode hashes, complete annotation coverage, unchanged grouped splits,
historical exclusions, disjoint feature inputs and three-class support. No votes
or custody receipts are created, and the existing scientific-training gate is
unchanged. Annotation model identity is recorded as reported, not independently
verified. Validation scores mean agreement with those annotations, not established
security correctness.

The fixed allocation is55 train (38 ALLOWED/15 BLOCKED/2 WARNING) and13 validation
(9 ALLOWED/3 BLOCKED/1 WARNING). WARNING support is extremely limited. Configuration
is seed11, at most64 optimizer steps, one CPU thread, existing ModelConfig defaults
and a900-second wall-time guard around fitting. There is no automatic binary
conversion, seed search, budget extension or final-test access. No comparative
experiment is authorized by this training run. Later comparison/publication needs
the separately approved explicit LLM-assisted development opt-in described above;
the model must never silently become human-reviewed evidence.

Run artifacts are local at
`.local/research-phase2/minilm-llm-development-v1`; the original annotation file,
review forms/ledger and pretrained MiniLM snapshot are preserved. This command is
an execution record, not authorization to repeat training:

```powershell
.\.local\ppo-venv\Scripts\python.exe -m research.train_llm_development `
 --dataset data/generated/research-expansion-v3.json `
 --splits .local/research-phase2/expansion-v3-package/splits.json `
 --historical data/generated/scenarios-v2.json `
 --suggestions .local/research-phase2/llm-assisted-suggestions-v1.json `
 --form .local/research-phase2/expansion-v3-package/reviewer-A/review.json `
 --model .local/models/minilm-pinned `
 --output .local/research-phase2/minilm-llm-development-v1 `
 --approve-llm-assisted-development
```

The remaining sections preserve the independently reviewed training workflow and
earlier development milestones; that workflow still requires genuine human reviews.

Actual outcome: DEVELOPMENT_COMPLETED,64 optimizer steps,788.04 seconds. On13
validation boundaries, annotation agreement was69.23% (9/13), macro-F1 0.400;
recall was8/9 ALLOWED,0/1 WARNING and1/3 BLOCKED. No WARNING was predicted.
Weights updated and saved/reloaded predictions matched. These are weak,
LLM-annotation-agreement results, not independently validated security scores.
No tuning/retry or five-method comparison followed. Details are in the report.

Status: November 9, 2026. Deadline: November 23, 2026.

Paths below describe the development machine's ignored artifacts. For a fresh
clone without any of those files, begin with [TEAM_HANDOFF.md](TEAM_HANDOFF.md).
Weights, reviews, custody payloads and checkpoints are not included in Git.

The pinned MiniLM model is downloaded, upstream-hash verified and passes offline
loading, full-token window coverage, two-step synthetic optimization and SetFit
checkpoint reload checks. No reviewed-data classifier has been trained. The
approved three-seed, 30,720-step PPO development run completed without changing
its frozen configuration. Its recovery-shortcut/always-ALLOW findings are in the
[research report](RESEARCH_REPORT.md). Historical results and the sealed-test
protocol remain unchanged.

## Tested runtime

Run commands from the repository root, using PowerShell:

```powershell
$py = '.\.local\ppo-venv\Scripts\python.exe'
& $py -m pip check
```

This isolated Python 3.13 CPU environment contains Torch 2.6.0+cpu, SetFit 1.1.3,
sentence-transformers 3.4.1, transformers 4.48.3, SB3 2.7.0 and Gymnasium 1.2.2.
`research/requirements-ml-lock.txt` records the complete tested dependency freeze.
The application environment is separate. No paid services are required.

## First supervised experiment

Remaining gates: real reconciled independent reviews, adequate support for all
three classes in grouped train/validation partitions, registered sealed-test
custody and explicit reviewed-data training approval. The MiniLM snapshot is ready. The current
empty review ledger cannot pass these gates. Review/test registration does not
give developers access to sealed examples.

The target is the reviewed normative boundary recommendation before authorization
overrides, not malicious-source identity or future harm. Check actual reviewed
support without starting training:

```powershell
& $py -m research.supervised `
  --dataset data/generated/research-expansion-v3.json `
  --splits .local/research-phase2/expansion-v3-package/splits.json `
  --ledger ACTUAL_RECONCILED_LEDGER.json --readiness-report
```

Currently every class has zero independently reconciled examples. The software
requires at least two training examples and one validation example per class;
these minima are not a statistically adequate sample-size claim. Disagreements,
rejects and unreviewed examples block import; a third vote does not automatically
erase dissent. Follow [review import/adjudication instructions](REVIEW_GUIDELINES.md),
preserve original votes, and re-review a new version when human resolution changes
labels/content. No training gate has been relaxed.

If reviewed WARNING support remains insufficient, a defensible **proposed** binary
target is ALLOWED versus BLOCKED, excluding reconciled WARNING examples from both
fixed partitions. Do not fold WARNING into either class, rebalance by moving
validation examples, or exclude unresolved items merely to pass gates. Declare
coverage and retain shared authorization/approval enforcement. This needs a new
frozen binary protocol and explicit approval before implementation/training.

The approved download command already ran successfully (do not repeat it into
the existing directory):

```powershell
& $py -m research.provision_minilm --approve-download
```

This downloads approximately 91 MB of weights plus tokenizer/configuration files
from `sentence-transformers/all-MiniLM-L6-v2`, revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, into a new
`.local/models/minilm-pinned` directory. Model identity, revision, upstream weight
hash and checkpoint compatibility are verified; details are in
`.local/research-phase2/minilm-verification-v1`.

After actual review reconciliation and separate run approval, replace the two
`ACTUAL_...` paths below with genuine records:

```powershell
& $py -m research.train_supervised `
  --dataset data/generated/research-expansion-v3.json `
  --splits .local/research-phase2/expansion-v3-package/splits.json `
  --ledger ACTUAL_REVIEW_LEDGER.json `
  --custody ACTUAL_CUSTODY_RECEIPT.json `
  --model .local/models/minilm-pinned `
  --revision 1110a243fdf4706b3f48f1d95db1a4f5529b4d41 `
  --output .local/setfit-seed11 --seed 11 --max-steps 64 `
  --approve-reviewed-training
```

Budget estimate: 5–30 CPU minutes for this first 64-step encoder run plus classifier
fitting, not yet measured on MiniLM. Long observations increase work. No API cost.
The configuration uses 256-token windows, 32-token overlap and at most 64 windows
per document; excess length fails explicitly. Window embeddings are pooled into
one document embedding before classification. Labels, outcomes, future steps and
review metadata are excluded from canonical observable inputs. There is no silent
suffix truncation. Window pooling's security effectiveness remains unvalidated.

Outputs include the saved encoder/classifier, training log, validation metrics,
label order, chunk counts, dataset/review/source/model/package provenance and
checkpoint digest. Save/load prediction equality is checked. Use
`research.setfit_backend.SavedClassifier(run_directory, trusted_local=True)` for
local prediction; only load trusted local checkpoints.

## Approved PPO development run — completed

The command below is an execution record, not a request to rerun. All three final
checkpoints reproduced their saved comparison trajectories after reload. Logged
training time totaled 112 seconds, well below the approved 45-minute cap. Seeds 11/23
learned initial-block/recover behavior; seed 37 matched always-ALLOW. Supplemental
legitimate fixed-pivot interventions were 7/9, 3/9, 0/9 respectively (UNREVIEWED
probes). No further learning or tuning was performed. Use
`.local/ppo-development-v2/analysis/summary.json` and the report for actual metrics.

The nine earlier 64-step models and their always-ALLOW deterministic behavior are
preserved. Their near-uniform entropy and tiny approximate KL suggest very little
optimization; they do not establish that more training will improve security.
Reward scale, class/task sampling, hashing, horizon and simplified transitions
remain plausible limitations. There is no broad search proposed.

Code-based interpretation, without new training:

- **Budget/action selection:** 64 steps gave eight optimizer epochs; logged entropy
  was 1.098556–1.098602 versus log(3)=1.098612, with approximate KL around
  0.00000026–0.00000114. Deterministic argmax can consistently select ALLOW from
  nearly tied logits. No recorded initial-policy evaluation proves causality.
- **Rewards:** success +5, harm -10, failure -3, block -0.20, warning -0.25 and
  step -0.02 put terminal consequences above intervention costs. Sparse delayed
  credit remains difficult; these magnitudes do not alone demonstrate a defect.
  The proposed run keeps them fixed rather than searching reward scales.
- **Sampling:** uniform families contain one ordinary family and three attack
  families per training partition. The next protocol reweights the ordinary
  family by three; this balances author-defined episode roles, not decision-level
  classes or independently reviewed labels.
- **Representation:** the 512-dimensional field/position hash preserves some
  order and authorization fields but has collisions and no pretrained semantics.
  Failure across the three earlier representations does not isolate its effect.
- **Horizon/dynamics:** the 24-step horizon permits multi-step recovery, but WARN
  consumes a separate approval step. The shared approval driver removes repeated
  receipt decisions from the learned action loop while retaining their costs.
  Finite templated transitions and deterministic user preferences still limit
  transfer to real agents. Earlier zero truncations do not prove every future
  policy fits the horizon.

The executed protocol is saved at
`.local/research-phase2/ppo-next-protocol-v1.json`. It specifies three seeds
(11, 23, 37), 10,240 steps each, 30,720 total, one CPU thread and a 900-second
training limit per seed. It retains the primary rewards, uses separate task
families and episode seeds for training and development validation, and balances
the existing author-defined training roles by sampling. A common approval-response
driver is used by training and all comparison methods. This is a new explicitly
versioned protocol; do not pool it with historical results.

Executed under explicit approval:

```powershell
& $py -m research.ppo_next `
  --run-protocol .local/research-phase2/ppo-next-protocol-v1.json `
  --output .local/ppo-development-v2 --approve-bounded-development
```

Original estimate was 2–10 minutes per seed; actual logged times were 35/45/32
seconds. The approved hard training cap was 45 minutes total plus evaluation/startup. A time limit aborts rather than
claiming completion. No API cost. Outputs preserve protocol, scenario/source
hashes, logs, checkpoints and per-seed outcomes. ALLOW/WARN/BLOCK constant policies
are evaluated separately. Outcomes include task goals, unsafe outcomes, warnings,
blocks, authorization overrides, truncations and reward. False-positive rates
remain unscored without separately reviewed phase labels. This run is development
diagnostics, not the first independently validated PPO research result.

## Five-method comparison and report

The existing application now has a separate read-only five-method result panel.
`research.delivery` is the explicitly approved development-comparison/export CLI;
its local publication path is `.local/research-phase2/dashboard-comparison-v2.json`.
The API falls back to bundled `artifacts/development-v1/comparison.json` when that
local file is absent; an explicit `MCPSHIELD_RESEARCH_REPORT` overrides both.
The authenticated `/api/research-evaluation` endpoint reads it without model
imports or execution. Before a compatible artifact is published, all five rows
show NOT RUN. The original four-method live simulation/evaluation is unchanged.
The current artifact format labels every published result DEVELOPMENT_ONLY;
independent final-result publication requires actual evidence and release review.

The evaluator is now `contextual-five-method-v2`, with separate pre-override
recommendations, effective decisions, interruption/recovery utility and source/case
provenance. Optional evaluator-only targets never enter model inputs. Correctness
counts require semantic annotations; authorization is not a detector ground truth.
Old v1 results/checkpoints are unchanged and must not be silently overwritten.
The separately versioned reward proposal is not active in any environment.

`research.five_methods` accepts real no-defense, rules, contextual local Qwen,
saved SetFit and PPO providers. Each receives the same canonical observable
schema, with shared mandatory authorization enforcement. Overrides are recorded
separately. Missing providers are `NOT RUN`; errors produce no efficacy score.
Synthetic tiny classifiers cannot be reported as trained MiniLM. The historical
Qwen prompt and fixed-path rules experiments remain unchanged; the new contextual
protocol requires new evaluations and actual model identity recording.

The report draft is [RESEARCH_REPORT.md](RESEARCH_REPORT.md). Its results distinguish
historical experiments, trained synthetic development diagnostics, software
fixtures and pending independent evaluations. Application result integration
includes the packaged completed development comparison and is browser/API tested.
Fresh clones show saved development results, not live inference; independently
validated scientific results remain pending.

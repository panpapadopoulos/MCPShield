# Reproducing MCPShield

Run commands from the repository root containing `shield/`, `frontend/` and
`Dockerfile`. The root README covers application installation and startup.
Python 3.11 and Node 22.12+ are recommended for the application; the recorded
optional ML experiments used Python 3.13 and CPU dependencies listed in
`research/requirements-setfit.txt` and `research/requirements-ppo.txt`.

## What a clone can do immediately

- Build/run the application and inspect all five saved development results.
- Read raw predictions, trajectories, authorization overrides and model identities
  in `artifacts/development-v1/comparison.json`.
- Inspect original MiniLM loss/validation outputs and PPO seed/constant-policy
  outputs in the same package. Graphs are in `docs/figures/development-v1/`.
- Run the automated tests, rebuild the historical scenario data from the pinned
  corpus, and rerun the historical no-defense/rules experiment.

Saved results are not live inference or a fresh experiment. Independent human
review and independent final testing have not been completed. MiniLM annotations
were LLM-assisted; PPO's recovery shortcut remains a negative finding.

After installing application dependencies and Gymnasium as in the README:

```sh
python -m unittest discover -s tests -v
python scripts/check_server.py
```

The second command starts and stops its own local server and requires a built
frontend. The suite includes checks for every exported file's SHA-256 and a
fresh-clone result-loading test without `.local` or model weights. Current
discovery: 214 tests; 201 pass and 13 skip when Gymnasium and the pinned corpus cache
are available (11 optional optimizer integration tests, plus the two pytest-style RL v2
modules). Run those with `python -m pytest tests/test_rl_env.py tests/test_rl_attacker.py`
(23 tests, numpy and gymnasium only). Without Gymnasium,
five more checks skip; without the corpus, the reconstruction check also skips.

To rerun the historical baseline/rules experiment, use a new output path:

```sh
python scripts/fetch_corpus.py
python -m shield.dataset
python -m shield.experiments --split test --repeats 3 --output results/partner-baseline.json
```

These historical metrics use a different dataset/protocol from the five-method
sequential comparison; do not substitute or pool them. Corpus retrieval needs
network access and verifies its pinned checksum. See `data/provenance.json` for
the upstream licensing caveat; raw metadata is not redistributed here.

## Reconstruct the exact development training inputs

The original LLM annotations and fixed split file are now included in
`data/reproduction/development-v1/`. The corpus-derived dataset and original
blank form are regenerated rather than redistributed. No private `.local`
directory, completed reviews, new annotations or original owner's files are needed.

```sh
python scripts/fetch_corpus.py
python -m research.reproduce --output .local/reproduction-inputs-v1
```

This performs no training or model download. It requires the checksum-pinned raw
corpus (the first command downloads about 13 MB). All five regenerated input
file hashes must exactly match `artifacts/development-v1/minilm/provenance.json`.
It also verifies the original feature/target allocation, source-group separation
and support: 55 training boundaries (38 ALLOWED, 2 WARNING, 15 BLOCKED), 13
validation boundaries (9 ALLOWED, 1 WARNING, 3 BLOCKED). Only past/current
observable interaction fields become features; annotations remain separate targets.

`readiness.json` records INPUTS_VERIFIED_NOT_TRAINED. The output contains
`dataset.json`, `splits.json`, `historical.json`, `blind-form.json` and
`llm-assisted-suggestions.json`. Use a new directory if it already exists; the
command refuses to overwrite. Original historical JSON used CRLF on Windows;
the reconstruction deliberately preserves those bytes on every platform.
The blank form has false attestations and no votes. Nothing enters a human ledger.

## Model setup and training commands (execute only when approved)

The following PowerShell commands describe the complete development reproduction
path; they have **not** been executed as another training experiment for this
milestone. Use fresh run directories. All models/runs remain local and ignored.
POSIX users should use `python3.13` and `.local/ml-repro/bin/python` instead of
the Windows launcher and executable path. Windows/Python 3.13 is the recorded
ML platform; other platforms are not yet end-to-end verified.

Use the combined ML lock for SetFit/PPO/comparison. Do not install both ML and
PPO lock files in the same environment: they pin different fsspec versions.
Keep the application environment separate (its certifi pin also differs).

```powershell
py -3.13 -m venv .local/ml-repro
$ml = '.\.local\ml-repro\Scripts\python.exe'
& $ml -m pip install torch==2.6.0 --index-url https://download.pytorch.org/whl/cpu
& $ml -m pip install -r research/requirements-ml-lock.txt
& $ml -m pip check
& $ml -m research.provision_minilm --output .local/models/minilm-repro --approve-download
```

The last command downloads about 91 MB, pins
`sentence-transformers/all-MiniLM-L6-v2` revision
`1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, and creates its model-provenance file.
Dependency installation also downloads packages, including a much larger CPU
Torch wheel. Reuse a compatible installed environment if available. No paid AI API
is needed; network access is needed for packages and initial model provisioning.

Train the same bounded LLM-assisted development classifier (64 encoder steps):

```powershell
& $ml -m research.train_llm_development `
 --dataset .local/reproduction-inputs-v1/dataset.json `
 --splits .local/reproduction-inputs-v1/splits.json `
 --historical .local/reproduction-inputs-v1/historical.json `
 --suggestions .local/reproduction-inputs-v1/llm-assisted-suggestions.json `
 --form .local/reproduction-inputs-v1/blind-form.json `
 --model .local/models/minilm-repro `
 --output .local/minilm-reproduction-v1 `
 --approve-llm-assisted-development
```

Train the frozen three-seed PPO development protocol (30,720 total steps):

```powershell
& $ml -m research.ppo_next `
 --run-protocol artifacts/development-v1/ppo/protocol.json `
 --output .local/ppo-reproduction-v1 --approve-bounded-development
```

These commands explicitly opt into development training, not reviewed-data
scientific training. MiniLM retains the 900-second run guard; PPO retains the
existing 900-second per-seed training guard. Do not automatically increase budgets.
The original rewards remain active; the reward revision stays PROPOSED / NOT EVALUATED.

### Evaluate the loaded checkpoints together

Install/start local Ollama using [LOCAL_LLM.md](LOCAL_LLM.md). Provision
`qwen2.5:3b` only when its roughly 1.9 GB model download is approved, or reuse an
existing copy. Check `http://127.0.0.1:11434/api/tags` for the exact digest
`357c53fb659c5076de1d65ccb0b397446227b71a42be9d1603d46168015c9e4b`.
If it differs, record a new model version rather than claiming the same checkpoint.
The comparison records the actual available digest; it does not silently pin a tag.

```powershell
$env:MCPSHIELD_LLM_BASE_URL = 'http://127.0.0.1:11434/v1'
$env:MCPSHIELD_LLM_MODEL = 'qwen2.5:3b'
$env:MCPSHIELD_LLM_API_KEY = 'ollama'
$env:MCPSHIELD_LLM_TIMEOUT = '120'
$env:MCPSHIELD_LLM_OUTPUT_FORMAT = 'json_schema'
& $ml -m research.delivery `
 --setfit-run .local/minilm-reproduction-v1 `
 --ppo-run .local/ppo-reproduction-v1 --ppo-seed 11 --include-qwen `
 --allow-llm-assisted-development `
 --output .local/comparison-reproduction-v1.json --approve-development-comparison
```

No original checkpoints are required if training is rerun. Alternatively, transfer
complete trusted run directories and verify their completion/model hashes before
loading; SetFit heads and PPO checkpoints use trusted-local serialization.
Do not load arbitrary downloaded checkpoint files. The dashboard itself only reads
JSON and never unpickles a model. To display the new output, set
`MCPSHIELD_RESEARCH_REPORT` to its absolute path in the application process.

## Remaining external requirements

| Experiment | Requirements beyond the application clone |
| --- | --- |
| Original MiniLM development training | Public pinned MiniLM snapshot/provenance, isolated ML dependencies and CPU time; all exact data/annotation inputs now ship or regenerate with hashes |
| Original PPO development training | Isolated PPO dependencies, shipped fixed protocol `artifacts/development-v1/ppo/protocol.json`, fresh output directory and explicit run approval |
| Five-method evaluation | Compatible trained MiniLM/PPO run directories including model weights and completion/provenance records; local Ollama Qwen with the recorded model digest; explicit comparison approval |
| Independently reviewed scientific training/final evaluation | Genuine review reconciliation, training gates, custodian registration/release and explicit run approval; none is supplied by this development package |

The local-input gap is closed by the included annotation/split files and exact
regeneration command. Recreating annotations with another LLM would be a new
dataset version, not reproduction of the original inputs. Human attestations
remain false; scientific training gates and final-test custody remain unchanged.

Input reconstruction has been verified in a clean source copy without original
`.local` files or model weights, and in the Linux Docker image with networking
disabled as its normal nonroot user. The Docker build fetched the checksum-pinned
corpus; offline reconstruction itself downloaded nothing. Another full
training/comparison run on a partner machine has not been
performed. Do not describe input verification as an independently reproduced
training result or assume new predictions will match the saved experiment.

Model checkpoints are not included in Git. Installing packages alone does not
recover trained weights. Follow [training readiness](TRAINING_READINESS.md) for
the recorded commands, pinned model revision, dependency setup and run approval
flags. Replace original output paths with fresh directories; never overwrite
the preserved runs. Recorded commands are not authorization to start new training.

Recorded CPU times: MiniLM development run about 13.1 minutes; original PPO
training about 112 seconds total (excluding evaluation/startup); five-method
comparison about 32.2 minutes. Runtime varies by hardware. Seeds/configuration
support procedural reproduction, not a guarantee of identical checkpoint bytes,
timing samples or model-generated decisions across software/hardware versions.

## Submission file boundaries

Include source, tests, pinned dependencies, Docker/CI files, README, canonical
documentation, figures, `artifacts/development-v1/` and
`data/reproduction/development-v1/`. Keep temporary handoffs
in `.local/submission-prep/` out of the submission. The public partner guide is
[TEAM_HANDOFF.md](TEAM_HANDOFF.md).

Keep `.env`, API credentials, environments, downloaded weights, reviewer returns,
final-test payloads and raw/generated corpus caches out of Git. Do not remove
local evidence merely to reduce repository size: it is already ignored.

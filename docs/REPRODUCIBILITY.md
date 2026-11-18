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
discovery: 208 tests; 197 pass and 11 optional optimizer integration tests skip
when Gymnasium is installed. Without Gymnasium, five more checks skip.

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

## What still needs inputs before ML experiments can be repeated

| Experiment | Requirements beyond the application clone |
| --- | --- |
| Original MiniLM development training | Pinned MiniLM snapshot/provenance, isolated ML dependencies, exact generated research dataset, grouped split file, original blind form and Claude-assisted suggestion file |
| Original PPO development training | Isolated PPO dependencies, shipped fixed protocol `artifacts/development-v1/ppo/protocol.json`, fresh output directory and explicit run approval |
| Five-method evaluation | Compatible trained MiniLM/PPO run directories including model weights and completion/provenance records; local Ollama Qwen with the recorded model digest; explicit comparison approval |
| Independently reviewed scientific training/final evaluation | Genuine review reconciliation, training gates, custodian registration/release and explicit run approval; none is supplied by this development package |

The exact MiniLM input file hashes are recorded in
`artifacts/development-v1/minilm/provenance.json`. The annotation file, blind form
and grouped split file remain local and are **not** in the repository. They must
be separately checked for sharing and transferred with those hashes, or packaged
under a separate explicit decision before clone-only MiniLM retraining is claimed.
Recreating annotations with another LLM is a new dataset version, not reproduction
of the original training inputs. Do not fabricate human attestations.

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
documentation, figures and `artifacts/development-v1/`. Keep temporary handoffs
in `.local/submission-prep/` out of the submission. The public partner guide is
[TEAM_HANDOFF.md](TEAM_HANDOFF.md).

Keep `.env`, API credentials, environments, downloaded weights, reviewer returns,
final-test payloads and raw/generated corpus caches out of Git. Do not remove
local evidence merely to reduce repository size: it is already ignored.

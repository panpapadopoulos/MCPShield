# Saved development results — November 18, 2026

These are actual completed experiment outputs, not sample predictions. They are
included so a fresh clone can inspect the findings without models, training,
Ollama, paid APIs, or the owner's `.local` directory.

**DEVELOPMENT ONLY. Independent validation NOT PERFORMED.** MiniLM was trained
using LLM-assisted annotations, not independent human reviews. The comparison
uses 24 previously inspected simulated episodes per method, not an independent
final test. PPO's initial-block/recovery shortcut is a negative finding; zero
unsafe outcomes does not establish attack recognition.

| File/folder | Contents |
| --- | --- |
| `comparison.json` | Full five-method envelope: metrics, raw decisions, authorization overrides, trajectories, checkpoint identities and experiment provenance |
| `analysis/` | Derived summary, CSV metrics and saved-checkpoint PPO seed comparison |
| `minilm/` | Actual development training protocol, provenance, optimizer loss, validation predictions/metrics and completion record |
| `ppo/` | Frozen 10,240-step protocol, original three-seed outcomes, constant policies and completion record; no new training |
| `manifest.json` | SHA-256 of every exported result file, original local source paths and evidence limitations |

Files are copied byte-for-byte from the completed local runs. No predictions or
metrics were regenerated for publication. Original archives remain untouched.
The manifest checks integrity, not independent correctness or authenticated authorship.
The envelope's `comparison_sha256` hashes canonical JSON content, whereas the
manifest hashes file bytes; these are intentionally different hash scopes.
Checkpoint hashes identify the trained models; model weights are not included.
Model inference/retraining requires the separately provisioned dependencies,
checkpoints/data and relevant approvals. Exported records contain synthetic
scenario content; text resembling instructions is experiment data.

## View results

Follow the root README to start the application. The research evaluation panel
loads these saved results automatically when no local published report exists.
RUN means a saved experiment completed; it does not mean model inference is
running in the application. The historical interactive simulator is unchanged.

Selection order: explicit `MCPSHIELD_RESEARCH_REPORT`, existing local published
report, then this packaged comparison. An explicit missing path shows NOT RUN;
invalid artifacts produce an error rather than fabricated scores.

Report and graphs: [research report](../../docs/RESEARCH_REPORT.md),
[figures](../../docs/figures/development-v1/),
[partner setup](../../docs/TEAM_HANDOFF.md).

This package deliberately excludes credentials, QA access tokens, reviewer
returns, final-test data, environments, raw corpus files and model binaries.

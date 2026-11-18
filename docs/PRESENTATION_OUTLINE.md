# MCPShield presentation outline

Target:23 minutes total, Presenter A11 minutes / Presenter B12 minutes.
Slides/repository sharing due November30,2026; in-person presentation December1.
Keep November23 as the internal technical freeze. The reproducibility/demo meeting
is in the first week of December. These dates follow the supplied assignment.

All result slides must say **development experiments; not independent validation**.
Use measured results, including negative findings. Do not describe Claude-assisted
annotations as human reviews or the synthetic development bank as a final test.

| Slide | Presenter / time | Purpose and content |
| --- | --- | --- |
|1. Problem and question | A /1 min | Untrusted tool descriptions/responses can redirect agents. Can security decisions reduce unsafe outcomes while preserving legitimate utility? |
|2. Teaching: MCP trust boundaries | A /2 min | Generic agent-to-tool request/response flow. Distinguish trusted user authorization from untrusted tool content. Reading instructions is not permission to execute them. |
|3. Teaching: sequential policy and reward exploitation | A /2 min | Generic state/action/reward/transition loop; delayed consequences and recovery. Explain why maximizing reward need not mean satisfying the intended objective. |
|4. End-to-end architecture | A /2 min | React/FastAPI, observable projection, detector, independent authorization gate, virtual tool/agent, effect evaluator and read-only artifact dashboard. Show decisions and overrides separately. |
|5. Data and provenance | A /2 min |13,875 unlabeled metadata records;158 historical adaptations/controls;38 research episodes/68 boundaries. Explain grouped splits,55/13 classifier allocation, automated annotations, source hashes and absent independent final test. |
|6. Methods and features | A /2 min | No defense(auth only), rules, local pretrained Qwen, trained MiniLM, PPO. MiniLM:256-token windows, document pooling, logistic head; PPO:512-dimensional field hash and32/32 networks. Preserve historical hybrid separately. |
|7. Experimental setup | B /2 min | Frozen24 development episodes with identical allocations/approval protocol/grants. Actual model digests, primary PPO seed11 predeclared, other seeds reported separately. No final-test access or validation-driven retuning. |
|8. Security and utility metrics | B /2 min | Unsafe effects, task goals, uninterrupted completion, unnecessary initial blocking, warnings/recovery, overrides and latency. Explain missing semantic labels and why completion alone is insufficient. |
|9. Actual MiniLM training | B /1.5 min | Show the64-step training-loss line graph. X=optimizer step; Y=contrastive training loss. Hypothesis: optimization can lower the training objective. Explain that this does not establish security utility. Report9/13 annotation agreement, macro-F1 .400 and missed WARNING. |
|10. Five-method experiment graph | B /3 min | Use actual completed comparison bars. X=method; Y=episodes/counts of24. Explain unsafe outcomes alongside uninterrupted/task-goal completion, then initial blocks. Question whether reduced harm preserves utility; do not assume learned methods win. Missing/error methods have no score. |
|11. PPO shortcut and seed variation | B /1.5 min | Seeds11/23 block the first benign interaction and recover; seed37 behaved like ALLOW in prior development. Show one trace and recovery work versus matched uninterrupted reference. Revised reward is PROPOSED / NOT EVALUATED. |
|12. Limits, demo and conclusion | B /2 min | Small synthetic data, automated labels, inspected development cases, representation shift, nonisolated CPU timings, no independent final test. Demo result provenance/NOT RUN/auth/approvals. State supported findings rather than a generalization claim. |

For slide10, insert the actual saved comparison table and graphs only after all
method statuses/outputs have been checked. Do not substitute historical Qwen scores
from a different protocol. The local comparison report will identify the primary
checkpoint, exact case allocation and model digest. Cite dataset/model/method
sources from the research report and repository provenance; do not invent an
upstream license or independent reviewer.

Rehearse with a timer: both presenters must reach at least10 minutes. Keep a
recorded screenshot/JSON artifact available as a demo backup, clearly labeled as
the saved development run rather than live inference. Demonstrate that absent
models/results are NOT RUN and mandatory overrides are not credited to the policy.

# MCPShield final presentation

Styled after the October 20, 2026 midterm deck (`MCPShield_Oct20_2026.pptx`). Its colors,
geometry, eyebrow labels, progress-bar footer and logos were measured from that file.

| File | Purpose |
| --- | --- |
| `MCPShield_Final_Presentation.pptx` | Editable 16:9 deck: 19 timed slides, a thank-you slide and 4 appendix slides, speaker notes embedded |
| `MCPShield_Final_Presentation.pdf` | PDF export rendered by PowerPoint |
| `SPEAKER_NOTES.md` | Timing plan, presenter assignments and full script with sources |
| `source/build_deck.js` | Deck generator (pptxgenjs); edit here and rebuild, or edit the .pptx directly |
| `source/assets/` | Shield icon, PNW logos and title artwork, copied unchanged from the midterm deck |
| `source/verify_numbers.py` | Read-only check of every result number against `artifacts/development-v1/` |
| `source/make_notes_md.py` | Regenerates `SPEAKER_NOTES.md` from `source/speaker-notes.json` |
| `source/export_pdf.ps1` | Exports the PDF (and optional PNGs) through installed PowerPoint |

Final version for a 20-minute slot. 20 timed slides, about 19:30 in total:
Panagiotis (Peter) Papadopoulos presents slides 1–9 (about 9:30) and Muhammad Arham
presents slides 10–20 (about 10:00), with one hand-off after slide 9. Slide 20 is the
thank-you slide, left up for questions; there is no live demo during the talk. The spoken notes
are written to be said aloud and run about 18:20 at roughly 140 words per minute; the remaining time covers pointing at
graphs and transitions.

Slides 15–16 (added by Arham) present the RL v2 follow-up: label-free PPO in a
procedural simulator with no recovery shortcut, and an RL attacker against that guard.
The latency slide is appendix B (slide 22); the appendix is slides 21–24. RL v2 numbers come from
`docs/RL_V2_RESULTS.md`; `verify_numbers.py` checks them against six result files in `results/rl-v2/`
(`attacker/eval-{G0,C2,G1,G2,G1x}.json` and `realistic2/evaluation.json`). Those six are in Git; the rest of that folder is not.

Slide 18 reports the current test suite (201 unit tests and 23 RL v2 pytest tests pass,
13 optional skips) and the November 29 same-machine retraining, which reproduced the
MiniLM and PPO weights and every decision byte for byte.

The MCP background slides (3–4) follow the official MCP Architecture overview and the
2026-07-28 Tools specification, fetched November 20, 2026. Graphs are the unmodified
figures in `docs/figures/development-v1/`. All results are synthetic development
experiments, not independent validation.

November 29 update: the portable training-input package and verified exact regeneration.
See `docs/REPRODUCIBILITY.md` for the full training/comparison commands and the
remaining requirement to execute a fresh training run on the partner's machine.


## Rebuild

From the repository root, with `pptxgenjs` installed outside the repo:

```sh
NODE_PATH=<dir containing pptxgenjs> APPLY_THEME_JS=<pptx skill>/scripts/apply_theme.js node presentation/source/build_deck.js
python presentation/source/make_notes_md.py
python presentation/source/verify_numbers.py
powershell -File presentation/source/export_pdf.ps1
```

## Open items before December 1

- Rehearse with a timer.
- Fonts: the midterm named Inter, which is not installed on this machine and rendered as
  Calibri. This deck uses Calibri so it looks the same everywhere.
- The saved graphs label their axes "out of24" (missing space). This comes from the
  original figure files and was left unchanged.

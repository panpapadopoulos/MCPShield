# MCPShield final presentation

Styled after the October 20, 2026 midterm deck (`MCPShield_Oct20_2026.pptx`). Its colors,
geometry, eyebrow labels, progress-bar footer and logos were measured from that file.

| File | Purpose |
| --- | --- |
| `MCPShield_Final_Presentation.pptx` | Editable 16:9 deck: 18 timed slides + 3 appendix slides, speaker notes embedded |
| `MCPShield_Final_Presentation.pdf` | PDF export rendered by PowerPoint |
| `SPEAKER_NOTES.md` | Timing plan, presenter assignments and full script with sources |
| `source/build_deck.js` | Deck generator (pptxgenjs); edit here and rebuild, or edit the .pptx directly |
| `source/assets/` | Shield icon, PNW logos and title artwork, copied unchanged from the midterm deck |
| `source/verify_numbers.py` | Read-only check of every result number against `artifacts/development-v1/` |
| `source/make_notes_md.py` | Regenerates `SPEAKER_NOTES.md` from `source/speaker-notes.json` |
| `source/export_pdf.ps1` | Exports the PDF (and optional PNGs) through installed PowerPoint |

Timing: 23:30 total. Muhammad Arham 12:15 (slides 1–8 and 18); Panagiotis (Peter)
Papadopoulos 11:15 (slides 9–17).

The MCP background slides (3–4) follow the official MCP Architecture overview and the
2026-07-28 Tools specification, fetched November 20, 2026. Graphs are the unmodified
figures in `docs/figures/development-v1/`. All results are synthetic development
experiments, not independent validation.

November29 update: slide17, its embedded notes and the PDF reflect the portable
training-input package and verified exact regeneration. The suite now discovers
212 tests (201 passed, 11 optional skips). Original experiment numbers and graphs
are unchanged; no additional training was performed. See
`docs/REPRODUCIBILITY.md` for the full training/comparison commands and the
remaining requirement to actually execute a fresh training run on the partner's machine.

## Rebuild

From the repository root, with `pptxgenjs` installed outside the repo:

```sh
NODE_PATH=<dir containing pptxgenjs> APPLY_THEME_JS=<pptx skill>/scripts/apply_theme.js node presentation/source/build_deck.js
python presentation/source/make_notes_md.py
python presentation/source/verify_numbers.py
powershell -File presentation/source/export_pdf.ps1
```

## Open items before December 1

- Capture backup screenshots of the actual-results Evaluation panel for the demo.
  The images in `.local/final-app-qa/` show a UI QA fixture, not results.
- Rehearse with a timer.
- Fonts: the midterm named Inter, which is not installed on this machine and rendered as
  Calibri. This deck uses Calibri so it looks the same everywhere.
- The saved graphs label their axes "out of24" (missing space). This comes from the
  original figure files and was left unchanged.

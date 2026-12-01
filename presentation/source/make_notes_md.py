"""Render presentation/SPEAKER_NOTES.md from source/speaker-notes.json (written by build_deck.js)."""
import json
from pathlib import Path

here = Path(__file__).resolve().parent
notes = json.loads((here / "speaker-notes.json").read_text(encoding="utf-8"))
titles = {
    1: "Title", 2: "Problem and research question", 3: "What is MCP? (general background)",
    4: "How MCP interactions work (general background)", 5: "Reinforcement-learning background",
    6: "MCPShield architecture", 7: "Data provenance and annotation", 8: "Five methods",
    9: "Experimental setup", 10: "Security and utility metrics", 11: "MiniLM training (loss vs. accuracy)",
    12: "Five-method results", 13: "PPO recovery exploitation", 14: "PPO seed variation and the RL v2 follow-up",
    15: "RL v2: removing the shortcut", 16: "RL attacker vs guard", 17: "Limitations",
    18: "Reproducibility and what the app shows", 19: "Conclusions", 20: "Thank you / questions",
    21: "Appendix: full numbers", 22: "Appendix: latency cost", 23: "Appendix: Q&A", 24: "Appendix: references",
}

def mmss(m):
    return f"{int(m)}:{round((m - int(m)) * 60):02d}"

out = ["# MCPShield final presentation: speaker notes", "",
       "Presenters: Muhammad Arham (A) and Panagiotis (Peter) Papadopoulos (B), Purdue University Northwest.",
       "All results are synthetic development experiments, not independent validation.", "",
       "## Timing plan", "", "| Slide | Topic | Presenter | Time | Cumulative |", "| --- | --- | --- | --- | --- |"]
cum = 0.0
by = {}
for n in notes:
    if not n["presenter"]:
        continue
    cum += n["minutes"]
    by[n["presenter"]] = by.get(n["presenter"], 0) + n["minutes"]
    out.append(f"| {n['n']} | {titles[n['n']]} | {n['presenter']} | {mmss(n['minutes'])} | {mmss(cum)} |")
out += ["", f"**Total: {mmss(cum)}** ({', '.join(f'{k} {mmss(v)}' for k, v in by.items())}). "
        "Hand-off: B to A after slide 9 (Peter presents 1-9, Arham presents 10-20). Slide 20 (thank you) stays up for questions; appendix slides 21-24 are backup for Q&A only.", ""]
for n in notes:
    head = f"{n['presenter']}, {mmss(n['minutes'])}" if n["presenter"] else "appendix, not timed"
    out += [f"## Slide {n['n']}: {titles[n['n']]} ({head})", "", n["body"].strip(), ""]
(here.parent / "SPEAKER_NOTES.md").write_text("\n".join(out), encoding="utf-8")
print("wrote SPEAKER_NOTES.md; total", mmss(cum), by)

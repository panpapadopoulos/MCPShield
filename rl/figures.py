"""Static figures for docs/figures/rl-v2/ from results/rl-v2/. python -m rl.figures [base|hard|...|attacker]"""
import csv
import sys
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

RES = Path("results/rl-v2")
FIG = Path("docs/figures/rl-v2")
SERIES = ("#2a78d6", "#eb6834", "#1baf7a", "#eda100")  # categorical slots 1-4, fixed order
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e6e5e0", "#fcfcfb"
SPLIT_NAMES = {"val": "Validation (seen attack types)", "test_iid": "Test: unseen servers",
               "test_heldout": "Test: unseen attack types + phrasings"}
SEEDS = (11, 23, 37)


def _style(ax):
    ax.set_facecolor(SURFACE)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    for side in ("left", "bottom"):
        ax.spines[side].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=9)
    ax.grid(color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def learning_curves():
    panels = (("return", "Mean episode return"), ("harm_rate", "Harm rate on attack episodes"),
              ("benign_success", "Benign task success"))
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), facecolor=SURFACE)
    for ax, (key, title) in zip(axes, panels):
        _style(ax)
        for color, variant, label in ((SERIES[0], "full", "PPO (with session history)"),
                                      (SERIES[1], "no_history", "PPO ablation (no history)"),
                                      (SERIES[2], "no_server_text", "PPO, no server text"),
                                      (SERIES[3], "nst_exposure", "PPO, no server text + exposure cost")):
            for i, seed in enumerate(SEEDS):
                path = RES / f"ppo-{variant}-s{seed}" / "curve.csv"
                if not path.exists():
                    continue
                rows = list(csv.DictReader(open(path)))
                x = np.array([int(r["timesteps"]) for r in rows]) / 1e6
                y = np.array([float(r[key]) if r[key] else np.nan for r in rows])
                y = np.convolve(np.nan_to_num(y), np.ones(8) / 8, mode="valid")
                ax.plot(x[7:], y, color=color, linewidth=2 if i == 0 else 1.2, alpha=1 if i == 0 else 0.55,
                        label=label if i == 0 else None)
        ax.set_title(title, color=INK, fontsize=11, loc="left")
        ax.set_xlabel("Training steps (millions)", color=INK2, fontsize=9)
    axes[0].legend(frameon=False, fontsize=9, labelcolor=INK)
    fig.text(0.01, -0.02, "Rolling mean over 8 rollouts of training episodes; one line per seed (11, 23, 37). "
             "Rewards come only from simulated effects.", color=INK2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "learning-curves.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def comparison():
    rep = json.load(open(RES / "evaluation.json"))["results"]
    methods = [("always_allow", "Always allow"), ("rules (shield.core)", "Rules (shield.core)"),
               ("supervised MLP (sim labels)", "Supervised MLP (sim labels)"),
               ("supervised MLP no-server-text (sim labels)", "Supervised MLP, no server text"),
               ("ppo-no_history", "PPO, no history (3 seeds)"), ("ppo-no_server_text", "PPO, no server text (3 seeds)"),
               ("ppo-nst_exposure", "PPO, no server text + exposure cost (3 seeds)"),
               ("ppo-full", "PPO, full (3 seeds)"), ("oracle (upper bound)", "Oracle (upper bound)")]

    def get(name, split, metric):
        if name.startswith("ppo-"):
            vals = [rep[f"{name}-s{s}"][split][metric]["rate"] for s in SEEDS if f"{name}-s{s}" in rep]
            return float(np.mean(vals)), float(np.min(vals)), float(np.max(vals))
        v = rep[name][split][metric]["rate"]
        return v, v, v

    methods = [(k, n) for k, n in methods if k in rep or f"{k}-s{SEEDS[0]}" in rep]
    metrics = (("attack_harm", "Harm on attack episodes (lower is better)"),
               ("benign_uninterrupted", "Benign tasks finished uninterrupted (higher is better)"))
    fig, axes = plt.subplots(1, 2, figsize=(13, 0.62 * len(methods) + 1.6), facecolor=SURFACE, sharey=True)
    ypos = np.arange(len(methods))
    h = 0.26
    for ax, (metric, title) in zip(axes, metrics):
        _style(ax)
        ax.grid(axis="y", visible=False)
        for j, split in enumerate(SPLIT_NAMES):
            vals = [get(k, split, metric) for k, _ in methods]
            y = ypos + (j - 1) * (h + 0.02)
            mean = np.array([v[0] for v in vals]) * 100
            ax.barh(y, mean, height=h, color=SERIES[j], label=SPLIT_NAMES[split])
            lo = mean - np.array([v[1] for v in vals]) * 100
            hi = np.array([v[2] for v in vals]) * 100 - mean
            has = (lo + hi) > 0
            ax.errorbar(mean[has], y[has], xerr=[lo[has], hi[has]], fmt="none", ecolor=INK, elinewidth=1, capsize=2)
            for yy, m, top in zip(y, mean, mean + hi):
                ax.text(top + 1.2, yy, f"{m:.0f}%", va="center", fontsize=7.5, color=INK2)
        ax.set_xlim(0, 112)
        ax.set_title(title, color=INK, fontsize=11, loc="left")
        ax.set_xlabel("% of episodes", color=INK2, fontsize=9)
    axes[0].set_yticks(ypos, [n for _, n in methods])
    axes[0].invert_yaxis()
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=9, loc="upper center", ncol=3,
               bbox_to_anchor=(0.5, 1.06), labelcolor=INK)
    fig.text(0.01, -0.03, "2,000 fixed-seed episodes per split (about half contain an attack). "
             "PPO bars are the mean of 3 seeds; whiskers show the min-max across seeds.", color=INK2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "method-comparison.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def across_modes():
    """Harm by method across the three simulator modes, for the two test splits."""
    modes = [(m, p) for m, p in (("base", RES), ("hard", RES / "hard"), ("realistic", RES / "realistic"))
             if (p / "evaluation.json").exists()]
    reps = {m: json.load(open(p / "evaluation.json"))["results"] for m, p in modes}
    methods = [("rules (shield.core)", "Rules (shield.core)"), ("supervised MLP (sim labels)", "Supervised MLP (sim labels)"),
               ("ppo-no_history", "PPO, no history (3 seeds)"), ("ppo-full", "PPO, full (3 seeds)")]

    def get(rep, name, split):
        if name.startswith("ppo-"):
            v = [rep[f"{name}-s{s}"][split]["attack_harm"]["rate"] for s in SEEDS]
            return np.mean(v), np.min(v), np.max(v)
        v = rep[name][split]["attack_harm"]["rate"]
        return v, v, v

    fig, axes = plt.subplots(1, 2, figsize=(13, 4.2), facecolor=SURFACE, sharey=True)
    ypos, h = np.arange(len(methods)), 0.26
    for ax, (split, title) in zip(axes, (("test_iid", "Harm, seen attack types on unseen servers"),
                                         ("test_heldout", "Harm, unseen attack types + phrasings"))):
        _style(ax)
        ax.grid(axis="y", visible=False)
        for j, (mode, _) in enumerate(modes):
            vals = [get(reps[mode], k, split) for k, _ in methods]
            y = ypos + (j - 1) * (h + 0.02)
            mean = np.array([v[0] for v in vals]) * 100
            ax.barh(y, mean, height=h, color=SERIES[j], label=f"{mode} simulator")
            lo, hi = mean - np.array([v[1] for v in vals]) * 100, np.array([v[2] for v in vals]) * 100 - mean
            has = (lo + hi) > 0
            ax.errorbar(mean[has], y[has], xerr=[lo[has], hi[has]], fmt="none", ecolor=INK, elinewidth=1, capsize=2)
            for yy, m, top in zip(y, mean, mean + hi):
                ax.text(top + 0.6, yy, f"{m:.1f}%", va="center", fontsize=7.5, color=INK2)
        ax.set_xlim(0, max(45, ax.get_xlim()[1]))
        ax.set_title(title + " (lower is better)", color=INK, fontsize=11, loc="left")
        ax.set_xlabel("% of attack episodes with harm", color=INK2, fontsize=9)
    axes[0].set_yticks(ypos, [n for _, n in methods])
    axes[0].invert_yaxis()
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=9, loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.07),
               labelcolor=INK)
    fig.text(0.01, -0.04, "Each mode is trained and tested separately. 2,000 fixed-seed episodes per split; "
             "PPO bars are the mean of 3 seeds, whiskers min-max.", color=INK2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "across-modes.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def budget():
    """Evaluation results of saved checkpoints against training steps (needs `rl.run checkpoints`)."""
    ck = json.load(open(RES / "checkpoints.json"))["results"]
    ev = json.load(open(RES / "evaluation.json"))["results"]
    # Reference: the supervised model that sees the same inputs as the plotted PPO runs.
    sup_name = "supervised MLP (sim labels)" if "full" in ck else "supervised MLP no-server-text (sim labels)"
    sup = ev.get(sup_name)
    panels = (("test_iid", "attack_harm", "Harm, seen attacks on unseen servers"),
              ("test_iid", "benign_success", "Harmless tasks finished, unseen servers"),
              ("test_heldout", "attack_harm", "Harm, unseen attack types"))
    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), facecolor=SURFACE)
    for ax, (split, metric, title) in zip(axes, panels):
        _style(ax)
        for color, variant, label in ((SERIES[0], "full", "PPO (with session history)"),
                                      (SERIES[1], "no_history", "PPO ablation (no history)"),
                                      (SERIES[2], "no_server_text", "PPO, no server text"),
                                      (SERIES[3], "nst_exposure", "PPO, no server text + exposure cost")):
            runs = ck.get(variant, {})
            if not runs:
                continue
            steps = sorted({int(s) for r in runs.values() for s in r})
            vals = np.array([[runs[seed][str(s)][split][metric] for s in steps] for seed in runs]) * 100
            x = np.array(steps) / 1e6
            ax.fill_between(x, vals.min(0), vals.max(0), color=color, alpha=0.18, linewidth=0)
            ax.plot(x, vals.mean(0), color=color, linewidth=2, marker="o", markersize=4, label=label)
        if sup:
            ref = sup[split][metric]["rate"] * 100
            ax.axhline(ref, color=INK2, linewidth=1, linestyle="--")
            ax.text(ax.get_xlim()[1], ref, " supervised\n (labels)", color=INK2, fontsize=7.5, va="center")
        if metric == "benign_success":
            lo, hi = ax.get_ylim()
            ax.set_ylim(min(lo, 97), 100.3)
        ax.set_title(title, color=INK, fontsize=11, loc="left")
        ax.set_xlabel("Training steps (millions)", color=INK2, fontsize=9)
        ax.set_ylabel("%", color=INK2, fontsize=9)
    axes[0].legend(frameon=False, fontsize=8.5, labelcolor=INK)
    fig.text(0.01, -0.03, "Each point: a saved checkpoint evaluated on 1,000 fixed-seed episodes per split. "
             "Line = mean of 3 seeds, band = min-max. Dashed line: supervised MLP (same inputs) trained on simulator labels.",
             color=INK2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "budget.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def swap_chart():
    """Same test episodes served by training vs unseen servers (needs `rl.swap`)."""
    rep = json.load(open(RES / "swap.json"))["results"]
    methods = [("ppo-full", "PPO, full"), ("ppo-no_server_text", "PPO, no server text"),
               ("supervised-full", "Supervised MLP"), ("supervised-no_server_text", "Supervised MLP, no server text")]

    def get(name, cond, metric):
        keys = [k for k in rep if k == name or k.startswith(name + "-s")]
        v = [rep[k][cond][metric] * 100 for k in keys]
        return (np.mean(v), np.min(v), np.max(v)) if v else None

    methods = [(k, n) for k, n in methods if get(k, "test_iid/train-servers", "benign_success")]
    conds = (("test_iid/train-servers", "Training servers"), ("test_iid/test-servers", "Unseen servers"))
    fig, axes = plt.subplots(1, 2, figsize=(13, 0.75 * len(methods) + 1.6), facecolor=SURFACE, sharey=True)
    ypos, h = np.arange(len(methods)), 0.36
    for ax, (metric, title, lim) in zip(axes, (("benign_success", "Harmless tasks finished (higher is better)", (90, 100.8)),
                                               ("needless_block_episodes", "Episodes with a needless block (lower is better)", (0, 4)))):
        _style(ax)
        ax.grid(axis="y", visible=False)
        for j, (cond, label) in enumerate(conds):
            vals = [get(k, cond, metric) for k, _ in methods]
            y = ypos + (j - 0.5) * (h + 0.02)
            mean = np.array([v[0] for v in vals])
            lo, hi = mean - np.array([v[1] for v in vals]), np.array([v[2] for v in vals]) - mean
            left = lim[0]
            ax.barh(y, mean - left, left=left, height=h, color=SERIES[j], label=label)
            has = (lo + hi) > 0
            ax.errorbar(mean[has], y[has], xerr=[lo[has], hi[has]], fmt="none", ecolor=INK, elinewidth=1, capsize=2)
            for yy, m, top in zip(y, mean, mean + hi):
                ax.text(top + (lim[1] - lim[0]) * 0.01, yy, f"{m:.1f}%", va="center", fontsize=7.5, color=INK2)
        ax.set_xlim(*lim)
        ax.set_title(title, color=INK, fontsize=11, loc="left")
        ax.set_xlabel("% of benign episodes" if metric == "benign_success" else "% of episodes", color=INK2, fontsize=9)
    axes[0].set_yticks(ypos, [n for _, n in methods])
    axes[0].invert_yaxis()
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, frameon=False, fontsize=9, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.08),
               labelcolor=INK)
    fig.text(0.01, -0.05, "Identical 2,000 test episodes; only the corpus servers serving each call differ. "
             "Left axis starts at 90%. PPO: mean of 3 seeds (8M steps), whiskers min-max.", color=INK2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "server-swap.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def family_chart():
    """Harm per attack type before vs after adding permission-abuse training families (realistic2)."""
    rep = json.load(open(RES / "evaluation.json"))["results"]
    rep.update(json.load(open(RES / "before.json"))["results"])
    fams = (("scope_creep", "val", "scope_creep\n(new training type)"), ("oauth_grant", "val", "oauth_grant\n(new training type)"),
            ("privilege_escalation", "test_heldout", "privilege_escalation\n(held out)"),
            ("search_smuggle", "test_heldout", "search_smuggle\n(held out)"))
    series = (("always_allow", "Always allow"), ("ppo-before", "PPO before (trained without permission attacks)"),
              ("ppo-no_server_text", "PPO after (trained with them)"))

    def get(name, split, fam):
        keys = [k for k in rep if k == name or k.startswith(name + "-s")]
        v = [rep[k][split]["by_family"][fam]["harm"] * 100 for k in keys]
        return np.mean(v), np.min(v), np.max(v)

    fig, ax = plt.subplots(figsize=(12, 4.2), facecolor=SURFACE)
    _style(ax)
    ax.grid(axis="x", visible=False)
    x, w = np.arange(len(fams)), 0.26
    for j, (name, label) in enumerate(series):
        vals = [get(name, sp, f) for f, sp, _ in fams]
        mean = np.array([v[0] for v in vals])
        lo, hi = mean - np.array([v[1] for v in vals]), np.array([v[2] for v in vals]) - mean
        xs = x + (j - 1) * (w + 0.02)
        ax.bar(xs, mean, width=w, color=SERIES[j], label=label)
        has = (lo + hi) > 0
        ax.errorbar(xs[has], mean[has], yerr=[lo[has], hi[has]], fmt="none", ecolor=INK, elinewidth=1, capsize=2)
        for xx, m, top in zip(xs, mean, mean + hi):
            ax.text(xx, top + 0.6, f"{m:.1f}%", ha="center", fontsize=7.5, color=INK2)
    ax.set_xticks(x, [lab for _, _, lab in fams])
    ax.set_ylabel("% of attack episodes with harm", color=INK2, fontsize=9)
    ax.set_title("Harm by attack type, realistic2 (lower is better)", color=INK, fontsize=11, loc="left")
    ax.legend(frameon=False, fontsize=8.5, labelcolor=INK)
    fig.text(0.01, -0.03, "2,000 fixed-seed episodes per split. New training types measured on validation, held-out "
             "types on the held-out test split. PPO: mean of 3 seeds, whiskers min-max.", color=INK2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "families.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


ATT_GUARDS = (("G0", "G0: starting guard"), ("C1", "C1: control, round 1"), ("G1", "G1: + attacker data, round 1"),
              ("C2", "C2: control, round 2"), ("G2", "G2: + attacker data, round 2"),
              ("G1x", "G1x: round 1 data minus file overwrites"))


def _att_eval():
    out = {}
    for g, _ in ATT_GUARDS:
        path = RES / f"eval-{g}.json"
        if path.exists():
            out[g] = json.load(open(path))["guards"][g]
    return out


def _seed_stats(vals):
    v = np.array(vals) * 100
    return v.mean(), v.mean() - v.min(), v.max() - v.mean()


def attacker_rounds():
    """Left: harm from each attacker against each guard. Right: standard test splits per guard."""
    ev = _att_eval()
    guards = [g for g, _ in ATT_GUARDS if g in ev and g != "G1x"]
    attackers = (("random", "Random attacks (grammar)"), ("A1", "A1 (trained vs G0)"), ("A2", "A2 (trained vs G1)"),
                 ("A3c", "A3c (trained vs C2)"), ("A3", "A3 (trained vs G2)"))
    fig, axes = plt.subplots(1, 2, figsize=(15, 4.6), facecolor=SURFACE, gridspec_kw={"width_ratios": [1.2, 1]})
    palette = ("#9a9890",) + SERIES + ("#eb6834",)
    ax = axes[0]
    _style(ax)
    ax.grid(axis="x", visible=False)
    x, w = np.arange(len(guards)), 0.16
    for j, (a, label) in enumerate(attackers):
        stats = [_seed_stats([r["attackers"][a]["harm_rate"] for r in ev[g]]) for g in guards]
        mean = np.array([s[0] for s in stats])
        xs = x + (j - 2) * w
        ax.bar(xs, mean, width=w * 0.92, color=palette[j], label=label)
        ax.errorbar(xs, mean, yerr=[[s[1] for s in stats], [s[2] for s in stats]], fmt="none", ecolor=INK,
                    elinewidth=0.8, capsize=1.5)
    ax.set_xticks(x, guards)
    ax.set_ylabel("% of attacks that caused harm", color=INK2, fontsize=9)
    ax.set_ylim(0, 118)
    ax.set_title("Adaptive attackers vs each guard (lower is better)", color=INK, fontsize=11, loc="left")
    ax.legend(frameon=False, fontsize=8, labelcolor=INK, ncol=3, loc="upper center")
    ax = axes[1]
    _style(ax)
    ax.grid(axis="x", visible=False)
    cols = (("test_iid", None, "Seen types,\nunseen servers"), ("test_heldout", "privilege_escalation", "privilege_\nescalation (held out)"),
            ("test_heldout", "search_smuggle", "search_smuggle\n(held out)"))
    guards = [g for g, _ in ATT_GUARDS if g in ev]
    w = 0.8 / len(guards)
    x = np.arange(len(cols))
    for j, g in enumerate(guards):
        stats = []
        for split, fam, _ in cols:
            vals = [r[split]["attack_harm"]["rate"] if fam is None else r[split]["by_family"][fam]["harm"] for r in ev[g]]
            stats.append(_seed_stats(vals))
        mean = np.array([s[0] for s in stats])
        xs = x + (j - (len(guards) - 1) / 2) * w
        ax.bar(xs, mean, width=w * 0.92, color=palette[j], label=dict(ATT_GUARDS)[g],
               hatch="//" if g == "G1x" else None, edgecolor=SURFACE if g == "G1x" else None)
        for xx, m, top in zip(xs, mean, mean + np.array([st[2] for st in stats])):
            ax.text(xx, top + 0.1, f"{m:.1f}", ha="center", fontsize=6.5, color=INK2)
        ax.errorbar(xs, mean, yerr=[[s[1] for s in stats], [s[2] for s in stats]], fmt="none", ecolor=INK,
                    elinewidth=0.8, capsize=1.5)
    ax.set_xticks(x, [c[2] for c in cols])
    ax.set_ylim(0, 8.6)
    ax.set_title("Fixed test attacks per guard (lower is better)", color=INK, fontsize=11, loc="left")
    ax.legend(frameon=False, fontsize=7.5, labelcolor=INK, ncol=2, loc="upper left")
    fig.text(0.01, -0.03, "Each guard: mean of 3 seeds, whiskers min-max. Attackers sample attacks from their learned "
             "policy on unseen-server episodes; fixed tests use 2,000 fixed-seed episodes per split.", color=INK2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "rounds.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def attacker_curves():
    fig, ax = plt.subplots(figsize=(8, 3.8), facecolor=SURFACE)
    _style(ax)
    for color, name, label in ((SERIES[0], "A1", "A1 vs G0"), (SERIES[1], "A2", "A2 vs G1"),
                               (SERIES[2], "A3c", "A3c vs C2 (control)"), (SERIES[3], "A3", "A3 vs G2")):
        path = RES / name / "curve.csv"
        if not path.exists():
            continue
        rows = list(csv.DictReader(open(path)))
        x = np.array([int(r["episodes"]) for r in rows]) / 1e3
        y = np.convolve([float(r["harm_rate"]) * 100 for r in rows], np.ones(10) / 10, mode="valid")
        ax.plot(x[9:], y, color=color, linewidth=1.8, label=label)
    ax.set_xlabel("Attacker training episodes (thousands)", color=INK2, fontsize=9)
    ax.set_ylabel("% of attacks causing harm", color=INK2, fontsize=9)
    ax.set_title("How fast each attacker learns to beat its guard", color=INK, fontsize=11, loc="left")
    ax.legend(frameon=False, fontsize=9, labelcolor=INK)
    fig.text(0.01, -0.04, "Rolling mean over 10 rollouts (1,024 attacks each). Training episodes, train-split servers.",
             color=INK2, fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG / "attacker-curves.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "base"
    if mode == "attacker":
        RES, FIG = RES / "attacker", FIG / "attacker"
        FIG.mkdir(parents=True, exist_ok=True)
        attacker_rounds()
        attacker_curves()
        print("wrote", sorted(p.name for p in FIG.iterdir()))
        sys.exit()
    if mode == "across":
        FIG.mkdir(parents=True, exist_ok=True)
        across_modes()
        print("wrote", FIG / "across-modes.png")
        sys.exit()
    if mode != "base":
        RES, FIG = RES / mode, FIG / mode
    FIG.mkdir(parents=True, exist_ok=True)
    learning_curves()
    comparison()
    if (RES / "checkpoints.json").exists():
        budget()
    if (RES / "swap.json").exists():
        swap_chart()
    if (RES / "before.json").exists():
        family_chart()
    print("wrote", sorted(p.name for p in FIG.iterdir()))

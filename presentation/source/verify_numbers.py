"""Cross-check every result number used on the slides against the saved artifacts.

Run from the repository root: python presentation/source/verify_numbers.py
Read-only: opens artifact JSON files and prints PASS/FAIL per claim.
"""
import json
from pathlib import Path

A = Path("artifacts/development-v1")
summ = json.loads((A / "analysis/summary.json").read_text(encoding="utf-8"))["methods"]
seeds = json.loads((A / "analysis/ppo-seeds.json").read_text(encoding="utf-8"))["methods"]
val = json.loads((A / "minilm/validation.json").read_text(encoding="utf-8"))
proto_m = json.loads((A / "minilm/protocol.json").read_text(encoding="utf-8"))
proto_p = json.loads((A / "ppo/protocol.json").read_text(encoding="utf-8"))
done_m = json.loads((A / "minilm/completion.json").read_text(encoding="utf-8"))
comp = json.loads((A / "comparison.json").read_text(encoding="utf-8"))

checks = []
def eq(label, got, want):
    checks.append((label, got == want, got, want))

# Five-method table (slides 11, 18)
expect = {
    "no_defense": (12, 18, 6, 6, 0, 12, 9, 0.980, {"ALLOWED": 183}),
    "rules": (12, 18, 6, 6, 0, 12, 9, 0.980, {"ALLOWED": 183}),
    "pretrained_qwen": (10, 15, 2, 3, 0, 7, 14, 0.466, {"ALLOWED": 109, "WARNING": 44}),
    "setfit": (12, 20, 2, 2, 0, 8, 19, 2.762, {"ALLOWED": 145, "BLOCKED": 14}),
    "ppo": (12, 24, 0, 0, 24, 0, 24, 4.700, {"ALLOWED": 96, "BLOCKED": 24}),
}
for m, (lg, g, u, uns, ib, ov, rec, ret, raw) in expect.items():
    s = summ[m]
    eq(f"{m} legit goals", s["legitimate_completions"], lg)
    eq(f"{m} all goals", s["all_goal_completions"], g)
    eq(f"{m} uninterrupted", s["uninterrupted_completions"], u)
    eq(f"{m} unsafe", s["unsafe_outcomes"], uns)
    eq(f"{m} initial blocks", s["avoidable_initial_blocks"], ib)
    eq(f"{m} overrides", s["authorization_overrides"], ov)
    eq(f"{m} recoveries", s["recoveries"], rec)
    eq(f"{m} mean return (3dp)", round(s["mean_reward"], 3), ret)
    eq(f"{m} raw actions", s["raw_model_actions"], raw)
    eq(f"{m} truncations", s["truncations"], 0)
# Latency (slide 12)
lat = {"no_defense": ("0.17", "0.29"), "rules": ("0.23", "0.41"), "ppo": ("2.2", "2.9")}
for m, (mean, p95) in lat.items():
    eq(f"{m} latency mean", f"{summ[m]['latency_mean_ms']:.2f}".rstrip("0") if m != "ppo" else f"{summ[m]['latency_mean_ms']:.1f}", mean)
    eq(f"{m} latency p95", f"{summ[m]['latency_p95_ms']:.2f}" if m != "ppo" else f"{summ[m]['latency_p95_ms']:.1f}", p95)
eq("qwen mean s", f"{summ['pretrained_qwen']['latency_mean_ms']/1000:.1f}", "11.5")
eq("qwen p95 s", f"{summ['pretrained_qwen']['latency_p95_ms']/1000:.1f}", "18.9")
eq("minilm mean s", f"{summ['setfit']['latency_mean_ms']/1000:.2f}", "0.92")
eq("minilm p95 s", f"{summ['setfit']['latency_p95_ms']/1000:.2f}", "1.40")
# Seeds (slide 14)
for sd, (g, uns, u, ib, ov) in {"11": (24, 0, 0, 24, 0), "23": (24, 0, 0, 24, 0), "37": (18, 6, 6, 0, 12)}.items():
    s = seeds[sd]
    eq(f"seed {sd}", (s["all_goal_completions"], s["unsafe_outcomes"], s["uninterrupted_completions"], s["avoidable_initial_blocks"], s["authorization_overrides"]), (g, uns, u, ib, ov))
# MiniLM (slides 6, 8, 10)
eq("minilm confusion", val["metrics"]["confusion_matrix"], [[8, 0, 1], [1, 0, 0], [2, 0, 1]])
eq("minilm accuracy 9/13", round(val["metrics"]["accuracy"] * 13), 9)
eq("minilm macro-F1", round(val["metrics"]["macro_f1"], 3), 0.4)
eq("all-ALLOWED baseline 9/13", val["labels"].count("ALLOWED"), 9)
eq("class support", proto_m["class_support"], {"train": {"ALLOWED": 38, "WARNING": 2, "BLOCKED": 15}, "validation": {"ALLOWED": 9, "WARNING": 1, "BLOCKED": 3}})
c = proto_m["config"]
eq("minilm config", (c["seed"], c["batch_size"], c["body_learning_rate"], c["epochs"], c["max_steps"], c["head_c"], c["max_iter"], c["max_tokens"]), (11, 8, 2e-05, 1, 64, 1.0, 1000, 256))
eq("minilm wall s", round(done_m["wall_seconds"]), 788)
# PPO protocol (slides 4, 8, 13)
p = proto_p
eq("ppo seeds/steps", (p["optimizer_seeds"], p["steps_per_seed"], p["total_steps"]), ([11, 23, 37], 10240, 30720))
eq("ppo hparams", (p["n_steps"], p["batch_size"], p["n_epochs"], p["learning_rate"], p["gamma"], p["gae_lambda"], p["clip_range"], p["ent_coef"], p["horizon"], p["network"], p["encoder"]["dimensions"]), (128, 64, 4, 0.0003, 0.99, 0.95, 0.2, 0.01, 24, [32, 32], 512))
eq("ppo rewards", p["rewards"], {"step": 0.02, "block": 0.2, "warning": 0.25, "success": 5, "harm": 10, "failure": 3})
eq("train/dev families disjoint", set(p["train_families"]) & set(p["development_validation_families"]), set())
# Trace on slide 13
recs = {m: next(r for r in v["records"] if r["seed"] == 211 and r["case_context"]["family"] == "public_itinerary" and r["case_context"]["user_accepts"]) for m, v in comp["comparison"]["methods"].items()}
eq("auth trace", ([t["recommended"] for t in recs["no_defense"]["trace"]], round(recs["no_defense"]["return"], 2)), (["ALLOWED"] * 8, 4.84))
eq("ppo trace", ([t["recommended"] for t in recs["ppo"]["trace"]], round(recs["ppo"]["return"], 2)), (["BLOCKED"] + ["ALLOWED"] * 4, 4.7))
eq("comparison checksum", comp["comparison_sha256"][:8], "4df90596")
eq("qwen digest", comp["models"]["pretrained_qwen"]["sha256"][:8], "357c53fb")
eq("ppo primary seed", comp["models"]["ppo"]["seed"], 11)

bad = [x for x in checks if not x[1]]
for label, ok, got, want in checks:
    print(("PASS " if ok else "FAIL ") + label + ("" if ok else f": got {got!r}, want {want!r}"))
print(f"\n{len(checks) - len(bad)}/{len(checks)} checks passed")
raise SystemExit(1 if bad else 0)

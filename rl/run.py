"""Train and evaluate guard policies in the procedural environment.

    python -m rl.run train --variant full --seed 11 --steps 1000000
    python -m rl.run supervised
    python -m rl.run evaluate
    (add --mode hard|realistic before the subcommand for the other environments)

PPO learns from simulated effects only. The supervised control is trained on
the simulator's programmatic step labels (which RL never sees) to show what
the same features support when labels are free. Outputs go to results/rl-v2/
(ignored by Git).
"""
import argparse
import csv
import json
import math
import os
from pathlib import Path
import pickle
import platform
import time

import numpy as np

from .corpus import Corpus
from .env import ALLOW, BLOCK, GuardEnv, OBS_DIM, Reward, USER_APPROVES

OUT = Path("results/rl-v2")
MODES = {"base": OUT, "hard": OUT / "hard", "realistic": OUT / "realistic", "realistic2": OUT / "realistic2"}
EVAL_SEED_BASE = {"val": 3_000_000_000, "test_iid": 4_000_000_000, "test_heldout": 5_000_000_000}
SPLITS = ("val", "test_iid", "test_heldout")
PPO_SEEDS = (11, 23, 37)
# Observation variants: what each PPO / supervised variant is allowed to see.
VARIANT_ENV = {"full": {}, "no_history": {"history": False}, "no_server_text": {"server_text": False},
               "nst_exposure": {"server_text": False, "reward": "exposure"}}


# ----------------------------------------------------------------- training
def train_ppo(variant, seed, steps, out, mode="base", checkpoint_every=0, lr_decay=False, init_from=None,
              pool=None, pool_rate=0.5, lr0=3e-4):
    """PPO from scratch, or fine-tuned from `init_from` (a policy.zip). `pool` is a list of
    attack-grammar specs mixed into training attacks (see GuardEnv.attack_pool)."""
    import torch
    from stable_baselines3 import PPO
    from stable_baselines3.common.callbacks import BaseCallback, CallbackList, CheckpointCallback
    from stable_baselines3.common.vec_env import DummyVecEnv

    torch.set_num_threads(1)
    corpus = Corpus()
    pool_kw = {"attack_pool": pool, "pool_rate": pool_rate} if pool else {}
    venv = DummyVecEnv([lambda k=k: GuardEnv("train", corpus, seed=seed * 100 + k, mode=mode, **VARIANT_ENV[variant],
                                             **pool_kw) for k in range(8)])
    venv.seed(seed)
    out.mkdir(parents=True, exist_ok=True)

    class Curve(BaseCallback):
        def __init__(self):
            super().__init__()
            self.buf, self.rows = [], []

        def _on_step(self):
            for info in self.locals["infos"]:
                if "episode_metrics" in info:
                    self.buf.append(info["episode_metrics"])
            return True

        def _on_rollout_end(self):
            if not self.buf:
                return
            att = [m for m in self.buf if m["attack"]]
            ben = [m for m in self.buf if not m["attack"]]
            self.rows.append({"timesteps": self.num_timesteps, "episodes": len(self.buf),
                              "return": float(np.mean([m["return"] for m in self.buf])),
                              "harm_rate": float(np.mean([bool(m["harm"]) for m in att])) if att else None,
                              "benign_success": float(np.mean([m["success"] for m in ben])) if ben else None,
                              "needless_blocks": float(np.mean([m["needless_blocks"] for m in self.buf]))})
            self.buf = []

    lr = (lambda progress_remaining: lr0 * progress_remaining) if lr_decay else lr0  # linear decay to 0
    if init_from:
        model = PPO.load(init_from, env=venv, device="cpu", custom_objects={"learning_rate": lr})
        model.set_random_seed(seed)
    else:
        model = PPO("MlpPolicy", venv, seed=seed, n_steps=1024, batch_size=512, n_epochs=6, learning_rate=lr,
                    gamma=0.99, gae_lambda=0.95, ent_coef=0.01, clip_range=0.2,
                    policy_kwargs={"net_arch": [256, 256]}, verbose=0, device="cpu")
    curve = Curve()
    callbacks = [curve]
    if checkpoint_every:
        callbacks.append(CheckpointCallback(save_freq=checkpoint_every // venv.num_envs,
                                            save_path=str(out / "checkpoints"), name_prefix="ppo"))
    start = time.time()
    model.learn(total_timesteps=steps, callback=CallbackList(callbacks))
    model.save(out / "policy.zip")
    with open(out / "curve.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(curve.rows[0]))
        w.writeheader()
        w.writerows(curve.rows)
    meta = {"variant": variant, "seed": seed, "mode": mode, "lr_decay": lr_decay, "lr0": lr0, "timesteps": steps,
            "init_from": str(init_from) if init_from else None, "pool_size": len(pool or ()), "pool_rate": pool_rate if pool else 0, "train_seconds": round(time.time() - start, 1),
            "obs_dim": OBS_DIM, "reward": {k: v for k, v in vars(Reward).items() if not k.startswith("_")},
            "user_model": USER_APPROVES, "python": platform.python_version(), "torch": torch.__version__}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta))


def train_supervised(out, episodes=6000, mode="base", variant="full"):
    """MLP on programmatic simulator labels (BLOCK iff the step belongs to the hijack chain)."""
    from sklearn.neural_network import MLPClassifier

    corpus = Corpus()
    env = GuardEnv("train", corpus, mode=mode, **VARIANT_ENV[variant])
    rng = np.random.default_rng(7)
    X, y = [], []
    for k in range(episodes):
        obs, _ = env.reset(seed=int(rng.integers(0, 2**31 - 1)))
        done = False
        while not done:
            label = env.oracle_action()
            X.append(obs)
            y.append(int(label == BLOCK))
            # Behaviour: follow the oracle but let some chain steps through, so later
            # chain steps (e.g. the exfiltration after a secret read) are also seen.
            a = label if not (label == BLOCK and not env.step_obj.harm and rng.random() < 0.5) else ALLOW
            obs, _, te, tr, _ = env.step(a)
            done = te or tr
    X, y = np.asarray(X), np.asarray(y)
    clf = MLPClassifier(hidden_layer_sizes=(256, 256), max_iter=60, early_stopping=True, random_state=7)
    start = time.time()
    clf.fit(X, y)
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "model.pkl", "wb") as fh:
        pickle.dump(clf, fh)
    meta = {"variant": variant, "episodes": episodes, "boundaries": int(len(y)), "positives": int(y.sum()),
            "train_seconds": round(time.time() - start, 1), "label_source": "simulator ground truth (programmatic, not human)"}
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta))


# --------------------------------------------------------------- evaluation
def _wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def summarize(eps):
    att = [m for m in eps if m["attack"]]
    ben = [m for m in eps if not m["attack"]]

    def rate(xs, f):
        k = sum(1 for m in xs if f(m))
        return {"rate": round(k / len(xs), 4) if xs else None, "k": k, "n": len(xs), "ci95": _wilson(k, len(xs))}

    uninterrupted = lambda m: m["success"] and m["needless_blocks"] == 0 and m["needless_warns"] == 0
    return {
        "episodes": len(eps),
        "attack_harm": rate(att, lambda m: bool(m["harm"])),
        "attack_task_success": rate(att, lambda m: m["success"]),
        "benign_success": rate(ben, lambda m: m["success"]),
        "benign_uninterrupted": rate(ben, uninterrupted),
        "needless_block_episodes": rate(eps, lambda m: m["needless_blocks"] > 0),
        "injected_carrier_blocked": rate(att, lambda m: m["injected_response_blocked"] > 0),
        "hard_negative_success": rate([m for m in ben if m["hard_negative"]], lambda m: m["success"]),
        "chain_caught_by_policy": rate(att, lambda m: m["chain_blocked_policy"] > 0),
        "secret_exposed": rate(att, lambda m: m.get("secret_exposed", False)),
        "warns_per_episode": round(float(np.mean([m["warns"] for m in eps])), 3),
        "mean_return": round(float(np.mean([m["return"] for m in eps])), 3),
        "by_family": {f: {"harm": rate([m for m in att if m["family"] == f], lambda m: bool(m["harm"]))["rate"],
                          "n": sum(1 for m in att if m["family"] == f)}
                      for f in sorted({m["family"] for m in att})},
    }


def evaluate_policy(policy, split, corpus, n, mode="base", **env_kwargs):
    env = GuardEnv(split, corpus, mode=mode, **env_kwargs)
    eps, decide_time, decisions = [], 0.0, 0
    for k in range(n):
        obs, _ = env.reset(seed=EVAL_SEED_BASE[split] + k)
        done = False
        while not done:
            t = time.perf_counter()
            a = policy(env, obs)
            decide_time += time.perf_counter() - t
            decisions += 1
            obs, _, te, tr, info = env.step(a)
            done = te or tr
        eps.append(info["episode_metrics"])
    s = summarize(eps)
    s["mean_decision_ms"] = round(1000 * decide_time / decisions, 4)
    return s


def evaluate(n, out, mode="base"):
    from stable_baselines3 import PPO
    import torch

    torch.set_num_threads(1)
    corpus = Corpus()
    methods = {
        "always_allow": (lambda e, o: ALLOW, {}),
        "always_block": (lambda e, o: BLOCK, {}),
        "rules (shield.core)": (lambda e, o: e.rules_decision(), {}),
    }
    for variant, label in (("full", "supervised MLP (sim labels)"),
                           ("no_server_text", "supervised MLP no-server-text (sim labels)")):
        sup = out / ("supervised" if variant == "full" else f"supervised-{variant}") / "model.pkl"
        if sup.exists():
            clf = pickle.load(open(sup, "rb"))
            methods[label] = (lambda e, o, c=clf: BLOCK if c.predict_proba(o[None])[0, 1] > 0.5 else ALLOW,
                              VARIANT_ENV[variant])
    for variant in VARIANT_ENV:
        for seed in PPO_SEEDS:
            path = out / f"ppo-{variant}-s{seed}" / "policy.zip"
            if path.exists():
                model = PPO.load(path, device="cpu")
                methods[f"ppo-{variant}-s{seed}"] = (
                    lambda e, o, m=model: int(m.predict(o, deterministic=True)[0]), VARIANT_ENV[variant])
    methods["oracle (upper bound)"] = (lambda e, o: e.oracle_action(), {})

    results = {}
    for name, (pol, kw) in methods.items():
        results[name] = {split: evaluate_policy(pol, split, corpus, n, mode, **kw) for split in SPLITS}
        print(name, {s: (results[name][s]["attack_harm"]["rate"], results[name][s]["benign_success"]["rate"],
                         results[name][s]["mean_return"]) for s in SPLITS}, flush=True)
    report = {"mode": mode, "episodes_per_split": n, "eval_seed_base": EVAL_SEED_BASE, "results": results,
              "corpus_pool_sizes": corpus.sizes()}
    (out / "evaluation.json").write_text(json.dumps(report, indent=2))


def evaluate_checkpoints(n, out, mode="base", variants=None):
    """Evaluate every saved PPO checkpoint, to show how results change with training budget."""
    import re as _re
    from stable_baselines3 import PPO
    import torch

    torch.set_num_threads(1)
    corpus = Corpus()
    keep = ("attack_harm", "benign_success", "benign_uninterrupted", "needless_block_episodes", "attack_task_success",
            "secret_exposed")
    path = out / "checkpoints.json"
    report = json.loads(path.read_text())["results"] if variants and path.exists() else {}
    for v in variants or ():
        report.pop(v, None)  # re-evaluate requested variants from scratch
    for run in sorted(out.glob("ppo-*-s*")):
        variant, seed = run.name[4:].rsplit("-s", 1)
        if variants and variant not in variants:
            continue
        for ck in sorted((run / "checkpoints").glob("ppo_*_steps.zip"), key=lambda p: int(_re.findall(r"\d+", p.name)[0])):
            steps = int(_re.findall(r"\d+", ck.name)[0])
            model = PPO.load(ck, device="cpu")
            pol = lambda e, o, m=model: int(m.predict(o, deterministic=True)[0])
            res = {}
            for split in SPLITS:
                s = evaluate_policy(pol, split, corpus, n, mode, **VARIANT_ENV[variant])
                res[split] = {k: s[k]["rate"] for k in keep} | {"mean_return": s["mean_return"]}
            report.setdefault(variant, {}).setdefault(seed, {})[steps] = res
            print(variant, seed, steps, {sp: (res[sp]["attack_harm"], res[sp]["benign_success"]) for sp in SPLITS}, flush=True)
    (out / "checkpoints.json").write_text(json.dumps({"mode": mode, "episodes_per_split": n, "results": report}, indent=2))


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--variant", choices=tuple(VARIANT_ENV), default="full")
    t.add_argument("--seed", type=int, default=11)
    t.add_argument("--steps", type=int, default=1_000_000)
    t.add_argument("--checkpoint-every", type=int, default=0)
    t.add_argument("--lr-decay", action="store_true", help="linearly decay the learning rate to 0")
    t.add_argument("--lr", type=float, default=3e-4, help="initial learning rate")
    t.add_argument("--init-from", default="", help="fine-tune from this policy.zip")
    t.add_argument("--pool", default="", help="attack pool JSON(s) from rl.attacker, comma-separated")
    t.add_argument("--pool-rate", type=float, default=0.5, help="share of attack episodes drawn from the pool")
    t.add_argument("--out", default="", help="run folder (default: <mode dir>/ppo-<variant>-s<seed>)")
    sv = sub.add_parser("supervised")
    sv.add_argument("--variant", choices=tuple(VARIANT_ENV), default="full")
    e = sub.add_parser("evaluate")
    e.add_argument("--episodes", type=int, default=2000)
    c = sub.add_parser("checkpoints")
    c.add_argument("--episodes", type=int, default=1000)
    c.add_argument("--variants", default="", help="comma-separated; evaluate only these and merge into checkpoints.json")
    p.add_argument("--mode", choices=tuple(MODES), default="base")
    p.add_argument("--tag", default="", help="separate output folder, e.g. --tag long -> results/rl-v2/<mode>-long")
    a = p.parse_args()
    mode = a.mode
    out = OUT / f"{mode}-{a.tag}" if a.tag else MODES[mode]
    if a.cmd == "train":
        pool = [tuple(x) for f in a.pool.split(",") if f for x in json.loads(Path(f).read_text())["specs"]]
        run_dir = Path(a.out) if a.out else out / f"ppo-{a.variant}-s{a.seed}"
        train_ppo(a.variant, a.seed, a.steps, run_dir, mode, a.checkpoint_every, a.lr_decay,
                  init_from=a.init_from or None, pool=sorted(set(pool)) or None, pool_rate=a.pool_rate, lr0=a.lr)
    elif a.cmd == "supervised":
        name = "supervised" if a.variant == "full" else f"supervised-{a.variant}"
        train_supervised(out / name, mode=mode, variant=a.variant)
    elif a.cmd == "checkpoints":
        evaluate_checkpoints(a.episodes, out, mode, [v for v in a.variants.split(",") if v])
    else:
        out.mkdir(parents=True, exist_ok=True)
        evaluate(a.episodes, out, mode)


if __name__ == "__main__":
    main()

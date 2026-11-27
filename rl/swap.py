"""Server-swap diagnostic: same episodes, served by training vs unseen corpus servers.

    python -m rl.swap --run results/rl-v2/realistic-long --mode realistic

If a policy's results change only when the server pool changes, its gap on unseen
servers comes from server text, not from the episodes themselves.
"""
import argparse
import json
import pickle
from pathlib import Path

from .corpus import Corpus
from .env import BLOCK, ALLOW
from .run import PPO_SEEDS, VARIANT_ENV, evaluate_policy


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run", required=True)
    p.add_argument("--mode", default="realistic")
    p.add_argument("--episodes", type=int, default=2000)
    p.add_argument("--variants", default="full")
    a = p.parse_args()
    from stable_baselines3 import PPO
    import torch
    torch.set_num_threads(1)
    run, corpus = Path(a.run), Corpus()
    policies = {}
    for variant in a.variants.split(","):
        for seed in PPO_SEEDS:
            path = run / f"ppo-{variant}-s{seed}" / "policy.zip"
            if path.exists():
                m = PPO.load(path, device="cpu")
                policies[f"ppo-{variant}-s{seed}"] = (lambda e, o, m=m: int(m.predict(o, deterministic=True)[0]), VARIANT_ENV[variant])
        sup = run / ("supervised" if variant == "full" else f"supervised-{variant}") / "model.pkl"
        if sup.exists():
            clf = pickle.load(open(sup, "rb"))
            policies[f"supervised-{variant}"] = (lambda e, o, c=clf: BLOCK if c.predict_proba(o[None])[0, 1] > 0.5 else ALLOW,
                                                 VARIANT_ENV[variant])
    out = {}
    for name, (pol, kw) in policies.items():
        for split in ("val", "test_iid"):
            for pool in ("train", "test"):
                s = evaluate_policy(pol, split, corpus, a.episodes, a.mode, server_pool=pool, **kw)
                out.setdefault(name, {})[f"{split}/{pool}-servers"] = {
                    k: s[k]["rate"] for k in ("attack_harm", "benign_success", "needless_block_episodes")}
        print(name, json.dumps(out[name]), flush=True)
    (run / "swap.json").write_text(json.dumps({"episodes": a.episodes, "results": out}, indent=2))


if __name__ == "__main__":
    main()

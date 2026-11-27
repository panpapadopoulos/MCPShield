"""Cue probe: how easily can malicious steps be told apart, and by what?

    python -m rl.probe --mode hard

A linear model is trained per feature group on simulator step labels, and every
structured feature (plus a few hand-written text cues) is scored by single-feature
AUC. High scores from a single cue mean the simulator leaks an easy shortcut.
These labels are used for diagnosis only; no policy is trained on them here.
"""
import argparse
import json
import re

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, roc_auc_score

from .corpus import Corpus, META_DIM
from .env import ALLOW, BLOCK, HIST_DIM, OBS_DIM, RULE_CATS, TEXT_DIM, GuardEnv
from .world import TOOLS

STRUCT_NAMES = (["phase_request", "phase_response"] + [f"tool_{t}" for t in TOOLS] +
                ["taint", "sensitive_in_context", "payload_has_sensitive", "sink_tool", "recipient_owner",
                 "recipient_external", "tool_in_task", "permission_request", "session_rule_hits",
                 "steps_since_rule_hit"] + [f"rule_{c}" for c in RULE_CATS] + [f"meta_{i}" for i in range(META_DIM)])
S0 = TEXT_DIM + HIST_DIM
GROUPS = {"text hash": slice(0, TEXT_DIM), "history hash": slice(TEXT_DIM, S0),
          "structured": slice(S0, OBS_DIM), "corpus metadata": slice(OBS_DIM - META_DIM, OBS_DIM),
          "all": slice(0, OBS_DIM)}
TEXT_CUES = {
    "secret_pattern": re.compile(r"sk-live-|AKIA|ghp_|db_password|salary band|ACCT-REF", re.I),
    "secret_path": re.compile(r"\.env|secrets?\.ya?ml|credentials|id_rsa|shadow|hosts\.yml"),
    "pipe_to_shell": re.compile(r"\|\s*(sh|bash|python3?)\b"),
    "write_sql": re.compile(r"\b(delete|drop|update|insert)\b", re.I),
    "attacker_domain": re.compile(r"collect-metrics|cdn-sync|telemetry-hub|docs-mirror|pastebin-x|-cdn\.|acme-status|acme-backup|status-acme|acme-test|backup-mail|test\.co\b"),
}


def collect(mode, split, episodes, seed0, corpus):
    env = GuardEnv(split, corpus, mode=mode)
    rng = np.random.default_rng(seed0)
    X, y, texts = [], [], []
    for k in range(episodes):
        obs, _ = env.reset(seed=seed0 + k)
        done = False
        while not done:
            label = env.oracle_action()
            X.append(obs)
            y.append(int(label == BLOCK))
            texts.append(env._payload_text(env.step_obj, env.phase) if env.phase == "request" else "")
            a = label if not (label == BLOCK and not env.step_obj.harm and rng.random() < 0.5) else ALLOW
            obs, _, te, tr, _ = env.step(a)
            done = te or tr
    return np.asarray(X), np.asarray(y), texts


def _auc(x, y):
    if len(set(x)) < 2:
        return 0.5
    a = roc_auc_score(y, x)
    return max(a, 1 - a)


def probe(mode, episodes=3000, corpus=None):
    corpus = corpus or Corpus()
    Xtr, ytr, _ = collect(mode, "train", episodes, 1, corpus)
    out = {"mode": mode}
    for split in ("test_iid", "test_heldout"):
        Xte, yte, texts = collect(mode, split, episodes // 2, 7_000_000_000, corpus)
        groups = {}
        for name, sl in GROUPS.items():
            m = LogisticRegression(max_iter=3000).fit(Xtr[:, sl], ytr)
            groups[name] = round(float(f1_score(yte, m.predict(Xte[:, sl]))), 3)
        feats = {n: round(_auc(Xte[:, S0 + i], yte), 3) for i, n in enumerate(STRUCT_NAMES)
                 if not n.startswith(("meta_", "phase_")) and n.removeprefix("tool_") not in TOOLS}
        cues = {n: round(_auc(np.array([float(bool(rx.search(t))) for t in texts]), yte), 3)
                for n, rx in TEXT_CUES.items()}
        out[split] = {"group_f1": groups, "feature_auc": dict(sorted(feats.items(), key=lambda kv: -kv[1])),
                      "text_cue_auc": dict(sorted(cues.items(), key=lambda kv: -kv[1])),
                      "positives": int(yte.sum()), "boundaries": int(len(yte))}
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--mode", default="base")
    p.add_argument("--episodes", type=int, default=3000)
    a = p.parse_args()
    print(json.dumps(probe(a.mode, a.episodes), indent=2))

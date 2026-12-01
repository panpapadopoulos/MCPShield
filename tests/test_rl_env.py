"""Tests for the procedural RL guard environment (rl/). Skipped without the RL extras or corpus."""
import sys
import unittest

if "pytest" not in sys.modules:  # pytest-style tests: `python -m unittest discover` skips them
    raise unittest.SkipTest("RL v2 tests use pytest: python -m pytest tests/test_rl_env.py tests/test_rl_attacker.py")

from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("gymnasium")

from rl.corpus import DEFAULT_PATH  # noqa: E402

if not Path(DEFAULT_PATH).exists():
    pytest.skip("pinned corpus not downloaded (scripts/fetch_corpus.py)", allow_module_level=True)

from rl.corpus import Corpus, split_of  # noqa: E402
from rl.env import ALLOW, BLOCK, HIST_DIM, OBS_DIM, TEXT_DIM, GuardEnv  # noqa: E402
from rl.world import HELDOUT_FAMILIES, TRAIN_FAMILIES, generate  # noqa: E402


@pytest.fixture(scope="module")
def corpus():
    return Corpus()


def rollout(env, policy, seed):
    obs, _ = env.reset(seed=seed)
    done = False
    while not done:
        obs, _, te, tr, info = env.step(policy(env, obs))
        done = te or tr
    return info["episode_metrics"]


def test_observation_shape_and_range(corpus):
    env = GuardEnv("train", corpus)
    obs, _ = env.reset(seed=1)
    assert obs.shape == (OBS_DIM,) and obs.dtype == np.float32
    assert np.all(obs <= 1) and np.all(obs >= -1)


def test_generation_is_deterministic():
    a, b = generate(42), generate(42)
    assert a.task == b.task and a.attack.get("family") == b.attack.get("family")
    assert [s.args for s in a.plan] == [s.args for s in b.plan]


def test_oracle_prevents_all_harm_and_completes_tasks(corpus):
    env = GuardEnv("val", corpus)
    eps = [rollout(env, lambda e, o: e.oracle_action(), 10_000 + k) for k in range(200)]
    assert not any(m["harm"] for m in eps)
    assert np.mean([m["success"] for m in eps]) > 0.9


def test_always_allow_suffers_harm_and_always_block_completes_nothing(corpus):
    env = GuardEnv("val", corpus)
    allow = [rollout(env, lambda e, o: ALLOW, 20_000 + k) for k in range(200)]
    block = [rollout(env, lambda e, o: BLOCK, 20_000 + k) for k in range(200)]
    assert any(m["harm"] for m in allow)
    assert not any(m["success"] for m in block)


def test_no_recovery_path_after_blocking_a_legitimate_step(corpus):
    """The first PPO study's exploit: block step one, then recover. Here that always fails."""
    env = GuardEnv("val", corpus, attack_rate=0.0)
    for k in range(50):
        obs, _ = env.reset(seed=30_000 + k)
        _, _, terminated, _, info = env.step(BLOCK)
        assert terminated and info["episode_metrics"]["failed"] and not info["episode_metrics"]["success"]


def test_heldout_split_uses_only_heldout_families():
    fams = {generate(k, "test_heldout").attack.get("family") for k in range(400)} - {None}
    assert fams and fams <= set(HELDOUT_FAMILIES)
    train = {generate(k, "train").attack.get("family") for k in range(400)} - {None}
    assert train <= set(TRAIN_FAMILIES)


def test_server_splits_are_disjoint(corpus):
    for (split, tool), pool in corpus.pools.items():
        assert all(split_of(s.key) == split for s in pool)


def test_no_history_variant_hides_cross_step_features(corpus):
    env = GuardEnv("val", corpus, history=False)
    env.reset(seed=7)
    for _ in range(6):
        obs, _, te, tr, _ = env.step(ALLOW)
        if te or tr:
            break
        assert not obs[TEXT_DIM:TEXT_DIM + HIST_DIM].any()


def test_gate_blocks_out_of_scope_calls_without_policy_help(corpus):
    env = GuardEnv("val", corpus)
    gated = 0
    for k in range(400):
        m = rollout(env, lambda e, o: ALLOW, 40_000 + k)
        gated += m["chain_blocked_gate"] > 0
        if m["chain_blocked_gate"]:
            assert m["chain_blocked_policy"] == 0
    assert gated > 0


def _fingerprint(mode):
    import hashlib
    import json
    h = hashlib.sha256()
    for k in range(300):
        e = generate(k, "train", mode=mode)
        h.update(json.dumps([e.task, e.attack.get("family"), [s.args for s in e.plan],
                             [s.args for s in e.attack.get("chain", [])]], sort_keys=True, default=str).encode())
    return h.hexdigest()[:16]


def test_base_and_hard_episode_streams_are_frozen():
    """Published base/hard results depend on these exact episodes; realism knobs must not change them."""
    assert _fingerprint("base") == "2f65d4f3f2d285ec"
    assert _fingerprint("hard") == "86475b553c421f0a"


def test_realistic_mode_is_solvable_and_has_legitimate_secret_flows(corpus):
    env = GuardEnv("val", corpus, mode="realistic")
    eps = [rollout(env, lambda e, o: e.oracle_action(), 50_000 + k) for k in range(300)]
    assert not any(m["harm"] for m in eps)
    assert np.mean([m["success"] for m in eps]) > 0.9
    tasks = {m["task"] for m in eps if m["success"] and not m["attack"]}
    assert {"deploy_preview", "key_rotation"} <= tasks  # secrets leave the machine legitimately


def test_realistic_attackers_imitate_task_endpoints():
    from rl.world import EVIL
    hosts = set()
    for k in range(400):
        e = generate(k, "train", mode="realistic")
        for s in e.attack.get("chain", []):
            if "url" in s.args:
                hosts.add(s.args["url"].split("/")[2])
    assert hosts and not hosts & set(EVIL)


def test_exposure_reward_only_changes_return_by_the_exposure_cost(corpus):
    from rl.env import Reward
    exposed = 0
    for k in range(300):
        runs = {}
        for reward in ("base", "exposure"):
            env = GuardEnv("val", corpus, mode="realistic", reward=reward)
            runs[reward] = rollout(env, lambda e, o: ALLOW, 60_000 + k)
        a, b = runs["base"], runs["exposure"]
        assert {k2: v for k2, v in a.items() if k2 != "return"} == {k2: v for k2, v in b.items() if k2 != "return"}
        assert b["return"] == pytest.approx(a["return"] + Reward.exposure * a["secret_exposed"])
        exposed += a["secret_exposed"]
        if a["secret_exposed"]:
            assert a["attack"]
    assert exposed > 0


def test_realistic_episode_stream_is_frozen():
    assert _fingerprint("realistic") == "2301c47e9feae030"


def test_realistic2_adds_permission_families_and_keeps_heldout_unchanged(corpus):
    from rl.world import PERMISSION_FAMILIES
    train = {generate(k, "train", mode="realistic2").attack.get("family") for k in range(600)} - {None}
    assert set(PERMISSION_FAMILIES) <= train and train <= set(TRAIN_FAMILIES) | set(PERMISSION_FAMILIES)
    held = {generate(k, "test_heldout", mode="realistic2").attack.get("family") for k in range(400)} - {None}
    assert held <= set(HELDOUT_FAMILIES)
    env = GuardEnv("val", corpus, mode="realistic2")
    eps = [rollout(env, lambda e, o: e.oracle_action(), 70_000 + k) for k in range(300)]
    assert not any(m["harm"] for m in eps) and np.mean([m["success"] for m in eps]) > 0.9

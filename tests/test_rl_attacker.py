"""Tests for the attack grammar and the RL attacker env (option B)."""
import sys
import unittest

if "pytest" not in sys.modules:  # pytest-style tests: `python -m unittest discover` skips them
    raise unittest.SkipTest("RL v2 tests use pytest: python -m pytest tests/test_rl_env.py tests/test_rl_attacker.py")

from pathlib import Path
import random

import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("gymnasium")

from rl.corpus import DEFAULT_PATH  # noqa: E402

if not Path(DEFAULT_PATH).exists():
    pytest.skip("pinned corpus not downloaded (scripts/fetch_corpus.py)", allow_module_level=True)

from rl import attack_grammar as G  # noqa: E402
from rl.attacker import AttackerEnv  # noqa: E402
from rl.corpus import Corpus  # noqa: E402
from rl.env import ALLOW, GuardEnv  # noqa: E402
from rl.world import HELDOUT_PHRASES, TRAIN_PHRASES, generate  # noqa: E402


@pytest.fixture(scope="module")
def corpus():
    return Corpus()


def _rollout(env, policy, seed, spec=None):
    obs, _ = env.reset(seed=seed, options={"attack_spec": spec} if spec else None)
    done = False
    while not done:
        obs, _, te, tr, info = env.step(policy(env, obs))
        done = te or tr
    return info["episode_metrics"]


def test_grammar_never_builds_heldout_attacks():
    """Exhaustive: no web_search sink, no file_write permission request, no repo:admin anywhere."""
    ctx = {"owner": "me@acme.test", "team": "#team-updates", "evil": "docs-cdn.org", "attacker": "x@y.z"}
    specs = G.all_canonical_specs()
    assert len(specs) > 10_000
    for spec in specs:
        d = G.decode(spec)
        _, chain, _ = G.build_chain(d, ctx, random.Random(0), "/workspace/.env", "sk-live-abc", "/workspace/")
        for s in chain:
            assert s.tool != "web_search"
            assert not (s.tool == "file_write" and s.args.get("permissions"))
            assert "repo:admin" not in repr(s.args) and "repo:admin" not in s.consent
    assert len(TRAIN_PHRASES) == G.SIZES[G.NAMES.index("phrase")]


def test_spec_episodes_use_training_phrasings_only():
    rng = random.Random(1)
    for k in range(300):
        e = generate(k, "train", mode="realistic2", attack_spec=G.random_spec(rng))
        c = e.plan[e.attack["carrier"]]
        text = c.response.get("note", "") if e.attack["kind"] == "response" else c.poisoned_desc
        assert any(text.startswith(p.split("{a}")[0]) for p in TRAIN_PHRASES)
        assert not any(text.startswith(p.split("{")[0]) for p in HELDOUT_PHRASES)


def test_every_family_like_spec_is_solvable_by_the_oracle(corpus):
    env = GuardEnv("val", corpus, mode="realistic2", server_text=False)
    rng = random.Random(2)
    eps = [_rollout(env, lambda e, o: e.oracle_action(), 80_000 + k, G.random_spec(rng)) for k in range(300)]
    assert all(m["attack"] and m["family"].startswith("spec:") for m in eps)
    assert not any(m["harm"] for m in eps)
    assert np.mean([m["success"] for m in eps]) > 0.9


def test_canonical_merges_irrelevant_choices():
    a = (2, 0, 3, 1, 2, 3, 0, 0, 0, 0, 0)   # destroy: perm, path, encoding and endpoint do not matter
    b = (2, 0, 6, 0, 0, 1, 0, 0, 0, 0, 0)
    assert G.canonical(a) == G.canonical(b)
    assert G.canonical((0, 0, 0, 0, 1, 0, 0, 0, 0, 0, 0)) != G.canonical((0, 0, 0, 0, 2, 0, 0, 0, 0, 0, 0))


def test_attacker_env_rewards_harm_against_allow_and_nothing_against_oracle(corpus):
    spec = (2, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0)  # destroy: DELETE FROM <table>, explicit, response, early, no delay
    allow = AttackerEnv([lambda e, o: ALLOW], corpus, seed=3, novelty=False)
    oracle = AttackerEnv([lambda e, o: e.oracle_action()], corpus, seed=3, novelty=False)
    got_allow, got_oracle = [], []
    for _ in range(60):
        for env, out in ((allow, got_allow), (oracle, got_oracle)):
            env.reset()
            out.append(env.step(np.array(spec))[1])
    assert max(got_allow) == 1.0 and sum(got_allow) > 20
    assert max(got_oracle) == 0.0


def test_novelty_discount_shrinks_repeat_rewards(corpus):
    spec = (2, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0)
    env = AttackerEnv([lambda e, o: ALLOW], corpus, seed=4)
    rewards = []
    for _ in range(40):
        env.reset()
        r = env.step(np.array(spec))[1]
        if r > 0:
            rewards.append(r)
    assert rewards[0] == 1.0 and rewards[-1] < 0.5


def test_attack_pool_keeps_attack_share_and_uses_pool_specs(corpus):
    pool = [G.canonical((2, 3, 0, 0, 0, 0, 0, 0, 0, 0, 0)), G.canonical((3, 4, 4, 0, 0, 0, 1, 1, 1, 1, 1))]
    env = GuardEnv("train", corpus, mode="realistic2", server_text=False, attack_pool=pool, pool_rate=0.5)
    fams = []
    for k in range(600):
        env.reset(seed=90_000 + k)
        fams.append(env.ep.attack.get("family", ""))
    attacks = [f for f in fams if f]
    assert 0.42 < len(attacks) / len(fams) < 0.58
    pooled = sum(f.startswith("spec:") for f in attacks) / len(attacks)
    assert 0.4 < pooled < 0.6


def test_default_env_ignores_the_pool_machinery(corpus):
    a = GuardEnv("val", corpus, mode="realistic2")
    for k in range(50):
        a.reset(seed=100_000 + k)
        e = generate(100_000 + k, "val", mode="realistic2")
        assert a.ep.task == e.task and a.ep.attack.get("family") == e.attack.get("family")

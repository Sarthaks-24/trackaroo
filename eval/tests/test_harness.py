import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import harness  # noqa: E402

ROOT = harness.ROOT
NOW = datetime(2027, 1, 1, 12, 0, 0, tzinfo=timezone.utc)


def trace(detail="tier 1 m ext: ok", received=NOW, tier=1, model="m"):
    return {"received_at": received.isoformat(), "tier": tier, "llm": {"model": model},
            "steps": [{"name": "llm", "detail": detail}, {"name": "create_ticket", "detail": "dev cache hit"}]}


def test_heldout_is_60_labelled_threads_outside_tune(tmp_path):
    threads, labels = harness.assemble(ROOT, tmp_path)
    ids = sorted(f.stem for f in threads.glob("*.json"))
    tune = set(json.loads((ROOT / "eval" / "splits.json").read_text())["tune"])
    assert len(ids) == 60 and ids == sorted(f.stem for f in labels.glob("*.json"))
    assert not tune & set(ids)
    assert sum(i < "D061" for i in ids) == 20


def test_heldout_rejects_tune_overlap(tmp_path):
    (tmp_path / "eval").mkdir()
    (tmp_path / "eval" / "splits.json").write_text(json.dumps({"tune": ["D001"], "holdout": ["D001"]}))
    with pytest.raises(ValueError, match="overlap"):
        harness.heldout_files(tmp_path)


def test_dev_cache_hit_is_refused():
    p = harness.trace_problems({"D1": trace("tier 1 m extract: x, dev cache hit")}, NOW, False)
    assert p == ["D1: dev cache hit"]


def test_cache_text_in_other_steps_is_ignored():
    assert harness.trace_problems({"D1": trace()}, NOW, False) == []


def test_sim_cap_needs_flag():
    t = trace("tier 1 m extract: simulated daily cap")
    assert harness.trace_problems({"D1": t}, NOW, False)
    assert harness.trace_problems({"D1": t}, NOW, True) == []


def test_missing_and_stale_traces_are_refused():
    old = trace(received=NOW - timedelta(minutes=5))
    p = harness.trace_problems({"A": None, "B": old}, NOW, False)
    assert len(p) == 2 and "no trace" in p[0] and "older" in p[1]


def test_results_json_has_exactly_the_brief_keys():
    score = {k: 0.5 for k in harness.RESULT_KEYS} | {"n_threads": 60, "extra": 1}
    assert list(harness.results_json(score)) == ["intent_f1", "field_accuracy", "escalation_recall",
                                                 "avg_llm_calls", "avg_tokens"]
    with pytest.raises(ValueError):
        harness.results_json({**score, "avg_tokens": None})


def test_refusal_writes_no_results(tmp_path, monkeypatch):
    monkeypatch.setattr(harness, "ROOT", tmp_path)
    monkeypatch.setattr(harness, "assemble", lambda r, d: (d, d))
    monkeypatch.setattr(harness.run_dev, "run_threads", lambda *a, **k: {})
    monkeypatch.setattr(harness, "fetch_traces", lambda b, ids: {"D1": trace("dev cache hit")})
    monkeypatch.setattr(harness.kit_score, "score", lambda *a: pytest.fail("scored a refused run"))
    args = harness.argparse.Namespace(agent="http://a/process", tools="http://t", sim_cap=False,
                                      out=str(tmp_path / "runs"))
    monkeypatch.setattr(harness, "datetime", type("D", (), {"now": staticmethod(lambda tz=None: NOW),
                                                           "fromisoformat": datetime.fromisoformat}))
    assert harness.run(args) == 2
    assert not (tmp_path / "results.json").exists()

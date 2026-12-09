import json

import pytest
from fastapi.testclient import TestClient

from app import main
from conftest import ROOT

client = TestClient(main.app, raise_server_exceptions=False)
JSON = {"content-type": "application/json"}


@pytest.fixture(autouse=True)
def offline_tools():
    import httpx
    main.app.state.http = httpx.AsyncClient(transport=httpx.MockTransport(
        lambda r: (_ for _ in ()).throw(httpx.ConnectError("down"))), base_url="http://x")
    yield
    del main.app.state.http


def test_process_rejects_oversized_body():
    assert client.post("/process", content=b"x" * 256_001, headers=JSON).status_code == 413


def test_process_rejects_malformed_and_non_object_bodies():
    assert client.post("/process", content=b"{bad", headers=JSON).status_code == 422
    assert client.post("/process", json=[1, 2]).status_code == 422


@pytest.mark.parametrize("body", [{}, {"thread_id": "x", "messages": "hi"}, {"thread_id": {"a": 1}, "messages": [None, 1]}])
def test_process_odd_threads_return_a_valid_ticket(body):
    r = client.post("/process", json=body)
    assert r.status_code == 200 and main.VALIDATOR.is_valid(r.json())


def test_chunked_post_is_still_served():
    r = client.post("/process", content=iter([b'{"thread_id": "x", "messages": []}']), headers=JSON)
    assert r.status_code == 200 and main.VALIDATOR.is_valid(r.json())


def test_ticket_path_cannot_reach_files():
    for tid in ("..%2F..%2Fetc%2Fpasswd", "..", "D001%00", "x" * 5000):
        assert client.get(f"/api/tickets/{tid}").status_code in (404, 405, 422)


def test_handover_validates_and_writes_only_by_and_at():
    tid = "SAMPLE-001"
    main.load_fixtures()
    before = json.dumps({k: v for k, v in main.TRACES[tid].items() if k != "handover"}, sort_keys=True)
    r = client.post(f"/api/tickets/{tid}/handover", json={"by": "Asha", "ticket": {"intent": "x"}, "tier": 9})
    assert r.status_code == 200 and set(r.json()) == {"by", "at"}
    after = json.dumps({k: v for k, v in main.TRACES[tid].items() if k != "handover"}, sort_keys=True)
    assert before == after
    main.TRACES[tid]["handover"] = None


@pytest.mark.parametrize("by", [{"a": 1}, "", "x" * 81, 5])
def test_handover_rejects_bad_by(by):
    assert client.post("/api/tickets/SAMPLE-001/handover", json={"by": by}).status_code == 422


def test_handover_body_limit_and_missing_ticket():
    assert client.post("/api/tickets/SAMPLE-001/handover", json={"by": "x" * 5000}).status_code == 413
    assert client.post("/api/tickets/nope/handover", json={}).status_code == 404


def test_run_sample_cap_is_separate_from_baked_traces(monkeypatch):
    async def fake(thread):
        return {"thread_id": thread["thread_id"], "rules_fired": []}
    monkeypatch.setattr(main, "run_thread", fake)
    monkeypatch.setattr(main, "RUN_SAMPLE_CAP", 2)
    main._runs.update(day=None, n=0)
    codes = [client.post("/api/run-sample/D001").status_code for _ in range(3)]
    assert codes == [200, 200, 429]
    assert client.get("/api/tickets/SAMPLE-001").status_code == 200
    assert client.post("/api/run-sample/NOPE").status_code == 404
    main._runs.update(day=None, n=0)


def test_baked_traces_load_at_startup(tmp_path, monkeypatch):
    t = json.loads((main.FIXTURES / "sample_001.json").read_text(encoding="utf-8"))
    t["thread_id"] = "D777"
    (tmp_path / "baked").mkdir()
    (tmp_path / "baked" / "D777.json").write_text(json.dumps(t), encoding="utf-8")
    (tmp_path / "sample_001.json").write_text((main.FIXTURES / "sample_001.json").read_text(encoding="utf-8"))
    monkeypatch.setattr(main, "FIXTURES", tmp_path)
    main.TRACES.clear()
    main.load_fixtures()
    assert {"D777", "SAMPLE-001"} <= set(main.TRACES)
    main.TRACES.clear()
    monkeypatch.undo()
    main.load_fixtures()


def test_bake_script_validates(tmp_path):
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    import bake_traces
    good = json.loads((main.FIXTURES / "sample_001.json").read_text(encoding="utf-8"))
    run = tmp_path / "run" / "traces"
    run.mkdir(parents=True)
    (run / "SAMPLE-001.json").write_text(json.dumps(good), encoding="utf-8")
    assert bake_traces.bake(run.parent, tmp_path / "out") == 1
    good["ticket"]["intent"] = "nonsense"
    (run / "SAMPLE-001.json").write_text(json.dumps(good), encoding="utf-8")
    with pytest.raises(SystemExit, match="schema-valid"):
        bake_traces.bake(run.parent, tmp_path / "out2")

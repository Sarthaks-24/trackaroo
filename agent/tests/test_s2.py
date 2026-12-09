import asyncio
import json

import httpx
import pytest

from app import llm, pipeline, rules, tiers, tools
from conftest import mock_client, run

NOW = "2027-01-12T10:00:00+05:30"
REPLY = {"intent": "service_booking", "vehicle_idx": None, "vehicle_text": {"model": None, "reg": None},
         "issue_category": "periodic_service", "mood": "neutral", "slot_wanted": True, "slot_date": "2027-01-16",
         "slot_window": "morning", "deadline_date": None, "time_cue": "none",
         "lead": {"is_lead": False, "interest": "none", "msg_ids": [], "quotes": []}, "injection": False,
         "escalation_reason": "none"}


def thread(text="Saturday morning service chahiye", phone="+917232425978", tid="T-2"):
    return {"thread_id": tid, "dealership": "d", "now": NOW, "messages": [
        {"id": "m1", "channel": "whatsapp", "sender": "customer", "phone": phone, "ts": NOW,
         "type": "text", "text": text}]}


def ok(content, p=900, c=200, r=100):
    text = content if isinstance(content, str) else json.dumps(content)
    return httpx.Response(200, json={"choices": [{"message": {"content": text}}], "usage": {
        "prompt_tokens": p, "completion_tokens": c, "completion_tokens_details": {"reasoning_tokens": r}}})


def limit(retry_after, message="Rate limit reached on tokens per minute (TPM)"):
    return httpx.Response(429, headers={"retry-after": str(retry_after)}, json={"error": {"message": message}})


@pytest.fixture
def groq(monkeypatch, tmp_path):
    """Scripted Groq: each request pops the next response (or raises it). Requests are recorded."""
    monkeypatch.setenv("LLM_MODEL", "main-model")
    monkeypatch.setenv("LLM_FALLBACK_MODEL", "backup-model")
    monkeypatch.setenv("LLM_CACHE_DIR", str(tmp_path / "cache"))
    monkeypatch.delenv("LLM_DEV_CACHE", raising=False)
    monkeypatch.delenv("SIM_TIER1_CUTOFF", raising=False)
    script, seen, slept = [], [], []

    def handler(req):
        body = json.loads(req.content)
        seen.append(body)
        item = script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item(body) if callable(item) else item

    async def fake_sleep(s):
        slept.append(s)

    monkeypatch.setattr(llm, "_transport", httpx.MockTransport(handler))
    monkeypatch.setattr(llm, "_sleep", fake_sleep)
    return type("G", (), {"script": script, "seen": seen, "slept": slept})


def extract(t=None, remaining=75.0):
    return run(tiers.run(t or thread(), None, remaining))


# bucket

def test_bucket_paces_and_reconciles(monkeypatch):
    now = [0.0]
    slept = []

    async def fake_sleep(s):
        slept.append(s)
        now[0] += s

    monkeypatch.setattr(llm, "_clock", lambda: now[0])
    monkeypatch.setattr(llm, "_sleep", fake_sleep)
    b = llm.Bucket(8000)

    async def go():
        await b.take(8000)
        assert slept == []
        await b.take(1333)
        assert slept == [pytest.approx(10.0, abs=0.01)]
        b.settle(1333, 333)
        assert b.level == pytest.approx(1000, abs=1)
        await b.take(1000)
        assert len(slept) == 1
        b.settle(1000, 2500)
        assert b.level == pytest.approx(-1500, abs=1)
    run(go())


def test_bucket_refuses_wait_beyond_budget(monkeypatch):
    b = llm.Bucket(8000)

    async def go():
        await b.take(8000)
        with pytest.raises(llm.Unavailable):
            await b.take(4000, max_wait=5)
    run(go())


# parse and repair

def test_fenced_json_parses_without_repair(groq):
    groq.script.append(ok("```json\n" + json.dumps(REPLY) + "\n```"))
    reply, usage, tier = extract()
    assert tier == 1 and reply["intent"] == "service_booking"
    assert usage["llm_calls"] == 1 and len(groq.seen) == 1
    assert (usage["prompt_tokens"], usage["completion_tokens"], usage["reasoning_tokens"]) == (900, 200, 100)
    assert "reasoning_effort" not in groq.seen[0]


def test_gpt_oss_models_get_low_reasoning_effort(groq, monkeypatch):
    monkeypatch.setenv("LLM_MODEL", "openai/gpt-oss-120b")
    groq.script.append(ok(REPLY))
    extract()
    assert groq.seen[0]["reasoning_effort"] == "low" and groq.seen[0]["temperature"] == 0


def test_bad_json_gets_one_repair_and_is_counted(groq):
    groq.script += [ok("here you go: {oops", 900, 200), ok(REPLY, 950, 150)]
    reply, usage, tier = extract()
    assert tier == 1 and usage["llm_calls"] == 2
    assert (usage["prompt_tokens"], usage["completion_tokens"]) == (1850, 350)
    assert groq.seen[1]["messages"][-1]["role"] == "user" and len(groq.seen[1]["messages"]) == 3


def test_failed_repair_drops_to_tier_2_and_usage_sums_all_attempts(groq):
    groq.script += [ok("nope"), ok("still nope"), ok(REPLY, 400, 100)]
    reply, usage, tier = extract()
    assert tier == 2 and usage["llm_calls"] == 3 and usage["model"] == "backup-model"
    assert (usage["prompt_tokens"], usage["completion_tokens"]) == (900 + 900 + 400, 200 + 200 + 100)
    assert [b["model"] for b in groq.seen] == ["main-model", "main-model", "backup-model"]


# 429 and 5xx

def test_short_429_waits_and_retries_once(groq):
    groq.script += [limit(3), ok(REPLY)]
    reply, usage, tier = extract()
    assert tier == 1 and groq.slept == [3.0] and usage["llm_calls"] == 1
    assert not llm.is_exhausted("main-model")


def test_second_short_429_drops_to_tier_2_without_exhausting(groq):
    groq.script += [limit(2), limit(2), ok(REPLY)]
    _, usage, tier = extract()
    assert tier == 2 and not llm.is_exhausted("main-model")


def test_long_non_daily_429_cools_the_model_down_briefly(groq, monkeypatch):
    from datetime import datetime, timedelta, timezone
    t0 = datetime(2027, 1, 12, 10, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(llm, "_utcnow", lambda: t0)
    groq.script += [limit(120), ok(REPLY)]
    _, usage, tier = extract()
    assert tier == 2 and llm.is_exhausted("main-model") and groq.slept == []
    assert llm._exhausted["main-model"] == t0 + timedelta(seconds=120)
    groq.script += [ok(REPLY)]
    _, _, tier = extract()
    assert tier == 2 and [b["model"] for b in groq.seen][-1] == "backup-model" and len(groq.seen) == 3
    monkeypatch.setattr(llm, "_utcnow", lambda: t0 + timedelta(seconds=121))
    assert not llm.is_exhausted("main-model")


def test_unparsed_429_cooldown_is_capped_not_a_whole_day(groq, monkeypatch):
    from datetime import datetime, timedelta, timezone
    t0 = datetime(2027, 1, 12, 10, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(llm, "_utcnow", lambda: t0)
    groq.script += [limit(99999), ok(REPLY)]
    extract()
    assert llm._exhausted["main-model"] == t0 + timedelta(seconds=tiers.COOLDOWN_MAX_S)


def test_daily_cap_429_is_detected_from_the_message(groq):
    msg = "Rate limit reached for model on tokens per day (TPD): Limit 200000, Used 199900. Please try again in 3m2s."
    groq.script += [limit(2, msg), ok(REPLY)]
    _, _, tier = extract()
    assert tier == 2 and llm.is_exhausted("main-model")
    assert llm._exhausted["main-model"].hour == 0 and llm._exhausted["main-model"].minute == 0


def test_retry_after_read_from_message_when_header_missing(groq):
    r = httpx.Response(429, json={"error": {"message": "per minute. Please try again in 7.5s."}})
    groq.script += [r, ok(REPLY)]
    _, _, tier = extract()
    assert tier == 1 and groq.slept == [7.5]


def test_exhausted_state_expires_at_midnight_utc(groq, monkeypatch):
    from datetime import datetime, timezone
    monkeypatch.setattr(llm, "_utcnow", lambda: datetime(2027, 1, 12, 23, 59, tzinfo=timezone.utc))
    llm.mark_exhausted("m")
    assert llm.is_exhausted("m")
    monkeypatch.setattr(llm, "_utcnow", lambda: datetime(2027, 1, 13, 0, 0, 1, tzinfo=timezone.utc))
    assert not llm.is_exhausted("m")


def test_server_error_retries_once_then_next_tier(groq):
    groq.script += [httpx.Response(503, json={}), httpx.Response(500, json={}), ok(REPLY)]
    _, usage, tier = extract()
    assert tier == 2 and usage["llm_calls"] == 1 and len(groq.seen) == 3


def test_timeout_then_success(groq):
    groq.script += [httpx.ReadTimeout("slow"), ok(REPLY)]
    _, _, tier = extract()
    assert tier == 1


def test_both_models_down_gives_tier_3_rules(groq):
    groq.script += [httpx.Response(500, json={})] * 4
    reply, usage, tier = extract()
    assert tier == 3 and usage["llm_calls"] == 0 and reply["intent"] in rules.INTENTS


def test_under_40s_budget_skips_the_llm(groq):
    reply, usage, tier = extract(remaining=39.0)
    assert tier == 3 and groq.seen == [] and usage["llm_calls"] == 0


def test_bad_request_is_not_retried(groq):
    groq.script += [httpx.Response(401, json={"error": {"message": "bad key"}}), ok(REPLY)]
    _, _, tier = extract()
    assert tier == 2 and len(groq.seen) == 2


# dev cache and cap simulation

def test_dev_cache_hit_is_flagged_and_keeps_usage(groq, monkeypatch):
    monkeypatch.setenv("LLM_DEV_CACHE", "1")
    groq.script += [ok(REPLY, 880, 120)]
    _, first, _ = extract()
    _, second, tier = extract()
    assert len(groq.seen) == 1 and tier == 1
    assert not first["cached"] and second["cached"]
    assert (second["prompt_tokens"], second["completion_tokens"]) == (880, 120)


def test_dev_cache_off_by_default(groq):
    groq.script += [ok(REPLY), ok(REPLY)]
    extract()
    extract()
    assert len(groq.seen) == 2


def test_sim_cutoff_flips_tier_1_to_a_daily_cap(groq, monkeypatch):
    monkeypatch.setenv("SIM_TIER1_CUTOFF", "0.5")
    monkeypatch.setenv("SIM_TOTAL", "4")
    groq.script += [ok(REPLY)] * 4
    tiersseen = [extract()[2] for _ in range(4)]
    assert tiersseen == [1, 1, 2, 2]
    assert [b["model"] for b in groq.seen] == ["main-model", "main-model", "backup-model", "backup-model"]


# pipeline

def run_pipeline(mock, t):
    async def go():
        async with mock_client(mock) as c:
            return await pipeline.process_thread(t, c)
    return run(go())


def test_total_llm_outage_still_makes_one_valid_ticket(groq, mock):
    groq.script += [httpx.ConnectError("down")] * 4
    trace = run_pipeline(mock, thread("brake fail ho gaya, lawyer se baat karunga", tid="OUT-1"))
    assert trace["tier"] == 3 and trace["ticket"]["booking"]["ticket_id"]
    assert trace["ticket"]["escalation"]["reason"] == "legal_threat"
    again = run_pipeline(mock, thread("brake fail ho gaya, lawyer se baat karunga", tid="OUT-1"))
    assert again["ticket"]["booking"]["ticket_id"] == trace["ticket"]["booking"]["ticket_id"]
    assert [s["status"] for s in trace["steps"] if s["name"] == "llm"] == ["error", "error", "error", "error"]


def test_llm_reply_goes_through_post_rules_and_trace(groq, mock):
    reply = {**REPLY, "intent": "garbage", "escalation_reason": "angry", "mood": "furious",
             "lead": {"is_lead": True, "interest": "new_car", "msg_ids": ["m1"], "quotes": ["not in the text"]}}
    groq.script.append(ok(reply, 800, 150, 90))
    t = thread("Sunday ko service chahiye, new car bhi dekhni hai. I will go to the lawyer.", tid="LLM-1")
    trace = run_pipeline(mock, t)
    k = trace["ticket"]
    assert trace["tier"] == 1
    assert k["intent"] == "other" and k["mood"] == "neutral"
    assert k["escalation"] == {"escalate": True, "reason": "legal_threat"}
    assert k["sales_lead"]["evidence"] == [t["messages"][0]["text"]]
    assert k["usage"] == {"llm_calls": 1, "prompt_tokens": 800, "completion_tokens": 150}
    assert trace["llm"]["model"] == "main-model" and trace["llm"]["calls"] == 1
    step = next(s for s in trace["steps"] if s["name"] == "llm")
    assert step["status"] == "ok" and "reasoning 90" in step["detail"] and "tier 1" in step["detail"]


def test_llm_injection_flag_is_or_ed_with_patterns(groq, mock):
    groq.script.append(ok({**REPLY, "injection": True}))
    trace = run_pipeline(mock, thread("Service chahiye kal subah", tid="INJ-1"))
    assert trace["ticket"]["injection_detected"] is True


def test_lead_quote_that_is_a_substring_is_kept(groq, mock):
    q = "new car"
    reply = {**REPLY, "lead": {"is_lead": True, "interest": "new_car", "msg_ids": ["m1"], "quotes": [q]}}
    groq.script.append(ok(reply))
    trace = run_pipeline(mock, thread("service ke saath new car bhi dekhna hai"))
    assert trace["ticket"]["sales_lead"]["evidence"] == [q]


# small fixes

def test_escalation_span_covers_whole_words():
    t = thread("I don't feel safe driving it")
    spans = [s for s in rules.prescan(t)["spans"] if s[0] == "escalation"]
    assert spans[0][4] == "don't feel safe"
    assert t["messages"][0]["text"][spans[0][2]:spans[0][3]] == "don't feel safe"


def test_slot_availability_step_lists_free_slots(mock):
    async def go():
        async with mock_client(mock) as c:
            steps = tools.Steps()
            import time
            await tools.slot_availability(c, steps, time.monotonic() + 30, "2027-01-16")
            return steps.items[-1]
    step = run(go())
    free = step["detail"]["free"]
    assert step["detail"]["date"] == "2027-01-16" and step["detail"]["attempt"] == "1"
    assert all(set(f) == {"date", "window"} for f in free) and free


# review fixes

@pytest.mark.parametrize("resp", [
    httpx.Response(200, json={"choices": []}), httpx.Response(200, json=[1, 2]),
    httpx.Response(200, json={"choices": [{}]}), httpx.Response(200, json={"choices": [{"message": None}]}),
    httpx.Response(200, json={"choices": "x"}), httpx.Response(200, json={"usage": 5}),
])
def test_malformed_200_falls_to_tier_2(groq, resp):
    groq.script += [resp, resp, ok(REPLY)]
    _, _, tier = extract()
    assert tier == 2


def test_bucket_queue_time_counts_against_max_wait(monkeypatch):
    now = [0.0]

    async def fake_sleep(s):
        await asyncio.sleep(0)
        now[0] += s

    monkeypatch.setattr(llm, "_clock", lambda: now[0])
    monkeypatch.setattr(llm, "_sleep", fake_sleep)
    b = llm.Bucket(8000)

    async def go():
        await b.take(8000)
        first = asyncio.ensure_future(b.take(4000))
        await asyncio.sleep(0)
        with pytest.raises(llm.Unavailable):
            await b.take(4000, max_wait=40)
        await first
    run(go())


def test_llm_call_keeps_room_for_its_timeout(groq, monkeypatch):
    waits = []
    real = llm.Bucket.take

    async def spy(self, n, max_wait=None):
        waits.append(max_wait)
        return await real(self, n, max_wait)

    monkeypatch.setattr(llm.Bucket, "take", spy)
    groq.script += [ok(REPLY)]
    extract(remaining=60.0)
    assert waits == [pytest.approx(35.0, abs=0.5)]


def test_create_ticket_still_gets_its_window_after_analysis_overran(mock):
    async def go():
        async with mock_client(mock) as c:
            steps = tools.Steps()
            steps.t0 -= 500
            t = pipeline.fallback_ticket("OVER-1")
            await pipeline._create(c, steps, "OVER-1", t, [])
            return t
    assert run(go())["booking"]["ticket_id"]


def test_availability_has_its_own_deadline_after_a_slow_llm(groq, mock, monkeypatch):
    made = []

    class S(tools.Steps):
        def __init__(self):
            super().__init__()
            made.append(self)

    async def slow(thread, customer, remaining_s):
        made[0].t0 -= remaining_s
        return {**REPLY, "slot_date": "2027-01-14"}, {**pipeline.NO_USAGE, "attempts": []}, 1

    monkeypatch.setattr(tools, "Steps", S)
    monkeypatch.setattr(pipeline, "extract", slow)
    trace = run_pipeline(mock, thread("Saturday morning service chahiye", tid="AV-1"))
    assert trace["ticket"]["booking"]["status"] == "booked"


def test_usage_survives_a_failure_after_the_llm_calls(groq, mock, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("boom")

    monkeypatch.setattr(rules, "select_vehicle", boom)
    groq.script.append(ok(REPLY, 700, 120))
    trace = run_pipeline(mock, thread(tid="USE-1"))
    assert any(f.startswith("internal_error") for f in trace["rules_fired"])
    assert trace["ticket"]["usage"] == {"llm_calls": 1, "prompt_tokens": 700, "completion_tokens": 120}
    assert trace["llm"]["calls"] == 1
    assert any(s["name"] == "llm" for s in trace["steps"])


def test_json_validate_failed_counts_as_a_billed_call(groq):
    bad = httpx.Response(400, json={"error": {"code": "json_validate_failed", "message": "x",
                                              "failed_generation": "{oops"}})
    groq.script += [bad, ok(REPLY, 500, 50)]
    _, usage, tier = extract()
    assert tier == 1 and usage["llm_calls"] == 2 and usage["prompt_tokens"] == 500


def test_json_validate_failed_keeps_reported_usage(groq):
    bad = httpx.Response(400, json={"error": {"code": "json_validate_failed", "message": "x", "failed_generation": ""},
                                    "usage": {"prompt_tokens": 400, "completion_tokens": 30}})
    groq.script += [bad, bad]
    _, usage, tier = extract()
    assert tier == 3 and usage["prompt_tokens"] == 800 and usage["llm_calls"] == 2

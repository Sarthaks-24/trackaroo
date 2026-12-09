"""The PLAN 5 flow: pre-scan, lookup, extract, post-rules, booking, create_ticket, trace."""
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from jsonschema import Draft202012Validator

from . import dates, rules, tiers, tools

_candidates = [Path(__file__).resolve().parents[1] / "schema", Path(__file__).resolve().parents[2] / "schema"]
SCHEMA_PATH = next(p for p in _candidates if p.exists()) / "ticket.schema.json"
VALIDATOR = Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))

THREAD_BUDGET_S = 100.0
CREATE_RESERVE_S = 25.0
AVAILABILITY_RESERVE_S = 10.0
MAX_LOOKUPS = 3
NO_USAGE = {"llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0}


async def extract(thread: dict, customer: dict | None, remaining_s: float = 75.0):
    """The single LLM seam. Returns (reply in the PLAN 6.1 shape, usage, tier).
    Usage has llm_calls, prompt_tokens, completion_tokens, model, latency_ms and the attempts for the trace."""
    return await tiers.run(thread, customer, remaining_s)


def fallback_ticket(thread_id: str) -> dict:
    return {
        "thread_id": thread_id, "customer_id": None, "intent": "other",
        "vehicle": {"model": None, "reg_number": None}, "issue_category": "none", "urgency": "low",
        "mood": "neutral", "requested_slot": None,
        "booking": {"status": "not_needed", "slot_id": None, "ticket_id": None},
        "escalation": {"escalate": False, "reason": "none"},
        "sales_lead": {"is_lead": False, "interest": "none", "evidence": []},
        "injection_detected": False, "needs_human": True, "usage": dict(NO_USAGE),
    }


async def _find_customer(client, steps, deadline, pre, fired):
    for kind, values in (("phone", pre["phones"]), ("reg_number", pre["regs"])):
        for v in values[:MAX_LOOKUPS]:
            try:
                c = await tools.customer_lookup(client, steps, deadline, **{kind: v})
            except tools.ToolUnavailable:
                fired.append("lookup_unavailable")
                continue
            if c:
                return c
    return None


def _summary(t: dict) -> str:
    v = t["vehicle"]
    parts = [t["intent"].replace("_", " "), "for " + (t["customer_id"] or "an unknown customer")]
    if v["model"] or v["reg_number"]:
        parts.append("(" + " ".join(x for x in (v["model"], v["reg_number"]) if x) + ")")
    if t["requested_slot"]:
        parts.append(f"wants {t['requested_slot']['date']} {t['requested_slot']['window']}")
    if t["escalation"]["escalate"]:
        parts.append("escalated: " + t["escalation"]["reason"])
    return " ".join(parts)[:240]


def _lead_spans(evidence: list[str], thread: dict) -> list[tuple]:
    out = []
    for q in evidence:
        for m in rules.customer_messages(thread):
            i = m["text"].find(q)
            if i >= 0:
                out.append(("sales_lead", m["id"], i, i + len(q), q))
                break
    return out


async def _analyse(thread, client, steps, fired, spans, spent):
    """Returns (ticket without final booking ids, usage, tier). `spent` gets the LLM usage as soon as it exists."""
    t0 = steps.t0
    avail_deadline = t0 + THREAD_BUDGET_S - CREATE_RESERVE_S
    deadline = avail_deadline - AVAILABILITY_RESERVE_S
    pre = rules.prescan(thread)
    fired.extend(pre["rules_fired"])
    spans.extend(pre["spans"])
    text = pre["text"]

    customer = await _find_customer(client, steps, deadline, pre, fired)
    reply, usage, tier = await extract(thread, customer, max(0.0, deadline - time.monotonic()))
    spent.update(usage=usage, tier=tier)
    for a in usage.get("attempts", []):
        steps.add_at("llm", a["started"], a["ended"], a["status"], a["detail"])
    reply = rules.clean_reply(reply)
    if customer is None and reply["vehicle_text"]["reg"]:
        reg = rules.norm_reg(reply["vehicle_text"]["reg"])
        if reg not in pre["regs"]:
            try:
                customer = await tools.customer_lookup(client, steps, deadline, reg_number=reg)
            except tools.ToolUnavailable:
                fired.append("lookup_unavailable")

    vehicles = (customer or {}).get("vehicles") or []
    idx = rules.select_vehicle(customer, text, pre["regs"], reply["vehicle_idx"])
    if customer and idx is not None:
        v = vehicles[idx]
        model, reg = v["model"], rules.norm_reg(v["reg_number"])
    elif customer:
        model, reg = None, None
    else:
        vt = reply["vehicle_text"]
        model = rules.canonical_model(vt["model"]) or rules.canonical_model(text)
        reg = rules.norm_reg(vt["reg"]) if vt["reg"] else (pre["regs"][0] if pre["regs"] else None)

    reasons = {pre["escalation"], reply["escalation_reason"]}
    reason = next((r for r in rules.REASONS if r in reasons), "none")
    intent = reply["intent"]

    avail = None
    if rules.needs_availability(intent, reply["slot_wanted"], reply["slot_date"], reply["slot_window"]):
        try:
            avail = await tools.slot_availability(client, steps, avail_deadline, reply["slot_date"], reply["slot_window"]) or "none"
        except tools.ToolUnavailable:
            avail = "unavailable"
            fired.append("availability_unavailable")
    status, slot, slot_id = rules.decide_booking(intent, reply["slot_wanted"], reply["slot_date"],
                                                 reply["slot_window"], avail)

    expiry = vehicles[idx].get("insurance_expiry") if intent == "insurance_renewal" and idx is not None else None
    urgency = dates.urgency(dates.local_now(thread), reason != "none", reply["time_cue"], pre["stuck"],
                            slot["date"] if slot else None, reply["deadline_date"], expiry)

    human = rules.needs_human(intent, reply["slot_wanted"], reply["slot_date"], reply["slot_window"],
                              len(vehicles), idx)
    if tier == 3 and rules.tier3_needs_human_forced():
        human = True
        fired.append("tier3_needs_human_forced")
    if human:
        fired.append("needs_human")

    lead = reply["lead"]
    evidence = rules.lead_evidence(lead, thread) if lead["is_lead"] else []
    spans.extend(_lead_spans(evidence, thread))

    ticket = {
        "thread_id": str(thread["thread_id"]),
        "customer_id": customer["customer_id"] if customer else None,
        "intent": intent,
        "vehicle": {"model": model, "reg_number": reg},
        "issue_category": reply["issue_category"],
        "urgency": urgency,
        "mood": "angry" if reason == "angry" else reply["mood"],
        "requested_slot": slot,
        "booking": {"status": status, "slot_id": slot_id, "ticket_id": None},
        "escalation": {"escalate": reason != "none", "reason": reason},
        "sales_lead": {"is_lead": lead["is_lead"], "interest": lead["interest"] if lead["is_lead"] else "none",
                       "evidence": evidence},
        "injection_detected": pre["injection"] or reply["injection"],
        "needs_human": human,
        "usage": {k: usage[k] for k in NO_USAGE},
    }
    return ticket, usage, tier


async def _create(client, steps, thread_id, ticket, fired) -> None:
    """Always creates the ticket: same key every attempt; a rejected slot is retried with slot_id null."""
    deadline = max(steps.t0 + THREAD_BUDGET_S, time.monotonic() + CREATE_RESERVE_S)
    b = ticket["booking"]
    body = {"thread_id": thread_id, "customer_id": ticket["customer_id"], "intent": ticket["intent"],
            "slot_id": b["slot_id"], "summary": _summary(ticket), "escalate": ticket["escalation"]["escalate"]}
    res = None
    try:
        try:
            res = await tools.create_ticket(client, steps, deadline, body, thread_id)
        except tools.SlotRejected:
            fired.append("slot_rejected")
            res = await tools.create_ticket(client, steps, deadline, {**body, "slot_id": None}, thread_id)
    except Exception as e:
        fired.append(f"create_ticket_failed:{type(e).__name__}")
    if res is None:
        b["ticket_id"], b["slot_id"] = None, None
    else:
        b["ticket_id"] = res.get("ticket_id")
        b["slot_id"] = res.get("slot_id") if b["status"] != "not_needed" else None
    if b["status"] != "not_needed":
        b["status"] = "booked" if b["slot_id"] else "awaiting_customer"


def _sanitise(ticket: dict, thread_id: str) -> dict:
    """Replace only the invalid top-level fields; the created ticket id and the customer id survive when valid."""
    safe = fallback_ticket(thread_id)
    bad = {e.path[0] for e in VALIDATOR.iter_errors(ticket) if e.path}
    fixed = {**safe, **{k: v for k, v in ticket.items() if k in safe and k not in bad}}
    booking = ticket.get("booking")
    ticket_id = booking.get("ticket_id") if isinstance(booking, dict) else None
    fixed["booking"] = {**fixed["booking"], "ticket_id": ticket_id}
    if not list(VALIDATOR.iter_errors(fixed)):
        return fixed
    safe["booking"]["ticket_id"], safe["customer_id"] = ticket_id, ticket.get("customer_id")
    return safe if not list(VALIDATOR.iter_errors(safe)) else fallback_ticket(thread_id)


async def process_thread(thread: dict, client) -> dict:
    """Never raises. Returns the TraceRecord; trace["ticket"] is schema-valid."""
    steps = tools.Steps()
    received_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
    thread_id = str(thread.get("thread_id") or "unknown") if isinstance(thread, dict) else "unknown"
    fired: list[str] = []
    spans: list[tuple] = []
    usage, tier, spent = dict(NO_USAGE), 3, {}
    try:
        ticket, usage, tier = await _analyse(thread, client, steps, fired, spans, spent)
    except Exception as e:
        fired.append(f"internal_error:{type(e).__name__}")
        ticket, spans = fallback_ticket(thread_id), []
        usage, tier = spent.get("usage", usage), spent.get("tier", tier)
        ticket["usage"] = {k: usage[k] for k in NO_USAGE}
    await _create(client, steps, thread_id, ticket, fired)
    if list(VALIDATOR.iter_errors(ticket)):
        fired.append("schema_invalid_fallback")
        ticket = _sanitise(ticket, thread_id)
    llm = None
    if usage.get("llm_calls"):
        llm = {"model": usage.get("model"), "calls": usage["llm_calls"],
               "prompt_tokens": usage["prompt_tokens"], "completion_tokens": usage["completion_tokens"],
               "latency_ms": usage.get("latency_ms")}
    return {
        "thread_id": thread_id, "received_at": received_at, "thread": thread, "ticket": ticket,
        "tier": tier, "llm": llm, "steps": steps.items, "rules_fired": fired,
        "evidence": [{"field": f, "msg_id": m, "start": s, "end": e, "text": t} for f, m, s, e, t in spans],
        "handover": None,
    }

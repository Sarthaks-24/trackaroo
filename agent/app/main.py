import json
from pathlib import Path

from fastapi import FastAPI
from jsonschema import Draft202012Validator

from . import settings

SETTINGS = settings.load()

_candidates = [Path(__file__).resolve().parents[1] / "schema", Path(__file__).resolve().parents[2] / "schema"]
SCHEMA_PATH = next(p for p in _candidates if p.exists()) / "ticket.schema.json"
VALIDATOR = Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))

app = FastAPI(title="Trackaroo service desk agent")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/process")
def process(thread: dict):
    ticket = {
        "thread_id": thread.get("thread_id", ""),
        "customer_id": None,
        "intent": "other",
        "vehicle": {"model": None, "reg_number": None},
        "issue_category": "none",
        "urgency": "low",
        "mood": "neutral",
        "requested_slot": None,
        "booking": {"status": "not_needed", "slot_id": None, "ticket_id": None},
        "escalation": {"escalate": False, "reason": "none"},
        "sales_lead": {"is_lead": False, "interest": "none", "evidence": []},
        "injection_detected": False,
        "needs_human": True,
        "usage": {"llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0},
    }
    VALIDATOR.validate(ticket)
    return ticket

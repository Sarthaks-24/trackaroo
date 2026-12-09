import json
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx

PROMPT = Path(__file__).parent / "prompts" / "extract.md"
CALENDAR_END = date(2027, 2, 6)
GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"


def _calendar(now: datetime) -> str:
    months: dict[str, list[str]] = {}
    d = now.date()
    while d <= CALENDAR_END:
        months.setdefault(f"{d:%Y-%m}", []).append(f"{d:%d%a}" + ("*" if d.weekday() == 6 else ""))
        d += timedelta(days=1)
    return " | ".join(f"{m}: {' '.join(days)}" for m, days in months.items())


def _customer(c: dict | None) -> str:
    if not c:
        return "none"
    lines = [c["customer_id"]]
    if "pending_payment_inr" in c:
        lines.append(f"pending payment INR {c['pending_payment_inr']}")
    for i, v in enumerate(c.get("vehicles", [])):
        parts = [str(i), v["model"], v["reg_number"]]
        if "open_job" in v:
            parts.append(f"open_job {v['open_job']['status']}")
        if "insurance_expiry" in v:
            parts.append(f"insurance expires {v['insurance_expiry']}")
        lines.append("vehicle " + " ".join(parts))
    return "; ".join(lines)


def _thread(messages: list) -> str:
    lines = []
    for m in messages:
        ts = datetime.fromisoformat(m["ts"]).strftime("%Y-%m-%d %H:%M")
        kind = "" if m["type"] == "text" else f" {m['type']}"
        lines.append(f"[{m['id']} {m['sender']} {m['channel']}{kind} {ts}] {m['text']}")
    return "\n".join(lines)


def render_prompt(thread: dict, customer: dict | None) -> str:
    now = datetime.fromisoformat(thread["now"])
    values = {
        "NOW": f"{thread['now']} ({now:%A})",
        "CALENDAR": _calendar(now),
        "CUSTOMER": _customer(customer),
        "THREAD": _thread(thread["messages"]),
    }
    text = PROMPT.read_text(encoding="utf-8")
    for k, v in values.items():
        text = text.replace("{{" + k + "}}", v)
    return text


def call_llm(prompt: str, model: str, timeout: float = 30.0) -> dict:
    body = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0,
        "response_format": {"type": "json_object"},
    }
    if "gpt-oss" in model:
        body["reasoning_effort"] = "low"
    t0 = time.monotonic()
    r = httpx.post(GROQ_URL, json=body, timeout=timeout,
                   headers={"Authorization": "Bearer " + os.environ["LLM_API_KEY"]})
    latency_ms = int((time.monotonic() - t0) * 1000)
    r.raise_for_status()
    data = r.json()
    usage = data.get("usage", {})
    content = data["choices"][0]["message"].get("content") or ""
    try:
        parsed = json.loads(content)
    except ValueError:
        parsed = None
    return {
        "parsed": parsed,
        "raw": content,
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
        "reasoning_tokens": (usage.get("completion_tokens_details") or {}).get("reasoning_tokens", 0),
        "latency_ms": latency_ms,
    }

import asyncio
import hashlib
import json
import os
import re
import time
from datetime import date, datetime, timedelta, timezone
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


BUCKET_PER_MIN = 8000
_clock = time.monotonic
_transport: httpx.AsyncBaseTransport | None = None  # tests inject a MockTransport


async def _sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)


class LLMError(Exception):
    """Base for every failure of one LLM call."""


class Unavailable(LLMError):
    """5xx, timeout, connection error, or a token-bucket wait that would not fit the budget. Worth one retry."""


class Rejected(LLMError):
    """A 4xx other than 429. Retrying the same request will not help."""


class RateLimited(LLMError):
    def __init__(self, retry_after: float, daily: bool, message: str = ""):
        super().__init__(f"429 retry_after={retry_after:g}s daily={daily}: {message[:160]}")
        self.status, self.retry_after, self.daily = 429, retry_after, daily


class Bucket:
    """Token bucket shared by all concurrent requests for one model (Groq limits are per model)."""

    def __init__(self, capacity: float = BUCKET_PER_MIN):
        self.capacity, self.rate = float(capacity), capacity / 60.0
        self.level, self.at = float(capacity), _clock()
        self._lock, self._loop = None, None

    def _refill(self) -> None:
        now = _clock()
        self.level = min(self.capacity, self.level + (now - self.at) * self.rate)
        self.at = now

    async def take(self, n: float, max_wait: float | None = None) -> None:
        loop = asyncio.get_running_loop()
        if self._loop is not loop:
            self._lock, self._loop = asyncio.Lock(), loop
        n = min(n, self.capacity)
        queued_at = _clock()
        async with self._lock:
            if max_wait is not None:
                max_wait -= _clock() - queued_at
            self._refill()
            wait = max(0.0, (n - self.level) / self.rate)
            if max_wait is not None and wait > max_wait:
                raise Unavailable(f"token bucket would wait {wait:.0f}s")
            if wait:
                await _sleep(wait)
                self._refill()
            self.level -= n

    def settle(self, estimate: float, actual: float) -> None:
        self._refill()
        self.level = min(self.capacity, self.level + estimate - actual)


_buckets: dict[str, Bucket] = {}
_exhausted: dict[str, datetime] = {}


def bucket(model: str) -> Bucket:
    return _buckets.setdefault(model, Bucket())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def mark_exhausted(model: str, seconds: float | None = None) -> None:
    """Skip this model for `seconds`, or until 00:00 UTC (the daily Groq cap reset) when none is given."""
    if seconds is not None:
        _exhausted[model] = _utcnow() + timedelta(seconds=seconds)
    else:
        _exhausted[model] = (_utcnow() + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)


def is_exhausted(model: str) -> bool:
    return model in _exhausted and _utcnow() < _exhausted[model]


def reset_state() -> None:
    _buckets.clear()
    _exhausted.clear()


def reasoning_effort(model: str) -> str | None:
    return "low" if "gpt-oss" in model else None


def estimate_tokens(messages: list[dict]) -> float:
    return sum(len(m["content"]) for m in messages) / 3.5 + 500


def parse_json(text: str) -> dict | None:
    """The first JSON object in text, tolerating a code fence. None if it is not an object."""
    t = (text or "").strip()
    fence = re.match(r"^```(?:json)?\s*(.*?)\s*```$", t, re.S | re.I)
    try:
        v = json.loads(fence.group(1) if fence else t)
    except ValueError:
        return None
    return v if isinstance(v, dict) else None


def _retry_after(r: httpx.Response, message: str) -> float:
    try:
        return float(r.headers["retry-after"])
    except (KeyError, ValueError):
        pass
    m = re.search(r"try again in (?:(\d+)m)?(?:(\d+(?:\.\d+)?)s)?(?:(\d+(?:\.\d+)?)ms)?", message)
    if m and any(m.groups()):
        return int(m.group(1) or 0) * 60 + float(m.group(2) or 0) + float(m.group(3) or 0) / 1000
    return 60.0


def _tokens(v) -> int:
    return v if type(v) is int and v >= 0 else 0


def _result(parsed: dict | None, raw: str, usage: dict, latency_ms: int) -> dict:
    details = usage.get("completion_tokens_details")
    return {
        "parsed": parsed, "raw": raw, "billed": True,
        "prompt_tokens": _tokens(usage.get("prompt_tokens")),
        "completion_tokens": _tokens(usage.get("completion_tokens")),
        "reasoning_tokens": _tokens(details.get("reasoning_tokens")) if isinstance(details, dict) else 0,
        "latency_ms": latency_ms, "cached": False,
    }


def _cache_path(model: str, prompt: str) -> Path:
    key = hashlib.sha256(f"{model}|{reasoning_effort(model)}|{prompt}".encode()).hexdigest()
    return Path(os.getenv("LLM_CACHE_DIR", ".llm-cache")) / f"{key}.json"


async def call_llm(prompt: str, model: str, timeout: float = 30.0, messages: list[dict] | None = None,
                   max_wait: float | None = None) -> dict:
    """One chat completion. Raises RateLimited, Unavailable or Rejected.
    Usage numbers are exactly what the API reports (completion includes reasoning)."""
    cache = None
    if messages is None:
        messages = [{"role": "user", "content": prompt}]
        if os.getenv("LLM_DEV_CACHE") == "1":
            cache = _cache_path(model, prompt)
            if cache.exists():
                return {**json.loads(cache.read_text(encoding="utf-8")), "cached": True}
    body = {"model": model, "messages": messages, "temperature": 0, "response_format": {"type": "json_object"}}
    if reasoning_effort(model):
        body["reasoning_effort"] = reasoning_effort(model)
    est = estimate_tokens(messages)
    b = bucket(model)
    await b.take(est, max_wait)
    t0 = _clock()
    try:
        async with httpx.AsyncClient(transport=_transport, timeout=timeout) as c:
            r = await c.post(GROQ_URL, json=body, headers={"Authorization": "Bearer " + os.environ["LLM_API_KEY"]})
    except httpx.TimeoutException:
        raise Unavailable("timeout") from None
    except httpx.TransportError as e:
        raise Unavailable(type(e).__name__) from None
    latency_ms = int((_clock() - t0) * 1000)
    try:
        data = r.json()
    except ValueError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    usage = data.get("usage") if isinstance(data.get("usage"), dict) else {}
    err = data.get("error") if isinstance(data.get("error"), dict) else {}
    message = str(err.get("message", ""))
    if r.status_code == 429:
        raise RateLimited(_retry_after(r, message), bool(re.search(r"per day|\b(TPD|RPD)\b", message, re.I)), message)
    if r.status_code >= 500:
        raise Unavailable(f"http {r.status_code}")
    if r.status_code == 400 and err.get("code") == "json_validate_failed":
        raw = str(err.get("failed_generation") or "")
        out = _result(parse_json(raw), raw, usage, latency_ms)
        b.settle(est, out["prompt_tokens"] + out["completion_tokens"])
        return out
    if r.status_code >= 400:
        raise Rejected(f"http {r.status_code}: {message[:160]}")
    try:
        content = data["choices"][0]["message"].get("content") or ""
    except (KeyError, IndexError, TypeError, AttributeError):
        raise Unavailable("malformed reply") from None
    out = _result(parse_json(content), content, usage, latency_ms)
    b.settle(est, out["prompt_tokens"] + out["completion_tokens"])
    if cache and out["parsed"] is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    return out

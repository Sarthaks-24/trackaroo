"""Async client for the mock tool server with retries and step recording (PLAN 6.3)."""
import asyncio
import random
import time

import httpx

TIMEOUT_S = 6.0
READ_ATTEMPTS = 4
CREATE_ATTEMPTS = 8
BACKOFF_S = (0.5, 1.0, 2.0)
JITTER_S = 0.3


class ToolUnavailable(Exception):
    """The tool kept failing (503, timeout, connection error) until attempts or the deadline ran out."""


class SlotRejected(Exception):
    """create_ticket refused the slot (409 full, or 404 unknown); retry with slot_id null."""


class Steps:
    """Collects trace steps with times relative to the start of the thread."""

    def __init__(self):
        self.t0 = time.monotonic()
        self.items: list[dict] = []

    def add(self, name: str, started: float, status: str, detail: str = "") -> None:
        self.add_at(name, started, time.monotonic(), status, detail)

    def add_at(self, name: str, started: float, ended: float, status: str, detail: str = "") -> None:
        self.items.append({"name": name, "started_ms": int((started - self.t0) * 1000),
                           "duration_ms": int((ended - started) * 1000), "status": status, "detail": detail})


async def _sleep(seconds: float) -> None:
    await asyncio.sleep(seconds)


def _wait(attempt: int) -> float:
    """0.5, 1, 2 s, then 2 s, plus jitter."""
    return BACKOFF_S[min(attempt, len(BACKOFF_S) - 1)] + random.uniform(0, JITTER_S)


async def _call(client: httpx.AsyncClient, steps: Steps, name: str, method: str, path: str,
                attempts: int, deadline: float, tag: str = "", **kw) -> httpx.Response:
    """Retry on 503, timeouts and connection errors. Any other response is returned to the caller."""
    last = "no attempt"
    for i in range(attempts):
        left = deadline - time.monotonic()
        if left <= 0:
            break
        started = time.monotonic()
        try:
            r = await client.request(method, path, timeout=min(TIMEOUT_S, left), **kw)
            if r.status_code != 503:
                steps.add(name, started, "ok" if r.status_code < 400 else str(r.status_code),
                          f"attempt {i + 1} {tag}".strip())
                return r
            last = "503"
            steps.add(name, started, "503", f"attempt {i + 1} {tag}".strip())
        except httpx.TimeoutException:
            last = "timeout"
            steps.add(name, started, "timeout", f"attempt {i + 1} {tag}".strip())
        except httpx.TransportError as e:
            last = type(e).__name__
            steps.add(name, started, "error", f"attempt {i + 1} {tag}: {last}".strip())
        if i < attempts - 1:
            await _sleep(_wait(i))
    raise ToolUnavailable(f"{name}: {last}")


async def customer_lookup(client, steps: Steps, deadline: float, *, phone: str | None = None,
                          reg_number: str | None = None) -> dict | None:
    """The customer dict, or None on 404."""
    params = {"phone": phone} if phone else {"reg_number": reg_number}
    r = await _call(client, steps, "customer_lookup", "GET", "/customer_lookup",
                    READ_ATTEMPTS, deadline, tag="by phone" if phone else "by reg", params=params)
    return r.json() if r.status_code == 200 else None


async def slot_availability(client, steps: Steps, deadline: float, date: str,
                            window: str | None = None) -> dict | None:
    """The slot view for date+window, or None on 404 (Sunday or out of range)."""
    params = {"date": date, **({"window": window} if window else {})}
    r = await _call(client, steps, "slot_availability", "GET", "/slot_availability",
                    READ_ATTEMPTS, deadline, tag=f"{date} {window or ''}", params=params)
    if r.status_code != 200:
        return None
    view = r.json()
    free = [{"date": v["date"], "window": v["window"]} for v in (view if isinstance(view, list) else [view])
            if v.get("available")]
    last = steps.items[-1]
    last["detail"] = {"attempt": last["detail"].split()[1], "date": date, "window": window, "free": free}
    return view


async def create_ticket(client, steps: Steps, deadline: float, body: dict, key: str) -> dict:
    """The created (or replayed) ticket. The same Idempotency-Key goes on every attempt."""
    r = await _call(client, steps, "create_ticket", "POST", "/create_ticket", CREATE_ATTEMPTS,
                    deadline, json=body, headers={"Idempotency-Key": key})
    if r.status_code in (404, 409):
        raise SlotRejected(r.json().get("error", str(r.status_code)))
    r.raise_for_status()
    return r.json()

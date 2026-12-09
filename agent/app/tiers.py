"""The LLM seam behind pipeline.extract: tier 1 model, tier 2 model, then rules (PLAN 5, 6.3)."""
import os
import time

from . import llm, rules

MIN_LLM_BUDGET_S = 40.0
CALL_TIMEOUT_S = 25.0
MIN_CALL_S = 5.0
RETRY_AFTER_MAX_S = 10.0
COOLDOWN_MAX_S = 180.0
SERVER_RETRY_PAUSE_S = 1.0
REPAIR = "That was not a valid JSON object. Reply again with only the JSON object, no other text."

_sim_calls = 0


def reset_sim() -> None:
    global _sim_calls
    _sim_calls = 0


def _sim_cap_hit() -> bool:
    """SIM_TIER1_CUTOFF=0.65 makes tier 1 hit a daily cap after 65% of SIM_TOTAL calls (PLAN 9)."""
    global _sim_calls
    cut = os.getenv("SIM_TIER1_CUTOFF")
    if not cut:
        return False
    _sim_calls += 1
    return _sim_calls > float(cut) * int(os.getenv("SIM_TOTAL", "200"))


class _Run:
    def __init__(self, remaining_s: float):
        self.end = time.monotonic() + remaining_s
        self.usage = {"llm_calls": 0, "prompt_tokens": 0, "completion_tokens": 0, "reasoning_tokens": 0,
                      "latency_ms": 0, "model": None, "cached": False, "attempts": []}

    def log(self, started: float, status: str, detail: str) -> None:
        self.usage["attempts"].append({"started": started, "ended": time.monotonic(), "status": status,
                                       "detail": detail})

    def bill(self, model: str, tier: int, res: dict, started: float, what: str) -> None:
        u = self.usage
        if res["billed"]:
            u["llm_calls"] += 1
            u["model"] = model
        for k in ("prompt_tokens", "completion_tokens", "reasoning_tokens", "latency_ms"):
            u[k] += res[k]
        u["cached"] = u["cached"] or res["cached"]
        status = "ok" if res["parsed"] is not None else "bad_json"
        self.log(started, status, f"tier {tier} {model} {what}: prompt {res['prompt_tokens']}, completion "
                 f"{res['completion_tokens']} (reasoning {res['reasoning_tokens']})"
                 + (", dev cache hit" if res["cached"] else ""))

    async def ask(self, model: str, tier: int, what: str, prompt=None, messages=None) -> dict:
        """One call with the 429 and 5xx retry rules. Raises the last LLMError when the tier is done."""
        retried = False
        while True:
            left = self.end - time.monotonic()
            started = time.monotonic()
            try:
                if left < MIN_CALL_S:
                    raise llm.Unavailable("no thread budget left")
                if tier == 1 and what == "extract" and not retried and _sim_cap_hit():
                    raise llm.RateLimited(3600, True, "simulated daily cap")
                call_s = min(CALL_TIMEOUT_S, left)
                res = await llm.call_llm(prompt, model, call_s, messages, left - call_s)
            except llm.RateLimited as e:
                self.log(started, "429", f"tier {tier} {model} {what}: retry-after {e.retry_after:g}s"
                         + (", daily cap" if e.daily else ""))
                if e.daily:
                    llm.mark_exhausted(model)
                    raise
                if e.retry_after > RETRY_AFTER_MAX_S:
                    llm.mark_exhausted(model, min(e.retry_after, COOLDOWN_MAX_S))
                    raise
                pause = e.retry_after
            except llm.Unavailable as e:
                self.log(started, "error", f"tier {tier} {model} {what}: {e}")
                pause = SERVER_RETRY_PAUSE_S
            except llm.LLMError as e:
                self.log(started, "error", f"tier {tier} {model} {what}: {e}")
                raise
            else:
                self.bill(model, tier, res, started, what)
                return res
            if retried or self.end - time.monotonic() < pause + MIN_CALL_S:
                raise llm.Unavailable("retry not possible")
            retried = True
            await llm._sleep(pause)

    async def try_model(self, model: str, tier: int, prompt: str) -> dict | None:
        try:
            res = await self.ask(model, tier, "extract", prompt=prompt)
            if res["parsed"] is None and res["raw"]:
                messages = [{"role": "user", "content": prompt}, {"role": "assistant", "content": res["raw"]},
                            {"role": "user", "content": REPAIR}]
                res = await self.ask(model, tier, "repair", messages=messages)
            return res["parsed"]
        except llm.LLMError:
            return None


async def run(thread: dict, customer: dict | None, remaining_s: float):
    """(reply, usage, tier). usage sums every billed attempt across tiers."""
    r = _Run(remaining_s)
    if os.getenv("LLM_PROVIDER") == "groq" and remaining_s >= MIN_LLM_BUDGET_S:
        prompt = llm.render_prompt(thread, customer)
        for tier, model in ((1, os.environ["LLM_MODEL"]), (2, os.getenv("LLM_FALLBACK_MODEL", "openai/gpt-oss-20b"))):
            if llm.is_exhausted(model):
                now = time.monotonic()
                r.log(now, "skipped", f"tier {tier} {model}: rate limited, skipped until {llm._exhausted[model]:%H:%M:%S} UTC")
                continue
            reply = await r.try_model(model, tier, prompt)
            if reply is not None:
                return reply, r.usage, tier
    return rules.tier3_extract(thread, customer), r.usage, 3

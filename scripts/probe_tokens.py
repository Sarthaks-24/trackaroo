"""S0 token probe: render the extract prompt for 20 tune threads and measure real Groq usage."""
import asyncio
import json
import os
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "agent"))
from app.llm import RateLimited, Rejected, Unavailable, call_llm, render_prompt  # noqa: E402

MODEL = os.environ.get("PROBE_MODEL", "openai/gpt-oss-120b")
TPM = 8000


def find_customer(thread, customers):
    for m in thread["messages"]:
        for c in customers:
            if m["phone"] in c["phones"]:
                return c
    return None


def models_check():
    r = httpx.get("https://api.groq.com/openai/v1/models",
                  headers={"Authorization": "Bearer " + os.environ["LLM_API_KEY"]}, timeout=20)
    if r.status_code in (401, 403):
        sys.exit(f"Key rejected by Groq (HTTP {r.status_code}). Stopping.")
    r.raise_for_status()
    ids = {m["id"] for m in r.json()["data"]}
    for want in (MODEL, "llama-3.1-8b-instant"):
        print(f"model {want}: {'listed' if want in ids else 'NOT listed'}")


def main():
    models_check()
    customers = json.loads((ROOT / "mock-tools/data/customers.json").read_text(encoding="utf-8"))
    ids = json.loads((ROOT / "eval/splits.json").read_text())["tune"][:20]
    rows, matches = [], 0
    for tid in ids:
        thread = json.loads((ROOT / f"dev/labelled/threads/{tid}.json").read_text(encoding="utf-8"))
        label = json.loads((ROOT / f"dev/labelled/labels/{tid}.json").read_text(encoding="utf-8"))
        prompt = render_prompt(thread, find_customer(thread, customers))
        while True:
            try:
                res = asyncio.run(call_llm(prompt, MODEL, timeout=60))
                break
            except RateLimited as e:
                print(f"{tid}: 429, waiting {e.retry_after}s")
                time.sleep(e.retry_after + 1)
            except Rejected as e:
                sys.exit(f"{tid}: request rejected ({e}). Stopping.")
            except Unavailable as e:
                print(f"{tid}: unavailable ({e}), waiting 10s")
                time.sleep(10)
        total = res["prompt_tokens"] + res["completion_tokens"]
        ok = res["parsed"] is not None
        hit = ok and res["parsed"].get("intent") == label["expected"]["intent"]
        matches += hit
        rows.append({"thread_id": tid, "prompt_tokens": res["prompt_tokens"],
                     "completion_tokens": res["completion_tokens"],
                     "reasoning_tokens": res["reasoning_tokens"], "total": total,
                     "latency_ms": res["latency_ms"], "json_parsed": ok,
                     "reply": res["parsed"] if ok else res["raw"]})
        print(f"{tid}: total {total} (p {res['prompt_tokens']}, c {res['completion_tokens']}, r {res['reasoning_tokens']})")
        time.sleep(total / TPM * 60)
    out = ROOT / "cache/v1" / os.environ.get("PROBE_OUT", "probe-2026-12-09.json")
    out.write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    n = len(rows)
    tot = [r["total"] for r in rows]
    print(f"threads {n}; total mean {sum(tot)/n:.0f} max {max(tot)}; "
          f"prompt mean {sum(r['prompt_tokens'] for r in rows)/n:.0f}; "
          f"completion mean {sum(r['completion_tokens'] for r in rows)/n:.0f}; "
          f"reasoning mean {sum(r['reasoning_tokens'] for r in rows)/n:.0f}; "
          f"parse failures {sum(not r['json_parsed'] for r in rows)}; intent match {matches}/{n}")


main()

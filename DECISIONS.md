# Decisions

Gaadi Desk, Trackaroo Round 2. Numbers marked "tune" were measured on the 40 tune threads, which I tuned the prompt on, so they are optimistic. Numbers from the held-out run are in `results.json`.

## Models and rate limits

| Choice | Why |
|---|---|
| Groq free tier, `openai/gpt-oss-120b` (tier 1) | Free, no card. Limits are per model: 30 requests/min, 8K tokens/min, 200K tokens/day (Groq rate-limit page, 2026-12-09) |
| `openai/gpt-oss-20b` (tier 2) | Same key, own limits. I planned `llama-3.1-8b-instant` but it is not in this key's model list |
| Rules only (tier 3) | A ticket is always created, even with no LLM |
| One LLM call per thread | The daily token cap binds before the request cap. Threads average 264 characters |
| Token bucket at 8,000 tokens/min | Estimate before each call, correct with real usage after |
| 429 with retry-after of 10 s or less: wait and retry once. Daily-cap 429: skip that model until 00:00 UTC | Drops to the next tier instead of failing the thread |

Reasoning effort low, temperature 0. Tokens are counted per billed attempt, reasoning included.

## What code owns, what the model owns

- The model reads the thread: intent, mood, issue, requested date and window, lead, injection, escalation reason, which vehicle.
- Code owns everything rule-shaped: customer lookup, reg normalisation, canonical model names, urgency, escalation precedence (legal, then safety, then angry), booking, lead quotes (must be exact substrings of customer messages), `needs_human`, schema validation. The model never sets price, payment or a booking id.
- Dates: the prompt carries a calendar with weekdays, so the model looks up a date and does no arithmetic. Code validates before booking.
- Injection: thread text is passed as quoted data. A regex and the model both flag it. Neither changes intent or booking.
- `needs_human` is false unless a requested slot has no clear date or window, or the customer has 2+ vehicles and the thread does not say which. On rules-only tune, forcing it always true scored field_accuracy 0.335, against 0.895 with this rule.

## Never a duplicate ticket

`create_ticket` runs once per thread, with `Idempotency-Key` equal to the thread id on every attempt (up to 8, backoff capped at 2 s). The mock server sometimes commits and then returns 503, so a retry with the same key gets the same ticket back. A full slot (409) is retried with no slot and reported as `awaiting_customer`. Kit scorer, tune: `duplicate_tickets` 0, `threads_without_ticket` 0.

## Honest evaluation

- 60 labelled dev threads split by intent: 40 tune, 20 holdout (`eval/splits.json`). All prompt and rule choices were made on tune only.
- The 40 unlabelled dev threads were labelled by a separate agent that had not seen my prompt or outputs. I spot-checked `[S6: fill: number checked]` of them.
- Held-out set = 20 holdout + 40 self-labelled = `[S6: fill n from results.json]` threads, scored once, with the mock tools failing at 15% and the real tier chain. Result: `[S6: fill from results.json]`.
- Escalation and injection phrases were extended after reading all 60 labelled threads, so rules-only escalation recall on tune (1.0) is optimistic.
- Cap simulation (`SIM_TIER1_CUTOFF=0.65`, tier 1 hits a daily cap after 65% of threads): `[S6: fill from cap simulation run]`.

## Tried and dropped

- First prompt: 1433 tokens per thread, intent right on 14 of 20 threads. After trimming (compact calendar, tighter guide) it was 1105 tokens and 16 of 20. This was a 20-thread probe, not the tune set.
- OpenRouter `:free` and Nemotron: cut. 50 requests/day without a purchase, and graders would need a second key.
- `llama-3.1-8b-instant` as tier 2: not available on the key.
- Name-based customer lookup: cut. It returns up to 5 partial matches, and a wrong customer costs several fields.
- Forcing `needs_human` on rules-only output: dropped, see above.
- Skipping the LLM on obvious threads: not tried.

## Where it still fails

| Limit | Evidence |
|---|---|
| Tokens: 1,100 to 1,190 per thread, above my 900 goal | Tune: 1104.5 (S2 run), 1187.8 (S3 run 1, after the prompt grew). About 168 to 181 threads fit in 200K/day, so on a 200-thread grader run the last threads fall to tier 2 or tier 3 |
| Daily cap resets are in memory and per process | A restart forgets that a model is exhausted and tries it once more |
| Tier 3 is weak | Rules-only tune: intent_f1 0.651. Intent is keyword-based |
| Intent errors | Tune, S3 run 1: intent_f1 0.817. Reschedule vs new booking inside one chat (D022, D052, D057); complaints read as pickup or booking (D029, D033, D035) |
| issue_category 0.838, urgency 0.863 on tune | Faults named in passing are read as none; urgency misses |
| Data quirk | D052 and D055 both expect slot `S0118E`, which has one seat left, so in a sorted run the second gets a 409. I report it and do not work around it |
| One thread returned the internal fallback ticket with 0 LLM calls (D055, S3 run 1) | Passed when re-run alone. Cause not found, because that run kept no traces |
| Traces, handovers and live-run counts are in memory | Lost on restart or Render spin-down. The cockpit's done and confirmed buttons live in the browser only |
| Live runs on the public page capped at 50 per day | Protects the daily token budget |
| Not tested | Real phone, Safari, Firefox, screen reader. The Render blueprint has not been run on a real account `[S6: update after deploy]` |

Cost per thread (tune, 40 threads, gpt-oss-120b, S3 run 1): 0.975 LLM calls on average, p50 latency 9.4 s, p95 15.0 s.

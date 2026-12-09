# Decisions

Gaadi Desk, Trackaroo Round 2. "Tune" numbers come from the 40 threads I tuned the prompt on, so they are optimistic. Held-out numbers are in `results.json`.

## Models and rate limits

- **Tier 1:** Groq `openai/gpt-oss-120b`, free, no card. Limits per model: 30 requests/min, 8K tokens/min, 200K tokens/day. The token cap binds first, so each thread gets one LLM call, reasoning effort low, temperature 0.
- **Tier 2:** `openai/gpt-oss-20b` on the same key with its own limits. I planned `llama-3.1-8b-instant`, but it is not on the key. **Tier 3:** rules only, so a ticket is always created.
- A token bucket holds calls under 8K tokens/min (estimate first, correct with real usage). A 429 with a short retry-after waits and retries once. A daily-cap 429 skips that model until 00:00 UTC. Any other long 429 cools the model down for at most 3 minutes. Usage counts every billed attempt, reasoning included.
- **Cap simulation** (tier 1 hits its daily cap after 65% of threads): `[S6: fill from cap simulation run]`.

## What code owns

The model reads the thread: intent, mood, issue, date and window, lead, injection, escalation reason, which vehicle. Code owns the rule-shaped fields: customer lookup, reg and model normalisation, urgency, escalation precedence, booking, lead quotes (exact substrings), `needs_human`, schema validation. The model never sets a price, payment or slot id. Thread text is passed as quoted data; a regex and the model both flag injection, and neither can change intent or booking.

`create_ticket` runs once per thread with `Idempotency-Key` = thread id on every attempt, because the mock sometimes commits and then returns 503. A full slot (409) is retried without a slot and reported as `awaiting_customer`. Tune: 0 duplicates, 0 threads without a ticket.

## How the numbers were measured

60 labelled threads split by intent: 40 tune, 20 holdout. The 40 unlabelled threads were labelled by a separate agent that had not seen my prompt or outputs; I spot-checked `[S6: fill: number checked]`. Held-out set = 20 holdout + 40 self-labelled = `[S6: fill n]` threads, scored once with 15% tool failures and the real tier chain: `[S6: fill from results.json]`. Tune, final prompt, 40 threads: intent_f1 0.923, field_accuracy 0.912, escalation recall 1.0, 1262 tokens, 1.0 calls, p50 8.9 s.

## Tried and dropped

- First prompt: 1433 tokens per thread. Trimmed to 1105, but accuracy needed more guidance, so the final prompt is 1262. A further 13% trim was not worth the accuracy risk.
- Intent as "the last message" scored intent_f1 0.735 on tune; "the main ask" scored 0.923.
- OpenRouter/Nemotron (50 requests/day free), name-based customer lookup (wrong customer costs fields), forcing `needs_human` on rules-only output (field accuracy 0.335 vs 0.895), skipping the LLM on easy threads (not tried).

## Where it still fails

- **Tokens:** 1262 per thread against a 900 goal. About 158 threads fit in 200K/day, so on a 200-thread run on one key the last threads use tier 2, which is weaker.
- **Tier 3** is keyword-based: intent_f1 0.651 on tune.
- **Intent:** complaints (0.71) and status queries (0.67) are still confused with other intents on tune.
- **Data quirk:** D052 and D055 both expect slot `S0118E`, which has one seat left; in a sorted run the second gets a 409. Reported, not worked around.
- **State:** traces and handovers are in memory and lost on restart; Done and Confirm buttons live in the browser only. Live runs are capped at 50 a day.
- **Not tested:** a real phone, Safari, Firefox, a screen reader, the Hindi copy with a Hindi speaker. Render blueprint not yet run `[S6: update after deploy]`.

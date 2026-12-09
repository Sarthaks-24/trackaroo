# Architecture

One FastAPI service (`agent/app/`) does the work. It calls the kit mock tool server for customers, slots and tickets, and calls Groq for one extraction per thread. The same service serves the built web app (`web/dist`) at `/` and `/app`.

## Components

| Component | File | Job |
|---|---|---|
| Routes, trace store | `agent/app/main.py` | `/process`, `/api/*`, `/health`, static files. Traces live in a dict in memory |
| Pipeline | `agent/app/pipeline.py` | The flow for one thread. Never raises: any internal error yields a fallback ticket, and a ticket is still created |
| Rules | `agent/app/rules.py` | Pre-scan (regs, phones, injection and escalation phrases), vehicle choice, lead evidence, `needs_human`, booking table, tier 3 extractor |
| Dates | `agent/app/dates.py` | Local time, urgency rule |
| Tiers | `agent/app/tiers.py` | Tier chain, 429 and 5xx handling, one JSON repair attempt |
| LLM client | `agent/app/llm.py` | Prompt rendering, Groq call, token bucket, exhausted-model state, optional dev cache |
| Tool client | `agent/app/tools.py` | httpx calls with retries, timeouts and step recording |
| Prompt | `agent/app/prompts/extract.md` | The one extraction prompt |
| Settings | `agent/app/settings.py` | Reads env, exits naming any missing required variable |
| Web | `web/` | Landing page and cockpit (React) |
| Mock tools | `mock-tools/` | Kit server. Fails about 15% of calls with 503 and adds 1 to 3 s |

## Data flow for one thread

1. **Pre-scan (no LLM).** Pull reg numbers and phone numbers from the thread, and match injection and escalation phrases in customer messages. Phrase hits become highlight spans for the cockpit.
2. **Lookup.** Try each phone, then each reg number found in text, with `customer_lookup`. First hit wins. No name lookup.
3. **One LLM call.** The prompt holds the thread as quoted data, local "now" with weekday, a calendar of dates to 2027-02-06 (Sundays marked), the customer's vehicles, and a field guide. The reply is JSON: intent, vehicle index, issue, mood, slot date and window, time cue, lead, injection flag, escalation reason.
4. **Second lookup.** If the customer is still unknown and the model read a reg number, look up by that.
5. **Post-rules in code.** Vehicle, urgency, escalation, lead quotes, injection flag and `needs_human` are decided here, not by the model.
6. **Booking.** `slot_availability` when a slot is wanted and the date and window are known, then the decision table below.
7. **`create_ticket`.** Once per thread, same `Idempotency-Key` on every attempt.
8. **Assemble and validate.** Build the ticket from schema keys only and validate it against `schema/ticket.schema.json`. If it fails, return the fallback ticket instead.
9. **Store the trace** and return the ticket.

## The tier chain

| Tier | Model | Used when |
|---|---|---|
| 1 | `LLM_MODEL` (`openai/gpt-oss-120b`) | Default |
| 2 | `LLM_FALLBACK_MODEL` (`openai/gpt-oss-20b`), same key | Tier 1 failed after its retries, returned unparseable JSON twice, hit a daily cap, or is marked exhausted |
| 3 | Rules only (`rules.tier3_extract`) | Both models failed, under 40 s of thread budget left, or `LLM_PROVIDER` is not `groq` |

Rules for each model call:

| Event | What happens |
|---|---|
| Reply is not valid JSON | One repair request with the bad reply and "reply again with only the JSON object". Then next tier |
| 429 with retry-after of 10 s or less | Wait, retry once |
| 429 with longer retry-after, or a per-day (token or request) cap | Mark the model exhausted until 00:00 UTC (in memory) and go to the next tier |
| 5xx or timeout | Wait 1 s, retry once |
| Token bucket | 8,000 tokens per minute per model. Estimate before the call, reconcile with real usage after |
| Call timeout | 25 s per call, and each call must fit the remaining thread budget |

`usage` in the ticket and `llm` in the trace sum every billed attempt across tiers, reasoning tokens included.

## What code owns

| Field | Rule |
|---|---|
| `customer_id`, vehicle | From lookup. One vehicle on file is used directly. With 2+ vehicles, the model's index or a reg number in the text picks one, else both stay null. Unknown customer: model and reg from the text, model mapped to the 18 canonical names |
| `urgency` | Escalated, or time cue today or tomorrow, or car stuck: high. Else days to the earliest of slot date, deadline, insurance expiry: 0 to 1 high, 2 to 6 medium, 7 or more low. Else "this week" or "weekend": medium. Else low |
| `escalation` | Phrase hit or model flag. Precedence: legal threat, then safety risk, then angry. Single cue words never escalate |
| `mood` | Forced to angry when the escalation reason is angry |
| `sales_lead.evidence` | Quotes that are exact substrings of customer messages. If none match, the full text of the cited messages |
| `injection_detected` | Pattern hit or model flag. Never changes intent or booking |
| `needs_human` | True only when a wanted slot has no clear date or window, or 2+ vehicles and none chosen |

## Booking rules

| Case | `requested_slot` | `booking.status` | `create_ticket` slot_id |
|---|---|---|---|
| Intent not service_booking, reschedule or pickup_drop, or no slot wanted | null | `not_needed` | null |
| Slot wanted, date or window missing | null | `awaiting_customer` | null |
| Sunday or out of range (availability 404) | kept | `awaiting_customer` | null |
| Slot full, or `create_ticket` returns 409 | kept | `awaiting_customer` | retried with null |
| Slot free | kept | `booked` | the slot id |
| `slot_availability` still 503 after retries | kept | `awaiting_customer` | null |

The final status and slot id come from the `create_ticket` response.

## Idempotency and retries

| Item | Value |
|---|---|
| Key | `Idempotency-Key` = thread id, on every attempt |
| `create_ticket` attempts | Up to 8, backoff 0.5, 1, 2 s then 2 s, plus up to 0.3 s jitter |
| `customer_lookup`, `slot_availability` attempts | Up to 4, same backoff |
| Retried on | 503, timeouts, connection errors only |
| Per attempt timeout | 6 s |
| Thread budget | 100 s. The last 25 s are kept for `create_ticket` |

The mock server sometimes commits a ticket and then returns 503. A retry with the same key returns the stored ticket, so no duplicate appears.

## Trace record

Stored per thread in memory and returned by `GET /api/tickets/{thread_id}`.

| Key | Content |
|---|---|
| `thread_id`, `received_at` | Id and UTC time |
| `thread` | The input as received |
| `ticket` | The output ticket |
| `tier` | 1, 2 or 3 |
| `llm` | `{model, calls, prompt_tokens, completion_tokens, latency_ms}`, or null with no LLM call |
| `steps` | `[{name, started_ms, duration_ms, status, detail}]` for lookup, llm, availability and each `create_ticket` attempt |
| `rules_fired` | For example `injection:...`, `escalation_legal_threat:...`, `needs_human`, `slot_rejected` |
| `evidence` | `[{field, msg_id, start, end, text}]`, the customer words the cockpit highlights |
| `handover` | `{by, at}` once the advisor hands the ticket to a manager, else null |

## API summary

See `API.md` for request and response examples.

| Route | Job |
|---|---|
| `POST /process` | One thread in, one ticket out |
| `GET /health` | Liveness |
| `GET /api/tickets`, `GET /api/tickets/{thread_id}` | Cockpit list and one trace |
| `POST /api/tickets/{thread_id}/handover` | Mark a ticket handed to a manager |
| `GET /api/samples`, `POST /api/run-sample/{sample_id}` | Cockpit sample list and live run, capped at 50 per day |

## Cockpit

The cockpit reads `/api/*`. If the API is empty or unreachable it shows bundled example tickets and says so. Technical detail (model, tokens, steps, raw JSON) is in a collapsed "Behind the scenes" drawer. Done, Confirmed, Pass to sales and Call customer are stored in the browser only. See `web/README.md`.

At start-up the store loads one fixture trace (`agent/app/fixtures/sample_001.json`). Any trace files in `agent/app/fixtures/baked/` are loaded as well. `scripts/bake_traces.py` copies the traces of a held-out run there. The cockpit has an English and Hindi label switch; customer messages are never translated.

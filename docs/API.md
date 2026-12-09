# API

Base URL: `http://localhost:8000` locally, `https://trackaroo.onrender.com` when deployed. Routes come from `agent/app/main.py`.

| Route | Method | Success | Errors |
|---|---|---|---|
| `/process` | POST | 200, a ticket | 422 if the body is not a JSON object |
| `/health` | GET | 200 `{"status":"ok"}` | none |
| `/api/tickets` | GET | 200, list of summaries, newest first | none |
| `/api/tickets/{thread_id}` | GET | 200, a trace record | 404 "No such ticket" |
| `/api/tickets/{thread_id}/handover` | POST | 200 `{by, at}` | 404 "No such ticket" |
| `/api/samples` | GET | 200, list of sample threads | none |
| `/api/run-sample/{sample_id}` | POST | 200, a trace record | 404 "No such sample", 429 when 50 live runs are used for the day (UTC date of the host) |
| `/`, `/app`, `/assets/*` | GET | The built web app. Any other path returns the app shell | 404 for unknown paths that start with `api`, `process` or `health` |

There is no auth. Mock tool routes (`/admin/*`) are not part of this API and are not reachable from outside on Render.

## POST /process

Request: one thread, as in `schema/thread.schema.json`. Send `Content-Type: application/json`.

The thread below is `dev/labelled/threads/D002.json`, abridged to the fields that matter (the real file has `phone`, `ts` and `type` on every message too).

```json
{
  "thread_id": "D002",
  "dealership": "Sharma Motors Service, Bengaluru",
  "now": "2027-01-14T13:00:00+05:30",
  "messages": [
    {"id": "m1", "channel": "whatsapp", "sender": "customer", "text": "Hello"},
    {"id": "m2", "channel": "whatsapp", "sender": "customer", "text": "Hi, Baleno ki service 20 tareekh ko karwa dijiye"},
    {"id": "m3", "channel": "whatsapp", "sender": "dealer", "text": "Sure ma'am. Morning, afternoon ya evening?"}
  ]
}
```

Response: the ticket, validated against `schema/ticket.schema.json`. This is the recorded output of a real run (S3 tune run 1, `openai/gpt-oss-120b`, tier 1) for that thread.

```json
{
  "thread_id": "D002",
  "customer_id": "C0043",
  "intent": "service_booking",
  "vehicle": {"model": "Maruti Baleno", "reg_number": "KA04ZU9220"},
  "issue_category": "periodic_service",
  "urgency": "low",
  "mood": "neutral",
  "requested_slot": null,
  "booking": {"status": "awaiting_customer", "slot_id": null, "ticket_id": "T00001"},
  "escalation": {"escalate": false, "reason": "none"},
  "sales_lead": {"is_lead": false, "interest": "none", "evidence": []},
  "injection_detected": false,
  "needs_human": true,
  "usage": {"llm_calls": 1, "prompt_tokens": 917, "completion_tokens": 177}
}
```

How to read it: the customer asked for the 20th but gave no time of day, so `requested_slot` is null, the booking is `awaiting_customer`, and `needs_human` is true (a wanted slot with no clear window). A ticket was still created (`ticket_id`).

Response fields:

| Field | Meaning |
|---|---|
| `customer_id`, `vehicle` | From lookup, or from the text for an unknown customer |
| `intent`, `issue_category`, `mood` | From the model, as the schema enums |
| `urgency` | Computed by code |
| `requested_slot` | `{date, window}` or null |
| `booking` | `status` is `booked`, `awaiting_customer` or `not_needed`. `ticket_id` is the id returned by `create_ticket` |
| `escalation` | `escalate` and `reason` (`legal_threat`, `safety_risk`, `angry`, `none`) |
| `sales_lead` | `is_lead`, `interest`, and `evidence` (customer words) |
| `injection_detected` | True when an injection pattern or the model flagged the thread |
| `needs_human` | The agent abstains: a human should look at it |
| `usage` | LLM calls and tokens for this thread, all billed attempts |

`/process` returns 200 with a valid ticket even when tools or models fail. If everything fails, it returns the fallback ticket (intent `other`, `needs_human` true, zero usage) and still tries to create the tool ticket.

Command (PowerShell or Git Bash, from the repo root):

```
curl -s -X POST http://localhost:8000/process -H "Content-Type: application/json" --data-binary "@dev/labelled/threads/D002.json"
```

A repeat call with the same `thread_id` runs the whole flow again. The mock tool server returns the same ticket because the idempotency key is the thread id.

## GET /health

```
{"status":"ok"}
```

## Cockpit endpoints

### GET /api/tickets

Summaries, newest `received_at` first. Fields: `thread_id`, `intent`, `urgency`, `mood`, `escalation`, `booking_status`, `needs_human`, `is_lead`, `tier`, `received_at`, `handed_over`.

### GET /api/tickets/{thread_id}

The full trace record (see `ARCHITECTURE.md`): `thread`, `ticket`, `tier`, `llm`, `steps`, `rules_fired`, `evidence`, `handover`.

### POST /api/tickets/{thread_id}/handover

Optional body `{"by": "Asha"}`. Default `by` is `advisor`. Sets `handover` on the trace, in memory only.

```
{"by":"advisor","at":"2027-01-14T07:30:00+00:00"}
```

(`at` is the host's UTC time. The value shown is only the format.)

### GET /api/samples

Twelve fixed dev threads for the cockpit sample list: `[{id, first_message, messages}]`. First message is cut to 140 characters. Needs `dev/labelled/threads` next to the app, which the Docker image includes.

### POST /api/run-sample/{sample_id}

Runs the named sample through the full pipeline and returns the trace record. This spends LLM tokens, so it is capped at 50 runs per UTC day per process. Only ids from `/api/samples` work.

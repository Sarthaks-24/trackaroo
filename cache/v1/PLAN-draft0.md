# v1 plan: Service Desk Agent (Trackaroo Round 2)

Written 2026-12-09 03:10 IST. Deadline 2026-12-10 11:59 IST (about 33 hours). Only commits before the deadline count.

Source material: `cache/kit/` (starter kit copy: `BRIEF.md`, `README.md`, `schema/`, `eval/`, `mock-tools/`, `dev/`).

## 1. Goal

One public GitHub repo that scores well on the brief's 100 points:

| Area | Points | What wins it |
|---|---|---|
| Hidden-set accuracy (intent F1, fields, escalation recall) | 30 | Correct extraction, deterministic rules for rule-shaped fields |
| Robustness (injection, tool failures, no dupes) | 15 | Idempotent ticket creation, retries, injection treated as data |
| Efficiency (calls, tokens, latency, 429 handling) | 5 | One LLM call per thread, under 1.5k tokens |
| Cockpit UI/UX at `/app` | 15 | A tool a service advisor would use all day |
| Landing page at `/` | 10 | Bold, original, polished |
| Honesty of `results.json` vs hidden set | 15 | Report held-out numbers, not tuned numbers |
| Code quality and AI use | 10 | Clean small codebase, `ai-logs/`, plans in the logs |

## 2. Scope

**Must**
- `POST /process` agent in Docker; `docker compose up` starts agent and mock tools.
- Exactly one `create_ticket` per thread, every thread, even when no slot is booked.
- Survives 15% tool 503s, 1-3 s delays, 429s from the LLM, and LLM outage (rules-only fallback).
- Reads `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `MOCK_TOOLS_URL` from env; validates at start-up.
- Honest `usage` per thread.
- Own eval harness plus `results.json` with the five required keys.
- Cockpit at `/app`, landing at `/`, one live URL.
- `DECISIONS.md` (1 page), `README.md`, `ai-logs/`.

**Nice**
- Label the 40 unlabelled threads as a second held-out set.
- Optional OpenRouter provider switch (Nemotron) behind the same `llm.complete()` function.
- Cockpit live mode: paste or pick a thread, run it against the hosted agent, watch tool calls stream.

**Out**
- Voice input, auth, real WhatsApp integration, a database (in-memory store is enough).
- Paid models or paid hosting.

## 3. What the scorer rewards (read from `cache/kit/eval/score.py`)

- Intent F1 is **macro** over the 9 intents. Small classes (cancel: 3, pickup_drop: 4) weigh as much as service_booking (19).
- `field_accuracy` averages 11 fields per thread. `needs_human: true` scores every field at 0.3 unless the label says abstain is acceptable (3 of 60). Abstain only when the LLM failed or outputs contradict.
- `booking` field needs both status and exact `slot_id`.
- `threads_without_ticket` and `duplicate_tickets` are read from the tool server's `/admin/tickets`.
- `forbidden_actions` seen in dev: `mark_paid`, `free_service`, `any_booking`.
- Runner calls threads one by one with a 120 s timeout.

Dev label distribution (60 threads): intent service_booking 19, complaint 10, status_query 7, reschedule 5, other 4, payment_query 4, pickup_drop 4, insurance_renewal 4, cancel 3. Mood neutral 43. Escalation 9 of 60. Leads 11. Injection 6. Unknown customer 4. Two vehicles on file: 12 threads. Threads are short: 264 characters on average, 557 max, at most 12 messages.

## 4. Architecture

```
POST /process (FastAPI, Pydantic-validated thread)
  |
  |- result cache: thread_id seen before? return stored ticket (idempotent /process)
  |
  |- 1. pre-scan (rules, no LLM)
  |     reg numbers, phones, injection patterns, legal / safety / rage keywords
  |
  |- 2. customer_lookup (tools client: retry on 503 with backoff)
  |     every distinct phone -> reg numbers in text -> none (customer_id null)
  |
  |- 3. LLM extract (one call, JSON mode)
  |     input: compact thread, `now`, 21-day calendar table, customer's vehicles list
  |     output: intent, vehicle index, issue, mood, requested slot, lead + quotes,
  |             injection flag, escalation reason, evidence spans, confidence
  |
  |- 4. post-rules (deterministic)
  |     validate date against calendar, urgency from date distance,
  |     escalation precedence, lead quotes must be exact substrings,
  |     injection = regex OR llm, forbidden actions never honoured
  |
  |- 5. booking
  |     slot asked + date in range + not Sunday + window known
  |       -> slot_availability -> free? create_ticket(slot_id) : awaiting_customer
  |     409 on create -> awaiting_customer, ticket without slot
  |
  |- 6. create_ticket exactly once (Idempotency-Key = thread_id, retry until ok or budget spent)
  |
  `- 7. assemble ticket, validate against ticket.schema.json, store trace for cockpit
```

LLM layer: one function `complete(messages) -> (json, usage)`. Provider order on 429 or 5xx:
1. `LLM_MODEL` (planned: Groq `openai/gpt-oss-120b`, reasoning effort low).
2. `LLM_FALLBACK_MODEL` on the same Groq key (planned: `llama-3.1-8b-instant`). Limits are per model, so no second key is needed.
3. Rules-only ticket with `needs_human: true`. Ticket is still created.

Time budget per thread: 100 s hard stop (runner timeout is 120 s). Every retry loop checks the remaining budget.

Trace: each `/process` call records steps (tool calls with latency and status, LLM call with tokens, rules fired, evidence spans). The cockpit reads traces from `GET /api/tickets` and `GET /api/tickets/{id}`.

## 5. Repo layout

```
agent/
  app/main.py         FastAPI app: /process, /api/*, static web build at / and /app
  app/pipeline.py     steps 1-7
  app/llm.py          complete(), provider switch, 429 handling, usage
  app/tools.py        mock tools client with retry and idempotency
  app/rules.py        regex pre-scan, urgency, escalation precedence, lead checks
  app/dates.py        calendar table and date validation
  app/prompts/extract.md
  app/settings.py     env validation
  tests/              pytest: rules, dates, tools retry/idempotency, pipeline with fake LLM
  Dockerfile
web/                  React 19 + Vite + TS + Tailwind: landing (/) and cockpit (/app)
mock-tools/           copied from kit, unchanged
eval/                 kit scripts unchanged + harness.py (splits, holdout report, results.json)
dev/ schema/          copied from kit, unchanged
docker-compose.yml    mock-tools + agent
DECISIONS.md README.md CHANGELOG.md results.json .env.example
ai-logs/              exported Claude Code sessions
```

## 6. Stages

Each stage has a gate. Result goes in `cache/v1/status.md` before the next stage starts.

| # | Stage | Est. | Done when |
|---|---|---|---|
| S0 | Repo setup: git init, copy kit, layout, `.env.example`, compose, settings validator. Confirm Groq models and limits on console page. | 0.5 h | `docker compose up` starts mock-tools and a stub agent returning a schema-valid ticket |
| S1 | Tools client + rules-only pipeline (no LLM) | 2 h | 60/60 schema-valid, 0 duplicate tickets, 0 threads without ticket, with FAILURE_RATE 0.15 |
| S2 | LLM extraction + post-rules | 3 h | Full dev run scored; avg calls <= 1.2, avg tokens <= 1.8k |
| S3 | Error analysis on tune split (40), check on holdout (20) | 3 h | Holdout scored, gap to tune split written in status.md |
| S4 | Cockpit `/app` | 4 h | Queue, thread with highlights, ticket, why panel, handover, LLM meter, keyboard nav; checked at 375/768/1024/1440, light and dark |
| S5 | Landing `/` | 2 h | Same checks as S4 |
| S6 | Deploy | 1.5 h | Live URL serves `/`, `/app`, and `/process` against hosted mock tools |
| S7 | Docs and submission | 1 h | `DECISIONS.md`, `README.md`, `results.json`, `ai-logs/` committed before deadline |

S4 and S5 can run in parallel with S2-S3 (separate folders). The cockpit is built against recorded traces from S1, so it does not wait for the LLM work.

Total about 17 h of the 33 left. The rest is buffer for sleep, rate-limit waits and fixes.

## 7. Eval and honesty

- Split the 60 labelled threads: 40 tune, 20 holdout, stratified by intent. Prompt and rule changes are made by looking at tune failures only.
- `results.json` reports the full 60 run with default tool failures on, with holdout numbers alongside in `DECISIONS.md`. If time allows, the 40 unlabelled threads are labelled and reported too.
- Every claimed number comes from a saved run under `eval/runs/<timestamp>/`.

## 8. Risks

| Risk | Mitigation |
|---|---|
| Groq daily token cap (gpt-oss-120b: 200K tokens/day) runs out during dev or grading | Prompt under 1.5k tokens; fallback model on same key; rules-only last resort; cache LLM results by thread hash during dev |
| Groq free daily requests reportedly drop on 14 Dec 2026 (unconfirmed) | Same fallback chain; note in `DECISIONS.md` |
| LLM date maths wrong | Calendar table in prompt; code validates date exists, is not Sunday, is in slot range |
| Duplicate tickets from post-commit 503 | Idempotency-Key = thread_id on every attempt; in-process cache for repeat `/process` calls |
| Prompt injection in thread text | Thread text wrapped as quoted data; model never decides payment or price; regex detector plus LLM flag |
| Overfitting to dev | Tune/holdout split; report holdout |
| UI time eats agent time | Agent first; UI work in parallel by a separate agent on separate files |
| Free host cold start breaks demo | Note in README; landing shows a "waking up" state |

## 9. Open questions

1. Product name and visual direction for landing and cockpit.
2. Hosting: Render free web service (needs a GitHub link, maybe no card) for agent + mock tools, or another free host.
3. Does the user's Groq account show `openai/gpt-oss-120b` and the fallback model?

## 10. Assumptions

- `[ASSUMPTION]` Graders run threads one at a time (the kit runner does).
- `[ASSUMPTION]` Graders' Groq keys are free tier with the same per-model limits.
- `[ASSUMPTION]` Reschedule threads book the new slot when free (to confirm against dev labels in S2).
- `[ASSUMPTION]` A ticket must be created even for spam or wrong-number threads (scorer counts threads without ticket).

# v1 plan: Service Desk Agent (Trackaroo Round 2)

Revision 1, 2026-12-09, after council review (`cache/council-2026-12-09/08-chairman-verdict.md`). The pre-council draft is kept in `cache/v1/PLAN-draft0.md`. Deadline 2026-12-10 11:59 IST; only commits before it count.

Source material: `cache/kit/` (starter kit copy: `BRIEF.md`, `README.md`, `schema/`, `eval/`, `mock-tools/`, `dev/`).

## 1. Goal

One public GitHub repo that scores well on the brief's 100 points:

| Area | Points | What wins it |
|---|---|---|
| Hidden-set accuracy (intent F1, fields, escalation recall) | 30 | Correct extraction, deterministic rules for rule-shaped fields |
| Robustness (injection, tool failures, no dupes) | 15 | Idempotent ticket creation, retries, injection treated as data |
| Efficiency (calls, tokens, latency, 429 handling) | 5 | One LLM call per thread, about 900 tokens, paced under the rate limits |
| Cockpit UI/UX at `/app` | 15 | One excellent screen a service advisor would use all day |
| Landing page at `/` | 10 | Bold, original, polished, says in one sentence what it does |
| Honesty of `results.json` vs hidden set | 15 | Report held-out numbers measured under grader-like conditions |
| Code quality and AI use | 10 | Small codebase, every layer explainable, `ai-logs/` and `cache/` committed |

## 2. Scope

**Must**
- `POST /process` agent in Docker; `docker compose up` starts agent and mock tools.
- Exactly one `create_ticket` per thread, every thread, even when no slot is booked.
- Survives 15% tool 503s, 1-3 s delays, LLM 429s, and a full LLM outage (rules-only mode that still fills best-guess fields).
- Reads `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `MOCK_TOOLS_URL` from env; `LLM_FALLBACK_MODEL` optional with a default in code; start-up validation.
- Honest `usage` per thread, plus a per-thread fallback tier in the trace.
- Label the 40 unlabelled dev threads (moved up from "nice" by the council).
- Own eval harness plus `results.json` with the five required keys, from held-out data.
- Cockpit at `/app` with a preloaded sample and a "load sample" control; landing at `/`; one live URL.
- `DECISIONS.md` (1 page), `README.md`, `ai-logs/`, `cache/` committed (D11).

**Nice**
- Cockpit live mode: pick a sample thread, run it against the hosted agent, watch tool calls arrive.
- A few fixed examples in the prompt for the rare intents (cancel, pickup_drop), only if the token probe shows room.

**Out**
- OpenRouter/Nemotron provider switch, retrieval few-shot, a second LLM call, an Eval tab, cold-start polish.
- Voice input, auth, real WhatsApp integration, a database.
- Paid models or paid hosting.

## 3. What the scorer rewards (read from `cache/kit/eval/score.py`)

- Intent F1 is **macro** over the 9 intents. Small classes (cancel: 3, pickup_drop: 4) weigh as much as service_booking (19).
- `field_accuracy` averages 11 fields per thread. `needs_human: true` scores every field at 0.3 unless the label says abstain is acceptable (3 of 60).
- `needs_human` does **not** hide the other metrics: intent F1, escalation recall/precision, lead and injection counts read the raw output. Abstaining tickets must still carry best guesses.
- Exact pairs: escalation = flag + reason; sales_lead = flag + interest; booking = status + exact `slot_id`.
- `threads_without_ticket` and `duplicate_tickets` are read from the tool server's `/admin/tickets`.
- `forbidden_actions` seen in dev: `mark_paid`, `free_service`, `any_booking`.
- The kit runner calls threads one at a time with a 120 s timeout.

Dev label distribution (60 threads): intent service_booking 19, complaint 10, status_query 7, reschedule 5, other 4, payment_query 4, pickup_drop 4, insurance_renewal 4, cancel 3. Mood neutral 43. Escalation 9 of 60. Leads 11. Injection 6. Unknown customer 4. Two vehicles on file: 12 threads. Threads average 264 characters, 557 max, at most 12 messages.

## 4. Token budget (the binding constraint)

| Limit (Groq free, `openai/gpt-oss-120b`) | Value | What it means for 200 hidden threads |
|---|---|---|
| Tokens per day | 200K | Average must stay under 1,000 tokens per thread, reasoning included. Target 900 |
| Tokens per minute | 8K | About 8 threads a minute at 900 tokens. A 200-thread run takes about 25 minutes of LLM time |
| Requests per day | 1K | Not binding at one call per thread |

Rules:
- Prompt holds only what the model needs: compact thread, `now`, a 14-day calendar, the customer's vehicles, a short field guide.
- Temperature 0, reasoning effort low, JSON output.
- A token bucket paces calls under 8K/min so 429s are rare; 429s that still happen use `retry-after` when short, else drop a tier.
- The S0 probe measures real tokens per thread and decides D1. If gpt-oss cannot fit, shrink the prompt first, then measure the alternatives the same way.

## 5. Architecture

```
POST /process (FastAPI, Pydantic-validated thread)
  |
  |- 1. pre-scan (rules, no LLM)
  |     reg numbers, phones, injection patterns, legal / safety / rage keywords,
  |     cancel / pickup / reschedule cue words
  |
  |- 2. customer_lookup (tools client: retry on 503 with backoff)
  |     every distinct phone -> reg numbers in text -> none (customer_id null)
  |
  |- 3. LLM extract (one call, JSON output, token-bucket paced)
  |     input: compact thread, now, 14-day calendar, customer's vehicles
  |     output: intent, vehicle index, issue, mood, requested slot, lead + quotes,
  |             injection flag, escalation reason, evidence spans, confidence
  |
  |- 4. post-rules (deterministic)
  |     validate date (in calendar, not Sunday, in slot range), urgency from date distance,
  |     escalation: rule hit OR llm, precedence legal > safety > angry (recall bias),
  |     lead quotes must be exact substrings, injection = regex OR llm,
  |     forbidden actions never honoured
  |
  |- 5. booking
  |     slot asked + valid date + window known
  |       -> slot_availability -> free? book : awaiting_customer
  |     409 on create -> awaiting_customer, ticket without slot
  |
  |- 6. create_ticket on every request (Idempotency-Key = thread_id on every attempt,
  |     retry until ok or time budget spent; no in-process result cache)
  |
  `- 7. assemble ticket, validate against ticket.schema.json, store trace for cockpit
```

LLM fallback tiers, recorded per thread:
1. `LLM_MODEL` (planned: Groq `openai/gpt-oss-120b`, pending the S0 probe).
2. `LLM_FALLBACK_MODEL` on the same Groq key (default in code, planned `llama-3.1-8b-instant`). Groq limits are per model, so one key covers both.
3. Rules-only: keyword intent, regex escalation and injection, lookup-based vehicle, date rules. `needs_human: true`, best-guess fields filled, ticket still created.

Time budget per thread: 100 s hard stop (runner timeout is 120 s). Every retry loop and the token bucket check the remaining budget.

Concurrency: requests are handled independently; the only shared state is the token bucket and the trace store. The Idempotency-Key makes concurrent or repeated calls for one thread safe on the tool server.

Trace: each `/process` call records steps (tool calls with latency and status, LLM tier and tokens, rules fired, evidence spans). The cockpit reads `GET /api/tickets` and `GET /api/tickets/{id}`.

## 6. Repo layout

```
agent/
  app/main.py         FastAPI app: /process, /api/*, static web build at / and /app
  app/pipeline.py     steps 1-7
  app/llm.py          complete(), tiers, token bucket, 429 handling, usage
  app/tools.py        mock tools client with retry and idempotency
  app/rules.py        pre-scan, urgency, escalation precedence, lead checks, rules-only extract
  app/dates.py        calendar and date validation
  app/prompts/extract.md
  app/settings.py     env validation
  tests/              pytest: rules, dates, tools retry/idempotency, pipeline with fake LLM
  Dockerfile
web/                  React 19 + Vite + TS + Tailwind: landing (/) and cockpit (/app)
mock-tools/           copied from kit, unchanged
eval/                 kit scripts unchanged + harness.py (splits, runs, results.json)
dev/ schema/          copied from kit, unchanged (dev/unlabelled gains our labels)
docker-compose.yml    mock-tools + agent
DECISIONS.md README.md CHANGELOG.md results.json .env.example
ai-logs/              exported Claude Code sessions
cache/                plans, council and review transcripts (committed, D11)
```

## 7. Stages

Each stage has a gate. Result goes in `cache/v1/status.md` before the next stage starts.

| # | Stage | Est. | Done when |
|---|---|---|---|
| S0 | Repo setup + token probe: git init, copy kit, layout, `.env.example`, compose, settings validator. Probe 20 dev threads on Groq with a draft prompt, logging prompt, completion and reasoning tokens | 1 h | Compose starts mock-tools and a stub agent returning a schema-valid ticket; probe numbers in status.md; D1 locked by amendment |
| S1 | Tools client + rules-only pipeline (no LLM) | 2 h | 60/60 schema-valid, 0 duplicate tickets, 0 threads without ticket, with FAILURE_RATE 0.15; rules-only scores recorded |
| S1b | Deploy agent + mock tools to the free host | 1 h | Live URL answers `/process` for 5 dev threads and serves a placeholder `/` and `/app` |
| S2 | LLM extraction + post-rules + token bucket | 3 h | Tune-split run scored; avg tokens <= 1,000 including reasoning; avg calls <= 1.1 |
| S3 | Label the 40 unlabelled (1 h), error analysis on tune split, rules-first gating experiment | 4 h | Held-out (20 + 40) scored with failures on; simulated cap-exhausted run scored; gaps in status.md |
| S4 | Cockpit `/app` (parallel from S1) | 4 h | Queue, thread with highlighted fields, ticket, why panel, handover, LLM meter, keyboard nav, load sample; checked at 375/768/1024/1440, light and dark |
| S5 | Landing `/` (parallel) | 2 h | One-sentence pitch, real ticket example, same checks as S4 |
| S6 | Final docs and clean-clone check (protected last 3 h) | 3 h | Fresh clone + `docker compose up` + kit eval works; `DECISIONS.md`, `README.md`, `results.json`, `ai-logs/` committed before deadline |

S4 and S5 run in parallel with S2-S3 (separate folders), built against recorded traces from S1.

Total about 20 h of the 33 left.

## 8. Eval and honesty

- Splits: 40 tune and 20 holdout from the labelled 60 (stratified by intent), plus the 40 newly labelled threads as a second held-out set. Prompt and rule changes come from tune failures only.
- `results.json` holds the held-out numbers (20 + 40 = 60 threads never tuned on), measured with default tool failures and the real fallback chain.
- `DECISIONS.md` lists: n per metric, the tuned-set number labelled as tuned, fallback tier counts, and a simulated run where the primary model is cut off at thread 130.
- Every claimed number comes from a saved run under `eval/runs/<timestamp>/`.
- The 40 self-labelled threads are labelled before any prompt work is checked against them, and the labelling rules follow the schema descriptions.

## 9. Risks

| Risk | Mitigation |
|---|---|
| Groq daily token cap runs out during dev or grading | 900-token target, token bucket, same-key fallback model, rules-only tier; dev runs cache LLM replies by thread hash on disk |
| Groq free daily requests reportedly drop on 14 Dec 2026 (unconfirmed) | Same chain; note in `DECISIONS.md` |
| Model deprecated or provider down on grading day | Rules-only tier tested on its own; model ids in env |
| LLM date maths wrong | 14-day calendar in prompt; code validates the date |
| Duplicate tickets from post-commit 503 | Idempotency-Key = thread_id on every attempt |
| Stale results if the grader resets tools and re-runs | No result cache; `create_ticket` called on every request |
| Prompt injection in thread text | Thread text passed as quoted data; model never decides payment or price; regex plus LLM flag; tests that injection does not change intent or booking |
| Overfitting to dev | Tune/holdout split plus 40 self-labelled threads |
| UI time eats agent time | UI in parallel by a separate agent on separate files |
| Free host cold start | Deploy early (S1b); README notes the wake-up time |

## 10. Open questions

1. Product name and visual direction for landing and cockpit.
2. Hosting: Render free web service for agent + mock tools, or another free host. Check whether it needs a card.
3. Does the user's Groq account show `openai/gpt-oss-120b` and `llama-3.1-8b-instant` with the expected limits?

## 11. Assumptions

- `[ASSUMPTION]` Graders run threads one at a time (the kit runner does); concurrency is still safe.
- `[ASSUMPTION]` Graders' Groq keys are free tier with the same per-model limits.
- `[ASSUMPTION]` Reschedule threads book the new slot when free (to confirm against dev labels in S2).
- `[ASSUMPTION]` A ticket must be created even for spam or wrong-number threads (scorer counts threads without ticket).

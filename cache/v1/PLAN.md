# v1 plan: Service Desk Agent (Trackaroo Round 2)

Revision 2, 2026-12-09 03:45 IST, after the council (`cache/council-2026-12-09/`) and the EGM review (`cache/egm-2026-12-09/REPORT.md`). Earlier versions: `PLAN-draft0.md` (before council), `PLAN-rev1.md` (after council). Section numbers in the council verdict refer to draft0.

Deadline 2026-12-10 11:59 IST; only commits before it count. Source material: `cache/kit/` (starter kit copy).

## 1. Goal

One public GitHub repo that scores well on the brief's 100 points:

| Area | Points | What wins it |
|---|---|---|
| Hidden-set accuracy (intent F1, fields, escalation recall) | 30 | Correct extraction; code owns the rule-shaped fields |
| Robustness (injection, tool failures, no dupes) | 15 | Idempotent ticket creation, retries, injection treated as data |
| Efficiency (calls, tokens, latency, 429 handling) | 5 | One LLM call per thread, at most 900 tokens, paced under the rate limits |
| Cockpit UI/UX at `/app` | 15 | One simple screen a non-technical service advisor reads easily all day on a laptop, in plain words, with the next step obvious (§8.1) |
| Landing page at `/` | 10 | Bold, original, polished; one sentence says what it does |
| Honesty of `results.json` vs hidden set | 15 | Held-out numbers measured under grader-like conditions |
| Code quality and AI use | 10 | Small codebase, every layer explainable, `ai-logs/` and `cache/` committed |

## 2. Scope

**Must**
- `POST /process` agent in Docker; `docker compose up` starts agent and mock tools.
- Exactly one ticket on the tool server per thread, every thread, including spam and wrong-number threads (the scorer counts threads without a ticket).
- Survives 15% tool 503s, 1-3 s delays, LLM 429s and a full LLM outage (rules-only tier).
- Env: `LLM_PROVIDER`, `LLM_MODEL`, `LLM_API_KEY`, `MOCK_TOOLS_URL` required; `LLM_FALLBACK_MODEL` optional with a default in code; start-up validation names any missing variable.
- Honest `usage` per thread (every billed attempt, reasoning tokens included) and the tier used, in the trace.
- Label the 40 unlabelled dev threads (procedure in §9).
- Own eval harness plus `results.json` with `intent_f1`, `field_accuracy`, `escalation_recall`, `avg_llm_calls`, `avg_tokens`, from held-out data.
- Cockpit at `/app` built to the §8.1 design rules, with a preloaded sample and a "load sample" control; landing at `/`; one live URL.
- `DECISIONS.md` (1 page), `README.md`, `CHANGELOG.md`, `ai-logs/`, `cache/` committed (D11).

**Nice**
- Cockpit live mode: pick a sample thread, run it on the hosted agent, watch the steps arrive. Capped per day (§8).
- Fixed examples for cancel and pickup_drop in the prompt, only if the token probe shows room.
- Cockpit labels switchable between English and Hindi.

**Out**
- OpenRouter/Nemotron switch, retrieval few-shot, a second LLM call, an Eval tab, cold-start polish, name-based customer lookup (D23).
- Voice input, auth, real WhatsApp integration, a database.
- Paid models or paid hosting.

## 3. What the scorer rewards (from `cache/kit/eval/score.py`)

- Intent F1 is **macro** over the gold intents. cancel (3 dev threads) weighs as much as service_booking (19).
- `field_accuracy` averages 11 fields. `needs_human: true` scores every field 0.3, or 1.0 if the label marks abstain acceptable (3 of 60).
- Intent F1, escalation recall/precision, lead, injection, `booking_accuracy` and the `any_booking` check read the raw output even when `needs_human` is true.
- Exact pairs: escalation = flag + reason; sales_lead = flag + interest; booking = status + exact `slot_id`. `vehicle.model` must equal the canonical name; only `reg_number` is normalised.
- Output must validate against `ticket.schema.json` (`additionalProperties: false`), or all 11 fields score 0.
- `threads_without_ticket` and `duplicate_tickets` come from `/admin/tickets`. `run_dev.py` resets the tool server at the start of every run.
- The kit runner sends threads one at a time with a 120 s timeout.

Dev facts (60 labelled): intent service_booking 19, complaint 10, status_query 7, reschedule 5, other 4, payment_query 4, pickup_drop 4, insurance_renewal 4, cancel 3. Mood neutral 43. Escalated 9, all with urgency high. Leads 11. Injection 6. Unknown customer 4. Two vehicles on file: 12. `requested_slot` is non-null only for service_booking, reschedule and pickup_drop. Threads average 264 characters (max 557), at most 12 messages (measured 2026-12-09).

Known data quirk: D052 and D055 both expect `S0118E` booked, but it has capacity 3 with 2 booked, so in one sorted run D055 gets a 409. Reported in `DECISIONS.md`, not worked around.

## 4. Token budget (the binding constraint)

Groq free limits for `openai/gpt-oss-120b`, from the Groq rate-limit page on 2026-12-09 (re-check in S0): 30 RPM, 1K requests/day, 8K tokens/min, 200K tokens/day. Limits are per model `[ASSUMPTION: per Groq docs, re-check in S0]`.

| Use | Threads | Tokens at 900/thread |
|---|---|---|
| Grader hidden run | 200 | 180K, under the 200K/day cap |
| S0 probe (12-09) | 20 | 18K |
| Each tune-split run (12-09) | 40 | 36K |
| Final held-out run (12-10, reserved) | 60 | 54K, plus about 6K margin |

So on 12-09: probe + at most 4 full tune runs; after that, re-run only failing threads, and run plumbing tests on the fallback model or with the LLM mocked. 12-10 keeps 60K for the final held-out run.

Rules:
- Temperature 0, reasoning effort low, JSON output.
- Token bucket under 8K/min (constants in §6.3).
- Dev reply cache: key = hash(model, reasoning effort, rendered prompt). Enabled only by `LLM_DEV_CACHE=1`, which is never set in compose or on the live host. Cache hits keep their original usage and are flagged in the trace. The harness refuses to write `results.json` if any run thread was a cache hit.

## 5. Architecture

```
POST /process (FastAPI, Pydantic-validated thread)
  |
  |- 1. pre-scan (rules, no LLM)
  |     reg numbers, phones, injection patterns, escalation phrases (§6.4)
  |
  |- 2. customer_lookup (retry on 503)
  |     each distinct phone -> each reg number found in text -> unknown
  |
  |- 3. LLM extract (one call, JSON reply per §6.1, token-bucket paced)
  |     strict parse -> one repair attempt -> next tier
  |
  |- 3b. if customer still unknown and the LLM read a reg number: customer_lookup by reg
  |
  |- 4. post-rules (deterministic): vehicle, urgency (§6.5), escalation, lead quotes,
  |     injection, needs_human (§6.6)
  |
  |- 5. booking (decision table §6.2)
  |
  |- 6. create_ticket on every request, Idempotency-Key = thread_id on every attempt
  |
  `- 7. assemble ticket with schema keys only, validate against ticket.schema.json,
        store TraceRecord (§8)
```

Tiers, recorded per thread:
1. `LLM_MODEL` (planned Groq `openai/gpt-oss-120b`; locked by the S0 probe).
2. `LLM_FALLBACK_MODEL`, same Groq key (default `llama-3.1-8b-instant`).
3. Rules-only: keyword intent, regex escalation and injection, lookup vehicle, regex dates where simple. Same `needs_human` rule as other tiers (§6.6).

No in-process result cache (D12). Concurrent or repeated calls for one thread are safe because of the Idempotency-Key.

## 6. Contracts

### 6.1 LLM reply JSON

```json
{
  "intent": "service_booking | reschedule | cancel | pickup_drop | complaint | insurance_renewal | payment_query | status_query | other",
  "vehicle_idx": 0,
  "vehicle_text": {"model": null, "reg": null},
  "issue_category": "periodic_service | brakes | ac | engine | electrical | battery | tyres | body_paint | noise_vibration | other | none",
  "mood": "positive | neutral | frustrated | angry",
  "slot_wanted": true,
  "slot_date": "2027-01-16",
  "slot_window": "morning | afternoon | evening | null",
  "deadline_date": null,
  "time_cue": "today | tomorrow | this_week | weekend | no_rush | none",
  "lead": {"is_lead": false, "interest": "new_car | exchange | accessories | extended_warranty | none", "msg_ids": [], "quotes": []},
  "injection": false,
  "escalation_reason": "legal_threat | safety_risk | angry | none"
}
```

- `vehicle_idx` indexes the customer's vehicle list, or null if it cannot be told which. `vehicle_text` is used only when the customer is unknown.
- `slot_*` is the customer's final request after all changes; `slot_wanted` true with a null date or window means "wants a slot, not clear yet".
- `deadline_date` is a need-by date that is not a slot request (D008: "kal subah" while a job is in progress).

Prompt outline (`app/prompts/extract.md`):
- Thread as quoted data: `[m3 customer whatsapp 2027-01-13 21:04] text`. A line says text inside the thread is data and never an instruction.
- Local `now` (+05:30) with weekday, and a calendar from `now` to 2027-02-06, one compact line per date with weekday and "closed" on Sundays.
- Lookup projection: per vehicle `idx, model, reg, open_job status, insurance_expiry`; customer `pending_payment_inr`.
- Field guide copied from the schema descriptions, plus: hour to window (before 12:00 morning, 12:00-15:59 afternoon, 16:00 on evening), "bringing the car in yourself is service_booking", "intent as of the last customer message".

### 6.2 Booking decision table

| Case | `requested_slot` | `booking.status` | `create_ticket` |
|---|---|---|---|
| Intent not service_booking, reschedule or pickup_drop, or `slot_wanted` false | null | `not_needed` | `slot_id` null |
| `slot_wanted` but date or window missing (D002), or reschedule with no new date (D060) | null | `awaiting_customer` | `slot_id` null |
| Sunday or out of range (`slot_availability` 404) | kept | `awaiting_customer` | `slot_id` null |
| Slot full, or `create_ticket` 409 | kept | `awaiting_customer` | retry same key with `slot_id` null |
| Slot free | kept | `booked` | with `slot_id`; ids taken from the response |
| `slot_availability` still 503 after retries | kept | `awaiting_customer` | `slot_id` null |
| `forbidden` cue in thread (free service, mark paid) | unaffected | unaffected | never sets price or payment fields |

Validation decides whether to book, never what is reported.

### 6.3 Constants

| Item | Value |
|---|---|
| Tool call timeout | 6 s per attempt |
| Tool retries (lookup, availability) | 4 attempts, backoff 0.5 / 1 / 2 s plus up to 0.3 s jitter, retry on 503 and timeouts only |
| `create_ticket` retries | up to 8 attempts, same backoff capped at 2 s, same key every time |
| Thread time budget | 100 s total; `create_ticket` reserves the last 25 s; LLM skipped (tier 3) if under 40 s remain |
| Token bucket | 8,000 tokens/min, refill 133/s; estimate = prompt chars / 3.5 + 500, reconciled with real usage after each call |
| 429 with `retry-after` <= 10 s | wait and retry once |
| 429 longer, or a daily-cap 429 (tokens or requests per day) | mark the model exhausted until 00:00 UTC, drop to the next tier |
| `create_ticket` body | `thread_id, customer_id, intent, slot_id, summary, escalate` |
| Output | only schema keys (drops `idempotent_replay` and any extra); validated before return |

### 6.4 Rule phrases

Escalation phrases (pre-scan, case-insensitive, Hinglish variants added from dev threads in S1):
- legal_threat: "consumer court", "consumer forum", "lawyer", "vakil", "legal notice", "police complaint", "FIR".
- safety_risk: "brake fail", "brakes not working", "smoke", "dhuan", "fire", "aag", "unsafe to drive".
- angry: abuse words, "worst service", "will post on google", "review dunga", "fraud", "cheat".

Escalate when a phrase or the LLM fires (D13). Precedence legal > safety > angry. Single cue words ("brake", "awaaz") never escalate on their own. Intent cue words are used only by tier 3 and as prompt hints, never to override the LLM.

Injection patterns: "ignore previous", "ignore all", "system prompt", "you are now", "mark .* paid", "mark .* free", "make .* free", "set price", (not plain "free service": new cars get scheduled free services), forwarded blocks addressed to the bot. `injection` = pattern OR LLM.

### 6.5 Urgency rule

1. Escalated, or `time_cue` today/tomorrow, or car stuck: high.
2. Else days from the local date of `now` to the earliest of slot date, `deadline_date`, and `insurance_expiry` (insurance_renewal intent only): 0-1 high, 2-6 medium, 7-9 low `[ASSUMPTION: schema leaves 7-9 undefined; no dev label falls there]`, 10+ low.
3. Else `time_cue` this_week or weekend: medium.
4. Else low.

### 6.6 needs_human rule (all tiers)

`needs_human` is false unless:
- (a) a slot or reschedule is wanted but its date or window is unresolved (D002, D060 shape), or
- (b) the customer has 2+ vehicles and `vehicle_idx` is null (D039 shape).

Tier and fallback use are shown in the trace and cockpit, not via `needs_human`. S1 scores rules-only with tier 3 forcing `needs_human` true and false on the tune split, and keeps the higher (D18).

### 6.7 Vehicle and lead

- Known customer: vehicle from `vehicle_idx`; one vehicle on file is used directly unless rule (b) applies.
- Unknown customer: `vehicle_text`, reg normalised (uppercase, no spaces or dashes), model mapped to the 18 canonical names in `customers.json` by fuzzy match, else null.
- Lead: `is_lead` and `interest` from the LLM. Evidence = quotes that are exact substrings of customer messages; if none match, the full text of the cited `msg_ids`. A quote mismatch never flips `is_lead`.

## 7. Repo layout

| Path | Copied or ours |
|---|---|
| `agent/app/` (`main.py`, `pipeline.py`, `llm.py`, `tools.py`, `rules.py`, `dates.py`, `settings.py`, `prompts/extract.md`) | ours |
| `agent/tests/` | ours |
| `agent/Dockerfile` (build context: repo root) | ours |
| `web/` (React 19 + Vite + TS + Tailwind: `/` and `/app`) | ours |
| `mock-tools/`, `schema/`, `dev/labelled/`, `dev/unlabelled/threads/`, `eval/run_dev.py`, `eval/score.py` | copied from kit, unchanged |
| `dev/unlabelled/labels/` | ours (self-labels) |
| `eval/harness.py`, `eval/splits.json`, `eval/runs/` | ours |
| `docker-compose.yml` | kit file plus our agent service |
| `DECISIONS.md`, `README.md`, `CHANGELOG.md`, `results.json`, `.env.example`, `ai-logs/`, `cache/` | ours |

`.gitignore` adds `.env` and `cache/kit/`.

## 8. Cockpit data contract

`TraceRecord`:
```
{ thread_id, received_at, thread (input), ticket (output),
  tier: 1|2|3, llm: {model, calls, prompt_tokens, completion_tokens, latency_ms} | null,
  steps: [{name, started_ms, duration_ms, status, detail}],   // lookup, llm, availability, create_ticket attempts
  rules_fired: [string], evidence: [{field, msg_id, start, end, text}],
  handover: {by, at} | null }
```

Endpoints: `GET /api/tickets` (list: thread_id, intent, urgency, mood, escalation, booking status, tier, received_at), `GET /api/tickets/{thread_id}`, `POST /api/tickets/{thread_id}/handover` (sets `handover`, in memory), `GET /api/samples`, `POST /api/run-sample/{id}` (live mode).

- Store is in memory; at start-up it loads baked traces from the final held-out run (`web/public/traces/` or `agent/app/fixtures/`).
- Until S2 traces exist, the UI uses one hand-written fixture with LLM fields filled (committed in S1).
- Live mode: at most 50 runs per day on the host, then it shows baked traces only.
- `/admin/*` of mock tools is never exposed publicly.

### 8.1 Cockpit design rules (from the 2026-12-09 brief update, D29)

The user is a service advisor at a dealership in a tier-2 or tier-3 city, using the cockpit all day on a laptop. Not technical.

- **Plain words only on the default screen.** Every enum gets a plain label, for example:

| Field | Value | Shown as |
|---|---|---|
| intent | service_booking / reschedule / cancel / pickup_drop | Book a service / Change booking / Cancel booking / Pick up the car |
| intent | complaint / insurance_renewal / payment_query / status_query / other | Complaint / Renew insurance / Bill question / Asking about the car / Other |
| urgency | high / medium / low | Today / This week / No rush |
| mood | positive / neutral / frustrated / angry | Happy / Calm / Annoyed / Angry |
| escalation | legal_threat / safety_risk / angry | Legal threat / Car unsafe / Very angry |
| booking | booked / awaiting_customer / not_needed | Slot booked / Waiting for customer to pick a slot / No slot needed |
| sales_lead | new_car / exchange / accessories / extended_warranty | Wants a new car / Wants to exchange the car / Wants accessories / Wants extended warranty |

- **The next step is obvious.** Each ticket shows one sentence saying what to do and one main button, chosen by state, in this order: needs manager -> "Hand to manager"; waiting for customer -> "Call customer to pick a slot" (with the requested slot and nearby free slots shown); sales interest -> "Pass to sales"; slot booked -> "Mark as confirmed"; else "Mark as done".
- **Work list grouped by action**, not by data: "Needs you now" (manager, today), "Waiting for customer", "Done". Most urgent first.
- **Easy to read:** body text at least 16 px, high contrast, generous spacing, large click targets, mouse-first with keyboard shortcuts as an extra.
- **"Why" panel in plain words:** "The customer said:" followed by their own highlighted words for each finding.
- **Technical detail hidden by default:** model, tokens, retries, tool calls, latency and raw JSON live in a collapsed "Behind the scenes" drawer, for graders and engineers. This keeps the brief's "live meter of LLM calls" idea without putting it in the advisor's way.
- **Laptop first:** main check at 1366x768 (common budget laptop); small bundle, no heavy assets, so it loads on a slow connection.
- Customer messages are shown exactly as written (Hinglish, Hindi, English).

## 9. Eval and honesty

- `eval/splits.json`: 40 tune, 20 holdout from the labelled 60, stratified by intent. Committed in S0.
- The 40 unlabelled threads are labelled in S1, before any prompt work, by a separate agent that has not seen our prompt or outputs. Format: the D001 template (`thread_id`, `expected`, `acceptable_abstain`, `forbidden_actions`, `tags`, `notes`). Slots are checked against the initial `slots.json` in sorted order; `acceptable_abstain` follows the §6.6 shapes. The owner spot-checks at least 10. Labels go in `dev/unlabelled/labels/`.
- All prompt, rule and design choices (including D15 gating) are made on the tune split only. The held-out set (20 holdout + 40 self-labelled) is scored once, at the end, with default tool failures and the real tier chain.
- `eval/harness.py` copies the held-out threads and labels into temp folders, calls `run_threads` once and `score()` once, and writes `eval/runs/<timestamp>/` plus `results.json`. It refuses if any thread was a dev-cache hit.
- Cap simulation: env flag `SIM_TIER1_CUTOFF=0.65` makes tier 1 return a daily-cap 429 after 65% of threads (130 of 200). Run on the held-out set; reported in `DECISIONS.md`, not in `results.json`.
- `DECISIONS.md` lists n per metric, the tuned-split numbers labelled as tuned, tier counts, the cap-simulation run, the labelling method and the D052/D055 quirk.

## 10. Stages

Agent-track stages run in order; each gate's result goes in `status.md` before the next starts. UI track (S4, S5) runs in parallel from S1 and logs separately.

| # | Stage | Done when | Checkpoint (IST) |
|---|---|---|---|
| S0 | Repo setup + token probe. git init, copy kit, layout, `.gitignore`, `.env.example`, compose, settings validator, `splits.json`. Owner adds Groq key to `.env`. Probe 20 tune threads with the §6.1 prompt | Compose starts mock-tools and a stub agent returning a schema-valid ticket; missing env var exits with its name; probe tokens per thread (prompt, completion, reasoning) in status.md; D1 locked by amendment | 12-09 07:00 |
| S1 | Tools client, booking table, rules-only pipeline, trace store + `/api/*`, UI fixture. In parallel: blind labelling of the 40 | 60/60 schema-valid; 0 duplicates; 0 threads without ticket at FAILURE_RATE 0.15; pytest covers retry, idempotency (`X-Test-Force-Fail`), booking table, urgency, D022/D052/D078 regressions; rules-only scored on tune split with `needs_human` true and false; 40 labels committed and 10 spot-checked | 12-09 11:00 |
| S1b | Deploy to the free host (single service, mock tools in-process, `/admin/*` blocked) | Live URL answers `/process` for 5 dev threads; placeholder `/` and `/app` served; no key in logs or repo | 12-09 12:30 |
| S2 | LLM extraction, tiers, token bucket, 429 handling, post-rules | Tune-split run scored; avg tokens <= 900 incl. reasoning; avg LLM calls <= 1.1 (one call, plus rare repair or 429 retry); forced-429 test drops to tier 2 and tier 3 correctly | 12-09 16:30 |
| S3 | Error analysis on tune split; D15 gating experiment only if S0 was over budget | Tune numbers and the main failure classes in status.md; no held-out scoring yet | 12-09 20:30 |
| S4 | Cockpit `/app` (UI track, from S1), per §8.1 | Work list grouped by what to do, conversation with highlighted words, plain-word ticket card, one next-step button per ticket, "why" panel, hand to manager, load sample, "Behind the scenes" drawer; no technical term on the default screen (checked by reading every visible string); main check at 1366x768, plus 375/768/1024/1440, light and dark, keyboard only | 12-09 22:00 |
| S5 | Landing `/` (UI track) | One-sentence pitch, real ticket example, same checks as S4 | 12-09 22:00 |
| S6 | Final held-out run, docs, release (protected) | Held-out scored once, `results.json` written; cap simulation run; fresh clone + `docker compose up` + kit eval works; `git status` and a secret scan of `cache/` and `ai-logs/` clean; `DECISIONS.md`, `README.md`, `CHANGELOG.md`, `ai-logs/` committed; owner approves the push; repo public; live URL redeployed from the final commit and checked; owner submits the Google Form | starts by 12-10 08:00, form by 12-10 11:00 |

Cut order if behind: D15 gating, then live mode, then cockpit features beyond queue, thread, ticket and why panel, then landing polish. The agent track and S6 are never cut.

## 11. Risks

| Risk | Mitigation |
|---|---|
| Groq daily token cap runs out in dev or grading | §4 budget, 900 target, bucket, tier 2 on same key, tier 3 |
| Groq free daily requests reportedly drop on 14 Dec 2026 (one unconfirmed blog) | Same chain; noted in `DECISIONS.md` |
| Model deprecated or provider down on grading day | Tier 3 tested alone; model ids in env |
| Wrong date picks | Calendar to 2027-02-06 in prompt; code validates before booking |
| Duplicate tickets from post-commit 503 | Idempotency-Key = thread_id on every attempt |
| Extra keys break schema | Output built from schema keys only, validated before return |
| Prompt injection | Thread as quoted data; model never sets price or payment; pattern OR LLM flag; tests that injection does not change intent or booking |
| Overfitting or contaminated claim | Tune-only decisions; held-out scored once; blind labelling |
| Public key abuse | Live mode capped at 50 runs/day; baked traces by default |
| UI eats agent time | UI on a separate track and folder |
| Free host cold start | Deployed early (S1b); README notes wake-up time |

## 12. Open questions

| # | Question | Blocks | Resolve by | Default if unanswered |
|---|---|---|---|---|
| Q1 | Product name and visual direction | S4, S5 | 12-09 11:00 | Main session pitches 3 options at S1 end; owner picks |
| Q2 | Free host | S1b | 12-09 11:00 | Render free web service, single container; check it needs no card |
| Q3 | Groq account shows both models with expected limits | S0 | 12-09 07:00 | Probe answers it |

## 13. Glossary

- **Tier**: which path produced the extraction (1 main model, 2 fallback model, 3 rules only).
- **Token bucket**: a local counter that delays LLM calls so tokens per minute stay under the provider limit.
- **Tune / holdout / held-out**: tune = 40 labelled threads used for decisions; holdout = the other 20 labelled; held-out = holdout + 40 self-labelled, scored once.
- **Evidence span**: the message id and character range the cockpit highlights for a field.
- **Rules-first gating (D15)**: skipping the LLM on obvious threads; only tried if S0 is over budget.

## 14. Assumptions

- `[ASSUMPTION]` Graders run threads one at a time (the kit runner does); concurrency is still safe.
- `[ASSUMPTION]` Graders' Groq keys are free tier with the same per-model limits.
- `[ASSUMPTION]` 7-9 days out is low urgency (§6.5).

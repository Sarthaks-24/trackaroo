# Changelog

## v1 (unreleased until S6, planned 2026-12-10)

First version of the Service Desk Agent, cockpit and landing page.

### What it does

- `POST /process` takes one thread and returns one ticket that validates against `schema/ticket.schema.json`.
- One LLM call per thread (Groq `openai/gpt-oss-120b`), with a fallback model (`openai/gpt-oss-20b`) and a rules-only tier when both models fail or hit their daily cap.
- Code owns the rule-shaped fields: customer lookup, vehicle, urgency, escalation, lead evidence, booking and `needs_human`.
- Books a slot with the kit tools, retries 503s, and creates exactly one ticket per thread with `Idempotency-Key` set to the thread id.
- Flags prompt injection and does not obey it.
- A paced token bucket keeps calls under 8,000 tokens per minute. A daily-cap 429 skips that model until 00:00 UTC.
- Advisor cockpit at `/app` in plain words, with a "Behind the scenes" drawer. Landing page at `/`.
- Single-container deploy for Render (`render.yaml`) and a two-service `docker compose up`.
- Own split of the labelled threads (40 tune, 20 holdout) and 40 self-written labels for the unlabelled threads.

### Measured so far (tune split, 40 threads, prompt tuned on it, 15% tool failures)

| Metric | S2 run | S3 run 1 |
|---|---|---|
| intent_f1 | 0.735 | 0.817 |
| field_accuracy | 0.883 | 0.887 |
| escalation_recall | 1.000 | 1.000 |
| avg_llm_calls | 1.000 | 0.975 |
| avg_tokens | 1104.5 | 1187.8 |
| duplicate_tickets | 0 | 0 |
| threads_without_ticket | 0 | 0 |

Held-out numbers (60 threads, 15% tool failures, all on tier 1): intent_f1 0.903, field_accuracy 0.943, escalation_recall 0.857 (6 of 7), avg_llm_calls 1.0, avg_tokens 1243. Injection detection was 1 of 3. Cap simulation: a real Groq daily cap hit after 7 threads, so 53 of 60 ran on tier 2 (intent_f1 0.812, field_accuracy 0.912).

### Known limits

- Tokens per thread are about 1,100 to 1,190, above the 900 goal. A 200-thread run can exceed Groq's 200K tokens per day, and the last threads then use tier 2 or tier 3.
- Tier 3 (rules only) is weak: intent_f1 0.651 on the tune split.
- Intent errors remain on reschedule vs new booking and on complaints, issue_category and urgency.
- D052 and D055 both expect slot `S0118E`, which has one seat left.
- Traces and handovers are kept in memory and are lost on restart. Done, Confirmed, Pass to sales and Call customer are browser-only.
- The cockpit labels switch between English and Hindi (Devanagari). The landing page is English only. Hindi copy was written by the AI and has not been reviewed by a Hindi speaker.
- Not tested: a real Render deploy, a real phone, Safari, Firefox, a screen reader.

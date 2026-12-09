# Raw findings: comprehension, naive reader (egm-comprehension)

Status: completed. Read-only.

Synthesizer verification notes:
- Every quote was checked against PLAN.md revision 1 and matches.
- The arithmetic "200K/900 is about 222, 200K/1,000 = 200, so 130 only fits about 1,500 tokens/thread" is correct (200K/1,500 is about 133).
- Finding 5, misreading 2: whether the server replays a stored 409 is settled by the kit. app.py returns 409 before writing IDEM, so a retry with the same key and no slot creates a fresh ticket (verified by the codebase-details reviewer and by me).

---

Review of E:\Trackaroo\cache\v1\PLAN.md (revision 1). Persona: Comprehension (naive reader), REVIEW mode. I read the persona file, PLAN.md, decisions.md, and the kit's BRIEF.md, README.md, score.py and ticket.schema.json, but only to check what terms mean. Nothing was modified.

**What this proposes**
The plan is to build a FastAPI agent, run with Docker Compose, that turns one customer message thread into one ticket. It runs as a 7-step pipeline: regex and keyword pre-scan, customer lookup, one LLM extraction call, deterministic post-rules, slot booking, an idempotent `create_ticket`, then schema validation. When the primary Groq model is unavailable it falls back to a smaller Groq model, and then to a rules-only mode that flags `needs_human`. It also covers a React cockpit and landing page, and an eval setup that reports only held-out numbers. All of it is planned around a 200K tokens/day free-tier cap.

**How the existing system works, per this document**
The kit has mock tools (customer lookup, slot availability, create_ticket). They take 1-3 s per call and return 503 about 15% of the time, sometimes after the ticket is already saved. The kit scorer computes macro intent F1, field accuracy (`needs_human` drops every field to 0.3), and escalation, lead and injection counts from the raw output, plus duplicates and missing tickets taken from the tool server. The runner sends threads one at a time with a 120 s timeout. My paraphrase is consistent with the kit, but I had to read the kit README to learn that booking actually happens inside `create_ticket`. The plan does not say so (see finding 5).

**Findings**

1. **Blocker: "cut off at thread 130" and "simulated cap-exhausted run".** Plan text: "a simulated run where the primary model is cut off at thread 130" (§8); "simulated cap-exhausted run scored" (S3 gate).
   - Misreading: the held-out set is 60 threads, so "thread 130" cannot happen in any run the plan defines. A reader will guess it means 130 of the 200 hidden threads, but how a 200-thread run is built from 60 threads is never stated. 130 is also not derived: 200K/900 is about 222 and 200K/1,000 = 200, so 130 only fits about 1,500 tokens/thread. It is also unclear whether the §8 run and the S3 run are the same run, and what happens after the cutoff (tier 2, or rules-only?).
   - Fix: "Cap simulation: replay the 60 held-out threads, forcing tier 1 to return a daily-cap 429 after the first 65% of threads (about 130/200 at the measured S0 average); tier 2 stays live; report scores and tier counts."

2. **Major: "drop a tier" (and "tier") used before it is defined, and the scope of the drop is unclear.** Plan text: "429s that still happen use `retry-after` when short, else drop a tier" (§4). Tiers are only defined later, in §5.
   - Misreading: "drop a tier" could mean this thread only or the rest of the run. "Short" has no threshold. The plan also does not distinguish a per-minute 429 (wait it out) from a daily-cap 429 (never recovers today).
   - Fix: "Tier = position in the §5 fallback chain. If `retry-after` <= N s, wait and retry; otherwise this thread uses the next tier. A daily-cap 429 marks the model exhausted for the rest of the process."

3. **Major: the 900 vs 1,000 token targets and "avg calls <= 1.1".** Plan text: "Average must stay under 1,000 tokens per thread, reasoning included. Target 900" (§4); "avg tokens <= 1,000 including reasoning; avg calls <= 1.1" (S2 gate).
   - Misreading: an implementer will tune to the 1,000 gate, not the 900 target. The 900 is presumably a 10% margin, but the plan never says that. "1.1 calls" contradicts "one LLM call per thread" unless retries or fallback calls count as calls, which is not stated. It is also not stated whether `usage` counts tokens from failed or 429'd attempts and from the fallback model.
   - Fix: "900 = design target, 1,000 = hard fail (10% margin against the 200K/day cap). Calls and tokens count every LLM HTTP attempt, including retries and tier 2; the 0.1 headroom is for 429 retries."

4. **Major: "Held-out (20 + 40)" is unclear operationally, and the gating experiment conflicts with "never tuned on".** Plan text: "results.json holds the held-out numbers (20 + 40 = 60 threads never tuned on)" (§8); "Prompt and rule changes come from tune failures only" (§8); "rules-first gating experiment" (S3), which D15 keeps "only if held-out accuracy holds".
   - Misreading 1: one pooled 60-thread run, or two runs averaged? The plan never states that dev = 60 labelled + 40 unlabelled = 100 threads.
   - Misreading 2: once a design choice is accepted or rejected based on the held-out score, the held-out set has been used for tuning. An interviewer will catch this.
   - Fix: "One pooled run over the 60 held-out threads (20 from the stratified split + 40 self-labelled) produces results.json. Gating is decided on the tune split; the held-out set is scored once, at the end."

5. **Major: booking step vs create_ticket step, "409 on create", and "window known".** Plan text: "slot asked + valid date + window known -> slot_availability -> free? book : awaiting_customer / 409 on create -> awaiting_customer, ticket without slot" (step 5) followed by "6. create_ticket on every request (Idempotency-Key = thread_id on every attempt...)".
   - Misreading 1: a reader assumes a separate "book" call exists. Per the kit README, booking is done by passing `slot_id` to `create_ticket`, and "create" in "409 on create" means `create_ticket`. So steps 5 and 6 are the same call.
   - Misreading 2: after a 409, the plan sends a second, different `create_ticket` body under the same Idempotency-Key. Whether the server replays the stored 409 is not addressed.
   - Misreading 3: "window" (morning/afternoon/evening) and "slot range" (the mock server's bookable dates, which return 404 `out_of_range`) are undefined. When the window is unknown, the schema requires `window` in `requested_slot`, and the plan does not say whether to emit `requested_slot: null` or call availability without a window.
   - Fix: "Booking = `create_ticket` with `slot_id`. On 409, retry once with `slot_id: null` [same/different key: state which]. Window = morning/afternoon/evening; if it is missing, status is `awaiting_customer` and requested_slot = ...."

6. **Major: the dev LLM reply cache vs "no result cache".** Plan text: "no in-process result cache" (step 6, D12) versus "dev runs cache LLM replies by thread hash on disk" (§9).
   - Misreading: these read as contradicting each other. A reply served from the cache costs 0 tokens, so if the held-out runs use it, the `avg_tokens` in results.json is understated. That undercuts the honesty points.
   - Fix: "The on-disk LLM reply cache is a dev-only flag, off in Docker and in all runs reported in results.json. It never skips `create_ticket`."

7. **Major: the time budget runs out before a ticket exists.** Plan text: "retry until ok or time budget spent" (step 6); "Time budget per thread: 100 s hard stop" (§5).
   - Misreading: this conflicts with "Exactly one `create_ticket` per thread, every thread" (§2). The plan says nothing about what `/process` returns or does when 100 s pass with no ticket. It also does not say whether the LLM step stops early to leave time for `create_ticket`.
   - Fix: "Reserve the last X s of the budget for `create_ticket`. Skip the LLM (go to rules-only) if less than Y s remain. If `create_ticket` still fails, return the ticket with `ticket_id: null`, `needs_human: true`."

8. **Major: "rules-first gating" and "evidence spans" are undefined in the plan.** Plan text: "rules-first gating experiment" (S3); "evidence spans" (step 3 output, the trace, and the cockpit's "highlighted fields").
   - Misreading: a coding agent without decisions.md has no way to know that gating means "skip the LLM on obvious threads" (that definition is only in D15). "Evidence spans" could mean character offsets or quoted substrings, and the plan does not say whether they are validated the way lead quotes are.
   - Fix: "Rules-first gating = skip the LLM when pre-scan alone fixes intent with high confidence (criteria TBD in S3). Evidence span = `{field, quote}`, where the quote is an exact substring of a message, used for UI highlighting and dropped if it does not match."

9. **Minor: the token bucket has no parameters.** Plan text: "A token bucket paces calls under 8K/min" (§4); "the only shared state is the token bucket" (§5).
   - Misreading: capacity, refill rate, and how a call is charged before reasoning tokens are known are all unstated. So is whether there is one bucket or one per model, given that "Groq limits are per model". The 30 RPM limit from D1 is missing from the §4 table.
   - Fix: "One bucket per model: capacity 8,000, refill 8,000/60 s. Debit the estimated prompt tokens plus `max_tokens` before the call and refund the difference afterwards. Also cap at 30 RPM."

10. **Minor: "vehicle index", "recall bias", "best-guess fields", "lead + quotes", "usage", "D11/D1".**
    - "vehicle index": index into which list, 0- or 1-based, and what value when the customer is unknown? Fix: "0-based index into `customer_lookup` vehicles, null if none or unclear."
    - "precedence legal > safety > angry (recall bias)": a reader may think precedence decides whether to escalate. Fix: "Escalate if either the rules or the LLM fires (recall bias). Precedence only picks the single reason."
    - "best-guess fields filled": for fields rules cannot derive (mood, issue), the plan does not say what goes in. Fix: list the defaults (e.g. mood `neutral`, issue `other`).
    - "lead quotes must be exact substrings": substrings of what? Fix: "of a customer message's text."
    - "Honest `usage`": the response field and its keys are not named. Fix: name the keys (`llm_calls`, `prompt_tokens`, `completion_tokens`).
    - "D11", "D1 locked by amendment", council file: these refer to decisions.md without linking it. Fix: add "D#/A# = rows in `cache/v1/decisions.md`" once, near the top.

The ordering above is by impact. Findings 1, 4 and 6 bear directly on the 15 honesty points and are the ones an interviewer is most likely to probe.

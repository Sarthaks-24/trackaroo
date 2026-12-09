# Council verdict: v1 plan review (chairman synthesis)

## Where the Council Agrees

- **The architecture is sound.** Rules pre-scan, one LLM extract, deterministic post-rules, then booking and a single `create_ticket`. No advisor wants it rebuilt.
- **The token budget is the real threat, not accuracy tuning.** Four of five advisors, and every peer review, flag that 200 threads at about 1.5k tokens is roughly 300K tokens, while gpt-oss-120b allows 200K/day and 8K/min. The grader's run hits the cap around thread 130 and drops to the 8B model or rules-only. Your tuning never measured that mix.
- **results.json is pointed at the wrong number.** PLAN §7 reports the full-60 run, and 40 of those threads are the tune split. The grader compares that claim with the hidden set, so the inflated claim costs honesty points.
- **A 20-thread holdout is noise** (about 3 escalations, 1-2 injections). Labelling the 40 unlabelled threads should move from "nice" to "must".
- **Exact-match fields matter.** Checked in score.py: escalation needs flag plus `reason`, sales_lead needs flag plus `interest`, booking needs status plus `slot_id`. Macro F1 gives cancel (3) and pickup_drop (4) the same weight as service_booking (19).
- **Deploy early**, not at S6.

## Where the Council Clashes

- **Spend tokens or save them.** The Expansionist wants retrieval few-shot and a second call. All five reviews name this the biggest blind spot, because it ignores the 8K TPM and 200K TPD caps. Verdict: save. Spend tokens only after a measured probe shows headroom.
- **UI hours.** First Principles wants the UI scope cut. The Outsider says 25 points on 6 hours is already thin. Verdict: keep about 6 hours and build one excellent cockpit screen with a "load sample" button. Skip the Expansionist's Eval tab.
- **Which model.** The Executor suggests Gemini Flash or llama-3.3-70b. Review 5 says "same models" forces gpt-oss. Both are premature. Nothing is locked until you submit, but the choice must be final and documented before the deadline. Decide from measured tokens per thread, not from reputation.

## Blind Spots the Council Caught

- **Duplicate tickets are already handled.** Reviews 2, 3 and 5 say nobody covered idempotency after a post-commit failure. They are wrong: PLAN §4 step 6 and §8 already send `Idempotency-Key = thread_id` on every attempt.
- **The result cache is a real bug (Contrarian).** The in-process `/process` cache returns a stored ticket without calling `create_ticket`. If the grader runs `/admin/reset` and re-runs while the agent stays up, every cached thread scores as "without ticket". Always call `create_ticket`, which is safe because of the key, or drop the cache.
- **`needs_human` does not hide the other scores.** In score.py, intent F1, escalation recall, lead and injection still read the raw output. A rules-only fallback must still fill in its best-guess intent, escalate flag and injection flag.
- **Escalation recall is asymmetric.** A false positive costs one field. A miss costs recall. When a rule fires, escalate.
- **The fallback env var.** README names only `LLM_PROVIDER`, `LLM_MODEL` and `LLM_API_KEY`. `LLM_FALLBACK_MODEL` needs a default in code, because graders may not set it. Any fallback to another provider would need a key they will not have.
- **Invalid suggestion:** batching several threads per call (review 1). `/process` takes one thread and the runner is serial.

## The Recommendation

- **Make tokens smaller before adding anything:** drop the 21-day calendar table and resolve dates in code, trim the output schema, reasoning effort low and temperature 0, target 900 tokens or fewer per thread, reasoning included.
- **Rules-first gating.** Threads with an obvious intent and no escalation, lead or injection signal skip the LLM.
- **Pace with a token bucket**, not by reacting to 429s. Count fallback tiers per thread.
- **Honesty:** results.json carries the holdout plus labelled-40 numbers, measured with tool failures on and the real fallback chain. DECISIONS.md states n per metric, the tuned-60 number labelled as tuned, and tier counts. Also report a simulated "cap exhausted at thread 130" run.
- **Time:** S2+S3 get 8 hours, including about 1 hour to label the 40. Deploy right after S1. UI runs in parallel, about 6 hours. Protect the last 3 hours for a fresh-clone `docker compose up`, README and ai-logs.
- **Cut:** the Nemotron switch, the "waking up" polish, the Eval tab and retrieval few-shot. A few fixed examples for cancel and pickup_drop are fine if the token budget allows.
- **Interview:** keep every layer small enough to explain line by line.

## The One Thing to Do First

- Run a 20-thread token probe on Groq gpt-oss-120b (reasoning low) with a draft prompt. Log prompt, completion and reasoning tokens per thread. If average x 200 fits under 200K with margin, keep it; if not, shrink the prompt or measure alternatives the same way. Lock D1 with that measurement before writing S2.

## Main-session notes on the verdict (2026-12-09)

- Verified in `score.py`: intent F1, escalation and lead counts read the raw output even when `needs_human` is true. Verified: result-cache bug is real.
- Partly disagree with "drop the calendar table": a 14-day compact table is about 100 tokens and makes date picks a lookup. Kept, trimmed, and its cost is measured in the probe. Resolving Hinglish date phrases fully in code is a bigger and riskier job.
- Rules-first gating (skip the LLM on obvious threads) is accepted as an S3 experiment, not a default, because rule-only intent is likely weaker on Hinglish. Kept only if it holds accuracy on held-out data.

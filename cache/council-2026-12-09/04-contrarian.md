# The Contrarian

Four things in the plan look likely to cost points.

1. The fallback chain can cost accuracy without anyone noticing (PLAN §4, D2).
- gpt-oss-120b has an 8K TPM cap and counts reasoning tokens. A 1.5k-token prompt plus reasoning gives about 3 to 5 threads a minute.
- The grader runs 200 threads on its own free keys, and the 200K/day cap works out to about 1,000 tokens per thread. A 21-day calendar table, a vehicle list and an 8B fallback will push past that.
- When 429s start, a large share of the 200 threads silently drop to llama-8b or to rules-only with needs_human: true. score.py gives that 0.3 on every field, which beats being wrong but is still far below a correct answer.
- Measure real tokens per thread, reasoning included, in S2. If the average is over about 900, shrink the calendar and cut the output schema.
- Pace requests with a token-bucket limiter instead of reacting to 429s.
- In results.json, report how many threads used each fallback tier.

2. The holdout is too small to be honest (§7).
- Twenty threads contain about 3 escalations, about 4 leads and 1 or 2 injections, so the holdout numbers are noise.
- results.json reports the full-60 run, which includes the tuned 40. That is the contamination the honesty score punishes.
- Put the holdout number in results.json with its n and a confidence interval, and label the 60-thread number as tuned.
- Label the 40 unlabelled threads. That is a bigger honesty win than any prompt tuning.

3. The scoring detail the plan doesn't plan for is exact-match.
- Escalation needs the exact reason, not just the flag. Booking needs the exact slot_id.
- Escalation recall is only about 9 positives. Bias toward escalating when a rule fires, since a false positive costs one field but a miss costs recall.
- Macro F1 over classes of 3 and 4 threads means one wrong cancel thread moves the score a lot. Write explicit rules for cancel and pickup_drop.

4. The result cache hides real behaviour (§4 step 0). Returning a stored ticket for a repeated thread_id is fine for idempotency. But if the grader re-runs after a crash, or the hosted mock tools persist state between runs, you will get stale tickets or phantom dupes. Key the cache on thread hash and run id, and expose a reset.

Time split: the 3 h for S3 is thin for the 30-point item, while 6 h on UI and landing is reasonable. The 16 h of buffer should go to S3. Also test the hosted deploy with a 200-thread soak, not just the 60.

# Anonymized responses for peer review

## Response A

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

## Response B

**Verdict: the architecture is sound and the schedule is realistic. The model and token budget is the one thing that can sink the plan.**

1. **Token arithmetic fails on the grader's run (PLAN §3, §8, D1, D4).** The plan targets 1.5k tokens per thread. gpt-oss-120b has a 200K TPD cap, so that is about 133 threads. The hidden set has 200 threads, which need about 300K tokens, and reasoning tokens make it worse. The plan adds an 8K TPM cap, about 5 threads a minute, so a full run takes about 40 minutes. The grader will most likely hit the TPD wall around thread 130 and fall to llama-3.1-8b. Your tuning never saw that mix, so the measured-versus-claimed gap grows. Before S2, run 20 threads on gpt-oss and read the real tokens per thread. Then pick the primary model from that number. Options are Gemini Flash on the free tier, or llama-3.3-70b. Check Gemini's current RPD first, because it has been cut before.
2. **Fix the fallback and report it.** Report two numbers: all-primary, and primary until the cap then the 8B fallback. Score the fallback path on the holdout too, and put both in DECISIONS.md. The "same models you chose" clause means `LLM_FALLBACK_MODEL` must be in `.env.example` and in the README.
3. **The 20-thread holdout is too small.** Intent F1 is macro over 9 classes, and some classes will have 1 or 2 holdout threads. Better to run 3-fold cross-validation over the 60 and report the mean. Alternatively, label the 40 unlabelled threads first (about 1 h). That gives you 40 clean held-out threads, which is much stronger evidence for the 15 honesty points.
4. **Time split.** Budget S2+S3 at 8 h, not 6. Booking logic (reschedule, two vehicles, the 409 path, `slot_id` exactness) will eat the time. Cut S4 to 3 h by prioritising the queue, the highlights and the why panel. Run the UI in parallel from hour 1, as the plan says.
5. **Risk the plan underplays: hosted mock tools on Render free.** Cold starts and 503s stack on top of each other. Deploy at S1, not S6, and run the full dev eval against the live URL once.
6. **Next hour:** `git init`, copy the kit, run the 5-thread token-measurement probe on Groq. That one probe decides D1.

## Response C

**The plan under-spends where the points are.** It optimises the 5-point efficiency axis (1 call, under 1.5k tokens) and leaves slack on the 30-point accuracy axis. The brief allows 3 calls and 4k tokens per thread on average.

1. **Use the token headroom for retrieval few-shot.** Pull the 3-4 nearest labelled dev threads (embedding or BM25) into the prompt, with their expected JSON. The hidden 200 threads almost certainly come from the same generator as the 60. In-distribution examples are the cheapest accuracy gain available, especially for the exact-match fields in `score.py`: escalation reason, sales_lead interest, and issue_category taxonomy. Escalation and lead each need both the flag and the reason or interest to match. Examples teach those enum conventions better than prose instructions.
2. **Add a second, conditional call.** Run a verifier or repair pass only when post-rules disagree with the LLM, for example a lead without a quote or an escalation without a trigger. That averages about 1.3 calls and still beats the 3-call target. It also reduces how often `needs_human` fires, which costs 0.7 per field.
3. **Treat macro F1 as the lever.** Cancel (3 threads) and pickup_drop (4 threads) each weigh the same as service_booking (19). Write targeted rules and examples for the rare intents, not for the bulk.
4. **Make honesty a product feature.** The 15 honesty points and 15 UI points can feed each other. Put an Eval tab in the cockpit showing tune vs holdout, per-field accuracy, run history from `eval/runs/`, and a live failure-rate toggle. An interviewer who sees the gap displayed, not just claimed, will give you the honesty marks.
5. **Grow the eval set.** Labelling the 40 unlabelled threads is the biggest strategic upside. It takes the holdout from 20 to 60 and gives you a real overfit measure. Promote it from "nice" to "must".
6. **Show the flaky tools.** The cockpit trace of 503s, retries and the idempotency key is a distinctive demo of the robustness score. Make it the landing page hero, with a real recorded trace.

Cut the Nemotron switch and the "waking up" polish. Spend those hours on 1-3 instead.

## Response D

Outsider view: the plan is solid on the agent and thin on everything a stranger judges first.

1. Curse of knowledge in the grading story. Graders run 200 threads with THEIR Groq key. Free gpt-oss-120b allows 200K tokens/day and 8K tokens/min. At about 1.5K tokens per thread that is roughly 133 threads/day, and 8K TPM means about 5 threads/min, so 200 threads take 40+ minutes. The 1K RPD is fine, but the token cap is not. Dev runs also burn the same cap. The plan notes a fallback but never computes this. Do the math in DECISIONS.md with a measured tokens/thread. A grader hitting a 429 wall and getting needs_human tickets for 70 threads sees an agent that "doesn't work". Consider making the fallback model do the easy threads on purpose (rules-first, LLM only when ambiguous) so the main model's budget stretches.
2. Needs_human at 0.3 per field is a trap if the fallback triggers often. Rules-only fallback should still fill fields well (intent keywords, urgency, escalation regex), not just abstain.
3. Escalation recall and the 9 intent macro F1 are the biggest accuracy levers. Intent definitions are subtle ("as of the LAST message", pickup vs self-drop-in). Put the schema's field descriptions verbatim into the prompt with 3-4 few-shot examples from the tune split. The plan's prompt is under-specified.
4. Honesty: report the HOLDOUT number as results.json, not the full-60 number. A 20-thread holdout is noisy (escalation about 3 positives). Say so with the counts. Report avg_tokens from the grader-like conditions, including retries.
5. UI scope is the risk. 15+10 points equals the accuracy weight, but only 6 of 33 hours are budgeted. Landing page for a dealership owner must say in one sentence what it does and show a real ticket example. Cockpit first screen must be self-explanatory with a preloaded demo thread, since a grader will not know to paste Hinglish. Add a "load sample" button. Hosting cold start (Render free sleeps) would make the grader's first impression a blank page, so a keep-alive ping or a static fallback is needed.
6. Sleep: 17h planned in 33h is fine, but protect the last 3 hours for README, ai-logs export and a fresh-clone docker compose test. Nobody has verified compose works from a clean machine.

## Response E

You're asking "which model and how many stages?" The real question is where the 100 points sit and what order protects them. About 55 are not accuracy (UI 25, honesty 15, robustness 15) and 30 are accuracy. The plan spends its design effort on the 30 and treats the rest as a schedule line.

1. Honesty (15) is cheap, and the plan under-uses it. The grader compares your claimed numbers with the numbers it measures on its own 200 threads. Report 60-thread numbers that were tuned on 40 of those threads and the claim will be inflated. So `results.json` must carry the holdout (20) numbers, or numbers from cross-validated runs, not the full-60 run (PLAN §7 has this backwards). Also give `avg_tokens` and `avg_llm_calls` from a run with the real fallback chain. A conservative, correct claim is worth more than a high one.
2. Escalation and injection logic live in `score.py`, so make them deterministic. The `escalation` field needs both `escalate` and the exact `reason`, and `sales_lead` needs both `is_lead` and `interest`. Read the schema enums and nail those pairs with rules plus few-shot examples. Escalation recall is a named metric, so favour recall over precision there.
3. Abstain math matters. `needs_human: true` scores 0.3 per field, but a wrong confident answer scores 0. Abstain at a calibrated confidence, not only on LLM failure (PLAN §3). An LLM-down thread should abstain, not guess.
4. The 8K tokens/min limit, not the 200K/day, is the binding constraint. A 1.5k-token call allows about 5 calls a minute. The kit runner is serial with a 120 s timeout, so a 200-thread hidden run is slow and queues on TPM. Build a token-bucket limiter and measure real p95 latency. "Rules-only fallback" must be good enough to score something.
5. Cut scope. Landing plus cockpit are 25 points but cost 6 of the 17 hours, and the plan's S4 gate (375/768/1024/1440, light and dark, keyboard) is excessive. Build the cockpit from recorded traces and make it a good single screen. Accuracy gains beyond about 80% cost more hours than the UI points do.
6. Deploy early (S6 is at the end, and it carries cold-start and hosted-mock-tools risk). Put it before S4.
7. Interview risk: keep the pipeline simple enough to defend line by line.


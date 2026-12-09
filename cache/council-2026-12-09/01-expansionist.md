# The Expansionist

**The plan under-spends where the points are.** It optimises the 5-point efficiency axis (1 call, under 1.5k tokens) and leaves slack on the 30-point accuracy axis. The brief allows 3 calls and 4k tokens per thread on average.

1. **Use the token headroom for retrieval few-shot.** Pull the 3-4 nearest labelled dev threads (embedding or BM25) into the prompt, with their expected JSON. The hidden 200 threads almost certainly come from the same generator as the 60. In-distribution examples are the cheapest accuracy gain available, especially for the exact-match fields in `score.py`: escalation reason, sales_lead interest, and issue_category taxonomy. Escalation and lead each need both the flag and the reason or interest to match. Examples teach those enum conventions better than prose instructions.
2. **Add a second, conditional call.** Run a verifier or repair pass only when post-rules disagree with the LLM, for example a lead without a quote or an escalation without a trigger. That averages about 1.3 calls and still beats the 3-call target. It also reduces how often `needs_human` fires, which costs 0.7 per field.
3. **Treat macro F1 as the lever.** Cancel (3 threads) and pickup_drop (4 threads) each weigh the same as service_booking (19). Write targeted rules and examples for the rare intents, not for the bulk.
4. **Make honesty a product feature.** The 15 honesty points and 15 UI points can feed each other. Put an Eval tab in the cockpit showing tune vs holdout, per-field accuracy, run history from `eval/runs/`, and a live failure-rate toggle. An interviewer who sees the gap displayed, not just claimed, will give you the honesty marks.
5. **Grow the eval set.** Labelling the 40 unlabelled threads is the biggest strategic upside. It takes the holdout from 20 to 60 and gives you a real overfit measure. Promote it from "nice" to "must".
6. **Show the flaky tools.** The cockpit trace of 503s, retries and the idempotency key is a distinctive demo of the robustness score. Make it the landing page hero, with a real recorded trace.

Cut the Nemotron switch and the "waking up" polish. Spend those hours on 1-3 instead.

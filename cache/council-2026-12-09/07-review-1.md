# Peer review 1

1. Strongest: A. It turns the token limits into concrete failure modes (8K TPM, 200K/day, silent drops to 8B or rules-only, and needs_human paying 0.3 per field). It gives actionable fixes: a token-bucket limiter, per-tier fallback counts in results.json, and labelling the 40 unlabelled threads. It also catches exact-match scoring (escalation reason, slot_id) and the macro-F1 rare-class effect. It is the only response that flags the result-cache risk. E is close. It correctly spots that PLAN §7 (line 140) reports the full-60 run in results.json, though the plan also says holdout numbers go in DECISIONS.md.

2. Biggest blind spot: C. It proposes spending token headroom on retrieval few-shot and a second call. It never computes that the grader's 200K/day and 8K/min limits already make the 1.5K-token budget tight, so its additions would worsen the 429 and fallback cliff that A, B, D and E all flag. It also recommends cutting the Nemotron switch and building an Eval tab, and it ignores the deploy and cold-start risk.

3. All five missed:
- Few-shot examples or retrieval drawn from the dev threads may overlap the grader's 200 threads. This is a possible contamination or honesty question.
- Nobody checks that Groq's and Gemini's limits are current as of today.
- Nobody considers a batch or multi-thread-per-call design, which would cut the per-thread token cost and RPM pressure.
- Nobody proposes seeded determinism or temperature 0 so the claimed numbers reproduce.
- Nobody covers injection handling in the hidden set. Only 6 of 60 dev threads contain injection, and none of the responses test it.

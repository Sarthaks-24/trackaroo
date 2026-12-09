# Peer review 3

1. Strongest: B. It does the token arithmetic (200K TPD gives about 133 threads, 8K TPM gives about 40 minutes for 200). It then gives a concrete fix: a 20-thread probe before picking the model. It asks for two reported numbers (all-primary, and with fallback) and gives a cheap holdout fix. It also names the Render deploy risk and a "next hour" action. A and D make similar token points, but B is the most actionable.

2. Biggest blind spot: C. It tells the dev to spend the headroom (retrieval few-shot, a second call) and never checks it against the grader's 200K/day and 8K/min caps. It also calls efficiency a "5-point" axis while proposing more tokens per thread. It ignores the limit that decides whether the run finishes at all. E has a smaller version of this gap: it says cut the UI and does not say what to do about the budget.

3. All five missed:
- Hidden-set distribution shift. Tuning on 60 threads with 12 two-vehicle and 6 injection cases will not carry over to 200 unseen threads.
- Injection in the tool path. Nobody covers an injection that fires a booking call, or the injection flag being scored separately from safe handling.
- Idempotency under failure-after-commit. The key must be derived from the thread, and the agent must check for an existing ticket before it retries. This is the "exactly one ticket per thread" rule.
- Interview defensibility of the ai-logs and the self-reported numbers.
- Nobody sampled the labels in dev/labelled to check any of their own claims.
- Nobody costed what a free-tier provider outage or model deprecation on grading day would do.

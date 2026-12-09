# Peer review 4

1. Strongest: B. It does the token arithmetic (200K TPD gives about 133 threads, so the grader hits the wall near thread 130). It then gives a concrete fix: a 5-thread probe on Groq that decides D1, plus reporting both an all-primary number and a primary-then-fallback number. It also adds deploy-early and a realistic time re-split. A is close; its exact-match and cache-key points are sharper.

2. Biggest blind spot: C. It treats the 4K-token and 3-call allowance as free headroom. It proposes retrieval few-shot plus a second call, which spends more tokens against the binding 8K TPM and 200K TPD caps that A, B, D and E all flag. Its Eval tab and landing hero also add UI scope with no time accounting. It never mentions rate limits.

3. All five missed:
- Whether the grader's environment is the free Groq key at all, and whether hidden threads arrive concurrently. Concurrency changes the 429 behaviour and could break idempotency, with duplicate tickets from retries after commit-then-503. Only A touches the cache, and none of them test concurrent same-thread retries.
- Provider-side output determinism. Temperature 0 and structured output or JSON-schema enforcement, to cut parse failures and drift between the dev run and the grader run.
- Interview defensibility of the few-shot, rules and fallback layers. E mentions it only briefly.
- A kill switch: a hard, tested rule-only mode that needs no LLM, so the agent still works if all keys die.

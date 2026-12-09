# Peer review 2

1. Strongest: B. It puts the token arithmetic first (200K TPD ≈ 133 threads, so the grader hits the wall around thread 130). It then prescribes a 20-thread probe on gpt-oss before choosing the model. It asks for two reported numbers (all-primary and with-fallback), proposes 3-fold CV or labelling the 40, and flags the hosted-deploy risk with a concrete next hour. A is close, and its token-bucket and per-tier fallback reporting are good.

2. Biggest blind spot: C. It tells the developer to spend more tokens (retrieval few-shot, a second call) and never mentions the 200K/day and 8K/min caps. Extra calls would make the grader's 429 collapse worse. Its Eval tab and "show flaky tools" ideas also add UI scope to a plan already short of time. C is right that few-shot is useful, and its push to label the 40 is sound.

3. Missed by all five:
- Nobody checked that the grader's models and limits match the plan. They also did not ask whether a deterministic rules-first path could resolve easy threads without any LLM call.
- No one covered idempotency under after-commit failures, such as a 503 after the ticket exists. The retry must look up or reuse the ticket and must not create a second one. Duplicate tickets are a named robustness penalty.
- Injection handling was barely tested: no adversarial-input check on the UI or logs, and no test that the injection flag does not change the intent.
- The ai-logs deliverable and the final-interview defensibility got only passing mentions.
- No one proposed a single dry run of the grader's flow from a clean clone with fresh keys.

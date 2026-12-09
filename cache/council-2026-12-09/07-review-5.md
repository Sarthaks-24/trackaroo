# Peer review 5

1. Strongest: B. It does the token arithmetic (200K/day is about 133 threads at 1.5k, 8K TPM is about 40 min for 200 threads). It prescribes a concrete 5-thread probe to decide the model, asks for all-primary and fallback numbers, and gives a time re-split. It also flags deploy-early and the hosted mock tools risk, and it is the only one that tells the developer what to do in the next hour. E is close.

2. Biggest blind spot: C. It says the plan "under-spends" and proposes more calls and retrieval few-shot, but never checks the 200K TPD / 8K TPM caps the grader hits. Adding a second call and 3-4 examples per prompt makes the 429 collapse worse. It also asks for an Eval tab and a live failure toggle, which adds UI scope. Nothing in it covers interview defensibility or schedule risk.

3. All five missed:
- A hidden-set cost. Grader runs 200 threads on its own keys, but the plan's rule that every thread gets exactly one ticket needs idempotency under a 429 collapse. A mid-run crash or restart must not create duplicate tickets.
- A cheaper route to the token budget: send obvious threads (clear intents, no escalation or lead signal) through rules and skip the LLM, or cache prompt prefixes. D only hints at this.
- Nobody tested whether the grader's "same models" clause forces gpt-oss-120b, which would make a model swap (B's Gemini idea) a violation.
- Nobody checked the schema enums or score.py for claims. The exact-match points are asserted, not verified.

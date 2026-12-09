# Raw findings: structural (egm-structural)

Status: completed. Read-only.

Synthesizer verification notes:
- Verified: BRIEF.md "Submit through the Google Form: your SST email, your public repo link, and your live URL"; the stage hours sum to 20 and S2+S3 = 7 h against the chairman's "S2+S3 get 8 hours"; D11 is listed before D10 in decisions.md; D12-D16 sit in the "Amends" table; D15 reads "kept only if held-out accuracy holds"; the chairman verdict cites "PLAN §4 step 6 and §8" and "PLAN §7", which do not match revision 1 numbering; CHANGELOG.md appears in §6 but not in scope.
- Severity note: the report keeps finding 1 as a blocker. Finding 2 is folded into a major, because a fixture-based contract fixes it cheaply.

---

Structural review of E:\Trackaroo\cache\v1\PLAN.md (revision 1). I read the target, decisions.md, the chairman verdict and the persona file. I checked only BRIEF.md and README.md in the kit, for the deliverables. I did not open PLAN-draft0.md because it was not supplied.

**Verdict: not ready to hand to coding agents yet.** Two blockers and four majors need fixing first.

## 1. [Blocker] The submission steps and the final live deploy have no stage or gate
- §1 Goal says "One public GitHub repo". §2 Must says "one live URL".
- E:\Trackaroo\cache\kit\BRIEF.md says: "Submit through the Google Form: your SST email, your public repo link, and your live URL".
- The only deploy gate is S1b, and it only checks "a placeholder `/` and `/app`".
- The S6 gate checks the fresh clone and the files being committed. It does not check that the repo is pushed and public, that the live URL is redeployed with the final cockpit and landing, or that the form is submitted.
- **Impact:** an agent can pass every gate and still miss the submission, or leave a placeholder live at `/app`.
- **Change:** add to the S6 gate: "Repo pushed and public; live URL redeployed from the final commit and `/`, `/app`, `/process` checked; Google Form submitted before 11:59 IST."

## 2. [Blocker] Nothing owns the API and trace store the cockpit reads
- §5 says: "The cockpit reads `GET /api/tickets` and `GET /api/tickets/{id}`". §6 gives `app/main.py` "/api/*".
- No stage builds them. S1 is "Tools client + rules-only pipeline (no LLM)". S2 is LLM work. S4 is `web/` only.
- §7 also says S4/S5 are "built against recorded traces from S1". S1 traces cannot contain "LLM tier and tokens" or "evidence spans", which the S4 gate needs for the "why panel" and "LLM meter".
- **Change:** add to the S1 gate: "trace store + `/api/tickets[/{id}]` return the trace for every processed thread". Put a frozen trace JSON shape in the plan. Add a sample S2-style trace for the cockpit to build against.

## 3. [Major] The plan has no decisions log, and the log has ordering and table-shape defects
- The owner's convention requires a decisions log (id, topic, decision, reason) in the plan. PLAN.md has no such section; it only cites "(D11)" and "D1 locked by amendment".
- In E:\Trackaroo\cache\v1\decisions.md, D11 comes before D10.
- New decisions D12-D16 sit inside the "Amendments" table, whose column is "Amends". So the row "| D12 | Result cache | ..." puts a topic under "Amends".
- Several council outcomes in the plan are not logged:
  - "Label the 40 unlabelled dev threads (moved up from "nice" by the council)"
  - Out: "retrieval few-shot, a second LLM call, an Eval tab, cold-start polish"
  - "Deploy early (S1b)"
  - "Time budget per thread: 100 s hard stop"
- **Change:**
  - Add a §Decisions section to PLAN.md (a summary table or explicit pointer listing D1-D16 and A1-A5).
  - Add a new dated block that gives new decisions their own table (ID, Topic, Decision, Reason), separate from amendments, without editing existing rows.
  - Log the four unlogged decisions above as D17+.

## 4. [Major] Gates miss Must items, or do not check them
- "Survives ... 1-3 s delays, LLM 429s": no gate. The S1 gate only checks "FAILURE_RATE 0.15", and no gate checks 429 handling.
- "start-up validation": the S0 work lists a "settings validator", but the gate does not check it.
- "fallback tier in the trace": no gate.
- "`results.json` with the five required keys": the plan never names them. The kit README names them: `intent_f1`, `field_accuracy`, `escalation_recall`, `avg_llm_calls`, `avg_tokens`. The S6 gate only says "committed".
- "`cache/` committed (D11)" is missing from the S6 gate. D11's "Nothing secret may go in `cache/`" has no check, and `ai-logs/` carries the same risk.
- "`DECISIONS.md` (1 page)" with the §8 contents ("n per metric, the tuned-set number labelled as tuned, fallback tier counts, and a simulated run") is not gated.
- "a preloaded sample" is not in the S4 gate.
- Going the other way, `CHANGELOG.md` appears in §6 but not in scope.
- **Change:** add each missing item to the gate of the stage that builds it. In the S6 gate, list the five keys, add a secret scan of `cache/` and `ai-logs/`, and add the DECISIONS.md content checklist.

## 5. [Major] Numbers in the plan contradict each other
- **Token gate vs target:** §1 says "about 900 tokens" and A3 says "Target 900", but the S2 gate is "avg tokens <= 1,000". At 200 threads, 1,000 is exactly the 200K/day cap with zero margin. The chairman required "fits under 200K with margin". Set the gate to <= 900, matching §4/A3.
- **Simulated run:** §8 says "a simulated run where the primary model is cut off at thread 130". The held-out run is 60 threads (20 + 40), so thread 130 never arrives. Define the cutoff as a fraction (about 65% of threads) or as a token count.
- **Dev token budget:** the dev budget is not reconciled with the same 200K/day key. Probe, tune runs, 60-thread held-out runs and the simulated run all draw on it. §9 only says "dev runs cache LLM replies by thread hash". Add a per-stage token estimate.
- **Hours:** the stage hours do sum to 20 (1+2+1+3+4+4+2+3). But S2+S3 = 7 h, while the chairman specified "S2+S3 get 8 hours". This deviation is unlogged. Either log it or restore 8 h.

## 6. [Major] D15 uses held-out data for tuning, which contradicts §8 and A5
- §8 says "Prompt and rule changes come from tune failures only".
- D15 says rules-first gating is "kept only if held-out accuracy holds". The S3 stage puts the "rules-first gating experiment" before "Held-out (20 + 40) scored".
- Choosing a design on held-out scores makes those numbers tuned, which undermines A5's honesty claim.
- **Change:** amend D15 so the gating keep/drop decision is made on the tune split. Score the held-out sets once, after the decision. State that order in the S3 gate.

## 7. [Major] Open questions block stages without saying so
- Q2, "Hosting ... Check whether it needs a card", blocks S1b.
- Q3, "Does the user's Groq account show `openai/gpt-oss-120b` and `llama-3.1-8b-instant`", blocks the S0 probe and the D1 lock.
- Q1, "Product name and visual direction", blocks S5 and the visual work in S4.
- None of the three names the stage it blocks, an owner, or a resolve-by point.
- **Change:** give each question "Blocks: Sx; resolve before Sx starts; default if unanswered: ...". Add the Q3 check to the S0 work.

## 8. [Minor] Assumptions that should be gates, and stale cross-references
- **Reschedule assumption:** `[ASSUMPTION]` "Reschedule threads book the new slot when free (to confirm against dev labels in S2)". The S2 gate does not include this check. Add it.
- **Concurrency assumption:** "concurrency is still safe" has no test in §6 `tests/` or any gate. Either add a concurrent-duplicate test to S1 or drop the claim.
- **Spam/wrong-number assumption:** "A ticket must be created even for spam or wrong-number threads" is not an assumption. §2 Must ("every thread") and the scorer already require it. Move it to scope.
- **Calendar cost:** A4 says "Cost measured in the probe", but the S0 gate only says "probe numbers in status.md". Add "calendar-table token cost recorded".
- **Stale cross-references:** E:\Trackaroo\cache\council-2026-12-09\08-chairman-verdict.md cites "PLAN §4 step 6 and §8" for idempotency and "PLAN §7 reports the full-60 run". In revision 1:
  - §4 is "Token budget".
  - The step 6 idempotency text is in §5 "Architecture".
  - §8 is "Eval and honesty"; idempotency appears in §9 "Risks" ("Duplicate tickets from post-commit 503").
  - §7 is "Stages"; the results reporting is in §8.

  The verdict presumably refers to draft0 numbering (not checked). The header of PLAN.md should state that council section references refer to PLAN-draft0.md, or give the mapping.
- **Parallel stages vs status rule:** §7 says "Result goes in `cache/v1/status.md` before the next stage starts". That conflicts with S4/S5 running "in parallel". State that the sequential rule applies to the agent track only.

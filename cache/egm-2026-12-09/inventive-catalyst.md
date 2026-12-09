# Raw findings: inventive catalyst (egm-inventive-catalyst)

Status: completed. Read-only.

Synthesizer verification notes:
- Verified: score.py lines 134-137; the default-match counts (requested_slot null 34, booking `not_needed` 32, mood neutral 43, escalation none 51, no lead 49, no injection 54; sum 263, so 4.38 of 11 fields, about 0.40); "requested_slot null AND awaiting_customer" matches exactly D002 and D060; no dev label has an `"evidence"` key; the D022, D036, D032, D038 and D002 date notes.
- Finding 4's "next X" convention rests on two dev threads, as the reviewer says. Treat it as a hypothesis to test, not a kit fact.

---

I found four false compromises in PLAN.md revision 1. Two are Major and two are Nit. Together they would take about 3.5 hours. The biggest is that the plan sets `needs_human: true` on every rules-only ticket, which caps those threads at 0.30 field accuracy when constant defaults alone score about 0.40 on dev.

I read the persona file, the plan, `decisions.md`, the chairman verdict and all the kit ground truth. That covered `BRIEF.md`, `README.md`, `eval/score.py`, `eval/run_dev.py`, both schemas, `mock-tools/app.py`, and the dev labels and threads named below. The review is complete. I left the council's settled points alone; none of them is handled wrongly in the plan.

## Finding 1: needs_human is used as a fallback marker, but it is a scoring switch

**Severity:** Major

**Affected scope:**
- PLAN §5, fallback tier 3: "`needs_human: true`, best-guess fields filled".
- `decisions.md` D14.
- §5 step 3 has the LLM output "confidence", but no rule says when the LLM path or tier 2 (the 8B model) sets the flag.

**The contradiction:** abstaining feels safe but loses field score. The plan accepts the 0.3 floor for every degraded thread.

**Kit evidence:**
- `eval/score.py` lines 134-137: `if out["needs_human"]: fs = {k: (1.0 if lab.get("acceptable_abstain") else 0.3) for k in FIELDS}`. The flag works per thread and covers all 11 fields, so it only pays off when fewer than 3.3 of 11 fields would be right.
- Constant defaults in the dev labels already beat that:

  | Field | Default value | Dev labels matching |
  |---|---|---|
  | `requested_slot` | null | 34/60 |
  | booking status | `not_needed` | 32/60 |
  | mood | neutral | 43/60 |
  | escalation | none | 51/60 |
  | sales lead | none | 49/60 |
  | injection | false | 54/60 |

  That is 263/60 = 4.4 correct fields per thread, about 0.40, even if the other five fields are all wrong. That is before `customer_lookup` fills `customer_id`, model and reg deterministically.
- The 1.0 case has a narrow, rule-detectable shape in dev. All three `acceptable_abstain: true` labels are tagged `"ambiguous"`:
  - D002 notes: "dealer asked, no answer yet -> awaiting_customer, requested_slot null."
  - D060 notes: "No new date given ('next week kabhi bhi', will confirm) -> awaiting_customer, requested_slot null."
  - D039 notes: "Owns XUV700 + Glanza and asks which car the dues are for -> vehicle null."
- Precision of that shape on dev: "requested_slot null AND booking awaiting_customer" matches exactly D002 and D060 (34 null-slot labels minus 32 `not_needed`). The only labelled customer with two vehicles whose vehicle label is null is D039.

**Transform (Extraction / separation):** separate the scored flag from the human-review signal.
- Scored `needs_human` comes from a rule, not from model confidence. Set it to true only for the two abstain shapes above (slot unresolved with booking `awaiting_customer`; customer found with two or more vehicles and code cannot pick one). Set it to false in every tier otherwise, including rules-only and the 8B tier.
- The "degraded / please review" signal goes in the trace and the cockpit handover queue (fallback tier, low confidence), which the plan already records.
- Score each tier both ways offline (see Finding 2) and keep whichever measures higher on held-out data.
- Interview line: "needs_human is all-or-nothing across 11 fields at 0.3, so it is only worth raising below 3.3 expected correct fields."

**Expected effect:**
- Each rules-only or fallback thread goes from 0.30 to at least about 0.40, and plausibly 0.6-0.7 once lookup fields are counted. S1 already records rules-only scores, so that can be confirmed.
- In the council's cap-at-thread-130 scenario (70 of 200 threads degraded), field_accuracy rises by about +0.035 at the floor and about +0.1 to +0.14 plausibly.
- Abstain-shape threads score 1.0 instead of whatever the guess earns, roughly +0.01 to +0.02 field_accuracy.
- Intent F1, escalation, lead and injection are unaffected; `score.py` reads them raw.

**Cost:** about 0.5 h (one rule function, plus labelling `acceptable_abstain` on the 40 self-labelled threads so the rule can be validated).

**Secondary liabilities:**
- Dev support for the abstain shapes is only n=3. A false trigger costs a thread down to 0.3, so the rule must stay narrow.
- A reviewer may read "fallback but needs_human false" as gaming. Defend it with the score.py arithmetic and the fact that the cockpit still flags the ticket.
- The flag's meaning in the UI and in the score now differ, which needs one line in `DECISIONS.md`.

## Finding 2: Dev iteration speed is set against the same daily token cap

**Severity:** Major

**Affected scope:**
- §9 risk mitigation: "dev runs cache LLM replies by thread hash on disk".
- §7 S2/S3 (tune runs, error analysis, gating experiment, held-out runs, the simulated cap-exhausted run).
- §8.

**The contradiction:** more eval loops mean better tuning, but every loop spends the same 200K tokens/day the plan is budgeting.
- One live pass over the 100 threads at 900 tokens is about 90K, roughly 45% of a day.
- S2 plus S3 plus held-out plus the cap simulation will not fit in about 1.5 days of cap if every run is live.
- Keying the cache by thread hash alone is also wrong. A prompt edit would silently return stale replies, so tune numbers would describe an older prompt.

**Kit evidence:**
- `eval/score.py` is a pure function of saved outputs: `rec = json.loads(p.read_text(...))`. `eval/run_dev.py` only POSTs threads and writes `{tid}.json`.
- README: "For testing you can set `FAILURE_RATE=0`, `MIN_DELAY_MS=0` and `MAX_DELAY_MS=0`, but your agent must work with the defaults."
- BRIEF: "whether to batch or cache, and how".

**Transform (Segmentation + Preliminary Action), record/replay at the LLM boundary only:**
- The agent's `llm.py` takes `LLM_REPLAY_DIR`, off by default and never set in compose.
- Cache key = hash of (model, reasoning effort, prompt template, compact thread).
- Each entry stores the raw JSON reply plus its original usage numbers, so replayed `usage` stays honest.
- Rules, dates, booking, the needs_human policy and the rules-first gating experiment are then re-run at zero tokens.
- The "cap exhausted at 130" run replays gpt-oss for threads 1-130 and forces tier 2/3 for the rest. Tier 2 spends only the 8B model's separate per-model budget (PLAN: "Groq limits are per model").
- Add a ledger to `harness.py` that sums today's live tokens and refuses a run whose projection exceeds what is left.
- Use `FAILURE_RATE=0` with zero delays while iterating on rules, and the defaults for any reported run.

**Expected effect:**
- No direct metric change. It roughly doubles to quadruples the number of S3 error-analysis loops you can afford.
- It protects the 15 honesty points, because the held-out live run still has budget left on the last day.

**Cost:** about 1 h.

**Secondary liabilities:**
- Replay hides run-to-run model variance, which is not zero even at temperature 0. `results.json` must come from one fresh live held-out run, or say it was replayed.
- Cache files must not ship in the image. Since this caches the LLM step only, `create_ticket` still runs every time, which is consistent with D12.
- Changing the prompt invalidates the cache, by design.

## Finding 3: Token budget is set against "why" evidence and lead quotes

**Severity:** Nit (could be Major if the S0 probe shows completion plus reasoning tokens dominate)

**Affected scope:**
- §5 step 3 output: "lead + quotes, ... evidence spans, confidence".
- Step 4: "lead quotes must be exact substrings".

**The contradiction:** the cockpit "why?" panel and lead evidence are paid for in completion tokens, the most expensive part of the 900-token target, on every hidden thread. Model-written quotes can also fail the exact-substring check.

**Kit evidence:**
- `score.py` `field_matches` scores the lead only on `"sales_lead", "is_lead"` and `"sales_lead", "interest"`. Evidence is never compared.
- No dev label contains an `"evidence"` key (searching `dev/labelled/labels` for `"evidence"` returns 0 hits).
- The schema only requires "Exact quotes from the thread that show the interest."
- `thread.schema.json` gives every message an `"id"` (m1..m12).

**Transform (Inversion):**
- The model returns references instead of text, for example `lead_msgs:["m3"]` and `why:{"intent":"m2","slot":"m3"}`.
- Code expands each reference to the message text, or to the sentence in it containing the pre-scan cue word. It filters to `sender == "customer"`, because a lead must come from "the customer themselves".
- The quotes are exact substrings by construction, so the validation step and its failure branch go away.
- Drop `confidence` from the output if Finding 1 is adopted.

**Expected effect:** probably tens of completion tokens per thread. The exact saving is an estimate and should be measured in the S0 probe as an A/B on the same 20 threads. It also removes one source of schema or validation fallbacks.

**Cost:** about 0.5 h.

**Secondary liabilities:**
- Highlights are coarser (whole message or sentence rather than a tight span), so the cockpit looks less precise.
- If a cue word is missing, it falls back to the whole message.

## Finding 4: Calendar-table tokens are set against date accuracy

**Severity:** Nit

**Affected scope:**
- `decisions.md` A4: the table is kept "because it costs about 100 tokens and Hinglish date phrases are hard to parse with rules".
- §4 prompt rules.

**The contradiction:** A4 treats this as a choice between the LLM doing date lookup in the prompt (about 100 tokens a thread, roughly 11% of the 900 target) and code parsing Hinglish (risky). A third option avoids both costs: the LLM parses the language and code does the arithmetic.

**Kit evidence:** every resolved date in the dev notes fits three reference types.
- Day offset: D032 "kal = Thu 14"; D038 "tmrw = Sat 16 morning".
- Day of month: D002 "Baleno ki service 20 tareekh ko" -> "Date (Wed 20)".
- Weekday with this/next week:
  - D022 (`now` 2027-01-12, a Tuesday): "next fri same time" -> "next Fri 22 A".
  - D036 (`now` 2027-01-14, a Thursday): "Next Monday dopahar" -> "Next Monday from Thu 14 = Mon 18".
  - Both are consistent with "next X = X in the following Monday-start week".
- README: "Resolve "kal", "parso" and "next Saturday" against `now`" and "Slots run Monday to Saturday from 2027-01-12 to 2027-02-06".

**Transform (Extraction):**
- The model emits `{"kind":"offset","days":1}`, `{"kind":"dom","day":20}` or `{"kind":"weekday","day":"fri","week":"this|next"}`, plus the window.
- `dates.py` resolves it against `now` and reuses the plan's existing Sunday and range validation.
- The calendar table goes. Weekday arithmetic becomes unit-tested code, using the dev notes above as fixtures.

**Expected effect:**
- About 100 prompt tokens per thread (A4's own figure), roughly 20K over 200 threads. That is margin against the daily cap.
- Date errors become deterministic and testable rather than depending on the model.
- Adopt it only if S0 shows the budget is tight or the S2 tune failures include date picks. Otherwise the table is an acceptable cost.

**Cost:** about 1.5 h including tests.

**Secondary liabilities:**
- The "next X" convention is inferred from only two dev threads. Hidden labels could use another convention at edge cases, such as "next Saturday" said on a Friday.
- Month rollover for day-of-month references needs handling.
- The model can still pick the wrong reference type.

## Considered and not proposed

- **Circuit breaker after a daily-cap 429:** go straight to tier 2 for the rest of the run instead of hitting a 429 on every thread. It is cheap and worth one line in `llm.py`, but the "Never invent kit behaviour" rule means I cannot quote the kit to back it. How Groq's 429 body tells daily from per-minute limits is not in the kit, so check it in S0.
- **Rules-first gating, batching, Nemotron, retrieval few-shot:** these are settled by the council, and the plan handles them consistently with the verdict.

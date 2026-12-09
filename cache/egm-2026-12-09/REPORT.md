# EGM review report: v1 plan, revision 1

Target: `cache/v1/PLAN.md` revision 1 with `cache/v1/decisions.md`. Ground truth: `cache/kit/`. Eight read-only reviewers (design, implementation-readiness, codebase-details, zoom-out, structural, comprehension, style, inventive-catalyst); raw findings in this folder. The synthesizer could not write this file (subagent write block), so the main session saved it from the synthesizer's returned report, condensed. Settled council points were not re-raised.

Verdict: pipeline shape is right and every kit fact in the plan checks out, but three plan rules contradict the dev labels (date validation, urgency, `needs_human`) and the contracts a coding agent needs are undefined (LLM JSON, booking cases, eval harness, trace API, label format). 4 blockers, 12 majors, 11 minors.

Main-session verification (2026-12-09): re-checked D002, D005, D008, D018, D039, D045, D048, D052, D055, D060 labels, S0118E in `slots.json` (capacity 3, booked 2), all 9 escalated labels have urgency high, `idempotent_replay` key and 409-before-IDEM in `mock-tools/app.py`. All confirmed. The "264 chars avg, 557 max" figure was measured by the main session in the planning step, so it is verified.

## Blockers

| # | Finding | Evidence | Plan change |
|---|---|---|---|
| B1 | Date validation and booking rules contradict labels | D005, D018: Sunday slot kept with `awaiting_customer`. D048: slot 14 days out; slots run to 2027-02-06. D002, D060: no window or no new date gives `requested_slot` null + `awaiting_customer`. D008: "kal subah" is a deadline, not a slot. `requested_slot` non-null only for service_booking, reschedule, pickup_drop | Booking decision table; validation gates booking only, never what is reported; calendar runs from `now` to 2027-02-06; drop the reschedule assumption (D044, D053, D059 show reschedules booked) |
| B2 | `needs_human` policy loses points | score.py line 135 gives 0.3 per field. Constant defaults alone score about 0.40 on dev. Abstain-OK labels D002, D039, D060 have rule-detectable shapes | `needs_human` false by default in every tier; true only for unresolved slot/reschedule date or window, or 2+ vehicles with no pick. Drop `confidence`. S1 measures rules-only with both settings |
| B3 | LLM output contract and prompt undefined | Output was a list of names; cannot express unclear slot, deadline, vehicle null, vehicle from text (D045), hour to window (D042). Lookup has `open_job`, `insurance_expiry`, `pending_payment_inr` that labels use (D051, D054) | Define reply JSON and prompt outline before S0; strict parse, one repair, then next tier |
| B4 | No gate for push, live redeploy, Google Form | BRIEF: submit form with repo and live URL; only commits before deadline count | S6 gate: owner approves push, repo public, live URL redeployed from final commit and checked, form submitted before 11:59 IST |

## Major

| # | Finding | Plan change |
|---|---|---|
| M1 | Urgency computed only from slot dates; schema also uses escalation, today/tomorrow, "this week", deadlines, insurance expiry | Urgency rule as a decision: escalated or today/tomorrow = high; else days to earliest of slot, deadline, insurance expiry (0-1 high, 2-6 medium, 7-9 documented choice, 10+ low); else this week/weekend = medium; else low |
| M2 | Dev token use does not fit 200K/day; thread-hash cache returns stale replies and can leak into reported numbers | Per-day budget table; reserve about 60K on 12-10 for the final held-out run; cache key = hash(model, effort, rendered prompt), env-gated, never set in compose or live; harness refuses `results.json` if any cache hit |
| M3 | Eval harness mechanics unspecified; `run_dev.py` resets per run; S0118E collision D052/D055 | `eval/splits.json`; self-labels in `dev/unlabelled/labels/`; harness copies 60 held-out threads to temp dirs, one run, one score; cap simulation = tier 1 cut after 65% of threads via env flag; note collision in DECISIONS.md |
| M4 | D15 decides on held-out scores | Decide on tune split; score held-out once at the end |
| M5 | Labelling the 40 has no format, owner, procedure | Move to S1, before prompt tuning; D001 template; slots from initial `slots.json` in sorted order; blind labelling agent; owner spot-checks 10; 2 h |
| M6 | Vehicle and identity gaps: unregistered vehicle from text (D045), spoken reg numbers (D019, D041), exact model match | Unknown customer: vehicle from text, reg normalised, model mapped to canonical names; reg lookup with the LLM's reg when phone fails; state name-lookup policy |
| M7 | Keyword rules can override LLM intent or fire false escalations (D022, D052, D078) | Cue words only in tier 3 or as prompt hints; escalation keywords are specific phrases; regression tests for D022, D052, D078 |
| M8 | Retry, rate-limit, time-budget, create_ticket details missing; `idempotent_replay` key would break `additionalProperties: false`; body needs `thread_id` | Constants table; schema-only output validated before return; `usage` counts every billed attempt |
| M9 | Cockpit data contract undefined; S1 traces lack LLM fields | Define `TraceRecord` and endpoint shapes; commit a fixture with LLM fields; define handover; samples loaded at start-up |
| M10 | Public hosting exposes the key and open `/admin/reset` | Live cockpit defaults to baked traces; live mode capped; never expose `/admin/*`; resolve hosting before S1b |
| M11 | Gates miss Must items; numbers disagree (S2 1,000 vs 900 target; S2+S3 7 h vs 8 h; CHANGELOG not in scope) | Add missing gates; S2 gate <= 900; restore 8 h or log the choice; CHANGELOG to Must |
| M12 | No clock checkpoints; open questions block stages | IST checkpoint per gate; S6 starts by 08:59 on 12-10; cut order; each open question gets blocks / resolve by / default |

## Minor

| # | Finding | Change |
|---|---|---|
| m1 | Lead quote failure path undefined | Never flip `is_lead` on a quote mismatch; LLM returns message ids, code builds quotes |
| m2 | Timezone and hour-to-window not stated | Local +05:30 date; hour table |
| m3 | Unsourced numbers written as facts | Cite or tag estimates |
| m4 | D13 understates false-escalation cost | Restate: also costs precision and forces urgency high |
| m5 | Decision log structure | New dated table; log unlogged choices as D17+ |
| m6 | Council verdict section numbers refer to draft0 | Note in PLAN header |
| m7 | Layout statements, `.gitignore` lacks `cache/kit/` | Mark copied vs modified folders; add `cache/kit/` to `.gitignore` in S0 |
| m8 | Terms used before definition | Glossary |
| m9 | Spam rule filed as assumption | Move to scope |
| m10 | Rules-first gating may be unneeded | Run only if S0 is over budget |
| m11 | Weak rationales | Real reasons or [ASSUMPTION] |

## Optional transforms (only if S0 shows the need)
- Structured date references (offset, day-of-month, weekday) resolved in `dates.py` instead of the calendar table.
- Message-id references for lead evidence and the why panel.

## Not carried
Zoom-out advised dropping 375 px and dark-mode cockpit checks and CHANGELOG; not carried because they conflict with the owner's global rules.

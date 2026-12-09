# Raw findings: zoom-out, simplicity and scope (egm-zoom-out)

Status: completed. Read-only.

Synthesizer verification notes:
- Verified: score.py lines 134-137; app.py line 180 (`/admin/reset`, no auth); the D002, D039 and D060 notes; the dev default counts (mood neutral 43, escalation none 51, no lead 49, no injection 54); the BRIEF efficiency target "at most 3 LLM calls and 4,000 tokens per thread".
- Not carried into the report: finding 7's advice to drop the 375 px and dark-mode checks for the cockpit and to drop CHANGELOG.md. Both conflict with the owner's global rules ("check it at 375, 768, 1024 and 1440 px, light and dark" and "CHANGELOG.md: a dated entry per release"). The report keeps those checks and instead asks for CHANGELOG to be added to scope.

---

## Zoom-out review: E:\Trackaroo\cache\v1\PLAN.md (rev 1)

I read the persona, the zoom-out standard, PLAN.md, decisions.md, the chairman verdict, and these kit files: BRIEF.md, README.md, eval/score.py, eval/run_dev.py, schema/ticket.schema.json, mock-tools/app.py, and labels D002, D039 and D060. The plan passes the context check. The architecture is sound and I have not re-raised anything the council settled. Seven findings follow, strongest first.

### 1. MAJOR: the rules-only tier always abstains, which gives away field points it would otherwise score. The LLM tiers have no needs_human rule at all.
- **Where:** PLAN §5, line 106: "Rules-only: keyword intent, regex escalation and injection, lookup-based vehicle, date rules. `needs_human: true`, best-guess fields filled". Also D14. Line 85 lists "confidence" as an LLM output but never says how it maps to `needs_human`.
- **Kit behaviour:** score.py lines 134-137 give `0.3 if needs_human` per field (1.0 only when `acceptable_abstain`). Otherwise each field scores 1 or 0. So abstaining only pays when expected field accuracy is below 0.3.
- **Why rules-only clears 0.3 easily:** by the plan's own §3 counts, plain defaults are already right most of the time: escalation none 51/60, no lead 49/60, no injection 54/60, mood neutral 43/60. customer_id, model and reg come from lookup.
- **Score impact:** every rules-only thread is capped at 0.3 when it could score roughly 0.5-0.7. The council expects the grader's run to hit the daily cap around thread 130, so up to about 70 of 200 hidden threads could be affected. That is several points of the 30.
- **Cheap win the plan misses:** the 3 `acceptable_abstain` labels have recognisable shapes, and they score 1.0 on all 11 fields when abstaining:
  - D002: "Date (Wed 20) but no window; dealer asked, no answer yet"
  - D039: "Owns XUV700 + Glanza and asks which car the dues are for"
  - D060: "No new date given ('next week kabhi bhi', will confirm)"
- **Plan change:** default `needs_human: false` in every tier, rules-only included. Set it true only for those narrow ambiguity shapes: a date with no window, an unresolved choice between two vehicles, or a reschedule with no new date. Check how precise that rule is on the tune split. Record the rule as a new decision. It costs about 30 minutes, and the S1 gate already produces the rules-only scores needed to confirm it.

### 2. MAJOR: the dev-time token budget does not cover the planned runs, and the reply cache would return stale answers.
- **Where:** §4 "Tokens per day | 200K"; §9 "dev runs cache LLM replies by thread hash on disk"; §8 "a simulated run where the primary model is cut off at thread 130"; S1b "Live URL answers `/process`".
- **Arithmetic at the 900-token target:**
  - probe: 20 threads, about 18-30K
  - each tune iteration: 40 threads, about 36K
  - held-out run: 60 threads, about 54K
  - probe + 3 tune iterations + 1 held-out run is already about 190K, before any demo traffic on the live URL or a re-run after a fix.
  - The plan never checks this.
- **Cache bug:** a cache keyed only on the thread hash returns the old reply after a prompt change. Tune iterations then measure the previous prompt, and the cached replies' `usage` numbers become misleading.
- **Plan change:**
  - Key the cache on hash(prompt template + model + thread).
  - Bypass the cache for the results.json run.
  - Re-run only failing tune threads plus a small fixed sample per iteration.
  - Do plumbing and debug runs on the fallback model, which has its own quota per PLAN line 105.
  - Produce the "simulated cap" result for free. Run the held-out set once with the tier forced to fallback (separate quota) and once forced to rules-only (zero tokens). Then report the blend for a cap at thread 130 by arithmetic.
  - Schedule the final held-out run explicitly against the remaining quota.

### 3. MAJOR: the hosting plan is more than the brief requires, and it exposes the developer's key.
- **Where:** S1b "Deploy agent + mock tools to the free host"; §2 Nice "run it against the hosted agent"; §10 Q2.
- **What the brief requires:** a live URL for `/` and `/app`, and an agent that runs under `docker compose up` (BRIEF "What to submit" items 1, 3 and 4). A public `/process` is not required.
- **Why the plan is risky:** an open `/process` on the developer's Groq key draws on the same 200K/day pool that tuning and results.json depend on. Any visitor, or a grader clicking around, spends it. Two free services also means two cold starts in a row, plus a public, unauthenticated `/admin/reset` (mock-tools/app.py line 180).
- **Plan change:**
  - Deploy one service: the agent image, with the unchanged kit mock-tools app mounted in-process (for example as a sub-app). This keeps the kit file unchanged and gives one URL and one cold start.
  - The cockpit's default data should be traces baked in from the held-out run. This is honest, needs no key, and the demo always works.
  - If live mode stays, cap it hard (a small global daily thread count), or run the public instance with `LLM_API_KEY` unset so it uses the rules-only tier.
  - Cut S1b's gate to "`/` and `/app` live". That saves about 30-60 minutes of deploy debugging.

### 4. MAJOR: the schedule assumes parallel human attention and has no clock checkpoints or cut order.
- **Where:** §7 "Total about 20 h of the 33 left" (the task says about 32). "S4 and S5 run in parallel with S2-S3". §9 "UI in parallel by a separate agent". S3 "Label the 40 unlabelled (1 h)".
- **Why this is unrealistic:**
  - One person directing agents means review time adds up even when the agents run in parallel. 20 h of estimated work plus about 6-7 h of sleep leaves about 5 h of slack, and Docker and deploy work usually overrun.
  - Labelling 40 threads x 11 fields in 1 h means about 90 s per thread. Labels with `booked` status also need the exact `slot_id`, which requires checking availability.
  - Pre-filling labels from the agent's own output would bias the held-out set toward the agent. That is a risk to the 15 honesty points.
- **Plan change:**
  - Give each gate a wall-clock deadline in IST. Keep S6 starting no later than 08:59 on 12-10.
  - Write a cut order now: (a) rules-first gating, (b) cockpit dark mode and 375 px, (c) live mode, (d) cockpit polish beyond queue + thread + ticket + why panel.
  - Budget 2 h for labelling. If labels are pre-filled, use a different model from the agent, blind to the agent's prompt, and note that in DECISIONS.md.

### 5. MAJOR (cheap points): exact rules the schema states are missing from the post-rules step.
- **Where:** §5 step 4 lists only "urgency from date distance" plus escalation, lead, injection and forbidden actions.
- **What ticket.schema.json states, with no model judgement needed:**
  - urgency: "high: ... or any escalation"
  - issue_category: "Reschedule/cancel = none ... Payment/insurance threads = none unless a repair issue is the subject ... A complaint only about billing ... = none"
  - booking: `not_needed` when no slot is involved
  - D039: two vehicles and none named means `vehicle` is null
- **Why it matters:** urgency, issue_category, booking and vehicle are 4 of the 11 scored fields (score.py `FIELDS`). These overrides are a few lines each and easy to explain.
- **Plan change:** add these overrides to rules.py and to the tests in §6.
- **Also:** `sales_lead.evidence` is not scored (`field_matches` checks only `is_lead` + `interest`). Keep the substring check as a simple filter that drops quotes not found in the thread, with no retry logic.

### 6. MINOR: rules-first gating is a speculative S3 experiment.
- **Where:** D15, and S3 "rules-first gating experiment".
- **Why it can wait:** the brief's efficiency target is "at most 3 LLM calls and 4,000 tokens per thread", and efficiency is only 5 points. If the S0 probe lands at or below about 900 tokens, gating saves tokens nobody needs and adds a second intent path to defend in the interview.
- **Plan change:** run the experiment only if the S0 probe exceeds the budget. Otherwise drop it from S3 and list it in DECISIONS.md as "considered, not needed".

### 7. MINOR: the cockpit acceptance criteria include work that earns no points.
- **Where:** S4 "checked at 375/768/1024/1440, light and dark"; §6 `CHANGELOG.md`.
- **Why:** BRIEF frames the cockpit as a tool for "the person who uses this all day", which means a desktop screen. Dark mode plus a 375 px cockpit roughly doubles the visual QA for little scoring value. A CHANGELOG is not a deliverable.
- **Plan change:** check the cockpit at 1024 and 1440 in one theme. Keep the full breakpoint check for the landing page, which BRIEF says is judged on polish. Drop CHANGELOG.md.

### What is already right
- The pipeline is sound: one LLM call, a no-cache `create_ticket` with `Idempotency-Key = thread_id`, and the 100 s budget against the 120 s runner timeout.
- It reuses the kit's score.py, run_dev.py and mock-tools unchanged instead of rewriting them.
- Its reading of score.py in §3 is accurate.

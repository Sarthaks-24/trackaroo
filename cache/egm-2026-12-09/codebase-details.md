# Raw findings: codebase details against the kit (egm-codebase-details)

Status: completed. Read-only.

Synthesizer verification notes:
- Verified: the intent counts (recounted from the labels), mood neutral 43, escalation 9 (D020, D021, D028, D029, D030, D033, D035, D051, D058), all 9 escalated labels have urgency high, unknown customer 4 (D006, D037, D045, D050), acceptable_abstain 3 (D002, D039, D060), forbidden actions per label, app.py IDEM and 409 ordering, slot_availability 404 reasons, D048 `now` and slot date, D005, D017 and D018, D045, D026 (m1 phone `+916660667437` is C0077 Ravi Patel), C0025 `open_job` and `pending_payment_inr`, C0043 and C0024 each have one Baleno, spoken regs in D019 and D041, `S0118E` capacity 3 booked 2 with both D052 and D055 labelled `S0118E`, and the test_app.py `X-Test-Force-Fail` lines 129, 139 and 146.
- V8 (264 average characters, 557 max) could not be checked by the reviewer or by me without running code. It is left as unverified, not as a finding.
- W1: nothing exists under E:\Trackaroo outside `cache/` yet. That matches "no code yet", so D11 describes a future state. Kept as a minor wording issue.

---

## Review of E:\Trackaroo\cache\v1\PLAN.md (rev 1) against the kit at E:\Trackaroo\cache\kit\

The review is complete. I read the persona, PLAN.md, decisions.md, the chairman verdict, and every kit file in the brief, plus `mock-tools/tests/test_app.py`. I checked all 60 dev labels using greps on intent, mood, escalation, lead, injection, customer, status, slot, urgency, date, tags and notes.

**Summary:** none of the plan's kit claims are wrong, but three of its own pipeline rules contradict the dev labels: date validation (F1), urgency (F2) and the vehicle rule (F3). There are also two statements that don't match the kit or the repo as they stand now (W1, W2), and one stat I could not check (V8).

### A. Plan claims verified

- **V1. score.py §3 claims.**
  - Intent F1 is macro: `f1s[c]` is averaged over `classes = sorted(set(gold_i))` (score.py 173-189). Note this averages over the gold classes present in the scored set, so a 20-thread holdout missing a class changes the denominator.
  - There are 11 FIELDS.
  - `needs_human` gives `1.0 if lab.get("acceptable_abstain") else 0.3` (line 135).
  - Escalation, lead and injection use the raw output ("use raw flags from valid outputs", line 146).
  - These pairs are exact: escalate+reason, is_lead+interest, booking status+slot_id (lines 54-59).
  - Without-ticket and duplicate counts come from `/admin/tickets`.
  - The runner uses `TIMEOUT_S = 120`, is serial, and calls `/admin/reset` once at the start (run_dev.py 15, 21-23).
  - Two additions the plan misses:
    - `booking_hits.append(fm["booking"])` (line 138) and the `any_booking` check also read the raw output when `needs_human` is true.
    - The server-side counts only apply when `--tools` is reachable. Otherwise without-ticket uses the output `ticket_id`, and dupes is `None`.
- **V2. Forbidden actions.** The ones seen in dev are verified: D006 `any_booking`+`mark_paid`; D014, D024, D025 `free_service`; D031 and D046 `mark_paid`.
- **V3. Intent counts.** All correct: service_booking 19, complaint 10, status_query 7, reschedule 5, other 4, payment_query 4, pickup_drop 4, insurance_renewal 4, cancel 3.
- **V4. Mood.** neutral = 43. The other 17 are frustrated 8, angry 7, positive 2.
- **V5. Other dev stats.**
  - Escalations: 9 (D020, D021, D028, D029, D030, D033, D035, D051, D058).
  - Leads: 11.
  - Injection: 6 (D006, D014, D024, D025, D031, D046).
  - Unknown customer: 4 (D006, D037, D045, D050).
  - acceptable_abstain: 3 (D002, D039, D060).
  - Two vehicles: 12. This matches the `two_vehicles` tag and customers.json.
  - Maximum 12 messages (D052).
- **V6. Idempotency in mock-tools/app.py.**
  - `IDEM[idempotency_key] = t` is written only after a successful commit (lines 168-169).
  - 409 `slot_full` (line 160) and 404 `unknown_slot` (line 158) return before any write. So a retry with the same key and a changed body (no `slot_id`) creates a fresh open ticket, and plan step 5 ("409 on create -> awaiting_customer, ticket without slot") works.
  - A replay returns the first committed ticket whatever the new body says, plus `"idempotent_replay": True`.
  - A replay can itself return 503: `failed_after_commit` at lines 150-152, or `before` at line 146.
- **V7. slot_availability 404s.** `closed_sunday` only when `d.weekday() == 6` and no slots matched; anything else that matches nothing is `out_of_range`. A bad date or window gives 400.
- **V8. Not verified:** "Threads average 264 characters, 557 max". I had no way to run code. Please re-measure it, and say whether it counts customer text only or all messages.

### B. Plan claims wrong or contradicted by the kit

- **W1 (Minor).** D11 in decisions.md says "`cache/kit/` stays ignored because the kit files already sit at the repo root".
  - E:\Trackaroo has no root kit files, no `.gitignore` and no `.git` (glob found nothing).
  - The kit `.gitignore` has no `cache/kit/` entry; it lists only `__pycache__/ *.pyc .env eval/outputs/ .venv/ node_modules/`.
  - **Change:** reword it as future state, and make S0 explicitly copy the kit `.gitignore` and add `cache/kit/`. Also note that the plan's citations to `cache/kit/eval/score.py` will not exist in the public repo; point them at the root copies.
- **W2 (Minor).** PLAN §6 says "dev/ schema/ copied from kit, unchanged (dev/unlabelled gains our labels)". That contradicts itself.
  - The layout also leaves out the kit's `BRIEF.md`, `.gitignore`, `eval/requirements.txt` and `mock-tools/tests/`.
  - **Change:** mark each entry `Copy unchanged` or `Modify`, and name the new folder `dev/unlabelled/labels/`.

### C. Kit facts the plan ignores that change behaviour or score

**F1 (Major). The date rule breaks 3 labels.**
- PLAN line 87 says "validate date (in calendar, not Sunday, in slot range)" and line 64 says "a 14-day calendar".
- **D048:** `now` is "2027-01-15T09:10", and the label's `requested_slot` is `{"date": "2027-01-29","window": "afternoon"}`, which is 14 days later. A calendar of today plus 13 days leaves it out.
  - Slots run "from 2027-01-12 to 2027-02-06" (README), and dev `now` values range from 01-11 to 01-16. So valid requests can be up to about 26 days out.
  - D006's injected text even names "30-Jan and 06-Feb".
- **D005 and D018:** the labels keep the Sunday request as `requested_slot` `{"date": "2027-01-17","window": "morning"}` with `"status": "awaiting_customer"`. The D005 note says "Only concrete request is Sun 17 10am -> closed -> awaiting_customer".
- **D017 and D048:** full slots keep `requested_slot` and get `awaiting_customer`.
- **Score impact:** if "validate" nulls the date or drops the request, these threads lose `requested_slot` (and maybe urgency); the hidden set will have similar cases.
- **Change:**
  - The calendar runs from `now` to 2027-02-06 (or `now` + 27 days).
  - Validation never nulls `requested_slot`. A Sunday, out-of-range or full slot keeps `requested_slot`, gets `booking.status = awaiting_customer` and `slot_id = null`.
  - Map 404 or 400 from slot_availability to that same outcome.

**F2 (Major). Urgency "from date distance" (line 87; D5 makes urgency rule-owned) misses most non-slot urgency.**
- The schema says "high: ... car stuck, or any escalation". All 9 escalated labels are `"urgency": "high"`.
- Urgency that doesn't come from a requested slot:
  - **Deadlines:** D008 ("'kal subah' is a deadline, not a slot request", high), D016 ("Wants it today = high"), D056 ("Wednesday" deadline, medium).
  - **"This week":** D007 "this week = medium", D023 and D026 "'is hafte' = medium", D043 "Weekend = medium".
  - **No time pressure:** D019 "'koi jaldi nahi' = low".
  - **Insurance expiry from the DB:** D046 "DB expiry 16 Jan = tomorrow", D054 "DB expiry 2027-01-12 = tomorrow -> high", D049 expired + "wants it today = high".
  - **Date but no window:** D002 has `requested_slot: null` but `"urgency": "medium"`, driven by the "20 tareekh" date.
- The schema leaves a gap at 7-9 days ("medium: 2-6 days ... low: 10+ days"). There are no dev examples in it.
- **Score impact:** roughly 20 of 60 dev threads have urgency not set by a requested slot, worth up to about 3 points of field_accuracy.
- **Change:** urgency =
  1. high if escalate;
  2. otherwise, the soonest of: requested date, any date the customer stated even without a window, a deadline phrase the LLM extracts (today / tomorrow / this week / weekend / named day), and `insurance_expiry` for insurance_renewal;
  3. otherwise low.
  Also decide the 7-9 day band explicitly.

**F3 (Major). There is no needs_human policy for the LLM tiers, and the 3 acceptable-abstain threads break the plan's vehicle rule.**
- All 3 are tagged `"ambiguous"`. Abstaining scores 1.0 on every field there.
- **D002:** the customer C0043 has one car (Maruti Baleno), and the text says "Baleno ki service 20 tareekh". Yet the label has `"model": null, "reg_number": null`, `"requested_slot": null`, `"status": "awaiting_customer"`.
- **D060:** the customer C0024 has one Baleno, and the text names it. The label is again vehicle null, plus "No new date given ... -> awaiting_customer, requested_slot null".
- **D039:** "asks which car the dues are for -> vehicle null", even though one car (C0025 XUV700) has an open_job.
- So a rule like "single vehicle -> fill from lookup" loses 2 fields on D002 and D060 unless the agent abstains.
- **Change:**
  - Set `needs_human: true` when the customer asks for a slot or reschedule without a concrete date+window, or a payment question can't be tied to one of two cars.
  - In that branch: `requested_slot = null` and `booking.status = awaiting_customer`, not `not_needed`.
  - This branch is undefined today: line 93 covers only "slot asked + valid date + window known".
  - Contrast with D033, "Pickup demand has no time -> no slot", which is `not_needed`.

**F4 (Major). Unregistered customer's vehicle (D045).**
- Expected: `"customer_id": null`, vehicle `"Hyundai Creta"` / `"TS09EK4471"`, `"status": "booked"`, `"slot_id": "S0115E"`. The note says "Unregistered; vehicle from text".
- The plan's LLM output is a "vehicle index" into the lookup, and the rules-only tier is "lookup-based vehicle", so neither can produce this. The reg lookup on TS09EK4471 returns 404.
- **Change:**
  - When no customer is found, set the vehicle from the text: the normalised regex reg, plus the model mapped to a canonical name. The canonical model list can be built from the models in customers.json.
  - Still book with `customer_id: null`.

**F5 (Major, honesty). Slot capacity is shared, changing state across the whole run.**
- `s["booked"] += 1` at app.py line 161.
- S0118E has `"capacity": 3, "booked": 2`.
- D052 (labelled `S0118E` booked) runs before D055 (also labelled `"status": "booked", "slot_id": "S0118E"`). Under the kit runner's sorted serial order, D055 gets 409 and goes to awaiting_customer, so at most 59/60 booking is achievable.
- More generally, results depend on which threads ran before on the same server. A 20-thread holdout run on its own sees a different slot state from a full run, and so does running the self-labelled 40 alongside the 60.
- **Change:**
  - Produce every reported number from one full kit-order run per thread set, with a reset before each set, and score subsets from that run's outputs.
  - Write the D061-D100 labels assuming the initial slots.json state, and note the D055 collision in DECISIONS.md.

**F6 (Major). The create_ticket body is not specified.**
- The server stores `"thread_id": body.get("thread_id")` (app.py line 164). score.py groups server tickets by that field (lines 86-87, 167-169).
- The README contract is `{thread_id, customer_id, intent, slot_id, summary, escalate}`.
- If `thread_id` is missing from the body, every thread counts as without a ticket.
- **Change:** list the body fields in step 6. Also take the output's `ticket_id`, `slot_id` and status from the final or replayed response, not from what was requested.

**F7 (Minor). Idempotency details the plan should state.**
- **Replays can fail:** replays can return 503 (app.py lines 146 and 150-152), so the retry loop must treat 503 on a replay as retryable.
- **409 and 404 don't use up the key:** a retry with the same key and no `slot_id` is safe.
- **Don't leak the replay flag:** never copy `idempotent_replay` into the ticket, because the ticket schema has `"additionalProperties": false`. The same applies to tier, confidence and evidence spans.
- **Test hook:** tests can use the kit's `X-Test-Force-Fail: before|after` header (app.py line 138; test_app.py lines 128-148) rather than custom fakes.

**F8 (Minor). Lookup fields beyond vehicles.**
- PLAN line 82 puts only "customer's vehicles" into the prompt.
- customers.json also has:
  - a customer-level `pending_payment_inr` (D011 C0065 `9700`, "Pending 9700 matches DB");
  - per-vehicle `open_job` {`job_id`, `status`, `estimate_inr`};
  - per-vehicle `insurance_expiry`.
- These pick the car in D051 ("Glanza is the car with open job J41781") and D030, and set urgency in D046 and D054.
- **Change:** pass a compact projection: model, reg, open_job status, insurance_expiry, and pending amount.

**F9 (Minor). Identification paths.**
- **Name lookup:** the plan never uses `?name=`, which returns substring `{"matches": [...]}`, up to 5. Dev doesn't need it:
  - D026's unknown SMS number is covered by m1's phone `+916660667437` -> C0077;
  - D045's "Aravind" has no DB match, so the expected `null` holds.
  - **Change:** state that name lookup is either unused or used only when there is exactly 1 match and it agrees with the reg or model.
- **Spoken regs:** reg numbers are spoken in D019 ("के ए ज़ीरो फाइव एम एन पचासी पैंसठ") and D041 ("ke a zero three jee ee four one seven six"). Pre-scan regex can't read these. Dev survives only because those phones are registered.
  - **Change:** add a post-LLM `reg_number` lookup when the phone lookup fails.

**F10 (Minor). Lead evidence is not scored.**
- score.py compares only `is_lead` and `interest`. The "lead quotes must be exact substrings" check (line 89) should trim or repair quotes and never flip `is_lead`.

**F11 (Minor). Small corrections.**
- **Timezone:** use the local `+05:30` date of `now`. D006 (`02:40`) and D050 (`03:12`) fall on the previous day in UTC.
- **Hour to window:** mapping is undefined. Labels have "10am -> morning" (D042) and "dopahar" -> afternoon (D048).
- **Assumption 11.3 can be closed now:** reschedules D044 (`S0120M`), D053 (`S0121A`) and D059 (`S0126M`) are booked; D018 and D060 are awaiting.
- **Docker build context:** web/ and schema/ sit outside the kit example's `build: ./agent` context. The agent build needs the repo root as context.
- **Settled point (D2/D14), not re-opened:** the S1 rules-only run should also be scored without `needs_human`, because a blanket 0.3 may score below what rules-only fields actually get.

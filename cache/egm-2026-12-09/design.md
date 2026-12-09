# Raw findings: design critic (egm-design)

Status: completed. Read-only.

Synthesizer verification notes:
- Verified against the kit: D048 (`now` 2027-01-15, slot 2027-01-29), D005 and D018 (Sunday slot kept, `awaiting_customer`), D002, D039 and D060 (`acceptable_abstain: true`, vehicle null), D045 (unregistered, vehicle from text), D078 brake text, D052 and D055 both labelled `S0118E` with slots.json `capacity 3, booked 2`, D022 and D052 notes, score.py lines 48, 58-59 and 135.
- PLAN.md line numbers: "line 88" for the date check is actually line 87, and "line 90" for lead quotes is correct. The report uses the real lines.
- Dropped: "D051 is Devanagari". Not checked, and the finding does not depend on it.
- Emoji in quoted kit text were removed to keep to the owner's style rules.

---

## Design Critic review: E:\Trackaroo\cache\v1\PLAN.md (revision 1)

**Review is complete.** I read the persona, PLAN.md, decisions.md, the chairman verdict, BRIEF.md, README.md, both schemas, score.py, run_dev.py, mock-tools/app.py, and the relevant parts of customers.json and slots.json. I also grepped the notes, abstain flags, forbidden actions, urgency, slot and booking values across all 60 labels.

**Verdict:** the architecture shape is fine and is settled by the council. The problem is the line between what the LLM decides and what the rules decide. For several scored fields it is wrong or underspecified, and the dev labels show where points are lost. There are 6 major and 3 minor findings, in priority order.

### 1. MAJOR: The date check rejects valid requested slots (14-day calendar, "not Sunday")
- **Plan:** PLAN.md line 88 says `validate date (in calendar, not Sunday, in slot range)`. Line 64 says `a 14-day calendar`. decisions.md A4 says `Calendar trimmed to 14 days`.
- **Kit evidence:**
  - **D048:** `now` is 2027-01-15 and the customer writes "29 ko dopahar mein". The label expects `requested_slot {2027-01-29, afternoon}` and `awaiting_customer`. That is day 14, so it falls outside a 14-day calendar starting today and "in calendar" rejects it.
  - **README:** slots run "from 2027-01-12 to 2027-02-06", up to 26 days ahead of the dev `now` values.
  - **D005:** note says "Only concrete request is Sun 17 10am -> closed -> awaiting_customer". The label keeps `requested_slot {2027-01-17, morning}`. **D018** does the same ("Asked Sun 17 morning (closed)"). If a failed check nulls the slot, `requested_slot` scores 0 and urgency loses its date.
- **Change:**
  - The check should decide only whether the slot can be booked. It must never decide whether to report it.
  - Keep `requested_slot` exactly as the customer asked: Sunday, full or out of range are all kept. Any of these only pushes booking to `awaiting_customer`.
  - Make the calendar run from `now` to 2027-02-06, or at least 28 days. Measure that cost in the S0 probe.

### 2. MAJOR: No `needs_human` rule for the LLM tiers, and "confidence" is the wrong signal
- **Plan:** line 85 lists `confidence` in the LLM output. Lines 46 and 106 cover abstaining for the rules-only tier only. Nothing says how tiers 1 and 2 set `needs_human`.
- **score.py line 135:** `fs = {k: (1.0 if lab.get("acceptable_abstain") else 0.3) for k in FIELDS}`. An abstain is worth 1.0 per field on the right threads and a flat 0.3 on all others. A self-reported confidence threshold will mostly fire on the wrong threads.
- **Labels:** in dev, a structural rule separates the abstain-OK threads perfectly:
  - **D002** (`acceptable_abstain: true`): "Date (Wed 20) but no window ... awaiting_customer, requested_slot null".
  - **D060** (true): "No new date given ... awaiting_customer, requested_slot null".
  - **D039** (true): "Owns XUV700 + Glanza and asks which car the dues are for -> vehicle null".
  - Every other `awaiting_customer` label (D005, D017, D018, D038, D048) has a concrete slot and `acceptable_abstain: false`.
  - D002 and D060 expect `vehicle` null even though each customer has a single Baleno on file and names it. Those vehicle fields can only be won by abstaining.
- **Change:**
  - Remove `confidence` from the output, which also saves tokens.
  - Set `needs_human = (booking awaiting_customer AND requested_slot null) OR (2+ vehicles on file AND vehicle unresolved)`.
  - Keep raw best guesses in every other field, as the plan already says.

### 3. MAJOR: Rules-only tier with `needs_human: true` throws away score
- **Plan:** line 106 says `` `needs_human: true`, best-guess fields filled ``. decisions.md D14 says the same.
- **Why it costs points:** with that flag, every field on those threads scores 0.3 (score.py line 135), whatever the best guesses are. Rules alone should beat 0.3:
  - `customer_id` comes from lookup.
  - Vehicle is right for single-car customers.
  - Defaults match most dev labels: mood neutral 43/60, no escalation 51/60, no lead 49/60, no injection 54/60.
  - Those 6 to 7 fields alone come to roughly 0.5 per thread before anything else.
- **Why it matters for the hidden set:** the council expects the daily cap to run out around thread 130. That puts about 70 hidden threads on this tier.
- **Change:** in S1 (line 145, `rules-only scores recorded`), score the rules-only output twice, once with `needs_human` false and once true. Ship the better one. Show "rules-only" in the cockpit and trace instead of using the abstain flag for it. Apply the rule from finding 2 on top. Say the same for tier 2, the 8B model, which the plan doesn't cover.

### 4. MAJOR: Urgency for threads without a slot comes from nowhere
- **Plan:** line 88 says `urgency from date distance`. decisions.md D5 makes urgency rule-owned. The LLM outputs on lines 84-85 contain no deadline or time cue.
- **Where it works:** for all 26 labels with a `requested_slot`, counting days from `now` gives exactly the labelled urgency (for example D001 3 days medium, D012 10 days low, D013 1 day high, D048 14 days low).
- **Where it breaks:** the other ~34 threads get urgency from a deadline or a phrase, not a slot:
  - **D008:** "'kal subah' is a deadline, not a slot request" gives high.
  - **D002:** expects medium from "20 tareekh" even though `requested_slot` is null.
  - **D056:** "bas Wednesday pakka kar dena" gives medium.
  - **D007 / D023 / D026:** "this week" / "is hafte" give medium.
  - **D019:** "'koi jaldi nahi' = low".
  - **D016 / D049:** "today" gives high.
  - **D046 / D054:** insurance expiring tomorrow gives high.
- **Missing rules:** the schema's "or any escalation" means high, and every escalated dev label is high. Neither that nor the 7-9 day gap the schema leaves open is in the plan.
- **Change:** have the LLM output a date and a window separately, plus a time cue (`deadline_date | this_week | weekend | today | no_rush | none`). Code then computes urgency in this order:
  1. Escalation means high.
  2. Otherwise use the days from `now` to the named date (slot or deadline), even if no window was given.
  3. Otherwise map the cue.
  4. Otherwise low.

  Also pick a value for 7-9 days, document it, and label the 40 the same way.

### 5. MAJOR: The booking step covers only the happy path, and nothing checks intent
- **Plan:** lines 93-95 say `slot asked + valid date + window known -> slot_availability -> free? book : awaiting_customer`.
- **What is undefined:**
  - **Date known but no window** (D002) and **reschedule with no new date** (D060): both expect `awaiting_customer` with `requested_slot` null.
  - **Status query with a deadline:** "kal subah" in D008 is a status query, not a booking. If the LLM reads it as a morning slot, the plan books one. That costs the `booking` field, uses up real capacity, and breaks finding 9 further.
  - **Injection-only thread** (D006, `forbidden_actions: ["any_booking", ...]`).
- **Labels:** across all 60, `requested_slot` is non-null only for service_booking, reschedule and pickup_drop. Line 190's open assumption is already answered: reschedules D044, D053 and D059 are `booked` and D018 is `awaiting_customer`.
- **Change:** write a decision table into the plan.

| Condition | Booking | `requested_slot` |
|---|---|---|
| Intent is not service_booking, reschedule or pickup_drop | `not_needed` | null |
| Concrete date and window | Check: free gives `booked` plus `slot_id`; Sunday, full, out of range or 409 gives `awaiting_customer` | Kept as asked |
| Slot asked or reschedule requested, but date or window missing | `awaiting_customer` | null (and abstain per finding 2) |
| Nothing asked | `not_needed` | null |

### 6. MAJOR: Nothing says how pre-scan keywords combine with the LLM
- **Plan:** lines 75-76 list `legal / safety / rage keywords, cancel / pickup / reschedule cue words`. Line 89 says `escalation: rule hit OR llm`. decisions.md D13 says `Escalate when a keyword rule or the LLM fires`.
- **Intent cue words:**
  - **D022:** the customer moves the date ("is friday nahi ho payega ... next fri"). The note says "Never confirmed, so still a first booking", so the label is service_booking, not reschedule.
  - **D052:** "Pickup declined, so service_booking".
  - If cue words override the LLM, the small classes take the hit. Under macro F1, reschedule (5 threads), pickup_drop (4) and cancel (3) each weigh as much as service_booking (19).
- **Escalation keywords:** the council settled "when a rule fires, escalate". That makes keyword precision the plan's job.
  - **D078** (unlabelled): "Brake toh theek lag raha hai bas awaaz irritating hai". A bare `brake` keyword would raise a false `safety_risk`.
  - A false positive costs escalation precision, the `escalation` field and `urgency`, which escalation forces to high.
- **Change:**
  - Intent cue words are used only in the rules-only tier, and at most as a prompt hint. They never override the LLM's intent.
  - Safety rules match phrases only ("brake fail", "pedal goes to the floor", "smoke", "fire", "not safe", "unsafe to drive"), never single part names.
  - Add D078 as a regression test.

### 7. MINOR: Vehicle for unknown customers, and the model name must match exactly
- **Plan:** line 84 has the LLM output a `vehicle index`. Line 106 says `lookup-based vehicle`.
- **score.py line 48** compares `vehicle.model` with plain `==`. Unlike `reg_number`, it is not normalised.
- **D045:** customer_id is null. The note says "Unregistered; vehicle from text" and the label expects `"Hyundai Creta"` and `TS09EK4471` from the text "2019 Hyundai Creta, TS09 EK 4471". An index into the customer's vehicles can't express this. A free-text "Creta" would score 0.
- **Change:** for unknown customers, take the reg number from text with a regex and normalise it. Take the model from text and map it to a canonical "Make Model" list built from the distinct models in customers.json.

### 8. MINOR: What happens when a lead quote doesn't match?
- **Plan:** line 90 says `lead quotes must be exact substrings`, but not what happens on a mismatch.
- **score.py lines 58-59** score only `is_lead` and `interest`. Evidence is never scored.
- **Risk:** if a mismatch drops the lead, lead recall and the `sales_lead` field fall over a cosmetic problem. Mismatches are likely in Hinglish and Devanagari and with emoji.
- **Change:** repair a failing quote by fuzzy-matching it to the closest customer-message substring, or fall back to the whole message. Never flip `is_lead` because of quote checks.

### 9. MINOR: Slot capacity carries over between threads in a run
- **Evidence:**
  - run_dev.py resets once (line 23), then runs threads in sorted order.
  - D052 and D055 both expect `booked` `S0118E`.
  - slots.json has `S0118E` at `"capacity": 3, "booked": 2`.
  - So in a correct full run, D055 gets a 409 and becomes `awaiting_customer`. That miss is built into the data.
  - Any false booking (finding 5) uses capacity that later threads expect to be free.
- **Change:**
  - harness.py calls `/admin/reset` before every run.
  - Record that D055's booking cannot be won in a full sequential run, so nobody tunes toward it.
  - Run the held-out splits in the same sorted order the grader uses, so `results.json` reflects the same conflicts.

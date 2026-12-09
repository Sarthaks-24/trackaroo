# Raw findings: style (egm-style)

Status: completed. Read-only.

Synthesizer verification notes:
- Every quote was checked against PLAN.md and decisions.md and matches. When I read the files I also saw no em dashes, en dashes, "!" or emoji, which agrees with the reviewer.
- Finding 6 (D13 understates the cost of a false escalation) is confirmed by score.py: a false positive also lowers `escalation_precision`. Since `urgency` "high: ... or any escalation" in ticket.schema.json, it can also cost the urgency field.

---

Style review of E:\Trackaroo\cache\v1\PLAN.md (rev 1) and E:\Trackaroo\cache\v1\decisions.md

I read the persona file, both target files and nothing else. I checked the mechanical rules with a search, and both files pass: there are no em dashes or en dashes, no "!", no emoji and no non-ASCII characters. Every dash in the files is a plain hyphen, for example "1-3 s", "S2-S3" and "rules-only". Headings use sentence case. So all the findings below are about calibration, vague wording and claims that would be hard to defend in an interview.

1. **Major. Groq rate limits are stated as fact with no source or date.** (PLAN §4 table, decisions D1)
   - D1 says: "Official free limits 30 RPM, 1K RPD, 8K TPM, 200K TPD". It gives no link and no date checked.
   - PLAN §4 builds the whole token budget on "200K", "8K" and "1K".
   - PLAN §10 Q3 then asks whether the account shows these models "with the expected limits". So the plan itself treats them as unverified.
   - Action: CALIBRATE. Cite the Groq limits page and the date it was read, or tag the figures [ASSUMPTION] until Q3 is answered.

2. **Major. A cost is reported as measured before the measurement exists.** (decisions A4)
   - A4 says: "kept the table because it costs about 100 tokens". Its reason column says: "Cost measured in the probe".
   - The S0 probe has not run yet (PLAN §7: "D1 locked by amendment" only after S0). Recording a decision on an unmeasured number as if it were measured is the hardest claim here to defend.
   - Action: CALIBRATE. Write "estimate about 100 tokens, to be measured in S0".
   - The same row's "Hinglish date phrases are hard to parse with rules" has no evidence behind it. Tag it [ASSUMPTION].

3. **Major. Targets and derived figures are written as facts.** (PLAN §1 table, §4 table)
   - §1 says "One LLM call per thread, about 900 tokens". 900 is a target (§4: "Target 900"), not an observed value.
   - §4 says "About 8 threads a minute at 900 tokens. A 200-thread run takes about 25 minutes of LLM time". This is arithmetic on unverified limits (8K / 900 is about 8.9 a minute, and 200 x 900 / 8K is 22.5 min). Neither figure is labelled an estimate.
   - Action: label both "estimate" and show the formula, or write "target".

4. **Major. A rumour is used as a risk with no decision attached.** (PLAN §9, row 2; decisions D3)
   - §9 says: "Groq free daily requests reportedly drop on 14 Dec 2026 (unconfirmed)". It gives no source and no new value. The mitigation, "Same chain", names no action.
   - It also sits uneasily with §4's "Not binding at one call per thread" without saying whether that still holds after the drop.
   - D3 has the same problem: "free promo for Nemotron 3 Ultra reported ended".
   - Action: CALIBRATE. Give the source and the new limit, and state whether it falls inside the grading window. If neither is known, DROP it.

5. **Major. Load-bearing claims are not tagged as assumptions.** (PLAN §5 tier 2, decisions D2, D16, D7)
   - D2 and §5 say: "Groq limits are per model, so one key covers both". The whole fallback design depends on this, it has no source, and Q3 is still open.
   - D16 says: "Graders may only set the three documented LLM variables".
   - D7 says: "Mock server commits before some 503s". This is fine if it was read from `mock-tools/` code, but then cite the file.
   - Under the owner's rules, these need [ASSUMPTION] tags or a source.

6. **Major. A scoring claim is understated and contradicts PLAN §3.** (decisions D13)
   - D13 says: "Escalation recall is a named metric; a false positive costs one field".
   - PLAN §3 says the scorer reports "escalation recall/precision". A false positive also lowers precision, so "costs one field" is not accurate.
   - Action: CALIBRATE. State both costs and why recall is preferred.

7. **Minor. Some wording is vague, unmeasurable or reads as marketing.** (PLAN §1 table, §4 rules)
   - "scores well on the brief's 100 points"
   - "One excellent screen a service advisor would use all day"
   - "Bold, original, polished"
   - "so 429s are rare"
   - None of these can be checked. S4 and S5 already list concrete gates (breakpoints, features, one-sentence pitch), so point to those. For 429s, give a measurable bound such as "0 unrecovered 429s in the held-out run".

8. **Minor. Some rationales are weak, and one table has a structural fault.** (decisions)
   - D10 reason: "Honesty is 15 points". In an interview this reads as "honest because it scores". Give the real reason (the held-out split avoids inflated claims), as A5 already does.
   - D6: "Models are bad at weekday arithmetic" is a blanket judgement with no evidence. Narrow it, or tag it [ASSUMPTION].
   - In the amendments table (header "ID | Amends | Decision | Reason"), rows D12 to D16 put a topic ("Result cache", "Escalation") in the "Amends" column. They are new decisions, not amendments. Move them to the main table or add a separate header.
   - D11 is listed before D10.

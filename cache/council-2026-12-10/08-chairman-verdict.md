# Council verdict: blind labels, 10 spot-check ids (2026-12-10)

Scope: D066, D068, D073, D076, D082, D083, D086, D090, D091, D092 of the 40 blind labels. The other 30 were not reviewed. Five advisors (Contrarian, First Principles, Expansionist, Outsider, Executor) read thread, label, schema, precedent labels and read-only mock slot data. The anonymised peer-review round was skipped: the five reports converged and the labels cannot change now. No label was edited.

## Where the council agrees
- No label is clearly wrong. Correct by all five: D073, D076, D082, D083, D086, D091. D068 is correct for four, soft for one.
- Slot facts hold on the live mock: Sat 16 Jan morning and evening are full, S0119M and S0121M are free, 2027-02-10 is out of range.
- No sales lead was under-called. D073 (exchange) is the one real lead and it is caught.

## Where it clashes
- D092 reg number: Contrarian and Executor lean wrong (no state code was spoken); First Principles and Expansionist accept it because Bellandur makes KA safe.
- D090 mood: neutral versus frustrated; intent complaint is accepted by all.
- D066: booked with vehicle unknown versus awaiting_customer. The label's own notes already say it is a hard call.

## Blind spot caught
Verified by me: in `dev/labelled/threads/D041.json` a spoken state code is written "ke a zero three"; in D092 the transcript says only "ka zero three", so "KA" was inferred, not heard. The label sets `acceptable_abstain: false` on top of that, which is overconfident.

## Recommendation
Change nothing. The held-out run is already under way, and labels never change after it starts (A5, D22). Record in DECISIONS.md: 10 of 40 blind labels reviewed by an AI council, 0 wrong, 3 defensible either way (D066, D090, D092), and D092 should have had `acceptable_abstain: true`. Say the owner's own spot-check count was not stated.

## One thing first
Write that note into DECISIONS.md once the held-out numbers are in.

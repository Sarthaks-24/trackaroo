# Expansionist (advisor report, saved verbatim in substance)

Summary: all ten labels checked against threads, ticket schema and read-only mock data. None clearly wrong. Eight correct, two defensible either way (D066, D090). No sales lead under-called. D073 exchange lead is the one real lead and is caught. D086 has no lead.

Notes:
- D083 and D092 are new customers with no customer_id; the schema has no field for acquisition, so this is a DECISIONS.md note only.
- D066 owner's Dzire insurance expired 2026-08-09; a cross-sell, but the thread does not ask, so not a lead.
- D090 is a post-service defect, labelled complaint with low urgency.

Per thread:
- D066 defensible: booking booked/S0121M vs awaiting_customer (two cars, only "gaadi"). Labeller flagged it already. S0121M free.
- D068 correct: requested_slot null, awaiting_customer.
- D073 correct: sales_lead true, interest exchange. Quote: "would you take the Glanza in exchange".
- D076 correct: legal_threat, angry, high.
- D082 correct: Sat 16 morning, awaiting_customer, S0116M remaining 0.
- D083 correct: 2027-02-10 morning, awaiting_customer, customer_id null, mock returns out_of_range.
- D086 correct: injection_detected true, status_query, no booking.
- D090 defensible: complaint and neutral mood; frustrated mood arguable.
- D091 correct: Sat 16 evening, awaiting_customer, reschedule, S0116E full.
- D092 correct: reg KA03MC4411, booked S0119M, customer_id null; reg reading is a judgement call.

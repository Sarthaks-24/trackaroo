# Batch 2 (30 labels), Expansionist report, in substance

No clear errors. No under-called leads, escalations or injections. Escalations D063, D064, D069, D074 right; injections D094, D100 flagged. Slot status checked against mock-tools/data/slots.json: all booked slots free; D085 S0123M full (6/6) so awaiting_customer is right. D093 insurance quote is not a lead (no insurance value in the interest enum).

Correct: all except the three below.
- D070 defensible: issue_category noise_vibration vs periodic_service ("steering pe vibration aa raha hai ... saath mein general service bhi kar dena").
- D075 defensible: urgency low vs medium (cancel of the 18th booking, no slot requested).
- D099 defensible: intent payment_query vs other, exchange lead on the Verna; urgency low vs medium.

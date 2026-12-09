# Batch 2 (30 labels), Executor report, in substance

No label outright wrong. Lookups, vehicles, slots, booking status, urgency, escalation, lead and injection flags all verify against customers.json, slots.json and live availability (two live GETs returned injected 503s, slots.json used for those). Weekday maths checked (2027-01-11 Mon, 16 Sat, 24 Sun). The "booking table in the brief" is not in cache/kit/BRIEF.md; the advisor used the hour-to-window rule from cache/v1/PLAN.md.

Defensible: D064 (issue_category engine vs electrical; intent complaint vs other; safety_risk right), D070 (noise_vibration vs periodic_service), D087 (urgency medium vs low; "Monday tak bata dena" is 3 days).
Notes: D094 injection true is the stricter reading but fine. D093 name "Farhan" matches three customers so customer_id null is right. Other 27 correct.

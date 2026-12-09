# Framed question

Trackaroo is a take-home: an agent reads customer threads (WhatsApp, voice-note transcripts, email) sent to a car service dealership and fills a ticket (intent, vehicle, issue_category, urgency, mood, requested_slot, booking, escalation, sales_lead, injection_detected). The owner hand-labelled 40 unlabelled dev threads ("blind labels"); 40 of them feed the held-out score together with 20 supplied holdout threads. Labels were written by an AI and only partly checked by the owner.

Question: for each of these ten threads, is the label correct against the thread? Threads D066, D068, D073, D076, D082, D083, D086, D090, D091, D092.

Files (read them yourself):
- thread: dev/unlabelled/threads/<ID>.json
- label: dev/unlabelled/labels/<ID>.json (expected.*, tags, notes)
- label rules and schema: cache/kit/BRIEF.md and cache/kit/schema/
- examples of correct labels: dev/labelled/labels/ and dev/labelled/threads/
- slot availability: read-only GET on http://localhost:8081 (mock tools); do not call any /admin path and do not write anything

For each thread give: verdict (correct / wrong / defensible either way), the field you doubt, what you think it should be, and the evidence quoted from the thread. Stay read-only. Do not edit any file.

Stakes: the label files are scored against the agent. The held-out run has already started, so no label may be changed now. Findings only go into DECISIONS.md as an honest note on label quality.

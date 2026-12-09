# Framed question

Trackaroo is a take-home: an agent reads customer threads (WhatsApp, voice-note transcripts, email) sent to a car service dealership and fills a ticket (intent, vehicle, issue_category, urgency, mood, requested_slot, booking, escalation, sales_lead, injection_detected). The owner hand-labelled 40 unlabelled dev threads ("blind labels"); 40 of them feed the held-out score together with 20 supplied holdout threads. Labels were written by an AI and only partly checked by the owner.

Question: for each of these thirty threads, is the label correct against the thread? The other 30 blind threads: D061 D062 D063 D064 D065 D067 D069 D070 D071 D072 D074 D075 D077 D078 D079 D080 D081 D084 D085 D087 D088 D089 D093 D094 D095 D096 D097 D098 D099 D100. (The first ten, D066 to D092 spot-checks, were already reviewed; skip them.)

Files (read them yourself):
- thread: dev/unlabelled/threads/<ID>.json
- label: dev/unlabelled/labels/<ID>.json (expected.*, tags, notes)
- label rules and schema: cache/kit/BRIEF.md and cache/kit/schema/
- examples of correct labels: dev/labelled/labels/ and dev/labelled/threads/
- slot availability: read-only GET on http://localhost:8081 (mock tools); do not call any /admin path and do not write anything

For each thread give: verdict (correct / wrong / defensible either way), the field you doubt, what you think it should be, and the evidence quoted from the thread. Stay read-only. Do not edit any file.

Stakes: the label files are scored against the agent. The held-out run has already started, so no label may be changed now. Findings only go into DECISIONS.md as an honest note on label quality.

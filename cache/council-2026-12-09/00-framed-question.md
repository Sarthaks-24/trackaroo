# Framed question for the council

A solo developer is doing a 33-hour take-home (deadline 2026-12-10 11:59 IST) for an AI engineer internship at Trackaroo. They must build a Service Desk Agent for a car dealership: it reads short Hinglish/Hindi/English WhatsApp/SMS threads, returns one structured JSON ticket per thread (intent, vehicle, issue, urgency, mood, requested slot, booking, escalation, sales lead, injection flag, needs_human, usage), books service slots through deliberately flaky mock tools (15% HTTP 503, 1-3 s delay, some failures after commit, so idempotency matters), escalates angry or legal-threat customers, and finds hidden sales leads with quoted evidence. They must also ship a service-advisor cockpit UI at `/app` and a product landing page at `/` on one live URL, a 1-page DECISIONS.md, a results.json of self-reported dev metrics, and their AI session logs.

Constraints: free LLMs only (Groq free tier, Gemini free tier, OpenRouter `:free`, or Ollama). Graders run the agent on a hidden 200-thread set with their own keys for the same models. Target at most 3 LLM calls and 4,000 tokens per thread on average. Groq `openai/gpt-oss-120b` free limits: 30 RPM, 1K RPD, 8K tokens/min, 200K tokens/day. OpenRouter free models: 50 requests/day without a $10 credit purchase. The developer does not want to pay.

Scoring (100): hidden-set accuracy 30 (macro intent F1 over 9 intents, 11-field accuracy, escalation recall), robustness 15 (injection, tool failures, no duplicate tickets), efficiency 5, cockpit UI/UX 15, landing page 10, honesty of claimed vs measured numbers 15, code quality and AI direction 10. `needs_human: true` scores each field 0.3 unless the label marks abstain acceptable (3 of 60 dev threads). Every thread must have exactly one ticket on the tool server.

Dev data: 60 labelled threads (avg 264 chars, max 12 messages), 40 unlabelled. Intents skewed: service_booking 19, complaint 10, status_query 7, others 3-5 each. 12 threads have customers with two vehicles. 6 contain prompt injection.

Read these files before answering (read-only, do not edit anything):
- `E:\Trackaroo\cache\v1\PLAN.md` (the plan under review)
- `E:\Trackaroo\cache\v1\decisions.md`
- `E:\Trackaroo\cache\kit\BRIEF.md`, `E:\Trackaroo\cache\kit\README.md`
- `E:\Trackaroo\cache\kit\schema\ticket.schema.json`, `E:\Trackaroo\cache\kit\eval\score.py`
- Optionally a few threads/labels in `E:\Trackaroo\cache\kit\dev\labelled\`

The question: Is this plan the best way to maximise the 100-point score in about 33 hours with free models only? What specifically should change (architecture, model choice, time split, eval honesty, UI scope, risks)?

What is at stake: an internship offer. A final-round interview will question the developer on everything submitted.

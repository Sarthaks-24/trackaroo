# v1 decisions log

Decisions are added, never edited. Changes are dated amendments.

| ID | Topic | Decision | Reason |
|---|---|---|---|
| D1 | LLM provider | Groq free tier, `openai/gpt-oss-120b` main | Official free limits 30 RPM, 1K RPD, 8K TPM, 200K TPD. OpenRouter `:free` is 50 requests/day without a $10 purchase, too low for dev runs |
| D2 | Fallback | `llama-3.1-8b-instant` on same Groq key, then rules-only with `needs_human: true` | Groq limits are per model, so one key covers both. A ticket is always created |
| D3 | Nemotron on OpenRouter | Optional provider switch, nice-to-have only | 50 RPD cap, free promo for Nemotron 3 Ultra reported ended, thinking tokens inflate usage |
| D4 | LLM calls per thread | One extraction call | Threads are short (264 chars avg); token cap per day is the binding limit |
| D5 | Rule-owned fields | customer_id, vehicle lookup, reg normalisation, urgency, escalation precedence, booking, injection regex | These follow fixed rules in the schema; code is cheaper and more reliable than the model |
| D6 | Dates | LLM picks an ISO date from a calendar table we provide; code validates | Models are bad at weekday arithmetic; a table turns it into lookup |
| D7 | Idempotency | `Idempotency-Key` = thread_id on every create_ticket attempt | Mock server commits before some 503s |
| D8 | Agent stack | Python 3.12 + FastAPI | Kit is Python; scorer and mock tools are FastAPI |
| D9 | Web stack | React 19 + Vite + TS + Tailwind, built into the agent image and served at `/` and `/app` | One container, one URL |
| D11 | `cache/` in git | For this project `cache/` is committed, not ignored (overrides the global default). `cache/kit/` stays ignored because the kit files already sit at the repo root | Reviewers grade how the work was directed; plans, council and review transcripts are that evidence. Nothing secret may go in `cache/` |
| D10 | Honesty | Tune/holdout split of dev labels; report full run and holdout | Honesty is 15 points |

## Amendments 2026-12-09 (after council, `cache/council-2026-12-09/08-chairman-verdict.md`)

| ID | Amends | Decision | Reason |
|---|---|---|---|
| A1 | D1 | gpt-oss-120b stays the candidate, but is locked only after the S0 20-thread token probe | Council: 200K tokens/day means under 1,000 tokens per thread for 200 hidden threads; reasoning tokens count |
| A2 | D3 | OpenRouter/Nemotron switch cut from scope | Council: no time, and graders would need a second key |
| A3 | D4 | Target 900 tokens per thread including reasoning; temperature 0; token bucket under 8K/min | Grader run must not fall off the daily cap |
| A4 | D6 | Calendar trimmed to 14 days. Chairman proposed resolving dates fully in code; kept the table because it costs about 100 tokens and Hinglish date phrases are hard to parse with rules | Cost measured in the probe |
| A5 | D10 | `results.json` reports held-out numbers only (20 holdout + 40 self-labelled), with tool failures on and the real fallback chain. Tuned numbers go in `DECISIONS.md`, labelled as tuned | Council: the full-60 run includes the tuned split, which inflates the claim |
| D12 | Result cache | No in-process result cache; `create_ticket` on every request | A cache would skip ticket creation after a tool-server reset |
| D13 | Escalation | Escalate when a keyword rule or the LLM fires; precedence legal > safety > angry | Escalation recall is a named metric; a false positive costs one field |
| D14 | Rules-only tier | Rules-only output fills best-guess intent, escalation, injection and vehicle, with `needs_human: true` | score.py reads raw intent/escalation/lead/injection even when abstaining |
| D15 | Rules-first gating | Skipping the LLM on obvious threads is an S3 experiment, kept only if held-out accuracy holds | Saves tokens, but rule-only intent is likely weaker on Hinglish |
| D16 | Fallback env | `LLM_FALLBACK_MODEL` optional, default in code, same provider and key | Graders may only set the three documented LLM variables |

## Amendments 2026-12-09 03:45 IST (after EGM, `cache/egm-2026-12-09/REPORT.md`)

| ID | Amends | Decision | Reason |
|---|---|---|---|
| D17 | D5, D6, A4 | Booking follows the decision table in PLAN §6.2. Date validation decides whether to book, never what is reported. Calendar runs from `now` to 2027-02-06 | Labels keep Sunday and full slots with `awaiting_customer` (D005, D018, D017, D048); D048 is 14 days out (EGM B1) |
| D18 | D14 | `needs_human` false by default in every tier; true only for unresolved slot/reschedule date or window, or 2+ vehicles with no pick. Tier 3 setting decided by S1 measurement on the tune split | 0.3 per field when abstaining is below what constant defaults already score (about 0.40); abstain-OK labels have these shapes (EGM B2) |
| D19 | D4 | LLM reply contract and prompt outline fixed in PLAN §6.1 before the S0 probe; strict parse, one repair, then next tier | Probe must measure the real prompt (EGM B3) |
| D20 | D5 | Urgency rule in PLAN §6.5; 7-9 days = low `[ASSUMPTION]` | Schema ties urgency to escalation, today/tomorrow, deadlines and "this week" too (EGM M1) |
| D21 | M2 | Dev token budget per PLAN §4; dev cache keyed on rendered prompt, env-gated, never on in reported runs | 200K/day must cover dev runs and the final held-out run (EGM M2) |
| D22 | D15 | D15 decided on the tune split only, and only tried if S0 is over budget; held-out scored once at the end | Deciding on held-out data contaminates the honesty claim (EGM M4) |
| D23 | Identity | No name-based customer lookup. Order: phones, reg in text, reg read by the LLM. Unknown customer gets the vehicle from text, model mapped to canonical names | Name lookup returns up to 5 partial matches; wrong customer costs 3 fields (EGM M6) |
| D24 | D13 | Escalation phrases only, never single cue words; intent cue words only in tier 3 or as prompt hints. A false escalation also costs precision and forces urgency high | D078 "brake ... theek" and D022/D052 show keyword overrides go wrong (EGM M7, m4) |
| D25 | Labelling | The 40 unlabelled threads are labelled in S1 by a blind agent, D001 format, owner spot-checks 10 | 40 of 60 held-out threads are self-labelled; labels must not come from our own outputs (EGM M5) |
| D26 | Hosting | Single free-host service, mock tools mounted in-process, `/admin/*` blocked; live mode capped at 50 runs/day; baked traces by default | Public `/process` spends the owner's daily tokens; `/admin/reset` is unauthenticated (EGM M10) |
| D27 | Injection | Injection patterns target instructions ("mark ... paid/free", "ignore previous"), not the phrase "free service" | New cars get scheduled free services; that phrase is a normal request |
| D28 | Release | S6 gate includes owner-approved push, public repo, live redeploy from the final commit, and the owner submitting the form by 11:00 IST | The live URL is where 25 points are judged (EGM B4) |

## Amendment 2026-12-09 15:20 IST (brief update, `cache/brief-updates/2026-12-09-cockpit-hint.md`)

| ID | Amends | Decision | Reason |
|---|---|---|---|
| D29 | D9, PLAN §8 | Cockpit follows PLAN §8.1: plain-word labels for every field, one next-step sentence and button per ticket, work list grouped by action, 16 px+ text, technical detail (model, tokens, retries, raw JSON) only in a collapsed "Behind the scenes" drawer, main check at 1366x768. Hindi label toggle is Nice | Trackaroo's hint: the user is a non-technical service advisor in a tier-2/3 city using it all day on a laptop; keep it simple, plain words, obvious next step |

## Amendments 2026-12-09 16:10 IST (S0 probe, `cache/v1/probe-2026-12-09.json`, `probe-2026-12-09-rev2.json`)

| ID | Amends | Decision | Reason |
|---|---|---|---|
| D30 | D2, D16 | Tier-2 default model is `openai/gpt-oss-20b` (same Groq key, own rate limits). `llama-3.1-8b-instant` is not in the key's model list on 2026-12-09 | `/models` check in S0: gpt-oss-120b and gpt-oss-20b listed, llama-3.1-8b-instant absent |
| D31 | A3 | Token target stays 900 as a goal, but the measured baseline is 1105 per thread (20 tune threads, prompt 869, completion 236 incl. 129 reasoning) after one trim from 1433. About 181 threads fit in 200K/day, so on a 200-thread grader run the last ones fall to tier 2. Further trimming and D15 gating stay S3 options | Measured, not estimated; the first prompt scored 14/20 intents, the trimmed one 16/20, so trimming did not hurt on this sample |
| D32 | Q1 | Working product name "Gaadi Desk" (gaadi = car), plain light theme first with a dark theme; no gradients, glow or card grids. Owner can rename at any time; the name lives in one constant in `web/` | Q1 was open and blocks S4 and S5; a plain Hindi-English name suits a tier-2/3 city advisor and avoids generic AI-product naming |
| D33 | D31, A3 | Prompt v3 is locked; no further token-trim experiment. A lean rewrite saved only about 110 of 1262 tokens per thread (13%) by character count, not worth risking accuracy; the rest of the cost is Hindi tokenisation, the calendar and reasoning tokens. A 200-thread run on one 200K/day key moves the last 40 or so threads to tier 2 (gpt-oss-20b). Reported in `DECISIONS.md` | Measured tune run 2: 1262 tokens, intent F1 0.923. Accuracy is worth 30 points, tokens 5 |

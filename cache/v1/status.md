# v1 status (newest first)

## 2026-12-10 01:50 IST: S6 held-out run, cap simulation, traces baked, placeholders filled (push NOT done)
- Held-out run (60 threads, all tier 1, `eval/runs/20261209T195605Z`, `results.json`): intent_f1 0.903, field_accuracy 0.943, escalation_recall 0.857 (6 of 7), lead_recall 0.875, injection 0.333 (1 of 3), avg_tokens 1243, 1.0 calls, p50 8.8 s. 0 duplicates, 0 missing tickets, 0 schema errors, 0 errors. Not retuned.
- Cap simulation (`eval/runs/20261209T200814Z-sim-cap`): a real Groq daily cap on tier 1 hit after 7 threads (before the simulated cutoff at 39), so 53 of 60 ran on tier 2. intent_f1 0.812, field_accuracy 0.912, escalation 1.0, lead_recall 0.625. This is not the planned 65% split; reported as such.
- AI council reviewed all 40 blind labels: 0 wrong, 12 judgement calls (`cache/council-2026-12-10/`). Owner spot-check count not stated. No label changed.
- Done: traces baked from the held-out run, DECISIONS, CHANGELOG, README, OPERATIONS filled. 357 pytest pass, 5 skipped (no `web/dist`). Secret scan of the staged files clean.
- Not done: Docker image rebuild (Docker not running), live URL placeholders (README, docs/API.md, DECISIONS Render note), push, deploy.

## 2026-12-09 17:14 IST: S4 Hindi label toggle on the cockpit
- Central en/hi table in `web/src/lib/strings.ts` (131 keys, parity script `npm run check:strings`, also run by `npm run build`), toggle beside the theme toggle, choice kept in localStorage `gd-lang`, `lang="hi"` on the root. Axe: 0 violations in Hindi (1366 and 375, light and dark) and in English. Screenshots in `cache/v1/ui-shots/cockpit-hi-*.jpg`. Hindi copy not reviewed by a native speaker.

## 2026-12-09 17:25 IST: S3 tune run 2 (prompt v3 plus review fixes), tune split, not held-out
- `cache/v1/s3-tune-run2/` (outputs, score.txt, 40 traces). intent_f1 0.923, field_accuracy 0.912, booking_accuracy 0.925, lead recall and precision 1.0, escalation recall and precision 1.0, injection 1.0, 0 duplicates, 0 missing tickets, 0 schema errors, 0 forbidden-action violations. All 40 threads ran on tier 1; no fallback tickets (D055 now fine). Run 1 of the same prompt family: 0.817 / 0.887.
- avg tokens 1262.4 (up from 1187.8: the added intent and lead guidance), avg calls 1.0, latency p50 8.9 s, p95 14.2 s. At this size 200K tokens/day covers about 158 threads, so a 200-thread grader run would move the last ones to tier 2 (D31 stays open). A trim experiment is planned for after the Groq reset.
- Remaining intent misses: complaint 0.714 and status_query 0.667 per-intent accuracy.
- Groq tokens used in the 12-09 UTC day: about 192K of 200K. No more real calls until 05:30 IST. Owner will swap in a different key for the final runs (owner said "late at night").
- Plan after the reset or key swap, in order: (1) optional prompt trim run on the tune split, (2) held-out run via `python eval/harness.py` (writes `results.json`), (3) cap simulation via `--sim-cap`, (4) bake traces, trim `DECISIONS.md` to one page and fill every `[S6:` placeholder, (5) owner approves push, repo public, Render deploy, form.

## 2026-12-09 IST: review fixes (12 findings checked, all real or partly real; no LLM or network calls)
- Fixed in 4 commits ("Fix: ..."). 1: malformed 200 body raises Unavailable (tiers fall through). 2: only `e.daily` parks a model until 00:00 UTC; other long 429s cool the model down for min(retry_after, 180 s). 3: bucket queue time counts against max_wait, call timeout reserved, `_create` always gets 25 s. 4: usage kept when `_analyse` fails; `json_validate_failed` counts as a billed call. 5: `clean_reply` coerces every field (table-driven test). 6: ISO dates must be YYYY-MM-DD; schema fallback keeps customer_id, ticket_id and every valid field. 7: availability deadline t0+75, LLM and lookups end at t0+65. 8: text from the first injection match on is masked for escalation, stuck, reg, phone and model scans (flag kept). 9: 3 phones plus 3 regs. 10: run-sample uses `sample-<id>`, trace rules_fired starts with `sample_run:<id>`. 11: tier 3 "15 feb" and "I am" fixed. 12: `probe_tokens.py` uses `asyncio.run` and typed errors (not run).
- Verified: 362 pytest pass (parametrised garbage tests count individually). Rules-only run on all 60 labelled threads over HTTP (mock tools, default failures): intent_f1 0.692, field_accuracy 0.873 (same as S1), 60/60 schema valid, 0 duplicates, 0 missing tickets, 0 errors.
- Not verified: any real Groq call. Cockpit /api/run-sample stays unauthenticated, capped at 50 per day.
- Open: the mock tools server started for the regression (Windows PID 6416, port 8081) could not be stopped from here; stop it by hand.

## 2026-12-09 S6 prep: harness, baked traces, security checks (no real run, no LLM call)
- Built: `eval/harness.py` (held-out = 20 holdout + 40 self-labelled; one `run_threads`, one `score()`; fetches every trace; refuses with exit 2 and no `results.json` on a dev-cache hit, a stale or missing trace, or a simulated cap without `--sim-cap`; writes `eval/runs/<UTC>/` with outputs, score.txt, score.json, traces, manifest.json; root `results.json` has only the 5 brief keys; `--sim-cap` writes `<ts>-sim-cap/` only; `--dry-run`). `scripts/bake_traces.py <run-dir>` copies traces to `agent/app/fixtures/baked/` after checking TraceRecord keys and the ticket schema; `main.load_fixtures` now also loads that folder. `pytest.ini` limits root pytest to `agent/tests` and `eval/tests` (the kit copy under `cache/kit` clashed on a test basename).
- Security: `pip-audit` found 16 advisories (starlette 0.41.3 via fastapi 0.115.6, pytest 8.3.4); bumped `fastapi==0.166.0`, `pytest==9.2.0`, re-audit clean. `npm audit --omit=dev` in `web/`: 0. New: body size limit (413 over 256 KB on `/process`, 4 KB elsewhere, 411 for chunked), handover `by` must be a 1 to 80 character string (422).
- Verified: 109 pytest pass (85 old, 8 harness, 16 security and baking), also in a clean venv with the bumped pins; `python eval/harness.py --dry-run` OK (60 threads). Temp venv deleted.
- Not verified: a real harness run against live servers (needs the owner's Groq budget), docker image rebuild with the bumped pins, bake script on real traces.

## 2026-12-09 18:30 IST: S1b, S2 done; S3 run 1 on the tune split
- S1b (254634a): multi-stage Dockerfile, `start.sh`, SPA serving, `render.yaml`, `docs/DEPLOYMENT.md`, `docs/ENVIRONMENT.md`. Verified by running compose and a single `docker run` container; `/admin/*` of the mock tools is not reachable from outside. Not done: the owner deploy; `render.yaml` not run on a real Render account.
- S2 (65d4175): tiers, token bucket, 429 handling, dev cache, SIM cutoff; 85 tests pass. Tune run 1 (old prompt): intent_f1 0.735, field_accuracy 0.883, avg tokens 1104.5, 1.0 calls.
- S3 run 1 (`cache/v1/s3-tune-run1/`, prompt changed: intent is the main ask not the last line, side asks go to lead, issue_category rule, lead hints): intent_f1 0.817, field_accuracy 0.887, booking_accuracy 0.875, lead_recall 0.889, escalation recall and precision 1.0, injection 1.0, 0 duplicates, 0 missing tickets, 0 schema errors. avg tokens 1187.8 (worse, D31 still open), avg calls 0.975.
- One thread (D055) came back as the internal fallback ticket with 0 LLM calls. Re-run alone it worked (booked S0118E, tier 1). Cause not found because that run did not keep traces; `scripts/run_split.sh` now saves every trace.
- Remaining tune misses (run 1): reschedule vs service_booking when the day changes inside one chat (D022, D052, D057); complaint read as pickup_drop or service_booking (D029, D033, D035); issue_category none where a fault is named (D030, D051, D055); urgency (5). Prompt edited again for the first two (not yet run).
- Groq budget: about 145K of the 200K tokens in the current UTC day are used (resets 05:30 IST). No more real runs tonight; next real run after 05:30 IST.

## 2026-12-09 16:11 IST (system clock): S2 gate result (agent track)
- Built: `agent/app/tiers.py` (tier chain, 429 and 5xx rules, repair, SIM cutoff), async `call_llm` with token bucket (8,000/min per model), exhausted-until-00:00-UTC state and env-gated dev cache in `llm.py`, `llm` trace steps, free-slot list in the `slot_availability` step detail, escalation spans grown to whole words. `LLM_PROVIDER` other than `groq` runs tier 3 only (tests use it). Post-rules already routed LLM output through `clean_reply`, booking, urgency, escalation (legal > safety > angry, phrase OR LLM) and exact-substring lead quotes; no change needed there.
- Tests: 85 pytest pass (54 existing plus S1 additions, 26 new in `test_s2.py`: bucket pacing and reconcile, fenced JSON, repair, short 429 retry, long and daily 429 to tier 2, tier 2 fail to tier 3, under 40 s to tier 3, usage sums all attempts, dev cache flag, SIM cutoff, total outage gives one ticket). No Groq calls in tests.
- Real run: 1 smoke call (D002) plus ONE tune-split run, 40 threads, gpt-oss-120b, mock tools FAILURE_RATE 0.15, no dev cache. Raw files in `cache/v1/s2-tune-run/`.
- Tune numbers (tuned split, not held-out): intent_f1 0.735, field_accuracy 0.883, booking_accuracy 0.800, escalation recall 1.000 / precision 1.000, lead recall 0.444 / precision 1.000, injection 1.000, duplicate_tickets 0, threads_without_ticket 0, schema_invalid 0, errors 0, forbidden violations 0.
- Cost: avg_llm_calls 1.000 (no repair, no 429), avg_tokens 1104.5 (prompt 873, completion 232), max 1288. Over the 900 target (D31 baseline unchanged). Tiers: 40 at tier 1, 0 at tier 2 or 3. Latency p50 8.9 s, p95 14.5 s.
- Rules-only baseline on the same split was intent_f1 0.651, field_accuracy 0.895: the LLM lifts intent but field accuracy is slightly lower (booking and issue_category regress).
- Main failure classes (details in the S2 report): (1) intent read from the last customer message only, so "other" when the thread ends with "let me check with my husband", "thank you" or a second ask (D017, D042, D048, D049, D043, D053, D027); (2) leads missed, lead recall 0.444 (D015, D032, D042, D045, D053); (3) complaint or safety threads read as pickup_drop or service_booking (D029, D035); (4) issue_category none where periodic_service, ac, tyres, battery, electrical expected (D017, D022, D025, D030, D048, D051, D055, D057, D058); (5) service_booking vs reschedule when a first booking is moved before being confirmed (D022, D057).
- Not run: SIM cutoff against the real API, forced-429 against the real API (both covered by mocked tests only).

## 2026-12-09 19:00 IST: S1b built (deployable single container), owner deploy NOT done
- Built: multi-stage `agent/Dockerfile` (node build of `web/`, then python image with agent, schema, dev threads, mock tools, `web/dist`), `agent/start.sh` (starts mock tools on 127.0.0.1:8081 only when `SERVE_MOCK_INTERNAL=1`), `main.py` serves `/`, `/app`, SPA fallback, `/assets`, `render.yaml`, `docs/DEPLOYMENT.md`, `docs/ENVIRONMENT.md`, `.dockerignore`, 5 new tests in `agent/tests/test_static.py` (59 pass).
- Verified with `docker compose up -d --build`: /health 200, / and /app 200 (867 B shell), /api/tickets 200, /api/samples 12 items, POST /process D001 returns a schema-shaped ticket, mock tools on :8081 answer. Single container via `docker run` with SERVE_MOCK_INTERNAL=1: /process works with internal mock tools, host port 8081 unreachable, `/admin/tickets` through the public port returns the app shell (not tickets), admin works only from inside the container.
- Not verified: render.yaml on a real Render account (keys checked against the Render blueprint docs only), free plan numbers (from memory plus docs, owner should confirm), the live URL, a real LLM call (dummy key used).
- Owner still to do: push (needs approval), create Render account, New Blueprint, paste `LLM_API_KEY`, run the curl checks in `docs/DEPLOYMENT.md`.

## 2026-12-09 17:30 IST: S4 and S5 built (commit 7ae09b8)
- Cockpit `/app` and landing `/` in `web/` (React 19, Vite, TS, Tailwind v4; Archivo and Hind self-hosted; Lucide icons; taxi black and marigold, light and dark). Build passes; main JS 69.5 kB gzip. axe: 0 violations at 1366x768 light and dark, both routes. Keyboard-only run of the main flow passed. 24 screenshots in `cache/v1/ui-shots/` (not committed yet, 3.2 MB). Main session viewed cockpit 1366 light and the full landing page: matches the plan.
- Not verified: real phone, Safari, Firefox, screen reader. Live handover POST not exercised; Done, Confirmed, Pass to sales and Call customer are browser-only (no endpoint).
- Open items for the agent side: evidence span for D035 is cut mid-word ("n't feel safe"); "nearby free slots" needs `steps[slot_availability].detail.free` as a list; static serving of `web/dist` from the agent not wired yet.
- Hindi toggle not built (Nice).

## 2026-12-09 17:55 IST: S1 gate result (agent track)
- Built in `agent/app/`: `tools.py` (retries, steps), `dates.py` (urgency), `rules.py` (pre-scan, vehicle, lead, needs_human, booking table, tier 3 extractor), `pipeline.py` (flow plus the single `extract()` seam), `main.py` (in-memory trace store, `/api/*`, sample runs capped 50/day), one fixture trace `SAMPLE-001`.
- Tests: 54 pytest tests pass (retry on 503, idempotency with `X-Test-Force-Fail` before and after commit, no duplicate on repeated `/process`, every booking-table row, urgency, injection, D022, D052/D055 409 race, D078, all 60 labelled threads at 15% failures: all valid, one ticket each).
- Real HTTP run, 60 labelled threads, mock tools at FAILURE_RATE 0.15 and 1-3 s delays, kit `run_dev.py` + `score.py`: schema_invalid 0, errors 0, duplicate_tickets 0, threads_without_ticket 0 (tier 3 only, so these are rules-only numbers: intent_f1 0.692, field_accuracy 0.873).
- Tune split (40 threads), rules-only, needs_human experiment (D18): forced true = field_accuracy 0.335, intent_f1 0.651; rule-based (false unless 6.6) = field_accuracy 0.895, intent_f1 0.651. Kept rule-based as default. `TIER3_NEEDS_HUMAN=1` stays as an experiment flag.
- Caveat: escalation and injection phrases were extended from reading all 60 labelled threads (plan allows Hinglish variants from dev threads), so rules-only escalation 1.0 on tune is optimistic for the holdout. Tier 3 scores above are not held-out numbers.
- Not done in this entry: owner spot-check of 10 blind labels (still pending).

## 2026-12-09 16:10 IST: S0 gate result
- Gate passed: compose starts both services, stub agent returns schema-valid tickets (60/60, `schema_invalid` 0), missing env var exits naming it, 3 pytest tests pass. Commit `2e73aa3`.
- Token probe, 20 tune threads, gpt-oss-120b, 0 429s, 0 parse failures. First prompt: 1433 mean (max 1566), intent 14/20. Main session trimmed the prompt (compact calendar, tighter guide): 1105 mean (max 1266), prompt 869, completion 236 of which reasoning 129, intent 16/20. Still over the 900 target (D31).
- Groq `/models` for this key lists gpt-oss-120b and gpt-oss-20b, not llama-3.1-8b-instant. Tier-2 default becomes gpt-oss-20b (D30).
- Tokens used on 12-09 so far: about 51K of 200K (two probes plus the first check). Remaining tune runs at about 44K each: 3 more.
- S1 build agent started (tools client, rules, booking table, pipeline, trace API, tests).

## 2026-12-09 15:40 IST: "go" given, S0 started
- Owner added `LLM_API_KEY` to `.env` (only that variable; non-secret defaults for `LLM_PROVIDER`, `LLM_MODEL`, `LLM_FALLBACK_MODEL`, `MOCK_TOOLS_URL` live in `docker-compose.yml`).
- Prompt template written by the main session: `agent/app/prompts/extract.md` (§6.1 contract, placeholders NOW, CALENDAR, CUSTOMER, THREAD).
- S0 build and token probe delegated to an implementer agent.
- Blind labelling of the 40 unlabelled threads (an S1 item) started early in parallel: it reads only the kit, never our prompt or outputs, so starting before S0 closes does not weaken D25. Writes to `dev/unlabelled/labels/`.
- 15:45 IST: blind labels done, 40 files in `dev/unlabelled/labels/` (D061-D100). Main session re-counted: intents service_booking 10, complaint 6, pickup_drop 5, status_query 4, insurance_renewal 4, reschedule 4, payment_query 4, cancel 2, other 1; booking 14 booked, 5 awaiting, 21 not_needed; 6 escalations; injections D086, D094, D100. Format matches the kit labels (`expected` omits evidence, needs_human, usage). Hard calls the owner should spot-check first: D066 (booked though vehicle unclear), D068, D073 (intent kept status_query, exchange as lead), D076, D082, D083, D086, D090, D091, D092 (spoken reg). Owner spot-check of 10 still pending (S1 gate).
- Checkpoints rebased from "go" (IST): S0 17:00, S1 20:00, S1b 21:00, S2 01:00, S3 03:00, S4/S5 UI track by 06:00, S6 starts 12-10 08:00 (unchanged), form by 11:00.

## 2026-12-09 15:20 IST: brief update on the cockpit
- Trackaroo emailed a cockpit hint (non-technical advisor, tier-2/3 city, laptop, plain words, obvious next step). Saved in `cache/brief-updates/`; plan §8.1 and D29 added; S4 gate updated.
- Schedule: no "go" yet, so the IST checkpoints in PLAN §10 (S0 07:00, S1 11:00) are stale. About 20.5 h remain; checkpoints get rebased at "go".

## 2026-12-09 04:00 IST: ai-logs export set up
- `scripts/export_ai_log.py` turns a session export zip into `ai-logs/<date>-<nn>-<topic>/` (active branch only, cut at a marker prompt, emails and key-like strings redacted, readable `session.md` plus raw `session.jsonl` and subagent transcripts).
- Checkpoint: `ai-logs/2026-12-09-01-planning/` starts at the prompt "okay so from now we will start logging"; the earlier approach discussion is excluded as the owner asked. Redaction check: 0 hits.
- Re-run at the end of each session with the same out dir to refresh it.

## 2026-12-09 03:45 IST: EGM review done, plan revision 2
- EGM report: `cache/egm-2026-12-09/REPORT.md` (4 blockers, 12 majors, 11 minors) plus 8 raw reviewer files. Key citations re-checked against kit labels and data by the main session.
- `PLAN.md` is now revision 2; `PLAN-rev1.md` keeps the post-council version. Decisions D17-D28 added.
- Not adopted: dropping 375 px/dark checks and CHANGELOG (conflict with owner rules). Optional transforms (structured date refs) held until S0 shows the need.
- Next: owner reads the plan and says "go". S0 needs the owner to put a Groq key in `.env`.

## 2026-12-09: council review done, plan revised
- Council transcript: `cache/council-2026-12-09/` (framed question, 5 advisors, 5 anonymous peer reviews, chairman verdict).
- Plan revised to revision 1; pre-council draft kept as `PLAN-draft0.md`. Amendments A1-A5, D12-D16 in `decisions.md`.

## 2026-12-09 03:10 IST: plan drafted
- `PLAN.md` and `decisions.md` written. No code written yet.

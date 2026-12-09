# Operations

For hosting steps see `DEPLOYMENT.md`. For variables see `ENVIRONMENT.md`.

## Run

| Goal | Command (PowerShell or Git Bash, repo root) |
|---|---|
| Start agent and mock tools | `docker compose up --build` |
| Start in the background | `docker compose up -d --build` |
| Stop | `docker compose down` |
| Health | `curl -s http://localhost:8000/health` |

The agent needs `LLM_API_KEY` in `.env`. If a required variable is missing the agent exits at start-up and names it.

## Logs

| What | Command |
|---|---|
| Agent output | `docker compose logs -f agent` |
| Mock tools output | `docker compose logs -f mock-tools` |
| Per-thread detail | `GET /api/tickets/{thread_id}`: tier, model, tokens, every tool attempt with its status, rules fired |

On Render use the service Logs tab.

## Daily Groq token budget

Limits for `openai/gpt-oss-120b` on the free tier, from Groq's rate-limit page on 2026-12-09: 30 requests per minute, 8,000 tokens per minute, 1,000 requests per day, 200,000 tokens per day. They are per model and the day resets at 00:00 UTC (05:30 IST). Re-check them before a grading window.

Measured cost on the 40 tune threads: 1,104.5 tokens per thread (S2 run) and 1,187.8 (S3 run 1). A full 40-thread run costs about 44K to 48K tokens, so four or five runs use a day. A 200-thread grader run needs about 220K to 240K at that rate, above the cap.

What happens at the cap:

1. Groq returns a 429 that names a per-day limit.
2. The agent marks that model exhausted until 00:00 UTC and tries the next tier (`openai/gpt-oss-20b`, which has its own limits).
3. If tier 2 is also capped, tier 3 (rules only) answers. Every thread still gets a valid ticket and a tool ticket. Accuracy is lower, and the trace shows `tier: 3`.
4. A restart forgets the exhausted marker, so the first call after a restart tries tier 1 once more.

Live runs on the public cockpit (`POST /api/run-sample/{id}`) are capped at 50 per UTC day. The cockpit then shows saved tickets only.

Do not set `LLM_DEV_CACHE=1` on a shared or live host. It stores LLM replies on disk under `.llm-cache/` (ignored by git) and exists only to save tokens while developing.

## Reset state

| What | How |
|---|---|
| Mock tool tickets and slot bookings | `curl -X POST http://localhost:8081/admin/reset` (local compose only). `eval/run_dev.py` does this itself at the start of every run |
| Agent traces, handovers, live-run counter, exhausted-model markers | Restart the agent: `docker compose restart agent` |
| Dev LLM cache | Delete the `.llm-cache` folder |

## Render free tier

- The service spins down after about 15 minutes without traffic. The next request takes up to about a minute.
- Memory is lost on spin-down or restart: traces, handovers, the live-run counter, and the mock tool server's tickets and bookings (it runs inside the same container).
- Open the URL before a demo or a grading window.
- `/admin/*` of the mock tools listens on 127.0.0.1 inside the container and is not reachable from outside.

## Held-out harness

`python eval/harness.py --agent http://localhost:8000 --tools http://localhost:8081` runs the final held-out evaluation, once. It does this:

1. Copy the 20 holdout threads and the 40 self-labelled threads (`dev/unlabelled/`) with their labels into temp folders.
2. Run each thread once against the agent and score once with the kit scorer, with the mock tools failing at 15% and the real tier chain.
3. Refuse to write results if any thread was served from the dev cache, if a trace is missing or older than the run, or if `SIM_TIER1_CUTOFF` or `LLM_DEV_CACHE` is set in its shell.
4. Write `eval/runs/<timestamp>/` and `results.json` with `intent_f1`, `field_accuracy`, `escalation_recall`, `avg_llm_calls`, `avg_tokens`.

`python eval/harness.py --dry-run` checks the held-out set (60 threads, all labelled, no overlap with the tune split) without starting anything. `--sim-cap` writes only `eval/runs/<timestamp>-sim-cap/` and never `results.json`. To make the traces visible in the cockpit, run `python scripts/bake_traces.py eval/runs/<timestamp>` and rebuild the image.

The tune and holdout splits alone can be run with `scripts/run_split.sh <tune|holdout> <out-dir>` (Git Bash or WSL). It starts its own agent on port 8000 and mock tools on port 8081, so run `docker compose down` first. It needs `LLM_API_KEY` exported in that shell, and it spends real tokens: about 44K for 40 threads. It writes `outputs/`, `score.txt` and `traces/` into the out dir.

Run the holdout split once at the end only. The tune split was used to choose the prompt and rules.

## Cap simulation

Goal: see what happens when tier 1 hits its daily cap partway through a run, without waiting for a real cap.

1. Stop compose (`docker compose down`).
2. In Git Bash: `export SIM_TIER1_CUTOFF=0.65 SIM_TOTAL=60`.
3. Run `scripts/run_split.sh holdout <out-dir>` (or the same for the final held-out set).

After 65% of `SIM_TOTAL` tier 1 calls, tier 1 raises a simulated daily-cap 429. The agent then marks the model exhausted and the rest of the threads run on tier 2 and tier 3. `SIM_TOTAL` defaults to 200. Compare `score.txt` with a run without the flag. This uses real tokens for the threads before the cutoff and for tier 2 after it. Result on 2026-12-10: a real Groq daily cap on tier 1 hit after 7 of 60 threads, before the simulated cutoff at 39, so 53 threads ran on tier 2. intent_f1 0.812, field_accuracy 0.912, escalation_recall 1.0, lead_recall 0.625, avg_tokens 1268, 0 errors, 0 duplicates, 0 threads without a ticket. Held-out run without the cap: intent_f1 0.903, field_accuracy 0.943.

## Tests

| What | Command |
|---|---|
| Agent, no real LLM calls | `cd agent` then `python -m pytest tests` |
| Web build | `cd web` then `npm install` then `npm run build` |

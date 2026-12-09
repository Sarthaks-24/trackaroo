# Gaadi Desk

An agent that reads a car dealership's WhatsApp and SMS threads, writes one structured ticket per thread, books the slot the customer asked for, hands angry or legal-threat customers to a human, and flags hidden sales leads with the customer's own words as evidence.

Gaadi Desk is the working product name (Trackaroo Round 2 take-home, Service Desk Agent). It lives in one constant in `web/src/brand.ts`.

Live URL: <https://trackaroo.onrender.com> (landing page at `/`, advisor cockpit at `/app`, agent at `POST /process`).

## Who it is for

- Service advisors at a dealership, who work from the cockpit at `/app`. It uses plain words and shows one next step per ticket.
- Dealership owners, who see the product pitch at `/`.
- Graders and engineers, who call `POST /process` and read the "Behind the scenes" drawer for model, tokens, retries and raw JSON.

## Run it locally (Windows first)

You need Docker Desktop, and a free Groq key from https://console.groq.com/keys.

1. Copy the example env file and add your key.

   ```
   copy .env.example .env
   ```

   Open `.env` and replace `change-me` after `LLM_API_KEY=` with your Groq key. Nothing else needs to change. Never commit `.env`.

2. Start the agent and the mock tool server.

   ```
   docker compose up --build
   ```

   | Address | What |
   |---|---|
   | http://localhost:8000/ | Landing page |
   | http://localhost:8000/app | Cockpit |
   | http://localhost:8000/health | Health check |
   | http://localhost:8081/health | Mock tool server (kit) |

3. Try one thread (PowerShell or Git Bash):

   ```
   curl -s -X POST http://localhost:8000/process -H "Content-Type: application/json" --data-binary "@dev/labelled/threads/D002.json"
   ```

### Run the kit evaluation against it

The kit scripts need `pip install -r eval/requirements.txt` once. The agent and mock tools must be running (step 2). `run_dev.py` resets the mock tool server at the start of every run.

```
python eval/run_dev.py --agent http://localhost:8000/process --tools http://localhost:8081 --threads dev/labelled/threads --out eval/outputs
python eval/score.py --outputs eval/outputs --labels dev/labelled/labels --tools http://localhost:8081
```

To score only the 40 tune threads or the 20 holdout threads, `scripts/run_split.sh tune <out-dir>` (Git Bash or WSL, Python on PATH, `LLM_API_KEY` exported) starts its own agent and mock tools on ports 8000 and 8081, so stop compose first. It makes real Groq calls.

My own held-out harness (`eval/harness.py`) is not built yet. See `docs/OPERATIONS.md`.

### Run the tests

| What | Command |
|---|---|
| Agent (pytest, no real LLM calls) | `cd agent` then `python -m pytest tests` |
| Web (type check and production build) | `cd web` then `npm install` then `npm run build` |

The agent tests need `pip install -r agent/requirements.txt`. Node 22 is used for the web build.

## How it works

```mermaid
flowchart TD
    T[POST /process: one thread] --> P[Pre-scan: reg numbers, phones, injection and escalation phrases]
    P --> L[customer_lookup: phone, then reg number in text]
    L --> M[One LLM call, JSON reply]
    M -->|tier 1| M1[openai/gpt-oss-120b]
    M -->|429 or failure, tier 2| M2[openai/gpt-oss-20b]
    M -->|both down, tier 3| M3[Rules only]
    M1 --> R[Post-rules in code: vehicle, urgency, escalation, lead quotes, injection, needs_human]
    M2 --> R
    M3 --> R
    R --> B[Booking: slot_availability and the decision table]
    B --> C[create_ticket once per thread, Idempotency-Key = thread_id on every attempt]
    C --> S[Trace store, in memory]
    S --> K[Cockpit at /app via /api/*]
    C --> O[Ticket JSON returned to the caller]
```

Details are in `docs/ARCHITECTURE.md`.

## Tech stack

| Part | Choice | Why |
|---|---|---|
| Agent | Python 3.12, FastAPI | The kit, its scorer and the mock tools are all Python and FastAPI |
| LLM | Groq free tier, `openai/gpt-oss-120b`, fallback `openai/gpt-oss-20b` | Free, no card, one key covers both models, and the brief allows Groq |
| Tool calls | httpx, async | Retries with backoff and a time budget per thread |
| Validation | `jsonschema` against `schema/ticket.schema.json` | The scorer gives 0 for a ticket that fails the schema |
| Web | React 19, Vite, TypeScript, Tailwind v4 | Small bundle, built into the agent image, one container and one URL |
| Fonts and icons | Archivo and Hind (self-hosted), Lucide SVG | Hind covers Devanagari, so Hindi messages render in the same family |
| Deploy | Docker, Render free web service | Free, one service serves the API, `/` and `/app` |
| Tests | pytest for the agent, kit scorer for accuracy | No network in tests |

## Repo layout

| Path | What |
|---|---|
| `agent/app/` | The service: `main.py` (routes), `pipeline.py` (flow), `tiers.py` and `llm.py` (model chain, token bucket), `tools.py` (retries), `rules.py` and `dates.py` (code-owned fields), `prompts/extract.md` |
| `agent/tests/` | pytest suites |
| `web/` | Landing page and cockpit source |
| `mock-tools/`, `schema/`, `dev/`, `eval/run_dev.py`, `eval/score.py` | From the kit, unchanged. Our additions: `dev/unlabelled/labels/` (40 self-written labels), `eval/splits.json` |
| `scripts/` | `run_split.sh`, `make_splits.py`, `probe_tokens.py`, `export_ai_log.py` |
| `docs/` | Architecture, operations, API, deployment, environment |
| `ai-logs/` | Exported AI sessions |
| `cache/` | Plans, council and review transcripts, status log. Committed on purpose, no secrets in it |
| `DECISIONS.md`, `CHANGELOG.md`, `results.json` | Submission files. `results.json` holds the held-out run: intent_f1 0.903, field_accuracy 0.943, escalation_recall 0.857, avg_llm_calls 1.0, avg_tokens 1243 |

## Docs

- `DECISIONS.md`: choices, what was dropped, known limits, how numbers were measured.
- `docs/ARCHITECTURE.md`: components, data flow, tiers, rules, trace record.
- `docs/API.md`: every route with examples.
- `docs/OPERATIONS.md`: running, logs, the daily token budget, reset, held-out run.
- `docs/DEPLOYMENT.md` and `docs/ENVIRONMENT.md`: hosting and variables.
- `CHANGELOG.md`: release notes and known limits.

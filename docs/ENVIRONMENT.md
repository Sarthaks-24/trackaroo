# Environment variables

Real values live in an ignored `.env` at the repo root (local and docker compose) or in the host dashboard (Render). `.env.example` lists the same names with placeholders. Never commit a real key.

| Name | Required | Default | Where to get it | Used by |
|---|---|---|---|---|
| `LLM_PROVIDER` | Yes | `groq` (compose and Render set it) | Fixed: only `groq` is wired in | agent |
| `LLM_MODEL` | Yes | `openai/gpt-oss-120b` | Groq model id | agent |
| `LLM_API_KEY` | Yes | none | https://console.groq.com/keys | agent; `.env` locally, dashboard on Render |
| `MOCK_TOOLS_URL` | Yes | `http://mock-tools:8081` in compose, `http://127.0.0.1:8081` on Render | Address of the kit mock tool server | agent |
| `LLM_FALLBACK_MODEL` | No | `openai/gpt-oss-20b` | Groq model id | agent |
| `LLM_DEV_CACHE` | No | `0` | Set `1` to cache LLM replies on disk. Dev only, never on the live host | agent |
| `SIM_TIER1_CUTOFF` | No | unset | Eval only, overrides the tier 1 cutoff for simulation runs | eval scripts |
| `SERVE_MOCK_INTERNAL` | No | unset | Set `1` to start the mock tools inside the agent container on 127.0.0.1:8081. Only the Render target sets it | agent container |
| `PORT` | No | `8000` | Set by Render for the web service. The container listens on it | agent container |
| `FAILURE_RATE`, `MIN_DELAY_MS`, `MAX_DELAY_MS`, `SEED` | No | `0.15`, `1000`, `3000`, unset | Mock tool settings from the kit. Compose sets the first three; on Render the mock tools use their own defaults | mock tools |

The agent exits at start-up and names the variable if a required one is missing.

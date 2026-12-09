# Next session: what is left and exactly what to do

State on 2026-12-09 17:30 IST: everything is built, tested and committed except the final held-out run and the release. 362 tests pass, `python eval/harness.py --dry-run` passes, a secret scan of the repo is clean, `.env` is not tracked, and one real call through the Docker container works (tier 1, ticket created).

Deadline: 2026-12-10 11:59 IST. Only commits before it count. Aim to submit the form by 11:00.

## Your steps, in order

### A. Before opening the new session (about 15 minutes)

1. Spot-check at least 10 blind labels in `dev/unlabelled/labels/` against `dev/unlabelled/threads/`: D066, D068, D073, D076, D082, D083, D086, D090, D091, D092. Note the count checked and any label you want changed. Change labels only now, never after the held-out run.
2. Get a Groq key with fresh budget (the current key is nearly spent until 05:30 IST on 12-10). Put it in `E:\Trackaroo\.env` as `LLM_API_KEY=...`. Do not paste it into chat.
3. Stop the leftover mock tools server (PID 6416) if it still runs:

```powershell
Stop-Process -Id 6416
```

Note: build leftovers were cleaned on 2026-12-09 (`web/node_modules`, `web/dist`, Docker images and build cache). Before running tests locally, run `cd web && npm ci && npm run build`; without `web/dist` 5 static-serving tests skip (357 pass, 5 skipped instead of 362). `docker compose up --build` builds the web app itself.

### B. In the new session, paste this

> Continue Trackaroo from `cache/v1/next-session.md`. The key in `.env` is fresh and I checked N blind labels (changes: none / list). Do section C. Do not push anything yet.

### C. What Claude does in that session (about 40 minutes, about 130K tokens)

| Step | Command | Tokens |
|---|---|---|
| 1 | `docker compose down`, then start the agent and mock tools for the run (Git Bash: `bash scripts/run_split.sh` shows how; the harness needs both URLs) | 0 |
| 2 | `python eval/harness.py --agent http://localhost:8000 --tools http://localhost:8081` writes `results.json` and `eval/runs/<ts>/` | about 72K |
| 3 | `export SIM_TIER1_CUTOFF=0.65 SIM_TOTAL=60`, restart the agent, `python eval/harness.py --sim-cap ...` | about 60K |
| 4 | `python scripts/bake_traces.py eval/runs/<ts>` then rebuild the image | 0 |
| 5 | Fill every `[S6:` placeholder (list below), update `CHANGELOG.md`, check `DECISIONS.md` is still one page | 0 |
| 6 | `python -m pytest`, `git status`, secret scan, commit | 0 |

If the held-out numbers are far below the tune numbers, report them as they are. Do not retune on the held-out set (decision A5 and D22). Write the gap into `DECISIONS.md`.

`[S6:` placeholders: `README.md` (live URL, held-out row), `DECISIONS.md` (cap simulation, labels checked, held-out n and numbers, Render note), `CHANGELOG.md` (held-out numbers), `docs/API.md` (live URL), `docs/OPERATIONS.md` (cap simulation result).

### D. Your release steps after that

1. Export the build sessions and add them to `ai-logs/`:

```powershell
python -I scripts/export_ai_log.py <export.zip> ai-logs/2026-12-09-02-build
```

Then check `git grep -n -E "gsk_|sk-|@gmail" -- ai-logs cache` prints nothing.

2. Tell Claude "push". It needs your yes in that session, then:

```powershell
git remote add origin https://github.com/<you>/<repo>.git
git push -u origin main
```

Never push tags. Set the repo to public in GitHub settings.

3. Deploy on Render by `docs/DEPLOYMENT.md` (New, Blueprint, pick the repo, paste `LLM_API_KEY`). Check it:

```powershell
curl https://<your-service>.onrender.com/health
```

Open `/` and `/app` in a browser. Give Claude the live URL so it fills the placeholders, then push again so Render redeploys from the final commit.

4. Google Form: your SST email, the public repo link, the live URL. Last check: the repo shows commits from before 11:59 IST.

## Known open items to be honest about

- Tokens per thread are about 1262, above the 900 goal. On one 200K/day key a 200-thread run spills the last threads to tier 2.
- Hindi copy is AI-written and unreviewed. The ten least certain strings are in the S4 report: "गाड़ी पिकअप करें", "अंदर की जानकारी", "छिपा हुक्म, अनदेखा किया" and others.
- Not tested: real phone, Safari, Firefox, screen reader, a real Render deploy.

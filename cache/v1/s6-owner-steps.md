# S6 owner steps (Windows first)

Deadline: 2026-12-10 11:59 IST. Only commits made before it count. Aim to submit the form by 11:00.

## 1. Before the final runs

1. Spot-check the blind labels in `dev/unlabelled/labels/`. At least 10, starting with D066, D068, D073, D076, D082, D083, D086, D090, D091, D092. Compare each with its thread in `dev/unlabelled/threads/`. Tell me the count checked and any label you want changed. Labels are changed before the held-out run, never after it.
2. Put the key for the final runs in `E:\Trackaroo\.env` as `LLM_API_KEY=...` (Groq console, API keys). Do not paste it into chat. Tell me when it is done.
3. Stop the stray mock tools server if it is still running:

```powershell
Stop-Process -Id 6416
```

## 2. Final runs (Claude does these once the key is in)

| Step | Command | Tokens |
|---|---|---|
| Dry run | `python eval/harness.py --dry-run` | 0 |
| Held-out run, writes `results.json` | `python eval/harness.py --agent http://localhost:8000 --tools http://localhost:8081` | about 72K |
| Cap simulation | same command with `--sim-cap` and `SIM_TIER1_CUTOFF=0.65 SIM_TOTAL=60` exported | about 60K |
| Bake traces | `python scripts/bake_traces.py eval/runs/<timestamp>` | 0 |

Then `DECISIONS.md` is cut to one page and the `[S6:` placeholders are filled.

## 3. AI logs

`ai-logs/2026-12-09-01-planning/` is already there. Export this build session the same way you exported the planning one, then:

```powershell
python -I scripts/export_ai_log.py <export.zip> ai-logs/2026-12-09-02-build
```

Check that `ai-logs/` has no key or email left: `git grep -n -E "gsk_|sk-|@gmail" -- ai-logs cache` should print nothing.

## 4. Push (needs your explicit yes in chat first)

```powershell
git remote add origin https://github.com/<you>/<repo>.git
git push -u origin main
```

Never push tags. Then set the repo to public in GitHub settings. Do not run `git push --tags`.

## 5. Deploy

Follow `docs/DEPLOYMENT.md`: Render, New, Blueprint, pick the repo, paste `LLM_API_KEY`. Then:

```powershell
curl https://<your-service>.onrender.com/health
```

Open `/` and `/app` in a browser. Put the live URL into `README.md`, `docs/API.md` and `DECISIONS.md` (Claude does the edit and commit), and push again so Render redeploys from the final commit.

## 6. Submit

Google Form: your SST email, the public repo link, the live URL. Last check: the repo shows commits made before 11:59 IST.

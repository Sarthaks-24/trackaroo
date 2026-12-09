# Deployment

There are two targets. Both build from the same `agent/Dockerfile` with the repo root as the build context.

| Target | What runs | Mock tools |
|---|---|---|
| `docker compose up` (the grader) | Agent on port 8000, mock tools on port 8081, two containers | Separate service, `http://mock-tools:8081` |
| Render free web service | One container: agent API, the built web app at `/` and `/app`, mock tools | Started by `start.sh` on 127.0.0.1:8081 inside the container when `SERVE_MOCK_INTERNAL=1` |

On Render the mock tool server listens on loopback only, so its `/admin/tickets` and `/admin/reset` endpoints cannot be reached from outside the container. The agent does not proxy them.

## Local run (Windows first)

1. Copy `.env.example` to `.env` and put your Groq key in `LLM_API_KEY`.
2. Start Docker Desktop, then in PowerShell or Git Bash: `docker compose up --build`.
3. Open http://localhost:8000/ and http://localhost:8000/app.

## First deploy on Render (owner steps)

1. Push the repo to GitHub (you approve the push).
2. Create a Render account at https://render.com and connect your GitHub account.
3. In the dashboard choose New, then Blueprint, pick the repo and branch. Render reads `render.yaml` and proposes one free web service named `trackaroo`.
4. When asked for `LLM_API_KEY`, paste your Groq key (from https://console.groq.com/keys). It is stored by Render, not in the repo.
5. Apply. The first build takes several minutes (Node build, then Python image).
6. Auto deploy is off in `render.yaml`, so nothing redeploys until you ask.

## Verify the live URL

Replace the host with the one Render shows. The first call after idle can take about a minute.

```
curl -s https://trackaroo.onrender.com/health
curl -s -o NUL -w "%{http_code}\n" https://trackaroo.onrender.com/app
curl -s https://trackaroo.onrender.com/api/samples
curl -s -X POST https://trackaroo.onrender.com/process -H "Content-Type: application/json" --data-binary "@dev/labelled/threads/D001.json"
curl -s -o NUL -w "%{http_code}\n" https://trackaroo.onrender.com/admin/tickets
```

Expected: `{"status":"ok"}`, `200`, a non-empty list, a ticket JSON, and the last call returns the web app shell or 404, never a ticket list. On Git Bash use `/dev/null` instead of `NUL`.

## Free plan limits

Check https://render.com/docs/free for the current numbers. At the time of writing:

- A free web service spins down after about 15 minutes without traffic. The next request wakes it, which takes up to about a minute. Open the URL before a demo or a grading window.
- Free instances share 750 instance hours per month per workspace. One always-awake service uses about 720, so a second free service could run out.
- 512 MB RAM and 0.1 CPU. The filesystem is not persistent: tickets and traces are in memory and are lost on every restart or spin-down.

## Redeploy and rollback

- Redeploy: push the new commit, then in the service page choose Manual Deploy, then Deploy latest commit.
- Rollback: service page, Events (or Deploys), pick an earlier successful deploy and choose Rollback.
- Changing `LLM_API_KEY` in Environment restarts the service.

## Cost

Everything above is on the free plan and costs nothing. Things that could cost money: changing `plan` in `render.yaml` or in the dashboard, adding a database or disk, or exceeding free build minutes if Render charges for extras on your account. The Groq key is a free-tier key; live runs on the public page are capped at 50 per day to protect its daily token limit. Set a Render spending notification if the dashboard offers one.

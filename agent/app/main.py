"""HTTP surface: POST /process, the cockpit API under /api, and /health."""
import json
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import pipeline, settings
from .pipeline import VALIDATOR  # noqa: F401  (kept for tests that import it from here)

SETTINGS = settings.load()
FIXTURES = Path(__file__).parent / "fixtures"
SAMPLE_IDS = ["D001", "D002", "D004", "D006", "D008", "D011", "D021", "D029", "D031", "D039", "D047", "D053"]
RUN_SAMPLE_CAP = 50
MAX_BODY = {"/process": 256_000}
MAX_BODY_DEFAULT = 4_000

TRACES: dict[str, dict] = {}
_runs = {"day": None, "n": 0}


def _sample_dir() -> Path | None:
    for base in (Path(__file__).resolve().parents[2], Path(__file__).resolve().parents[1]):
        d = base / "dev" / "labelled" / "threads"
        if d.exists():
            return d
    return None


def load_fixtures() -> None:
    for f in sorted([*FIXTURES.glob("*.json"), *(FIXTURES / "baked").glob("*.json")]):
        t = json.loads(f.read_text(encoding="utf-8"))
        TRACES[t["thread_id"]] = t


def http_client() -> httpx.AsyncClient:
    if not hasattr(app.state, "http"):
        app.state.http = httpx.AsyncClient(base_url=SETTINGS["MOCK_TOOLS_URL"])
    return app.state.http


@asynccontextmanager
async def lifespan(_app):
    load_fixtures()
    yield
    if hasattr(app.state, "http"):
        await app.state.http.aclose()


app = FastAPI(title="Trackaroo service desk agent", lifespan=lifespan)


@app.middleware("http")
async def limit_body(request: Request, call_next):
    if request.method == "POST":
        size = request.headers.get("content-length", "0")
        if "transfer-encoding" in request.headers or not size.isdigit():
            return JSONResponse({"detail": "Send a Content-Length header"}, 411)
        if int(size) > MAX_BODY.get(request.url.path, MAX_BODY_DEFAULT):
            return JSONResponse({"detail": "Request body too large"}, 413)
    return await call_next(request)


@app.get("/health")
def health():
    return {"status": "ok"}


async def run_thread(thread: dict) -> dict:
    trace = await pipeline.process_thread(thread, http_client())
    TRACES[trace["thread_id"]] = trace
    return trace


@app.post("/process")
async def process(thread: dict):
    return (await run_thread(thread))["ticket"]


def _summary(t: dict) -> dict:
    k = t["ticket"]
    return {"thread_id": t["thread_id"], "intent": k["intent"], "urgency": k["urgency"], "mood": k["mood"],
            "escalation": k["escalation"], "booking_status": k["booking"]["status"],
            "needs_human": k["needs_human"], "is_lead": k["sales_lead"]["is_lead"],
            "tier": t["tier"], "received_at": t["received_at"], "handed_over": t["handover"] is not None}


@app.get("/api/tickets")
def list_tickets():
    return sorted((_summary(t) for t in TRACES.values()), key=lambda s: s["received_at"], reverse=True)


@app.get("/api/tickets/{thread_id}")
def get_ticket(thread_id: str):
    if thread_id not in TRACES:
        raise HTTPException(404, "No such ticket")
    return TRACES[thread_id]


@app.post("/api/tickets/{thread_id}/handover")
def handover(thread_id: str, body: dict | None = None):
    if thread_id not in TRACES:
        raise HTTPException(404, "No such ticket")
    by = (body or {}).get("by", "advisor")
    if not isinstance(by, str) or not 0 < len(by) <= 80:
        raise HTTPException(422, "by must be a text of 1 to 80 characters")
    TRACES[thread_id]["handover"] = {"by": by,
                                     "at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    return TRACES[thread_id]["handover"]


def _samples() -> list[dict]:
    d = _sample_dir()
    out = []
    for sid in SAMPLE_IDS:
        f = d / f"{sid}.json" if d else None
        if f and f.exists():
            t = json.loads(f.read_text(encoding="utf-8"))
            first = next(m["text"] for m in t["messages"] if m["sender"] == "customer")
            out.append({"id": sid, "first_message": first[:140], "messages": len(t["messages"])})
    return out


@app.get("/api/samples")
def samples():
    return _samples()


@app.post("/api/run-sample/{sample_id}")
async def run_sample(sample_id: str):
    if sample_id not in SAMPLE_IDS or not any(s["id"] == sample_id for s in _samples()):
        raise HTTPException(404, "No such sample")
    today = date.today().isoformat()
    if _runs["day"] != today:
        _runs.update(day=today, n=0)
    if _runs["n"] >= RUN_SAMPLE_CAP:
        raise HTTPException(429, "Live runs are used up for today. Open a saved ticket instead.")
    _runs["n"] += 1
    thread = json.loads((_sample_dir() / f"{sample_id}.json").read_text(encoding="utf-8"))
    return await run_thread(thread)


def _web_dist() -> Path | None:
    for base in (Path(__file__).resolve().parents[2], Path(__file__).resolve().parents[1]):
        d = base / "web" / "dist"
        if (d / "index.html").exists():
            return d
    return None


DIST = _web_dist()
if DIST:
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.split("/")[0] in ("api", "process", "health"):
            raise HTTPException(404, "Not found")
        f = (DIST / path).resolve()
        # Real files (favicon) are served as is; every other path gets the app shell.
        return FileResponse(f if f.is_file() and DIST in f.parents else DIST / "index.html")

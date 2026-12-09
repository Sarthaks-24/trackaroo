import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

os.environ.setdefault("LLM_PROVIDER", "groq")
os.environ.setdefault("LLM_MODEL", "test-model")
os.environ.setdefault("LLM_API_KEY", "test-key")
os.environ.setdefault("MOCK_TOOLS_URL", "http://mock")

import asyncio
import importlib.util
import random

import httpx
import pytest

from app import tools

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(autouse=True)
def sleeps(monkeypatch):
    """Backoff sleeps return at once and are recorded."""
    seen: list[float] = []

    async def fake(seconds):
        seen.append(seconds)

    monkeypatch.setattr(tools, "_sleep", fake)
    return seen


@pytest.fixture
def mock():
    """The kit's mock tool server module, in-process, with no delay, failures off and a fixed seed."""
    spec = importlib.util.spec_from_file_location("mock_tools_app", ROOT / "mock-tools" / "app.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    m.cfg.failure_rate, m.cfg.min_delay_ms, m.cfg.max_delay_ms = 0.0, 0, 0
    m.cfg.rng = random.Random(7)
    m.load_state()
    return m


def mock_client(m, **kw) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=m.app), base_url="http://mock", **kw)


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(autouse=True)
def stub_offline(request):
    """The S0 stub test posts to a tool server that does not exist; fail fast instead of waiting on DNS."""
    if request.module.__name__ != "test_s0":
        yield
        return
    from app import main

    def down(req):
        raise httpx.ConnectError("down")

    main.app.state.http = httpx.AsyncClient(transport=httpx.MockTransport(down), base_url="http://x")
    yield
    del main.app.state.http


@pytest.fixture(autouse=True)
def llm_state(request, monkeypatch):
    """Only test_s2 talks to the (mocked) LLM; every other module runs the rules-only tier."""
    from app import llm, tiers
    llm.reset_state()
    tiers.reset_sim()
    if request.module.__name__ != "test_s2":
        monkeypatch.setenv("LLM_PROVIDER", "rules")
    yield
    llm.reset_state()

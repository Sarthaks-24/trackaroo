import json
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
ENV = {"LLM_PROVIDER": "groq", "LLM_MODEL": "m", "LLM_API_KEY": "test-key", "MOCK_TOOLS_URL": "http://x"}


@pytest.fixture
def env(monkeypatch):
    for k, v in ENV.items():
        monkeypatch.setenv(k, v)
    return monkeypatch


def test_settings_exit_names_missing_variable(env):
    from app import settings
    env.delenv("LLM_API_KEY")
    with pytest.raises(SystemExit) as e:
        settings.load()
    assert "LLM_API_KEY" in str(e.value)
    assert "test-key" not in str(e.value)


def test_stub_process_is_schema_valid(env):
    from fastapi.testclient import TestClient
    from jsonschema import Draft202012Validator
    from app.main import app
    schema = json.loads((ROOT / "schema" / "ticket.schema.json").read_text(encoding="utf-8"))
    body = TestClient(app).post("/process", json={"thread_id": "T1"}).json()
    Draft202012Validator(schema).validate(body)


def test_render_prompt_fills_placeholders_and_marks_sunday():
    from app.llm import render_prompt
    thread = json.loads((ROOT / "dev/labelled/threads/D001.json").read_text(encoding="utf-8"))
    out = render_prompt(thread, None)
    assert "{{" not in out
    assert "17Sun*" in out and "18Mon " in out

import os
import sys

REQUIRED = ("LLM_PROVIDER", "LLM_MODEL", "LLM_API_KEY", "MOCK_TOOLS_URL")


def load() -> dict:
    missing = [k for k in REQUIRED if not os.getenv(k)]
    if missing:
        sys.exit("Missing required environment variable(s): " + ", ".join(missing))
    s = {k: os.environ[k] for k in REQUIRED}
    s["LLM_FALLBACK_MODEL"] = os.getenv("LLM_FALLBACK_MODEL", "llama-3.1-8b-instant")
    s["LLM_DEV_CACHE"] = os.getenv("LLM_DEV_CACHE", "0") == "1"
    return s

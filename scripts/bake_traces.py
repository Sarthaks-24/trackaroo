"""Copy the traces of a harness run into agent/app/fixtures/baked after checking each one.

Usage: python scripts/bake_traces.py eval/runs/<timestamp>
"""
import json
import shutil
import sys
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
BAKED = ROOT / "agent" / "app" / "fixtures" / "baked"
TRACE_KEYS = {"thread_id", "received_at", "thread", "ticket", "tier", "llm", "steps", "rules_fired", "evidence",
              "handover"}
TICKET = Draft202012Validator(json.loads((ROOT / "schema" / "ticket.schema.json").read_text(encoding="utf-8")))


def check(path: Path) -> str | None:
    """Why this file is not a valid TraceRecord, or None."""
    t = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(t, dict) or set(t) != TRACE_KEYS:
        return "keys differ from TraceRecord"
    if t["thread_id"] != path.stem:
        return "thread_id does not match the file name"
    if t["tier"] not in (1, 2, 3):
        return "tier must be 1, 2 or 3"
    if err := next(iter(TICKET.iter_errors(t["ticket"])), None):
        return "ticket is not schema-valid: " + err.message
    return None


def bake(run_dir: Path, dest: Path = BAKED) -> int:
    files = sorted((run_dir / "traces").glob("*.json"))
    if not files:
        raise SystemExit(f"No traces in {run_dir / 'traces'}")
    bad = {f.name: why for f in files if (why := check(f))}
    if bad:
        raise SystemExit("Not baked, invalid traces:\n" + "\n".join(f"  {k}: {v}" for k, v in bad.items()))
    dest.mkdir(parents=True, exist_ok=True)
    for f in files:
        shutil.copy(f, dest / f.name)
    return len(files)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    print(f"Baked {bake(Path(sys.argv[1]))} traces into {BAKED}")

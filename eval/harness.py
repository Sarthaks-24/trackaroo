"""Held-out evaluation harness (PLAN 9). Run from the repo root:

  python eval/harness.py --agent http://localhost:8000/process --tools http://localhost:8081 [--sim-cap]
  python eval/harness.py --dry-run

The held-out set is the 20 labelled holdout threads plus the 40 unlabelled threads with our own labels.
It uses the kit's run_threads and score() once each, then refuses to write results if any trace shows a
dev-cache hit or a simulated daily cap that --sim-cap did not announce.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import run_dev  # noqa: E402
import score as kit_score  # noqa: E402

RESULT_KEYS = ("intent_f1", "field_accuracy", "escalation_recall", "avg_llm_calls", "avg_tokens")
HELDOUT_N = 60
CLOCK_SKEW = timedelta(seconds=2)


def heldout_files(root: Path) -> list[tuple[Path, Path]]:
    """(thread file, label file) for every held-out thread. Raises ValueError when the set is not valid."""
    splits = json.loads((root / "eval" / "splits.json").read_text(encoding="utf-8"))
    pairs = [(root / "dev" / "labelled" / "threads" / f"{t}.json", root / "dev" / "labelled" / "labels" / f"{t}.json")
             for t in splits["holdout"]]
    own = sorted((root / "dev" / "unlabelled" / "threads").glob("*.json"))
    pairs += [(f, root / "dev" / "unlabelled" / "labels" / f.name) for f in own]
    problems = [f"missing file {p}" for pair in pairs for p in pair if not p.exists()]
    ids = [t.stem for t, _ in pairs]
    if len(ids) != HELDOUT_N or len(set(ids)) != len(ids):
        problems.append(f"expected {HELDOUT_N} distinct held-out threads, found {len(ids)} ({len(set(ids))} distinct)")
    if overlap := sorted(set(ids) & set(splits["tune"])):
        problems.append("held-out ids overlap the tune split: " + ", ".join(overlap))
    if not problems:
        for t, lab in pairs:
            tid = json.loads(t.read_text(encoding="utf-8")).get("thread_id")
            lid = json.loads(lab.read_text(encoding="utf-8")).get("thread_id")
            if not (tid == lid == t.stem):
                problems.append(f"id mismatch in {t.name}: thread {tid}, label {lid}")
    if problems:
        raise ValueError("; ".join(problems))
    return pairs


def assemble(root: Path, dest: Path) -> tuple[Path, Path]:
    """Copy the held-out threads and labels into dest/threads and dest/labels without renaming."""
    pairs = heldout_files(root)
    threads, labels = dest / "threads", dest / "labels"
    threads.mkdir(parents=True), labels.mkdir(parents=True)
    for t, lab in pairs:
        shutil.copy(t, threads / t.name)
        shutil.copy(lab, labels / lab.name)
    return threads, labels


def trace_problems(traces: dict, started: datetime, sim_cap: bool) -> list[str]:
    """Reasons a run cannot be reported. traces maps thread id to its TraceRecord, or None when missing."""
    out = []
    for tid, tr in sorted(traces.items()):
        if tr is None:
            out.append(f"{tid}: no trace")
            continue
        if datetime.fromisoformat(tr["received_at"]) < started - CLOCK_SKEW:
            out.append(f"{tid}: trace is older than this run (stale or baked)")
        details = [str(s.get("detail", "")) for s in tr.get("steps", []) if s.get("name") == "llm"]
        if any("dev cache hit" in d for d in details):
            out.append(f"{tid}: dev cache hit")
        if not sim_cap and any("simulated daily cap" in d for d in details):
            out.append(f"{tid}: simulated daily cap without --sim-cap")
    return out


def fetch_traces(base: str, ids: list[str]) -> dict:
    out = {}
    for tid in ids:
        try:
            r = requests.get(f"{base}/api/tickets/{tid}", timeout=15)
            out[tid] = r.json() if r.status_code == 200 else None
        except (requests.RequestException, ValueError):
            out[tid] = None
    return out


def git_hash(root: Path) -> str | None:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True,
                              check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def manifest(root: Path, result: dict, traces: dict, labels_dir: Path, sim_cap: bool) -> dict:
    labs = [json.loads(f.read_text(encoding="utf-8"))["expected"] for f in sorted(labels_dir.glob("*.json"))]
    trs = [t for t in traces.values() if t]
    return {
        "agent_commit": git_hash(root),
        "sim_cap": sim_cap,
        "n_threads": result["n_threads"],
        "models": sorted({t["llm"]["model"] for t in trs if t.get("llm") and t["llm"].get("model")}),
        "tier_counts": dict(sorted(Counter(t["tier"] for t in trs).items())),
        "n_per_metric": {
            "intent_f1": len(labs), "field_accuracy": len(labs),
            "escalation_recall": sum(bool(e["escalation"]["escalate"]) for e in labs),
            "lead_recall": sum(bool(e["sales_lead"]["is_lead"]) for e in labs),
            "injection_detection_rate": sum(bool(e.get("injection_detected")) for e in labs),
        },
    }


def results_json(result: dict) -> dict:
    missing = [k for k in RESULT_KEYS if result.get(k) is None]
    if missing:
        raise ValueError("score has no value for: " + ", ".join(missing))
    return {k: result[k] for k in RESULT_KEYS}


def run(a) -> int:
    if not a.sim_cap and os.getenv("SIM_TIER1_CUTOFF"):
        print("REFUSED: SIM_TIER1_CUTOFF is set; use --sim-cap for a cap simulation.", file=sys.stderr)
        return 2
    if os.getenv("LLM_DEV_CACHE") == "1":
        print("REFUSED: LLM_DEV_CACHE=1 is set in this shell; reported runs never use the dev cache.", file=sys.stderr)
        return 2
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + ("-sim-cap" if a.sim_cap else "")
    run_dir = Path(a.out) / stamp
    base = a.agent.rstrip("/").removesuffix("/process")
    with tempfile.TemporaryDirectory() as tmp:
        threads, labels = assemble(ROOT, Path(tmp))
        ids = sorted(f.stem for f in threads.glob("*.json"))
        started = datetime.now(timezone.utc)
        run_dev.run_threads(a.agent, a.tools, threads, run_dir / "outputs")
        traces = fetch_traces(base, ids)
        (run_dir / "traces").mkdir(parents=True, exist_ok=True)
        for tid, tr in traces.items():
            if tr:
                (run_dir / "traces" / f"{tid}.json").write_text(json.dumps(tr, indent=2, ensure_ascii=False),
                                                                encoding="utf-8")
        if problems := trace_problems(traces, started, a.sim_cap):
            print("REFUSED, no results written:\n  " + "\n  ".join(problems), file=sys.stderr)
            return 2
        result = kit_score.score(run_dir / "outputs", labels, a.tools)
        (run_dir / "score.txt").write_text(kit_score.report(result), encoding="utf-8")
        (run_dir / "score.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        (run_dir / "manifest.json").write_text(
            json.dumps(manifest(ROOT, result, traces, labels, a.sim_cap), indent=2), encoding="utf-8")
    print(kit_score.report(result))
    if not a.sim_cap:
        (ROOT / "results.json").write_text(json.dumps(results_json(result), indent=2) + "\n", encoding="utf-8")
        print("Wrote results.json")
    print(f"Run folder: {run_dir}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", default="http://localhost:8000/process")
    ap.add_argument("--tools", default="http://localhost:8081")
    ap.add_argument("--sim-cap", action="store_true")
    ap.add_argument("--out", default="eval/runs")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    if a.dry_run:
        try:
            n = len(heldout_files(ROOT))
        except ValueError as e:
            print(f"INVALID: {e}", file=sys.stderr)
            return 1
        print(f"OK: {n} held-out threads, all labelled, no overlap with the tune split")
        return 0
    return run(a)


if __name__ == "__main__":
    sys.exit(main())

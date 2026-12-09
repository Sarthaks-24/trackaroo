#!/usr/bin/env bash
# Run the agent on one split of the labelled threads and score it with the kit scorer.
# Usage: scripts/run_split.sh <tune|holdout> <out-dir>
# Needs LLM_API_KEY in the environment (source .env first). Real Groq calls: about 1.1k tokens per thread.
set -euo pipefail
split="${1:?tune or holdout}"
out="${2:?output dir}"
root="$(cd "$(dirname "$0")/.." && pwd)"
tmp="$(mktemp -d)"
trap 'kill $(jobs -p) 2>/dev/null || true; rm -rf "$tmp"' EXIT
mkdir -p "$tmp/threads" "$tmp/labels" "$root/$out"
PY=python
"$PY" - "$root" "$split" "$tmp" <<'EOF'
import json, shutil, sys
root, split, tmp = sys.argv[1:4]
for tid in json.load(open(f"{root}/eval/splits.json"))[split]:
    shutil.copy(f"{root}/dev/labelled/threads/{tid}.json", f"{tmp}/threads/")
    shutil.copy(f"{root}/dev/labelled/labels/{tid}.json", f"{tmp}/labels/")
EOF
export MOCK_TOOLS_URL=http://localhost:8081 LLM_PROVIDER=groq
export LLM_MODEL="${LLM_MODEL:-openai/gpt-oss-120b}" LLM_FALLBACK_MODEL="${LLM_FALLBACK_MODEL:-openai/gpt-oss-20b}"
unset LLM_DEV_CACHE
(cd "$root/mock-tools" && FAILURE_RATE=0.15 MIN_DELAY_MS=1000 MAX_DELAY_MS=3000 "$PY" -m uvicorn app:app --port 8081 --log-level warning) &
(cd "$root/agent" && "$PY" -m uvicorn app.main:app --port 8000 --log-level warning) &
for _ in $(seq 1 40); do
  curl -sf localhost:8000/health >/dev/null && curl -sf localhost:8081/health >/dev/null && break
  sleep 0.5
done
cd "$root"
"$PY" eval/run_dev.py --agent http://localhost:8000/process --tools http://localhost:8081 --threads "$tmp/threads" --out "$root/$out/outputs"
"$PY" eval/score.py --outputs "$root/$out/outputs" --labels "$tmp/labels" --tools http://localhost:8081 | tee "$root/$out/score.txt"
mkdir -p "$root/$out/traces"
for id in $(curl -s localhost:8000/api/tickets | "$PY" -c "import json,sys;print(' '.join(t['thread_id'] for t in json.load(sys.stdin)))"); do
  curl -s "localhost:8000/api/tickets/$id" > "$root/$out/traces/$id.json"
done

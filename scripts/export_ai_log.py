"""Turn a Claude Code session export zip into a redacted ai-logs entry.

Usage:
  python -I scripts/export_ai_log.py <export.zip> <out_dir> [--from-text "first prompt to keep"]

Writes:
  <out_dir>/session.md        readable transcript (prompts, replies, tool calls, short tool results)
  <out_dir>/session.jsonl     the kept message records, redacted
  <out_dir>/subagents/*.jsonl subagent transcripts started after the cut, redacted

Only the active conversation branch is kept (rewound branches are dropped).
Email addresses and API-key-like strings are replaced before anything is written.
"""
import argparse
import json
import re
import tempfile
import zipfile
from pathlib import Path

MESSAGE_TYPES = {"user", "assistant", "system"}
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
KEYS = re.compile(r"\b(gsk_|sk-|AIza|sk-or-)[A-Za-z0-9_\-]{16,}")
TRUNC_RESULT = 1500
TRUNC_INPUT = 2000


def redact(text: str) -> str:
    text = EMAIL.sub("[email]", text)
    return KEYS.sub("[key]", text)


def load_jsonl(path: Path) -> list:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    parts = []
    for block in content or []:
        if block.get("type") == "text":
            parts.append(block["text"])
    return "\n".join(parts)


def active_chain(rows: list) -> list:
    by_id = {r["uuid"]: r for r in rows if r.get("uuid")}
    msgs = [r for r in by_id.values() if r.get("type") in MESSAGE_TYPES]
    chain, cur = [], msgs[-1] if msgs else None
    while cur is not None:  # attachments sit in the parent chain too
        chain.append(cur)
        cur = by_id.get(cur.get("parentUuid"))
    return [r for r in reversed(chain) if r.get("type") in MESSAGE_TYPES]


def cut_from(chain: list, marker: str | None) -> list:
    if not marker:
        return chain
    for i, r in enumerate(chain):
        if r["type"] == "user" and marker in text_of(r.get("message", {}).get("content")):
            return chain[i:]
    raise SystemExit(f"marker not found on the active branch: {marker!r}")


def render(chain: list) -> str:
    out = []
    for r in chain:
        msg = r.get("message", {})
        content = msg.get("content")
        ts = r.get("timestamp", "")[:19]
        if r["type"] == "user":
            if isinstance(content, str):
                out.append(f"## User ({ts})\n\n{content}\n")
                continue
            for block in content or []:
                if block.get("type") == "text":
                    out.append(f"## User ({ts})\n\n{block['text']}\n")
                elif block.get("type") == "tool_result":
                    body = block.get("content")
                    body = text_of(body) if isinstance(body, list) else str(body)
                    if len(body) > TRUNC_RESULT:
                        body = body[:TRUNC_RESULT] + f"\n... [{len(body) - TRUNC_RESULT} chars cut]"
                    out.append(f"<details><summary>Tool result</summary>\n\n```\n{body}\n```\n</details>\n")
        elif r["type"] == "assistant":
            for block in content or []:
                if block.get("type") == "text" and block["text"].strip():
                    out.append(f"## Claude ({ts})\n\n{block['text']}\n")
                elif block.get("type") == "tool_use":
                    inp = json.dumps(block.get("input"), ensure_ascii=False, indent=1)
                    if len(inp) > TRUNC_INPUT:
                        inp = inp[:TRUNC_INPUT] + f"\n... [{len(inp) - TRUNC_INPUT} chars cut]"
                    out.append(f"**Tool call: `{block.get('name')}`**\n\n```json\n{inp}\n```\n")
    return redact("\n".join(out))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("zip")
    ap.add_argument("out_dir")
    ap.add_argument("--from-text", default=None)
    a = ap.parse_args()
    out = Path(a.out_dir)
    (out / "subagents").mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        zipfile.ZipFile(a.zip).extractall(tmp)
        tmp = Path(tmp)
        chain = cut_from(active_chain(load_jsonl(tmp / "transcript.jsonl")), a.from_text)
        start = chain[0].get("timestamp", "")
        (out / "session.md").write_text(render(chain), encoding="utf-8")
        (out / "session.jsonl").write_text(
            "\n".join(redact(json.dumps(r, ensure_ascii=False)) for r in chain) + "\n", encoding="utf-8")
        kept = 0
        for sub in tmp.glob("*/subagents/*.jsonl"):
            rows = load_jsonl(sub)
            first = next((r.get("timestamp") for r in rows if r.get("timestamp")), "")
            if first >= start:
                (out / "subagents" / sub.name).write_text(redact(sub.read_text(encoding="utf-8")), encoding="utf-8")
                kept += 1
    print(f"kept {len(chain)} messages from {start}, {kept} subagent transcripts -> {out}")


if __name__ == "__main__":
    main()

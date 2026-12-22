# SPDX-License-Identifier: Apache-2.0
"""Digest of a Claude Code session log, in order: what the user said, what the assistant said, each tool call in one line,
and where Claude Code compacted. No model is called.

  python3 session_digest.py SESSION.jsonl OUT.md
"""
import json
import re
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import capture_session as cs  # noqa: E402


def items(path: Path) -> list[dict]:
    out, names = [], {}
    with path.open(errors="replace") as f:
        for n, line in enumerate(f, 1):
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("isSidechain"):
                continue
            if d.get("subtype") == "compact_boundary" or d.get("isCompactSummary"):
                if not out or out[-1]["kind"] != "compaction":
                    out.append({"kind": "compaction", "line": n, "text": ""})
                if d.get("isCompactSummary"):
                    out[-1]["text"] = cs.text_of((d.get("message") or {}).get("content"))
                continue
            if d.get("type") not in ("user", "assistant"):
                continue
            m = d.get("message") or {}
            content = m.get("content")
            if d["type"] == "assistant":
                u = m.get("usage") or {}
                ctx = u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0)
                for b in content if isinstance(content, list) else []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text" and b.get("text", "").strip():
                        out.append({"kind": "assistant", "line": n, "text": b["text"].strip(), "ctx": ctx})
                    elif b.get("type") == "tool_use":
                        names[b.get("id")] = len(out)
                        out.append({"kind": "tool", "line": n, "name": b.get("name", ""), "args": b.get("input") or {}, "result": None, "ctx": ctx})
                continue
            blocks = content if isinstance(content, list) else []
            got = [b for b in blocks if isinstance(b, dict) and b.get("type") == "tool_result"]
            for b in got:
                if b.get("tool_use_id") in names:
                    out[names[b["tool_use_id"]]]["result"] = cs.text_of(b.get("content"))
                    out[names[b["tool_use_id"]]]["error"] = bool(b.get("is_error"))
            if got or d.get("isMeta"):
                continue
            said = cs.NOISE.sub("", cs.text_of(content)).strip()
            said = re.sub(r"</?command-(name|message|args)>", " ", said).strip()
            if said and not said.startswith("[Request interrupted"):
                out.append({"kind": "user", "line": n, "text": said, "at": d.get("timestamp")})
    return out


def one_line(s: str, n: int) -> str:
    """On one line, credentials redacted, then cut to n characters."""
    s = cs.redact(" ".join(str(s).split()))
    return s if len(s) <= n else s[: n - 1] + "…"


def digest(its: list[dict], result_chars: int = 160, assistant_chars: int = 6000) -> str:
    """Line numbers refer to the session log, so a claim about the session can be checked against it."""
    out, u = [], 0
    for it in its:
        if it["kind"] == "user":
            u += 1
            out.append(f"\n[U{u} line {it['line']}] {cs.redact(it['text'])}\n")
        elif it["kind"] == "assistant":
            t = cs.redact(it["text"])
            out.append(f"[A line {it['line']}] {t if len(t) <= assistant_chars else t[:assistant_chars] + ' …[cut]'}\n")
        elif it["kind"] == "tool":
            r = "no result (interrupted)" if it["result"] is None else one_line(it["result"], result_chars)
            args = one_line(json.dumps(cs.redact_args(it["args"]), ensure_ascii=False), 300)
            out.append(f"[T line {it['line']}] {it['name']}({args}) -> {'ERROR ' if it.get('error') else ''}{r}")
        else:
            out.append(f"\n[CLAUDE CODE COMPACTED THE SESSION HERE, line {it['line']}]\n")
    return "\n".join(out)


if __name__ == "__main__":
    Path(sys.argv[2]).write_text(digest(items(Path(sys.argv[1]))))

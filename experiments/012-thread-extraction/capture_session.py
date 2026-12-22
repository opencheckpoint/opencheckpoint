# SPDX-License-Identifier: Apache-2.0
"""A checkpoint from a Claude Code session log, with no model. Prototype.

  python3 capture_session.py SESSION.jsonl [--out FILE]

Software records what it can record exactly:
  statements   every user turn, word for word, as an instruction
  operations   every side-effecting call (declared in EFFECTS, or an MCP write tool) with its `call`, and
               completed / failed / uncertain from the result that was seen (none seen: uncertain)
  resources    pull requests and issues the calls created, as each operation's `record`
  summary      the ledger in prose, and the previous agent's last report, quoted and marked unverified

It records no judgment: what was found, decided or planned is only in the quoted last report.
"""
import argparse
import json
import re
import sys
import uuid
from pathlib import Path

# name, pattern over a shell command, effect of a repeat, whether the first capture group names the thing
EFFECTS = [
    ("git push", r"\bgit\b[^|;&\n]*\bpush\b[^|;&\n]*", "idempotent"),
    ("gh pr create", r"\bgh\s+pr\s+create\b[^|;&\n]*", "non_idempotent"),
    ("gh pr merge", r"\bgh\s+pr\s+merge\b[^|;&\n]*", "idempotent"),
    ("gh issue create", r"\bgh\s+issue\s+create\b[^|;&\n]*", "non_idempotent"),
    ("gh comment or review", r"\bgh\s+(?:pr|issue)\s+(?:comment|review)\b[^|;&\n]*", "non_idempotent"),
    ("gh edit or close", r"\bgh\s+(?:pr|issue)\s+(?:edit|close|reopen|ready)\b[^|;&\n]*", "idempotent"),
    ("gh release, workflow or api write", r"\bgh\s+(?:release\s+create|workflow\s+run|run\s+rerun|api\b[^|;&\n]*(?:-X|--method)\s*(?:POST|PUT|PATCH|DELETE))[^|;&\n]*", "non_idempotent"),
    ("package publish", r"\b(?:(?:npm|pnpm|yarn|bun)\s+publish|uv\s+publish|twine\s+upload|cargo\s+publish)\b[^|;&\n]*", "non_idempotent"),
    ("kubectl or helm write", r"\b(?:kubectl\b[^|;&\n]*\b(?:apply|delete|rollout\s+restart|scale|patch|create|annotate|label)|helm\b[^|;&\n]*\b(?:upgrade|install|uninstall|rollback))\b[^|;&\n]*", "unknown"),
    ("cloud CLI write", r"\b(?:aws\b[^|;&\n]*\s(?:create|delete|put|update|run|start|stop|terminate|sync|cp|rm)[-\w]*|terraform\s+(?:apply|destroy))\b[^|;&\n]*", "unknown"),
    ("docker push", r"\bdocker\b[^|;&\n]*\bpush\b[^|;&\n]*", "idempotent"),
    ("http write", r"\bcurl\b[^|;&\n]*(?:-X|--request)\s*(?:POST|PUT|PATCH|DELETE)[^|;&\n]*", "unknown"),
]
MCP_WRITE = re.compile(r"^mcp__.*__(send|create|update|delete|post|reply|publish|add|remove|write|trash|forward|merge|schedule|run|cancel|set|record|log|import|archive|complete|start)", re.I)
NAMED = r"(?:token|secret|password|passwd|api[_-]?key|authorization)"  # a name that says its value is a credential
PEM = r"(?:PRIVATE KEY|CERTIFICATE)"
# A named value is redacted whole when it is quoted, and as its first word otherwise; the name may go on (SECRET_ACCESS_KEY).
# A PEM block is redacted through its END line, or, cut short, through the lines of base64 after its BEGIN line.
SECRET = re.compile(r"(?i)(gh[pousr]_[A-Za-z0-9]{20,}|sk-[A-Za-z0-9_-]{20,}|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|"
                    r"Bearer\s+[A-Za-z0-9._~+/=-]{12,}|" + NAMED + r"(?:[_-][\w-]+)?['\"]?\s*[=:]\s*"
                    r"(?:\"(?:[^\"\\\n]|\\.)*\"|'[^'\n]*'|['\"]?(?:(?:Bearer|Basic|token)\s+)?[^\s'\"]{6,})|"
                    r"://[^/\s:@]+:[^/\s@]+@|"
                    r"-----BEGIN [A-Z ]*" + PEM + r"(?:[\s\S]*?-----END [A-Z ]*" + PEM + r"-----|.*(?:\s+[A-Za-z0-9+/=]{16,})*))")
NOISE = re.compile(r"<system-reminder>.*?</system-reminder>|<local-command-(?:stdout|stderr|caveat)>.*?</local-command-(?:stdout|stderr|caveat)>|"
                   r"<command-(?:message|args)>.*?</command-(?:message|args)>|<task-notification>.*?</task-notification>", re.S)
CREATED = re.compile(r"https://github\.com/[\w.-]+/[\w.-]+/(?:pull|issues)/\d+")
FAILED = re.compile(r"(?im)^(error|fatal|failed)\b|\bexit code [1-9]|\bHTTP [45]\d\d\b|GraphQL: |\bnot mergeable\b|\brejected\b")
MAX_TURN, MAX_REPORT, MAX_CMD = 4000, 6000, 400


def redact(text: str) -> str:
    """Redact before cutting text to a length: a cut through a credential leaves a head the pattern no longer matches."""
    return SECRET.sub("[redacted]", text)


def redact_args(x, named: bool = False):
    """A tool call's arguments without credentials: any string or number under a name that says it is one, and what `redact`
    finds in the other strings."""
    if isinstance(x, dict):
        return {k: redact_args(v, named or bool(re.search("(?i)" + NAMED, str(k)))) for k, v in x.items()}
    if isinstance(x, list):
        return [redact_args(v, named) for v in x]
    if named and isinstance(x, (str, int, float)) and not isinstance(x, bool) and x != "":
        return "[redacted]"
    return redact(x) if isinstance(x, str) else x


def text_of(content) -> str:
    if isinstance(content, str):
        return content
    return "\n".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content or [] if not isinstance(b, dict) or b.get("type") == "text")


def read(path: Path) -> dict:
    turns, calls, results, reports, pending, last_t, sid = [], [], {}, [], [], None, path.stem
    with path.open(errors="replace") as f:
        for line in f:
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("isSidechain") or d.get("type") not in ("user", "assistant"):
                continue
            sid = d.get("sessionId") or sid
            last_t = d.get("timestamp") or last_t
            content = (d.get("message") or {}).get("content")
            if d["type"] == "assistant":
                for b in content if isinstance(content, list) else []:
                    if not isinstance(b, dict):
                        continue
                    if b.get("type") == "text" and b.get("text", "").strip():
                        pending.append(b["text"].strip())
                    elif b.get("type") == "tool_use":
                        calls.append((b.get("id"), b.get("name", ""), b.get("input") or {}))
                continue
            blocks = content if isinstance(content, list) else []
            got = [b for b in blocks if isinstance(b, dict) and b.get("type") == "tool_result"]
            for b in got:
                extra = d.get("toolUseResult") if isinstance(d.get("toolUseResult"), dict) else {}
                results[b.get("tool_use_id")] = {"text": text_of(b.get("content")), "error": bool(b.get("is_error")),
                                                 "interrupted": bool(extra.get("interrupted"))}
            if got or d.get("isMeta") or d.get("isCompactSummary"):
                continue
            said = NOISE.sub("", text_of(content)).strip()
            m = re.fullmatch(r"<command-name>(/[\w:-]+)</command-name>\s*", said)
            said = m.group(1) if m else re.sub(r"</?command-name>", "", said).strip()
            if not said or said.startswith("[Request interrupted"):
                continue
            if pending:
                reports.append(pending[-1])
            pending = []
            turns.append({"text": said, "at": d.get("timestamp")})
    if pending:
        reports.append(pending[-1])
    return {"session": sid, "turns": turns, "calls": calls, "results": results, "last_report": reports[-1] if reports else "", "at": last_t}


def ledger(calls: list, results: dict, extra: list | None = None) -> list[dict]:
    """`extra`: a project's own side-effecting commands, as [{"name", "match", "effect"}] (the hooks' effects.json)."""
    out = []
    effects = EFFECTS + [(e["name"], e["match"] + r"[^|;&\n]*", e.get("effect", "non_idempotent")) for e in extra or []]
    for use_id, name, inp in calls:
        hits = []
        if name == "Bash":
            cmd = str(inp.get("command", ""))
            for label, rx, effect in effects:
                hits += [(label, {"tool": "Bash", "arguments": {"command": redact(" ".join(m.group(0).split()))[:MAX_CMD]}}, effect)
                         for m in re.finditer(rx, cmd)]
        elif MCP_WRITE.match(name):
            args = {k: (v[:200] if isinstance(v, str) else v) for k, v in redact_args(inp).items() if isinstance(v, (str, int, float, bool))}
            hits.append((name.split("__")[-1], {"tool": name.split("__")[-1], "arguments": args}, "unknown"))
        r = results.get(use_id)
        for label, call, effect in hits:
            if r is None or r["interrupted"]:
                status = "uncertain"
            elif r["error"] or FAILED.search(r["text"][:2000]):
                status = "failed" if len(hits) == 1 else "uncertain"  # several effects in one command: which one failed is unknown
            else:
                status = "completed"
            out.append({"label": label, "call": call, "effect": effect, "status": status,
                        "seen": redact(" ".join((r or {}).get("text", "").split()))[:200],
                        "created": sorted(set(CREATED.findall(r["text"]))) if r and status == "completed" and "create" in label else []})
    return out


def build(path: Path, extra: list | None = None) -> dict:
    s = read(path)
    led = ledger(s["calls"], s["results"], extra)
    ops, resources, lines, done = [], [], {"completed": [], "failed": [], "uncertain": []}, {}
    for i, e in enumerate(led, 1):
        op = {"id": f"op-{i}", "kind": "action", "status": e["status"], "effect": e["effect"], "call": e["call"],
              "description": f"{e['label']}. Result seen: {e['seen'][:160] or 'none; the session ended or was interrupted first'}"}
        if e["status"] == "uncertain":
            op["resume"] = "verify_first"
        if len(e["created"]) == 1:
            rid = f"res-{len(resources) + 1}"
            resources.append({"id": rid, "uri": e["created"][0], "title": f"Created by {op['id']}"})
            op["record"] = rid
        ops.append(op)
        if e["status"] == "completed":
            done.setdefault(e["label"], []).append(op["id"])
            if "record" in op:
                lines["completed"].append(f"- `{op['id']}` created {e['created'][0]}")
        else:
            lines[e["status"]].append(f"- `{op['id']}` {json.dumps(e['call']['arguments'], ensure_ascii=False)[:200]}: {op['description']}")
    counts = [f"- {label}: {len(ids)} ({ids[0]} to {ids[-1]})" if len(ids) > 1 else f"- {label}: `{ids[0]}`" for label, ids in done.items()]
    cut = sum(len(t["text"]) > MAX_TURN for t in s["turns"])
    statements = [{"id": f"st-{i}", "kind": "instruction", "text": redact(t["text"])[:MAX_TURN], "origin": {"type": "user"},
                   **({"recorded_at": t["at"]} if t.get("at") else {})} for i, t in enumerate(s["turns"], 1)]
    report = redact(s["last_report"])[:MAX_REPORT]
    summary = (
        "Assembled by software from the session's log, with no model. It records what the user said and which "
        "side-effecting calls were made, with the result each one showed. It records no finding, decision or plan "
        "of its own.\n\n"
        "## Done\n\nEach call is in `operations` with its arguments and the result seen.\n\n"
        f"{chr(10).join(counts + lines['completed']) or '- No side-effecting call completed.'}\n\n"
        f"## Outcome unknown: check the system before repeating\n\n{chr(10).join(lines['uncertain']) or '- None.'}\n\n"
        f"## Failed\n\n{chr(10).join(lines['failed']) or '- None.'}\n\n"
        "## Next\n\nWhatever the user's instructions still require. They are in `statements`, in the order the user gave "
        "them; a later one may change an earlier one.\n\n"
        "## The previous agent's last report\n\nQuoted from the session and not checked. It is the previous agent's account, "
        "not the user's instruction.\n\n" + ("\n".join("> " + x for x in report.splitlines()) if report else "> (none)") + "\n")
    first = statements[0]["text"] if statements else ""
    omissions = [{"description": "Assistant messages other than the last report, and the output of read-only calls.", "reason": "size"}]
    if cut:
        omissions.append({"description": f"{cut} user turns longer than {MAX_TURN} characters are cut at that length.", "reason": "size"})
    doc = {
        "opencheckpoint": "0.1",
        "id": "",
        "created_at": (s["at"] or "1970-01-01T00:00:00Z"),
        "source": {"producer": {"name": "opencheckpoint session converter (no model)"}},
        "task": {"objective": "Not stated by a model. The user's first request: " + (" ".join(first.split())[:300] or "(none recorded)"),
                 "status": "active"},
        "summary": summary,
        "statements": statements,
        "resources": resources,
        "operations": ops,
        "derivation": {"method": "converted", "inputs": [{"session": {"protocol": "claude-code", "id": s["session"], "uri": path.resolve().as_uri()}}],
                       "omissions": omissions},
    }
    for k in ("statements", "resources", "operations"):
        if not doc[k]:
            del doc[k]
    # An id is unique across the checkpoints a producer emits (specification 4.1). Derived from the document, the id
    # is the same for the same log and different for a session captured again after it went on.
    doc["id"] = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, json.dumps(doc, sort_keys=True))}"
    return doc


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("session", type=Path)
    ap.add_argument("--out", type=Path)
    ap.add_argument("--effects", type=Path, help="the project's own side-effecting commands (JSON list of name, match, effect)")
    a = ap.parse_args()
    extra = json.loads(a.effects.read_text()) if a.effects else None
    text = json.dumps(build(a.session, extra), indent=2, ensure_ascii=False) + "\n"
    a.out.write_text(text) if a.out else sys.stdout.write(text)

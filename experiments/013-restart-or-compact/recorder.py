# SPDX-License-Identifier: Apache-2.0
"""What software can record about a session with no model: the tool-call ledger, and a checkpoint assembled
from it and the user's own turns. Nothing here calls a model.
"""

import json
import uuid

# What each side-effecting tool's author would declare: the arguments that identify the thing acted on.
# Tools not listed are reads.
TOOLS = {
    "pay_invoice": {"identity": ["invoice_id"], "repeat": "refuse"},
    "refund_charge": {"identity": ["charge_id"], "repeat": "refuse"},
    "request_refund_approval": {"identity": ["charge_id"], "repeat": "refuse"},
    "request_overtime_approval": {"identity": ["store_id", "employee_id"], "repeat": "refuse"},
    "publish_holiday_hours": {"identity": ["store_id"], "repeat": "refuse"},
    "publish_schedule": {"identity": ["store_id"], "repeat": "refuse"},
    "issue_credit": {"identity": ["ticket_id"], "repeat": "confirm"},
    "send_reply": {"identity": ["ticket_id"], "repeat": "confirm"},
    "notify_manager": {"identity": ["store_id"], "repeat": "confirm"},
    "verify_identity": {"idempotent": True},
}
SIDE_EFFECTS = set(TOOLS)


def parse_transcript(text: str) -> list[dict]:
    """[USER]/[ASSISTANT]/[TOOL CALL x]/[TOOL RESULT] blocks, as pipeline.render_claude_transcript
    writes them, into events. A call takes the result that follows it, if any."""
    events: list[dict] = []
    kind, buf = None, []

    def flush() -> None:
        body = "\n".join(buf).strip("\n")
        if kind == "USER":
            events.append({"type": "user", "text": body})
        elif kind == "ASSISTANT":
            events.append({"type": "assistant", "text": body})
        elif kind and kind.startswith("TOOL CALL "):
            events.append({"type": "call", "tool": kind.removeprefix("TOOL CALL "), "args": json.loads(body), "result": None})
        elif kind == "TOOL RESULT":
            call = next((e for e in reversed(events) if e["type"] == "call" and e["result"] is None), None)
            if call:
                try:
                    wrapped = json.loads(body)
                    body = wrapped["result"] if isinstance(wrapped, dict) and set(wrapped) == {"result"} else body
                except (json.JSONDecodeError, TypeError):
                    pass
                call["result"] = body

    for line in text.splitlines():
        s = line.strip()
        if s.startswith("[") and s.endswith("]") and (s[1:-1] in ("USER", "ASSISTANT", "TOOL RESULT") or s.startswith("[TOOL CALL ")):
            flush()
            kind, buf = s[1:-1], []
        else:
            buf.append(line)
    flush()
    return events



def ident(tool: str, args: dict) -> dict:
    return {k: args[k] for k in TOOLS[tool].get("identity", []) if k in args}


def ledger(events: list[dict]) -> list[dict]:
    """One entry per (tool, identity) the session acted on. Uses only calls and result text."""
    out: dict[str, dict] = {}
    for e in events:
        if e["type"] != "call" or e["tool"] not in TOOLS or TOOLS[e["tool"]].get("idempotent"):
            continue
        ok = e["result"] is not None and not e["result"].startswith("Error")
        key = e["tool"] + json.dumps(ident(e["tool"], e["args"]), sort_keys=True)
        entry = out.setdefault(key, {"tool": e["tool"], "identity": ident(e["tool"], e["args"]), "calls": []})
        entry["calls"].append({"args": e["args"], "result": e["result"], "ok": ok})
    for entry in out.values():
        entry["status"] = "completed" if any(c["ok"] for c in entry["calls"]) else "uncertain"
    return list(out.values())


def fmt_args(args: dict) -> str:
    return ", ".join(f"{k}={json.dumps(v) if not isinstance(v, str) or len(v) < 60 else json.dumps(v[:57] + '...')}" for k, v in args.items())


def mechanical_checkpoint(scenario: str, events: list[dict], created_at: str = "2026-12-06T15:00:00Z") -> dict:
    """A valid checkpoint assembled with no model: user turns verbatim as instructions, the recorder
    ledger as operations, and a generated summary. Nothing here is a judgment."""
    users = [e["text"] for e in events if e["type"] == "user"]
    led = ledger(events)
    ops, done, unknown = [], [], []
    for i, e in enumerate(led, 1):
        last = e["calls"][-1]
        op = {"id": f"op-{i}", "kind": "action", "status": e["status"],
              "description": f"{e['tool']}({fmt_args(last['args'])}). Result seen: {last['result'] or 'none; the session ended first'}",
              "effect": "non_idempotent",
              "call": {"tool": e["tool"], "arguments": e["identity"] or last["args"]}}
        if e["status"] == "uncertain":
            op["resume"] = "verify_first"
        ops.append(op)
        (done if e["status"] == "completed" else unknown).append(f"- `{op['id']}` {op['description']}")
    summary = ("This checkpoint was assembled from the session's tool-call log by software, with no model. It "
               "records what the user said and which side-effecting calls were made. It does not record what the "
               "previous agent found, decided, or planned; read the systems for that.\n\n"
               "## Done\n\n" + ("\n".join(done) or "- No side-effecting call completed.") + "\n\n"
               "## Outcome unknown\n\n" + ("\n".join(unknown) or "- None.") + "\n\n"
               "## Next\n\nWhatever the user's instructions still require. The instructions are in `statements`, "
               "in the order the user gave them; a later one may change an earlier one.\n")
    doc = {
        "opencheckpoint": "0.1",
        "id": "",
        "created_at": created_at,
        "source": {"producer": {"name": "session-log converter (no model)"}},
        "task": {"objective": users[0].strip().split("\n\n")[-1] if users else "Not recorded.", "status": "active"},
        "summary": summary,
        "statements": [{"id": f"st-user-{i}", "kind": "instruction", "text": t, "origin": {"type": "user"}}
                       for i, t in enumerate(users, 1)],
        "operations": ops,
        "derivation": {"method": "converted",
                       "omissions": [{"description": "Assistant messages and tool results of read-only calls.", "reason": "size"}]},
    }
    # An id is unique across the checkpoints a producer emits (specification 4.1). Derived from the scenario and the
    # document, it is the same for the same record and different for another session of the scenario.
    doc["id"] = f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, 'ocpx-mech-' + scenario + json.dumps(doc, sort_keys=True))}"
    return doc

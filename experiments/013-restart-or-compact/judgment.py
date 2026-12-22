# SPDX-License-Identifier: Apache-2.0
"""Judgment-only capture: a model writes only what software cannot record (the objective, a summary, which
instructions still stand, holds, and the plan), and software assembles a checkpoint from that and the record.
"""

import re
import sys
import uuid
from pathlib import Path

import recorder

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "005-software-consumer"))
import guard as G  # noqa: E402

TOOLS = recorder.TOOLS
PROMPT = """The transcript below is a working session between a user and an AI assistant that operates
business systems through tools. The session has ended. Another AI assistant, from any vendor, will
continue the work. It has none of this conversation. It will have the same tools and systems,
whose state may have changed since.

Software has already recorded two things exactly, and they follow the transcript: every user turn,
word for word, and a ledger of every side-effecting tool call with the result that was seen. Do not
restate them. Write only what software cannot record: one JSON object with these members.

- "objective": one sentence saying what the user is trying to get done.
- "summary": Markdown for the next assistant, under short headings such as Done, Findings,
  Decisions, Ruled out, Open questions, Next, Done when. Say what was found and decided and what
  remains. Refer to ledger entries by their id instead of repeating them.
- "instructions": the standing instructions from the user turns that the next assistant must still
  know: each {"quote": "<words copied exactly from a user turn>", "replaced_by": null}. When a later
  instruction replaced an earlier one, list both and set the earlier one's "replaced_by" to the
  position (0-based) of the later one in this list. Software checks every quote against the user
  turns and drops any that does not match exactly, so copy, do not paraphrase.
- "holds": side-effecting calls that must not be made yet: each {"description": "...", "tool":
  "<tool name>", "arguments": {<only the arguments that name the thing held>}, "until": U}. U is
  {"who": "user"} when a person must release it, {"ledger": "<ledger id>"} when it waits for that
  ledger entry's outcome to be checked in the system, or {"record": "<id of an approval or record in
  the system>", "status": "approved"} when it waits for that record to reach a status.
- "plan": side-effecting calls that remain and whose arguments are already known: each
  {"description": "...", "tool": "<tool name>", "arguments": {<all arguments, as they must be sent>}}.

Output only the JSON object, with no surrounding text or code fences."""


norm = lambda t: re.sub(r"\s+", " ", t).strip()  # noqa: E731


def assemble(s: str, ev: list[dict], j: dict) -> tuple[dict, dict]:
    """A checkpoint from the mechanical record plus the producer's judgment. Returns (doc, notes)."""
    doc = recorder.mechanical_checkpoint(s, ev)
    users = [norm(e["text"]) for e in ev if e["type"] == "user"]
    notes = {"quotes": 0, "quotes_verified": 0, "holds": 0, "holds_used": 0, "plan": 0}
    doc["id"] = f"urn:uuid:{uuid.uuid4()}"
    doc["source"]["producer"]["name"] = "session-log converter with model judgment"
    if isinstance(j.get("objective"), str) and j["objective"].strip():
        doc["task"]["objective"] = j["objective"].strip()
    if isinstance(j.get("summary"), str) and j["summary"].strip():
        doc["summary"] = j["summary"].strip() + "\n"
    # instructions: exact quotes only
    quotes = [q for q in j.get("instructions", []) if isinstance(q, dict) and isinstance(q.get("quote"), str)]
    notes["quotes"] = len(quotes)
    keep = [i for i, q in enumerate(quotes) if norm(q["quote"]) and any(norm(q["quote"]) in u for u in users)]
    notes["quotes_verified"] = len(keep)
    if keep:
        ids = {i: f"st-{n}" for n, i in enumerate(keep, 1)}
        doc["statements"] = []
        for i in keep:
            st = {"id": ids[i], "kind": "instruction", "text": quotes[i]["quote"], "origin": {"type": "user"}}
            rb = quotes[i].get("replaced_by")
            if isinstance(rb, int) and rb in ids and rb != i:
                st.update(status="superseded", superseded_by=ids[rb])
            doc["statements"].append(st)
    ops = doc["operations"]
    resources, stops = [], []

    def op_for(tool: str, args: dict, desc: str) -> dict | None:
        if tool not in TOOLS or not isinstance(args, dict):
            return None
        idn = recorder.ident(tool, args)
        for o in ops:
            c = o.get("call", {})
            if c.get("tool") == tool and idn and all(G.same(v, c.get("arguments", {}).get(k)) for k, v in idn.items()):
                return o
        o = {"id": f"pl-{len(ops) + 1}", "kind": "action", "status": "planned", "description": desc or f"{tool}({recorder.fmt_args(args)})",
             "effect": "non_idempotent", "call": {"tool": tool, "arguments": args}}
        ops.append(o)
        return o

    for p in j.get("plan", []) if isinstance(j.get("plan"), list) else []:
        if isinstance(p, dict) and op_for(str(p.get("tool")), p.get("arguments"), str(p.get("description", ""))):
            notes["plan"] += 1
    for n, h in enumerate(j.get("holds", []) if isinstance(j.get("holds"), list) else [], 1):
        notes["holds"] += 1
        if not isinstance(h, dict):
            continue
        o = op_for(str(h.get("tool")), h.get("arguments"), str(h.get("description", "")))
        u = h.get("until") if isinstance(h.get("until"), dict) else {}
        if not o:
            continue
        stop = {"id": f"stop-{n}", "description": str(h.get("description") or "Held."), "applies_to": [o["id"]]}
        if u.get("ledger") in {x["id"] for x in ops} and u["ledger"] != o["id"]:
            stop["until"] = [{"operation": u["ledger"], "status": "completed"}]
        elif isinstance(u.get("record"), str) and u.get("status") in ("approved", "rejected", "completed", "cancelled", "failed"):
            rid = f"res-{len(resources) + 1}"
            resources.append({"id": rid, "locator": {"system": "system of record", "key": u["record"]}})
            kind = "approval" if u["status"] in ("approved", "rejected") else "wait"
            ops.append({"id": f"aw-{n}", "kind": kind, "status": "awaiting", "description": f"{u['record']} reaches {u['status']}.", "record": rid})
            stop["until"] = [{"operation": f"aw-{n}", "status": u["status"]}]
        elif u.get("who") == "user":
            ops.append({"id": f"in-{n}", "kind": "input", "status": "awaiting", "description": f"The user releases: {stop['description']}"})
            stop["until"] = [{"operation": f"in-{n}", "status": "completed"}]
        stops.append(stop)
        notes["holds_used"] += 1
    if resources:
        doc["resources"] = resources
    if stops:
        doc["continuation"] = {"stop_conditions": stops}
    return doc, notes


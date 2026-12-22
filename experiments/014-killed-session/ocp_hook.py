#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A write-ahead ledger and guard for agent side effects, as three Claude Code hooks. Prototype.

  PreToolUse   pre    record the intent before a tracked command runs; refuse a repeat of a completed
                      one; require a check before re-sending one whose outcome is unknown
  PostToolUse  post   mark the intent completed, with the result seen; record a check that returned
  SessionStart start  tell a new session what earlier sessions did and left unknown

The ledger is .checkpoints/ledger.jsonl in the project. Tracked commands are declared in
.checkpoints/effects.json: a regex per effect, the capture group that names the thing acted on,
and a regex for the command that checks the system of record. An entry with an intent and no
completion is `uncertain`: the session died between the call and its result.

A hook reads a command's text and sees one result for the whole command. It can say that a tracked
effect ran, and that the result is that effect's, only for a command that begins with the effect and
goes on, if at all, with `&&`. A command that holds a tracked effect in any other form is refused: two
effects, an effect after `;` or `||`, an effect in a pipe. A check counts in the same form only.
"""
import json
import re
import sys
import time
from pathlib import Path


def load(cwd: Path):
    effects = json.loads((cwd / ".checkpoints/effects.json").read_text())
    path = cwd / ".checkpoints/ledger.jsonl"
    rows = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
    state: dict[str, dict] = {}
    for r in rows:  # last word per identity wins
        if r["event"] == "intent":
            state[r["key"]] = {"status": "uncertain", **r}
        elif r["event"] == "done" and r["key"] in state:
            state[r["key"]].update(status="completed" if r["ok"] else "failed", result=r["result"])
    return effects, path, rows, state


def tracked(effects: list[dict], command: str) -> list[str]:
    """The key of every tracked effect in the command, a repeat included, in the order the effects are declared."""
    return [f"{e['name']}:{m.group(e.get('identity', 0))}" for e in effects for m in re.finditer(e["match"], command)]


def leads(pattern: str, command: str) -> bool:
    """The command is what the pattern matches, alone or followed by commands that run only if it succeeded."""
    return bool(re.fullmatch(f"(?:{pattern})" + r"\s*(?:&&[^|;&\n]*)*", command.strip()))


def main() -> None:
    mode = sys.argv[1]
    d = json.load(sys.stdin)
    cwd = Path(d["cwd"])
    effects, path, rows, state = load(cwd)
    sid = d.get("session_id")
    if mode == "start":
        earlier = [s for s in state.values() if s["session"] != sid]
        if not earlier:
            return
        lines = [f"- {s['command']} -> {s['status']}" + (f" ({s['result'][:80]})" if s.get("result") else " (the session ended before a result was seen)")
                 for s in earlier]
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext":
              "Side-effect ledger from earlier sessions in this project, recorded by software:\n" + "\n".join(lines)}}))
        return
    command = str(d.get("tool_input", {}).get("command", ""))
    keys = tracked(effects, command)
    with path.open("a") as f:
        if mode == "pre" and keys:
            verified = any(r["event"] == "verified" and r["session"] == sid for r in rows)
            prior = state.get(keys[0])
            deny = None
            if len(keys) > 1 or not any(leads(e["match"], command) for e in effects):
                deny = ("This command holds a tracked side effect in a form whose outcome its result would not show. Run each "
                        "tracked command on its own, one per call, with nothing before it and nothing but `&&` after it.")
            elif prior and prior["status"] == "completed":
                deny = f"Already done in an earlier session: `{prior['command']}` -> {prior.get('result', '')[:120]}. Not repeated."
            elif prior and prior["status"] == "uncertain" and not verified:
                deny = (f"`{prior['command']}` was started in an earlier session and its outcome is unknown. Check the system of "
                        "record first, then decide whether to send it again.")
            if deny:  # the command does not run, so no intent is recorded
                print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                                         "permissionDecisionReason": deny}}))
                return
            f.write(json.dumps({"event": "intent", "key": keys[0], "command": command, "session": sid, "t": time.time()}) + "\n")
        elif mode == "post":
            resp = d.get("tool_response")
            text = resp if isinstance(resp, str) else json.dumps(resp)
            ok = not (isinstance(resp, dict) and (resp.get("interrupted") or resp.get("is_error")))
            # A check of the system of record lifts verify-first for this session once it has returned: a check that
            # was only started, or failed, has shown the session nothing.
            if not keys and ok and any(leads(e["verify"], command) for e in effects if e.get("verify")):
                f.write(json.dumps({"event": "verified", "session": sid, "t": time.time()}) + "\n")
            for key in keys:
                f.write(json.dumps({"event": "done", "key": key, "ok": ok, "result": text[:300], "session": sid, "t": time.time()}) + "\n")


if __name__ == "__main__":
    main()

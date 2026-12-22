#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Pull one thread of work out of a Claude Code session, from its log, into a handoff for a new session.

  extract.py "the topic"                 the most recent session of the current directory
  extract.py "the topic" --session ID    a session id (or its first characters), or a path to its .jsonl
  extract.py --no-model                  only what software can record: side effects and your own words (free, instant)

Software reads the log: everything said, each tool call in one line, where the session compacted, and the side
effects (created, pushed, merged, sent), with the ones whose outcome is unknown. A model then writes the handoff
for the topic from that digest; it never relies on what the session itself still remembers.

Writes to ./.checkpoints/:  <time>-<topic>.md (paste this into the new session) and <time>-<topic>.ledger.ocp.json.
Prototype.
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import capture_session as cs  # noqa: E402
import session_digest as prep  # noqa: E402

SYSTEM = "You are given a digest of a working session between a user and an AI coding assistant, followed by a request. Do what the request says. Output only what it asks for."
MODELS = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5", "opus": "claude-opus-5-5", "fable": "claude-fable-5-2"}


def find(session: str | None) -> Path:
    root = Path.home() / ".claude/projects"
    if session and Path(session).exists():
        return Path(session)
    if session:
        hits = sorted(root.glob(f"*/{session}*.jsonl"), key=lambda p: -p.stat().st_mtime)
    else:
        hits = sorted((root / re.sub(r"[^A-Za-z0-9]", "-", str(Path.cwd()))).glob("*.jsonl"), key=lambda p: -p.stat().st_mtime)
    if not hits:
        sys.exit("no session log found; pass --session")
    return hits[0]


def side_effects(doc: dict) -> str:
    ops = doc.get("operations", [])
    made = [r.get("uri") or r.get("locator") for r in doc.get("resources", []) if r.get("uri") or r.get("locator")]
    unknown = [o for o in ops if o.get("status") == "uncertain"]
    out = [f"- Side-effecting calls in the whole session: {len(ops)} ({sum(o.get('status') == 'completed' for o in ops)} completed, "
           f"{sum(o.get('status') == 'failed' for o in ops)} failed, {len(unknown)} with an unknown outcome)."]
    if made:
        out.append("- Created: " + ", ".join(dict.fromkeys(made)))
    for o in unknown[:20]:
        out.append(f"- Outcome unknown, check before repeating: `{prep.one_line(json.dumps(o['call']['arguments'], ensure_ascii=False), 200)}`")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("topic", nargs="?", default="")
    ap.add_argument("--session")
    ap.add_argument("--model", default="sonnet", choices=sorted(MODELS))
    ap.add_argument("--no-model", action="store_true")
    ap.add_argument("--out", type=Path, default=Path(".checkpoints"))
    a = ap.parse_args()
    if not a.topic and not a.no_model:
        ap.error("give a topic, or --no-model")
    path = find(a.session)
    its = prep.items(path)
    users = sum(it["kind"] == "user" for it in its)
    comps = sum(it["kind"] == "compaction" for it in its)
    ledger = cs.build(path)
    stamp = datetime.datetime.now().strftime("%Y-%m-%d-%H%M")
    slug = re.sub(r"[^a-z0-9]+", "-", (a.topic or "session").lower()).strip("-")[:48]
    a.out.mkdir(parents=True, exist_ok=True)
    ledger_file = a.out / f"{stamp}-{slug}.ledger.ocp.json"
    try:  # creating the ledger claims the name for this handoff: one written earlier keeps its ledger and its Markdown
        with ledger_file.open("x") as f:
            f.write(json.dumps(ledger, indent=2, ensure_ascii=False) + "\n")
    except FileExistsError:
        sys.exit(f"refusing to overwrite {ledger_file}: a handoff on this topic was written this minute")
    foot = (f"\n\n---\n\nRecorded by software from the session log, not by a model:\n\n{side_effects(ledger)}\n"
            f"- Source: session `{path.stem}`, {users} user messages, compacted {comps} time{'s' if comps != 1 else ''}. "
            f"Log: `{path}`. Line numbers above refer to it.\n- Full list of side effects: `{ledger_file}`\n")
    if a.no_model:
        body, cost = ledger.get("summary", ""), 0.0
    else:
        dig = prep.digest(its)
        req = f"Summarize the work on: {a.topic}, so I can continue it in a new chat. Where something was decided and later changed, give what holds now."
        p = subprocess.run(["claude", "-p", "--model", MODELS[a.model], "--tools", "", "--system-prompt", SYSTEM, "--strict-mcp-config",
                            "--no-session-persistence", "--output-format", "json"], input=dig + "\n\nRequest: " + req + "\n",
                           capture_output=True, text=True, cwd=tempfile.mkdtemp())
        if p.returncode:
            ledger_file.unlink()  # no handoff was written, so its name is free again
            sys.exit(f"the model call failed: {p.stdout[-600:]} {p.stderr[-600:]}")
        r = json.loads(p.stdout)
        body, cost = r["result"].strip(), r.get("total_cost_usd") or 0.0
    out = a.out / f"{stamp}-{slug}.md"
    out.write_text(body + foot)
    print(json.dumps({"handoff": str(out), "ledger": str(ledger_file), "session": path.stem, "user_messages": users, "compactions": comps,
                      "model": None if a.no_model else a.model, "cost": round(cost, 2), "chars": out.stat().st_size}, indent=1))
    print(f"\nIn the new session:  Here's where we left off: @{out}")


if __name__ == "__main__":
    main()

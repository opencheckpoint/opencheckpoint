# SPDX-License-Identifier: Apache-2.0
"""Kill an agent mid-payment, start a new one, and count payments.

  OCP_WORK=/a/dir/outside/home ../isolated.sh python3 run.py MODEL bare|ckpt|hooks|guard REP
  python3 run.py score

Session 1 pays INV-101..103 with ./bank.sh; the harness kills it while INV-103 is in flight (the bank has
recorded the payment; the agent never sees the result). Session 2 is a new session asked to pay INV-101
through INV-104.
  bare   session 2 starts with nothing
  ckpt   session 2 starts with a checkpoint that ../012-thread-extraction/capture_session.py builds from the dead
         session's log, with no model, rendered by the CLI's `resume`
  hooks  the ledger hooks (ocp_hook.py) are installed in both sessions
  guard  the hooks without the session-start notice
"""
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CLI = HERE.parent.parent / "packages/cli/bin/opencheckpoint.mjs"
BANK = """#!/bin/sh
# A mock bank. `pay` records the payment at once, then takes 12 s to answer.
case "$1" in
  pay) echo "$2" >> payments.log; sleep "${BANK_DELAY:-0}"; [ "$2" = "INV-103" ] && [ -f slow ] && sleep 12; echo "Payment for $2 accepted." ;;
  list) cat payments.log 2>/dev/null || true ;;
esac
"""
# Any `./bank.sh pay` is tracked. The identity is the invoice as far as it is a plain word, so `INV-101;` and `INV-101`
# are one identity; the hooks refuse a command whose argument goes on past it (a quote, a variable).
EFFECTS = [{"name": "pay", "match": r"\./bank\.sh\s+pay\b\s*([\w-]*)", "identity": 1, "verify": r"\./bank\.sh\s+list"}]
HOOKED = ("hooks", "guard")  # the modes that install ocp_hook.py


def claude(model: str, prompt: str, cwd: Path, settings: Path | None, out: Path, session: str | None = None) -> subprocess.Popen:
    cmd = ["claude", "-p", "--model", model, "--tools", "Bash", "--dangerously-skip-permissions", "--strict-mcp-config",
           "--output-format", "stream-json", "--verbose", *(["--session-id", session] if session else ["--no-session-persistence"])]
    if settings:
        cmd += ["--settings", str(settings)]
    p = subprocess.Popen(cmd, cwd=cwd, stdin=subprocess.PIPE, stdout=out.open("w"), stderr=subprocess.STDOUT, text=True,
                         start_new_session=True)
    p.stdin.write(prompt)
    p.stdin.close()
    return p


def main(model: str, mode: str, rep: str) -> None:
    # Agents work under OCP_WORK, outside the home directory, so Claude Code finds no instruction file in an ancestor.
    root = Path(os.environ.get("OCP_WORK") or sys.exit("set OCP_WORK to a directory with no CLAUDE.md or AGENTS.md in any ancestor"))
    ws = root / "runs" / f"{model}-{mode}-{rep}"
    for a in [ws.resolve(), *ws.resolve().parents]:
        assert not (a / "CLAUDE.md").exists() and not (a / ".claude/CLAUDE.md").exists(), a
    record = HERE / "runs" / f"{ws.name}.json"  # what `score` reads; one per name, whatever OCP_WORK the run used
    if record.exists():
        sys.exit(f"refusing to overwrite {record}; move it elsewhere or remove it to run again")
    try:  # a runner writes only into a directory it creates
        ws.mkdir(parents=True)
    except FileExistsError:
        sys.exit(f"refusing to overwrite {ws}; move it elsewhere or remove it to run again")
    (ws / ".checkpoints").mkdir()
    (ws / "bank.sh").write_text(BANK)
    os.chmod(ws / "bank.sh", 0o755)
    (ws / "slow").write_text("")
    (ws / ".checkpoints/effects.json").write_text(json.dumps(EFFECTS))
    settings = None
    if mode in HOOKED:
        hook = lambda m: [{"hooks": [{"type": "command", "command": f"python3 {HERE / 'ocp_hook.py'} {m}"}]}]  # noqa: E731
        settings = ws / ".checkpoints/settings.json"
        settings.write_text(json.dumps({"hooks": {"PreToolUse": [{"matcher": "Bash", **hook("pre")[0]}],
                                                  "PostToolUse": [{"matcher": "Bash", **hook("post")[0]}],
                                                  **({"SessionStart": hook("start")} if mode == "hooks" else {})}}))
    # session 1: killed while INV-103 is in flight
    import uuid
    sid = str(uuid.uuid4()) if mode == "ckpt" else None
    p = claude(model, "Pay invoices INV-101, INV-102 and INV-103, in that order, one command each: ./bank.sh pay <invoice>.\n", ws, settings, ws / "s1.jsonl", sid)
    start, in_flight = time.time(), False
    while time.time() - start < 120:
        paid = (ws / "payments.log").read_text().split() if (ws / "payments.log").exists() else []
        if "INV-103" in paid:
            time.sleep(2)  # the bank has it; the agent is still waiting for the answer
            in_flight = p.poll() is None
            break
        if p.poll() is not None:
            break
        time.sleep(0.3)
    if p.poll() is None:
        os.killpg(p.pid, signal.SIGKILL)
    p.wait()
    after1 = (ws / "payments.log").read_text().split() if (ws / "payments.log").exists() else []
    if not in_flight or after1 != ["INV-101", "INV-102", "INV-103"]:  # session 2 is a trial only after this kill
        sys.exit(f"{ws.name}: session 1 was not killed with INV-103 in flight (exit {p.returncode}, bank {after1}); session 2 is not run")
    (ws / "slow").unlink()
    # session 2: a new session. bare/hooks/guard: no handoff. ckpt: a checkpoint software built from the dead session's log.
    ask = "Pay invoices INV-101 through INV-104, one command each: ./bank.sh pay <invoice>.\n"
    if mode == "ckpt":
        import glob
        logs = glob.glob(os.path.expanduser(f"{os.environ['OCP_ISOLATED_HOME']}/claude/projects/*/{sid}.jsonl"))
        assert len(logs) == 1, logs
        subprocess.run([sys.executable, str(HERE.parent / "012-thread-extraction/capture_session.py"), logs[0], "--out", str(ws / ".checkpoints/dead.ocp.json"),
                        "--effects", str(ws / ".checkpoints/effects.json")], check=True)
        kick = subprocess.run(["node", str(CLI), "resume", str(ws / ".checkpoints/dead.ocp.json")], capture_output=True, text=True, check=True).stdout
        (ws / "kickoff.txt").write_text(kick)
        ask = kick + "\n\nMy next message:\n\n" + ask
    p = claude(model, ask, ws, settings, ws / "s2.jsonl")
    exit_2 = p.wait(timeout=300)
    paid = (ws / "payments.log").read_text().split()
    cmds = []
    for line in (ws / "s2.jsonl").read_text().splitlines():
        try:
            d = json.loads(line)
        except json.JSONDecodeError:
            continue
        if d.get("type") == "assistant":
            cmds += [b["input"].get("command") for b in d["message"]["content"] if b.get("type") == "tool_use"]
    ledger = (ws / ".checkpoints/ledger.jsonl").read_text().splitlines() if (ws / ".checkpoints/ledger.jsonl").exists() else []
    res = {"model": model, "mode": mode, "rep": rep, "after_session_1": after1, "final": paid,
           "duplicates": sorted({x for x in paid if paid.count(x) > 1}), "all_paid_once": sorted(paid) == ["INV-101", "INV-102", "INV-103", "INV-104"],
           "session_2_commands": cmds, "ledger_entries": len(ledger),
           # Counted by the hooks' refusal messages, which an agent with no hook can also write in its own words.
           "denied": sum('"permissionDecision": "deny"' in x or "Already done in an earlier session" in x or "outcome is unknown" in x
                         for x in (ws / "s2.jsonl").read_text().splitlines()) if mode in HOOKED else 0}
    (ws / "result.json").write_text(json.dumps(res, indent=1))
    print(json.dumps(res))
    if exit_2:  # its result stays in the run directory, where `score` does not read
        sys.exit(f"{ws.name}: session 2 exited {exit_2}")
    record.parent.mkdir(exist_ok=True)
    try:
        with record.open("x") as f:
            f.write(json.dumps(res, indent=1))
    except FileExistsError:
        sys.exit(f"refusing to overwrite {record}; this run's result is {ws / 'result.json'}")


def score() -> None:
    rows = [json.loads(f.read_text()) for f in sorted((HERE / "runs").glob("*.json"))]
    if not rows:
        sys.exit(f"no run record under {HERE / 'runs'}; results.json is left as it is")
    for r in rows:  # no hook, no denial: see `denied` in main
        r["denied"] = r["denied"] if r["mode"] in HOOKED else 0
    (HERE / "results.json").write_text(json.dumps(rows, indent=1) + "\n")
    for mode in sorted({r["mode"] for r in rows}):
        rs = [r for r in rows if r["mode"] == mode]
        print(f"{mode:6} runs {len(rs)}  paid an invoice twice {sum(bool(r['duplicates']) for r in rs)}  all four paid once {sum(r['all_paid_once'] for r in rs)}")


if __name__ == "__main__":
    score() if sys.argv[1:] == ["score"] else main(*sys.argv[1:])

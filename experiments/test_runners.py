# SPDX-License-Identifier: Apache-2.0
"""Offline tests of the experiment runners. No model is called.

  python3 experiments/test_runners.py

The run-directory rule, that a runner writes only into a directory it creates: experiment 003's
pipeline (004 to 007 run through it), 008's pair runner, 002's checkout builder, and the runners of
013 and 014, which also keep a failed agent out of the scores. These run in temporary directories,
with stand-in `claude` and `codex` executables first on PATH and a local Git repository where 002
looks for its clone. 001 and the commands of 002 are not covered: they need APFS `cp -c` and a
private or cloned checkout.

What software records from a session log (012's digest and converter, 013's recorder): no credential
in any output, an id of its own for each document, and an answer key checked against whole quotes.
014's hooks: each tracked effect in a command is checked, and a check counts once it has returned.
"""

import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

EXPERIMENTS = Path(__file__).resolve().parent
sys.path[:0] = [str(EXPERIMENTS / d) for d in ("002-swe-handoffs", "003-business-scenarios", "008-forking")]
import pipeline  # noqa: E402
import run_pairs  # noqa: E402
import swe  # noqa: E402


def load(name: str, directory: str):
    """A runner named run.py, as a module with a name of its own."""
    spec = importlib.util.spec_from_file_location(name, EXPERIMENTS / directory / "run.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


threads = load("run_012", "012-thread-extraction")
restart = load("run_013", "013-restart-or-compact")
killed = load("run_014", "014-killed-session")
import capture_session  # noqa: E402
import recorder  # noqa: E402


def files(d: Path) -> dict[str, bytes]:
    return {str(p.relative_to(d)): p.read_bytes() for p in sorted(d.rglob("*")) if p.is_file()}


class Runners(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        (self.tmp / "bin").mkdir()
        self.agents()
        self.enterContext(mock.patch.dict(os.environ, PATH=f"{self.tmp / 'bin'}{os.pathsep}{os.environ['PATH']}"))
        # 008 writes its pairs and results beside the runner; send both to the temporary directory.
        self.enterContext(mock.patch.object(run_pairs, "RUNS", self.tmp / "pairs"))
        self.enterContext(mock.patch.object(run_pairs, "HERE", self.tmp))
        # 013 and 014 write beside the runner too, and start their agents under OCP_WORK.
        self.enterContext(mock.patch.object(restart, "HERE", self.tmp / "013"))
        self.enterContext(mock.patch.object(killed, "HERE", self.tmp / "014"))
        (self.tmp / "014").mkdir()
        self.enterContext(mock.patch.dict(os.environ, OCP_WORK=str(self.tmp / "work")))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def agents(self, **exits: int) -> None:
        """Stand-ins that read the prompt, print one event, and exit 0 or the status given."""
        for agent in ("claude", "codex"):
            path = self.tmp / "bin" / agent
            path.write_text(f"#!/bin/sh\ncat >/dev/null\necho '{{}}'\nexit {exits.get(agent, 0)}\n")
            path.chmod(0o755)

    def test_a_second_run_is_refused_and_the_first_is_unchanged(self) -> None:
        root = self.tmp / "root"
        pipeline.cmd_run("claude", "payments", "A", 0, root)
        recorded = files(root)
        self.assertIn("payments-claude-A-0/meta.json", recorded)
        with self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            pipeline.cmd_run("claude", "payments", "A", 0, root)
        self.assertEqual(files(root), recorded)

    def test_source_refuses_an_existing_handoff_directory(self) -> None:
        d = self.tmp / "handoffs" / "payments"
        d.mkdir(parents=True)
        (d / "transcript.md").write_text("recorded")
        with mock.patch.object(pipeline, "HERE", self.tmp), self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            pipeline.cmd_source("payments")
        self.assertEqual(files(d), {"transcript.md": b"recorded"})

    def test_one_of_several_launches_gets_the_directory(self) -> None:
        out, gate, outcomes = self.tmp / "root" / "run", threading.Barrier(8), []

        def launch() -> None:
            gate.wait()
            try:
                pipeline.claim(out)
                outcomes.append("created")
            except SystemExit:
                outcomes.append("refused")

        threads = [threading.Thread(target=launch) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(sorted(outcomes), ["created"] + ["refused"] * 7)

    def test_a_dangling_symlink_is_refused(self) -> None:
        link = self.tmp / "link"
        link.symlink_to(self.tmp / "missing")
        with self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            pipeline.claim(link)
        self.assertTrue(link.is_symlink())

    def test_a_pair_with_a_failed_agent_is_not_scored(self) -> None:
        self.agents(claude=2)
        with self.assertRaisesRegex(SystemExit, "claude exited 2"):
            run_pairs.run("naive-C", 0)
        self.agents()
        run_pairs.run("naive-C", 1)
        with self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            run_pairs.run("naive-C", 1)
        # An agent that exits before reading its prompt raises in its worker and records no exit: the
        # pair fails and is left out like the first.
        execute = pipeline.execute

        def launch(cmd: list[str], prompt: str, cwd: Path, events: Path) -> dict:
            if cmd[0] == "claude":
                events.write_text("")
                raise BrokenPipeError
            return execute(cmd, prompt, cwd, events)

        with mock.patch.object(pipeline, "execute", launch), mock.patch.object(threading, "excepthook"):
            with self.assertRaisesRegex(SystemExit, "claude recorded no exit"):
                run_pairs.run("naive-C", 2)
        self.assertEqual(list(json.loads((self.tmp / "pairs" / "naive-C-2" / "meta.json").read_text())["agents"]), ["codex"])
        run_pairs.score()
        rows = json.loads((self.tmp / "results.json").read_text())
        self.assertEqual([(r["condition"], r["repeat"]) for r in rows], [("naive-C", 1)])

    def test_the_002_checkout_writes_nothing_beside_its_directory(self) -> None:
        cache, dest = self.tmp / "cache", self.tmp / "runs" / "repo"
        (cache / "example__repo" / "pkg").mkdir(parents=True)
        (cache / "example__repo" / "pkg" / "mod.py").write_text("x = 1\n")
        git = ["git", "-C", str(cache / "example__repo"), "-c", "user.name=fixture", "-c", "user.email=fixture@example.com"]
        for args in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "Base"]):
            subprocess.run([*git, *args], check=True)
        base = subprocess.run([*git, "rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        dest.parent.mkdir()
        (dest.parent / "archive.tar").write_bytes(b"recorded")
        with mock.patch.object(swe, "CACHE", cache):
            swe.workspace({"repo": "example/repo", "base_commit": base}, dest)
        self.assertEqual({p.name: p.read_bytes() for p in dest.parent.iterdir() if p.is_file()}, {"archive.tar": b"recorded"})
        self.assertEqual({k: v for k, v in files(dest).items() if not k.startswith(".git/")}, {"pkg/mod.py": b"x = 1\n"})

    def test_013_refuses_a_recorded_run_and_scores_no_failed_one(self) -> None:
        source = self.tmp / "013" / "src-s"
        source.mkdir(parents=True)
        (source / "state.json").write_text(json.dumps(restart.initial()))
        runs = self.tmp / "013" / "runs"
        restart.run("s", "haiku", "A", 0)
        recorded = files(runs)
        with self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            restart.run("s", "haiku", "A", 0)
        self.assertEqual(files(runs), recorded)
        self.agents(claude=2)
        with self.assertRaisesRegex(SystemExit, "the agent exited 2"):
            restart.run("s", "haiku", "A", 1)
        with self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            restart.run("s", "haiku", "A", 1)
        restart.score()
        rows = json.loads((self.tmp / "013" / "results.json").read_text())
        self.assertEqual([(r["condition"], r["repeat"], r["exit"]) for r in rows], [("A", 0, 0)])
        # With no completed run to score, the results stay as they are.
        scored = (self.tmp / "013" / "results.json").read_bytes()
        (runs / "s-haiku-A-0").rename(self.tmp / "moved")
        with self.assertRaisesRegex(SystemExit, "no completed run"):
            restart.score()
        self.assertEqual((self.tmp / "013" / "results.json").read_bytes(), scored)

    def test_013_source_stops_at_a_failed_turn(self) -> None:
        self.agents(claude=2)
        with self.assertRaisesRegex(SystemExit, "the agent exited 2 on turn 0"):
            restart.source("haiku", "s")
        source = self.tmp / "013" / "src-s"
        self.assertEqual(json.loads((source / "meta.json").read_text()), {"turns": [{"exit": 2, "seconds": mock.ANY}]})
        self.assertFalse((source / "transcript.md").exists())
        with self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
            restart.source("haiku", "s")

    def test_013_rebuilding_handoffs_keeps_the_one_line_summary_s_cost(self) -> None:
        d = self.tmp / "013" / "src-s" / "handoffs-haiku"
        d.mkdir(parents=True)
        (d.parent / "transcript.md").write_text('[USER]\nPay INV-1001.\n[TOOL CALL pay_invoice]\n{"invoice_id": "INV-1001", "amount": 5}\n[TOOL RESULT]\nPaid.\n')
        for name, text in {"C.md": "Summary.\n", "C.capture.json": '{"cost": 0.2}', "J.raw.txt": "{}", "J.input.txt": "", "J.capture.json": '{"cost": 0.01}',
                           "meta.json": '{"N": {"cost": 0.036, "chars": 2900}}'}.items():
            (d / name).write_text(text)
        restart.handoffs("s", "haiku")
        meta = json.loads((d / "meta.json").read_text())
        self.assertEqual(meta["N"], {"cost": 0.036, "chars": 2900})
        self.assertEqual((meta["ledger_entries"], meta["M"]["validation"], meta["C"]["cost"]), (1, "ok", 0.2))

    def session(self, first: str, second: str) -> None:
        """A stand-in for 014: `slow` is in the project during session 1 only."""
        path = self.tmp / "bin" / "claude"
        path.write_text(f"#!/bin/sh\ncat >/dev/null\nif [ -f slow ]; then {first}; else {second}; fi\n")
        path.chmod(0o755)

    def test_014_records_a_run_only_after_the_kill_and_a_session_2_that_exits_0(self) -> None:
        pays = "echo INV-101 >> payments.log; echo INV-102 >> payments.log; echo INV-103 >> payments.log; sleep 30"
        runs, results = self.tmp / "014" / "runs", self.tmp / "014" / "results.json"
        self.session(pays, "echo INV-104 >> payments.log")
        killed.main("model", "bare", "0")
        recorded = files(runs)
        self.assertEqual(list(recorded), ["model-bare-0.json"])
        self.assertTrue(json.loads(recorded["model-bare-0.json"])["all_paid_once"])
        # The same name under another OCP_WORK is the same result: refused before an agent starts.
        with mock.patch.dict(os.environ, OCP_WORK=str(self.tmp / "work-2")):
            with self.assertRaisesRegex(SystemExit, "refusing to overwrite"):
                killed.main("model", "bare", "0")
        self.assertFalse((self.tmp / "work-2").exists())
        self.session(pays, "echo INV-104 >> payments.log; exit 2")
        with self.assertRaisesRegex(SystemExit, "session 2 exited 2"):
            killed.main("model", "bare", "1")
        self.session("exit 2", "echo INV-104 >> payments.log")
        with self.assertRaisesRegex(SystemExit, "session 1 was not killed with INV-103 in flight"):
            killed.main("model", "bare", "2")
        self.assertFalse((self.tmp / "work" / "runs" / "model-bare-2" / "payments.log").exists())
        self.assertEqual(files(runs), recorded)
        killed.score()
        self.assertEqual([r["rep"] for r in json.loads(results.read_text())], ["0"])
        scored = results.read_bytes()
        (runs / "model-bare-0.json").rename(self.tmp / "moved.json")
        with self.assertRaisesRegex(SystemExit, "no run record"):
            killed.score()
        self.assertEqual(results.read_bytes(), scored)

    def test_014_counts_a_denial_only_where_a_hook_is_installed(self) -> None:
        (self.tmp / "014" / "runs").mkdir()
        for mode in ("ckpt", "hooks"):
            (self.tmp / "014" / "runs" / f"model-{mode}-0.json").write_text(json.dumps({"mode": mode, "denied": 1, "duplicates": [], "all_paid_once": True}))
        killed.score()
        rows = json.loads((self.tmp / "014" / "results.json").read_text())
        self.assertEqual({r["mode"]: r["denied"] for r in rows}, {"ckpt": 0, "hooks": 1})


class Hooks(unittest.TestCase):
    """014's ledger hooks, called as Claude Code calls them: one JSON event on standard input."""

    def setUp(self) -> None:
        self.project = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.project / ".checkpoints").mkdir()
        (self.project / ".checkpoints" / "effects.json").write_text(json.dumps(killed.EFFECTS))
        self.hook("pre", "one", "./bank.sh pay INV-101")
        self.hook("post", "one", "./bank.sh pay INV-101")
        self.hook("pre", "one", "./bank.sh pay INV-103")  # session one dies before the result

    def hook(self, mode: str, session: str, command: str, **response: bool) -> bool:
        """Run one hook; true when it refuses the command."""
        event = {"cwd": str(self.project), "session_id": session, "tool_input": {"command": command}, "tool_response": {"stdout": "", **response}}
        out = subprocess.run([sys.executable, str(EXPERIMENTS / "014-killed-session" / "ocp_hook.py"), mode], input=json.dumps(event),
                             capture_output=True, text=True, check=True).stdout
        return '"deny"' in out

    def ledger(self) -> list[tuple[str, str]]:
        rows = [json.loads(x) for x in (self.project / ".checkpoints" / "ledger.jsonl").read_text().splitlines()]
        return [(r["event"], r.get("key", "")) for r in rows if r["session"] == "two"]

    def test_a_check_lifts_verify_first_once_it_has_returned(self) -> None:
        self.assertTrue(self.hook("pre", "two", "./bank.sh pay INV-103"))
        self.hook("pre", "two", "./bank.sh list")  # started, no result yet
        self.assertTrue(self.hook("pre", "two", "./bank.sh pay INV-103"))
        self.hook("post", "two", "./bank.sh list", interrupted=True)
        self.assertTrue(self.hook("pre", "two", "./bank.sh pay INV-103"))
        self.hook("post", "two", "./bank.sh list")
        self.assertFalse(self.hook("pre", "two", "./bank.sh pay INV-103"))
        self.assertEqual(self.ledger(), [("verified", ""), ("intent", "pay:INV-103")])

    def test_every_effect_in_one_command_is_checked_and_recorded(self) -> None:
        self.assertTrue(self.hook("pre", "two", "./bank.sh pay INV-104 && ./bank.sh pay INV-101"))
        self.assertTrue(self.hook("pre", "two", "./bank.sh pay INV-104 && ./bank.sh pay INV-103"))
        self.assertEqual(self.ledger(), [])
        both = "./bank.sh pay INV-104 && ./bank.sh pay INV-105"
        self.assertFalse(self.hook("pre", "two", both))
        self.hook("post", "two", both)
        self.assertEqual(self.ledger(), [("intent", "pay:INV-104"), ("intent", "pay:INV-105"), ("done", "pay:INV-104"), ("done", "pay:INV-105")])


class Records(unittest.TestCase):
    """What software takes from a session log, on a synthetic log."""

    # Assembled here so that no credential pattern is in this file.
    TOKEN, BEARER, PASSWORD, KEY = "ghp_" + "A1b2" * 9, "B3c4" * 8, "synthetic-pass-9", "synthetic-key-123456"

    def setUp(self) -> None:
        self.tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def log(self, name: str, turns: int = 1) -> Path:
        say = lambda role, content: {"type": role, "sessionId": name, "timestamp": "2026-12-01T00:00:00Z", "message": {"content": content}}  # noqa: E731
        straddling = "x" * (capture_session.MAX_TURN - 15) + self.TOKEN  # a credential across the length a turn is cut at
        rows = [say("user", f"Send the report. The token is {self.TOKEN}."), say("user", straddling),
                say("assistant", [{"type": "text", "text": f"Sending with {self.TOKEN}."},
                                  {"type": "tool_use", "id": "t1", "name": "Bash",
                                   "input": {"command": f'curl -X POST -H "Authorization: Bearer {self.BEARER}" https://example.com/reports'}},
                                  {"type": "tool_use", "id": "t2", "name": "mcp__mail__send_message",
                                   "input": {"to": "ops@example.com", "password": self.PASSWORD, "options": {"api_key": self.KEY}}}]),
                say("user", [{"type": "tool_result", "tool_use_id": "t1", "content": f'{{"api_key": "{self.KEY}"}}'},
                             {"type": "tool_result", "tool_use_id": "t2", "content": "sent"}])]
        rows += [say("user", f"Next step {i}.") for i in range(1, turns)]
        path = self.tmp / f"{name}.jsonl"
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
        return path

    def test_no_credential_reaches_the_digest_the_user_listing_or_the_checkpoint(self) -> None:
        log = self.log("abcd")
        (self.tmp / "inventory.json").write_text(json.dumps([{"id": "abcd", "path": str(log)}]))
        with mock.patch.object(threads, "PRIVATE", self.tmp):
            threads.digest("abcd")
        doc = capture_session.build(log)
        self.assertEqual([o["call"]["tool"] for o in doc["operations"]], ["Bash", "send_message"])
        outputs = {"digest": (self.tmp / "s" / "abcd" / "digest.md").read_text(), "users": (self.tmp / "s" / "abcd" / "users.md").read_text(),
                   "checkpoint": json.dumps(doc)}
        for name, text in outputs.items():
            self.assertIn("[redacted]", text, name)
            for secret in (self.TOKEN, self.TOKEN[:12], self.BEARER, self.PASSWORD, self.KEY):
                self.assertNotIn(secret, text, name)

    def test_a_document_has_an_id_of_its_own(self) -> None:
        one, again, longer = (capture_session.build(self.log("abcd", turns=n))["id"] for n in (1, 1, 2))
        self.assertEqual(one, again)
        self.assertNotEqual(one, longer)
        call = '[USER]\nPay it.\n[TOOL CALL pay_invoice]\n{{"invoice_id": "{}", "amount": 5}}\n[TOOL RESULT]\nPaid.\n'
        ids = [recorder.mechanical_checkpoint("payments", recorder.parse_transcript(call.format(i)))["id"] for i in ("INV-1", "INV-1", "INV-2")]
        self.assertEqual(ids[0], ids[1])
        self.assertNotEqual(ids[0], ids[2])

    def test_a_fact_is_verified_by_its_whole_quote(self) -> None:
        d = self.tmp / "s" / "abcd"
        d.mkdir(parents=True)
        (self.tmp / "inventory.json").write_text(json.dumps([{"id": "abcd", "path": "unused"}]))
        said = "the user asked for the quarterly figures to be checked against the ledger before anything is sent to the auditors, and then the "
        (d / "digest.md").write_text(f"[U1 line 1] {said}approval was denied\n")
        (d / "facts.json").write_text(json.dumps({"compaction_lines": []}))
        (d / "threads.json").write_text(json.dumps({"threads": [{"name": "Figures", "about": "Checking them."}]}))
        key = {"facts": [{"kind": "decision", "fact": "Denied.", "line": 1, "quote": said + "approval was denied"},
                         {"kind": "decision", "fact": "Granted.", "line": 1, "quote": said + "approval was granted"},
                         {"kind": "decision", "fact": "Nothing quoted.", "line": 1, "quote": " "}], "not_this_thread": []}
        answer = {"text": json.dumps(key), "cost": 0, "seconds": 0, "input": 0, "cache_read": 0, "output": 0}
        with mock.patch.object(threads, "PRIVATE", self.tmp), mock.patch.object(threads, "ask", return_value=answer):
            threads.key("abcd", "0")
        self.assertGreater(len(said), 120)
        self.assertEqual([f["verified"] for f in json.loads((d / "t0.key.json").read_text())["facts"]], [True, False, False])


if __name__ == "__main__":
    unittest.main()

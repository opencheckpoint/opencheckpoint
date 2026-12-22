# SPDX-License-Identifier: Apache-2.0
"""Offline tests of the run-directory rule: a runner writes only into a directory it creates.

  python3 experiments/test_runners.py

Covers experiment 003's pipeline (004 to 007 run through it) and 008's pair runner, in temporary
directories, with stand-in `claude` and `codex` executables first on PATH. 001 and 002 are not
covered: they need APFS `cp -c` and a private or cloned checkout.
"""

import contextlib
import io
import json
import os
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

EXPERIMENTS = Path(__file__).resolve().parent
sys.path[:0] = [str(EXPERIMENTS / "003-business-scenarios"), str(EXPERIMENTS / "008-forking")]
import pipeline  # noqa: E402
import run_pairs  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()

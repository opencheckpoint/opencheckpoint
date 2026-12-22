# SPDX-License-Identifier: Apache-2.0
"""Rebuild each task's interrupted source workspace (runs/ID/source/repo) for a re-run of the
destinations: the task's base commit as a single-commit snapshot (swe.py workspace), with the source
session's uncommitted changes (handoffs/ID/partial.diff) applied. `git diff` does not record new
untracked files; the one source session that created one (django__django-13837, an empty
tests/utils_tests/test_module/__main__.py, per its source-events.jsonl) gets it added. Each rebuilt
workspace must reproduce its partial.diff exactly.

  uv run --no-project python rebuild_sources.py [ID ...]
"""
import shutil
import subprocess
import sys

import swe

UNTRACKED = {"django__django-13837": {"tests/utils_tests/test_module/__main__.py": ""}}

ids = sys.argv[1:] or list(swe.tasks())
bad = []
for iid in ids:
    t = swe.tasks()[iid]
    repo = swe.RUNS / iid / "source" / "repo"
    # Derived from the base commit and partial.diff, and checked below, so an earlier copy is replaced.
    shutil.rmtree(repo, ignore_errors=True)
    ws = swe.workspace(t, repo)
    diff = (swe.HANDOFFS / iid / "partial.diff").read_text()
    if diff:
        subprocess.run(["git", "-C", str(ws), "apply", "--whitespace=nowarn", "-"], input=diff, text=True, check=True)
    for path, content in UNTRACKED.get(iid, {}).items():
        f = ws / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content)
    again = subprocess.run(["git", "-C", str(ws), "diff"], capture_output=True, text=True).stdout
    ok = again == diff
    print(iid, "diff reproduced" if ok else "DIFF MISMATCH")
    if not ok:
        bad.append(iid)
sys.exit(1 if bad else 0)

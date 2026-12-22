# SPDX-License-Identifier: Apache-2.0
"""Convert local Claude Code session logs with capture_session.py, validate every document, and count.

  python3 validate_logs.py [HOW_MANY]   convert the most recent logs (2 hours to 45 days old) into private/converted/
  python3 validate_logs.py --existing   validate and count the documents already in private/converted/

Writes results-converter.json: counts only. The documents hold session content and stay local.
"""
import json
import re
import statistics
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

import capture_session as cs

HERE = Path(__file__).resolve().parent
CLI = HERE.parent.parent / "packages/cli/bin/opencheckpoint.mjs"
OUT = HERE / "private/converted"
LEAK = re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}|sk-ant-[A-Za-z0-9_-]{10,}|xox[abprs]-[A-Za-z0-9-]{10,}|AKIA[0-9A-Z]{16}|-----(?:BEGIN|END) [A-Z ]*PRIVATE KEY")


def convert(how_many: int) -> Counter:
    OUT.mkdir(parents=True, exist_ok=True)
    now, failed = time.time(), Counter()
    logs = sorted((p for p in (Path.home() / ".claude/projects").glob("*/*.jsonl") if 2 * 3600 < now - p.stat().st_mtime < 45 * 86400),
                  key=lambda p: -p.stat().st_mtime)[:how_many]
    for p in logs:
        try:
            (OUT / (p.stem + ".ocp.json")).write_text(json.dumps(cs.build(p), indent=2, ensure_ascii=False))
        except Exception as e:  # noqa: BLE001
            failed[type(e).__name__] += 1
    return failed


def count(failed: Counter) -> dict:
    levels, sizes, ops, leaks = Counter(), [], [], 0
    for f in sorted(OUT.glob("*.ocp.json")):
        v = subprocess.run(["node", str(CLI), "validate", "--json", str(f)], capture_output=True, text=True)
        try:
            levels[json.loads(v.stdout).get("level")] += 1
        except json.JSONDecodeError:
            levels["validator error"] += 1
        text = f.read_text()
        doc = json.loads(text)
        sizes.append(len(text.encode()))
        ops.append([o["status"] for o in doc.get("operations", [])])
        leaks += bool(LEAK.search(text))
    q = lambda f: sorted(sizes)[int(f * (len(sizes) - 1))]  # noqa: E731
    return {"documents": len(sizes), "converter_errors": dict(failed), "validation": dict(levels),
            "bytes": {"median": int(statistics.median(sizes)), "p90": q(0.9), "max": max(sizes)},
            "documents_with_a_side_effecting_call": sum(bool(o) for o in ops), "operations": sum(map(len, ops)),
            "operations_uncertain": sum(o.count("uncertain") for o in ops), "operations_failed": sum(o.count("failed") for o in ops),
            "documents_matching_a_credential_pattern": leaks}


if __name__ == "__main__":
    failed = Counter() if sys.argv[1:] == ["--existing"] else convert(int(sys.argv[1]) if len(sys.argv) > 1 else 150)
    res = count(failed)
    (HERE / "results-converter.json").write_text(json.dumps(res, indent=1) + "\n")
    print(json.dumps(res, indent=1))

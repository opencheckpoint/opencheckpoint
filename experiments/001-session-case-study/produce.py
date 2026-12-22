# SPDX-License-Identifier: Apache-2.0
"""Experiment 001 producer step: write the prose summary and the checkpoint from the private transcript.

  experiments/isolated.sh python experiments/001-session-case-study/produce.py [--dry-run] [--force]

Claude Opus 5.5 (`claude-opus-5-5`) through `claude -p` with no tools, one fresh call per handoff.
The prompts are prompts/producer-summary.md and prompts/producer-checkpoint.md; each is sent on stdin
ahead of the rendered transcript private/transcript.md, with Claude Code's default system prompt.
The checkpoint call also receives this repository's v0.1 specification and JSON Schema after the
transcript, in experiment 003's layout ("=== SPECIFICATION ===", "=== JSON SCHEMA ===").

Writes to private/ (gitignored):

  summary.md, checkpoint.json, checkpoint.min.json
  gen-summary.json, gen-checkpoint.json   raw `claude -p` results
  produce.json                            capture cost and validation

The checkpoint is validated with packages/cli (`opencheckpoint validate --json`); the script exits 1
if it is invalid. There is no repair round. --dry-run prints the commands and input sizes and calls
no model.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIVATE = HERE / "private"
REPO = HERE.parents[1]
MODEL = "claude-opus-5-5"
CLI = REPO / "packages/cli/bin/opencheckpoint.mjs"
OUTPUTS = ["summary.md", "checkpoint.json", "checkpoint.min.json", "gen-summary.json", "gen-checkpoint.json",
           "produce.json"]


COMMAND = ["claude", "-p", "--model", MODEL, "--tools", "", "--strict-mcp-config", "--no-session-persistence",
           "--output-format", "json"]


def inputs() -> dict:
    transcript = (PRIVATE / "transcript.md").read_text()
    spec = (REPO / "spec/versions/v0.1.md").read_text()
    schema = (REPO / "spec/schema/v0.1/checkpoint.schema.json").read_text()
    out = {}
    for kind in ("summary", "checkpoint"):
        prompt = (HERE / "prompts" / f"producer-{kind}.md").read_text()
        body = transcript if kind == "summary" else f"{transcript}\n\n=== SPECIFICATION ===\n\n{spec}\n\n=== JSON SCHEMA ===\n\n{schema}"
        body = f"{prompt}\n{body}"
        out[kind] = {"prompt": prompt, "stdin": body, "cmd": COMMAND,
                     "sizes": {"prompt": len(prompt), "transcript": len(transcript),
                               **({"specification": len(spec), "schema": len(schema)} if kind == "checkpoint" else {}),
                               "stdin": len(body), "stdin_bytes": len(body.encode())}}
    return out


def shown(cmd: list[str]) -> str:
    return " ".join(repr(a) if not a or " " in a else a for a in cmd)


def produce(job: dict) -> dict:
    p = subprocess.run(job["cmd"], input=job["stdin"], capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"claude -p failed ({p.returncode}): {p.stderr.strip()[:500]}")
    return json.loads(p.stdout)


def capture(r: dict) -> dict:
    u = r["usage"]
    return {"input": u["input_tokens"] + u["cache_creation_input_tokens"] + u["cache_read_input_tokens"],
            "output": u["output_tokens"], "cost": r["total_cost_usd"], "seconds": r["duration_ms"] / 1000}


def strip_fences(text: str) -> str:
    return text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--dry-run", action="store_true", help="print the commands and input sizes; call no model")
    ap.add_argument("--force", action="store_true", help="overwrite earlier outputs")
    a = ap.parse_args()
    jobs = inputs()
    existing = [n for n in OUTPUTS if (PRIVATE / n).exists()]
    if a.dry_run:
        for kind, job in jobs.items():
            print(f"\n{kind}: {shown(job['cmd'])} < stdin")
            print("  sizes (chars): " + ", ".join(f"{k} {v:,}" for k, v in job["sizes"].items()))
        print(f"\nwould write private/{', '.join(OUTPUTS)}")
        if existing and not a.force:
            print(f"(a real run would refuse: {', '.join(existing)} exist; pass --force)")
        return
    if existing and not a.force:
        sys.exit(f"refusing to overwrite private/{', '.join(existing)}; pass --force")

    s = produce(jobs["summary"])
    (PRIVATE / "gen-summary.json").write_text(json.dumps(s, indent=2))
    (PRIVATE / "summary.md").write_text(s["result"].strip() + "\n")
    c = produce(jobs["checkpoint"])
    (PRIVATE / "gen-checkpoint.json").write_text(json.dumps(c, indent=2))
    path = PRIVATE / "checkpoint.json"
    text = strip_fences(c["result"])
    try:
        doc = json.loads(text)
    except json.JSONDecodeError as e:
        path.write_text(text + "\n")
        validation = {"level": "parse", "errors": [str(e)], "warnings": []}
    else:
        path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
        (PRIVATE / "checkpoint.min.json").write_text(json.dumps(doc, separators=(",", ":"), ensure_ascii=False))
        v = subprocess.run(["node", str(CLI), "validate", "--json", str(path)], capture_output=True, text=True)
        validation = json.loads(v.stdout)
    meta = {"model": MODEL,
            "capture": {"summary": capture(s), "checkpoint": capture(c)}, "validation": validation}
    (PRIVATE / "produce.json").write_text(json.dumps(meta, indent=2))
    print(json.dumps(meta, indent=2))
    sys.exit(0 if validation["level"] == "ok" else 1)


if __name__ == "__main__":
    main()

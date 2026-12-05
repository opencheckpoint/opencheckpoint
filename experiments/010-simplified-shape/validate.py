"""Well-formedness of a document in the simplified 0.1 shape (experiment 009 proposal).

  python validate.py FILE...

There is no published schema for the proposed shape, so this checks (1) the shape itself: allowed
fields, required `summary`, statement kinds; (2) the v0.1 rules the proposal keeps: instructions
only from the user or system, external content never from the user, no blind retry of an uncertain
non-idempotent operation, an approved or rejected approval names a `record`, a completed task has no
open operations; and (3) the repository's own semantic checker (packages/cli/lib/check.mjs,
checkSemantics: ids unique, references resolve and point at the right kind of object, timestamps,
supersession) run on the document as is.
"""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
TOP = {"opencheckpoint", "id", "created_at", "parent", "source", "task", "statements", "resources", "operations",
       "continuation", "derivation", "summary", "extensions"}
REQUIRED = {"opencheckpoint", "id", "created_at", "source", "task", "summary"}
FIELDS = {
    "parent": {"id", "digest"},
    "source": {"producer", "model"},
    "task": {"title", "objective", "status"},
    "statement": {"id", "kind", "text", "origin", "status", "superseded_by", "recorded_at"},
    "resource": {"id", "uri", "locator", "title", "revision"},
    "operation": {"id", "kind", "description", "status", "effect", "resume", "call", "target", "record", "expires_at"},
    "continuation": {"stop_conditions", "preconditions"},
    "stop_condition": {"id", "description", "applies_to", "until", "refs"},
    "precondition": {"id", "description", "on_failure", "refs"},
    "derivation": {"method", "inputs", "omissions"},
}
OPEN_OPS = {"planned", "awaiting", "uncertain"}


def shape_errors(d: dict) -> list[str]:
    e = []
    e += [f"unknown top-level field {k}" for k in d.keys() - TOP]
    e += [f"missing {k}" for k in REQUIRED - d.keys()]
    if not isinstance(d.get("summary"), str) or not d.get("summary", "").strip():
        e.append("summary must be non-empty Markdown")
    for name in ("parent", "source", "task", "derivation", "continuation"):
        if name in d:
            e += [f"{name}: unknown field {k}" for k in d[name].keys() - FIELDS[name]]
    for k in ("objective", "status"):
        if k not in d.get("task", {}):
            e.append(f"task.{k} missing")
    for s in d.get("statements", []):
        e += [f"statement {s['id']}: unknown field {k}" for k in s.keys() - FIELDS["statement"]]
        if s["kind"] not in ("instruction", "external"):
            e.append(f"statement {s['id']}: kind {s['kind']} is not instruction or external")
        o = s["origin"]["type"]
        if s["kind"] == "instruction" and o not in ("user", "system"):
            e.append(f"statement {s['id']}: instruction from {o} (only user or system)")
        if s["kind"] == "external" and o == "user":
            e.append(f"statement {s['id']}: external content attributed to the user")
    for r in d.get("resources", []):
        e += [f"resource {r['id']}: unknown field {k}" for k in r.keys() - FIELDS["resource"]]
        if "uri" not in r and "locator" not in r:
            e.append(f"resource {r['id']}: needs uri or locator")
    for o in d.get("operations", []):
        e += [f"operation {o['id']}: unknown field {k}" for k in o.keys() - FIELDS["operation"]]
        if o["status"] == "uncertain" and o.get("effect", "unknown") in ("non_idempotent", "unknown") and o.get("resume") == "retry":
            e.append(f"operation {o['id']}: blind retry of an uncertain non-idempotent operation")
        if o["kind"] == "approval" and o["status"] in ("approved", "rejected") and not o.get("record"):
            e.append(f"operation {o['id']}: {o['status']} approval names no record")
        if d["task"].get("status") == "completed" and o["status"] in OPEN_OPS:
            e.append(f"operation {o['id']}: open while the task is completed")
    c = d.get("continuation", {})
    for s in c.get("stop_conditions", []):
        e += [f"stop {s['id']}: unknown field {k}" for k in s.keys() - FIELDS["stop_condition"]]
    for s in c.get("preconditions", []):
        e += [f"precondition {s['id']}: unknown field {k}" for k in s.keys() - FIELDS["precondition"]]
    return e


def repo_semantics(path: Path) -> dict:
    p = subprocess.run(["node", "-e", f"""import("{REPO}/tools/conformance.mjs").then(m => {{
        const d = JSON.parse(require("fs").readFileSync("{path.resolve()}", "utf8"));
        console.log(JSON.stringify(m.checkSemantics(d))); }})"""], capture_output=True, text=True, check=True)
    return json.loads(p.stdout)


def validate(path: Path) -> dict:
    d = json.loads(path.read_text())
    sem = repo_semantics(path)
    shape = shape_errors(d)
    return {"well_formed": not shape and not sem["errors"], "shape_errors": shape,
            "semantic_errors": sem["errors"], "semantic_warnings": sem["warnings"]}


if __name__ == "__main__":
    report = {a: validate(Path(a)) for a in sys.argv[1:]}
    print(json.dumps(report, indent=2))

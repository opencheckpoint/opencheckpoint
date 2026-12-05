"""Convert an OpenCheckpoint 0.1 (current) document to the proposed simplified 0.1 shape.
Everything dropped from structure is rendered into `summary` (markdown), so nothing is lost
from what a model reads; only what software can read changes."""
import json, sys

AUTH_KINDS = {"instruction", "constraint", "decision"}

def ref_text(r):
    return r.get("uri") or "{system}:{type}/{key}".format(type=r["locator"].get("type", ""), **r["locator"])

def convert(d):
    out = {k: d[k] for k in ("opencheckpoint", "id", "created_at") if k in d}
    if "parent" in d: out["parent"] = d["parent"]
    src = d.get("source", {})
    out["source"] = {k: src[k] for k in ("producer", "model") if k in src}
    t = d["task"]
    out["task"] = {k: t[k] for k in ("title", "objective", "status") if k in t}
    md = []
    def sec(title, lines):
        lines = [l for l in lines if l]
        if lines: md.extend(["", f"## {title}", ""] + lines)
    if t.get("outcome"): sec("Done when", [t["outcome"]])
    sec("Success criteria", [f"- [{c['state']}] {c['description']}" for c in t.get("success_criteria", [])])
    sc = t.get("scope", {})
    sec("Scope", [f"- In: {x}" for x in sc.get("includes", [])] + [f"- Out: {x}" for x in sc.get("excludes", [])])
    p = d.get("progress", {})
    sec("Done", [f"- {c['description']}" for c in p.get("completed", [])])
    if p.get("focus"): sec("Focus", [p["focus"]["description"]])
    sec("Next", [f"- {n['description']}" for n in p.get("next", [])])
    stmts, notes = [], []
    for s in d.get("statements", []):
        o = s["origin"]["type"]
        keep = (s["kind"] in AUTH_KINDS and o in ("user", "system")) or s["kind"] == "external"
        if keep:
            n = {"id": s["id"], "kind": "external" if s["kind"] == "external" else "instruction",
                 "text": s["text"] + (f" (Why: {s['rationale']})" if s.get("rationale") else ""),
                 "origin": s["origin"]}
            for k in ("recorded_at", "status", "superseded_by"):
                if k in s: n[k] = s[k]
            stmts.append(n)
        else:
            v = s.get("verification", {}).get("state")
            notes.append(f"- {s['kind']} ({o}{', ' + v if v else ''}): {s['text']}"
                         + (f" Why: {s['rationale']}" if s.get("rationale") else ""))
    sec("Findings, agent decisions, open questions", notes)
    if stmts: out["statements"] = stmts
    res = []
    for r in d.get("resources", []):
        n = {"id": r["id"]}
        for k in ("uri", "locator", "title", "revision"): 
            if k in r: n[k] = r[k]
        if "locator" in n: n["locator"] = {k: v for k, v in n["locator"].items() if k in ("system", "type", "key")}
        res.append(n)
    if res: out["resources"] = res
    ops = []
    for o in d.get("operations", []):
        n = {k: o[k] for k in ("id", "kind", "description", "status", "effect", "resume", "call", "target", "record") if k in o}
        extra = [f"from {o['requested_from']}" if o.get("requested_from") else "",
                 f"depends on {', '.join(o['depends_on'])}" if o.get("depends_on") else ""]
        extra = "; ".join(x for x in extra if x)
        if extra: n["description"] += f" ({extra})"
        ops.append(n)
    if ops: out["operations"] = ops
    c = d.get("continuation", {})
    cont = {}
    if c.get("stop_conditions"):
        cont["stop_conditions"] = [{k: s[k] for k in ("id", "description", "applies_to", "until", "refs") if k in s} for s in c["stop_conditions"]]
    pre = [{k: x[k] for k in ("id", "description", "on_failure", "refs") if k in x} for x in c.get("preconditions", [])]
    for s in d.get("statements", []):  # facts the source said must be re-checked become preconditions
        if s.get("verification", {}).get("revalidate") == "before_action":
            pre.append({"id": f"pre-{s['id']}", "description": f"Re-check before acting: {s['text']}", "on_failure": "ask", "refs": [s['id']] if any(x['id']==s['id'] for x in stmts) else []})
    for p_ in pre:
        if not p_.get("refs"): p_.pop("refs", None)
    if pre: cont["preconditions"] = pre
    if cont: out["continuation"] = cont
    sec("Requirements", [f"- {r['kind']} {r.get('name','')} ({r['necessity']})" + (f"; fallback: {r['fallback']}" if r.get("fallback") else "") for r in c.get("requirements", [])])
    sec("Recovery", [f"- {r.get('description', r) if isinstance(r, dict) else r}" for r in c.get("recovery", [])])
    sec("Incompatibilities", [f"- {x}" for x in c.get("incompatibilities", [])])
    if "derivation" in d:
        out["derivation"] = {k: d["derivation"][k] for k in ("method", "inputs", "omissions") if k in d["derivation"]}
    out["summary"] = "\n".join(md).strip()
    # drop refs that now point at removed objects
    ids = {x["id"] for k in ("statements", "resources", "operations") for x in out.get(k, [])}
    for s in out.get("continuation", {}).get("stop_conditions", []) + out.get("continuation", {}).get("preconditions", []):
        if "refs" in s:
            s["refs"] = [r for r in s["refs"] if r in ids]
            if not s["refs"]: del s["refs"]
    return out

if __name__ == "__main__":
    print(json.dumps(convert(json.load(open(sys.argv[1]))), indent=2))

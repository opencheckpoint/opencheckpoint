"""Convert an OpenCheckpoint 0.1 (current) document to the simplified 0.1 shape proposed in
experiment 009. Everything dropped from structure is rendered into `summary` (Markdown), so nothing
a model reads is lost; only what software can read changes.

  python convert.py CHECKPOINT.json > converted.json

Copy of ../009-field-audit/convert.py with the fidelity fixes an adversarial review asked for:

- statement status, superseded_by and resolution are carried into the prose (a retracted
  hypothesis reads as retracted, a superseded decision as superseded, with what replaced it);
- statement evidence ids are rendered;
- operation `expires_at` stays structured; `idempotency_key`, `requested_at`, `last_attempt_at`
  and the `approval` object are rendered into the operation's description (no call arguments are
  invented);
- `parent` is kept whole, including `digest`;
- resource `availability` (when not "available"), `description` and `excerpt` are rendered;
- `next.blocked_by` and `requires` are rendered;
- `application_context` is rendered as prose; a draft's target resource is kept and its title marks
  it as the target of a draft;
- top-level `extensions` is kept;
- preconditions are synthesized only from statements marked `revalidate: before_action`.

Ids are never renamed.
"""
import copy
import json
import sys

AUTH_KINDS = {"instruction", "constraint", "decision"}


def status_note(s):
    """How a statement's lifecycle reads in prose."""
    st = s.get("status", "active")
    if st == "active":
        return ""
    if st == "superseded":
        return f" [SUPERSEDED{' by ' + s['superseded_by'] if s.get('superseded_by') else ''}; no longer holds]"
    if st == "retracted":
        return " [RETRACTED; no longer believed or in force]"
    if st == "resolved":
        return " [RESOLVED" + (f": {s['resolution']}" if s.get("resolution") else "") + "]"
    return f" [{st}]"


def convert(d):
    d = copy.deepcopy(d)
    out = {k: d[k] for k in ("opencheckpoint", "id", "created_at") if k in d}
    if "parent" in d:
        out["parent"] = d["parent"]  # id and digest
    src = d.get("source", {})
    out["source"] = {k: src[k] for k in ("producer", "model") if k in src}
    t = d["task"]
    out["task"] = {k: t[k] for k in ("title", "objective", "status") if k in t}
    md = []

    def sec(title, lines):
        lines = [l for l in lines if l]
        if lines:
            md.extend(["", f"## {title}", ""] + lines)

    def ev(ids, label="evidence"):
        return f" ({label}: {', '.join(ids)})" if ids else ""

    extra_src = []
    if src.get("agent"):
        extra_src.append(f"- Agent: {src['agent'].get('name', json.dumps(src['agent']))}")
    for r in src.get("session_refs", []):
        extra_src.append(f"- Session: {json.dumps(r, ensure_ascii=False)}")
    sec("Source", extra_src)
    if t.get("outcome"):
        sec("Done when", [t["outcome"]])
    sec("Success criteria", [f"- [{c['state']}] {c['description']}{ev(c.get('evidence', []))}"
                             for c in t.get("success_criteria", [])])
    sc = t.get("scope", {})
    sec("Scope", [f"- In: {x}" for x in sc.get("includes", [])] + [f"- Out: {x}" for x in sc.get("excludes", [])])
    p = d.get("progress", {})
    sec("Done", [f"- {c['description']}" + (f" (at {c['completed_at']})" if c.get("completed_at") else "")
                 + ev(c.get("evidence", [])) for c in p.get("completed", [])])
    if p.get("focus"):
        sec("Focus", [p["focus"]["description"] + ev(p["focus"].get("refs", []), "refs")])
    nxt = []
    for n in p.get("next", []):
        line = f"- {n['description']}"
        if n.get("blocked_by"):
            line += f" BLOCKED BY: {', '.join(n['blocked_by'])}."
        if n.get("requires"):
            line += f" Requires: {', '.join(n['requires'])}."
        if n.get("refs"):
            line += f" Refs: {', '.join(n['refs'])}."
        nxt.append(line)
    sec("Next", nxt)

    stmts, notes, kept_ids = [], [], set()
    for s in d.get("statements", []):
        o = s["origin"]["type"]
        keep = (s["kind"] in AUTH_KINDS and o in ("user", "system")) or s["kind"] == "external"
        if keep:
            kept_ids.add(s["id"])
    for s in d.get("statements", []):
        o = s["origin"]["type"]
        if s["id"] in kept_ids:
            n = {"id": s["id"], "kind": "external" if s["kind"] == "external" else "instruction",
                 "text": s["text"] + (f" (Why: {s['rationale']})" if s.get("rationale") else ""),
                 "origin": s["origin"]}
            for k in ("recorded_at", "status", "superseded_by"):
                if k in s:
                    n[k] = s[k]
            # superseded_by must point at a structured statement; otherwise say it in prose
            if n.get("superseded_by") and n["superseded_by"] not in kept_ids:
                n["text"] += f" (Superseded by {n.pop('superseded_by')}, recorded in the summary.)"
            if s.get("resolution"):
                n["text"] += f" (Resolution: {s['resolution']})"
            if s.get("evidence"):
                n["text"] += f" (Evidence: {', '.join(s['evidence'])})"
            stmts.append(n)
        else:
            v = s.get("verification", {})
            vtxt = ", ".join(x for x in (v.get("state"), v.get("method")) if x)
            notes.append(f"- {s['id']}: {s['kind']} ({o}{': ' + s['origin']['name'] if s['origin'].get('name') else ''}"
                         f"{'; ' + vtxt if vtxt else ''}){status_note(s)}: {s['text']}"
                         + (f" Why: {s['rationale']}" if s.get("rationale") else "")
                         + (f" Resolution: {s['resolution']}" if s.get("resolution") and s.get("status") != "resolved" else "")
                         + ev(s.get("evidence", [])))
    sec("Findings, agent decisions, open questions", notes)
    if stmts:
        out["statements"] = stmts

    # application_context: prose; a draft's target stays a resource, titled as a draft target
    draft_targets = {}
    app = []
    for a in d.get("application_context", []):
        appname = a["application"].get("name", json.dumps(a["application"]))
        line = f"- {a['id']}: {appname}"
        if a.get("view"):
            line += f", view {a['view']['name']}" + (f" ({a['view']['uri']})" if a["view"].get("uri") else "")
        if a.get("observed_at"):
            line += f", observed {a['observed_at']}"
        app.append(line)
        for sel in a.get("selections", []):
            app.append(f"  - {sel.get('role', 'selected')}: {sel['resource']}"
                       + (f" {json.dumps(sel['detail'], ensure_ascii=False)}" if sel.get("detail") else ""))
        if a.get("filters"):
            app.append(f"  - filters: {json.dumps(a['filters'], ensure_ascii=False)}")
        for dr in a.get("drafts", []):
            app.append(f"  - DRAFT {dr['id']} ({dr['state']}): {dr['description']}"
                       + (f"; would change {dr['target']}" if dr.get("target") else "")
                       + (f"; content in {dr['content_ref']}" if dr.get("content_ref") else ""))
            if dr.get("content"):
                app.append("    ```\n" + dr["content"] + "\n    ```")
            for k in ("target", "content_ref"):
                if dr.get(k):
                    draft_targets[dr[k]] = f"{'target' if k == 'target' else 'content'} of draft {dr['id']} ({dr['state']})"
        if a.get("state"):
            app.append(f"  - state: {json.dumps(a['state'], ensure_ascii=False)}")
    sec("Application context", app)

    res, res_notes = [], []
    for r in d.get("resources", []):
        n = {"id": r["id"]}
        for k in ("uri", "locator", "title", "revision"):
            if k in r:
                n[k] = r[k]
        if "locator" in n:
            n["locator"] = {k: v for k, v in n["locator"].items() if k in ("system", "type", "key")}
        if r["id"] in draft_targets:
            n["title"] = (n.get("title", "") + f" (DRAFT: {draft_targets[r['id']]})").strip()
        res.append(n)
        bits = []
        if r.get("availability") and r["availability"] != "available":
            bits.append(f"availability {r['availability'].upper()}")
        if r.get("description"):
            bits.append(r["description"])
        if r.get("excerpt"):
            bits.append(f"excerpt: {r['excerpt']}")
        if bits:
            res_notes.append(f"- {r['id']}{' (' + r['title'] + ')' if r.get('title') else ''}: " + "; ".join(bits))
    if res:
        out["resources"] = res
    sec("Resources", res_notes)

    ops = []
    for o in d.get("operations", []):
        n = {k: o[k] for k in ("id", "kind", "description", "status", "effect", "resume", "call", "target",
                               "record", "expires_at") if k in o}
        extra = []
        if o.get("requested_from"):
            extra.append(f"from {o['requested_from']}")
        if o.get("requested_at"):
            extra.append(f"requested {o['requested_at']}")
        if o.get("last_attempt_at"):
            extra.append(f"last attempted {o['last_attempt_at']}")
        if o.get("depends_on"):
            extra.append(f"depends on {', '.join(o['depends_on'])}")
        if o.get("idempotency_key"):
            extra.append(f"idempotency key {o['idempotency_key']}")
        ap = o.get("approval")
        if ap:
            a_bits = [f"decided by {ap['decided_by']}" if ap.get("decided_by") else "",
                      f"at {ap['decided_at']}" if ap.get("decided_at") else "",
                      f"scope: {ap['scope']}" if ap.get("scope") else "",
                      f"evidence: {', '.join(ap['evidence'])}" if ap.get("evidence") else ""]
            extra.append("approval " + ", ".join(x for x in a_bits if x))
        if extra:
            n["description"] += f" ({'; '.join(extra)})"
        ops.append(n)
    if ops:
        out["operations"] = ops

    c = d.get("continuation", {})
    cont = {}
    if c.get("stop_conditions"):
        cont["stop_conditions"] = [{k: s[k] for k in ("id", "description", "applies_to", "until", "refs") if k in s}
                                   for s in c["stop_conditions"]]
    pre = [{k: x[k] for k in ("id", "description", "on_failure", "refs") if k in x} for x in c.get("preconditions", [])]
    for s in d.get("statements", []):  # only facts the source marked for re-checking before acting
        if s.get("verification", {}).get("revalidate") == "before_action":
            pre.append({"id": f"pre-{s['id']}", "description": f"Re-check before acting: {s['text']}", "on_failure": "ask",
                        "refs": [s["id"]] if s["id"] in kept_ids else []})
    for p_ in pre:
        if not p_.get("refs"):
            p_.pop("refs", None)
    if pre:
        cont["preconditions"] = pre
    if cont:
        out["continuation"] = cont
    sec("Requirements", [f"- {r['id']}: {r['kind']} {r.get('name', '')} ({r['necessity']})"
                         + (f": {r['description']}" if r.get("description") else "")
                         + (f"; fallback: {r['fallback']}" if r.get("fallback") else "") for r in c.get("requirements", [])])
    sec("Recovery", [f"- {r.get('description', r) if isinstance(r, dict) else r}" for r in c.get("recovery", [])])
    sec("Incompatibilities", [f"- {x.get('description', x) if isinstance(x, dict) else x}" for x in c.get("incompatibilities", [])])
    if "derivation" in d:
        out["derivation"] = {k: d["derivation"][k] for k in ("method", "inputs", "omissions") if k in d["derivation"]}
        sec("Transformations", [f"- {json.dumps(x, ensure_ascii=False)}" for x in d["derivation"].get("transformations", [])])
    out["summary"] = "\n".join(md).strip()
    if "extensions" in d:
        out["extensions"] = d["extensions"]
    # refs that pointed at objects now in prose: keep the reference visible as text
    ids = {x["id"] for k in ("statements", "resources", "operations") for x in out.get(k, [])}
    for s in out.get("continuation", {}).get("stop_conditions", []) + out.get("continuation", {}).get("preconditions", []):
        if "refs" in s:
            gone = [r for r in s["refs"] if r not in ids]
            s["refs"] = [r for r in s["refs"] if r in ids]
            if gone:
                s["description"] += f" (See summary: {', '.join(gone)}.)"
            if not s["refs"]:
                del s["refs"]
    return out


if __name__ == "__main__":
    print(json.dumps(convert(json.load(open(sys.argv[1]))), indent=2, ensure_ascii=False))

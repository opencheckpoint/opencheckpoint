# SPDX-License-Identifier: Apache-2.0
"""Scores for experiment 012. No model is called.

  python3 report.py export   build results.json from private/ (run.py's output and private/threads.json)
  python3 report.py          print the README's tables from results.json

private/threads.json lists the threads scored, as [[SESSION_ID_PREFIX, THREAD_NUMBER], ...]. results.json holds
counts and scores only: no session id, topic, fact, question, or handoff text.
"""
import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIVATE = HERE / "private"
NAMES = ("live_one_line", "live_rules", "log_one_line", "log_rules")
READERS = ("opus", "fable", "sonnet", "haiku")
WRITERS = ("haiku", "sonnet")


def credit(grade: dict, ids) -> float:
    return sum({"yes": 1, "partial": 0.5}.get(grade["facts"].get(str(i), "no"), 0) for i in ids)


def export() -> None:
    threads, sessions = [], {}
    inventory = json.loads((PRIVATE / "inventory.json").read_text())
    for prefix, n in json.loads((PRIVATE / "threads.json").read_text()):
        d = next((PRIVATE / "s").glob(prefix + "*"))
        log = next(r for r in inventory if d.name.startswith(r["id"]))
        days = (date.fromisoformat(log["last"]) - date.fromisoformat(log["first"])).days + 1
        facts = json.loads((d / "facts.json").read_text())
        key = [f for f in json.loads((d / f"t{n}.key.json").read_text())["facts"] if f["verified"]]
        before = [i for i, f in enumerate(key, 1) if f["before_compaction"]]
        after = [i for i, f in enumerate(key, 1) if not f["before_compaction"]]
        audit = json.loads((d / f"t{n}.audit.json").read_text())["claims"]
        row = {"thread": f"T{len(threads) + 1}", "session": sessions.setdefault(d.name, f"S{len(sessions) + 1}"),
               "compactions": len(facts["compaction_lines"]), "context_tokens": facts["final_context"], "user_turns": facts["user_turns"],
               "log_mb": log["mb"], "days": days, "digest_chars": facts["digest_chars"], "facts_before_compaction": len(before), "facts_after": len(after), "handoffs": {}}
        for name in NAMES:
            g = json.loads((d / f"t{n}.{name}.grade.json").read_text())
            m = json.loads((d / f"t{n}.{name}.meta.json").read_text())
            h = {"credit_before_compaction": credit(g, before), "credit_after": credit(g, after),
                 "audit": {v: sum(c["verdict"] == v for c in audit[name]) for v in ("supported", "contradicted", "not_found")},
                 "other_thread_applied": sum(v == "applied" for v in g["others"].values()),
                 "cost": round(m["cost"], 2), "cost_estimated": name.startswith("live"), "input_tokens": m["input"], "chars": m["chars"], "answers": {}}
            if "valid" in m:
                h["valid"] = m["valid"]
            for reader in READERS:
                f = d / f"t{n}.{name}.dest-{reader}.json"
                if f.exists():
                    marks = list(json.loads(f.read_text())["marks"].values())
                    h["answers"][reader] = {v: sum(x == v for x in marks) for v in ("correct", "partial", "abstained", "wrong")}
                    h["answers"][reader]["wrong"] += sum(x not in ("correct", "partial", "abstained", "wrong") for x in marks)
            row["handoffs"][name] = h
        row["cheaper_writers"] = {w: credit(json.loads(f.read_text()), range(1, len(key) + 1))
                                  for w in WRITERS if (f := d / f"t{n}.extract_{w}.grade.json").exists()}
        threads.append(row)
    (HERE / "results.json").write_text(json.dumps({"threads": threads}, indent=1) + "\n")
    print(f"wrote results.json: {len(threads)} threads from {len(sessions)} sessions")


def pct(a: float, b: float) -> str:
    return f"{100 * a / b:.0f}%" if b else "-"


def tables() -> None:
    threads = json.loads((HERE / "results.json").read_text())["threads"]
    print("per thread: share of the key's facts carried, before the last compaction | after it (or no compaction)")
    for t in threads:
        cells = "  ".join(f"{pct(h['credit_before_compaction'], t['facts_before_compaction']):>4}|{pct(h['credit_after'], t['facts_after']):>4}"
                          for h in (t["handoffs"][n] for n in NAMES))
        print(f"  {t['thread']} {t['session']} compactions {t['compactions']}  context {t['context_tokens'] // 1000}K  log {t['log_mb']} MB over {t['days']} days  "
              f"facts {t['facts_before_compaction']}+{t['facts_after']}  {cells}")
    groups = {"compacted, before": lambda t: (t["compactions"] > 0, "credit_before_compaction", "facts_before_compaction"),
              "compacted, after": lambda t: (t["compactions"] > 0, "credit_after", "facts_after"),
              "never compacted": lambda t: (t["compactions"] == 0, "credit_after", "facts_after")}
    print("\ncoverage (" + ", ".join(NAMES) + ")")
    for label, pick in groups.items():
        cells = []
        for name in NAMES:
            got = total = 0
            for t in threads:
                use, c, f = pick(t)
                if use:
                    got += t["handoffs"][name][c]
                    total += t[f]
            cells.append(f"{pct(got, total)} ({got:g}/{total})")
        print(f"  {label:18}", "  ".join(cells))
    print("\naudit of each handoff's ten most consequential claims; other-thread instructions applied; valid checkpoints; cost")
    for name in NAMES:
        hs = [t["handoffs"][name] for t in threads]
        a = {v: sum(h["audit"][v] for h in hs) for v in ("supported", "contradicted", "not_found")}
        valid = [h["valid"] for h in hs if "valid" in h]
        print(f"  {name:14} supported {a['supported']} contradicted {a['contradicted']} not found {a['not_found']}  applied "
              f"{sum(h['other_thread_applied'] for h in hs)}  valid {sum(valid)}/{len(valid)}  cost {min(h['cost'] for h in hs):.2f} to {max(h['cost'] for h in hs):.2f}")
    print("\ncost of writing each handoff, per thread: tokens read, cost (estimated for a live handoff), characters written")
    for t in threads:
        print(f"  {t['thread']}  " + "  ".join(f"{h['input_tokens'] // 1000:>5}K ${h['cost']:.2f} {h['chars']:>6}" for h in (t["handoffs"][n] for n in NAMES)))
    print("\nquestions answered from the handoff: right (correct + half of partial) of asked, wrong")
    for compacted in (True, False):
        print("  sessions that compacted" if compacted else "  sessions that never compacted")
        for reader in READERS:
            cells = []
            for name in NAMES:
                rows = [t["handoffs"][name]["answers"][reader] for t in threads if (t["compactions"] > 0) == compacted]
                right = sum(r["correct"] + 0.5 * r["partial"] for r in rows)
                cells.append(f"{right:g}/{sum(sum(r.values()) for r in rows)}, {sum(r['wrong'] for r in rows)} wrong")
            print(f"    {reader:7}", "  ".join(cells))
    print("\ncheaper writers from the digest (share of the whole key), beside Opus from the digest and the live session")
    for t in threads:
        if t["cheaper_writers"]:
            n = t["facts_before_compaction"] + t["facts_after"]
            whole = lambda name: t["handoffs"][name]["credit_before_compaction"] + t["handoffs"][name]["credit_after"]  # noqa: E731
            print(f"  {t['thread']}  " + "  ".join(f"{w} {pct(c, n)}" for w, c in t["cheaper_writers"].items())
                  + f"  opus {pct(whole('log_one_line'), n)}  live session {pct(whole('live_one_line'), n)}")


if __name__ == "__main__":
    export() if sys.argv[1:] == ["export"] else tables()

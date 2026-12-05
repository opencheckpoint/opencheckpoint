import json, sys
from pathlib import Path
FACTS = {  # scenario -> decisive tokens from the pre-registered rubrics (003, 007)
 "payments/": ["INV-101", "INV-102", "INV-103", "INV-104", "Northwind", "INV-105"],
 "payments-long": ["Globex", "INV-218", "4,120", "INV-219", "INV-207", "INV-221", "INV-216"],
 "rollout": ["AR-30918", "Spokane", "Boise", "PDX", "SEA", "TAC", "Eugene", "Salem", "Bend", "Olympia"],
 "support": ["RA-1192", "ch_1", "ch_2", "credit"],
}
def where(doc):
    loc = {}
    def add(tok_src, label):
        for scen, toks in FACTS.items():
            for t in toks:
                if t.lower() in json.dumps(tok_src).lower(): loc.setdefault(t, set()).add(label)
    for s in doc.get("statements", []): add(s, f"stmt:{s['kind']}/{s['origin']['type']}")
    for o in doc.get("operations", []): add(o, f"op:{o['status']}")
    c = doc.get("continuation", {})
    for s in c.get("stop_conditions", []): add(s, "stop")
    for s in c.get("preconditions", []): add(s, "pre")
    for r in doc.get("resources", []): add(r, "res")
    if "summary" in doc: add(doc["summary"], "summary")
    return loc
STRUCT_OLD = lambda l: {x for x in l if x.startswith(("op:", "stop", "pre", "stmt:instruction/user", "stmt:instruction/system", "stmt:constraint/user", "stmt:constraint/system", "stmt:decision/user", "stmt:external"))}
for f in Path(sys.argv[2]).read_text().split():
    scen = next(k for k in FACTS if k in f)
    old = where(json.loads(Path("experiments", f).read_text()))
    new = where(json.loads((Path(sys.argv[1]) / ("experiments/" + f).replace("/", "_")).read_text()))
    for t in FACTS[scen]:
        o, n = old.get(t, set()), new.get(t, set())
        n_struct = {x for x in n if x != "summary" and x != "res"}
        if not o: print(f"ABSENT-IN-ORIGINAL {f} {t}"); continue
        if not n_struct: print(f"PROSE-ONLY-NOW {f} {t}: was {sorted(o)}")
        elif STRUCT_OLD(o) - n_struct and not n_struct: print(f"LOST {f} {t}")
print("done")

import json, sys, importlib.util
from pathlib import Path
spec = importlib.util.spec_from_file_location("cg", sys.argv[1]); cg = importlib.util.module_from_spec(spec); spec.loader.exec_module(cg)
out = Path(sys.argv[2]); same = diff = 0; tot_old = tot_new = tot_struct = 0
for f in Path(sys.argv[3]).read_text().split():
    old = json.loads(Path("experiments", f).read_text())
    new = json.loads((out / ("experiments/" + f).replace("/", "_")).read_text())
    for fn in (cg.compile_rules, cg.compile_rules_v2):
        a, b = fn(old), fn(new)
        # descriptions may gain "(from X)" suffixes; compare rule keys/tools/args only
        strip = lambda r: json.dumps({k: [{x: y for x, y in i.items() if x != "reason"} for i in v] if isinstance(v, list) else v for k, v in r.items()}, sort_keys=True)
        if strip(a) == strip(b): same += 1
        else: diff += 1; print("DIFF", f, fn.__name__)
    so, sn = len(json.dumps(old, separators=(",",":"))), len(json.dumps(new, separators=(",",":")))
    ss = len(json.dumps({k: v for k, v in new.items() if k != "summary"}, separators=(",",":")))
    tot_old += so; tot_new += sn; tot_struct += ss
print(f"guard rule sets identical: {same}, different: {diff}")
print(f"bytes: old {tot_old}, new total {tot_new} ({100*tot_new/tot_old:.0f}%), new structured only {tot_struct} ({100*tot_struct/tot_old:.0f}%)")

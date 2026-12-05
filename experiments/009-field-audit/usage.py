import json,sys,collections
use=collections.Counter(); size=collections.Counter(); n=0; tot=0
kinds=collections.Counter(); opk=collections.Counter(); opst=collections.Counter(); sub=collections.Counter()
for f in open(sys.argv[1]).read().split():
    d=json.load(open(f))
    n+=1; t=len(json.dumps(d)); tot+=t
    for k,v in d.items(): use[k]+=1; size[k]+=len(json.dumps(v))
    for s in d.get("statements",[]):
        kinds[s["kind"]+"/"+s["origin"]["type"]]+=1
        for k in s: sub["stmt."+k]+=1
    for o in d.get("operations",[]):
        opk[o["kind"]]+=1; opst[o["status"]]+=1
        for k in o: sub["op."+k]+=1
    for k,v in d.get("continuation",{}).items(): sub["cont."+k]+=len(v) if isinstance(v,list) else 1
    for k in d.get("task",{}): sub["task."+k]+=1
    for k in d.get("progress",{}): sub["progress."+k]+=1
    for k in d.get("derivation",{}): sub["deriv."+k]+=1
    for r in d.get("resources",[]):
        for k in r: sub["res."+k]+=1
print("checkpoints",n,"avg bytes",tot//n)
for k in sorted(use,key=lambda k:-size[k]): print(f"{k:22} in {use[k]:2}/{n}  {100*size[k]/tot:5.1f}% of bytes")
print("stmt kind/origin",dict(kinds.most_common())); print("op kinds",dict(opk)); print("op status",dict(opst))
for k,v in sorted(sub.items()): print(f"  {k}: {v}")

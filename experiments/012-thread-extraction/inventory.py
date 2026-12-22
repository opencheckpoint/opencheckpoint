# SPDX-License-Identifier: Apache-2.0
"""Inventory of local Claude Code sessions over 3 MB: size, peak context, user turns, compaction entries, models.
Writes private/inventory.json, which names local paths and stays local. No model is called."""
import json
from pathlib import Path
rows = []
for p in (Path.home() / ".claude/projects").glob("*/*.jsonl"):
    if p.stat().st_size < 3_000_000:
        continue
    lines = peak = users = compacts = tools = 0
    models, first, last = {}, None, None
    with p.open() as f:
        for line in f:
            lines += 1
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue
            if d.get("isSidechain"):
                continue
            ts = d.get("timestamp")
            first, last = first or ts, ts or last
            if d.get("isCompactSummary") or d.get("subtype") == "compact_boundary":
                compacts += 1
            m = d.get("message") or {}
            if d.get("type") == "user" and isinstance(m.get("content"), str) and not d.get("isMeta") and not d.get("isCompactSummary"):
                users += 1
            elif d.get("type") == "user" and isinstance(m.get("content"), list) and any(c.get("type") == "text" for c in m["content"] if isinstance(c, dict)) and not d.get("isMeta"):
                users += 1
            if d.get("type") == "assistant":
                u = m.get("usage") or {}
                peak = max(peak, u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0))
                models[m.get("model", "?")] = models.get(m.get("model", "?"), 0) + 1
                tools += sum(1 for c in m.get("content", []) if isinstance(c, dict) and c.get("type") == "tool_use")
    rows.append({"path": str(p), "project": p.parent.name[-28:], "id": p.stem[:8], "mb": round(p.stat().st_size / 1e6, 1), "lines": lines, "peak": peak,
                 "users": users, "compactions": compacts, "tool_calls": tools, "models": models, "first": (first or "")[:10], "last": (last or "")[:10]})
rows.sort(key=lambda r: -r["peak"])
out = Path(__file__).resolve().parent / "private"
out.mkdir(exist_ok=True)
json.dump(rows, open(out / "inventory.json", "w"), indent=1)
print(len(rows), "sessions over 3 MB")
for r in rows[:25]:
    print(f"{r['id']} {r['project']:28} {r['mb']:>6} MB {r['lines']:>7} lines  peak {r['peak']:>8}  user turns {r['users']:>4}  compactions {r['compactions']:>2}  tools {r['tool_calls']:>5}  {r['first']}..{r['last']}  {max(r['models'], key=r['models'].get) if r['models'] else ''}")

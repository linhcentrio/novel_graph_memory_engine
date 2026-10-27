#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gom summaries/ep_*.json -> chapters_649_end.json (phẳng theo từng chương) + kiểm tra đủ chương."""
import json, glob, os, sys
sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.dirname(os.path.abspath(__file__))
rows, eps = [], []
for p in sorted(glob.glob(os.path.join(BASE, "summaries", "ep_*.json"))):
    d = json.load(open(p, encoding="utf-8"))
    eps.append({"ep_id": d["ep_id"], "chapter_start": d["chapter_start"], "chapter_end": d["chapter_end"],
                "title": d["title"], "overview": d.get("hoi_overview", "")})
    for c in d["chapters"]:
        rows.append({"chapter": c["chapter"], "title": c.get("title", ""), "ep_id": d["ep_id"], "ep_title": d["title"],
                     "summary": c.get("summary", ""), "characters": c.get("key_characters", []), "items": c.get("key_items", [])})
seen = {}
for r in rows: seen[r["chapter"]] = r          # khử trùng lặp nếu có
rows = [seen[k] for k in sorted(seen)]
missing = [n for n in range(649, 3094) if n not in seen]
out = {"episodes": eps, "chapters": rows}
json.dump(out, open(os.path.join(BASE, "chapters_649_end.json"), "w", encoding="utf-8"), ensure_ascii=False)
print(f"hồi={len(eps)} chương={len(rows)} thiếu={len(missing)} {missing[:20]}")

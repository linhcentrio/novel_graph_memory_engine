#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Xuất nguyên văn từng hồi (649+) ra file text để subagent đọc bằng view_file. Không gọi LLM."""
import sqlite3, os, sys
sys.stdout.reconfigure(encoding='utf-8')
ROOT = r"C:\Users\admin\Documents\novel_media_production_engine"
OUT = os.path.join(ROOT, "trach_nhat_web_portal", "ep_text"); os.makedirs(OUT, exist_ok=True)
txt = os.path.join(ROOT, "Trạch Nhật Phi Thăng - Trạch Trư.txt")
g = sqlite3.connect(os.path.join(ROOT, "trach_nhat_master_graph.db")).cursor()
g.execute("SELECT ep_id,start_chapter,end_chapter,title FROM kg_episodes WHERE end_chapter>=649 ORDER BY start_chapter")
eps = g.fetchall()
c = sqlite3.connect(os.path.join(ROOT, "novel_index.db")).cursor()
tot = 0
with open(txt, "rb") as f:
    for ep_id, a, b, title in eps:
        c.execute("SELECT chapter_num,title,start_offset,end_offset FROM chapters WHERE chapter_num BETWEEN ? AND ? ORDER BY chapter_num", (a, b))
        parts = [f"=== HỒI {ep_id}: {title} (Chương {a}-{b}) ===\n"]
        for n, t, s, e in c.fetchall():
            f.seek(s); body = f.read(e - s).decode("utf-8", errors="replace").strip()
            parts.append(f"\n##### CHƯƠNG {n}: {t}\n{body}\n")
        data = "".join(parts)
        open(os.path.join(OUT, f"ep_{ep_id:04d}.txt"), "w", encoding="utf-8").write(data); tot += len(data)
print(f"Đã xuất {len(eps)} hồi (ep {eps[0][0]}..{eps[-1][0]}), tổng {tot:,} ký tự -> {OUT}")

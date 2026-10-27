#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Kiểm tra summaries/ep_XXXX.json: hợp lệ JSON, đủ chương so với ep_text, mỗi chương summary >= 250 ký tự.
Dùng: python validate_summaries.py            -> báo cáo toàn bộ hồi 319..1038
      python validate_summaries.py 319 336   -> chỉ dải ep_id này"""
import json, os, re, sys
sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.dirname(os.path.abspath(__file__))
lo = int(sys.argv[1]) if len(sys.argv) > 2 else 319
hi = int(sys.argv[2]) if len(sys.argv) > 2 else 1038
bad, ok = [], 0
for ep in range(lo, hi + 1):
    tp = os.path.join(BASE, "ep_text", f"ep_{ep:04d}.txt")
    if not os.path.exists(tp): continue
    need = sorted(int(x) for x in re.findall(r"^##### CHƯƠNG (\d+):", open(tp, encoding="utf-8").read(), re.M))
    sp = os.path.join(BASE, "summaries", f"ep_{ep:04d}.json")
    if not os.path.exists(sp): bad.append((ep, "CHƯA CÓ FILE")); continue
    try:
        d = json.load(open(sp, encoding="utf-8"))
        got = [c["chapter"] for c in d["chapters"]]
        miss = [n for n in need if n not in got]
        short = [c["chapter"] for c in d["chapters"] if len(c.get("summary", "")) < 250]
        if miss: bad.append((ep, f"thiếu chương {miss}"))
        elif short: bad.append((ep, f"summary quá ngắn ở chương {short}"))
        elif not d.get("hoi_overview"): bad.append((ep, "thiếu hoi_overview"))
        else: ok += 1
    except Exception as e:
        bad.append((ep, f"JSON lỗi: {e}"))
print(f"OK={ok} LỖI={len(bad)}")
for ep, why in bad[:40]: print(f"  ep {ep}: {why}")

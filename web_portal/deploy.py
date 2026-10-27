#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build + đóng gói + đẩy lên VPS1 + restart server (port 18099). Chạy lại bao nhiêu lần cũng được."""
import subprocess, tarfile, os, sys
sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.dirname(os.path.abspath(__file__)); os.chdir(BASE)
PY = r"C:\Users\admin\miniconda3\python.exe"

print(subprocess.run([PY, "build_chapters.py"], capture_output=True, text=True, encoding="utf-8").stdout.strip())
with tarfile.open("trach_nhat_portal.tar.gz", "w:gz") as t:
    for f in ["server.py", "portal_data.json", "chapters_649_end.json"]:
        t.add(f, arcname=f)
    t.add("static", arcname="static")
print("tar:", os.path.getsize("trach_nhat_portal.tar.gz"), "bytes")
r = subprocess.run(["scp", "trach_nhat_portal.tar.gz", "vps1:/home/ubuntu/"], capture_output=True, text=True)
print("scp rc=", r.returncode, r.stderr.strip()[:200])
remote = ("cd /home/ubuntu/trach_nhat_web_portal && tar -xzf ../trach_nhat_portal.tar.gz && "
          "rm -f journey_649_end.json detailed_chapters_649_end.json && "
          "(fuser -k 18099/tcp 2>/dev/null; sleep 1; nohup python3 server.py --port 18099 > portal.log 2>&1 &) ; sleep 2; "
          "pgrep -af 'server.py --port 18099' | grep -v pgrep")
r = subprocess.run(["ssh", "vps1", remote], capture_output=True, text=True, encoding="utf-8")
print(r.stdout.strip(), r.stderr.strip()[:200])

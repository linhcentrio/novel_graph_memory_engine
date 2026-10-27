#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Trạch Nhật Phi Thăng - Master Portal Backend Server
Pure Python Standard Library - Zero external dependencies.
Optimized for high-speed serving, instant search, and health checks.
"""

import sys
import os
import json
import argparse
from http.server import HTTPServer, SimpleHTTPRequestHandler
import urllib.parse

# Đảm bảo UTF-8 output
sys.stdout.reconfigure(encoding='utf-8')

DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'portal_data.json')
CHAPTERS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'chapters_649_end.json')
STATIC_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')

# Cache portal data in memory
PORTAL_DATA = None
CHAPTERS_BYTES = b'{"episodes":[],"chapters":[]}'
try:
    with open(DATA_PATH, 'r', encoding='utf-8') as f:
        PORTAL_DATA = json.load(f)
    print(f"[Portal Backend] Loaded {len(PORTAL_DATA.get('episodes', []))} episodes, {len(PORTAL_DATA.get('faqs', []))} FAQs.")
except Exception as e:
    print(f"[Portal Backend] Warning: Could not pre-load portal_data.json: {e}")

try:
    with open(CHAPTERS_PATH, 'rb') as f:
        CHAPTERS_BYTES = f.read()
    _c = json.loads(CHAPTERS_BYTES.decode('utf-8'))
    print(f"[Portal Backend] Loaded {len(_c['episodes'])} episodes / {len(_c['chapters'])} chapter summaries (real).")
except Exception as e:
    print(f"[Portal Backend] Warning: chapters_649_end.json: {e}")

class PortalRequestHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=STATIC_DIR, **kwargs)

    def do_GET(self):
        parsed_url = urllib.parse.urlparse(self.path)
        path = parsed_url.path
        query = urllib.parse.parse_qs(parsed_url.query)

        # 1. Health check endpoint
        if path == '/health':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            status_payload = {
                "status": "healthy",
                "service": "Trach Nhat Phi Thang Master Portal",
                "episodes_count": len(PORTAL_DATA.get('episodes', [])) if PORTAL_DATA else 0,
                "faqs_count": len(PORTAL_DATA.get('faqs', [])) if PORTAL_DATA else 0,
                "books_count": len(PORTAL_DATA.get('books', [])) if PORTAL_DATA else 0
            }
            self.wfile.write(json.dumps(status_payload, ensure_ascii=False).encode('utf-8'))
            return

        # 2. API: Lấy toàn bộ dữ liệu Portal
        if path == '/api/portal-data':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Cache-Control', 'public, max-age=3600')
            self.end_headers()
            if PORTAL_DATA:
                self.wfile.write(json.dumps(PORTAL_DATA, ensure_ascii=False).encode('utf-8'))
            else:
                self.wfile.write(b'{"error": "data not loaded"}')
            return

        # 2b. API: tóm tắt thật từng chương 649..3093
        if path == '/api/chapters':
            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Content-Length', str(len(CHAPTERS_BYTES)))
            self.end_headers()
            self.wfile.write(CHAPTERS_BYTES)
            return

        # 3. API: Tìm kiếm tức thì backend (tùy chọn)
        if path == '/api/search':
            keyword = query.get('q', [''])[0].strip().lower()
            results = []
            if PORTAL_DATA and keyword:
                for ep in PORTAL_DATA.get('episodes', []):
                    title = ep.get('title', '').lower()
                    summary = ep.get('summary', '').lower()
                    chars = " ".join(ep.get('characters', [])).lower()
                    if keyword in title or keyword in summary or keyword in chars:
                        results.append(ep)
                        if len(results) >= 50:
                            break

            self.send_response(200)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Access-Control-Allow-Origin', '*')
            self.end_headers()
            self.wfile.write(json.dumps({"keyword": keyword, "count": len(results), "results": results}, ensure_ascii=False).encode('utf-8'))
            return

        # 4. Root path -> serve index.html
        if path == '/':
            self.path = '/index.html'

        return super().do_GET()

def run_server(port=18099):
    server_address = ('0.0.0.0', port)
    httpd = HTTPServer(server_address, PortalRequestHandler)
    print(f"==================================================")
    print(f"  TRẠCH NHẬT PHI THĂNG - MASTER WEB PORTAL        ")
    print(f"  Server listening on: http://0.0.0.0:{port}      ")
    print(f"  Static Root: {STATIC_DIR}                       ")
    print(f"==================================================")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[Portal Backend] Server stopped by user.")
        httpd.server_close()

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description="Trạch Nhật Phi Thăng Master Portal Server")
    parser.add_argument('--port', type=int, default=18099, help="Port to listen (default: 18099)")
    args = parser.parse_args()
    run_server(args.port)

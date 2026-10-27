"""
trach_nhat_mcp_server.py
========================
MCP server (stdio) đưa Graph Memory RAG "Trạch Nhật Phi Thăng" vào CHÍNH AGY (Antigravity).

- KHÔNG gọi LLM, KHÔNG phụ thuộc crewai/proxy. AGY là bộ não; các tool trả về bằng chứng có trích dẫn chương.
- Backend: trach_nhat_memory.NovelMemory (SQLite in-process: FTS5 BM25 + đồ thị thực thể/đồng xuất hiện + hồi/tóm tắt).

Đăng ký trong ~/.gemini/config/mcp_config.json:
  "trach_nhat_memory": {"command": "C:\\Users\\admin\\miniconda3\\python.exe",
                        "args": ["C:\\Users\\admin\\Documents\\novel_media_production_engine\\trach_nhat_mcp_server.py"]}
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Optional

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:  # SDK cũ
    from mcp.server.fastmcp import FastMCP as MCPServer

from trach_nhat_memory import LAST_CHAPTER, get_memory  # noqa: E402

mcp = MCPServer("trach_nhat_memory")


def _j(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1)


@mcp.tool()
def novel_context(question: str, max_chapter: Optional[int] = None, k: int = 10) -> str:
    """CÔNG CỤ CHÍNH. Trả về gói bằng chứng (markdown) để trả lời câu hỏi về truyện Trạch Nhật Phi Thăng:
    thẻ thực thể (xuất hiện đầu/cuối, quan hệ, đồng xuất hiện), quan hệ cặp, tóm tắt, hồi truyện và đoạn văn gốc
    có số chương. max_chapter: giới hạn chống spoil (chỉ dùng tới chương này). Trả lời phải trích dẫn (Ch.N)."""
    return get_memory().context(question, max_chapter=max_chapter, k=k)["markdown"]


@mcp.tool()
def novel_search(query: str, k: int = 8, chapter_from: Optional[int] = None, chapter_to: Optional[int] = None) -> str:
    """Tìm đoạn văn gốc (BM25 đa kế hoạch + RRF, không phân biệt dấu) trong toàn bộ 3.094 chương; có thể giới hạn dải chương."""
    hits = get_memory().search(query, k=k, chapter_from=chapter_from, chapter_to=chapter_to)
    return "\n\n".join(f"[Ch.{h['chapter']} – {h['title']}] (score {h['score']})\n{h['text']}" for h in hits) or "Không tìm thấy."


@mcp.tool()
def novel_entity(name: str, max_chapter: Optional[int] = None) -> str:
    """Thẻ thực thể (nhân vật/địa danh/pháp bảo/thế lực): chương đầu/cuối, số lần nhắc, chương cao điểm,
    thực thể hay đi cùng, quan hệ ngữ nghĩa và trạng thái theo thời gian (nếu đã được AGY làm giàu)."""
    return _j(get_memory().entity(name, max_chapter=max_chapter))


@mcp.tool()
def novel_timeline(name: str, chapter_from: int = 1, chapter_to: int = LAST_CHAPTER) -> str:
    """Dòng thời gian mật độ xuất hiện của một thực thể theo các khoảng chương."""
    return _j(get_memory().timeline(name, chapter_from, chapter_to))


@mcp.tool()
def novel_relation(a: str, b: str) -> str:
    """Quan hệ giữa hai thực thể: số đoạn đồng xuất hiện, chương chung đầu tiên/nổi bật, cạnh ngữ nghĩa, đoạn văn bằng chứng."""
    return _j(get_memory().relation(a, b))


@mcp.tool()
def novel_read_chapter(chapter: int, max_chars: int = 12000) -> str:
    """Đọc nguyên văn một chương (1..3093)."""
    r = get_memory().read_chapter(chapter, max_chars)
    return r.get("error") or f"# {r['title']} ({r['chars']} ký tự{', đã cắt' if r['truncated'] else ''})\n\n{r['text']}"


@mcp.tool()
def novel_episodes(chapter_from: int = 1, chapter_to: int = LAST_CHAPTER) -> str:
    """Danh sách hồi truyện (gộp từ tiêu đề chương) trong một dải chương — dùng để nắm mạch truyện nhanh."""
    eps = get_memory().episodes(chapter_from, chapter_to)
    return "\n".join(f"Ch.{e['chapters']}: {e['title']}" for e in eps) or "Không có hồi trong dải này."


@mcp.tool()
def novel_import_enrichment(path: str) -> str:
    """Nạp bản ghi làm giàu do AGY viết (file .json hoặc thư mục) vào đồ thị: tóm tắt chương/arc/book, sự kiện,
    thực thể+alias, quan hệ ngữ nghĩa, trạng thái theo thời gian. Định dạng: xem skill novel-graph-memory."""
    p = subprocess.run([sys.executable, os.path.join(ROOT, "trach_nhat_kg_builder.py"), "import", path],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=600)
    global_reset()
    return (p.stdout + p.stderr)[-4000:]


@mcp.tool()
def novel_status() -> str:
    """Thống kê các tầng trí nhớ trong DB (đoạn văn, thực thể, cạnh, hồi, tóm tắt, nguồn seed/auto/agy)."""
    p = subprocess.run([sys.executable, os.path.join(ROOT, "trach_nhat_kg_builder.py"), "status"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=ROOT, timeout=120)
    return (p.stdout + p.stderr)[-4000:]


def global_reset() -> None:
    """Sau khi import, nạp lại chỉ mục thực thể."""
    import trach_nhat_memory as tm
    tm._MEM = None


if __name__ == "__main__":
    mcp.run(transport="stdio")

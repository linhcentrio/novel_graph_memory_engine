# 🕸️ NOVEL GRAPH MEMORY ENGINE — AGENT HANDOVER & ARCHITECTURE SPECIFICATION

> **Tài liệu Bàn giao Kỹ thuật Chuyên sâu cho AI Agent / Kỹ sư Hệ thống**  
> **Phiên bản Engine**: 2.5 (Production Ready)  
> **Bộ tiểu thuyết thí điểm**: *Trạch Nhật Phi Thăng* (Trạch Trư) — 3.089 chương, 22MB raw text, 3.57 triệu chữ.  
> **Vị trí Triển khai**: Cục bộ SSD (`C:\Users\admin\Documents\novel_graph_memory_engine\`) & Cloud Sync (`G:\Other computers\LinhAI.dev\AI.dev\`).

---

## 📌 1. TỔNG QUAN KIẾN TRÚC & TRIẾT LÝ CỐT LÕI

Hệ thống giải quyết triệt để vấn đề **"Context Dilution" (Trôi dạt ngữ cảnh)**, **"Hallucination" (Ảo giác bịa đặt tình tiết)** và **"Chi phí / Độ trễ LLM ngoài"** khi xử lý tiểu thuyết trường thiên quy mô hàng triệu chữ.

```mermaid
graph TD
    A["Văn bản gốc (3.089 chương / 22MB)"] --> B["SQLite Full-Text & Vector Kernel (FTS5 + mmap 256MB)"]
    B --> C1["Layer 1: FTS5 Chunks (17.244 đoạn văn)"]
    B --> C2["Layer 2: Knowledge Graph (1.502 nodes, 38.9k edges)"]
    B --> C3["Layer 3: Temporal Snapshots (kg_states & kg_axioms)"]
    C1 & C2 & C3 --> D["Hybrid Retriever (BM25 + Weighted RRF + Entity Linking)"]
    D --> E1["FastMCP Stdio Server (9 Tools cho AGY/Cursor/Claude)"]
    D --> E2["In-Process Python Memory SDK (< 1ms / query)"]
    D --> E3["Web Portal Reader & Timeline Visualization"]
```

### 3 Nguyên Tắc Bất Biến (Architectural Invariants):
1. **"AGY là Bộ Não, Module không gọi LLM ngoài"**:
   - Engine tuyệt đối KHÔNG tự ý gọi API OpenAI / Anthropic / Gemini bên ngoài khi truy vấn. Toàn bộ đồ thị tri thức, vector và FTS được tính toán nội bộ bằng C/Rust và Python in-process. AGY/Claude/Cursor đóng vai trò là LLM reasoning duy nhất.
2. **"Tốc độ Sub-Millisecond (< 1ms) nhờ SQLite WAL + MMAP 256MB"**:
   - Database SQLite sử dụng `PRAGMA journal_mode = WAL;`, `PRAGMA mmap_size = 268435456;` (256MB) và `PRAGMA synchronous = NORMAL;`. Mọi truy vấn đọc thực hiện trực tiếp trên RAM/NVMe cache.
3. **"Kỷ luật Bằng chứng Xác thực (Verifiable Proof Invariant)"**:
   - Mọi câu trả lời của Agent dựa trên Engine đều có bằng chứng trích dẫn số chương `[Ch.N:chk]`. Không suy diễn, không làm đẹp văn bản nếu nguyên tác không đề cập.

---

## 📂 2. CẤU TRÚC THƯ MỤC DỰ ÁN

```text
novel_graph_memory_engine/
├── trach_nhat_memory.py         # [CORE] Hybrid BM25 + Weighted RRF, Entity Linking, First/Last heuristic
├── trach_nhat_master_graph.py   # [CORE] SQLite Schema, Recursive CTE multi-hop, Temporal Snapshots, sqlite-vec
├── trach_nhat_kg_builder.py     # [TOOL] Khai thác thực thể, nạp enrichment từ JSON, CLI mining
├── trach_nhat_mcp_server.py     # [SERVER] FastMCP Stdio Server cung cấp 9 tools chuẩn cho Antigravity/IDE
├── trach_nhat_master_graph.db   # [DATABASE] 45.2MB SQLite WAL DB (17.244 chunks, 1.502 nodes, 38.9k edges)
├── novel_index.db               # [DATABASE] 294KB SQLite index vị trí byte và số từ từng chương
├── requirements.txt             # Danh mục thư viện Python tối thiểu
├── SKILL.md                     # Tài liệu Skill BMAD chuẩn nạp vào context Agent
├── HANDOVER_FOR_AGENTS.md       # Tài liệu này (Hướng dẫn bàn giao cho Agent khác)
├── README.md                    # Tài liệu giới thiệu nhanh
├── mcp_schema/                  # Khai báo Tool Schemas JSON chuẩn cho IDE
│   ├── novel_context.json       # Gói bằng chứng markdown 4 tầng
│   ├── novel_search.json        # Tìm kiếm FTS5 phân đoạn
│   ├── novel_entity.json        # Thẻ thực thể & quan hệ đồng xuất hiện
│   ├── novel_relation.json      # Mối quan hệ giữa 2 nhân vật
│   ├── novel_timeline.json      # Mật độ xuất hiện theo dải chương
│   ├── novel_read_chapter.json  # Đọc nguyên văn chương
│   ├── novel_episodes.json      # Mạch truyện theo hồi
│   ├── novel_import_enrichment.json # Nạp làm giàu từ Agent
│   └── novel_status.json        # Thống kê tình trạng DB
├── eval/                        # Bộ đo lường & Đánh giá chất lượng
│   ├── gold_eval_set.json       # 43 câu hỏi vàng (Local + Global questions)
│   ├── eval_retrieval.py        # Benchmark script đo lường Recall@10
│   ├── build_gold_set.py        # Script sinh tập test vàng
│   └── eval_retrieval_final.log # Kết quả đo đạc chính thức (Recall@10 = 93.0%)
├── tests/                       # Bộ kiểm thử tự động E2E
│   ├── test_e2e_trach_nhat_master_graph.py # 11 test cases đầu cuối
│   ├── conftest.py              # Cấu hình pytest
│   └── test-summary.md          # Báo cáo kiểm thử 27/27 PASSED 100%
└── web_portal/                  # Ứng dụng Web Reader & Timeline Portal
    ├── server.py                # Python aiohttp/http.server
    ├── generate_portal_data.py  # Script xuất bản JSON phục vụ portal
    └── static/                  # Giao diện HTML5/CSS3/Vanilla JS
        ├── index.html
        ├── reader.html
        ├── app.js
        └── style.css
```

---

## ⚡ 3. HƯỚNG DẪN TÍCH HỢP & SỬ DỤNG CHO AGENT

### Cách 1: Sử dụng Trực Tiếp Trong Python (Khuyên dùng cho batch processing / Subagents)
Tốc độ nhanh nhất (< 1ms / thao tác), không phụ thuộc vào context chat:
```python
import sys
from trach_nhat_memory import get_memory

# Khởi tạo singleton memory instance (kết nối SQLite WAL mmap)
mem = get_memory()

# 1. Đọc nhanh nguyên văn một chương bất kỳ (< 0.8ms)
chapter_data = mem.read_chapter(chapter_no=649)
print(chapter_data["title"])
print(chapter_data["text"][:300])

# 2. Truy vấn gói bằng chứng 4 tầng cho câu hỏi phức tạp (~50ms)
ctx = mem.context(
    query="Hứa Ứng học được Bát Hoang Luyện Nhật Lô từ ai?",
    max_chapter=800  # Chống spoil nếu người dùng đang đọc dở
)
print(ctx["markdown"])

# 3. Tra cứu quan hệ giữa 2 thực thể
rel = mem.relation("Hứa Ứng", "Sở Thiên Đô")
print(f"Số chương đồng xuất hiện: {rel['co_occur_count']}")
```

### Cách 2: Tích Hợp Qua Giao Thức MCP (Model Context Protocol)
Đăng ký MCP Server vào `~/.gemini/config/mcp_config.json` hoặc cấu hình MCP của Cursor / Claude Desktop:

```json
{
  "mcpServers": {
    "trach_nhat_memory": {
      "command": "C:\\Users\\admin\\miniconda3\\python.exe",
      "args": [
        "C:\\Users\\admin\\Documents\\novel_graph_memory_engine\\trach_nhat_mcp_server.py"
      ],
      "env": {
        "PYTHONIOENCODING": "utf-8"
      }
    }
  }
}
```

**Danh sách 9 công cụ MCP khả dụng**:
1. `novel_context(question, max_chapter?)`: **(Mặc định)** Gói bằng chứng markdown 4 tầng hoàn chỉnh.
2. `novel_search(query, k, chapter_from, chapter_to)`: Tìm kiếm đoạn trích cụ thể bằng FTS5.
3. `novel_entity(name, max_chapter?)`: Thẻ nhân vật/pháp bảo/địa danh: chương xuất hiện, tần suất, snapshot trạng thái.
4. `novel_relation(a, b)`: Chi tiết quan hệ giữa 2 thực thể, danh sách chương chung.
5. `novel_timeline(name, from, to)`: Phân bố mật độ xuất hiện theo từng mốc chương.
6. `novel_read_chapter(n)`: Đọc nguyên văn toàn bộ chương `n`.
7. `novel_episodes(from, to)`: Lấy tiêu đề và mạch phân đoạn hồi truyện.
8. `novel_import_enrichment(path)`: Nạp bổ sung dữ liệu phân tích JSON do Agent viết.
9. `novel_status()`: Thống kê tổng số nodes, edges, chunks trong database.

### Cách 3: Sử dụng qua dòng lệnh CLI
```bash
# Truy vấn ngữ cảnh câu hỏi
python trach_nhat_memory.py context "Hứa Ứng xuất thân từ đâu?" --max-chapter 500

# Tìm kiếm phân đoạn
python trach_nhat_memory.py search "Tử Y Thần Hầu Sở Thiên Đô" --from 690 --to 720

# Tra cứu thẻ thực thể
python trach_nhat_memory.py entity "Tiểu Thiên Tôn"

# Tra cứu quan hệ cặp đôi
python trach_nhat_memory.py relation "Hứa Ứng" "Tiểu Thiên Tôn"

# Đọc chương
python trach_nhat_memory.py chapter 757
```

---

## 📊 4. CHỨNG CHỈ BENCHMARK & HIỆU NĂNG THỰC TẾ

### 1. Kết Quả Đo Lường Trên Tập Đánh Giá Vàng (`eval/gold_eval_set.json` - 43 câu):
- **Recall@10**: Đạt **93.0% (40/43 câu trúng đích)** so với **55.8% (24/43 câu)** của công nghệ cũ.
- **Recall@10 với dung sai $\pm 1$ chương**: Đạt **97.7% (42/43 câu)**.
- **Tổng thời gian chạy toàn bộ 43 câu hỏi hóc búa**: **22.1 giây** (trung bình **513ms / câu**).

### 2. Tốc Độ Truy Vấn In-Process SQLite:
- **Đọc chương (`read_chapter`)**: **0.42ms – 0.85ms** / chương.
- **Duyệt đồ thị đệ quy (`multi-hop CTE`)**: **0.78ms** / truy vấn.
- **Snapshot trạng thái nhân vật (`get_entity_state`)**: **0.49ms** / truy vấn.

---

## 🛠️ 5. HƯỚNG DẪN MỞ RỘNG CHO TIỂU THUYẾT MỚI (PLAYBOOK)

Khi cần áp dụng engine này cho một bộ truyện mới (ví dụ: *Mục Thần Ký, Phàm Nhân Tu Tiên*):
1. **Chuẩn bị raw file `.txt`**: Đảm bảo cấu trúc tiêu đề `Chương X: Tiêu đề`.
2. **Khởi tạo Database mới**:
   ```bash
   python trach_nhat_kg_builder.py build-index --source "path/to/novel.txt" --db "novel_name.db"
   ```
3. **Khai thác Thực thể & Cạnh Đồng Xuất Hiện**:
   ```bash
   python trach_nhat_kg_builder.py mine --db "novel_name.db"
   ```
4. **Cấu hình đường dẫn DB trong `trach_nhat_memory.py`**: Trỏ biến `DB_PATH` đến tệp `.db` mới.

---

**Bàn giao hoàn tất.** Mọi tài sản kỹ thuật đã được kiểm thử, đóng gói và xác thực toàn vẹn.

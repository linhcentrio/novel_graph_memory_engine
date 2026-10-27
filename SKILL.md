---
name: novel-graph-memory
description: Kỹ năng nạp ngữ cảnh sâu, phân tích, tóm tắt, kể lại và truy vấn Đồ Thị Tri Thức (Graph Memory) cho các bộ tiểu thuyết trường thiên hàng triệu chữ (như Trạch Nhật Phi Thăng, Phàm Nhân Tu Tiên, Mục Thần Ký, v.v.). Kết hợp bóc tách chương phân cấp, trích xuất Entity-Relationship và truy vấn đồ thị 2 tầng (Dual-Level Retrieval).
---

# 🕸️ NOVEL GRAPH MEMORY & LONG-CONTEXT RETRIEVAL ENGINE

## 📌 1. TỔNG QUAN HỆ THỐNG
Kỹ năng này giải quyết triệt để rào cản **"Mất bối cảnh / Trôi dạt ngữ cảnh (Context Dilution)"** và **"Vượt quá cửa sổ Context Window"** khi làm việc với các bộ tiểu thuyết trường thiên quy mô hàng triệu chữ (từ 2 triệu đến 10 triệu từ, 10MB - 50MB raw text).

Thay vì nạp toàn bộ văn bản thô vào prompt gây sập context hoặc dùng Vector Search truyền thống vốn làm mất tính tuyến tính thời gian và liên kết nhân vật, kỹ năng này áp dụng kiến trúc **3 Tầng Phân Cấp (3-Tier Hierarchical Graph Memory)**:
1. **Chapter Indexer & Slice Engine**: Tách và lập chỉ mục từng chương/phân đoạn bằng SQLite, bảo toàn vị trí ký tự và thứ tự thời gian.
2. **Hierarchical Summaries**: Tóm tắt vi mô (Micro-Summary từng chương) -> Tóm tắt trung mô (Arc/Volume Summary) -> Bối cảnh vĩ mô (World Bible).
3. **Graph Memory (Knowledge Graph)**: Trích xuất thực thể (Nodes) và quan hệ động (Edges) theo thời gian để trả lời chính xác các câu hỏi phức tạp.

---

## 🛠️ 2. ENGINE PRODUCTION (TRẠCH NHẬT PHI THĂNG) — AGY LÀ BỘ NÃO, MODULE KHÔNG GỌI LLM

Thư mục: `C:\Users\admin\Documents\novel_media_production_engine\`
- `trach_nhat_master_graph.db` (~38 MB, SQLite in-process WAL + mmap 256MB + FTS5): toàn văn 17.244 đoạn / 3.089 chương,
  1.502 thực thể, 50k mention theo chương, 38.9k cạnh CO_OCCURS, 1.038 hồi (từ tiêu đề chương), bảng tóm tắt/trạng thái chờ AGY làm giàu.
- `trach_nhat_memory.py` — `NovelMemory` (retrieval: BM25 đa kế hoạch + Weighted RRF, entity linking bỏ dấu, cửa sổ xuất hiện đầu cho câu hỏi nguồn gốc, phủ 6 chương cuối cho câu hỏi kết cục).
- `trach_nhat_mcp_server.py` — MCP stdio server `trach_nhat_memory` (đã đăng ký trong `~/.gemini/config/mcp_config.json`; cần reload AGY để thấy tool).
- `trach_nhat_kg_builder.py` — `mine` (khai thác thực thể/đồng xuất hiện cục bộ), `import <file|dir>` (nạp bản ghi AGY viết), `status`.
- `eval/gold_eval_set.json` + `eval/eval_retrieval.py` — đo recall@10 chương vàng (43 câu).

### 2.1 Tool MCP (ưu tiên dùng)
| Tool | Khi nào dùng |
|---|---|
| `novel_context(question, max_chapter?)` | **Mặc định cho mọi câu hỏi** — gói bằng chứng markdown: thẻ thực thể + quan hệ cặp + tóm tắt + hồi + đoạn văn gốc có số chương |
| `novel_search(query, k, chapter_from, chapter_to)` | Tìm thêm đoạn văn khi bằng chứng chưa đủ / giới hạn dải chương |
| `novel_entity(name, max_chapter?)` | Thẻ nhân vật/pháp bảo/địa danh: chương đầu-cuối, cao điểm, hay đi cùng, quan hệ, trạng thái |
| `novel_relation(a, b)` | Quan hệ 2 thực thể: chương chung, đoạn bằng chứng |
| `novel_timeline(name, from, to)` | Mật độ xuất hiện theo dải chương |
| `novel_read_chapter(n)` | Đọc nguyên văn để xác minh trước khi khẳng định |
| `novel_episodes(from, to)` | Nắm mạch truyện nhanh theo hồi |
| `novel_import_enrichment(path)` / `novel_status()` | Nạp làm giàu do AGY viết / thống kê DB |

### 2.2 CLI tương đương (khi MCP chưa nạp)
```bash
cd C:\Users\admin\Documents\novel_media_production_engine
C:\Users\admin\miniconda3\python.exe trach_nhat_memory.py context "Hứa Ứng xuất thân từ đâu?" [--max-chapter 500] [--json]
C:\Users\admin\miniconda3\python.exe trach_nhat_memory.py search "Tứ Hung thiên kiếp" --from 1200 --to 1300
C:\Users\admin\miniconda3\python.exe trach_nhat_memory.py entity "Nguyên Vị Ương"
C:\Users\admin\miniconda3\python.exe trach_nhat_memory.py relation "Hứa Ứng" "Bỉ Ngạn"
C:\Users\admin\miniconda3\python.exe trach_nhat_memory.py chapter 1144
C:\Users\admin\miniconda3\python.exe eval\eval_retrieval.py      # đo lại recall sau mọi thay đổi
```

### 2.3 Quy trình trả lời & hỏi đáp chuẩn mực (SOP cho AGY)

Khi người dùng hỏi về cốt truyện, nhân vật, công pháp, bí cảnh hay dòng thời gian:

#### Bước 1: Nạp Gói Bằng Chứng (Context Retrieval)
- **Ưu tiên MCP Tool**: Gọi `novel_context(question="<câu hỏi>", max_chapter=<nếu có>)`
- **CLI dự phòng** (khi gọi qua subagent hoặc CLI):
  ```powershell
  $env:PYTHONIOENCODING="utf-8"; & "C:\Users\admin\miniconda3\python.exe" "C:\Users\admin\Documents\novel_media_production_engine\trach_nhat_memory.py" context "<câu hỏi>"
  ```
- **Xử lý Chống Spoil**: Nếu người dùng nêu "tôi mới đọc tới chương 500", BẮT BUỘC truyền `max_chapter=500` để cắt bỏ hoàn toàn các tình tiết tương lai.

#### Bước 2: Đọc & Phân Tích Bằng Chứng 4 Tầng
Gói bằng chứng trả về định dạng Markdown gồm 4 tầng thông tin:
1. `entities`: Thẻ thực thể đồ thị (chương xuất hiện, tần suất, cao điểm, thực thể đồng xuất hiện).
2. `pair_relation`: Mối quan hệ trực tiếp giữa các cặp nhân vật chính trong câu hỏi.
3. `episodes_of_hits`: Mạch truyện và tiêu đề các hồi truyện tương ứng.
4. `passages`: 8-10 đoạn văn nguyên tác khớp nhất, kèm số chương `[Ch.N:chk]`.

#### Bước 3: Đọc Sâu Nguyên Văn (Khi Cần Bằng Chứng Quyết Định)
- Nếu các đoạn trích trong `passages` chưa đủ chi tiết hoặc cần trích đoạn dài nguyên văn, gọi ngay:
  `novel_read_chapter(n=<số_chương>)` để đọc toàn văn chương đó.

#### Bước 4: Trả Lời & Trích Dẫn Chuẩn Xác 100%
- Trả lời bằng tiếng Việt gãy gọn, mạch lạc, đúng chuẩn tiên hiệp.
- **Mọi khẳng định tình tiết quan trọng bắt buộc phải có trích dẫn `(Ch.N)` ngay sau câu khẳng định**.
- Nếu thông tin hoàn toàn không có trong dữ liệu văn bản, phải khẳng định rõ ràng: *"Văn bản nguyên tác không đề cập tới chi tiết này"*, tuyệt đối không tự suy diễn hoặc bịa đặt.
- Thực thể có cờ `⚠️ seed KHÔNG có trong văn bản gốc` (vd. "Bất Tử Quy Quyển", "Tiên Đạo Hương Hỏa") là dữ liệu seed bịa — không dùng làm căn cứ.


### 2.4 Làm giàu đồ thị bởi chính AGY (tùy chọn, tốn công theo số chương)
AGY/subagent đọc chương (`novel_read_chapter`) → ghi JSON vào `memory_import/*.json` → `novel_import_enrichment("memory_import")`.
```json
{"chapter": 1, "title": "...", "summary": "...", "events": ["..."],
 "entities": [{"name": "Hứa Ứng", "type": "CHARACTER", "aliases": ["A Ứng"], "desc": "..."}],
 "relations": [{"source": "Hứa Ứng", "target": "Ngoan Thất", "type": "ALLIED_WITH", "desc": "..."}],
 "states": [{"entity": "Hứa Ứng", "type": "REALM|STATUS|LOCATION|ARTIFACT|IDENTITY|OUTFIT", "value": "..."}]}
{"level": "arc|volume|book", "ref": "arc-001", "start_chapter": 1, "end_chapter": 50, "title": "...", "summary": "..."}
```
Import idempotent theo chương, gắn `source='agy'`; tóm tắt vào `kg_summary_fts` và tự xuất hiện trong `novel_context`.

### 2.5 Legacy
`C:\Users\admin\Documents\trach nhat phi thang\novel_graph_engine.py` (NetworkX/LightRAG, cần LLM ngoài) — đã thay thế bởi engine trên, không dùng cho Q&A.
Engine điều phối chính đặt tại: `C:\Users\admin\Documents\trach nhat phi thang\novel_graph_engine.py` (chạy bằng Python Miniconda).

### Các lệnh điều phối trực tiếp:
```bash
# 1. Bóc tách và lập chỉ mục toàn bộ chương vào SQLite (novel_index.db)
C:\Users\admin\miniconda3\python.exe "C:\Users\admin\Documents\trach nhat phi thang\novel_graph_engine.py" --parse

# 2. Xem thống kê toàn thư (số chương, số từ, độ dài trung bình)
C:\Users\admin\miniconda3\python.exe "C:\Users\admin\Documents\trach nhat phi thang\novel_graph_engine.py" --stats

# 3. Đọc chính xác nội dung bất kỳ chương nào mà không lo tràn RAM
C:\Users\admin\miniconda3\python.exe "C:\Users\admin\Documents\trach nhat phi thang\novel_graph_engine.py" --read-chapter 1 --part 1

# 4. Tạo và cập nhật Đồ Thị Tri Thức mẫu (NetworkX Graph)
C:\Users\admin\miniconda3\python.exe "C:\Users\admin\Documents\trach nhat phi thang\novel_graph_engine.py" --build-graph

# 5. Tra cứu mạng lưới quan hệ thực thể trong NetworkX
C:\Users\admin\miniconda3\python.exe "C:\Users\admin\Documents\trach nhat phi thang\novel_graph_engine.py" --query-graph "Hứa Ứng"

# 6. [MỚI] Nạp tăng dần dải chương vào LightRAG SOTA Knowledge Graph
C:\Users\admin\miniconda3\python.exe "C:\Users\admin\Documents\trach nhat phi thang\novel_graph_engine.py" --lightrag-ingest --start-ch 1 --end-ch 10

# 7. [MỚI] Truy vấn đồ thị tri thức 2 tầng (Dual-level Retrieval) bằng LightRAG
C:\Users\admin\miniconda3\python.exe "C:\Users\admin\Documents\trach nhat phi thang\novel_graph_engine.py" --lightrag-query "Quan hệ giữa Hứa Ứng và thần linh Hoàng Điền Phô" --mode hybrid
```

---

## 🌐 3. HỆ SINH THÁI GITHUB REPOS & MODULE MÃ NGUỒN MỞ TỐI ƯU
Khi cần mở rộng hệ thống sang cấp độ sản phẩm chuyên nghiệp, khuyến nghị tích hợp các Repository mã nguồn mở sau:

1. **LightRAG** (`HKUDS/LightRAG` - https://github.com/HKUDS/LightRAG) **[Khuyên dùng số 1]**:
   - Kiến trúc Dual-level Retrieval (Low-level cho thực thể, High-level cho chủ đề toàn cục).
   - Tối ưu chi phí LLM gấp 10 lần so với Microsoft GraphRAG, hỗ trợ nạp tăng dần (incremental indexing) từng chương.
2. **Microsoft GraphRAG** (`microsoft/graphrag` - https://github.com/microsoft/graphrag):
   - Phân cụm cộng đồng (Leiden Clustering) và tóm tắt cộng đồng phân cấp.
   - Thích hợp cho việc phân tích toàn cảnh thế giới quan và hệ thống triết học của truyện.
3. **Fast-GraphRAG** (`circlemind-ai/fast-graphrag` - https://github.com/circlemind-ai/fast-graphrag):
   - Chuyên biệt cho Entity Resolution thông minh và đồ thị biến động nhanh.
4. **Mem0** (`mem0ai/mem0` - https://github.com/mem0ai/mem0):
   - Quản trị trí nhớ động (Dynamic User & Agent Graph Memory) kết hợp Neo4j / Memgraph.

---

## 📋 4. QUY TRÌNH TÁC TỬ PHÂN TÍCH, TÓM TẮT & KỂ LẠI CỐT TRUYỆN

```mermaid
flowchart TD
    A["Tệp raw TXT (22MB / 3.57M từ)"] --> B["novel_graph_engine.py --parse"]
    B --> C["Chỉ mục SQLite & Offsets (3.094 chương)"]
    C --> D1["Lớp 1: Slice Reader (Đọc chọn lọc theo chương)"]
    C --> D2["Lớp 2: Micro-Summarizer (Tóm tắt vi mô)"]
    C --> D3["Lớp 3: Entity-Edge Extractor (NetworkX / LightRAG)"]
    D1 & D2 & D3 --> E["Unified Context Orchestrator"]
    E --> F1["Tóm tắt mạch truyện theo giai đoạn"]
    E --> F2["Tra cứu quan hệ nhân vật / môn phái / bí cảnh"]
    E --> F3["Kể lại theo phong cách tác giả / POV nhân vật"]
```

### Các tác vụ hỗ trợ:
1. **Tóm tắt từng Hồi (Arc Summary)**:
   - Gộp nhóm 20 - 50 chương thành một đại sự kiện (ví dụ: *Hồi 1: Hoàng Điền Phô Sát Thần*, *Hồi 2: Nhập Âm Gian Nại Hà*, *Hồi 3: Côn Lôn Thần Sơn Thám Bí*).
2. **Theo dõi Thực Thể (Entity Tracker)**:
   - Tra cứu hành trình nhân vật: xuất hiện ở chương nào, ai là kẻ thù, sư phụ là ai, vũ khí pháp bảo gì, cảnh giới hiện tại.
3. **Kể lại (Narrative Retelling)**:
   - Kể lại cốt truyện dựa trên Graph Memory và micro-summaries mà không bị bịa đặt hoặc nhầm lẫn dòng thời gian.

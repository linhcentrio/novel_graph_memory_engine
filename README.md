# 🕸️ Novel Graph Memory Engine

> **High-Performance Knowledge Graph & Long-Context Retrieval Engine for Multi-Million Word Web Novels**  
> Specially designed for Google Antigravity, Cursor, Claude Code, and Autonomous AI Agent Swarms.

[![Status](https://img.shields.io/badge/Status-Production%20Ready-brightgreen.svg)]()
[![Recall@10](https://img.shields.io/badge/Recall%4010-93.0%25-blue.svg)]()
[![In--Process%20Latency](https://img.shields.io/badge/Latency-%3C1ms-orange.svg)]()
[![Platform](https://img.shields.io/badge/SQLite-WAL%20%2B%20mmap-lightgrey.svg)]()

---

## ✨ Core Highlights
- **Sub-millisecond retrieval**: Pure SQLite C/Rust kernel with WAL mode and 256MB mmap. No external vector DB dependencies.
- **In-process memory model**: AGY / LLM is the reasoning brain; the engine runs zero-cost, zero-latency deterministic retrieval.
- **Hierarchical 3-tier memory**: Raw text FTS5 chunks $\rightarrow$ Entity-relationship knowledge graph $\rightarrow$ Temporal snapshots & lore axioms.
- **MCP Native**: 9 headless tools ready for any Model Context Protocol compliant host.
- **Tested & Benchmark-Verified**: 27/27 pytest tests passing; 93.0% Recall@10 on 43 golden evaluation scenarios across 3,089 chapters.

---

## 🚀 Quick Start

### 1. Python SDK
```python
from trach_nhat_memory import get_memory

mem = get_memory()

# Read chapter in < 1ms
chapter = mem.read_chapter(649)
print(chapter["title"])

# Get structured 4-tier context for complex queries
context = mem.context("Hứa Ứng lĩnh ngộ kiếm quyết Tru Tiên ở đâu?")
print(context["markdown"])
```

### 2. Command Line Interface (CLI)
```bash
python trach_nhat_memory.py context "Hứa Ứng xuất thân từ đâu?"
python trach_nhat_memory.py entity "Tiểu Thiên Tôn"
python trach_nhat_memory.py relation "Hứa Ứng" "Sở Thiên Đô"
```

### 3. Run Web Portal
```bash
python web_portal/server.py
# Open http://localhost:8080 in your browser
```

---

## 📖 Complete Handover Documentation
Please refer to [`HANDOVER_FOR_AGENTS.md`](./HANDOVER_FOR_AGENTS.md) for full architectural specifications, schema details, and extension instructions.

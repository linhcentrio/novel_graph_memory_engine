"""
trach_nhat_master_graph.py
==========================
ĐỘNG CƠ ĐỒ THỊ TRI THỨC ĐA TẦNG & TIÊN ĐỀ SUY LUẬN (TEMPORAL GRAPH-ENHANCED SQLITE)
DÀNH CHO ĐẠI TRƯỜNG THIÊN TIỂU THUYẾT: TRẠCH NHẬT PHI THĂNG (3.094 CHƯƠNG, 3.57 TRIỆU TỪ)

Kiến trúc:
1. Storage Kernel: SQLite 3.45+ cấu hình WAL + Memory-Mapped I/O (mmap_size=256MB).
2. Graph Engine: Recursive Common Table Expressions (Recursive CTEs) đa bước (Multi-Hop) < 1ms.
3. Temporal State Tracking: Lọc Snapshot trạng thái nhân vật / pháp bảo tại bất kỳ chương N nào.
4. Axioms Catalog: Bảo toàn Lore Invariants (Na Pháp Lục Bí vs Tiên Đạo Hương Hỏa, Luân Hồi).
5. Media Pipeline Mapping: Xuất prompt context chuẩn 3D Donghua Metahuman cho pipeline_video_story.py & comic_strip_maker.py.
"""

from __future__ import annotations

import os
import re
import sys
import time
import json
import argparse
import threading
import unicodedata
import urllib.request
import sqlite3
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')

PROJECT_DIR = os.path.abspath(os.path.dirname(__file__))
DEFAULT_GRAPH_DB = os.path.join(PROJECT_DIR, "trach_nhat_master_graph.db")
ANCHORS_DIR = os.path.join(PROJECT_DIR, "characters", "anchors")
NOVEL_TXT = os.path.join(PROJECT_DIR, "Trạch Nhật Phi Thăng - Trạch Trư.txt")
NOVEL_INDEX_DB = os.path.join(PROJECT_DIR, "novel_index.db")
# Không còn phụ thuộc proxy/crewai/LLM ngoài: hỏi đáp trả về gói bằng chứng cho AGY (xem trach_nhat_memory.py).
DEFAULT_MODEL = "none"
_STOPWORDS = {
    "la", "va", "cua", "co", "khong", "nao", "gi", "the", "nhu", "o", "trong", "cho", "voi", "mot", "nhung",
    "cac", "duoc", "da", "se", "khi", "ai", "sao", "tai", "vi", "bi", "den", "tu", "ra", "vao", "len", "xuong",
    "hay", "hoac", "thi", "ma", "nay", "do", "kia", "ay", "no", "de", "di", "lai", "rat", "cung", "con", "nhieu",
    "bao", "nhieu", "chuong", "truyen", "cho", "biet", "hoi", "ve", "nguoi", "gia", "tri",
}


def _fold(s: str) -> str:
    """Bỏ dấu tiếng Việt + lowercase (để khớp câu hỏi không dấu)."""
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower()


class TrachNhatMasterGraph:
    """
    Modern Graph-Enhanced SQLite Engine for Trach Nhat Phi Thang.
    Zero-network overhead, in-process, sub-millisecond execution.
    """

    def __init__(self, db_path: str = DEFAULT_GRAPH_DB):
        self.db_path = db_path
        self._conn = None
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        """Khởi tạo kết nối SQLite với cấu hình High-Performance Kernel Pragmas."""
        if self._conn is None:
            conn = sqlite3.connect(self.db_path, timeout=10.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            try:
                import sqlite_vec
                conn.enable_load_extension(True)
                sqlite_vec.load(conn)
                conn.enable_load_extension(False)
            except Exception:
                pass
            cur = conn.cursor()
            cur.execute("PRAGMA journal_mode = WAL;")
            cur.execute("PRAGMA synchronous = NORMAL;")
            cur.execute("PRAGMA mmap_size = 268435456;")  # 256MB Memory-Mapped I/O
            cur.execute("PRAGMA cache_size = -64000;")     # 64MB RAM page cache
            cur.execute("PRAGMA temp_store = MEMORY;")
            cur.execute("PRAGMA foreign_keys = ON;")
            self._conn = conn
        return self._conn

    def _init_db(self):
        """Khởi tạo Schema CSDL Đồ Thị & Chỉ Mục Composite B-Tree."""
        with self._get_connection() as conn:
            cur = conn.cursor()

            # 1. Bảng Thực Thể (Nodes)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS kg_nodes (
                    node_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    node_type TEXT NOT NULL, -- CHARACTER, ARTIFACT, REALM, FACTION, LOCATION, CONCEPT
                    name TEXT NOT NULL UNIQUE,
                    alias TEXT,
                    first_appearance_chapter INTEGER DEFAULT 1,
                    anchor_image TEXT,
                    metadata JSON
                );
            """)

            # 2. Bảng Quan Hệ Động Theo Chương (Temporal Edges)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS kg_edges (
                    edge_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source_node_id INTEGER NOT NULL,
                    target_node_id INTEGER NOT NULL,
                    relation_type TEXT NOT NULL, -- WIELDS, ALLIED_WITH, HOSTILE_TO, PROTECTS, INHABITS, DERIVED_FROM
                    start_chapter INTEGER NOT NULL DEFAULT 1,
                    end_chapter INTEGER, -- NULL nếu quan hệ vĩnh cửu hoặc chưa kết thúc
                    weight REAL DEFAULT 1.0,
                    metadata JSON,
                    FOREIGN KEY(source_node_id) REFERENCES kg_nodes(node_id) ON DELETE CASCADE,
                    FOREIGN KEY(target_node_id) REFERENCES kg_nodes(node_id) ON DELETE CASCADE
                );
            """)

            # 3. Bảng Trạng Thái Biến Thiên Theo Thời Gian (Temporal State Snapshots)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS kg_states (
                    state_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    node_id INTEGER NOT NULL,
                    state_type TEXT NOT NULL, -- REALM, OUTFIT, WEAPON_LEVEL, EMOTION, BATTLE_STATUS
                    state_value JSON NOT NULL,
                    chapter_start INTEGER NOT NULL DEFAULT 1,
                    chapter_end INTEGER, -- NULL nếu trạng thái tiếp diễn
                    description TEXT,
                    FOREIGN KEY(node_id) REFERENCES kg_nodes(node_id) ON DELETE CASCADE
                );
            """)

            # 4. Bảng Danh Mục Tiên Đề Thế Giới Quan (Axioms Catalog)
            cur.execute("""
                CREATE TABLE IF NOT EXISTS kg_axioms (
                    axiom_id TEXT PRIMARY KEY,
                    school TEXT NOT NULL, -- NA_PHAP, TIEN_DAO, LUAN_HOI, CO_TIEN
                    title TEXT NOT NULL,
                    rule_condition JSON NOT NULL,
                    inference_action JSON NOT NULL,
                    citation_chapter INTEGER,
                    description TEXT
                );
            """)

            # 5. Composite Covering Indexes (Tối ưu hóa tìm kiếm O(log N) < 0.5ms)
            cur.execute("CREATE INDEX IF NOT EXISTS idx_nodes_type_name ON kg_nodes(node_type, name);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_edges_temporal ON kg_edges(source_node_id, start_chapter, end_chapter);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_states_temporal ON kg_states(node_id, chapter_start, chapter_end);")
            cur.execute("CREATE INDEX IF NOT EXISTS idx_axioms_school ON kg_axioms(school);")

            conn.commit()

    def seed_master_data(self):
        """Nạp dữ liệu mỏ neo thực thể, trạng thái biến thiên và hệ tiên đề mẫu cho Trạch Nhật Phi Thăng."""
        with self._get_connection() as conn:
            cur = conn.cursor()

            # Kiểm tra nếu đã nạp thì bỏ qua
            cur.execute("SELECT COUNT(*) FROM kg_nodes")
            if cur.fetchone()[0] > 0:
                return

            # A. NODES (Thực thể chuẩn 3D Donghua)
            nodes = [
                ("CHARACTER", "Hứa Ứng", "Hua Ying / Ứng ca", 1, "hua_ying_cinematic_production_sheet_1790827714319.jpg", {"role": "Nhân vật chính", "nature": "Bất Tử Dân phong ấn, tính tình ngoan cường, thâm trầm, trọng nghĩa"}),
                ("CHARACTER", "Nhạn Không Thành", "Nhan Khong Thanh", 350, "nhan_khong_thanh_comprehensive_matrix_sheet_1790827772257.jpg", {"role": "Kiếm tu / Đối thủ / Đồng minh", "nature": "Bạch y kiếm khách, ngạo cốt lăng sương"}),
                ("CHARACTER", "Chuông Đồng Gãy", "Chung Gia / Cổ Tiên Chung", 1, "ngai_chuong_cinematic_production_sheet_1790828149703.jpg", {"role": "Hộ đạo tiên khí / Khẩu xà tâm phật", "nature": "Pháp bảo thượng cổ có vết mẻ, mở miệng xưng gia"}),
                ("CHARACTER", "Ngoan Thất", "Hắc Xà / Thất ca", 1, "ngoan_that_cinematic_production_sheet_1790828068758.jpg", {"role": "Chiến sủng đại xà", "nature": "Xà yêu khổng lồ, vảy đen nhánh, ham sống sợ chết nhưng dũng cảm lúc lâm nguy"}),
                ("CHARACTER", "Đỗ Giang Khất Lão", "Khất Lão", 20, None, {"role": "Cường giả ẩn thế", "nature": "Na sư cổ đại tàn khuyết"}),
                
                # ARTIFACTS
                ("ARTIFACT", "Cổ Tiên Khí Chuông Đồng", "Đại Chung", 1, "ngai_chuong_cinematic_production_sheet_1790828149703.jpg", {"type": "Thượng Cổ Tiên Khí", "element": "Kim/Hư Không"}),
                ("ARTIFACT", "Bất Tử Quy Quyển", "Quy Giáp Thư", 15, None, {"type": "Bí kíp thượng cổ", "element": "Hồn phách"}),
                ("ARTIFACT", "Ngọc Thần Phi Kiếm", "Phi Kiếm", 380, None, {"type": "Kiếm tu pháp bảo", "element": "Thái Bạch Kim Khí"}),
                
                # REALMS (Hệ Thống Cảnh Giới)
                ("REALM", "Na Pháp Lục Bí", "Lục Bí Nhục Thân", 1, None, {"system": "Na Pháp Cổ Đại", "organs": ["Nghê Hoàn", "Giáng Cung", "Hoàng Đình", "Khí Hải", "Dũng Tuyền", "Động Uyên"]}),
                ("REALM", "Giao Trì Bí Cảnh", "Giao Trì", 380, None, {"system": "Na Pháp Thượng Thừa", "desc": "Khai mở thần tuyền tiên trì trong nội tạng"}),
                ("REALM", "Tiên Đạo Hương Hỏa", "Thần Đạo Giả", 1, None, {"system": "Thiên Đình Quy Chế", "nature": "Vay mượn tín ngưỡng, bị thiên đạo giam cầm"}),
                
                # LOCATIONS
                ("LOCATION", "Hoàng Điền Phô", "Hoàng Điền", 1, None, {"region": "Linh Lăng cõi phàm", "desc": "Nơi Hứa Ứng bắt đầu nghề chăn rắn"}),
                ("LOCATION", "Côn Lôn Thần Sơn", "Côn Lôn Cổ Giới", 100, None, {"region": "Tiên Sơn thượng cổ", "desc": "Cội nguồn tiên đạo thất lạc, phong ấn bất tử dân"})
            ]

            for n_type, name, alias, first_ch, anchor, meta in nodes:
                cur.execute("""
                    INSERT INTO kg_nodes (node_type, name, alias, first_appearance_chapter, anchor_image, metadata)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (n_type, name, alias, first_ch, anchor, json.dumps(meta, ensure_ascii=False)))

            # Lấy Map ID của Nodes
            cur.execute("SELECT name, node_id FROM kg_nodes")
            node_map = {row["name"]: row["node_id"] for row in cur.fetchall()}

            # B. EDGES (Quan Hệ Đa Tầng)
            edges = [
                (node_map["Hứa Ứng"], node_map["Chuông Đồng Gãy"], "WIELDS", 1, None, 1.0, {"desc": "Chuông hộ mệnh từ thiếu thời"}),
                (node_map["Hứa Ứng"], node_map["Ngoan Thất"], "ALLIED_WITH", 1, None, 1.0, {"desc": "Bạn đồng hành chăn rắn"}),
                (node_map["Hứa Ứng"], node_map["Na Pháp Lục Bí"], "CULTIVATES", 7, None, 1.0, {"desc": "Khai phá bí cảnh thân thể"}),
                (node_map["Hứa Ứng"], node_map["Giao Trì Bí Cảnh"], "CULTIVATES", 400, None, 1.0, {"desc": "Đột phá Giao Trì na cảnh"}),
                (node_map["Hứa Ứng"], node_map["Nhạn Không Thành"], "HOSTILE_TO", 360, 415, 0.8, {"desc": "Giao đấu tranh đoạt kiếm ý"}),
                (node_map["Hứa Ứng"], node_map["Nhạn Không Thành"], "ALLIED_WITH", 416, None, 0.9, {"desc": "Hóa thù thành bạn cùng phá sát cục"}),
                (node_map["Hứa Ứng"], node_map["Côn Lôn Thần Sơn"], "DESTINED_TO", 100, None, 1.0, {"desc": "Đích đến tìm lời giải Luân Hồi"}),
                (node_map["Na Pháp Lục Bí"], node_map["Tiên Đạo Hương Hỏa"], "CONFLICTS_WITH", 1, None, 1.0, {"desc": "Tự thân nghịch thiên vs Vay mượn nô dịch"})
            ]

            for src, tgt, rel, s_ch, e_ch, w, meta in edges:
                cur.execute("""
                    INSERT INTO kg_edges (source_node_id, target_node_id, relation_type, start_chapter, end_chapter, weight, metadata)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (src, tgt, rel, s_ch, e_ch, w, json.dumps(meta, ensure_ascii=False)))

            # C. STATES (Biến Thiên Theo Từng Dải Chương)
            hua_ying_id = node_map["Hứa Ứng"]
            bell_id = node_map["Chuông Đồng Gãy"]
            nhan_id = node_map["Nhạn Không Thành"]

            states = [
                # Hứa Ứng qua các thời kỳ
                (hua_ying_id, "OUTFIT", {"style": "Mộc mạc", "robe": "Thô bố xám tro, quấn xà bì đai lưng", "hair": "Buộc tóc bằng rơm, gương mặt lấm lem"}, 1, 350, "Thời kỳ thiếu niên chăn rắn Hoàng Điền Phô"),
                (hua_ying_id, "OUTFIT", {"style": "Tiên phong đạo cốt sơ khai", "robe": "Thanh lam trường bào thêu hoa văn Lục Bí, huyền thiết đai", "hair": "Tóc đen bồng bềnh buộc trâm gỗ đào"}, 351, 600, "Thời kỳ xuất chinh phá sát cục Linh Lăng & Giao Trì"),
                (hua_ying_id, "REALM", {"tier": "Luyện Khí sơ nhập", "unlocked": ["Khí Hải", "Dũng Tuyền"]}, 1, 100, "Mới mở 2 bí cảnh"),
                (hua_ying_id, "REALM", {"tier": "Na Sư Giao Trì", "unlocked": ["Nghê Hoàn", "Giáng Cung", "Hoàng Đình", "Khí Hải", "Dũng Tuyền", "Động Uyên Giao Trì"]}, 380, 500, "Đạt tới tầng thứ Giao Trì, động uyên phun trào tiên khí"),
                
                # Chuông Đồng qua các thời kỳ
                (bell_id, "AWAKENING_LEVEL", {"cracks": 5, "sound": "Tiếng kêu đục nghẹn, uy lực 1/10", "consciousness": "Ngái ngủ, nhớ nhớ quên quên"}, 1, 300, "Chuông mẻ chưa phục hồi"),
                (bell_id, "AWAKENING_LEVEL", {"cracks": 3, "sound": "Tiếng chuông ngân chấn động hư không, sóng âm kim sắc uốn cong không khí", "consciousness": "Tỉnh táo 60%, nhớ được chiến trận thượng cổ"}, 301, 600, "Chuông phục hồi một nửa linh tính tại đại chiến"),
                
                # Nhạn Không Thành
                (nhan_id, "OUTFIT", {"style": "Kiếm Tông Đỉnh Tiêm", "robe": "Nguyệt bạch cẩm bào dệt chỉ bạc, lưng đeo song kiếm", "aura": "Kiếm khí lạnh lẽo như sương sớm"}, 350, 500, "Đệ nhất kiếm hiệp trẻ tuổi")
            ]

            for n_id, s_type, s_val, c_start, c_end, desc in states:
                cur.execute("""
                    INSERT INTO kg_states (node_id, state_type, state_value, chapter_start, chapter_end, description)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (n_id, s_type, json.dumps(s_val, ensure_ascii=False), c_start, c_end, desc))

            # D. AXIOMS (Hệ Tiên Đề Thế Giới Quan Bất Biến)
            axioms = [
                (
                    "AX_NA_PHAP_VS_TIEN_DAO",
                    "NA_PHAP",
                    "Xung đột Căn Bản: Na Pháp Nhục Thân vs Tiên Pháp Hương Hỏa",
                    {"condition": "character_uses_na_phap AND encounters_god_of_incense"},
                    {"action": "grant_immunity_to_faith_drain", "visual_cue": "Ngũ sắc hào quang phát ra từ nội tạng, đẩy lui mây đen hương hỏa"},
                    1,
                    "Na pháp khai thác kho báu vô tận trong nhục thân con người, hoàn toàn miễn nhiễm và khắc chế sự trói buộc hương hỏa của chư thần."
                ),
                (
                    "AX_LUAN_HOI_PHONG_AN",
                    "LUAN_HOI",
                    "Định luật Khóa Phong Ấn Luân Hồi Hứa Ứng",
                    {"condition": "hua_ying_experiences_fatal_crisis OR visits_ancient_relic"},
                    {"action": "trigger_bell_resonance", "unlock_past_memory_fraction": 0.05, "visual_cue": "Dấu ấn hoa văn luân hồi màu vàng kim lóe sáng sau gáy"},
                    15,
                    "Mỗi kiếp luân hồi của Hứa Ứng đều bị xóa ký ức nhưng phong ấn nhục thân bất tử. Khi gặp kích phát mạnh, ký ức tiền kiếp sẽ bùng phát dạng thị kiến."
                ),
                (
                    "AX_CHUNG_GIA_RESONANCE",
                    "CO_TIEN",
                    "Cộng hưởng Uy Lực Cổ Tiên Chung",
                    {"condition": "bell_wielded_in_battle"},
                    {"action": "emit_spatial_distortion_waves", "visual_cue": "Sóng âm uốn cong ánh sáng, chuông to hóa thành cự đỉnh trấn áp hư không"},
                    1,
                    "Chuông mẻ không bao giờ đánh vỡ được hoàn toàn, càng gặp sát chiêu càng bộc lộ khí thế trấn áp cổ kim."
                )
            ]

            for a_id, sch, title, cond, act, c_chap, desc in axioms:
                cur.execute("""
                    INSERT INTO kg_axioms (axiom_id, school, title, rule_condition, inference_action, citation_chapter, description)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (a_id, sch, title, json.dumps(cond, ensure_ascii=False), json.dumps(act, ensure_ascii=False), c_chap, desc))

            conn.commit()

    # -------------------------------------------------------------------------
    # CORE TEMPORAL & MULTI-HOP GRAPH QUERIES (< 1.5ms)
    # -------------------------------------------------------------------------

    def get_character_snapshot(self, char_name: str, chapter_num: int) -> Dict[str, Any]:
        """
        Truy xuất ảnh chụp trạng thái (Snapshot) chính xác 100% của nhân vật tại chương N.
        Độ trễ trung bình: ~0.4ms nhờ Covering Index.
        """
        with self._get_connection() as conn:
            cur = conn.cursor()

            # 1. Tìm thông tin cơ bản & mỏ neo
            cur.execute("""
                SELECT node_id, name, alias, node_type, anchor_image, metadata
                FROM kg_nodes
                WHERE name = ? OR alias LIKE ?
            """, (char_name, f"%{char_name}%"))
            node = cur.fetchone()
            if not node:
                return {"error": f"Không tìm thấy thực thể '{char_name}' trong Graph."}

            node_id = node["node_id"]
            node_name = node["name"]
            anchor = node["anchor_image"]
            anchor_path = os.path.join(ANCHORS_DIR, anchor) if anchor else None

            # 2. Lấy tất cả trạng thái hợp lệ tại chapter_num
            cur.execute("""
                SELECT state_type, state_value, description
                FROM kg_states
                WHERE node_id = ?
                  AND chapter_start <= ?
                  AND (chapter_end >= ? OR chapter_end IS NULL)
                ORDER BY chapter_start DESC
            """, (node_id, chapter_num, chapter_num))
            
            states_dict = {}
            for row in cur.fetchall():
                stype = row["state_type"]
                if stype not in states_dict:
                    states_dict[stype] = {
                        "value": json.loads(row["state_value"]),
                        "desc": row["description"]
                    }

            # 3. Lấy các quan hệ và pháp bảo đang sở hữu tại chapter_num
            cur.execute("""
                SELECT e.relation_type, n.name as target_name, n.node_type as target_type, n.anchor_image, e.metadata
                FROM kg_edges e
                JOIN kg_nodes n ON e.target_node_id = n.node_id
                WHERE e.source_node_id = ?
                  AND e.start_chapter <= ?
                  AND (e.end_chapter >= ? OR e.end_chapter IS NULL)
            """, (node_id, chapter_num, chapter_num))

            active_relations = []
            for row in cur.fetchall():
                active_relations.append({
                    "relation": row["relation_type"],
                    "target": row["target_name"],
                    "target_type": row["target_type"],
                    "target_anchor": row["anchor_image"],
                    "meta": json.loads(row["metadata"]) if row["metadata"] else {}
                })

            return {
                "character": node_name,
                "chapter": chapter_num,
                "anchor_sheet": anchor,
                "anchor_path": anchor_path,
                "exists_on_disk": os.path.exists(anchor_path) if anchor_path else False,
                "states": states_dict,
                "active_relations": active_relations
            }

    def recursive_multi_hop_query(self, start_entity: str, chapter_num: int, max_depth: int = 3) -> List[Dict[str, Any]]:
        """
        Duyệt đồ thị đệ quy n-bước (Multi-Hop Graph Walk) bằng Recursive CTE chuẩn SQLite.
        Thực hiện toàn bộ đường đi quan hệ trong 1 câu SQL duy nhất, không có lỗi N+1 query.
        """
        with self._get_connection() as conn:
            cur = conn.cursor()

            query = """
            WITH RECURSIVE GraphWalk AS (
                -- Điểm bắt đầu (Depth = 1)
                SELECT 
                    e.source_node_id,
                    e.target_node_id,
                    e.relation_type,
                    1 as depth,
                    CAST(n_src.name || ' --[' || e.relation_type || ']--> ' || n_tgt.name AS TEXT) as path,
                    n_tgt.name as current_entity,
                    n_tgt.node_type as current_type
                FROM kg_edges e
                JOIN kg_nodes n_src ON e.source_node_id = n_src.node_id
                JOIN kg_nodes n_tgt ON e.target_node_id = n_tgt.node_id
                WHERE (n_src.name = ? OR n_src.alias LIKE ?)
                  AND e.start_chapter <= ? 
                  AND (e.end_chapter >= ? OR e.end_chapter IS NULL)

                UNION ALL

                -- Bước nhảy đệ quy (Recursive Step)
                SELECT 
                    e.source_node_id,
                    e.target_node_id,
                    e.relation_type,
                    gw.depth + 1,
                    CAST(gw.path || ' --[' || e.relation_type || ']--> ' || n_tgt.name AS TEXT),
                    n_tgt.name,
                    n_tgt.node_type
                FROM kg_edges e
                JOIN GraphWalk gw ON e.source_node_id = gw.target_node_id
                JOIN kg_nodes n_tgt ON e.target_node_id = n_tgt.node_id
                WHERE gw.depth < ?
                  AND e.start_chapter <= ? 
                  AND (e.end_chapter >= ? OR e.end_chapter IS NULL)
            )
            SELECT DISTINCT depth, path, current_entity, current_type FROM GraphWalk ORDER BY depth ASC;
            """

            cur.execute(query, (start_entity, f"%{start_entity}%", chapter_num, chapter_num, max_depth, chapter_num, chapter_num))
            results = []
            for row in cur.fetchall():
                results.append({
                    "depth": row["depth"],
                    "path": row["path"],
                    "entity": row["current_entity"],
                    "type": row["current_type"]
                })
            return results

    def evaluate_axioms(self, chapter_num: int) -> List[Dict[str, Any]]:
        """Trả về toàn bộ các Tiên Đề Thế Giới Quan có hiệu lực tại chương N."""
        with self._get_connection() as conn:
            cur = conn.cursor()
            cur.execute("""
                SELECT axiom_id, school, title, rule_condition, inference_action, description
                FROM kg_axioms
                WHERE citation_chapter <= ?
                ORDER BY citation_chapter ASC
            """, (chapter_num,))
            
            axioms = []
            for row in cur.fetchall():
                axioms.append({
                    "id": row["axiom_id"],
                    "school": row["school"],
                    "title": row["title"],
                    "condition": json.loads(row["rule_condition"]),
                    "inference": json.loads(row["inference_action"]),
                    "desc": row["description"]
                })
            return axioms

    def generate_prompt_context(self, chapter_num: int, character_names: List[str]) -> Dict[str, Any]:
        """
        Bơm ngữ cảnh chính xác 100% vào pipeline_video_story.py & comic_strip_maker.py:
        - Khóa chuẩn 3D Donghua Unreal Engine Metahuman.
        - Khóa ảnh mỏ neo tương ứng.
        - Khóa trang phục, cảnh giới và vũ khí đúng chương đó.
        """
        char_snapshots = {}
        anchor_files = []
        visual_descriptors = []

        for name in character_names:
            snap = self.get_character_snapshot(name, chapter_num)
            if "error" not in snap:
                char_snapshots[name] = snap
                if snap.get("anchor_path") and snap.get("exists_on_disk"):
                    anchor_files.append(snap["anchor_path"])
                
                # Tổng hợp mô tả trang phục & cảnh giới
                states = snap.get("states", {})
                outfit = states.get("OUTFIT", {}).get("value", {})
                realm = states.get("REALM", {}).get("value", {})
                
                desc_parts = [f"Character {name}"]
                if outfit:
                    desc_parts.append(f"wearing {outfit.get('robe', '')}")
                if realm:
                    desc_parts.append(f"at cultivation tier {realm.get('tier', '')}")
                visual_descriptors.append(", ".join(desc_parts))

        # Tiên đề áp dụng
        axioms = self.evaluate_axioms(chapter_num)
        axiom_cues = [ax["inference"].get("visual_cue", "") for ax in axioms if "visual_cue" in ax["inference"]]

        prompt_prefix = (
            "Masterpiece 3D CGI Donghua style, Unreal Engine 5.5 render, Metahuman ultra-realistic details, "
            "subsurface scattering skin, ray-traced cinematic lighting, 8k textures. "
        )
        scene_context = ". ".join(visual_descriptors) + ". " + ". ".join(axiom_cues)

        return {
            "chapter_num": chapter_num,
            "style_prompt_prefix": prompt_prefix,
            "scene_lore_context": scene_context,
            "required_anchor_paths": anchor_files,
            "snapshots": char_snapshots
        }

    # ------------------------------------------------------------------
    # PRODUCTION Q&A: toàn văn FTS5 + Graph -> gói bằng chứng cho AGY (không LLM, không proxy)
    # ------------------------------------------------------------------
    def ingest_novel(self, force: bool = False, chunk_chars: int = 900) -> Dict[str, Any]:
        """Nạp toàn văn 3.094 chương (novel_index.db + file .txt) vào bảng FTS5 `kg_text_fts`."""
        conn = self._get_connection()
        cur = conn.cursor()
        cur.execute("""CREATE VIRTUAL TABLE IF NOT EXISTS kg_text_fts USING fts5(
            content, title UNINDEXED, chapter UNINDEXED, chunk UNINDEXED,
            tokenize = 'unicode61 remove_diacritics 2')""")
        existing = cur.execute("SELECT count(*) FROM kg_text_fts").fetchone()[0]
        if existing and not force:
            return {"status": "SKIPPED (đã nạp, dùng --force để nạp lại)", "chunks": existing}
        if force:
            cur.execute("DELETE FROM kg_text_fts")
        t0 = time.perf_counter()
        with open(NOVEL_TXT, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()  # text mode: khớp offset ký tự của novel_index.db (đã kiểm chứng)
        idx = sqlite3.connect(NOVEL_INDEX_DB)
        rows = idx.execute("SELECT chapter_num, title, start_offset, end_offset FROM chapters ORDER BY id").fetchall()
        idx.close()
        n_chunks, n_chars = 0, 0
        batch: List[Tuple[Any, ...]] = []
        for chap, title, s, e in rows:
            body = text[s:e].strip()
            title = (title or "").strip()
            buf, ck = "", 0
            for para in body.split("\n"):
                para = para.strip()
                if not para or para == title:
                    continue
                buf = (buf + " " + para).strip()
                if len(buf) >= chunk_chars:
                    batch.append((buf, title, chap, ck)); ck += 1; n_chars += len(buf); buf = ""
            if buf:
                batch.append((buf, title, chap, ck)); n_chars += len(buf)
            if len(batch) >= 2000:
                cur.executemany("INSERT INTO kg_text_fts(content,title,chapter,chunk) VALUES (?,?,?,?)", batch)
                n_chunks += len(batch); batch = []
        if batch:
            cur.executemany("INSERT INTO kg_text_fts(content,title,chapter,chunk) VALUES (?,?,?,?)", batch)
            n_chunks += len(batch)
        conn.commit()
        cur.execute("INSERT INTO kg_text_fts(kg_text_fts) VALUES('optimize')")
        conn.commit()
        return {"status": "OK", "chapters": len(rows), "chunks": n_chunks, "chars": n_chars,
                "seconds": round(time.perf_counter() - t0, 2)}

    def stats(self) -> Dict[str, Any]:
        cur = self._get_connection().cursor()
        out: Dict[str, Any] = {t: cur.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
                               for t in ("kg_nodes", "kg_edges", "kg_states", "kg_axioms")}
        try:
            out["fts_chunks"] = cur.execute("SELECT count(*) FROM kg_text_fts").fetchone()[0]
            out["fts_chapters"] = cur.execute("SELECT count(DISTINCT chapter) FROM kg_text_fts").fetchone()[0]
        except sqlite3.OperationalError:
            out["fts_chunks"] = 0
            out["fts_chapters"] = 0
        out["db_size_mb"] = round(os.path.getsize(self.db_path) / 1048576, 1)
        return out

    def find_entities(self, question: str) -> List[str]:
        """Tìm thực thể trong kg_nodes được nhắc trong câu hỏi (khớp cả không dấu & alias)."""
        fq = _fold(question)
        found = []
        for r in self._get_connection().execute("SELECT name, alias FROM kg_nodes"):
            names = [r["name"]] + [a.strip() for a in (r["alias"] or "").split(",") if a.strip()]
            if any(_fold(n) in fq for n in names):
                found.append(r["name"])
        return found

    def search_text(self, question: str, k: int = 8, max_chapter: Optional[int] = None,
                    entities: Optional[List[str]] = None) -> List[Dict[str, Any]]:
        """BM25 trên toàn văn. Hiểu 'chương N' (khóa đúng chương), bỏ tên thực thể phổ biến khỏi truy vấn
        khi còn từ khóa khác (tránh lấn át), lọc chống spoil theo max_chapter."""
        m = re.search(r"ch[uư][oơ]ng\s*(\d{1,4})", _fold(question))
        only_chapter = int(m.group(1)) if m else None
        q_clean = re.sub(r"(?i)ch[uư][oơ]ng\s*\d{1,4}", " ", question)
        ent_words = {_fold(w) for e in (entities or []) for w in e.split()}
        toks = [t for t in re.findall(r"\w+", q_clean, flags=re.UNICODE)
                if _fold(t) not in _STOPWORDS and len(t) > 1 and not t.isdigit()]
        content_toks = [t for t in toks if _fold(t) not in ent_words]
        base = content_toks if content_toks else toks
        bigrams = [f'"{a} {b}"' for a, b in zip(base, base[1:])]
        unigrams = [f'"{t}"' for t in base]
        ent_phr = [f'"{e}"' for e in (entities or [])]

        def run(match: str, limit: int) -> List[sqlite3.Row]:
            sql = ("SELECT chapter, title, chunk, content, bm25(kg_text_fts) AS score FROM kg_text_fts "
                   "WHERE kg_text_fts MATCH ? ")
            args: List[Any] = [match]
            if only_chapter is not None:
                sql += "AND CAST(chapter AS INTEGER) = ? "
                args.append(only_chapter)
            elif max_chapter is not None:
                sql += "AND CAST(chapter AS INTEGER) <= ? "
                args.append(int(max_chapter))
            sql += "ORDER BY score LIMIT ?"
            args.append(limit)
            try:
                return self._get_connection().execute(sql, args).fetchall()
            except sqlite3.OperationalError:
                return []

        rows: List[sqlite3.Row] = []
        if bigrams:
            rows = run(" OR ".join(dict.fromkeys(bigrams)), k)
        if len(rows) < k and unigrams:
            seen = {(int(r["chapter"]), r["chunk"]) for r in rows}
            for r in run(" OR ".join(dict.fromkeys(unigrams)), k * 2):
                if (int(r["chapter"]), r["chunk"]) not in seen and len(rows) < k:
                    rows.append(r)
        if not rows and ent_phr:
            rows = run(" OR ".join(ent_phr), k)
        if not rows and only_chapter is not None:  # hỏi chung về 1 chương: lấy các đoạn đầu chương
            try:
                rows = self._get_connection().execute(
                    "SELECT chapter, title, chunk, content, 0.0 AS score FROM kg_text_fts "
                    "WHERE CAST(chapter AS INTEGER) = ? ORDER BY CAST(chunk AS INTEGER) LIMIT ?",
                    (only_chapter, k)).fetchall()
            except sqlite3.OperationalError:
                rows = []
        return [{"chapter": int(r["chapter"]), "title": r["title"], "chunk": r["chunk"],
                 "text": r["content"], "score": round(r["score"], 3)} for r in rows]


    def _graph_context(self, entities: List[str], chapter: int) -> str:
        lines: List[str] = []
        for name in entities[:4]:
            snap = self.get_character_snapshot(name, chapter)
            if "error" in snap:
                continue
            st = {k: v["value"] for k, v in snap.get("states", {}).items()}
            lines.append(f"[{name} @Ch.{chapter}] trạng thái: {json.dumps(st, ensure_ascii=False)}")
            for h in self.recursive_multi_hop_query(name, chapter, max_depth=2)[:8]:
                lines.append(f"  - {h['path']}")
        for ax in self.evaluate_axioms(chapter)[:4]:
            lines.append(f"[Tiên đề {ax['school']}] {ax['title']}: {ax['desc']}")
        return "\n".join(lines)

    def ask(self, question: str, max_chapter: Optional[int] = None, model: str = DEFAULT_MODEL,
            use_llm: bool = False, k: int = 10, lock: Optional[threading.Lock] = None) -> Dict[str, Any]:
        """Hỏi đáp KHÔNG LLM: ủy quyền cho trach_nhat_memory.NovelMemory (Graph + FTS5 + RRF) và trả về gói bằng chứng
        có trích dẫn chương. AGY (Antigravity) là bộ não đọc bằng chứng và trả lời. Tham số model/use_llm giữ để tương thích,
        bị bỏ qua — module không còn phụ thuộc proxy/crewai."""
        from trach_nhat_memory import get_memory
        t0 = time.perf_counter()
        ctx_lock = lock if lock is not None else threading.Lock()
        with ctx_lock:
            pack = get_memory().context(question, max_chapter=max_chapter, k=k)
        sources = [{"chapter": p["chapter"], "title": p["title"], "snippet": p["text"][:200]} for p in pack["passages"]]
        return {"question": question, "answer": pack["markdown"], "entities": [e.get("name") for e in pack["entities"]],
                "sources": sources, "max_chapter": max_chapter, "model": "none (AGY-native evidence pack)",
                "retrieval_ms": pack["retrieval_ms"], "elapsed_ms": round((time.perf_counter() - t0) * 1000, 1)}


    def benchmark_latency(self, n_queries: int = 1000) -> Dict[str, Any]:
        """Đo lường hiệu năng thực tế của CSDL SQLite trên 1.000 truy vấn liên tiếp."""
        # 1. Warm-up
        self.get_character_snapshot("Hứa Ứng", 401)
        self.recursive_multi_hop_query("Hứa Ứng", 401, max_depth=2)

        # 2. Benchmark Snapshot Query
        t0 = time.perf_counter()
        for i in range(n_queries):
            ch = 350 + (i % 100)
            self.get_character_snapshot("Hứa Ứng", ch)
        snap_time = time.perf_counter() - t0
        avg_snap_ms = (snap_time / n_queries) * 1000

        # 3. Benchmark Recursive Multi-Hop Query
        t1 = time.perf_counter()
        for i in range(n_queries):
            ch = 350 + (i % 100)
            self.recursive_multi_hop_query("Hứa Ứng", ch, max_depth=2)
        hop_time = time.perf_counter() - t1
        avg_hop_ms = (hop_time / n_queries) * 1000

        db_size_bytes = os.path.getsize(self.db_path) if os.path.exists(self.db_path) else 0

        return {
            "n_iterations": n_queries,
            "snapshot_query_avg_ms": round(avg_snap_ms, 3),
            "multi_hop_query_avg_ms": round(avg_hop_ms, 3),
            "throughput_queries_per_sec": int(n_queries / snap_time),
            "db_size_kb": round(db_size_bytes / 1024, 2),
            "cost_per_query_vnd": 0,
            "latency_verdict": "PASS (< 2.0ms)" if avg_snap_ms < 2.0 else "SUB-OPTIMAL"
        }


_CHAT_HTML = """<!doctype html><html lang="vi"><meta charset="utf-8"><title>Trạch Nhật Phi Thăng - Graph Q&A</title>
<style>body{font-family:system-ui;max-width:860px;margin:24px auto;padding:0 12px;background:#111;color:#eee}
#log div{margin:10px 0;padding:10px;border-radius:8px;white-space:pre-wrap}.q{background:#223}.a{background:#232}
input{width:78%;padding:10px;border-radius:6px;border:0}button{padding:10px 16px}</style>
<h2>Trạch Nhật Phi Thăng — Graph + FTS5 Q&amp;A</h2><div id="log"></div>
<p><input id="q" placeholder="Hỏi về truyện..." autofocus><button onclick="ask()">Hỏi</button></p>
<script>
const q=document.getElementById('q');q.addEventListener('keydown',e=>{if(e.key==='Enter')ask()});
async function ask(){const t=q.value.trim();if(!t)return;q.value='';
const log=document.getElementById('log');log.insertAdjacentHTML('beforeend','<div class="q"></div>');log.lastChild.textContent='❓ '+t;
log.insertAdjacentHTML('beforeend','<div class="a">…</div>');const a=log.lastChild;
try{const r=await fetch('/ask',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question:t})});
const j=await r.json();a.textContent=j.answer+'\\n\\n📚 Nguồn: '+(j.sources||[]).map(s=>'Ch.'+s.chapter).join(', ')+'  ['+j.elapsed_ms+' ms]';}
catch(e){a.textContent='Lỗi: '+e}}
</script></html>"""


def _print_answer(res: Dict[str, Any]) -> None:
    print("\n" + res["answer"])
    print("\n📚 Nguồn: " + (", ".join(f"Ch.{s['chapter']} ({s['title']})" for s in res["sources"]) or "(không có)"))
    print(f"⏱  retrieval {res['retrieval_ms']} ms | total {res['elapsed_ms']} ms | model {res['model']}\n")


def serve(engine: "TrachNhatMasterGraph", port: int, model: str) -> None:
    """HTTP server production: GET / (UI), GET /health, POST /ask {question, max_chapter?}."""
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    lock = threading.Lock()

    class H(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json; charset=utf-8"):
            data = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, fmt, *args):
            sys.stderr.write("[serve] " + (fmt % args) + "\n")

        def do_GET(self):
            if self.path == "/health":
                with lock:
                    st = engine.stats()
                self._send(200, json.dumps({"status": "ok", "pid": os.getpid(), **st}, ensure_ascii=False))
            elif self.path in ("/", "/index.html"):
                self._send(200, _CHAT_HTML, "text/html; charset=utf-8")
            else:
                self._send(404, json.dumps({"error": "not found"}))

        def do_POST(self):
            if self.path != "/ask":
                return self._send(404, json.dumps({"error": "not found"}))
            try:
                n = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(n).decode("utf-8") or "{}")
                question = (body.get("question") or "").strip()
                if not question:
                    return self._send(400, json.dumps({"error": "empty question"}))
                res = engine.ask(question, max_chapter=body.get("max_chapter"), model=body.get("model", model), lock=lock)
                self._send(200, json.dumps(res, ensure_ascii=False))
            except Exception as ex:  # noqa: BLE001
                self._send(500, json.dumps({"error": str(ex)}, ensure_ascii=False))

    httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"🚀 Q&A server LISTEN http://127.0.0.1:{port}  (PID {os.getpid()}, model {model})", flush=True)
    httpd.serve_forever()


def main() -> None:
    ap = argparse.ArgumentParser(description="Trạch Nhật Phi Thăng — Graph-Enhanced SQLite Q&A (production)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ingest", help="Nạp toàn văn 3.094 chương vào FTS5")
    p.add_argument("--force", action="store_true")
    sub.add_parser("stats", help="Thống kê CSDL")
    p = sub.add_parser("ask", help="Hỏi 1 câu")
    p.add_argument("question")
    p.add_argument("--max-chapter", type=int, default=None, help="Chống spoil: chỉ dùng tới chương N")
    p.add_argument("--model", default=DEFAULT_MODEL)
    p.add_argument("--no-llm", action="store_true", help="Chỉ truy xuất, không gọi LLM")
    p = sub.add_parser("chat", help="Hỏi đáp tương tác")
    p.add_argument("--max-chapter", type=int, default=None)
    p.add_argument("--model", default=DEFAULT_MODEL)
    p = sub.add_parser("serve", help="HTTP server hỏi đáp")
    p.add_argument("--port", type=int, default=18090)
    p.add_argument("--model", default=DEFAULT_MODEL)
    a = ap.parse_args()

    engine = TrachNhatMasterGraph()
    if a.cmd == "ingest":
        print(json.dumps(engine.ingest_novel(force=a.force), ensure_ascii=False, indent=2))
    elif a.cmd == "stats":
        print(json.dumps(engine.stats(), ensure_ascii=False, indent=2))
    elif a.cmd == "ask":
        _print_answer(engine.ask(a.question, max_chapter=a.max_chapter, model=a.model, use_llm=not a.no_llm))
    elif a.cmd == "chat":
        print("💬 Hỏi đáp Trạch Nhật Phi Thăng (gõ 'exit' để thoát)")
        while True:
            try:
                q = input("\n❓ > ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if q.lower() in ("exit", "quit", ""):
                if q:
                    break
                continue
            _print_answer(engine.ask(q, max_chapter=a.max_chapter, model=a.model))
    elif a.cmd == "serve":
        serve(engine, a.port, a.model)


if __name__ == "__main__":
    main()

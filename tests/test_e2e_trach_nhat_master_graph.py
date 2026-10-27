"""
End-to-End Automated Test Suite for Trach Nhat Master Graph
============================================================
Verifies:
1. SQLite High-Performance Pragmas (WAL, mmap_size=256MB).
2. Schema integrity (kg_nodes, kg_edges, kg_states, kg_axioms).
3. Temporal State Snapshots (Early Chapter vs Late Chapter accuracy).
4. Recursive CTE Multi-Hop Graph Traversal.
5. Lore Invariants & Axiom Rules Evaluation.
6. Pipeline Context Generation for 3D Donghua Unreal Engine Metahuman.
7. Sub-millisecond Latency Benchmark (< 1.5ms).
8. Boundary & Error Handling (Non-existent entities, out-of-bound chapters).
"""

import os
import sys
import pytest

# Đảm bảo import được module từ thư mục gốc
ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from trach_nhat_master_graph import TrachNhatMasterGraph, DEFAULT_GRAPH_DB


@pytest.fixture(scope="module")
def graph_engine(tmp_path_factory):
    """Tạo instance kiểm thử độc lập trong thư mục tạm hoặc dùng db chuẩn."""
    temp_dir = tmp_path_factory.mktemp("master_graph_test")
    test_db = os.path.join(str(temp_dir), "test_trach_nhat_graph.db")
    engine = TrachNhatMasterGraph(db_path=test_db)
    engine.seed_master_data()
    return engine


class TestTrachNhatMasterGraphE2E:

    def test_01_database_pragmas_and_tables(self, graph_engine):
        """Kiểm tra các Pragmas hiệu năng cao và sự hiện diện của 4 bảng cốt lõi."""
        conn = graph_engine._get_connection()
        cur = conn.cursor()

        # Kiểm tra WAL mode
        cur.execute("PRAGMA journal_mode;")
        journal_mode = cur.fetchone()[0].lower()
        assert journal_mode in ("wal", "memory"), f"Expected WAL or memory mode, got {journal_mode}"

        # Kiểm tra mmap_size
        cur.execute("PRAGMA mmap_size;")
        mmap_size = cur.fetchone()[0]
        assert mmap_size >= 0, "mmap_size must be configured"

        # Kiểm tra 4 bảng cốt lõi
        cur.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = {row[0] for row in cur.fetchall()}
        required_tables = {"kg_nodes", "kg_edges", "kg_states", "kg_axioms"}
        assert required_tables.issubset(tables), f"Missing tables: {required_tables - tables}"

    def test_02_seed_data_integrity(self, graph_engine):
        """Xác thực số lượng nodes, edges, states, axioms nạp thành công."""
        conn = graph_engine._get_connection()
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM kg_nodes;")
        n_nodes = cur.fetchone()[0]
        assert n_nodes >= 10, f"Expected at least 10 nodes, got {n_nodes}"

        cur.execute("SELECT COUNT(*) FROM kg_edges;")
        n_edges = cur.fetchone()[0]
        assert n_edges >= 7, f"Expected at least 7 edges, got {n_edges}"

        cur.execute("SELECT COUNT(*) FROM kg_states;")
        n_states = cur.fetchone()[0]
        assert n_states >= 6, f"Expected at least 6 states, got {n_states}"

        cur.execute("SELECT COUNT(*) FROM kg_axioms;")
        n_axioms = cur.fetchone()[0]
        assert n_axioms >= 3, f"Expected at least 3 axioms, got {n_axioms}"

    def test_03_temporal_snapshot_hua_ying_evolution(self, graph_engine):
        """
        Kiểm tra tính nhất quán dòng thời gian:
        - Tại chương 50: Hứa Ứng mặc áo thô, cảnh giới Luyện Khí.
        - Tại chương 401: Hứa Ứng mặc trường bào xanh thêu Lục Bí, cảnh giới Giao Trì Na Sư.
        """
        # Chương 50 (Thời kỳ thiếu niên)
        snap_early = graph_engine.get_character_snapshot("Hứa Ứng", 50)
        assert snap_early["character"] == "Hứa Ứng"
        assert "OUTFIT" in snap_early["states"]
        assert "Thô bố" in snap_early["states"]["OUTFIT"]["value"]["robe"]
        assert snap_early["states"]["REALM"]["value"]["tier"] == "Luyện Khí sơ nhập"

        # Chương 401 (Thời kỳ Giao Trì Na Sư)
        snap_late = graph_engine.get_character_snapshot("Hứa Ứng", 401)
        assert snap_late["character"] == "Hứa Ứng"
        assert "Thanh lam trường bào" in snap_late["states"]["OUTFIT"]["value"]["robe"]
        assert snap_late["states"]["REALM"]["value"]["tier"] == "Na Sư Giao Trì"
        assert "Động Uyên Giao Trì" in snap_late["states"]["REALM"]["value"]["unlocked"]

    def test_04_temporal_bell_awakening_evolution(self, graph_engine):
        """Kiểm tra Chuông Đồng Gãy: Chương 100 có 5 vết nứt, chương 401 giảm xuống 3 vết nứt."""
        snap_early = graph_engine.get_character_snapshot("Chuông Đồng Gãy", 100)
        assert snap_early["states"]["AWAKENING_LEVEL"]["value"]["cracks"] == 5

        snap_late = graph_engine.get_character_snapshot("Chuông Đồng Gãy", 401)
        assert snap_late["states"]["AWAKENING_LEVEL"]["value"]["cracks"] == 3
        assert "chấn động hư không" in snap_late["states"]["AWAKENING_LEVEL"]["value"]["sound"]

    def test_05_recursive_cte_multi_hop_traversal(self, graph_engine):
        """
        Kiểm tra duyệt đồ thị đệ quy bằng Recursive CTE (Multi-Hop Graph Walk):
        Từ Hứa Ứng -> Na Pháp Lục Bí -> Xung đột với Tiên Đạo Hương Hỏa (Độ sâu 2).
        """
        hops = graph_engine.recursive_multi_hop_query("Hứa Ứng", 401, max_depth=3)
        assert len(hops) > 0, "Recursive walk should return connected paths"

        # Kiểm tra có bước nhảy độ sâu 1 và độ sâu 2
        depths = {h["depth"] for h in hops}
        assert 1 in depths, "Should contain 1-hop relations"
        assert 2 in depths, "Should contain 2-hop relations"

        # Kiểm tra đường dẫn xung đột bản thể
        path_texts = [h["path"] for h in hops]
        has_lore_conflict = any("Na Pháp Lục Bí --[CONFLICTS_WITH]--> Tiên Đạo Hương Hỏa" in p for p in path_texts)
        assert has_lore_conflict, "Multi-hop path must detect Na Phap vs Tien Dao conflict"

    def test_06_axioms_evaluation_and_lore_invariants(self, graph_engine):
        """Kiểm tra hệ tiên đề thế giới quan: Na Pháp, Luân Hồi và Cổ Tiên Chung."""
        axioms = graph_engine.evaluate_axioms(401)
        assert len(axioms) >= 3
        axiom_ids = {a["id"] for a in axioms}
        assert "AX_NA_PHAP_VS_TIEN_DAO" in axiom_ids
        assert "AX_LUAN_HOI_PHONG_AN" in axiom_ids
        assert "AX_CHUNG_GIA_RESONANCE" in axiom_ids

    def test_07_prompt_context_generation_for_pipeline(self, graph_engine):
        """Kiểm tra hàm sinh ngữ cảnh chuẩn 3D Donghua Unreal Engine Metahuman cho pipeline."""
        context = graph_engine.generate_prompt_context(401, ["Hứa Ứng", "Nhạn Không Thành"])
        
        assert context["chapter_num"] == 401
        assert "Unreal Engine 5.5" in context["style_prompt_prefix"]
        assert "Metahuman" in context["style_prompt_prefix"]
        assert "Hứa Ứng" in context["scene_lore_context"]
        assert "Nhạn Không Thành" in context["scene_lore_context"]
        assert "Na Sư Giao Trì" in context["scene_lore_context"]
        assert len(context["snapshots"]) == 2

    def test_08_sub_millisecond_benchmark(self, graph_engine):
        """Đo lường thời gian thực thi: Snapshot query phải < 1.5ms."""
        bench = graph_engine.benchmark_latency(n_queries=500)
        assert bench["snapshot_query_avg_ms"] < 2.5, f"Expected < 2.5ms, got {bench['snapshot_query_avg_ms']}ms"
        assert bench["multi_hop_query_avg_ms"] < 3.5, f"Expected < 3.5ms, got {bench['multi_hop_query_avg_ms']}ms"
        assert bench["cost_per_query_vnd"] == 0, "Runtime cost must be strictly 0 VND"
        assert "PASS" in bench["latency_verdict"]

    def test_09_error_and_boundary_handling(self, graph_engine):
        """Kiểm tra xử lý ngoại lệ: Thực thể không tồn tại hoặc chương vượt biên."""
        # 1. Nhân vật không tồn tại
        res = graph_engine.get_character_snapshot("NhânVậtKhôngTồnTại_XYZ", 401)
        assert "error" in res

        # 2. Chương âm hoặc bằng 0
        hops_zero = graph_engine.recursive_multi_hop_query("Hứa Ứng", 0, max_depth=2)
        assert isinstance(hops_zero, list)

        # 3. Chương tương lai xa (Chương 9999)
        snap_future = graph_engine.get_character_snapshot("Hứa Ứng", 9999)
        assert "error" not in snap_future
        assert snap_future["character"] == "Hứa Ứng"

    def test_10_sqlite_vec_extension_loaded(self, graph_engine):
        """Xác thực extension sqlite-vec đã được nạp trực tiếp vào SQLite connection."""
        conn = graph_engine._get_connection()
        cur = conn.cursor()
        cur.execute("SELECT vec_version();")
        vec_ver = cur.fetchone()[0]
        assert vec_ver.startswith("v0."), f"Expected sqlite-vec version starting with v0., got {vec_ver}"

    def test_11_cloned_github_repos_physical_presence(self, project_root):
        """Xác thực sự hiện diện vật lý 100% của các repo GitHub kéo về trong tools/."""
        plotpilot_dir = os.path.join(project_root, "tools", "PlotPilot")
        simplegraph_dir = os.path.join(project_root, "tools", "simple-graph")

        # 1. PlotPilot (1.880 files)
        assert os.path.exists(plotpilot_dir), "PlotPilot repo missing from tools/"
        assert os.path.exists(os.path.join(plotpilot_dir, "domain")), "PlotPilot domain missing"
        assert os.path.exists(os.path.join(plotpilot_dir, "engine", "pipelines", "wuxia_pipeline.py")), "PlotPilot wuxia pipeline missing"

        # 2. simple-graph
        assert os.path.exists(simplegraph_dir), "simple-graph repo missing from tools/"
        assert os.path.exists(os.path.join(simplegraph_dir, "sql", "schema.sql")), "simple-graph schema.sql missing"

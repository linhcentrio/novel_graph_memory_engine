"""
trach_nhat_memory.py
====================
GRAPH MEMORY RAG cho AGY (Antigravity) — tiểu thuyết "Trạch Nhật Phi Thăng" (3.094 chương).

Nguyên tắc: AGY là bộ não suy luận. Module này KHÔNG gọi LLM; nó trả về "gói bằng chứng" (evidence pack)
có trích dẫn chương để AGY tự đọc và trả lời. 100% cục bộ, in-process SQLite (WAL + mmap + FTS5).

Tầng trí nhớ (trach_nhat_master_graph.db):
  L0  kg_text_fts          : toàn văn 17.244 đoạn (~900 ký tự), BM25, bỏ dấu (unicode61 remove_diacritics 2)
  L1  kg_nodes/kg_mentions : 1.500+ thực thể tên riêng + số lần xuất hiện theo từng chương (timeline)
  L2  kg_edges             : CO_OCCURS (đồng xuất hiện có trọng số, chương đầu tiên) + quan hệ ngữ nghĩa (source='agy')
  L3  kg_states            : trạng thái theo thời gian (cảnh giới/thân phận/vị trí...) do AGY bổ sung
  L4  kg_episodes + kg_summary_fts : 1.038 hồi từ tiêu đề chương + tóm tắt chương/arc/book (khi có)

API chính (dùng qua MCP server `trach_nhat_mcp_server.py` hoặc CLI):
  context(question, max_chapter=None)  -> gói bằng chứng markdown (thực thể + quan hệ + đoạn văn + hồi)
  search(query, k, chapter_from, chapter_to)
  entity(name, max_chapter=None)       -> thẻ thực thể: xuất hiện đầu/cuối, số chương, quan hệ mạnh nhất
  timeline(name, chapter_from, chapter_to)
  relation(a, b)                       -> các chương hai thực thể cùng xuất hiện + đoạn văn bằng chứng
  read_chapter(n, max_chars)           -> nguyên văn chương
  episodes(chapter_from, chapter_to)   -> danh sách hồi (tiêu đề) theo dải chương
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.abspath(__file__))
GRAPH_DB = os.path.join(ROOT, "trach_nhat_master_graph.db")
INDEX_DB = os.path.join(ROOT, "novel_index.db")
NOVEL_TXT = os.path.join(ROOT, "Trạch Nhật Phi Thăng - Trạch Trư.txt")
LAST_CHAPTER = 3093

_STOP = set("""la va cua co khong nao gi the nhu o trong cho voi mot nhung cac duoc da se khi ai sao tai vi bi den tu ra vao len
xuong hay hoac thi ma nay do kia ay no de di lai rat cung con nhieu bao chuong truyen biet hoi ve nguoi ten gia tri
y han nang ta nguoi minh ho chung bon lam gap luc sau truoc nhat dau cuoi tung nhau dieu viec cach the nao vay
""".split())
_GLOBAL_HINTS = ("ket cuc", "cuoi cung", "cuoi truyen", "ket thuc", "toan bo", "tom tat", "hanh trinh", "qua trinh",
                 "liet ke", "nhung ai", "bao nhieu", "cac giai doan", "tong quan", "dien bien")
_ORIGIN_HINTS = ("xuat than", "ban dau", "lan dau", "dau tien", "nguon goc", "lai lich", "khoi dau", "gom nhung",
                 " gom ", "la gi", "la ai", "goc gac", "que quan", "thuo nho", "luc dau")


def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").replace("đ", "d").replace("Đ", "D"))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()


def _vfold(s: str) -> str:
    """Chuẩn hóa giống tokenizer FTS5 unicode61 remove_diacritics 2 (bỏ dấu, giữ 'đ')."""
    s = unicodedata.normalize("NFD", (s or "").lower())
    return unicodedata.normalize("NFC", "".join(ch for ch in s if unicodedata.category(ch) != "Mn")).strip()


def _fts_phrase(s: str) -> str:
    return '"' + re.sub(r'["]', " ", s).strip() + '"'


class NovelMemory:
    def __init__(self, db_path: str = GRAPH_DB):
        self.db_path = db_path
        self.con = sqlite3.connect(db_path, timeout=30, check_same_thread=False)
        self.con.row_factory = sqlite3.Row
        for p in ("PRAGMA journal_mode = WAL", "PRAGMA mmap_size = 268435456", "PRAGMA cache_size = -64000",
                  "PRAGMA temp_store = MEMORY", "PRAGMA query_only = 0"):
            self.con.execute(p)
        self.con.execute("CREATE VIRTUAL TABLE IF NOT EXISTS kg_text_vocab USING fts5vocab(kg_text_fts, 'row')")
        self._load_entity_index()
        self._chapter_titles = {r[0]: r[1] for r in self.con.execute(
            "SELECT DISTINCT CAST(chapter AS INTEGER), title FROM kg_text_fts")}

    # ------------------------------------------------------------------ entity linking
    def _load_entity_index(self) -> None:
        self.ent_by_key: Dict[str, int] = {}
        self.ent_info: Dict[int, sqlite3.Row] = {}
        rows = self.con.execute("SELECT node_id, name, alias, node_type, first_appearance_chapter, metadata, source FROM kg_nodes").fetchall()
        # ưu tiên node có nhiều mention hơn khi trùng khóa
        mcount = {r[0]: r[1] for r in self.con.execute("SELECT node_id, sum(count) FROM kg_mentions GROUP BY node_id")}
        for r in sorted(rows, key=lambda r: mcount.get(r["node_id"], 0)):
            self.ent_info[r["node_id"]] = r
            for nm in [r["name"]] + [a for a in re.split(r"[/,]", r["alias"] or "") if a.strip()]:
                k = fold(nm)
                if k and len(k) >= 3:
                    self.ent_by_key[k] = r["node_id"]
        self.mcount = mcount
        self.max_key_words = max((len(k.split()) for k in self.ent_by_key), default=1)

    def link_entities(self, text: str) -> List[int]:
        """Nhận diện thực thể trong câu (khớp dài nhất trước, cả không dấu). Không khớp vượt qua dấu câu."""
        found: List[int] = []
        for seg in re.split(r"[,.;:!?()\[\]\"“”'\n]+", text or ""):
            words = fold(seg).split()
            i = 0
            while i < len(words):
                hit = None
                for n in range(min(self.max_key_words, len(words) - i), 1, -1):
                    k = " ".join(words[i:i + n])
                    if k in self.ent_by_key:
                        hit = (n, self.ent_by_key[k])
                        break
                if hit:
                    if hit[1] not in found:
                        found.append(hit[1])
                    i += hit[0]
                else:
                    i += 1
        return found

    def resolve(self, name: str) -> Optional[int]:
        k = fold(name)
        if k in self.ent_by_key:
            return self.ent_by_key[k]
        ids = self.link_entities(name)
        return ids[0] if ids else None

    # ------------------------------------------------------------------ L0 search
    @staticmethod
    def _chapter_scope(question: str) -> Tuple[Optional[int], Optional[int]]:
        f = fold(question)
        m = re.search(r"chuong\s*(\d{1,4})\s*(?:-|den|toi)\s*(\d{1,4})", f)
        if m:
            return int(m.group(1)), int(m.group(2))
        m = re.search(r"chuong\s*(\d{1,4})", f)
        if m:
            return int(m.group(1)), int(m.group(1))
        return None, None

    def _fts(self, match: str, k: int, lo: Optional[int], hi: Optional[int]) -> List[sqlite3.Row]:
        sql = ("SELECT CAST(chapter AS INTEGER) AS chapter, title, CAST(chunk AS INTEGER) AS chunk, content, "
               "bm25(kg_text_fts) AS score FROM kg_text_fts WHERE kg_text_fts MATCH ?")
        args: List[Any] = [match]
        if lo is not None:
            sql += " AND CAST(chapter AS INTEGER) >= ?"
            args.append(lo)
        if hi is not None:
            sql += " AND CAST(chapter AS INTEGER) <= ?"
            args.append(hi)
        sql += " ORDER BY score LIMIT ?"
        args.append(k)
        try:
            return self.con.execute(sql, args).fetchall()
        except sqlite3.OperationalError:
            return []

    def _keywords(self, question: str, entity_ids: List[int]) -> List[str]:
        q = re.sub(r"(?i)ch[uư][oơ]ng\s*\d{1,4}(\s*(-|đến|tới)\s*\d{1,4})?", " ", question)
        ent_words = set()
        for nid in entity_ids:
            info = self.ent_info[nid]
            for nm in [info["name"]] + [a for a in re.split(r"[/,]", info["alias"] or "") if a.strip()]:
                ent_words.update(fold(nm).split())
        toks = re.findall(r"[^\W\d_]+", q, flags=re.UNICODE)
        return [t for t in toks if fold(t) not in _STOP and fold(t) not in ent_words and len(t) > 1]

    def _df(self, term: str) -> int:
        """Số đoạn chứa term (cache) — IDF. Unigram: tra bảng fts5vocab; cụm: kiểm tra tồn tại rồi lấy min df các từ."""
        c = self.__dict__.setdefault("_df_cache", {})
        if term in c:
            return c[term]
        toks = [_vfold(t) for t in term.split() if t.strip()]
        dfs = []
        for t in toks:
            r = self.con.execute("SELECT doc FROM kg_text_vocab WHERE term=?", (t,)).fetchone()
            dfs.append(r[0] if r else 0)
        val = min(dfs) if dfs else 0
        if len(toks) > 1 and val > 0 and not self.con.execute(
                "SELECT 1 FROM kg_text_fts WHERE kg_text_fts MATCH ? LIMIT 1", (_fts_phrase(term),)).fetchone():
            val = 0
        c[term] = val
        return val

    def _phrases(self, question: str, entity_ids: List[int]) -> List[str]:
        """Bigram LIỀN KỀ thật trong câu hỏi (bỏ từ thuộc tên thực thể, bỏ cặp toàn stopword)."""
        q = re.sub(r"(?i)ch[uư][oơ]ng\s*\d{1,4}(\s*(-|đến|tới)\s*\d{1,4})?", " ", question)
        ent_words = set()
        for nid in entity_ids:
            info = self.ent_info[nid]
            for nm in [info["name"]] + [a for a in re.split(r"[/,]", info["alias"] or "") if a.strip()]:
                ent_words.update(fold(nm).split())
        out: List[str] = []
        for seg in re.split(r"[,.;:!?()\"“”\n]+", q):
            toks = re.findall(r"[^\W\d_]+", seg, flags=re.UNICODE)
            for a, b in zip(toks, toks[1:]):
                fa, fb = fold(a), fold(b)
                if fa in ent_words or fb in ent_words or (fa in _STOP and fb in _STOP):
                    continue
                ph = f"{a} {b}"
                if ph not in out:
                    out.append(ph)
        return out

    def _ent_expr(self, nid: int) -> str:
        """Biểu thức FTS5 cho thực thể kèm alias tiếng Việt (độ dài >= 3)."""
        info = self.ent_info[nid]
        names = [info["name"]] + [a.strip() for a in re.split(r"[/,]", info["alias"] or "") if a.strip()]
        valid = [n for n in names if len(n) >= 3 and not re.match(r"^[a-zA-Z\s]+$", n)]
        if not valid:
            valid = [info["name"]]
        if len(valid) == 1:
            return _fts_phrase(valid[0])
        return "(" + " OR ".join(_fts_phrase(v) for v in valid[:3]) + ")"

    def search(self, query: str, k: int = 8, chapter_from: Optional[int] = None, chapter_to: Optional[int] = None,
               entity_ids: Optional[List[int]] = None) -> List[Dict[str, Any]]:
        """Tìm đoạn văn gốc. Nhiều kế hoạch BM25 (thực thể hiếm cặp, thực thể AND cụm từ, từ hiếm AND, bigram liền kề,
        unigram, cửa sổ xuất hiện sớm) rồi hợp nhất bằng Weighted Reciprocal Rank Fusion."""
        ents = entity_ids if entity_ids is not None else self.link_entities(query)
        kws = self._keywords(query, ents)
        ent_q = [self._ent_expr(n) for n in ents[:3]]
        phr = self._phrases(query, ents)
        # chỉ giữ bigram thực sự tồn tại trong văn bản, ưu tiên hiếm
        phr = sorted([p for p in phr if 0 < self._df(p) < 4000], key=self._df)[:8]
        bigr = [_fts_phrase(p) for p in phr]
        uniq_kws = list(dict.fromkeys(kws))
        by_rarity = sorted([t for t in uniq_kws if self._df(t) > 0], key=self._df)
        unig = [_fts_phrase(t) for t in by_rarity]
        rare = [t for t in by_rarity if self._df(t) < 3000][:3]
        plans: List[Tuple[str, float, Optional[int], Optional[int]]] = []
        lo, hi = chapter_from, chapter_to

        # 1. Cặp thực thể hiếm (rất nhạy với câu hỏi có >= 2 thực thể cụ thể)
        if len(ents) >= 2:
            rare_first = sorted(ents, key=lambda n: self.mcount.get(n, 999999))
            p_rare = f"{self._ent_expr(rare_first[0])} AND {self._ent_expr(rare_first[1])}"
            if unig:
                plans.append((f"{p_rare} AND (" + " OR ".join(unig[:4]) + ")", 1.6, lo, hi))
            plans.append((p_rare, 1.3, lo, hi))

        if ent_q and (bigr or unig):
            plans.append((" AND ".join(ent_q) + " AND (" + " OR ".join(bigr or unig[:4]) + ")", 1.2, lo, hi))
            if len(ent_q) > 1:
                plans.append((" AND ".join(ent_q[:2]) + " AND (" + " OR ".join(unig[:4]) + ")", 1.1, lo, hi))
            plans.append((ent_q[0] + " AND (" + " OR ".join(bigr or unig[:4]) + ")", 1.0, lo, hi))
        if len(ent_q) >= 2:
            plans.append((" AND ".join(ent_q), 0.9, lo, hi))
        if len(rare) >= 2:
            plans.append((" AND ".join(_fts_phrase(t) for t in rare), 1.0, lo, hi))
            if ent_q:
                plans.append((ent_q[0] + " AND " + " AND ".join(_fts_phrase(t) for t in rare[:2]), 1.1, lo, hi))
        if bigr:
            plans.append((" OR ".join(bigr), 0.8, lo, hi))
        if ent_q:
            plans.append((" OR ".join(ent_q), 0.9, lo, hi))
        if unig:
            plans.append((" OR ".join(unig[:6]), 0.35, lo, hi))
        # câu hỏi nguồn gốc / định nghĩa -> cửa sổ quanh lần xuất hiện đầu tiên của thực thể chính
        fq = fold(query)
        if ents and any(h in fq for h in _ORIGIN_HINTS):
            m_first = self.con.execute("SELECT min(chapter) FROM kg_mentions WHERE node_id=?", (ents[0],)).fetchone()[0]
            cand = [c for c in [m_first, self.ent_info[ents[0]]["first_appearance_chapter"]] if c is not None and c > 0]
            first = min(cand) if cand else 1
            wlo, whi = max(lo or 1, first), min(hi or LAST_CHAPTER, first + 10)
            if unig:
                plans.append((ent_q[0] + " AND (" + " OR ".join(unig) + ")", 3.0, wlo, whi))
            plans.append((ent_q[0], 1.5, wlo, whi))
        fused: Dict[Tuple[int, int], Dict[str, Any]] = {}
        for match, w, plo, phi in plans:
            for rank, r in enumerate(self._fts(match, 30, plo, phi)):
                key = (r["chapter"], r["chunk"])
                d = fused.get(key)
                if d is None:
                    d = fused[key] = {"chapter": r["chapter"], "chunk": r["chunk"], "title": r["title"],
                                      "text": r["content"], "score": 0.0}
                d["score"] += w / (20 + rank)
        out = sorted(fused.values(), key=lambda d: -d["score"])[:k]
        for d in out:
            d["score"] = round(d["score"], 4)
        if not out and chapter_from is not None and chapter_from == chapter_to:
            for r in self.con.execute("SELECT CAST(chapter AS INTEGER) AS chapter, title, CAST(chunk AS INTEGER) AS chunk, content "
                                      "FROM kg_text_fts WHERE CAST(chapter AS INTEGER)=? ORDER BY CAST(chunk AS INTEGER) LIMIT ?",
                                      (chapter_from, k)):
                out.append({"chapter": r["chapter"], "chunk": r["chunk"], "title": r["title"], "text": r["content"], "score": 0})
        return out

    # ------------------------------------------------------------------ L1-L3 graph
    def entity(self, name_or_id: Any, max_chapter: Optional[int] = None, top: int = 12) -> Dict[str, Any]:
        nid = name_or_id if isinstance(name_or_id, int) else self.resolve(str(name_or_id))
        if nid is None:
            return {"error": f"không tìm thấy thực thể '{name_or_id}'"}
        info = self.ent_info.get(nid) or self.con.execute("SELECT * FROM kg_nodes WHERE node_id=?", (nid,)).fetchone()
        mc = max_chapter or LAST_CHAPTER
        span = self.con.execute("SELECT min(chapter), max(chapter), count(*), sum(count) FROM kg_mentions WHERE node_id=? AND chapter<=?",
                                (nid, mc)).fetchone()
        peak = self.con.execute("SELECT chapter, count FROM kg_mentions WHERE node_id=? AND chapter<=? ORDER BY count DESC LIMIT 6",
                                (nid, mc)).fetchall()
        co = self.con.execute(
            "SELECT n.name, e.weight, e.start_chapter FROM kg_edges e JOIN kg_nodes n ON n.node_id=e.target_node_id "
            "WHERE e.source_node_id=? AND e.relation_type='CO_OCCURS' AND e.start_chapter<=? ORDER BY e.weight DESC LIMIT ?",
            (nid, mc, top)).fetchall()
        sem = self.con.execute(
            "SELECT e.relation_type, n.name AS other, e.start_chapter, e.metadata, 'out' AS dir FROM kg_edges e "
            "JOIN kg_nodes n ON n.node_id=e.target_node_id WHERE e.source_node_id=? AND e.relation_type!='CO_OCCURS' AND e.start_chapter<=? "
            "UNION ALL SELECT e.relation_type, n.name, e.start_chapter, e.metadata, 'in' FROM kg_edges e "
            "JOIN kg_nodes n ON n.node_id=e.source_node_id WHERE e.target_node_id=? AND e.relation_type!='CO_OCCURS' AND e.start_chapter<=? "
            "ORDER BY 3 LIMIT 40", (nid, mc, nid, mc)).fetchall()
        states = self.con.execute(
            "SELECT state_type, description, chapter_start, chapter_end FROM kg_states WHERE node_id=? AND chapter_start<=? "
            "ORDER BY chapter_start", (nid, mc)).fetchall()
        meta = json.loads(info["metadata"]) if info["metadata"] else {}
        return {
            "id": nid, "name": info["name"], "type": info["node_type"], "alias": info["alias"], "source": info["source"],
            "first_chapter": span[0], "last_chapter": span[1], "chapters_present": span[2], "mentions": span[3],
            "verified_in_text": meta.get("verified_in_text", True), "descriptions": meta.get("descs", [])[:6],
            "peak_chapters": [(r[0], r[1]) for r in peak],
            "top_cooccurring": [(r[0], int(r[1]), r[2]) for r in co],
            "relations": [{"type": r[0], "other": r[1], "dir": r[4], "chapter": r[2],
                           "desc": (json.loads(r[3]) or {}).get("desc", "") if r[3] else ""} for r in sem],
            "states": [{"type": r[0], "value": r[1], "from": r[2], "to": r[3]} for r in states],
        }

    def timeline(self, name: str, chapter_from: int = 1, chapter_to: int = LAST_CHAPTER, buckets: int = 20) -> Dict[str, Any]:
        nid = self.resolve(name)
        if nid is None:
            return {"error": f"không tìm thấy thực thể '{name}'"}
        rows = self.con.execute("SELECT chapter, count FROM kg_mentions WHERE node_id=? AND chapter BETWEEN ? AND ? ORDER BY chapter",
                                (nid, chapter_from, chapter_to)).fetchall()
        size = max(1, (chapter_to - chapter_from + 1) // buckets)
        hist: Dict[int, int] = {}
        for ch, c in rows:
            b = chapter_from + ((ch - chapter_from) // size) * size
            hist[b] = hist.get(b, 0) + c
        eps = self.con.execute(
            "SELECT e.start_chapter, e.end_chapter, e.title, sum(m.count) AS c FROM kg_episodes e JOIN kg_mentions m "
            "ON m.chapter BETWEEN e.start_chapter AND e.end_chapter WHERE m.node_id=? AND e.start_chapter BETWEEN ? AND ? "
            "GROUP BY e.ep_id ORDER BY c DESC LIMIT 15", (nid, chapter_from, chapter_to)).fetchall()
        return {"name": self.ent_info[nid]["name"], "chapters_present": len(rows),
                "histogram": [(f"{b}-{b + size - 1}", c) for b, c in sorted(hist.items())],
                "key_episodes": [(f"Ch.{r[0]}-{r[1]}", r[2], r[3]) for r in sorted(eps, key=lambda r: r[0])]}

    def relation(self, a: str, b: str, k: int = 6) -> Dict[str, Any]:
        ia, ib = self.resolve(a), self.resolve(b)
        if ia is None or ib is None:
            return {"error": f"không tìm thấy: {a if ia is None else b}"}
        shared = self.con.execute(
            "SELECT m1.chapter, m1.count + m2.count AS c FROM kg_mentions m1 JOIN kg_mentions m2 ON m1.chapter=m2.chapter "
            "WHERE m1.node_id=? AND m2.node_id=? ORDER BY c DESC LIMIT 30", (ia, ib)).fetchall()
        edges = self.con.execute(
            "SELECT relation_type, start_chapter, weight, metadata, source FROM kg_edges WHERE (source_node_id=? AND target_node_id=?) "
            "OR (source_node_id=? AND target_node_id=?) ORDER BY start_chapter", (ia, ib, ib, ia)).fetchall()
        na, nb = self.ent_info[ia]["name"], self.ent_info[ib]["name"]
        passages = [dict(r) for r in self._fts(f"{_fts_phrase(na)} AND {_fts_phrase(nb)}", k, None, None)]
        return {"a": na, "b": nb, "shared_chapters_top": sorted(r[0] for r in shared),
                "first_shared_chapter": min((r[0] for r in shared), default=None),
                "edges": [{"type": e[0], "from_chapter": e[1], "weight": e[2], "source": e[4],
                           "desc": (json.loads(e[3]) or {}).get("desc", "") if e[3] else ""} for e in edges if e[0] != "CO_OCCURS"],
                "cooccur_chunks": int(next((e[2] for e in edges if e[0] == "CO_OCCURS"), 0)),
                "passages": [{"chapter": p["chapter"], "title": p["title"], "text": p["content"]} for p in passages]}

    # ------------------------------------------------------------------ L4 hierarchy
    def episodes(self, chapter_from: int = 1, chapter_to: int = LAST_CHAPTER) -> List[Dict[str, Any]]:
        return [{"ep": r[0], "chapters": f"{r[1]}-{r[2]}", "title": r[3]} for r in self.con.execute(
            "SELECT ep_id, start_chapter, end_chapter, title FROM kg_episodes WHERE end_chapter>=? AND start_chapter<=? ORDER BY start_chapter",
            (chapter_from, chapter_to))]

    def summaries(self, query: str, k: int = 6, max_chapter: Optional[int] = None) -> List[Dict[str, Any]]:
        toks = [t for t in re.findall(r"[^\W\d_]+", query) if fold(t) not in _STOP and len(t) > 1]
        if not toks:
            return []
        sql = ("SELECT content, level, ref, start_ch, end_ch, title, bm25(kg_summary_fts) s FROM kg_summary_fts "
               "WHERE kg_summary_fts MATCH ? AND level != 'episode'")
        args: List[Any] = [" OR ".join(_fts_phrase(t) for t in toks)]
        if max_chapter:
            sql += " AND CAST(end_ch AS INTEGER) <= ?"
            args.append(max_chapter)
        try:
            rows = self.con.execute(sql + " ORDER BY s LIMIT ?", args + [k]).fetchall()
        except sqlite3.OperationalError:
            return []
        return [{"level": r[1], "ref": r[2], "chapters": f"{r[3]}-{r[4]}", "title": r[5], "summary": r[0]} for r in rows]

    def book_summary(self) -> Optional[str]:
        r = self.con.execute("SELECT summary FROM kg_hier_summaries WHERE level='book' ORDER BY ref LIMIT 1").fetchone()
        return r[0] if r else None

    def read_chapter(self, n: int, max_chars: int = 12000) -> Dict[str, Any]:
        rows = self.con.execute("SELECT title, content FROM kg_text_fts WHERE CAST(chapter AS INTEGER)=? ORDER BY CAST(chunk AS INTEGER)",
                                (n,)).fetchall()
        if not rows:
            return {"error": f"không có chương {n}"}
        text = "\n".join(r[1] for r in rows)
        return {"chapter": n, "title": rows[0][0], "chars": len(text), "truncated": len(text) > max_chars, "text": text[:max_chars]}

    # ------------------------------------------------------------------ evidence pack
    def context(self, question: str, max_chapter: Optional[int] = None, k: int = 10) -> Dict[str, Any]:
        t0 = time.perf_counter()
        lo, hi = self._chapter_scope(question)
        if max_chapter:
            hi = min(hi or max_chapter, max_chapter)
        ents = self.link_entities(question)
        fq = fold(question)
        is_global = any(h in fq for h in _GLOBAL_HINTS)
        passages = self.search(question, k=k, chapter_from=lo, chapter_to=hi, entity_ids=ents)
        if is_global and any(h in fq for h in ("ket cuc", "cuoi cung", "cuoi truyen", "ket thuc")):
            end = hi or LAST_CHAPTER
            known = {(p["chapter"], p["chunk"]) for p in passages}
            for ch in range(max(1, end - 5), end + 1):
                best = self.search(question, k=1, chapter_from=ch, chapter_to=ch, entity_ids=ents)
                passages += [p for p in best if (p["chapter"], p["chunk"]) not in known]
        cards = [self.entity(n, max_chapter=hi, top=10) for n in ents[:4]]
        rel = self.relation(self.ent_info[ents[0]]["name"], self.ent_info[ents[1]]["name"], k=3) if len(ents) >= 2 else None
        summ = self.summaries(question, k=5, max_chapter=hi)
        chaps = sorted({p["chapter"] for p in passages})
        eps = []
        for ch in chaps[:12]:
            r = self.con.execute("SELECT start_chapter, end_chapter, title FROM kg_episodes WHERE ? BETWEEN start_chapter AND end_chapter",
                                 (ch,)).fetchone()
            if r and (r[0], r[1], r[2]) not in eps:
                eps.append((r[0], r[1], r[2]))
        pack = {"question": question, "scope": {"from": lo, "to": hi}, "global_question": is_global,
                "entities": cards, "pair_relation": rel, "summaries": summ,
                "book_summary": self.book_summary() if is_global else None,
                "episodes_of_hits": [{"chapters": f"{a}-{b}", "title": t} for a, b, t in eps],
                "passages": passages, "retrieval_ms": round((time.perf_counter() - t0) * 1000, 1)}
        pack["markdown"] = self.render(pack)
        return pack

    @staticmethod
    def render(p: Dict[str, Any], max_passage: int = 900) -> str:
        L = [f"# Graph Memory — bằng chứng cho: {p['question']}",
             f"_phạm vi chương: {p['scope']['from'] or 1}–{p['scope']['to'] or LAST_CHAPTER} | truy xuất {p['retrieval_ms']} ms_"]
        if p.get("book_summary"):
            L += ["\n## Tổng quan toàn truyện", p["book_summary"]]
        if p["entities"]:
            L.append("\n## Thực thể (đồ thị)")
            for e in p["entities"]:
                if "error" in e:
                    continue
                warn = "" if e.get("verified_in_text", True) else " ⚠️ seed KHÔNG có trong văn bản gốc"
                L.append(f"- **{e['name']}** [{e['type']}]{warn}: xuất hiện Ch.{e['first_chapter']}→Ch.{e['last_chapter']}, "
                         f"{e['chapters_present']} chương, {e['mentions']} lần; cao điểm: "
                         + ", ".join(f"Ch.{c}({n})" for c, n in e["peak_chapters"][:5]))
                if e["top_cooccurring"]:
                    L.append("  - hay đi cùng: " + ", ".join(f"{n}({w}, từ Ch.{c})" for n, w, c in e["top_cooccurring"][:10]))
                for d in e["descriptions"][:3]:
                    L.append(f"  - mô tả (Ch.{d[0]}): {d[1]}")
                for r in e["relations"][:12]:
                    arrow = "→" if r["dir"] == "out" else "←"
                    L.append(f"  - {r['type']} {arrow} {r['other']} (Ch.{r['chapter']}) {r['desc']}")
                for s in e["states"][-8:]:
                    L.append(f"  - trạng thái {s['type']}: {s['value']} (Ch.{s['from']}–{s['to'] or 'nay'})")
        if p.get("pair_relation") and "error" not in p["pair_relation"]:
            r = p["pair_relation"]
            L.append(f"\n## Quan hệ {r['a']} ↔ {r['b']}: đồng xuất hiện {r['cooccur_chunks']} đoạn, lần đầu Ch.{r['first_shared_chapter']}; "
                     f"chương chung nổi bật: {r['shared_chapters_top'][:20]}")
            for e in r["edges"][:10]:
                L.append(f"- {e['type']} (Ch.{e['from_chapter']}): {e['desc']}")
        if p["summaries"]:
            L.append("\n## Tóm tắt liên quan")
            for s in p["summaries"]:
                L.append(f"- [{s['level']} Ch.{s['chapters']}] {s['title']}: {s['summary'][:700]}")
        if p["episodes_of_hits"]:
            L.append("\n## Hồi truyện chứa bằng chứng")
            L += [f"- Ch.{e['chapters']}: {e['title']}" for e in p["episodes_of_hits"]]
        L.append("\n## Đoạn văn gốc (BM25)")
        for x in p["passages"]:
            L.append(f"\n**[Ch.{x['chapter']} – {x['title']}]**\n{x['text'][:max_passage]}")
        return "\n".join(L)


_MEM: Optional[NovelMemory] = None


def get_memory() -> NovelMemory:
    global _MEM
    if _MEM is None:
        _MEM = NovelMemory()
    return _MEM


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Trạch Nhật Phi Thăng — Graph Memory RAG cho AGY (không LLM)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("context"); p.add_argument("question"); p.add_argument("--max-chapter", type=int); p.add_argument("--json", action="store_true")
    p = sub.add_parser("search"); p.add_argument("query"); p.add_argument("--k", type=int, default=8); p.add_argument("--from", dest="lo", type=int); p.add_argument("--to", dest="hi", type=int)
    p = sub.add_parser("entity"); p.add_argument("name"); p.add_argument("--max-chapter", type=int)
    p = sub.add_parser("timeline"); p.add_argument("name"); p.add_argument("--from", dest="lo", type=int, default=1); p.add_argument("--to", dest="hi", type=int, default=LAST_CHAPTER)
    p = sub.add_parser("relation"); p.add_argument("a"); p.add_argument("b")
    p = sub.add_parser("chapter"); p.add_argument("n", type=int); p.add_argument("--max-chars", type=int, default=12000)
    p = sub.add_parser("episodes"); p.add_argument("--from", dest="lo", type=int, default=1); p.add_argument("--to", dest="hi", type=int, default=LAST_CHAPTER)
    a = ap.parse_args()
    m = get_memory()
    if a.cmd == "context":
        r = m.context(a.question, max_chapter=a.max_chapter)
        print(json.dumps({k: v for k, v in r.items() if k != "markdown"}, ensure_ascii=False, indent=1) if a.json else r["markdown"])
    elif a.cmd == "search":
        for x in m.search(a.query, k=a.k, chapter_from=a.lo, chapter_to=a.hi):
            print(f"\n[Ch.{x['chapter']} – {x['title']}] (bm25 {x['score']})\n{x['text']}")
    elif a.cmd == "entity":
        print(json.dumps(m.entity(a.name, max_chapter=a.max_chapter), ensure_ascii=False, indent=1))
    elif a.cmd == "timeline":
        print(json.dumps(m.timeline(a.name, a.lo, a.hi), ensure_ascii=False, indent=1))
    elif a.cmd == "relation":
        print(json.dumps(m.relation(a.a, a.b), ensure_ascii=False, indent=1))
    elif a.cmd == "chapter":
        r = m.read_chapter(a.n, a.max_chars)
        print(r.get("error") or f"{r['title']} ({r['chars']} ký tự{', đã cắt' if r['truncated'] else ''})\n\n{r['text']}")
    elif a.cmd == "episodes":
        for e in m.episodes(a.lo, a.hi):
            print(f"Ch.{e['chapters']}: {e['title']}")

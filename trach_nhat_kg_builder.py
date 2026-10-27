"""
trach_nhat_kg_builder.py
========================
Xây Graph Memory THẬT cho Trạch Nhật Phi Thăng từ toàn văn 3.094 chương — 100% cục bộ, KHÔNG gọi LLM ngoài.
AGY (Antigravity) là bộ não suy luận; module này chỉ dựng trí nhớ có cấu trúc để AGY truy xuất.

Phases:
  mine      : Khai thác thực thể tên riêng (chuỗi 2–4 âm tiết viết hoa, lọc đầu câu) trên toàn văn,
              -> kg_nodes(source='auto'), kg_mentions(node, chapter, count) theo từng chương,
              -> kg_edges CO_OCCURS (đồng xuất hiện trong cùng đoạn ~900 ký tự, có trọng số + chương đầu tiên),
              -> kg_episodes: 1.036 hồi từ tiêu đề chương ("Phong ấn ba ngàn năm 1..3"),
              -> kiểm chứng seed nodes với văn bản gốc (text_freq), seed không có trong truyện bị đánh dấu.
  import    : Nạp tri thức ngữ nghĩa do AGY (subagent) đọc chương và viết ra file JSON
              (summary/events/entities/relations/states, hoặc tóm tắt arc/volume/book) -> source='agy'.
  status    : Thống kê.

CLI:
  python trach_nhat_kg_builder.py mine
  python trach_nhat_kg_builder.py import <file_or_dir.json>
  python trach_nhat_kg_builder.py status
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sqlite3
import sys
import time
import unicodedata
from collections import Counter, defaultdict
from typing import Any, Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.abspath(__file__))
GRAPH_DB = os.path.join(ROOT, "trach_nhat_master_graph.db")
INDEX_DB = os.path.join(ROOT, "novel_index.db")

MIN_NONINITIAL = 6      # số lần xuất hiện giữa câu tối thiểu để công nhận là tên riêng
MIN_CHAPTERS = 2        # xuất hiện ở ít nhất N chương
MIN_COOCCUR = 3         # số đoạn đồng xuất hiện tối thiểu để tạo cạnh
SENT_START = set('.!?…"“”\'‘’:;([{—–-\n\r\t')
# Từ viết hoa thường gặp đầu cụm nhưng không phải tên riêng (đại từ, hư từ, xưng hô)
BAD_FIRST = {
    "ta", "ngươi", "hắn", "y", "nàng", "cô", "lão", "bọn", "chúng", "các", "những", "mọi", "này", "đó", "kia",
    "nhưng", "và", "nếu", "khi", "lúc", "rồi", "thì", "là", "có", "không", "đây", "đấy", "vì", "nên", "để",
    "chỉ", "còn", "đã", "sẽ", "đang", "cũng", "lại", "vậy", "thế", "sao", "ai", "gì", "nào", "một", "hai",
    "ba", "bốn", "năm", "sáu", "bảy", "tám", "chín", "mười", "trăm", "ngàn", "nghìn", "vạn", "ức", "chương",
    "người", "ông", "bà", "anh", "chị", "em", "con", "cháu", "ngài", "mình", "tôi", "chàng", "thiếp",
}
BAD_ANY = {"chương"}


def fold(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").replace("đ", "d").replace("Đ", "D"))
    s = "".join(ch for ch in s if unicodedata.category(ch) != "Mn").lower()
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", s)).strip()


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(GRAPH_DB, timeout=60)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode = WAL")
    con.execute("PRAGMA synchronous = NORMAL")
    con.execute("PRAGMA foreign_keys = ON")
    return con


def ensure_schema(con: sqlite3.Connection) -> None:
    for table in ("kg_nodes", "kg_edges", "kg_states"):
        cols = {r[1] for r in con.execute(f"PRAGMA table_info({table})")}
        if "source" not in cols:
            con.execute(f"ALTER TABLE {table} ADD COLUMN source TEXT DEFAULT 'seed'")
    cols = {r[1] for r in con.execute("PRAGMA table_info(kg_mentions)")}
    if cols and "count" not in cols:
        con.execute("DROP TABLE kg_mentions")
    con.executescript("""
    CREATE TABLE IF NOT EXISTS kg_mentions (
        node_id INTEGER NOT NULL, chapter INTEGER NOT NULL, count INTEGER NOT NULL DEFAULT 1,
        PRIMARY KEY (node_id, chapter),
        FOREIGN KEY(node_id) REFERENCES kg_nodes(node_id) ON DELETE CASCADE);
    CREATE INDEX IF NOT EXISTS idx_mentions_chapter ON kg_mentions(chapter, node_id);
    CREATE INDEX IF NOT EXISTS idx_edges_target ON kg_edges(target_node_id, start_chapter);
    CREATE INDEX IF NOT EXISTS idx_edges_type ON kg_edges(source_node_id, relation_type, weight);
    CREATE TABLE IF NOT EXISTS kg_episodes (
        ep_id INTEGER PRIMARY KEY, start_chapter INTEGER, end_chapter INTEGER, title TEXT);
    CREATE TABLE IF NOT EXISTS kg_chapter_summaries (
        chapter INTEGER PRIMARY KEY, title TEXT, summary TEXT, events JSON, source TEXT DEFAULT 'agy');
    CREATE TABLE IF NOT EXISTS kg_hier_summaries (
        level TEXT NOT NULL, ref INTEGER NOT NULL, start_chapter INTEGER, end_chapter INTEGER,
        summary TEXT, model TEXT, created_at REAL, PRIMARY KEY (level, ref));
    CREATE VIRTUAL TABLE IF NOT EXISTS kg_summary_fts USING fts5(
        content, level UNINDEXED, ref UNINDEXED, start_ch UNINDEXED, end_ch UNINDEXED, title UNINDEXED,
        tokenize = 'unicode61 remove_diacritics 2');
    """)
    con.commit()


# ---------------------------------------------------------------------------
# Tên riêng
# ---------------------------------------------------------------------------
WORD_RE = re.compile(r"[^\W\d_]+", re.UNICODE)


def capital_runs(text: str):
    """Sinh (run_text, is_sentence_initial) cho mọi chuỗi 2–4 từ viết hoa liền nhau (chỉ cách 1 dấu cách)."""
    words = [(m.group(0), m.start(), m.end()) for m in WORD_RE.finditer(text)]
    i, n = 0, len(words)
    while i < n:
        w, s, e = words[i]
        if not w[0].isupper():
            i += 1
            continue
        j = i
        while j + 1 < n and words[j + 1][0][0].isupper() and text[words[j][2]:words[j + 1][1]] == " ":
            j += 1
        run = words[i:j + 1]
        k = s - 1
        while k >= 0 and text[k] == " ":
            k -= 1
        initial = k < 0 or text[k] in SENT_START
        # Nếu cụm đứng đầu câu và từ đầu là hư từ/đại từ ("Thấy Hứa Ứng"), bỏ từ đầu
        if initial and len(run) >= 3 and run[0][0].lower() in BAD_FIRST:
            run = run[1:]
            initial = False
        if 2 <= len(run) <= 4:
            toks = [r[0] for r in run]
            if toks[0].lower() not in BAD_FIRST and not any(t.lower() in BAD_ANY for t in toks):
                yield " ".join(toks), initial
        i = j + 1


def phase_mine() -> None:
    t0 = time.time()
    con = connect()
    ensure_schema(con)
    chunks = con.execute("SELECT CAST(chapter AS INTEGER) AS ch, content FROM kg_text_fts").fetchall()
    if not chunks:
        print("kg_text_fts rỗng: chạy `python trach_nhat_master_graph.py ingest` trước")
        return
    print(f"[mine] {len(chunks)} đoạn văn")

    # 1. đếm cụm viết hoa
    noninit: Counter = Counter()
    total: Counter = Counter()
    chap_sets: Dict[str, set] = defaultdict(set)
    for r in chunks:
        for run, initial in capital_runs(r["content"]):
            total[run] += 1
            if not initial:
                noninit[run] += 1
            chap_sets[run].add(r["ch"])
    names = {n for n, c in noninit.items() if c >= MIN_NONINITIAL and len(chap_sets[n]) >= MIN_CHAPTERS}
    print(f"[mine] cụm viết hoa: {len(total)} -> tên riêng đạt ngưỡng: {len(names)}")

    # 2. dựng lại dữ liệu auto
    con.execute("DELETE FROM kg_edges WHERE source='auto'")
    con.execute("DELETE FROM kg_mentions")
    con.execute("DELETE FROM kg_nodes WHERE source='auto'")
    con.commit()

    existing = {r["name"]: r["node_id"] for r in con.execute("SELECT node_id, name FROM kg_nodes")}
    node_of: Dict[str, int] = {}
    for n in sorted(names, key=lambda x: -total[x]):
        if n in existing:
            node_of[n] = existing[n]
            continue
        meta = {"text_freq": total[n], "noninitial_freq": noninit[n], "chapter_count": len(chap_sets[n])}
        cur = con.execute("INSERT INTO kg_nodes(node_type, name, alias, first_appearance_chapter, metadata, source) "
                          "VALUES ('ENTITY', ?, NULL, ?, ?, 'auto')",
                          (n, min(chap_sets[n]), json.dumps(meta, ensure_ascii=False)))
        node_of[n] = cur.lastrowid
    con.commit()

    # 3. mentions theo chương + đồng xuất hiện theo đoạn
    ment: Counter = Counter()
    pair_w: Counter = Counter()
    pair_first: Dict[Tuple[int, int], int] = {}
    pair_chaps: Dict[Tuple[int, int], List[int]] = defaultdict(list)
    for r in chunks:
        ch = r["ch"]
        present = set()
        for run, _ in capital_runs(r["content"]):
            nid = node_of.get(run)
            if nid:
                ment[(nid, ch)] += 1
                present.add(nid)
        ps = sorted(present)
        for a_i in range(len(ps)):
            for b_i in range(a_i + 1, len(ps)):
                key = (ps[a_i], ps[b_i])
                pair_w[key] += 1
                if key not in pair_first or ch < pair_first[key]:
                    pair_first[key] = ch
                lst = pair_chaps[key]
                if len(lst) < 60 and (not lst or lst[-1] != ch):
                    lst.append(ch)
    con.executemany("INSERT INTO kg_mentions(node_id, chapter, count) VALUES (?,?,?)",
                    [(nid, ch, c) for (nid, ch), c in ment.items()])
    rows = []
    for (a, b), w in pair_w.items():
        if w < MIN_COOCCUR:
            continue
        meta = json.dumps({"chunks": w, "chapters": sorted(pair_chaps[(a, b)])}, ensure_ascii=False)
        rows.append((a, b, "CO_OCCURS", pair_first[(a, b)], float(w), meta))
        rows.append((b, a, "CO_OCCURS", pair_first[(a, b)], float(w), meta))
    con.executemany("INSERT INTO kg_edges(source_node_id, target_node_id, relation_type, start_chapter, end_chapter, "
                    "weight, metadata, source) VALUES (?,?,?,?,NULL,?,?, 'auto')", rows)
    con.commit()
    print(f"[mine] mentions: {len(ment)} | cạnh CO_OCCURS: {len(rows)}")

    # 4. kiểm chứng seed nodes với văn bản gốc
    seeds = con.execute("SELECT node_id, name, alias, metadata FROM kg_nodes WHERE source='seed' OR source IS NULL").fetchall()
    for s in seeds:
        variants = [s["name"]] + [a.strip() for a in re.split(r"[/,]", s["alias"] or "") if a.strip()]
        freq = 0
        for v in variants:
            q = '"' + v.replace('"', '') + '"'
            try:
                freq += con.execute("SELECT count(*) FROM kg_text_fts WHERE kg_text_fts MATCH ?", (q,)).fetchone()[0]
            except sqlite3.OperationalError:
                pass
        meta = json.loads(s["metadata"]) if s["metadata"] else {}
        meta["text_freq"] = freq
        meta["verified_in_text"] = freq > 0
        con.execute("UPDATE kg_nodes SET metadata=? WHERE node_id=?", (json.dumps(meta, ensure_ascii=False), s["node_id"]))
        # bổ sung mentions cho seed node từ FTS (để timeline hoạt động)
        if freq and s["node_id"] not in set(node_of.values()):
            q = '"' + s["name"].replace('"', '') + '"'
            try:
                for ch, c in con.execute("SELECT CAST(chapter AS INTEGER), count(*) FROM kg_text_fts WHERE kg_text_fts MATCH ? "
                                         "GROUP BY CAST(chapter AS INTEGER)", (q,)).fetchall():
                    con.execute("INSERT OR IGNORE INTO kg_mentions(node_id, chapter, count) VALUES (?,?,?)", (s["node_id"], ch, c))
            except sqlite3.OperationalError:
                pass
        print(f"[mine] seed '{s['name']}': text_freq={freq} {'OK' if freq else '!! KHÔNG CÓ TRONG TRUYỆN'}")
    con.commit()

    # 5. hồi (episodes) từ tiêu đề chương
    idx = sqlite3.connect(INDEX_DB)
    titles = idx.execute("SELECT chapter_num, title FROM chapters ORDER BY chapter_num, id").fetchall()
    idx.close()
    eps: List[List[Any]] = []
    seen = set()
    for n, t in titles:
        if n in seen:
            continue
        seen.add(n)
        base = re.sub(r"^Chương\s*\d+\s*:\s*", "", (t or "")).strip()
        base = re.sub(r"\s*<>\s*$", "", base)
        base = re.sub(r"\s*\d+\s*$", "", base).strip(" .")
        if eps and eps[-1][2] == base and n == eps[-1][1] + 1:
            eps[-1][1] = n
        else:
            eps.append([n, n, base])
    con.execute("DELETE FROM kg_episodes")
    con.executemany("INSERT INTO kg_episodes(ep_id, start_chapter, end_chapter, title) VALUES (?,?,?,?)",
                    [(i, a, b, t) for i, (a, b, t) in enumerate(eps, 1)])
    con.execute("DELETE FROM kg_summary_fts WHERE level='episode'")
    con.executemany("INSERT INTO kg_summary_fts(content, level, ref, start_ch, end_ch, title) VALUES (?,?,?,?,?,?)",
                    [(t, "episode", i, a, b, t) for i, (a, b, t) in enumerate(eps, 1)])
    con.commit()
    con.execute("ANALYZE")
    con.commit()
    print(f"[mine] hồi (episodes): {len(eps)} | xong trong {time.time() - t0:.1f}s")


# ---------------------------------------------------------------------------
# Import tri thức ngữ nghĩa do AGY viết
# ---------------------------------------------------------------------------
STATE_TYPES = {"REALM", "STATUS", "LOCATION", "ARTIFACT", "IDENTITY", "OUTFIT"}


def _node_id(con: sqlite3.Connection, name: str, ntype: Optional[str], chapter: int, desc: Optional[str]) -> int:
    name = name.strip()
    row = con.execute("SELECT node_id, node_type, metadata, first_appearance_chapter FROM kg_nodes WHERE name=?", (name,)).fetchone()
    if not row:
        fq = fold(name)
        for r in con.execute("SELECT node_id, node_type, metadata, first_appearance_chapter, alias FROM kg_nodes WHERE alias IS NOT NULL"):
            if any(fold(a) == fq for a in re.split(r"[/,]", r["alias"]) if a.strip()):
                row = r
                break
    if row:
        meta = json.loads(row["metadata"]) if row["metadata"] else {}
        if desc:
            meta.setdefault("descs", [])
            if len(meta["descs"]) < 8:
                meta["descs"].append([chapter, desc[:300]])
        upd_type = ntype if (ntype and row["node_type"] in ("ENTITY", "CONCEPT")) else row["node_type"]
        first = min(row["first_appearance_chapter"] or chapter, chapter)
        con.execute("UPDATE kg_nodes SET metadata=?, node_type=?, first_appearance_chapter=? WHERE node_id=?",
                    (json.dumps(meta, ensure_ascii=False), upd_type, first, row["node_id"]))
        return row["node_id"]
    meta = {"descs": [[chapter, desc[:300]]] if desc else []}
    cur = con.execute("INSERT INTO kg_nodes(node_type, name, first_appearance_chapter, metadata, source) VALUES (?,?,?,?, 'agy')",
                      (ntype or "ENTITY", name, chapter, json.dumps(meta, ensure_ascii=False)))
    return cur.lastrowid


def import_record(con: sqlite3.Connection, rec: Dict[str, Any]) -> str:
    level = rec.get("level", "chapter")
    if level in ("arc", "volume", "book", "episode_summary"):
        a, b, ref = int(rec["start_chapter"]), int(rec["end_chapter"]), int(rec.get("ref", rec["start_chapter"]))
        text = rec["summary"].strip()
        con.execute("INSERT OR REPLACE INTO kg_hier_summaries VALUES (?,?,?,?,?,?,?)", (level, ref, a, b, text, "agy", time.time()))
        con.execute("DELETE FROM kg_summary_fts WHERE level=? AND ref=?", (level, ref))
        con.execute("INSERT INTO kg_summary_fts(content, level, ref, start_ch, end_ch, title) VALUES (?,?,?,?,?,?)",
                    (text, level, ref, a, b, rec.get("title", "")[:120]))
        return f"{level}:{ref}"
    ch = int(rec["chapter"])
    # idempotent: xóa dữ liệu agy cũ của chương này
    con.execute("DELETE FROM kg_edges WHERE source='agy' AND start_chapter=?", (ch,))
    con.execute("DELETE FROM kg_states WHERE source='agy' AND chapter_start=?", (ch,))
    con.execute("INSERT OR REPLACE INTO kg_chapter_summaries(chapter, title, summary, events, source) VALUES (?,?,?,?, 'agy')",
                (ch, rec.get("title", ""), rec.get("summary", ""), json.dumps(rec.get("events", []), ensure_ascii=False)))
    con.execute("DELETE FROM kg_summary_fts WHERE level='chapter' AND ref=?", (ch,))
    con.execute("INSERT INTO kg_summary_fts(content, level, ref, start_ch, end_ch, title) VALUES (?,?,?,?,?,?)",
                (rec.get("summary", "") + "\n" + "\n".join(f"- {e}" for e in rec.get("events", []) or []),
                 "chapter", ch, ch, ch, rec.get("title", "")))
    ids: Dict[str, int] = {}
    for e in rec.get("entities", []) or []:
        if e.get("name"):
            nid = _node_id(con, e["name"], (e.get("type") or "ENTITY").upper(), ch, e.get("desc"))
            ids[fold(e["name"])] = nid
            for a in e.get("aliases", []) or []:
                ids[fold(a)] = nid
            con.execute("INSERT INTO kg_mentions(node_id, chapter, count) VALUES (?,?,1) "
                        "ON CONFLICT(node_id, chapter) DO NOTHING", (nid, ch))

    def nid_of(n: str) -> int:
        return ids.get(fold(n)) or _node_id(con, n, None, ch, None)

    for r in rec.get("relations", []) or []:
        if r.get("source") and r.get("target"):
            rt = re.sub(r"[^A-Z_]", "", str(r.get("type") or "RELATED_TO").upper().replace(" ", "_"))[:40] or "RELATED_TO"
            con.execute("INSERT INTO kg_edges(source_node_id, target_node_id, relation_type, start_chapter, end_chapter, weight, "
                        "metadata, source) VALUES (?,?,?,?,NULL,1.0,?, 'agy')",
                        (nid_of(r["source"]), nid_of(r["target"]), rt, ch,
                         json.dumps({"desc": r.get("desc", ""), "chapters": [ch]}, ensure_ascii=False)))
    for s in rec.get("states", []) or []:
        st = str(s.get("type") or "STATUS").upper()
        if s.get("entity") and s.get("value") and st in STATE_TYPES:
            v = {"text": s["value"]}
            if st == "REALM":
                v["tier"] = s["value"]
            if st == "OUTFIT":
                v["robe"] = s["value"]
            con.execute("INSERT INTO kg_states(node_id, state_type, state_value, chapter_start, chapter_end, description, source) "
                        "VALUES (?,?,?,?,NULL,?, 'agy')", (nid_of(s["entity"]), st, json.dumps(v, ensure_ascii=False), ch, s["value"]))
    return f"chapter:{ch}"


def recompute_state_ends(con: sqlite3.Connection) -> None:
    """chapter_end của trạng thái = chương trước khi trạng thái cùng loại kế tiếp bắt đầu."""
    rows = con.execute("SELECT state_id, node_id, state_type, chapter_start FROM kg_states WHERE source='agy' "
                       "ORDER BY node_id, state_type, chapter_start").fetchall()
    prev = None
    for r in rows:
        if prev and prev["node_id"] == r["node_id"] and prev["state_type"] == r["state_type"]:
            con.execute("UPDATE kg_states SET chapter_end=? WHERE state_id=?", (max(prev["chapter_start"], r["chapter_start"] - 1), prev["state_id"]))
        prev = r


def phase_import(path: str) -> None:
    con = connect()
    ensure_schema(con)
    files = sorted(glob.glob(os.path.join(path, "*.json"))) if os.path.isdir(path) else [path]
    n = 0
    for f in files:
        data = json.load(open(f, encoding="utf-8"))
        for rec in data if isinstance(data, list) else [data]:
            import_record(con, rec)
            n += 1
    recompute_state_ends(con)
    con.commit()
    print(f"[import] {n} bản ghi từ {len(files)} file")


def phase_status() -> None:
    con = connect()
    ensure_schema(con)
    out = {}
    for t in ("kg_nodes", "kg_edges", "kg_states", "kg_mentions", "kg_episodes", "kg_chapter_summaries", "kg_hier_summaries"):
        out[t] = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
    out["nodes_by_source"] = dict(con.execute("SELECT source, count(*) FROM kg_nodes GROUP BY source").fetchall())
    out["edges_by_source"] = dict(con.execute("SELECT source, count(*) FROM kg_edges GROUP BY source").fetchall())
    print(json.dumps(out, ensure_ascii=False, indent=2))


def main() -> None:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("mine")
    p = sub.add_parser("import")
    p.add_argument("path")
    sub.add_parser("status")
    a = ap.parse_args()
    {"mine": phase_mine, "status": phase_status}.get(a.cmd, lambda: phase_import(a.path))()


if __name__ == "__main__":
    main()

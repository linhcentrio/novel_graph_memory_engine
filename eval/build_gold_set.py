"""
Sinh bộ câu hỏi chuẩn (gold eval set) cho hệ thống hỏi đáp Trạch Nhật Phi Thăng.
- 40 câu LOCAL: chọn ngẫu nhiên (seed cố định) 40 chunk trong 40 chương khác nhau, LLM đặt 1 câu hỏi
  sự kiện cụ thể có đáp án NẰM TRONG đoạn văn (không nhắc số chương).
- Câu GLOBAL: tổng hợp từ nhiều đoạn văn được grep theo từ khóa (đáp án do LLM rút từ bằng chứng thật).
Output: eval/gold_eval_set.json
"""
import json, os, random, re, sqlite3, sys, urllib.request, concurrent.futures as cf
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(ROOT, 'trach_nhat_master_graph.db')
OUT = os.path.join(ROOT, 'eval', 'gold_eval_set.json')
P = 'http://127.0.0.1:18081/v1/chat/completions'
MODEL = 'cx/gpt-5.6-sol'


def llm(prompt, temperature=0.2, retries=4):
    import time
    last = None
    for i in range(retries):
        try:
            req = urllib.request.Request(P, data=json.dumps({'model': MODEL, 'temperature': temperature,
                                         'messages': [{'role': 'user', 'content': prompt}]}).encode('utf-8'),
                                         headers={'Content-Type': 'application/json'})
            r = json.loads(urllib.request.urlopen(req, timeout=240).read().decode('utf-8'))
            if not str(r.get('model', '')).startswith('cx/'):
                raise RuntimeError(f"silent fallback to {r.get('model')}")
            return r['choices'][0]['message']['content']
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 + 3 * i)
    raise RuntimeError(f'LLM failed after {retries}: {last}')


def parse_json(s):
    s = re.sub(r'^```(?:json)?|```$', '', s.strip(), flags=re.M).strip()
    i, j = s.find('{'), s.rfind('}')
    return json.loads(s[i:j + 1])


def local_item(row):
    chap, title, content = row
    prompt = ("Dưới đây là một đoạn trích từ tiểu thuyết 'Trạch Nhật Phi Thăng'.\n"
              "Hãy đặt ĐÚNG 1 câu hỏi sự kiện cụ thể (ai/cái gì/vì sao/như thế nào) mà người đã đọc truyện có thể hỏi, "
              "đáp án phải nằm rõ ràng trong đoạn trích. KHÔNG nhắc số chương, KHÔNG hỏi chi tiết vụn vặt vô nghĩa, "
              "câu hỏi phải nêu đủ tên riêng để tự đứng được.\n"
              'Trả về JSON: {"question": "...", "answer": "đáp án ngắn gọn 1-2 câu", "key_facts": ["ý bắt buộc 1", "ý 2"]}\n\n'
              f"ĐOẠN TRÍCH:\n{content}")
    try:
        d = parse_json(llm(prompt))
        return {'type': 'local', 'chapter': int(chap), 'title': title, 'question': d['question'],
                'answer': d['answer'], 'key_facts': d.get('key_facts', []), 'evidence': content[:600]}
    except Exception as e:
        print('local fail', chap, e, flush=True)
        return None


GLOBAL_SPECS = [
    ("Na Pháp Lục Bí gồm sáu bí cảnh nào?", ['Lục Bí', 'Nê Hoàn', 'Giáng Cung', 'Hoàng Đình']),
    ("Kết cục cuối cùng của Hứa Ứng ở cuối truyện là gì?", None),  # dùng 3 chương cuối
    ("Từ Phúc là ai và đã làm gì liên quan tới Nhạn Không Thành?", ['Từ Phúc', 'Nhạn Không Thành']),
    ("Quả chuông (Chung gia gia) đi theo Hứa Ứng có lai lịch gì?", ['Chuông', 'lai lịch', 'Chung']),
    ("Hứa Ứng xuất thân từ đâu và ban đầu làm nghề gì?", ['Hứa Ứng', 'bắt rắn', 'Vĩnh Châu']),
    ("Mạnh Bà và Hứa Ứng có quan hệ gì trong quá khứ?", ['Mạnh Bà', 'Hứa Ứng', 'Mạnh Bà thang']),
]


def global_item(spec, con):
    q, kws = spec
    if kws is None:
        rows = con.execute("SELECT chapter, title, content FROM kg_text_fts WHERE CAST(chapter AS INTEGER) >= 3088 "
                           "ORDER BY CAST(chapter AS INTEGER), CAST(chunk AS INTEGER)").fetchall()
        ev = rows[-20:]
    else:
        match = ' AND '.join(f'"{k}"' for k in kws[:2])
        ev = con.execute("SELECT chapter, title, content FROM kg_text_fts WHERE kg_text_fts MATCH ? ORDER BY bm25(kg_text_fts) LIMIT 20",
                         (match,)).fetchall()
    evidence = "\n\n".join(f"[Ch.{c} – {t}]\n{x}" for c, t, x in ev)[:30000]
    prompt = (f"Dựa CHỈ vào các đoạn trích tiểu thuyết 'Trạch Nhật Phi Thăng' dưới đây, hãy trả lời câu hỏi: {q}\n"
              "Nếu bằng chứng không đủ chắc chắn, đặt \"confident\": false.\n"
              'Trả về JSON: {"answer": "đáp án 1-4 câu", "key_facts": ["ý bắt buộc"...], "chapters": [số chương bằng chứng], "confident": true}\n\n'
              f"{evidence}")
    try:
        d = parse_json(llm(prompt))
        return {'type': 'global', 'chapter': (d.get('chapters') or [None])[0], 'question': q, 'answer': d['answer'],
                'key_facts': d.get('key_facts', []), 'evidence_chapters': d.get('chapters', []),
                'confident': d.get('confident', False)}
    except Exception as e:
        print('global fail', q, e, flush=True)
        return None


def main():
    con = sqlite3.connect(DB)
    rnd = random.Random(20261011)
    chapters = sorted({int(r[0]) for r in con.execute('SELECT DISTINCT chapter FROM kg_text_fts')})
    picked = sorted(rnd.sample(chapters, 46))
    rows = []
    for ch in picked:
        cands = con.execute('SELECT chapter, title, content FROM kg_text_fts WHERE CAST(chapter AS INTEGER)=? AND length(content) > 600',
                            (ch,)).fetchall()
        if cands:
            rows.append(rnd.choice(cands))
    with cf.ThreadPoolExecutor(8) as ex:
        local = [x for x in ex.map(local_item, rows) if x][:40]
        glob = [x for x in ex.map(lambda s: global_item(s, sqlite3.connect(DB)), GLOBAL_SPECS) if x]
    items = local + glob
    for i, it in enumerate(items, 1):
        it['id'] = i
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(items, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print(f'WROTE {OUT}: {len(local)} local + {len(glob)} global = {len(items)}', flush=True)


if __name__ == '__main__':
    main()

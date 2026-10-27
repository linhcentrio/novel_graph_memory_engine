"""Đánh giá truy xuất (không LLM): recall@k của chương đáp án trên bộ câu hỏi chuẩn eval/gold_eval_set.json."""
import json, os, sys, time
sys.stdout.reconfigure(encoding='utf-8')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from trach_nhat_memory import NovelMemory  # noqa: E402
from trach_nhat_master_graph import TrachNhatMasterGraph  # noqa: E402

gold = json.load(open(os.path.join(ROOT, 'eval', 'gold_eval_set.json'), encoding='utf-8'))
mem = NovelMemory()
old = TrachNhatMasterGraph()


def gold_chapters(it):
    if 'gold_chapters' in it:
        return set(it['gold_chapters'])
    if it['type'] == 'local':
        return {it['chapter']}
    return set(it.get('evidence_chapters') or [])


def hit(chs, g, tol=0):
    return any(abs(c - x) <= tol for c in chs for x in g)


res = {'old': [], 'new': [], 'new_tol1': []}
rows = []
t0 = time.time()
for it in gold:
    g = gold_chapters(it)
    if not g:
        continue
    o = [h['chapter'] for h in old.search_text(it['question'], k=10, entities=old.find_entities(it['question']))]
    p = mem.context(it['question'], k=10)
    n = [x['chapter'] for x in p['passages']]
    res['old'].append(hit(o, g)); res['new'].append(hit(n, g)); res['new_tol1'].append(hit(n, g, 1))
    rows.append((it['id'], it['type'], sorted(g)[:3], hit(o, g), hit(n, g), it['question'][:70]))
for r in rows:
    print(f"#{r[0]:>2} {r[1]:6} gold={r[2]} old={'✓' if r[3] else '✗'} new={'✓' if r[4] else '✗'} | {r[5]}")
N = len(res['new'])
print(f"\nN={N} | recall@10 OLD={sum(res['old'])}/{N} ({100*sum(res['old'])/N:.1f}%) | NEW={sum(res['new'])}/{N} ({100*sum(res['new'])/N:.1f}%)"
      f" | NEW(±1 chương)={sum(res['new_tol1'])}/{N} | {time.time()-t0:.1f}s")

"""Retrieval evaluation against the judged set (eval_set.json).

  python -m pipeline.evaluation.run_retrieval_eval [--mode new|baseline] [--out results.json]

Recall@k = fraction of expected articles found in the top k results, averaged over questions.
Hit@k    = fraction of questions with at least one expected article in the top k.
'baseline' is measured by baseline_main.py with main's own code (an in-package copy would import this branch's arabic.py).
'llm_context' reports how many expected articles actually reached the LLM evidence block.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .. import db

HERE = Path(__file__).resolve().parent
KS = (5, 10, 20)
CONTEXT_CHARS = int(__import__('os').getenv('LAW_CONTEXT_CHARS', '7000'))  # Ollama default budget
CONTEXT_ITEMS = int(__import__('os').getenv('LAW_CONTEXT_ITEMS', '10'))    # Ollama default item cap


def load_set(name='eval_set.json'):
    return json.loads((HERE / name).read_text(encoding='utf-8'))['items']


def check_set(con, items):
    problems = []
    for it in items:
        for aid in it['expected']:
            r = con.execute('SELECT legislation_id, superseded_at FROM articles WHERE id=?', (aid,)).fetchone()
            if not r or r[1] is not None or r[0] != it['legislation_id']:
                problems.append((it['id'], aid))
    return problems


def run(mode: str, set_name: str = 'eval_set.json'):
    con = db.connect_ro()
    items = load_set(set_name)
    bad = check_set(con, items)
    if bad:
        raise SystemExit(f'eval set references non-live or mismatched articles: {bad}')
    if mode == 'baseline':
        # The old in-package copy imported this branch's arabic.py, so it did not reproduce main (it scored 0.776 R@10
        # instead of main's 0.586). The baseline must run main's own code: see baseline_main.py.
        raise SystemExit('Use pipeline/evaluation/baseline_main.py (runs main\'s own search code) for the pre-fix baseline.')
    from ..retrieval import retrieve as new_retrieve
    from ..intelligence import build_context

    def retrieve(q, k):
        return [h['id'] for h in new_retrieve(con, q, page_size=k)['hits']]

    def context(q):  # exactly what answer_question sends: top 20, the provider's char budget, item cap, concepts
        r = new_retrieve(con, q, page_size=20)
        hits = r['hits']
        if r.get('articleNumbers'):
            hits = [h for h in hits if h.get('signals', {}).get('articleLookup')]
        return [e['id'] for e in build_context(hits, budget_chars=CONTEXT_CHARS, max_items=CONTEXT_ITEMS, concepts=r.get('concepts') or None)[0]]
    rows, t0 = [], time.time()
    for it in items:
        ranked = retrieve(it['question'], max(KS))
        ctx = context(it['question'])
        exp = set(it['expected'])
        row = {'id': it['id'], 'style': it['style'], 'expected': sorted(exp), 'top5': ranked[:5],
               'first_rank': next((i + 1 for i, a in enumerate(ranked) if a in exp), None),
               'llm_context_recall': len(exp & set(ctx)) / len(exp)}
        for k in KS:
            got = exp & set(ranked[:k])
            row[f'recall@{k}'] = len(got) / len(exp)
            row[f'hit@{k}'] = 1.0 if got else 0.0
        rows.append(row)
    n = len(rows)
    summary = {f'{m}@{k}': round(sum(r[f'{m}@{k}'] for r in rows) / n, 3) for m in ('recall', 'hit') for k in KS}
    summary['mrr@20'] = round(sum(1 / r['first_rank'] for r in rows if r['first_rank']) / n, 3)
    summary['llm_context_recall'] = round(sum(r['llm_context_recall'] for r in rows) / n, 3)
    summary['questions'] = n
    summary['seconds'] = round(time.time() - t0, 1)
    by_style = {}
    for r in rows:
        by_style.setdefault(r['style'], []).append(r['recall@10'])
    summary['recall@10_by_style'] = {s: round(sum(v) / len(v), 3) for s, v in by_style.items()}
    con.close()
    return {'mode': mode, 'set': set_name, 'summary': summary, 'rows': rows}


def main():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'):
            s.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser()
    ap.add_argument('--mode', choices=('new', 'baseline'), default='new')
    ap.add_argument('--out')
    ap.add_argument('--set', default='eval_set.json')
    a = ap.parse_args()
    res = run(a.mode, a.set)
    print(json.dumps(res['summary'], ensure_ascii=False, indent=1))
    for r in res['rows']:
        print(f"{r['id']:28s} first_rank={r['first_rank']!s:5s} R@5={r['recall@5']:.2f} R@10={r['recall@10']:.2f} R@20={r['recall@20']:.2f} ctx={r['llm_context_recall']:.2f}")
    if a.out:
        Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()

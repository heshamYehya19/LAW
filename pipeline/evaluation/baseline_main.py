"""Pre-fix retrieval baseline measured with main's own code (search.py + arabic.py exactly as on main).

The 'pipeline' package of this branch cannot be imported side by side with main's, so this runs standalone:

  git archive main pipeline | tar -x -C <dir>          # extract main's code; the main checkout is not touched
  python -I pipeline/evaluation/baseline_main.py <dir> <worktree root> <database path> <out.json>

Same judged sets and metrics as run_retrieval_eval. The pre-fix assistant sent search(limit=10)[:4] to the model;
that is the 'llm_context_recall' measure here.
"""
import json
import os
import sqlite3
import sys
from pathlib import Path

main_root, wt, db_path, out = sys.argv[1:5]
sys.path.insert(0, main_root)
from pipeline.search import search  # noqa: E402  (main's code)
import pipeline.arabic as A  # noqa: E402
assert os.path.normcase(os.path.abspath(A.__file__)).startswith(os.path.normcase(os.path.abspath(main_root))), A.__file__

con = sqlite3.connect(Path(db_path).resolve().as_uri() + '?mode=ro', uri=True)
con.row_factory = sqlite3.Row
res = {}
for name in ('eval_set.json', 'heldout_set.json', 'heldout2_set.json'):
    items = json.load(open(f'{wt}/pipeline/evaluation/{name}', encoding='utf-8'))['items']
    rows = []
    for it in items:
        ranked = [h['id'] for h in search(con, it['question'], 20)['hits']]
        ctx = [h['id'] for h in search(con, it['question'], 10)['hits']][:4]
        exp = set(it['expected'])
        r = {'id': it['id'], 'style': it['style'], 'first_rank': next((i + 1 for i, a in enumerate(ranked) if a in exp), None),
             'llm_context_recall': len(exp & set(ctx)) / len(exp)}
        for k in (5, 10, 20):
            r[f'recall@{k}'] = len(exp & set(ranked[:k])) / len(exp)
        rows.append(r)
    n = len(rows)
    s = {f'recall@{k}': round(sum(r[f'recall@{k}'] for r in rows) / n, 3) for k in (5, 10, 20)}
    s['mrr@20'] = round(sum(1 / r['first_rank'] for r in rows if r['first_rank']) / n, 3)
    s['llm_context_recall'] = round(sum(r['llm_context_recall'] for r in rows) / n, 3)
    s['questions'] = n
    res[name] = {'summary': s, 'rows': rows}
    print(name, json.dumps(s))
Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding='utf-8')

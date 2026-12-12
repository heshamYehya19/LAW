"""End-to-end answer evaluation through the running HTTP API (real LLM calls).

  python -m pipeline.evaluation.run_llm_eval --url http://127.0.0.1:8799 --out llm_results.json [--ids a,b,c]

For every question: POST /api/v1/assistant, then independently (directly against the database, read-only) check that
each cited id is a live article, was among the returned sources, and whether the expected (judged) article is cited.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from .. import db
from .run_retrieval_eval import load_set

DEFAULT_IDS = ['labour-notice', 'labour-annual-leave', 'labour-maternity', 'labour-arbitrary-dismissal', 'const-language',
               'const-arrest', 'const-home', 'penal-legality', 'penal-theft', 'civil-void-contract', 'civil-tort',
               'commerce-merchant', 'consumer-defect', 'civproc-appeal', 'companies-llc', 'crimproc-lapse', 'customs-smuggling',
               'trademark-unregistrable', 'access-information', 'amnesty-exclusions', 'article-constitution-2',
               'h-patent-term', 'h-penal-forgery']


def ask(url, question, timeout=1500):
    req = urllib.request.Request(url + '/api/v1/assistant', data=json.dumps({'question': question}).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'}, method='POST')
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.load(r), time.time() - t0
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'{}'), time.time() - t0


def main():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'):
            s.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser()
    ap.add_argument('--url', default='http://127.0.0.1:8799')
    ap.add_argument('--out', required=True)
    ap.add_argument('--ids')
    a = ap.parse_args()
    items = {i['id']: i for i in load_set('eval_set.json') + load_set('heldout_set.json') + load_set('heldout2_set.json')}
    ids = a.ids.split(',') if a.ids else DEFAULT_IDS
    con = db.connect_ro()
    out_path = Path(a.out)
    rows = json.loads(out_path.read_text(encoding='utf-8')) if out_path.exists() else []
    done = {r['id'] for r in rows}
    for qid in ids:
        if qid in done:
            continue
        it = items[qid]
        status, body, secs = ask(a.url, it['question'])
        row = {'id': qid, 'question': it['question'], 'expected': it['expected'], 'http': status, 'seconds': round(secs, 1)}
        if status == 200:
            cited = [i for c in body['claims'] for i in c['citations']]
            source_ids = {s['id'] for s in body['sources']}
            live = {r[0] for r in con.execute(f'SELECT id FROM articles WHERE superseded_at IS NULL AND id IN ({",".join("?" * len(cited))})', cited)} if cited else set()
            row.update({
                'provider': body.get('provider'), 'model': body.get('model'), 'usage': body.get('usage'),
                'insufficient_evidence': body['insufficient_evidence'], 'claims': body['claims'], 'questions': body['questions'],
                'citations_total': len(cited), 'citations_live_in_db': sum(1 for i in cited if i in live),
                'citations_in_sources': sum(1 for i in cited if i in source_ids),
                'expected_in_context': bool(set(it['expected']) & set((body.get('context') or {}).get('included', []))),
                'expected_cited': bool(set(it['expected']) & set(cited)),
                'cited_ids': sorted(set(cited)), 'context': body.get('context'), 'validation': body.get('validation'),
                'retrieval': body.get('retrieval'), 'retrieval_total': body.get('retrieval_total'),
                'sources': [{'id': s['id'], 'title': s['legislation']['title'], 'label': s['article']['label']} for s in body['sources']],
            })
        else:
            row['error'] = body
        rows.append(row)
        out_path.write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding='utf-8')
        print(f"{qid:28s} http={status} {secs:6.1f}s claims={len(row.get('claims', []))} cited={row.get('cited_ids')} "
              f"expected_cited={row.get('expected_cited')} live={row.get('citations_live_in_db')}/{row.get('citations_total')}", flush=True)
    ok = [r for r in rows if r['http'] == 200]
    answered = [r for r in ok if r['claims']]
    tot = sum(r['citations_total'] for r in ok) or 1
    summary = {
        'questions': len(rows), 'http_200': len(ok), 'answered_with_claims': len(answered),
        'abstained': sum(1 for r in ok if not r['claims']),
        'citation_validity_live_db': round(sum(r['citations_live_in_db'] for r in ok) / tot, 3),
        'citation_in_returned_sources': round(sum(r['citations_in_sources'] for r in ok) / tot, 3),
        'expected_article_in_llm_context': round(sum(r['expected_in_context'] for r in ok) / max(1, len(ok)), 3),
        'expected_article_cited': round(sum(r['expected_cited'] for r in ok) / max(1, len(ok)), 3),
        'claims_dropped_by_validator': sum(len((r.get('validation') or {}).get('dropped', [])) for r in ok),
        'citations_pruned_by_grounding': sum((r.get('validation') or {}).get('citations_pruned', 0) for r in ok),
        'median_seconds': sorted(r['seconds'] for r in ok)[len(ok) // 2] if ok else None,
    }
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    out_path.with_name(out_path.stem + '_summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()

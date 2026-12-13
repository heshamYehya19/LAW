"""Offline pipeline evaluation for the repair sets (no model call).

Runs the real answer pipeline (understanding, classification, retrieval, ranking, filtering, context construction,
missing-law handling) with a capture-only provider: it records the exact articles that would be sent to the model and
then abstains. What is measured is therefore what reaches the model, not what a model would write.

  python -m pipeline.evaluation.run_repair_eval --db data/lawsimply-working-ocr.db \
      --set pipeline/evaluation/repair_set_a.jsonl --out results.json

Per supported item: whether the model is reached (a refusal before the model is a false refusal), precision of the
evidence (articles relevant by the item's labels), share of evidence from a law the item does not concern, recall of
each labelled provision ("need"), and the rank of the first relevant article. Missing-law items are correct when the
pipeline refuses before the model naming the missing law; off-topic items are correct when nothing reaches the model.
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import statistics
import time
from pathlib import Path

from pipeline.evaluation.repair_labels import law_match, need_match, relevant


class CaptureProvider:
    name = 'capture'
    model = 'none'
    streams = False
    retry_on_abstention = False

    def __init__(self):
        self.calls = []

    def answer(self, question, evidence, **_kw):
        self.calls.append(evidence)
        return {'situation': '', 'claims': [], 'questions': [], 'insufficient_evidence': True}


def run_item(con, item):
    from pipeline.intelligence import answer_question
    cap = CaptureProvider()
    t = time.perf_counter()
    res = answer_question(con, item['question'], provider=cap, context=item.get('context') or [], provider_consent=True)
    secs = time.perf_counter() - t
    ev = cap.calls[0] if cap.calls else []
    out = {'id': item['id'], 'kind': item['kind'], 'secs': round(secs, 3), 'model_called': bool(cap.calls),
           'reason': res.get('evidence_reason') or res.get('reason'), 'abstention': res.get('abstention'),
           'area': (res.get('area') or {}).get('key') if isinstance(res.get('area'), dict) else res.get('area'),
           'notice': (res.get('notice') or '')[:160], 'n_evidence': len(ev),
           'evidence': [{'id': e['id'], 'title': e['title'][:40], 'text': ' '.join(e['text'].split())[:90]} for e in ev]}
    if item['kind'] in ('supported', 'mixed', 'followup'):
        rel = [relevant(e['title'], e['text'], item) for e in ev]
        out['precision'] = sum(rel) / len(ev) if ev else 0.0
        out['off_law'] = sum(not law_match(e['title'], item['laws']) for e in ev) / len(ev) if ev else 0.0
        met = [any(law_match(e['title'], item['laws']) and need_match(e['text'], n) for e in ev) for n in item['needs']]
        out['need_recall'] = sum(met) / len(met)
        out['all_needs'] = all(met)
        out['first_relevant_rank'] = next((i + 1 for i, r in enumerate(rel) if r), None)
    return out


def summarize(rows):
    def mean(xs):
        return round(statistics.mean(xs), 3) if xs else None
    sup = [r for r in rows if r['kind'] in ('supported', 'mixed', 'followup')]
    mis = [r for r in rows if r['kind'] == 'missing']
    off = [r for r in rows if r['kind'] == 'offtopic']
    reached = [r for r in sup if r['model_called']]
    return {
        'supported_items': len(sup),
        'false_refusals': sum(not r['model_called'] for r in sup),
        'precision_mean': mean([r['precision'] for r in reached]),
        'off_law_share_mean': mean([r['off_law'] for r in reached]),
        'need_recall_mean': mean([r['need_recall'] for r in sup]),
        'all_needs_met': sum(r['all_needs'] for r in sup),
        'mrr': mean([1 / r['first_relevant_rank'] if r['first_relevant_rank'] else 0 for r in sup]),
        'evidence_size_mean': mean([r['n_evidence'] for r in reached]),
        'by_kind': {k: {'n': len(g), 'need_recall': mean([r['need_recall'] for r in g]),
                        'all_needs': sum(r['all_needs'] for r in g)}
                    for k in ('supported', 'mixed', 'followup') for g in [[r for r in sup if r['kind'] == k]] if g},
        'missing_items': len(mis),
        'missing_refused_before_model': sum(not r['model_called'] for r in mis),
        'missing_law_named': sum(r['reason'] == 'law_not_in_database' or 'غير موجود' in r['notice'] for r in mis),
        'offtopic_items': len(off),
        'offtopic_stopped': sum(not r['model_called'] for r in off),
        'offtopic_articles_sent': sum(r['n_evidence'] for r in off),
        'median_secs': round(statistics.median(r['secs'] for r in rows), 3),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', required=True)
    ap.add_argument('--set', required=True, action='append')
    ap.add_argument('--out')
    args = ap.parse_args()
    os.environ.setdefault('LAW_ENABLE_SEMANTIC', '0')
    con = sqlite3.connect(Path(args.db).resolve().as_uri() + '?mode=ro', uri=True)
    con.row_factory = sqlite3.Row
    items = [json.loads(l) for s in args.set for l in Path(s).read_text(encoding='utf-8').splitlines() if l.strip()]
    rows = [run_item(con, it) for it in items]
    summary = summarize(rows)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if args.out:
        Path(args.out).write_text(json.dumps({'summary': summary, 'rows': rows}, ensure_ascii=False, indent=1), encoding='utf-8')


if __name__ == '__main__':
    main()

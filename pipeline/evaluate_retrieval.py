"""Offline retrieval evaluation; unjudged diagnostics are never treated as relevant."""
import argparse
import hashlib
import json
import math
import statistics
import time
from pathlib import Path

from . import db
from .search import search
from .search_hashem_preview import search_preview


def metrics(ranked, relevant, k):
    """Compute binary relevance metrics on unique IDs; skip cases without judgments."""
    if not relevant:
        return None
    ranked = ranked[:k]
    rel = {str(item) for item in relevant}
    seen = set()
    matches = []
    for item in ranked:
        item = str(item)
        matches.append(int(item in rel and item not in seen))
        seen.add(item)
    found = sum(matches)
    dcg = sum(v / math.log2(i + 2) for i, v in enumerate(matches))
    ideal = sum(1 / math.log2(i + 2) for i in range(min(len(rel), k)))
    return {'recall': found / len(rel), 'precision': found / k,
            'reciprocal_rank': next((1 / (i + 1) for i, v in enumerate(matches) if v), 0),
            'ndcg': dcg / ideal}


def evaluate(cases, retrieve, label, corpus_hash):
    seen_ids, group_splits = set(), {}
    for case in cases:
        if case['id'] in seen_ids:
            raise ValueError('Case IDs must be unique')
        seen_ids.add(case['id'])
        if case.get('corpus_sha256') and case['corpus_sha256'] != corpus_hash:
            raise ValueError('Reviewed case corpus hash differs from the evaluated corpus')
        if case.get('reviewed') is True and case.get('no_evidence') is True and case.get('relevant_ids'):
            raise ValueError('A reviewed no-evidence case cannot have relevant IDs')
        if case.get('group') and case.get('split'):
            previous = group_splits.setdefault(case['group'], case['split'])
            if previous != case['split']:
                raise ValueError('A scenario group cannot cross evaluation splits')
    rows = []
    for case in cases:
        start = time.perf_counter()
        ranked = [str(x) for x in retrieve(case['question'])]
        elapsed = (time.perf_counter() - start) * 1000
        relevant = [str(x) for x in case.get('relevant_ids', [])] if case.get('reviewed') is True else []
        rows.append({'id': case['id'], 'returned_ids': ranked, 'elapsed_ms': round(elapsed, 3),
                     'judged': bool(relevant), 'reviewed_no_evidence': case.get('reviewed') is True and case.get('no_evidence') is True,
                     'metrics': {str(k): metrics(ranked, relevant, k) for k in (3, 5, 10)}})
    timings = [r['elapsed_ms'] for r in rows]
    judged = [r for r in rows if r['judged']]
    aggregates = {}
    for k in (3, 5, 10):
        aggregates[str(k)] = {metric: statistics.mean(r['metrics'][str(k)][metric] for r in judged)
                              for metric in ('recall', 'precision', 'reciprocal_rank', 'ndcg')} if judged else None
    negatives = [r for r in rows if r['reviewed_no_evidence']]
    return {'configuration': label, 'corpus_sha256': corpus_hash, 'cases': len(rows), 'judged_cases': len(judged),
            'reviewed_no_evidence_cases': len(negatives),
            'no_evidence_empty_rate': sum(not r['returned_ids'] for r in negatives) / len(negatives) if negatives else None,
            'empty_rate': sum(not r['returned_ids'] for r in rows) / len(rows) if rows else None,
            'latency_ms_median': statistics.median(timings) if timings else None,
            'aggregate': aggregates, 'results': rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', type=Path, required=True)
    parser.add_argument('--corpus', choices=('main', 'hashem'), required=True)
    parser.add_argument('--db', type=Path, default=db.DB_PATH)
    parser.add_argument('--preview', type=Path, default=Path('data/hashem/processed-v1'))
    parser.add_argument('--output', type=Path, help='Write a new JSON result file; never overwrites')
    args = parser.parse_args()
    with args.cases.open(encoding='utf-8') as stream:
        cases = [json.loads(line) for line in stream if line.strip()]
    if len({c['id'] for c in cases}) != len(cases):
        parser.error('Case IDs must be unique')
    corpus_path = args.db if args.corpus == 'main' else args.preview / 'search_preview.sqlite3'
    with corpus_path.open('rb') as stream:
        digest = hashlib.sha256()
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    if args.corpus == 'main':
        con = db.connect_ro(args.db)
        try:
            result = evaluate(cases, lambda q: [h['id'] for h in search(con, q, 10)['hits']], 'main_keyword', digest.hexdigest())
        finally:
            con.close()
    else:
        result = evaluate(cases, lambda q: [h['chunk']['id'] for h in search_preview(args.preview, q, 10)], 'hashem_preview', digest.hexdigest())
    result['cases_sha256'] = hashlib.sha256(args.cases.read_bytes()).hexdigest()
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('x', encoding='utf-8', newline='\n') as output:
            output.write(rendered + '\n')
    print(rendered)


if __name__ == '__main__':
    main()

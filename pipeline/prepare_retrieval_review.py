"""Create an unjudged, read-only retrieval review packet for a legal reviewer."""
import argparse
import hashlib
import json
from pathlib import Path

from . import db
from .search import search


def prepare(cases, retrieve, corpus_sha256):
    """Return evidence for review, never a relevance or legal verification decision."""
    if len({case['id'] for case in cases}) != len(cases):
        raise ValueError('Case IDs must be unique')
    rows = []
    for case in cases:
        result = retrieve(case['question'])
        candidates = []
        for hit in result['hits']:
            article, law, document = hit['article'], hit['legislation'], hit['document']
            candidates.append({
                'article_id': hit['id'], 'legislation_title': law['title'],
                'legal_status': law['status'], 'article_label': article['label'],
                'text_as_extracted': article['text'], 'page_from': article['pageFrom'],
                'page_to': article['pageTo'], 'verification': article['verification'],
                'extraction_method': article['method'], 'source_url': document['url'],
                'document_version_id': document['versionId'], 'document_sha256': document['sha256'],
                'relevance': None, 'review_note': None,
            })
        rows.append({'id': case['id'], 'question': case['question'], 'corpus_sha256': corpus_sha256,
                     'retrieval_reason': result.get('reason'), 'candidates': candidates,
                     'reviewed': False, 'reviewer': None, 'reviewed_at': None,
                     'no_evidence': None, 'review_note': None})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--cases', required=True, type=Path)
    parser.add_argument('--db', required=True, type=Path, help='Existing working database; opened read-only')
    parser.add_argument('--output', required=True, type=Path, help='New JSONL file; never overwritten')
    args = parser.parse_args()
    with args.cases.open(encoding='utf-8') as stream:
        cases = [json.loads(line) for line in stream if line.strip()]
    digest = hashlib.sha256()
    with args.db.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    con = db.connect_ro(args.db)
    try:
        rows = prepare(cases, lambda question: search(con, question, 10), digest.hexdigest())
    finally:
        con.close()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(f'Created {len(rows)} unreviewed cases at {args.output}')


if __name__ == '__main__':
    main()

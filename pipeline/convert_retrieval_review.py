"""Convert explicit human judgments from a review packet into evaluation cases."""
import argparse
from datetime import datetime
import json
from pathlib import Path


def convert(rows):
    output = []
    seen = set()
    for row in rows:
        if row['id'] in seen:
            raise ValueError('Duplicate case ID')
        seen.add(row['id'])
        if row.get('reviewed') is not True:
            raise ValueError(f"Case {row['id']} has not been reviewed")
        if not isinstance(row.get('reviewer'), str) or not row['reviewer'].strip():
            raise ValueError('Reviewer identity is required')
        try:
            stamp = datetime.fromisoformat(row.get('reviewed_at', '').replace('Z', '+00:00'))
            if stamp.utcoffset() is None:
                raise ValueError('timezone required')
        except (ValueError, TypeError, AttributeError):
            raise ValueError('Review timestamp must be ISO 8601 with timezone') from None
        candidates = row['candidates']
        if any(type(c.get('relevance')) is not bool for c in candidates):
            raise ValueError('Every candidate requires an explicit relevance judgment')
        relevant = [str(c['article_id']) for c in candidates if c['relevance']]
        no_evidence = row.get('no_evidence')
        if type(no_evidence) is not bool:
            raise ValueError('An explicit no_evidence judgment is required')
        if no_evidence and (relevant or not isinstance(row.get('review_note'), str) or not row['review_note'].strip()):
            raise ValueError('No-evidence judgments require a note and no relevant candidates')
        if not no_evidence and not relevant:
            raise ValueError('Record relevant candidates or an explicitly supported no-evidence judgment')
        output.append({'id': row['id'], 'question': row['question'], 'reviewed': True,
                       'reviewer': row['reviewer'], 'reviewed_at': row['reviewed_at'],
                       'corpus_sha256': row['corpus_sha256'], 'relevant_ids': relevant,
                       'no_evidence': no_evidence, 'review_note': row.get('review_note')})
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with args.input.open(encoding='utf-8') as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    result = convert(rows)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8', newline='\n') as stream:
        for row in result:
            stream.write(json.dumps(row, ensure_ascii=False) + '\n')
    print(f'Converted {len(result)} reviewed cases to {args.output}')


if __name__ == '__main__':
    main()

"""Search an offline, unverified Hashem preview. Never use results as legal conclusions."""
import argparse
import json
import sqlite3
from pathlib import Path

from .arabic import index_text, query_term_groups


def search_preview(directory: Path, question: str, limit: int = 5) -> list[dict]:
    if not 1 <= limit <= 20 or not question.strip() or len(question) > 500:
        raise ValueError('Question or limit is invalid')
    groups = query_term_groups(question)
    if len(groups) < 2:
        return []
    # Query terms are normalized by query_term_groups; quotes protect FTS syntax.
    expression = ' OR '.join('(' + ' OR '.join('"' + term + '"*' for term in group) + ')' for group in groups)
    connection = sqlite3.connect((directory / 'search_preview.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)
    try:
        candidates = connection.execute('SELECT chunk_id, bm25(chunks) FROM chunks WHERE chunks MATCH ? ORDER BY bm25(chunks) LIMIT ?', (expression, 300)).fetchall()
    finally:
        connection.close()
    with (directory / 'chunks.jsonl').open(encoding='utf-8') as source:
        chunks = {item['id']: item for item in map(json.loads, source)}
    with (directory / 'documents.jsonl').open(encoding='utf-8') as source:
        documents = {item['id']: item for item in map(json.loads, source)}
    # Conversation-like questions include many words that never appear in law.
    # Require independent concepts, but do not require every incidental word.
    # The body must match at least one concept; a title alone is never enough.
    eligible = []
    minimum = max(2, (len(groups) + 1) // 2)
    for chunk_id, score in candidates:
        item = chunks[chunk_id]
        body_tokens = set(item['search_text'].split())
        title_tokens = set(index_text(documents[item['document_id']]['title']).split())
        def matches(group, tokens):
            return any(token.startswith(term) for term in group for token in tokens)
        body_matches = sum(matches(group, body_tokens) for group in groups)
        matched = sum(matches(group, body_tokens | title_tokens) for group in groups)
        if body_matches and matched >= minimum:
            eligible.append((matched, -score, chunk_id))
    eligible.sort(reverse=True)
    results = []
    by_hash = {}
    for _, _, chunk_id in eligible:
        item = chunks[chunk_id]
        body_tokens = set(item['search_text'].split())
        # A law title match alone is not evidence about the question.
        if not any(any(token.startswith(term) for token in body_tokens) for group in groups for term in group):
            continue
        document_title = documents[item['document_id']]['title']
        text_hash = item.get('text_sha256')
        if text_hash and text_hash in by_hash:
            by_hash[text_hash]['other_occurrences'].append({
                'chunk_id': item['id'], 'document_id': item['document_id'], 'document_title': document_title,
                'source_url': item['source_url'], 'article_number_as_supplied': item['article_number_as_supplied'],
                'heading_number_detected': item['heading_number_detected'], 'number_check': item['number_check'],
                'verification': item['verification'], 'review_reasons': item['review_reasons'],
                'page_from': item['page_from'], 'page_to': item['page_to']})
            continue
        if len(results) >= limit:
            continue
        entry = {'document_title': document_title, 'chunk': item, 'other_occurrences': []}
        results.append(entry)
        if text_hash:
            by_hash[text_hash] = entry
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('question')
    parser.add_argument('--directory', type=Path, default=Path('data/hashem/processed-v1'))
    parser.add_argument('--limit', type=int, default=5)
    args = parser.parse_args()
    print(json.dumps({'notice': 'Offline preview: all material is unverified and requires review.',
                      'results': search_preview(args.directory, args.question, args.limit)}, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()

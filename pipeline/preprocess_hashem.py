"""Prepare the supplied Hashem CSVs for offline review, without changing legal data.

The resulting index is an experimental search preview, not a source of verified law.
Each run creates a new output directory and refuses to overwrite an existing one.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sqlite3
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, unquote

from .arabic import index_text, to_western_digits

FILES = ('legal_documents.csv', 'legal_chunks.csv', 'faqs.csv')
HEADING = re.compile(r'^\s*الماد[ةه]\s*\(?\s*([0-9٠-٩۰-۹]+)\s*\)?')


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def load_csv(path: Path, required: set[str]) -> list[dict[str, str]]:
    with path.open(encoding='utf-8-sig', newline='') as stream:
        reader = csv.DictReader(stream, skipinitialspace=True)
        if reader.fieldnames is None or not required.issubset(reader.fieldnames):
            raise ValueError(f'Missing expected columns in {path.name}')
        rows = list(reader)
    ids = [r.get('id', '').strip() for r in rows]
    if any(not i for i in ids) or len(ids) != len(set(ids)):
        raise ValueError(f'Missing or duplicate record IDs in {path.name}')
    return rows


def source_key(url: str) -> tuple[str, str]:
    parsed = urlsplit(url.strip())
    return (parsed.hostname or '').lower().removeprefix('www.'), unquote(parsed.path).rstrip('/').lower()


def has_official_url(url: str) -> bool:
    parsed = urlsplit(url.strip())
    host = (parsed.hostname or '').lower()
    return parsed.scheme == 'https' and not parsed.username and not parsed.password and (host == 'gov.jo' or host.endswith('.gov.jo'))


def prepare(input_dir: Path, output_dir: Path) -> dict:
    documents = load_csv(input_dir / FILES[0], {'id', 'title', 'year', 'source_url'})
    chunks = load_csv(input_dir / FILES[1], {'id', 'document_id', 'article_number', 'text', 'is_active'})
    faqs = load_csv(input_dir / FILES[2], {'id', 'question', 'answer', 'category', 'keywords', 'is_active'})
    hashes = {name: digest(input_dir / name) for name in FILES}
    docs_by_id = {d['id'].strip(): d for d in documents}
    if any(c.get('document_id', '').strip() not in docs_by_id for c in chunks):
        raise ValueError('Chunks refer to missing documents; nothing was written')

    # This operation is intentionally exclusive. Existing output is never replaced.
    output_dir.mkdir(parents=True, exist_ok=False)
    counts: Counter[str] = Counter()
    seen_urls: dict[tuple[str, str], str] = {}
    seen_chunks: dict[tuple[str, str, str], str] = {}
    preview = sqlite3.connect(output_dir / 'search_preview.sqlite3')
    try:
        preview.execute('CREATE VIRTUAL TABLE chunks USING fts5(chunk_id UNINDEXED, document_id UNINDEXED, title, body)')
        with (output_dir / 'documents.jsonl').open('x', encoding='utf-8', newline='\n') as doc_out, \
             (output_dir / 'chunks.jsonl').open('x', encoding='utf-8', newline='\n') as chunk_out, \
             (output_dir / 'faq_questions.jsonl').open('x', encoding='utf-8', newline='\n') as faq_out, \
             (output_dir / 'review.jsonl').open('x', encoding='utf-8', newline='\n') as review_out:
            def write(stream, obj):
                stream.write(json.dumps(obj, ensure_ascii=False) + '\n')

            for d in documents:
                did, url = d['id'].strip(), d['source_url'].strip()
                key = source_key(url)
                duplicate = seen_urls.get(key) if key[0] and key[1] else None
                if key[0] and key[1]:
                    seen_urls.setdefault(key, did)
                reasons = []
                if duplicate:
                    reasons.append('duplicate_source_url')
                if not has_official_url(url):
                    reasons.append('source_url_not_confirmed_official_https')
                if not (d.get('url_hash') or '').strip():
                    reasons.append('missing_url_hash')
                item = {'id': did, 'title': d['title'], 'year_as_supplied': d['year'], 'source_url': url,
                        'created_at_as_supplied': d.get('created_at'), 'url_hash_as_supplied': d.get('url_hash'),
                        'duplicate_url_of': duplicate, 'source_document_sha256': None,
                        'verification': 'unverified', 'legal_status': 'unknown', 'review_reasons': reasons}
                write(doc_out, item)
                counts['documents'] += 1
                if duplicate:
                    counts['duplicate_document_urls'] += 1
                    write(review_out, {'kind': 'document', 'id': did, 'reasons': reasons})

            for c in chunks:
                cid, did, text = c['id'].strip(), c['document_id'].strip(), c['text']
                claim = to_western_digits(c['article_number'].strip())
                heading = HEADING.match(text)
                supplied_number = int(claim) if claim.isdecimal() else None
                heading_number = int(to_western_digits(heading.group(1))) if heading else None
                if supplied_number is not None and heading_number is not None:
                    number_check = 'matches' if supplied_number == heading_number else 'mismatch'
                else:
                    number_check = 'unconfirmed'
                counts['article_number_' + number_check] += 1
                source_url = docs_by_id[did]['source_url'].strip()
                # Exact deduplication only; do not merge differing numbers or sources.
                chunk_key = (str(source_key(source_url)), claim, text)
                duplicate = seen_chunks.get(chunk_key)
                seen_chunks.setdefault(chunk_key, cid)
                reasons = ['not_human_verified', 'no_page_reference', 'extraction_method_unknown']
                if number_check != 'matches':
                    reasons.append('article_number_' + number_check)
                if duplicate:
                    reasons.append('exact_duplicate')
                    counts['duplicate_chunks'] += 1
                if c['is_active'].strip().lower() not in ('t', 'true', '1'):
                    reasons.append('not_active_in_export')
                if not has_official_url(source_url):
                    reasons.append('source_url_not_confirmed_official_https')
                item = {'id': cid, 'document_id': did, 'source_url': source_url, 'text_as_supplied': text,
                        'text_sha256': hashlib.sha256(text.encode('utf-8')).hexdigest(),
                        'search_text': index_text(text), 'article_number_as_supplied': c['article_number'],
                        'paragraph_number_as_supplied': c.get('paragraph_number'), 'is_active_as_supplied': c['is_active'],
                        'created_at_as_supplied': c.get('created_at'),
                        'heading_number_detected': heading_number, 'number_check': number_check,
                        'duplicate_of': duplicate, 'verification': 'unverified', 'legal_status': 'unknown',
                        'page_from': None, 'page_to': None, 'review_reasons': reasons}
                write(chunk_out, item)
                write(review_out, {'kind': 'chunk', 'id': cid, 'reasons': reasons})
                counts['chunks'] += 1
                if not duplicate and text.strip() and 'not_active_in_export' not in reasons:
                    preview.execute('INSERT INTO chunks(chunk_id, document_id, title, body) VALUES (?,?,?,?)',
                                    (cid, did, index_text(docs_by_id[did]['title']), item['search_text']))
                    counts['preview_indexed_chunks'] += 1

            for f in faqs:
                item = {'id': f['id'].strip(), 'question_as_supplied': f['question'],
                        'search_text': index_text(f['question']), 'category_as_supplied': f['category'],
                        'keywords_as_supplied': f['keywords'], 'answer_as_supplied': f['answer'],
                        'is_active_as_supplied': f['is_active'], 'created_at_as_supplied': f.get('created_at'),
                        'updated_at_as_supplied': f.get('updated_at'),
                        'verification': 'unverified', 'source_url': None,
                        'review_reasons': ['no_answer_source', 'not_human_verified', 'legal_currency_unknown']}
                write(faq_out, item)
                write(review_out, {'kind': 'faq', 'id': item['id'], 'reasons': item['review_reasons']})
                counts['faqs'] += 1
        preview.commit()
    finally:
        preview.close()
    manifest = {'format_version': 1, 'input_sha256': hashes, 'counts': dict(counts),
                'limitations': ['All legal content remains unverified.', 'No original PDFs, page references, extraction metadata or license were supplied.',
                                'The preview index is for evaluation only and must not be used as authority or a production answer source.',
                                'FAQ answers lack citations and must not be served as verified legal answers.']}
    with (output_dir / 'manifest.json').open('x', encoding='utf-8', newline='\n') as out:
        json.dump(manifest, out, ensure_ascii=False, indent=2)
        out.write('\n')
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input', type=Path, default=Path('data/hashem'))
    parser.add_argument('--output', type=Path, required=True, help='New directory; must not already exist')
    args = parser.parse_args()
    print(json.dumps(prepare(args.input, args.output)['counts'], ensure_ascii=False))


if __name__ == '__main__':
    main()

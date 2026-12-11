"""Opt-in incremental vector index, stored separately from the legal corpus.

Running this module sends article texts to OpenAI and may incur charges.
"""
import argparse
import hashlib
import json
import math
import os
import sqlite3
from pathlib import Path

from . import db

DEFAULT_INDEX = Path(os.getenv('LAW_EMBEDDING_DB_PATH', str(db.DATA / 'lawsimply-embeddings.db'))).expanduser()
DEFAULT_MODEL = 'text-embedding-3-large'


def content_hash(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def open_index(path=DEFAULT_INDEX):
    if str(path) != ':memory:':
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), timeout=30)
    con.execute('CREATE TABLE IF NOT EXISTS embeddings (article_id INTEGER NOT NULL, document_version_id INTEGER NOT NULL, model TEXT NOT NULL, text_hash TEXT NOT NULL, vector TEXT NOT NULL, PRIMARY KEY(article_id, model))')
    return con


def valid_vector(vector):
    return isinstance(vector, list) and bool(vector) and all(type(v) in (int, float) and math.isfinite(v) for v in vector) and any(vector)


def build_index(corpus, index, embed, model=DEFAULT_MODEL, limit=100, batch_size=16):
    """Index at most limit new or changed articles, committing only successful batches."""
    rows = corpus.execute("SELECT id, document_version_id, text FROM articles WHERE superseded_at IS NULL AND verification_status != 'rejected' ORDER BY id").fetchall()
    pending = []
    for row in rows:
        aid, version, text = row
        if not text.strip():
            continue
        # Bound inputs to avoid exceeding the embedding model's token limit.
        text = text[:12000]
        digest = content_hash(text)
        previous = index.execute('SELECT document_version_id, text_hash FROM embeddings WHERE article_id=? AND model=?', (aid, model)).fetchone()
        if previous and previous[0] == version and previous[1] == digest:
            continue
        pending.append((aid, version, text, digest))
        if len(pending) >= limit:
            break
    completed = 0
    for start in range(0, len(pending), batch_size):
        batch = pending[start:start + batch_size]
        vectors = embed([item[2] for item in batch], model)
        if len(vectors) != len(batch) or not all(valid_vector(v) for v in vectors) or len({len(v) for v in vectors}) != 1:
            raise ValueError('Embedding provider returned invalid vectors')
        with index:
            index.executemany('INSERT OR REPLACE INTO embeddings(article_id, document_version_id, model, text_hash, vector) VALUES (?,?,?,?,?)',
                              [(item[0], item[1], model, item[3], json.dumps(vector, separators=(',', ':'))) for item, vector in zip(batch, vectors)])
        completed += len(batch)
    return completed


def cosine(a, b):
    if len(a) != len(b) or not valid_vector(a) or not valid_vector(b):
        return None
    return sum(x*y for x, y in zip(a, b)) / math.sqrt(sum(x*x for x in a) * sum(y*y for y in b))


def vector_search(corpus, index, vector, model=DEFAULT_MODEL, limit=20):
    """Return only live, matching-version, unchanged, non-rejected articles."""
    ranked = []
    for aid, version, digest, encoded in index.execute('SELECT article_id, document_version_id, text_hash, vector FROM embeddings WHERE model=?', (model,)):
        row = corpus.execute("SELECT text FROM articles WHERE id=? AND document_version_id=? AND superseded_at IS NULL AND verification_status != 'rejected'", (aid, version)).fetchone()
        if not row or content_hash(row[0][:12000]) != digest:
            continue
        try:
            score = cosine(vector, json.loads(encoded))
        except (ValueError, TypeError):
            continue
        if score is not None:
            ranked.append((score, aid))
    return sorted(ranked, reverse=True)[:limit]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--limit', type=int, default=100)
    parser.add_argument('--model', default=os.getenv('OPENAI_EMBEDDING_MODEL', DEFAULT_MODEL))
    parser.add_argument('--confirm-send-to-openai', action='store_true')
    args = parser.parse_args()
    if not args.confirm_send_to_openai or not 1 <= args.limit <= 10000:
        parser.error('Specify --confirm-send-to-openai and a limit from 1 to 10000')
    if not os.getenv('OPENAI_API_KEY'):
        parser.error('OPENAI_API_KEY is required')
    from openai import OpenAI
    client = OpenAI(timeout=30, max_retries=2)
    def embed(texts, model):
        response = client.embeddings.create(model=model, input=texts)
        return [entry.embedding for entry in sorted(response.data, key=lambda e: e.index)]
    corpus, index = db.connect_ro(), open_index()
    try:
        print(f'Indexed {build_index(corpus, index, embed, args.model, args.limit)} articles')
    finally:
        corpus.close()
        index.close()


if __name__ == '__main__':
    main()

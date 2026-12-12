"""Local semantic index over live articles (no data leaves the machine).

  python -m pipeline.vectors build            # embed new/changed live articles (incremental)
  python -m pipeline.vectors status           # coverage of the index vs the live corpus
  python -m pipeline.vectors query "سؤال"     # nearest articles (debugging)

Model: a multilingual sentence-transformers retrieval model (default intfloat/multilingual-e5-small, which
understands Arabic; override with LAW_EMBED_MODEL). Long articles are split into overlapping windows so no part
of an article is dropped from the index; an article's similarity is its best window.

The index lives in its own SQLite file (LAW_VECTOR_DB_PATH, default data/lawsimply-vectors.db); the legislation
database is opened read-only and never modified. Rows are keyed by article id + document version + text hash,
so superseded, changed or rejected articles are never returned.
"""
from __future__ import annotations

import argparse
import hashlib
import os
import sqlite3
import sys
import threading
import time
from pathlib import Path

from . import db

DEFAULT_MODEL = 'intfloat/multilingual-e5-small'
WINDOW_CHARS = 900     # ~ 250-350 tokens of Arabic for the e5 tokenizer (max 512)
OVERLAP_CHARS = 150


def vector_db_path() -> Path:
    return Path(os.getenv('LAW_VECTOR_DB_PATH', str(db.configured_path().parent / 'lawsimply-vectors.db'))).expanduser().resolve()


def model_name() -> str:
    return os.getenv('LAW_EMBED_MODEL', DEFAULT_MODEL)


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def windows(text: str, size: int = WINDOW_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    """Split on whitespace into overlapping windows that together cover the whole text."""
    text = ' '.join(text.split())
    if len(text) <= size:
        return [text] if text else []
    out, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            cut = text.rfind(' ', start + size // 2, end)
            end = cut if cut > start else end
        out.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [w for w in out if w]


_model_lock = threading.Lock()
_models: dict = {}


def load_model(name: str | None = None):
    name = name or model_name()
    with _model_lock:
        if name not in _models:
            os.environ.setdefault('HF_HUB_DISABLE_TELEMETRY', '1')
            from sentence_transformers import SentenceTransformer  # optional dependency
            _models[name] = SentenceTransformer(name, device='cpu')
        return _models[name]


def _prefix(kind: str, name: str) -> str:
    # e5 models are trained with "query: " / "passage: " prefixes.
    return f'{kind}: ' if 'e5' in name.lower() else ''


def embed_passages(texts: list[str], name: str | None = None):
    name = name or model_name()
    m = load_model(name)
    return m.encode([_prefix('passage', name) + t for t in texts], batch_size=32, normalize_embeddings=True,
                    convert_to_numpy=True, show_progress_bar=False).astype('float32')


def embed_query(text: str, name: str | None = None):
    name = name or model_name()
    m = load_model(name)
    return m.encode([_prefix('query', name) + text], normalize_embeddings=True, convert_to_numpy=True,
                    show_progress_bar=False).astype('float32')[0]


def open_store(path: Path | str | None = None) -> sqlite3.Connection:
    path = Path(path) if path else vector_db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), timeout=30, check_same_thread=False)
    con.executescript('''
      CREATE TABLE IF NOT EXISTS chunks (
        article_id INTEGER NOT NULL, chunk_no INTEGER NOT NULL, model TEXT NOT NULL,
        document_version_id INTEGER NOT NULL, text_hash TEXT NOT NULL, dim INTEGER NOT NULL, vector BLOB NOT NULL,
        PRIMARY KEY(article_id, chunk_no, model));
      CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);''')
    return con


def passage_text(title: str, text: str) -> str:
    return f'{title}\n{text}'


def build(corpus: sqlite3.Connection, store: sqlite3.Connection, name: str | None = None, embed=None, limit: int | None = None,
          log=print) -> int:
    """Embed live, non-rejected articles whose (version, text) changed since the last build. Returns articles indexed."""
    import numpy as np
    name = name or model_name()
    embed = embed or (lambda texts: embed_passages(texts, name))
    rows = corpus.execute(
        "SELECT a.id, a.document_version_id, a.text, l.official_title FROM articles a JOIN legislation l ON l.id=a.legislation_id "
        "WHERE a.superseded_at IS NULL AND a.verification_status != 'rejected' ORDER BY a.id").fetchall()
    have = {(r[0]): (r[1], r[2]) for r in store.execute('SELECT article_id, document_version_id, text_hash FROM chunks WHERE model=? AND chunk_no=0', (name,))}
    live_ids = {r[0] for r in rows}
    stale = [aid for aid in have if aid not in live_ids]
    if stale:
        with store:
            store.executemany('DELETE FROM chunks WHERE article_id=? AND model=?', [(a, name) for a in stale])
    todo = [r for r in rows if r[2].strip() and have.get(r[0]) != (r[1], text_hash(r[2]))]
    if limit:
        todo = todo[:limit]
    done, t0 = 0, time.time()
    for start in range(0, len(todo), 64):
        batch = todo[start:start + 64]
        pieces, owners = [], []
        for aid, ver, text, title in batch:
            for i, w in enumerate(windows(text)):
                pieces.append(passage_text(title, w))
                owners.append((aid, i, ver, text_hash(text)))
        vecs = np.asarray(embed(pieces), dtype='float32')
        if vecs.shape[0] != len(pieces) or not np.isfinite(vecs).all():
            raise ValueError('Embedding model returned invalid vectors')
        with store:
            store.executemany('DELETE FROM chunks WHERE article_id=? AND model=?', [(b[0], name) for b in batch])
            store.executemany('INSERT INTO chunks(article_id, chunk_no, model, document_version_id, text_hash, dim, vector) VALUES (?,?,?,?,?,?,?)',
                              [(o[0], o[1], name, o[2], o[3], vecs.shape[1], vecs[i].tobytes()) for i, o in enumerate(owners)])
            store.execute('INSERT OR REPLACE INTO meta(key, value) VALUES (?, ?)', (f'built_at:{name}', db.now()))
        done += len(batch)
        log(f'[vectors] {done}/{len(todo)} articles ({len(pieces)} windows in batch) {time.time() - t0:.0f}s')
    return done


class VectorIndex:
    """In-memory matrix of the store, filtered to live, unchanged articles of the current corpus."""

    def __init__(self, corpus: sqlite3.Connection, store_path: Path | None = None, name: str | None = None):
        import numpy as np
        self.name = name or model_name()
        self.path = Path(store_path) if store_path else vector_db_path()
        if not self.path.is_file():
            raise FileNotFoundError(f'vector index not built: {self.path}')
        store = sqlite3.connect(self.path.resolve().as_uri() + '?mode=ro', uri=True)
        try:
            live = {r[0]: (r[1], text_hash(r[2])) for r in corpus.execute(
                "SELECT id, document_version_id, text FROM articles WHERE superseded_at IS NULL AND verification_status != 'rejected'")}
            ids, vecs = [], []
            for aid, ver, digest, blob in store.execute('SELECT article_id, document_version_id, text_hash, vector FROM chunks WHERE model=?', (self.name,)):
                if live.get(aid) == (ver, digest):
                    ids.append(aid)
                    vecs.append(np.frombuffer(blob, dtype='float32'))
        finally:
            store.close()
        if not vecs:
            raise FileNotFoundError('vector index has no rows for the current corpus/model')
        self.ids = np.asarray(ids)
        self.matrix = np.vstack(vecs)
        self.articles = len(set(ids))
        self.live_articles = len(live)

    def search(self, question: str, limit: int = 100, allowed: set[int] | None = None) -> list[tuple[float, int]]:
        import numpy as np
        sims = self.matrix @ embed_query(question, self.name)
        order = np.argsort(-sims)
        best: dict[int, float] = {}
        for i in order:
            aid = int(self.ids[i])
            if aid in best or (allowed is not None and aid not in allowed):
                continue
            best[aid] = float(sims[i])
            if len(best) >= limit:
                break
        return sorted(((s, a) for a, s in best.items()), reverse=True)


_index_cache: dict = {}
_index_lock = threading.Lock()


def get_index(corpus: sqlite3.Connection) -> VectorIndex:
    """Cached per (store file, mtime, model); rebuilt automatically after `build`."""
    path = vector_db_path()
    key = (str(path), path.stat().st_mtime if path.exists() else None, model_name(), str(db.configured_path()))
    with _index_lock:
        if key not in _index_cache:
            _index_cache.clear()
            _index_cache[key] = VectorIndex(corpus, path)
        return _index_cache[key]


def semantic_enabled() -> bool:
    return os.getenv('LAW_ENABLE_SEMANTIC', 'auto').lower() not in ('0', 'false', 'off') and vector_db_path().is_file()


def status(corpus: sqlite3.Connection) -> dict:
    path = vector_db_path()
    out = {'path': str(path), 'model': model_name(), 'exists': path.is_file(), 'indexed_articles': 0,
           'live_articles': corpus.execute("SELECT COUNT(*) FROM articles WHERE superseded_at IS NULL AND verification_status != 'rejected'").fetchone()[0]}
    if path.is_file():
        try:
            idx = VectorIndex(corpus, path)
            out.update(indexed_articles=idx.articles, windows=int(idx.matrix.shape[0]), dim=int(idx.matrix.shape[1]))
        except FileNotFoundError as e:
            out['error'] = str(e)
    out['complete'] = out['indexed_articles'] == out['live_articles']
    return out


def main():
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, 'reconfigure'):
            s.reconfigure(encoding='utf-8', errors='replace')
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('command', choices=('build', 'status', 'query'))
    ap.add_argument('text', nargs='?')
    ap.add_argument('--limit', type=int)
    a = ap.parse_args()
    corpus = db.connect_ro()
    try:
        if a.command == 'build':
            store = open_store()
            try:
                print(f'Indexed {build(corpus, store, limit=a.limit)} articles into {vector_db_path()} with {model_name()}')
            finally:
                store.close()
            print(status(corpus))
        elif a.command == 'status':
            print(status(corpus))
        else:
            for s, aid in VectorIndex(corpus).search(a.text or '', 10):
                t = corpus.execute('SELECT a.article_label, l.official_title, substr(a.text,1,120) FROM articles a JOIN legislation l ON l.id=a.legislation_id WHERE a.id=?', (aid,)).fetchone()
                print(f'{s:.3f} {aid} {t[1]} | {t[0]} | {" ".join(t[2].split())}')
    finally:
        corpus.close()


if __name__ == '__main__':
    main()

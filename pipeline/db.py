"""SQLite schema for the legislation corpus. Append-only for versions: nothing is overwritten
without a superseded_at timestamp or a verification_log entry."""
from __future__ import annotations

import os
import sqlite3
import os
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / 'data'
# Absolute, independent of the working directory. LAWSIMPLY_DB may point at another copy of the corpus.
DB_PATH = Path(os.environ['LAWSIMPLY_DB']).expanduser().resolve() if os.environ.get('LAWSIMPLY_DB') else DATA / 'lawsimply.db'


class DatabaseMissing(FileNotFoundError):
    """The legislation database file does not exist; the API never creates an empty one."""


def missing_db_message(path: Path | str) -> str:
    return (f'Legislation database not found: {Path(path)}\n'
            'The database is not stored in git (.gitignore excludes data/*.db*). Either:\n'
            '  - copy a verified lawsimply.db (and data/raw/ for original PDFs) into the data/ folder, or\n'
            '  - set LAWSIMPLY_DB to the absolute path of an existing lawsimply.db, or\n'
            '  - rebuild it from the official sources with `npm run ingest` (network + OCR required).\n'
            'See README.md, section "Database setup".')

SCHEMA = """
PRAGMA foreign_keys=ON;

CREATE TABLE IF NOT EXISTS sources (
  id INTEGER PRIMARY KEY, key TEXT UNIQUE NOT NULL, name TEXT NOT NULL, base_url TEXT NOT NULL,
  authority TEXT, kind TEXT NOT NULL, list_paths TEXT NOT NULL,
  access_status TEXT DEFAULT 'unknown',  -- ok | blocked_bot_protection | http_error | unreachable
  access_note TEXT, last_crawled_at TEXT
);

CREATE TABLE IF NOT EXISTS documents (
  id INTEGER PRIMARY KEY, source_id INTEGER NOT NULL REFERENCES sources(id),
  url TEXT UNIQUE NOT NULL, list_page_url TEXT, list_title TEXT, file_size_label TEXT, file_ext TEXT,
  discovered_at TEXT NOT NULL, last_seen_at TEXT NOT NULL,
  download_status TEXT DEFAULT 'pending',  -- pending | ok | failed | unsupported
  download_error TEXT, last_download_at TEXT
);

CREATE TABLE IF NOT EXISTS document_versions (
  id INTEGER PRIMARY KEY, document_id INTEGER NOT NULL REFERENCES documents(id),
  version_no INTEGER NOT NULL, sha256 TEXT NOT NULL, path TEXT NOT NULL, bytes INTEGER, content_type TEXT,
  retrieved_at TEXT NOT NULL, last_checked_at TEXT NOT NULL, superseded_at TEXT, is_current INTEGER NOT NULL DEFAULT 1,
  UNIQUE(document_id, sha256)
);

CREATE TABLE IF NOT EXISTS extraction_jobs (
  id INTEGER PRIMARY KEY, document_version_id INTEGER NOT NULL REFERENCES document_versions(id),
  extractor_version TEXT NOT NULL, method TEXT,  -- pdf_text | ocr | html
  status TEXT NOT NULL,  -- running | ok | low_quality | needs_ocr | failed
  pages INTEGER, confidence REAL, quality_json TEXT, error TEXT, started_at TEXT NOT NULL, finished_at TEXT
);

CREATE TABLE IF NOT EXISTS pages (
  id INTEGER PRIMARY KEY, extraction_job_id INTEGER NOT NULL REFERENCES extraction_jobs(id) ON DELETE CASCADE,
  page_no INTEGER NOT NULL, method TEXT NOT NULL, text TEXT NOT NULL, confidence REAL
);

CREATE TABLE IF NOT EXISTS legislation (
  id INTEGER PRIMARY KEY, ident_key TEXT UNIQUE NOT NULL,
  official_title TEXT NOT NULL, title_normalized TEXT NOT NULL,
  leg_type TEXT NOT NULL,  -- constitution | law | amending_law | regulation | amending_regulation | instructions | other
  number INTEGER, year INTEGER,
  issuing_authority TEXT,       -- NULL unless stated in the document
  publication_date TEXT, gazette_number TEXT, publication_evidence TEXT,
  effective_date TEXT, effective_rule TEXT,
  status TEXT NOT NULL DEFAULT 'unknown',  -- in_force | amended | repealed | unknown (never inferred)
  status_note TEXT,
  consolidation TEXT NOT NULL DEFAULT 'unknown',  -- original | amending | publisher_consolidated | unknown
  consolidation_note TEXT,
  metadata_source TEXT, created_at TEXT NOT NULL, updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS legislation_versions (
  id INTEGER PRIMARY KEY, legislation_id INTEGER NOT NULL REFERENCES legislation(id),
  document_version_id INTEGER NOT NULL REFERENCES document_versions(id), created_at TEXT NOT NULL,
  UNIQUE(legislation_id, document_version_id)
);

CREATE TABLE IF NOT EXISTS amendments (
  id INTEGER PRIMARY KEY, amending_legislation_id INTEGER NOT NULL REFERENCES legislation(id),
  target_title TEXT NOT NULL, target_legislation_id INTEGER REFERENCES legislation(id), match_method TEXT,
  UNIQUE(amending_legislation_id, target_title)
);

CREATE TABLE IF NOT EXISTS articles (
  id INTEGER PRIMARY KEY, legislation_id INTEGER NOT NULL REFERENCES legislation(id),
  document_version_id INTEGER NOT NULL REFERENCES document_versions(id),
  extraction_job_id INTEGER NOT NULL REFERENCES extraction_jobs(id),
  seq INTEGER NOT NULL, kind TEXT NOT NULL DEFAULT 'article',  -- article | preamble | unnumbered
  article_number INTEGER, article_label TEXT NOT NULL,
  text TEXT NOT NULL,               -- exact extracted text (bidi control marks removed only)
  page_from INTEGER, page_to INTEGER,
  extraction_method TEXT NOT NULL, confidence REAL,
  verification_status TEXT NOT NULL DEFAULT 'unverified',  -- unverified | verified | rejected
  verified_by TEXT, verified_at TEXT, verification_note TEXT,
  created_at TEXT NOT NULL, superseded_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_articles_leg ON articles(legislation_id, article_number);
CREATE INDEX IF NOT EXISTS idx_articles_live ON articles(superseded_at);

CREATE VIRTUAL TABLE IF NOT EXISTS articles_fts USING fts5(
  article_id UNINDEXED, title, body, tokenize = 'unicode61 remove_diacritics 2'
);

CREATE TABLE IF NOT EXISTS verification_log (
  id INTEGER PRIMARY KEY, article_id INTEGER NOT NULL REFERENCES articles(id),
  status_from TEXT, status_to TEXT NOT NULL, by_whom TEXT NOT NULL, note TEXT, at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ingestion_runs (
  id INTEGER PRIMARY KEY, command TEXT NOT NULL, started_at TEXT NOT NULL, finished_at TEXT, summary TEXT
);

CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY, at TEXT NOT NULL, level TEXT NOT NULL, stage TEXT NOT NULL,
  ref TEXT, message TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def configured_path() -> Path:
    return Path(os.environ['LAW_DB_PATH']).expanduser().resolve() if os.getenv('LAW_DB_PATH') else DB_PATH


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    path = path if path is not None else configured_path()
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path), timeout=30)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


<<<<<<< HEAD
def connect_ro(path: Path | str = DB_PATH) -> sqlite3.Connection:
    """Read-only connection for the API: never writes, never creates the file or journal files."""
    p = Path(path).expanduser().resolve()
    if not p.is_file():
        raise DatabaseMissing(missing_db_message(p))
    # as_uri() percent-encodes spaces, Arabic and URI-special characters (#, ?, %) in Windows paths.
    con = sqlite3.connect(p.as_uri() + '?mode=ro', uri=True, timeout=30, check_same_thread=False)
=======
def connect_ro(path: Path | str | None = None) -> sqlite3.Connection:
    """Read-only connection for the API: never writes, never creates journal files."""
    path = path if path is not None else configured_path()
    con = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True, timeout=30, check_same_thread=False)
>>>>>>> 9f840976c3344e0602a9744256efb636f05f6f9d
    con.row_factory = sqlite3.Row
    return con


def log(con: sqlite3.Connection, level: str, stage: str, message: str, ref: str | None = None) -> None:
    con.execute('INSERT INTO events(at, level, stage, ref, message) VALUES (?,?,?,?,?)', (now(), level, stage, ref, message[:2000]))
    con.commit()
    print(f'[{level}] {stage}: {message[:300]}' + (f' ({ref[:120]})' if ref else ''), flush=True)

"""Read-only review queue for people checking extracted legal text against its source."""
from __future__ import annotations

import argparse
import json
import sys

from . import db


def candidates(con, limit=50):
    """Return unverified live articles, prioritising OCR and lower extraction confidence.

    Priority is an operational triage hint, not a legal relevance or verification judgment.
    No source or verification status is changed.
    """
    if not 1 <= limit <= 1000:
        raise ValueError('limit must be between 1 and 1000')
    rows = con.execute("""
        SELECT a.id, l.official_title, a.article_label, a.page_from, a.page_to,
               a.extraction_method, a.confidence, a.verification_status,
               d.url, dv.id AS version_id, dv.sha256, dv.retrieved_at
        FROM articles a
        JOIN legislation l ON l.id = a.legislation_id
        JOIN document_versions dv ON dv.id = a.document_version_id
        JOIN documents d ON d.id = dv.document_id
        WHERE a.superseded_at IS NULL AND a.verification_status = 'unverified'
        ORDER BY CASE WHEN a.extraction_method = 'ocr' THEN 0 ELSE 1 END,
                 CASE WHEN a.confidence IS NULL THEN 0 ELSE 1 END, a.confidence, a.id
        LIMIT ?
    """, (limit,)).fetchall()
    return [dict(row) for row in rows]


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--db', required=True, help='Existing corpus database; opened read-only')
    parser.add_argument('--limit', type=int, default=50)
    args = parser.parse_args()
    if not 1 <= args.limit <= 1000:
        parser.error('--limit must be between 1 and 1000')
    con = db.connect_ro(args.db)
    try:
        print(json.dumps({'review_required': True, 'items': candidates(con, args.limit)}, ensure_ascii=False, indent=2))
    finally:
        con.close()


if __name__ == '__main__':
    main()

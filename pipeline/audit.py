"""Segmentation audit:  python -m pipeline.audit  [title-prefix ...]
Re-runs segmentation on stored pages (read-only) and prints article counts per document."""
import sys

from . import db
from .segment import segment

sys.stdout.reconfigure(encoding='utf-8')


def main(prefixes):
    con = db.connect()
    rows = con.execute("SELECT MAX(j.id) AS jid, d.list_title, j.method, j.pages FROM extraction_jobs j "
                       "JOIN document_versions dv ON dv.id=j.document_version_id JOIN documents d ON d.id=dv.document_id "
                       "WHERE dv.is_current=1 AND j.status IN ('ok','low_quality') GROUP BY dv.id ORDER BY j.method, d.list_title").fetchall()
    for r in rows:
        if prefixes and not any((r['list_title'] or '').startswith(p) for p in prefixes):
            continue
        pages = [(p['page_no'], p['text']) for p in con.execute('SELECT page_no, text FROM pages WHERE extraction_job_id=? ORDER BY page_no', (r['jid'],))]
        ch = segment(pages)
        nums = [c['number'] for c in ch if c['number']]
        print(f"{r['method']:18} {r['pages']:4}p numbered={len(nums):4} uncertain={sum(c['label'] == 'مادة رقمها غير مؤكد' for c in ch):3} "
              f"unreadable={sum(c['label'] == 'مادة رقمها غير مقروء' for c in ch):3} max={max(nums) if nums else '-':>4} | {(r['list_title'] or '')[:55]}")


if __name__ == '__main__':
    main(sys.argv[1:])

"""Re-segment, from stored pages, only the OCR extraction jobs that produce the live articles — on a WORKING COPY.

Usage (from the project root):
    python scripts/rebuild_ocr_working_copy.py data/lawsimply.db data/lawsimply-working-ocr.db

The source database is opened read-only and copied with SQLite's backup API; only the copy is rebuilt.
Old articles are kept (superseded) in the copy; nothing is deleted. Refuses a target whose name lacks "working".
"""
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pipeline import db  # noqa: E402
from pipeline.build import build_from_job  # noqa: E402


def main(source: str, target: str) -> dict:
    src, dst = Path(source).resolve(), Path(target).resolve()
    if 'working' not in dst.name:
        raise SystemExit('refusing to rebuild a database whose file name does not contain "working"')
    if src == dst:
        raise SystemExit('source and target must differ')
    if dst.exists():
        raise SystemExit(f'{dst} already exists; remove it or choose another name')
    s = sqlite3.connect(f'file:{src.as_posix()}?mode=ro', uri=True)
    d = sqlite3.connect(dst)
    s.backup(d)
    s.close()
    d.close()
    con = db.connect(dst)
    jobs = [r[0] for r in con.execute("SELECT DISTINCT extraction_job_id FROM articles "
                                      "WHERE superseded_at IS NULL AND extraction_method='ocr'")]
    t = time.time()
    out = {'source': str(src), 'working_copy': str(dst), 'ocr_jobs': len(jobs), 'articles_written': 0}
    for j in jobs:
        out['articles_written'] += build_from_job(con, j)['articles']
    out['integrity'] = con.execute('PRAGMA integrity_check').fetchone()[0]
    out['seconds'] = round(time.time() - t, 1)
    con.close()
    return out


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    print(json.dumps(main(sys.argv[1], sys.argv[2]), ensure_ascii=False))

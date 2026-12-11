"""Download documents, preserve originals by content hash, record new versions without overwriting."""
from __future__ import annotations

import hashlib
import time

import requests

from . import db
from .sources import DELAY_S, is_bot_challenge, session

SUPPORTED = {'pdf'}


def download(con, refresh: bool = False, limit: int | None = None, only: list[str] | None = None) -> dict:
    sess = session()
    q = ('SELECT d.*, s.key AS skey FROM documents d JOIN sources s ON s.id=d.source_id '
         "WHERE (? OR d.download_status IN ('pending','failed'))")
    rows = [r for r in con.execute(q, (1 if refresh else 0,)).fetchall() if not only or r['skey'] in only]
    if limit:
        rows = rows[:limit]
    stats = {'ok': 0, 'unchanged': 0, 'new_version': 0, 'failed': 0, 'unsupported': 0}
    for d in rows:
        if d['file_ext'] not in SUPPORTED:
            con.execute("UPDATE documents SET download_status='unsupported', download_error=? WHERE id=?", (f'unsupported format .{d["file_ext"]}', d['id']))
            con.commit()
            stats['unsupported'] += 1
            continue
        try:
            r = sess.get(d['url'], timeout=120)
            ctype = r.headers.get('content-type', '')
            if r.status_code != 200:
                raise RuntimeError(f'HTTP {r.status_code}')
            if 'html' in ctype and is_bot_challenge(r.text):
                raise RuntimeError('bot-protection challenge (not bypassed)')
            if b'%PDF' not in r.content[:1024]:  # some servers prepend CRLFs; bytes are stored exactly as served
                raise RuntimeError(f'not a PDF (content-type {ctype})')
        except Exception as e:  # noqa: BLE001
            con.execute("UPDATE documents SET download_status='failed', download_error=?, last_download_at=? WHERE id=?", (str(e)[:500], db.now(), d['id']))
            con.commit()
            db.log(con, 'error', 'download', str(e), d['url'])
            stats['failed'] += 1
            time.sleep(DELAY_S)
            continue

        sha = hashlib.sha256(r.content).hexdigest()
        cur = con.execute('SELECT * FROM document_versions WHERE document_id=? AND is_current=1', (d['id'],)).fetchone()
        if cur and cur['sha256'] == sha:
            con.execute('UPDATE document_versions SET last_checked_at=? WHERE id=?', (db.now(), cur['id']))
            stats['unchanged'] += 1
        else:
            path = db.DATA / 'raw' / d['skey'] / f'{sha[:20]}.pdf'
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                path.write_bytes(r.content)
            existing = con.execute('SELECT * FROM document_versions WHERE document_id=? AND sha256=?', (d['id'], sha)).fetchone()
            if cur:  # content changed -> keep old version, mark superseded
                con.execute('UPDATE document_versions SET is_current=0, superseded_at=? WHERE id=?', (db.now(), cur['id']))
                stats['new_version'] += 1
                db.log(con, 'info', 'download', f'content changed; version {cur["version_no"]} superseded', d['url'])
            if existing:  # reverted to an older known content
                con.execute('UPDATE document_versions SET is_current=1, superseded_at=NULL, last_checked_at=? WHERE id=?', (db.now(), existing['id']))
            else:
                n = con.execute('SELECT COALESCE(MAX(version_no),0)+1 FROM document_versions WHERE document_id=?', (d['id'],)).fetchone()[0]
                con.execute('INSERT INTO document_versions(document_id,version_no,sha256,path,bytes,content_type,retrieved_at,last_checked_at,is_current) '
                            'VALUES (?,?,?,?,?,?,?,?,1)', (d['id'], n, sha, str(path.relative_to(db.ROOT)).replace('\\', '/'), len(r.content), ctype, db.now(), db.now()))
            stats['ok'] += 1
        con.execute("UPDATE documents SET download_status='ok', download_error=NULL, last_download_at=? WHERE id=?", (db.now(), d['id']))
        con.commit()
        time.sleep(DELAY_S)
    db.log(con, 'info', 'download', f'{stats}')
    return stats

"""CLI:  python -m pipeline <command>

  discover   [--source moj,sjd]           crawl official list pages (incremental)
  download   [--refresh] [--limit N]       download new/failed docs; --refresh re-checks all for changes
  extract    [--reprocess] [--no-ocr] [--ocr-budget N]   extract text (layer or OCR) + build articles
  update                                    discover + download + extract (the normal incremental run)
  report     [--json]                       data-status report from the database
  search     "<query>"                      test retrieval from the CLI
  verify     --article ID --by NAME [--note TEXT] [--reject]   human verification of one article
"""
from __future__ import annotations

import argparse
import json
import sys

from . import db
from .build import build_from_job
from .extract import EXTRACTOR_VERSION, extract_version, ocr_available
from .fetch import download
from .search import search, stats
from .sources import discover

sys.stdout.reconfigure(encoding='utf-8')


def run_extract(con, reprocess=False, allow_ocr=True, budget=400, only_ids=None) -> dict:
    out = {'ok': 0, 'low_quality': 0, 'needs_ocr': 0, 'failed': 0, 'skipped': 0, 'articles': 0}
    dvs = con.execute('SELECT * FROM document_versions WHERE is_current=1 ORDER BY bytes').fetchall()
    for dv in dvs:
        if only_ids and dv['id'] not in only_ids:
            continue
        # decide on the LATEST job for this file version: a later needs_ocr/failed job means it must be retried
        latest = con.execute('SELECT status FROM extraction_jobs WHERE document_version_id=? AND extractor_version=? ORDER BY id DESC LIMIT 1',
                             (dv['id'], EXTRACTOR_VERSION)).fetchone()
        done = latest and latest['status'] in ('ok', 'low_quality')
        if done and not reprocess:
            out['skipped'] += 1
            continue
        r = extract_version(con, dv, allow_ocr=allow_ocr, ocr_page_budget=budget)
        out[r['status']] += 1
        if r['status'] in ('ok', 'low_quality'):
            b = build_from_job(con, r['job'])
            out['articles'] += b['articles']
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog='python -m pipeline')
    ap.add_argument('cmd', choices=['discover', 'download', 'extract', 'rebuild', 'update', 'report', 'search', 'verify'])
    ap.add_argument('query', nargs='?')
    ap.add_argument('--source')
    ap.add_argument('--refresh', action='store_true')
    ap.add_argument('--limit', type=int)
    ap.add_argument('--reprocess', action='store_true')
    ap.add_argument('--no-ocr', action='store_true')
    ap.add_argument('--ocr-budget', type=int, default=800, help='max pages per document to OCR')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--article', type=int)
    ap.add_argument('--by')
    ap.add_argument('--note')
    ap.add_argument('--reject', action='store_true')
    a = ap.parse_args(argv)
    con = db.connect()
    only = a.source.split(',') if a.source else None
    run = con.execute('INSERT INTO ingestion_runs(command, started_at) VALUES (?,?)', (' '.join(sys.argv[1:]), db.now())).lastrowid if a.cmd in ('discover', 'download', 'extract', 'update') else None
    con.commit()
    result = None
    if a.cmd in ('discover', 'update'):
        result = {'discover': discover(con, only)}
    if a.cmd in ('download', 'update'):
        result = {**(result or {}), 'download': download(con, refresh=a.refresh, limit=a.limit, only=only)}
    if a.cmd in ('extract', 'update'):
        if not ocr_available() and not a.no_ocr:
            print('[warn] OCR unavailable (need tesseract + pipeline/tessdata/ara.traineddata); scanned PDFs will be marked needs_ocr')
        result = {**(result or {}), 'extract': run_extract(con, a.reprocess, not a.no_ocr, a.ocr_budget)}
    if a.cmd == 'rebuild':  # re-segment from stored pages (no download / OCR); keeps history
        jobs = con.execute("SELECT dv.id AS dvid, (SELECT j.id FROM extraction_jobs j WHERE j.document_version_id=dv.id AND j.status!='running' "
                           "ORDER BY j.id DESC LIMIT 1) AS jid FROM document_versions dv WHERE dv.is_current=1").fetchall()
        out = {'documents': 0, 'articles': 0, 'withdrawn': 0}
        for row in jobs:
            jid = row['jid']
            st = con.execute('SELECT status FROM extraction_jobs WHERE id=?', (jid,)).fetchone() if jid else None
            if not st or st['status'] not in ('ok', 'low_quality'):
                # latest extraction rejected this file's text: withdraw older live articles from search (kept for history)
                stale = con.execute('SELECT id FROM articles WHERE document_version_id=? AND superseded_at IS NULL', (row['dvid'],)).fetchall()
                for (aid,) in stale:
                    con.execute('UPDATE articles SET superseded_at=? WHERE id=?', (db.now(), aid))
                    con.execute('DELETE FROM articles_fts WHERE rowid=?', (aid,))
                out['withdrawn'] += len(stale)
                con.commit()
                continue
            b = build_from_job(con, jid)
            out['documents'] += 1
            out['articles'] += b['articles']
        print(json.dumps({'rebuild': out}, ensure_ascii=False))
    if run:
        con.execute('UPDATE ingestion_runs SET finished_at=?, summary=? WHERE id=?', (db.now(), json.dumps(result, ensure_ascii=False), run))
        con.commit()
        print(json.dumps(result, ensure_ascii=False, indent=1))
    if a.cmd == 'report':
        s = stats(con)
        if a.json:
            print(json.dumps(s, ensure_ascii=False, indent=1))
        else:
            print('LAW SIMPLY — data status (actual counts from data/lawsimply.db)')
            for src in s['sources']:
                print(f"  source {src['key']:4} {src['accessStatus']:24} {src['lastCrawledAt'] or '-'}  {src['accessNote'] or ''}")
            for k in ['documentsDiscovered', 'documentsDownloaded', 'downloadFailed', 'unsupportedFormat', 'documentVersions', 'supersededVersions',
                      'extractedOk', 'extractedByMethod', 'lowQualityExtractions', 'needsOcr', 'pendingExtraction', 'extractionFailed', 'resolvedErrors', 'legislation', 'legislationByType',
                      'articlesLive', 'articlesNumbered', 'articlesVerified', 'articlesUnverified', 'ocrArticlesAwaitingVerification',
                      'articlesSuperseded', 'lastIngestion', 'searchMode']:
                print(f'  {k:34} {s[k]}')
            print(f"  recent errors: {len(s['errors'])}")
            for e in s['errors'][:10]:
                print(f"    {e['at']} {e['stage']}: {e['message'][:120]}")
    if a.cmd == 'search':
        from .retrieval import retrieve
        r = retrieve(con, a.query or '', page_size=10)
        print('concepts:', r['concepts'], 'article#:', r['articleNumbers'], 'legislation:', r['legislation']['titles'],
              'mode:', r['mode'], 'total:', r['total'], 'reason:', r['reason'])
        for h in r['hits']:
            print(f"- [{h['article']['verification']}/{h['article']['method']} {h['article']['confidence']}] {h['legislation']['title']} — {h['article']['label']} "
                  f"p{h['article']['pageFrom']} score={h['score']} matched={h['matchedTerms']}\n    {h['article']['text'][:220]!r}")
    if a.cmd == 'verify':
        if not (a.article and a.by):
            ap.error('verify needs --article and --by')
        art = con.execute('SELECT * FROM articles WHERE id=?', (a.article,)).fetchone()
        if not art:
            ap.error('no such article')
        if art['superseded_at']:
            ap.error('article belongs to a superseded version; verify the current one')
        new = 'rejected' if a.reject else 'verified'
        con.execute('UPDATE articles SET verification_status=?, verified_by=?, verified_at=?, verification_note=? WHERE id=?', (new, a.by, db.now(), a.note, a.article))
        con.execute('INSERT INTO verification_log(article_id,status_from,status_to,by_whom,note,at) VALUES (?,?,?,?,?,?)',
                    (a.article, art['verification_status'], new, a.by, a.note, db.now()))
        con.commit()
        print(f'article {a.article}: {art["verification_status"]} -> {new} by {a.by}')


if __name__ == '__main__':
    main()

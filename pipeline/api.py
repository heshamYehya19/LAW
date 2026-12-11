"""Read-only JSON API over the legislation database (stdlib only).

  python -m pipeline.api [--port 8787]

GET /api/health
GET /api/search?q=...&limit=5        keyword/FTS5 retrieval, article-level evidence
GET /api/stats                        data-status counts (actual DB counts)
GET /api/legislation                  list of ingested legislation
GET /api/legislation/<id>             articles of one legislation (current versions)
GET /api/article/<id>                 one article with provenance
GET /api/original/<document_version_id>   the preserved original PDF exactly as downloaded
POST /api/explain                     AI explanation endpoint: NOT configured (returns 501). Keys stay server-side.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import db
from .search import article_payload, legislation_articles, list_legislation, search, stats


class Handler(BaseHTTPRequestHandler):
    server_version = 'LawSimplyAPI/0.1'

    def _json(self, code: int, obj) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):  # quieter logs
        sys.stderr.write('[api] ' + (fmt % args) + '\n')

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        con = db.connect_ro()
        try:
            if u.path == '/api/health':
                return self._json(200, {'ok': True, 'searchMode': 'keyword_fts5', 'semanticSearch': False, 'ai': False})
            if u.path == '/api/search':
                q = (qs.get('q') or [''])[0][:500]
                limit = max(1, min(10, int((qs.get('limit') or ['5'])[0])))
                return self._json(200, search(con, q, limit))
            if u.path == '/api/stats':
                return self._json(200, stats(con))
            if u.path == '/api/legislation':
                return self._json(200, list_legislation(con))
            m = re.fullmatch(r'/api/legislation/(\d+)', u.path)
            if m:
                return self._json(200, legislation_articles(con, int(m.group(1))))
            m = re.fullmatch(r'/api/article/(\d+)', u.path)
            if m:
                p = article_payload(con, int(m.group(1)))
                return self._json(200 if p else 404, p or {'error': 'not_found'})
            m = re.fullmatch(r'/api/original/(\d+)', u.path)
            if m:
                r = con.execute('SELECT path FROM document_versions WHERE id=?', (int(m.group(1)),)).fetchone()
                f = (db.ROOT / r['path']) if r else None
                if not f or not f.exists():
                    return self._json(404, {'error': 'not_found'})
                data = f.read_bytes()
                self.send_response(200)
                self.send_header('Content-Type', 'application/pdf')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return None
            return self._json(404, {'error': 'not_found'})
        except Exception as e:  # noqa: BLE001
            return self._json(500, {'error': 'server_error', 'detail': str(e)[:300]})
        finally:
            con.close()

    def do_POST(self):  # noqa: N802
        if urlparse(self.path).path == '/api/explain':
            return self._json(501, {'error': 'ai_not_configured',
                                    'detail': 'No LLM is configured. Explanations must be generated server-side from retrieved articles only.'})
        return self._json(404, {'error': 'not_found'})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8787)
    ap.add_argument('--host', default='127.0.0.1')
    a = ap.parse_args()
    db.connect().close()
    print(f'LawSimply API on http://{a.host}:{a.port}', flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


if __name__ == '__main__':
    main()

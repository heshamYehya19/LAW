"""Read-only JSON API over the legislation database (stdlib only).

  python -m pipeline.api [--port 8787]

GET /api/health
GET /api/search?q=...&limit=5        hybrid retrieval (legacy shape, limit <= 50)
GET /api/v1/search?q=&page=&page_size=&legislation_id=   every matching article, paginated, with retrieval signals
GET /api/stats                        data-status counts (actual DB counts)
GET /api/legislation                  list of ingested legislation
GET /api/legislation/<id>             articles of one legislation (current versions)
GET /api/article/<id>                 one article with provenance
GET /api/original/<document_version_id>   the preserved original PDF exactly as downloaded
GET /api/v1/readiness                 database, AI provider/model and semantic-index status
POST /api/v1/assistant[/stream]       retrieval -> LLM (OpenAI / Groq / local Ollama) -> validated citations
POST /api/explain                     legacy adapter over the same assistant. Keys stay server-side.
"""
from __future__ import annotations

import argparse
import json
import hmac
import os
import re
import sqlite3
import sys
import threading
import time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import db
from .search import article_payload, legislation_articles, list_legislation, stats
from . import relevance
from .intelligence import answer_question, configured_provider, ClientGone, InvalidCitations, ProviderUnavailable, ProviderConsentRequired, provider_status
from .retrieval import retrieve, search_compat
from . import vectors
from .explorer import page_args, legislation_page, articles_page, amendment_page, compare_articles, article_versions, knowledge_graph

# Fixed provider/validator messages that are safe to log server-side (no question text, keys or response bodies).
SAFE_LOG_PREFIXES = ('Ollama', 'Provider', 'OpenAI', 'Groq', 'Unsupported AI provider', 'Invalid', 'Unlisted', 'Empty answer')

_rate_lock = threading.Lock()
_requests = {}


def allow_request(client):
    now = time.monotonic()
    with _rate_lock:
        # Bound memory and never retain questions or user identity beyond the window.
        for key in list(_requests):
            if not _requests[key] or _requests[key][-1] <= now - 60:
                del _requests[key]
        if len(_requests) >= 10000 and client not in _requests:
            return False
        recent = [t for t in _requests.get(client, []) if t > now - 60]
        if len(recent) >= 10:
            return False
        _requests[client] = recent + [now]
        return True


_answers = {}  # validated answers of this process, so a repeated question is immediate; never written to disk
_answers_lock = threading.Lock()


def _answer_key(question, supplied):
    try:
        version = db.configured_path().stat().st_mtime_ns  # a changed database invalidates earlier answers
    except OSError:
        version = None
    return version, ' '.join(question.split()), tuple(supplied)


def cached_answer(key):
    with _answers_lock:
        return _answers.get(key)


def remember_answer(key, result):
    if result.get('claims') and not result.get('insufficient_evidence'):
        with _answers_lock:
            if len(_answers) >= 100:
                _answers.pop(next(iter(_answers)))
            _answers[key] = {**result, 'cached': True}


def load_config():
    # Environment variables take precedence over the local development file.
    path = Path(os.getenv('LAW_ENV_FILE', str(db.ROOT / 'scripts' / '.env')))
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            key, sep, value = line.strip().partition('=')
            key = key.strip()
            if sep and key in ('OPENAI_API_KEY', 'OPENAI_REASONING_MODEL', 'OPENAI_FALLBACK_MODEL', 'OPENAI_EMBEDDING_MODEL', 'GROQ_API_KEY', 'GROQ_MODEL', 'GROQ_TIMEOUT', 'GROQ_REASONING_EFFORT', 'GROQ_MAX_WAIT', 'GROQ_TEMPERATURE', 'GROQ_FALLBACK_MODELS', 'GROQ_MAX_TOKENS', 'GEMINI_API_KEY', 'GEMINI_MODEL', 'GEMINI_TIMEOUT', 'LAW_ALLOW_UNVERIFIED', 'LAW_AI_PROVIDER', 'OLLAMA_URL', 'OLLAMA_MODEL', 'OLLAMA_NUM_CTX', 'OLLAMA_NUM_PREDICT', 'OLLAMA_KEEP_ALIVE', 'OLLAMA_TIMEOUT', 'LAW_CONTEXT_CHARS', 'LAW_CONTEXT_ITEMS', 'LAW_DB_PATH', 'LAW_EMBED_MODEL', 'LAW_VECTOR_DB_PATH', 'LAW_ENABLE_SEMANTIC', 'LAW_SEMANTIC_MIN_SCORE', 'LAW_LEGACY_AI_ENABLED', 'LAW_API_TOKEN'):
                os.environ.setdefault(key, value.strip().strip('"\''))


class Handler(BaseHTTPRequestHandler):
    server_version = 'LawSimplyAPI/0.1'
    streaming = False

    def _discard_small_body(self):
        """Drain a bounded rejected request so Windows can deliver the error response."""
        try:
            size = int(self.headers.get('Content-Length', '0'))
            if 0 < size <= 4096:
                self.connection.settimeout(3)
                self.rfile.read(size)
        except (ValueError, OSError):
            pass
        self.close_connection = True

    def _json(self, code: int, obj) -> None:
        body = json.dumps(obj, ensure_ascii=False).encode('utf-8')
        self.send_response(code)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def _event(self, name, obj) -> None:
        """One server-sent event, flushed at once. The headers go out with the first event, so a failure before any
        output can still be answered with a normal JSON error."""
        try:
            if not self.streaming:
                self.streaming = True
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream; charset=utf-8')
                self.send_header('Cache-Control', 'no-store')
                self.send_header('X-Accel-Buffering', 'no')
                self.end_headers()
            self.wfile.write(f'event: {name}\ndata: {json.dumps(obj, ensure_ascii=False)}\n\n'.encode('utf-8'))
            self.wfile.flush()
        except OSError as exc:
            raise ClientGone() from exc

    def _assistant_error(self, code, error):
        if not self.streaming:
            return self._json(code, {'error': error})
        try:
            self._event('error', {'status': code, 'error': error})
        except ClientGone:
            pass
        return None

    def log_message(self, fmt, *args):  # quieter logs
        pass  # Queries may contain sensitive information.

    def do_GET(self):  # noqa: N802
        u = urlparse(self.path)
        qs = parse_qs(u.query)
        if u.path.startswith('/api/v1/') and u.path != '/api/v1/health' and not self.authorized():
            return self._json(401, {'error': {'code': 'unauthorized', 'message': 'Authentication required.'}})
        if u.path == '/api/v1/health':
            return self._json(200, {'status': 'ok'})
        try:
            con = db.connect_ro()
        except Exception:
            if u.path.startswith('/api/v1/'):
                return self._json(503, {'error': {'code': 'data_unavailable', 'message': 'The data service is unavailable.'}})
            return self._json(503, {'error': 'data_unavailable'})
        try:
            if u.path == '/api/v1/graph' or u.path == '/api/amendments':
                try:
                    page, size = page_args(qs)
                    return self._json(200, knowledge_graph(con, page, size))
                except ValueError:
                    return self._json(400, {'error': {'code': 'invalid_request', 'message': 'Invalid pagination.'}})
            versions_match = re.fullmatch(r'/api/(?:v1/)?article/(\d+)/versions', u.path)
            if versions_match:
                try:
                    return self._json(200, article_versions(con, int(versions_match.group(1))))
                except LookupError:
                    return self._json(404, {'error': {'code': 'not_found', 'message': 'Article not found.'}})
            if u.path == '/api/v1/compare':
                try:
                    before, after = int(qs['before'][0]), int(qs['after'][0])
                    if before < 1 or after < 1:
                        raise ValueError()
                    return self._json(200, compare_articles(con, before, after))
                except LookupError:
                    return self._json(404, {'error': {'code': 'not_found', 'message': 'Article not found.'}})
                except (ValueError, KeyError, IndexError):
                    return self._json(400, {'error': {'code': 'invalid_comparison', 'message': 'Provide two matching numbered articles.'}})
            if u.path in ('/api/v1/legislation', '/api/v1/amendments') or re.fullmatch(r'/api/v1/legislation/\d+/articles', u.path):
                try:
                    page, size = page_args(qs)
                    if u.path == '/api/v1/legislation':
                        q = (qs.get('q') or [''])[0].strip()
                        category = (qs.get('type') or [''])[0].strip()
                        if len(q) > 200 or category not in ('', 'constitution', 'law', 'amending_law', 'regulation', 'amending_regulation', 'instructions', 'other'):
                            raise ValueError('Invalid filter')
                        number = int(qs['number'][0]) if 'number' in qs else None
                        year = int(qs['year'][0]) if 'year' in qs else None
                        if (number is not None and not 1 <= number <= 99999) or (year is not None and not 1800 <= year <= 2200):
                            raise ValueError('Invalid filter')
                        return self._json(200, legislation_page(con, page, size, q, category, number, year))
                    if u.path == '/api/v1/amendments':
                        return self._json(200, amendment_page(con, page, size))
                    historical = (qs.get('historical') or ['false'])[0]
                    if historical not in ('true', 'false'):
                        raise ValueError('Invalid historical filter')
                    leg_id = int(u.path.split('/')[4])
                    if not con.execute('SELECT 1 FROM legislation WHERE id=?', (leg_id,)).fetchone():
                        return self._json(404, {'error': {'code': 'not_found', 'message': 'Legislation not found.'}})
                    return self._json(200, articles_page(con, leg_id, page, size, historical == 'true'))
                except ValueError:
                    return self._json(400, {'error': {'code': 'invalid_request', 'message': 'Invalid page, page_size, or filter.'}})
            if u.path == '/api/v1/readiness':
                con.execute('SELECT 1 FROM articles LIMIT 1').fetchone()
                ai = provider_status()
                sem = vectors.status(con)
                # openai_configured is the frontend's "AI explanation configured" flag (any provider), kept for compatibility.
                return self._json(200, {'database': 'ready', 'openai_configured': ai['configured'], 'ai_configured': ai['configured'],
                                        'provider': ai['provider'], 'model': ai['model'], 'model_access_verified': ai['model_access_verified'],
                                        'ai_detail': ai['detail'],
                                        'semantic_index': {k: sem.get(k) for k in ('model', 'exists', 'indexed_articles', 'live_articles', 'complete')}})
            if u.path == '/api/v1/search':
                q = (qs.get('q') or [''])[0].strip()
                try:
                    page, size = page_args(qs)
                    leg = int(qs['legislation_id'][0]) if 'legislation_id' in qs else None
                except (ValueError, KeyError, IndexError):
                    return self._json(400, {'error': {'code': 'invalid_request', 'message': 'Invalid page, page_size or legislation_id.'}})
                if not 2 <= len(q) <= 500:
                    return self._json(400, {'error': {'code': 'invalid_request', 'message': 'Query must contain 2–500 characters.'}})
                return self._json(200, retrieve(con, q, page, size, leg))
            if u.path == '/api/v1/data-quality':
                s = stats(con)
                keys = ('sources', 'documentsDiscovered', 'documentsDownloaded', 'downloadFailed', 'legislation', 'legislationByType', 'articlesLive', 'articlesVerified', 'articlesUnverified', 'ocrArticlesAwaitingVerification', 'articlesSuperseded', 'extractedByMethod', 'lowQualityExtractions', 'needsOcr', 'extractionFailed', 'lastIngestion')
                return self._json(200, {k: s[k] for k in keys})
            if u.path == '/api/health':
                sem = vectors.semantic_enabled()
                return self._json(200, {'ok': True, 'searchMode': 'keyword_vector_rrf' if sem else 'keyword_fts5', 'semanticSearch': sem,
                                        'ai': provider_status()['configured']})
            if u.path == '/api/search':
                q = (qs.get('q') or [''])[0][:500]
                try:
                    limit = max(1, min(50, int((qs.get('limit') or ['5'])[0])))
                except ValueError:
                    limit = 5
                return self._json(200, search_compat(con, q, limit))
            if u.path == '/api/stats':
                s = stats(con)
                sem = vectors.semantic_enabled()
                s['semanticSearch'], s['searchMode'] = sem, ('keyword_vector_rrf' if sem else 'keyword_fts5')
                return self._json(200, s)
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
                # Stored paths are relative to the project root that holds data/raw. LAW_SOURCE_ROOT overrides it;
                # otherwise the root is the parent of the database's data/ folder.
                source_root = Path(os.getenv('LAW_SOURCE_ROOT', str(db.configured_path().parent.parent))).resolve()
                f = (source_root / r['path']).resolve() if r else None
                raw_root = (source_root / 'data' / 'raw').resolve()
                if not f or not f.is_relative_to(raw_root) or not f.is_file() or f.suffix.lower() != '.pdf':
                    return self._json(404, {'error': 'not_found'})
                data = f.read_bytes()
                self.send_response(200)
                self.send_header('Content-Type', 'application/pdf')
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
                return None
            return self._json(404, {'error': 'not_found'})
        except Exception:  # Database and filesystem errors may contain sensitive paths.
            return self._json(500, {'error': 'server_error'})
        finally:
            con.close()

    def do_POST(self):  # noqa: N802
        path = urlparse(self.path).path
        if path in ('/api/v1/assistant', '/api/v1/assistant/stream', '/api/v1/assistant/evidence', '/api/v1/simulate'):
            if not self.authorized():
                self._discard_small_body()
                return self._json(401, {'error': {'code': 'unauthorized', 'message': 'Authentication required.'}})
            if not allow_request(self.client_address[0]):
                self._discard_small_body()
                return self._json(429, {'error': {'code': 'rate_limited', 'message': 'Try again later.'}})
            if self.headers.get_content_type() != 'application/json':
                self._discard_small_body()
                return self._json(415, {'error': {'code': 'unsupported_media_type', 'message': 'Use application/json.'}})
            try:
                length = int(self.headers.get('Content-Length', '0'))
                if not 1 <= length <= 4096:
                    raise ValueError()
                body = json.loads(self.rfile.read(length))
                q = body.get('question') if isinstance(body, dict) else None
                if not isinstance(q, str) or not 4 <= len(q.strip()) <= 500:
                    raise ValueError()
                context = body.get('context', [])
                if not isinstance(context, list) or len(context) > 3 or any(not isinstance(v, str) or not 1 <= len(v.strip()) <= 500 for v in context):
                    raise ValueError()
                facts = body.get('facts', []) if path == '/api/v1/simulate' else []
                if not isinstance(facts, list) or len(facts) > 3 or any(not isinstance(v, str) or not 1 <= len(v.strip()) <= 300 for v in facts) or len(context) + len(facts) > 3:
                    raise ValueError()
                consent = body.get('provider_consent', False)
                if type(consent) is not bool:
                    raise ValueError()
            except (ValueError, UnicodeDecodeError):
                return self._json(400, {'error': {'code': 'invalid_request', 'message': 'Question must contain 4–500 characters.'}})
            try:
                supplied = [v.strip() for v in context + facts]
                options = {'context': supplied} if supplied else {}
                if path == '/api/v1/assistant/evidence':
                    options['evidence_only'] = True
                if consent and path != '/api/v1/assistant/evidence':
                    options['provider_consent'] = True
                if path.endswith('/stream'):
                    options['on_event'] = self._event
                con = db.connect_ro()
                try:
                    result = answer_question(con, q.strip(), **options)
                finally:
                    con.close()
                if path == '/api/v1/simulate':
                    result['simulation_notice'] = 'توضيح تعليمي يعتمد على الوقائع المدخلة والنصوص المسترجعة، وليس توقعاً لنتيجة قضائية.'
                if path.endswith('/stream'):
                    # Sources and checked claims were sent on the way; raw model text never is. `answer` is authoritative.
                    self._event('answer', result)
                    self._event('done', {})
                    return None
                return self._json(200, result)
            except ClientGone:
                return None
            except ProviderConsentRequired:
                return self._assistant_error(403, {'code': 'provider_consent_required', 'message': 'Explicit provider consent is required.'})
            except (ProviderUnavailable, InvalidCitations) as exc:
                # Fixed reason codes only: exception text may contain provider details and is never echoed.
                reason = 'invalid_citations' if isinstance(exc, InvalidCitations) else 'provider_unavailable'
                # Server-side diagnostics: the exception messages are fixed strings (no question text, no keys).
                msg = str(exc)
                safe = msg[:200] if msg.startswith(SAFE_LOG_PREFIXES) else type(exc).__name__
                print(f'[api] answer unavailable ({reason}): {safe}', file=sys.stderr, flush=True)
                return self._assistant_error(503, {'code': 'answer_unavailable', 'message': 'A validated answer is unavailable.', 'reason': reason})
            except Exception as exc:  # noqa: BLE001
                print(f'[api] assistant error: {type(exc).__name__}', file=sys.stderr, flush=True)
                return self._assistant_error(503, {'code': 'data_unavailable', 'message': 'The data service is unavailable.'})
        if urlparse(self.path).path == '/api/explain':
            if not self.authorized():
                self._discard_small_body()
                return self._json(401, {'error': 'unauthorized'})
            if not allow_request(self.client_address[0]):
                self._discard_small_body()
                return self._json(429, {'error': 'rate_limited'})
            try:
                if self.headers.get_content_type() != 'application/json':
                    self._discard_small_body()
                    return self._json(415, {'error': 'unsupported_content_type'})
                length = int(self.headers.get('Content-Length', '0'))
                if length < 1 or length > 4096:
                    return self._json(400, {'error': 'invalid_request'})
                data = json.loads(self.rfile.read(length))
                legacy = isinstance(data, dict) and 'question' in data and 'q' not in data
                if legacy and os.getenv('LAW_LEGACY_AI_ENABLED') != '1':
                    return self._json(501, {'error': 'consent_required',
                                            'detail': 'The assistant requires an explicit provider-consent flow before sending questions.'})
                q = data.get('question' if legacy else 'q') if isinstance(data, dict) else None
                if not isinstance(q, str) or not 4 <= len(q.strip()) <= 500:
                    return self._json(400, {'error': 'invalid_question'})
                shown_ids = data.get('articleIds') if legacy else None
                if legacy and (not isinstance(shown_ids, list) or len(shown_ids) > 10 or any(type(i) is not int for i in shown_ids)):
                    return self._json(400, {'error': 'invalid_request'})
                consent = data.get('provider_consent', False)
                if type(consent) is not bool:
                    return self._json(400, {'error': 'invalid_request'})
                con = db.connect_ro()
                try:
                    result = answer_question(con, q.strip(), provider_consent=True) if consent else answer_question(con, q.strip())
                finally:
                    con.close()
                if legacy:
                    if any(i not in shown_ids for c in result['claims'] for i in c['citations']):
                        return self._json(503, {'error': 'sources_changed'})
                text = '\n\n'.join(c['text'] + ' ' + ' '.join(f'[{i}]' for i in c['citations']) for c in result['claims'])
                if result['insufficient_evidence']:
                    text += '\nالأدلة غير كافية للإجابة بثقة.'
                return self._json(200, {'text': text.strip(), 'explanation': text.strip() or None,
                                        'reason': 'insufficient_evidence' if result['insufficient_evidence'] else None})
            except (ValueError, UnicodeDecodeError):
                return self._json(400, {'error': 'invalid_request'})
            except ProviderConsentRequired:
                return self._json(403, {'error': 'provider_consent_required'})
            except (ProviderUnavailable, InvalidCitations):
                return self._json(503, {'error': 'answer_unavailable'})
            except Exception:
                return self._json(503, {'error': 'data_unavailable'})
        return self._json(404, {'error': 'not_found'})

    def authorized(self):
        token = os.getenv('LAW_API_TOKEN')
        if not token:
            return self.client_address[0] in ('127.0.0.1', '::1')
        return hmac.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + token)


REQUIRED_TABLES = ('legislation', 'articles', 'articles_fts', 'document_versions')


def check_database(path=None):
    """Startup diagnostic: read-only open, quick integrity check and schema presence. Raises on failure."""
    path = Path(path) if path else db.configured_path()
    print(f'[api] database: {path} (exists: {path.is_file()})', flush=True)
    con = db.connect_ro(path)
    try:
        result = con.execute('PRAGMA quick_check').fetchone()[0]
        if result != 'ok':
            raise RuntimeError(f'quick_check failed: {result}')
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        missing = [t for t in REQUIRED_TABLES if t not in tables]
        if missing:
            raise RuntimeError('not a LAW SIMPLY database (missing tables: ' + ', '.join(missing) + ')')
        live = con.execute('SELECT COUNT(*) FROM articles WHERE superseded_at IS NULL').fetchone()[0]
        print(f'[api] database ok: {live} live articles', flush=True)
        return live
    finally:
        con.close()


def main():
    # Windows consoles/pipes default to a legacy code page; the project path contains Arabic.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')
    load_config()
    ap = argparse.ArgumentParser()
    ap.add_argument('--port', type=int, default=8787)
    ap.add_argument('--host', default='127.0.0.1')
    a = ap.parse_args()
    if a.host not in ('127.0.0.1', '::1', 'localhost'):
        ap.error('The built-in server is local-only; use an authenticated production gateway')
    # API startup must not create or migrate a corpus.
    try:
        check_database()
    except db.DatabaseMissing as e:
        print(f'[api] ERROR: {e}', file=sys.stderr, flush=True)
        sys.exit(2)
    except (sqlite3.Error, RuntimeError) as e:
        print(f'[api] ERROR: database {db.configured_path()} is not usable: {e}', file=sys.stderr, flush=True)
        sys.exit(3)
    print(f'LawSimply API on http://{a.host}:{a.port}', flush=True)
    if os.getenv('LAW_WARMUP', '1') != '0':
        threading.Thread(target=warm_up, daemon=True).start()
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()


def warm_up():
    """Load the vector index, embedding model and reranker in the background so the first question is not slowed by
    ~1 min of model loading. Failures only mean retrieval falls back (reported per request), so they are logged."""
    t0 = time.time()
    try:  # the LLM first: it needs the largest block of memory
        provider = configured_provider()
        if hasattr(provider, 'warm'):
            provider.warm()
            print(f'[api] {provider.model} loaded and warm ({time.time() - t0:.0f}s)', flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f'[api] LLM warm-up failed: {type(exc).__name__}', flush=True)
    t0 = time.time()
    try:
        con = db.connect_ro()
        try:
            retrieve(con, 'إجازة العامل السنوية', page_size=1)
            relevance.lexicon(con)  # the relevance stage's word index, built once per database file
        finally:
            con.close()
        print(f'[api] retrieval models ready ({time.time() - t0:.0f}s)', flush=True)
    except Exception as exc:  # noqa: BLE001
        print(f'[api] warm-up failed: {type(exc).__name__}', flush=True)


if __name__ == '__main__':
    main()

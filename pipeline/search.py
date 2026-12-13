"""Article payloads, statistics and the legacy keyword search (SQLite FTS5 + BM25).
The API answers questions with pipeline.retrieval (hybrid keyword + semantic); this module is kept for the CLI and tests."""
from __future__ import annotations

import re

from .arabic import index_text, normalize, query_term_groups, query_terms, strip_fill, to_western_digits

ARTICLE_Q = re.compile(r'(?:ال)?ماد[ةه]\s*\(?\s*(\d{1,3})\s*\)?|\bم\s*\.?\s*(\d{1,3})\b')
MIN_MATCHED = 2  # distinct query terms that must appear in a chunk (or its title) to count as evidence


def _fts_query(terms: list[str]) -> str:
    return ' OR '.join(f'"{t}"*' for t in terms if t)


def article_payload(con, aid: int) -> dict:
    r = con.execute(
        'SELECT a.*, l.official_title, l.leg_type, l.number, l.year, l.status, l.status_note, l.consolidation, l.consolidation_note, '
        'l.publication_date, l.gazette_number, l.effective_rule, l.issuing_authority, '
        'dv.version_no, dv.sha256, dv.retrieved_at, dv.is_current, dv.path, d.url AS doc_url, d.list_title, d.list_page_url, '
        's.name AS source_name, s.key AS source_key '
        'FROM articles a JOIN legislation l ON l.id=a.legislation_id JOIN document_versions dv ON dv.id=a.document_version_id '
        'JOIN documents d ON d.id=dv.document_id JOIN sources s ON s.id=d.source_id WHERE a.id=?', (aid,)).fetchone()
    if not r:
        return {}
    return {
        'id': r['id'],
        'legislation': {
            'id': r['legislation_id'], 'title': r['official_title'], 'type': r['leg_type'], 'number': r['number'], 'year': r['year'],
            'status': r['status'], 'statusNote': r['status_note'], 'consolidation': r['consolidation'], 'consolidationNote': r['consolidation_note'],
            'publicationDate': r['publication_date'], 'gazetteNumber': r['gazette_number'], 'effectiveRule': r['effective_rule'],
            'issuingAuthority': r['issuing_authority'],
        },
        'article': {
            'kind': r['kind'], 'number': r['article_number'], 'label': r['article_label'], 'text': strip_fill(r['text']),
            'pageFrom': r['page_from'], 'pageTo': r['page_to'], 'method': r['extraction_method'], 'confidence': r['confidence'],
            'verification': r['verification_status'], 'verifiedBy': r['verified_by'], 'verifiedAt': r['verified_at'],
            'superseded': r['superseded_at'] is not None,
        },
        'document': {
            'versionId': r['document_version_id'], 'url': r['doc_url'], 'listTitle': r['list_title'], 'listPageUrl': r['list_page_url'], 'sourceName': r['source_name'],
            'sourceKey': r['source_key'], 'versionNo': r['version_no'], 'sha256': r['sha256'], 'retrievedAt': r['retrieved_at'],
            'isCurrent': bool(r['is_current']),
        },
    }


def search(con, q: str, limit: int = 5) -> dict:
    qn = to_western_digits(q)
    art_nums = [int(a or b) for a, b in ARTICLE_Q.findall(qn)]
    rest = ARTICLE_Q.sub(' ', qn)
    groups = query_term_groups(rest)
    terms = query_terms(rest)
    if not terms and not art_nums:
        return {'query': q, 'terms': [], 'articleNumbers': [], 'hits': [], 'mode': 'keyword_fts5', 'reason': 'no_terms'}
    # One ambiguous colloquial concept is not enough to identify a legal issue.
    if not art_nums and len(groups) == 1 and len(groups[0]) > 1:
        return {'query': q, 'terms': terms, 'articleNumbers': [], 'hits': [], 'mode': 'keyword_fts5', 'reason': 'insufficient_evidence'}

    candidates: dict[int, float] = {}
    if terms:
        rows = con.execute(
            'SELECT f.rowid AS id, bm25(articles_fts, 3.0, 1.0) AS score FROM articles_fts f '
            'JOIN articles a ON a.id=f.rowid WHERE articles_fts MATCH ? AND a.superseded_at IS NULL '
            'ORDER BY score LIMIT 300', (_fts_query(terms),)).fetchall()
        candidates = {r['id']: r['score'] for r in rows}
    if art_nums:
        rows = con.execute(f'SELECT id FROM articles WHERE superseded_at IS NULL AND article_number IN ({",".join("?" * len(art_nums))})', art_nums).fetchall()
        ids = {r['id'] for r in rows}
        candidates = {i: candidates.get(i, 0.0) for i in ids} if terms else {i: 0.0 for i in ids}
        if terms:  # number + words: keep those whose title/body matches the words
            candidates = {i: s for i, s in candidates.items() if s != 0.0} or candidates

    # Fetch candidate text once per bounded batch rather than issuing a query per hit.
    # Article-number lookups can exceed SQLite's variable limit, so chunk them.
    candidate_rows = {}
    ids = list(candidates)
    for start in range(0, len(ids), 400):
        batch = ids[start:start + 400]
        placeholders = ','.join('?' for _ in batch)
        rows = con.execute(
            'SELECT f.rowid AS id, f.title, f.body, a.legislation_id, a.article_number, a.kind, a.extraction_method, a.verification_status '
            'FROM articles_fts f JOIN articles a ON a.id=f.rowid WHERE f.rowid IN (' + placeholders + ')', batch)
        candidate_rows.update((r['id'], r) for r in rows)

    scored = []
    for aid, bm in candidates.items():
        row = candidate_rows.get(aid)
        if not row or row['verification_status'] == 'rejected':
            continue
        title_toks, body_toks = set(row['title'].split()), set(row['body'].split())
        matched = [t for t in terms if any(x.startswith(t) for x in body_toks | title_toks)]
        in_body = [t for t in terms if any(x.startswith(t) for x in body_toks)]
        in_title = [t for t in terms if any(x.startswith(t) for x in title_toks)]
        matched_groups = sum(any(t in matched for t in group) for group in groups)
        title_groups = sum(any(t in in_title for t in group) for group in groups)
        need = min(len(groups), max(MIN_MATCHED, -(-len(groups) // 2)))
        if groups and matched_groups < need:
            continue
        if terms and not in_body and not art_nums:
            continue  # title-only matches are not evidence about the question
        # A matching law title is useful context, but cannot pass the evidence
        # threshold alone; only body matches qualify above.
        rank = -bm + 1.5 * matched_groups + min(4, 2 * title_groups) + (2 if row['kind'] == 'article' else -1) + (1 if row['extraction_method'] == 'pdf_text' else 0) \
            + (3 if row['verification_status'] == 'verified' else 0)
        scored.append((rank, aid, row['legislation_id'], row['article_number'], matched))
    scored.sort(reverse=True)

    hits, seen = [], set()
    for rank, aid, leg, num, matched in scored:
        key = (leg, num if num is not None else aid)
        if key in seen:
            continue
        seen.add(key)
        p = article_payload(con, aid)
        p['score'] = round(rank, 3)
        p['matchedTerms'] = matched
        hits.append(p)
        if len(hits) >= limit:
            break
    return {'query': q, 'terms': terms, 'articleNumbers': art_nums, 'hits': hits, 'mode': 'keyword_fts5',
            'reason': None if hits else 'insufficient_evidence'}


def stats(con) -> dict:
    one = lambda sql, *a: con.execute(sql, a).fetchone()[0]  # noqa: E731
    return {
        'sources': [dict(r) for r in con.execute('SELECT key, name, base_url AS baseUrl, access_status AS accessStatus, access_note AS accessNote, last_crawled_at AS lastCrawledAt FROM sources')],
        'documentsDiscovered': one('SELECT COUNT(*) FROM documents'),
        'documentsDownloaded': one("SELECT COUNT(*) FROM documents WHERE download_status='ok'"),
        'downloadFailed': one("SELECT COUNT(*) FROM documents WHERE download_status='failed'"),
        'unsupportedFormat': one("SELECT COUNT(*) FROM documents WHERE download_status='unsupported'"),
        'documentVersions': one('SELECT COUNT(*) FROM document_versions'),
        'supersededVersions': one('SELECT COUNT(*) FROM document_versions WHERE is_current=0'),
        'extractedOk': one("SELECT COUNT(*) FROM (SELECT j.* FROM extraction_jobs j JOIN document_versions dv ON dv.id=j.document_version_id WHERE dv.is_current=1 AND j.id=(SELECT MAX(k.id) FROM extraction_jobs k WHERE k.document_version_id=dv.id AND k.status!='running')) WHERE status IN ('ok','low_quality')"),
        'extractedByMethod': {r[0]: r[1] for r in con.execute("SELECT method, COUNT(*) FROM (SELECT j.* FROM extraction_jobs j JOIN document_versions dv ON dv.id=j.document_version_id WHERE dv.is_current=1 AND j.id=(SELECT MAX(k.id) FROM extraction_jobs k WHERE k.document_version_id=dv.id AND k.status!='running')) WHERE status IN ('ok','low_quality') GROUP BY method")},
        'lowQualityExtractions': one("SELECT COUNT(*) FROM (SELECT j.* FROM extraction_jobs j JOIN document_versions dv ON dv.id=j.document_version_id WHERE dv.is_current=1 AND j.id=(SELECT MAX(k.id) FROM extraction_jobs k WHERE k.document_version_id=dv.id AND k.status!='running')) WHERE status='low_quality'"),
        'needsOcr': one("SELECT COUNT(*) FROM (SELECT j.* FROM extraction_jobs j JOIN document_versions dv ON dv.id=j.document_version_id WHERE dv.is_current=1 AND j.id=(SELECT MAX(k.id) FROM extraction_jobs k WHERE k.document_version_id=dv.id AND k.status!='running')) WHERE status='needs_ocr'"),
        'pendingExtraction': one("SELECT COUNT(*) FROM document_versions dv WHERE dv.is_current=1 AND NOT EXISTS (SELECT 1 FROM extraction_jobs k WHERE k.document_version_id=dv.id AND k.status!='running')") + one("SELECT COUNT(*) FROM extraction_jobs WHERE status='running'"),
        'extractionFailed': one("SELECT COUNT(*) FROM (SELECT j.* FROM extraction_jobs j JOIN document_versions dv ON dv.id=j.document_version_id WHERE dv.is_current=1 AND j.id=(SELECT MAX(k.id) FROM extraction_jobs k WHERE k.document_version_id=dv.id AND k.status!='running')) WHERE status='failed'"),
        'legislation': one('SELECT COUNT(*) FROM legislation'),
        'legislationByType': {r[0]: r[1] for r in con.execute('SELECT leg_type, COUNT(*) FROM legislation GROUP BY leg_type')},
        'articlesLive': one('SELECT COUNT(*) FROM articles WHERE superseded_at IS NULL'),
        'articlesNumbered': one("SELECT COUNT(*) FROM articles WHERE superseded_at IS NULL AND kind='article'"),
        'articlesVerified': one("SELECT COUNT(*) FROM articles WHERE superseded_at IS NULL AND verification_status='verified'"),
        'articlesUnverified': one("SELECT COUNT(*) FROM articles WHERE superseded_at IS NULL AND verification_status='unverified'"),
        'ocrArticlesAwaitingVerification': one("SELECT COUNT(*) FROM articles WHERE superseded_at IS NULL AND extraction_method='ocr' AND verification_status='unverified'"),
        'articlesSuperseded': one('SELECT COUNT(*) FROM articles WHERE superseded_at IS NOT NULL'),
        # unresolved errors only: a download error whose document was later downloaded successfully is resolved
        'errors': [dict(r) for r in con.execute("SELECT e.at, e.stage, e.ref, e.message FROM events e WHERE e.level='error' AND NOT (e.stage='download' AND "
                                                "EXISTS (SELECT 1 FROM documents d WHERE d.url=e.ref AND d.download_status='ok')) ORDER BY e.id DESC LIMIT 25")],
        'resolvedErrors': one("SELECT COUNT(*) FROM events e WHERE e.level='error' AND e.stage='download' AND EXISTS (SELECT 1 FROM documents d WHERE d.url=e.ref AND d.download_status='ok')"),
        'lastIngestion': one('SELECT MAX(finished_at) FROM ingestion_runs'),
        'semanticSearch': False,
        'searchMode': 'keyword_fts5',
    }


def list_legislation(con) -> list[dict]:
    rows = con.execute(
        'SELECT l.id, l.official_title, l.leg_type, l.number, l.year, l.status, l.consolidation, l.publication_date, '
        "(SELECT COUNT(*) FROM articles a WHERE a.legislation_id=l.id AND a.superseded_at IS NULL AND a.kind='article') AS articles, "
        "(SELECT COUNT(*) FROM articles a WHERE a.legislation_id=l.id AND a.superseded_at IS NULL AND a.verification_status='verified') AS verified, "
        "(SELECT GROUP_CONCAT(DISTINCT a.extraction_method) FROM articles a WHERE a.legislation_id=l.id AND a.superseded_at IS NULL) AS methods, "
        '(SELECT GROUP_CONCAT(DISTINCT s.name) FROM legislation_versions lv JOIN document_versions dv ON dv.id=lv.document_version_id '
        ' JOIN documents d ON d.id=dv.document_id JOIN sources s ON s.id=d.source_id WHERE lv.legislation_id=l.id) AS sources '
        'FROM legislation l ORDER BY l.year DESC, l.official_title').fetchall()
    return [dict(r) for r in rows]


def legislation_articles(con, leg_id: int) -> list[dict]:
    ids = [r[0] for r in con.execute('SELECT id FROM articles WHERE legislation_id=? AND superseded_at IS NULL ORDER BY document_version_id, seq', (leg_id,))]
    return [article_payload(con, i) for i in ids]


__all__ = ['search', 'stats', 'list_legislation', 'legislation_articles', 'article_payload', 'normalize', 'index_text']

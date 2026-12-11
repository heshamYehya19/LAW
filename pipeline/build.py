"""Turn extracted pages into legislation + article records, keeping history and the FTS index in sync."""
from __future__ import annotations

from . import db
from .arabic import index_text, normalize
from .segment import parse_text_metadata, parse_title, segment

CONSOLIDATION_NOTES = {
    'publisher_consolidated': 'عنوان الناشر يذكر أن النص شامل للتعديلات («وتعديلاته» أو «محدث»). لم نتحقق من أنه أحدث نسخة سارية.',
    'amending': 'هذا قانون/نظام معدِّل: يتضمن نصوص التعديل فقط، وليس النص الموحد للتشريع الأصلي.',
    'unknown': 'لم يُثبت ما إذا كان هذا النص أصلياً أو موحداً أو آخر نسخة سارية.',
}


def _ident(meta: dict) -> str:
    if meta['number'] and meta['year']:
        return f'{meta["type"]}:{meta["number"]}:{meta["year"]}'
    return f'{meta["type"]}:title:{normalize(meta["title"])[:150]}'


def upsert_legislation(con, list_title: str | None, text: str, source_name: str) -> int:
    meta = parse_title(list_title)
    tmeta = parse_text_metadata(text)
    if not meta['title']:
        meta = parse_title(tmeta.get('cited_title') or 'تشريع غير معنون')
    consolidation = 'amending' if meta['type'].startswith('amending') else ('publisher_consolidated' if meta['publisher_consolidated'] else 'unknown')
    key = _ident(meta)
    row = con.execute('SELECT id FROM legislation WHERE ident_key=?', (key,)).fetchone()
    note = CONSOLIDATION_NOTES[consolidation]
    if 'قسطاس' in text[:4000]:
        note += ' نص الوثيقة يذكر أنها مُعدّة آلياً عبر منصة «قسطاس» مع مراجعة تحريرية، رغم نشرها على موقع رسمي.'
    vals = dict(
        official_title=meta['title'], title_normalized=normalize(meta['title']), leg_type=meta['type'], number=meta['number'], year=meta['year'],
        publication_date=tmeta.get('publication_date'), gazette_number=tmeta.get('gazette_number'), publication_evidence=tmeta.get('publication_evidence'),
        effective_rule=tmeta.get('effective_rule'), consolidation=consolidation, consolidation_note=note,
        status_note='حالة السريان غير مؤكدة: لا يوجد في المصدر ما يثبت أنه ساري أو ملغى.',
        metadata_source=f'عنوان القائمة في موقع {source_name} + نص الوثيقة',
    )
    if row:
        sets = ', '.join(f'{k}=COALESCE(?, {k})' for k in vals)
        con.execute(f'UPDATE legislation SET {sets}, updated_at=? WHERE id=?', (*vals.values(), db.now(), row['id']))
        leg_id = row['id']
    else:
        cols = ', '.join(vals)
        leg_id = con.execute(f'INSERT INTO legislation(ident_key, {cols}, created_at, updated_at) VALUES (?, {", ".join("?" * len(vals))}, ?, ?)',
                             (key, *vals.values(), db.now(), db.now())).lastrowid
    if meta['amends']:
        tgt = normalize(meta['amends'])
        cand = con.execute("SELECT id, title_normalized FROM legislation WHERE leg_type IN ('law','regulation','constitution')").fetchall()
        match = next((c['id'] for c in cand if tgt and (tgt in c['title_normalized'] or c['title_normalized'].startswith(tgt))), None)
        con.execute('INSERT OR IGNORE INTO amendments(amending_legislation_id, target_title, target_legislation_id, match_method) VALUES (?,?,?,?)',
                    (leg_id, meta['amends'], match, 'title_substring' if match else None))
    return leg_id


def build_from_job(con, job_id: int) -> dict:
    job = con.execute('SELECT j.*, dv.id AS dvid, d.list_title, s.name AS sname FROM extraction_jobs j '
                      'JOIN document_versions dv ON dv.id=j.document_version_id JOIN documents d ON d.id=dv.document_id '
                      'JOIN sources s ON s.id=d.source_id WHERE j.id=?', (job_id,)).fetchone()
    pages = [(r['page_no'], r['text']) for r in con.execute('SELECT page_no, text FROM pages WHERE extraction_job_id=? ORDER BY page_no', (job_id,))]
    text = '\n'.join(t for _, t in pages)
    leg_id = upsert_legislation(con, job['list_title'], text, job['sname'])
    con.execute('INSERT OR IGNORE INTO legislation_versions(legislation_id, document_version_id, created_at) VALUES (?,?,?)', (leg_id, job['dvid'], db.now()))

    # supersede live articles previously produced from this same document (older version or older extraction)
    old = con.execute('SELECT a.id, a.document_version_id, a.text, a.verification_status, a.verified_by, a.verified_at, a.verification_note FROM articles a JOIN document_versions dv ON dv.id=a.document_version_id '
                      'WHERE dv.document_id=(SELECT document_id FROM document_versions WHERE id=?) AND a.superseded_at IS NULL', (job['dvid'],)).fetchall()
    for o in old:
        con.execute('UPDATE articles SET superseded_at=? WHERE id=?', (db.now(), o['id']))
        con.execute('DELETE FROM articles_fts WHERE rowid=?', (o['id'],))

    # a human verification survives re-extraction only if the text is byte-identical and from the same file version
    carry = {(o['document_version_id'], o['text']): o for o in old if o['verification_status'] != 'unverified'}
    leg = con.execute('SELECT official_title FROM legislation WHERE id=?', (leg_id,)).fetchone()
    chunks = segment(pages, trust_numbers=job['method'] != 'ocr')  # OCR digits are unreliable -> never assign numbers
    for i, c in enumerate(chunks):
        conf = con.execute('SELECT AVG(confidence) FROM pages WHERE extraction_job_id=? AND page_no BETWEEN ? AND ?', (job_id, c['page_from'], c['page_to'])).fetchone()[0]
        aid = con.execute('INSERT INTO articles(legislation_id, document_version_id, extraction_job_id, seq, kind, article_number, article_label, text, '
                          'page_from, page_to, extraction_method, confidence, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)',
                          (leg_id, job['dvid'], job_id, i, c['kind'], c['number'], c['label'], c['text'], c['page_from'], c['page_to'],
                           job['method'], round(conf or 0, 3), db.now())).lastrowid
        prev = carry.get((job['dvid'], c['text']))
        if prev:
            con.execute('UPDATE articles SET verification_status=?, verified_by=?, verified_at=?, verification_note=? WHERE id=?',
                        (prev['verification_status'], prev['verified_by'], prev['verified_at'], f'منقول من السجل {prev["id"]} (نص مطابق حرفياً). ' + (prev['verification_note'] or ''), aid))
        con.execute('INSERT INTO articles_fts(rowid, article_id, title, body) VALUES (?,?,?,?)', (aid, aid, index_text(leg['official_title']), index_text(c['text'])))
    con.commit()
    return {'legislation_id': leg_id, 'articles': len(chunks), 'numbered': sum(1 for c in chunks if c['number'] is not None)}

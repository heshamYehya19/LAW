"""Read-only, paginated access to existing legislation and amendment records."""
from .search import article_payload
from difflib import SequenceMatcher


def page_args(params):
    try:
        page = int(params.get('page', ['1'])[0])
        size = int(params.get('page_size', ['20'])[0])
    except (ValueError, TypeError, IndexError) as exc:
        raise ValueError('Invalid pagination') from exc
    if page < 1 or not 1 <= size <= 100 or page > 100000:
        raise ValueError('Invalid pagination')
    return page, size


def legislation_page(con, page, size):
    total = con.execute('SELECT count(*) FROM legislation').fetchone()[0]
    rows = con.execute('SELECT id, official_title, leg_type, number, year, issuing_authority, publication_date, status, consolidation FROM legislation ORDER BY id LIMIT ? OFFSET ?', (size, (page-1)*size)).fetchall()
    return {'items': [dict(r) for r in rows], 'page': page, 'page_size': size, 'total': total}


def articles_page(con, legislation_id, page, size, historical=False):
    where = 'legislation_id=?' + ('' if historical else ' AND superseded_at IS NULL')
    total = con.execute('SELECT count(*) FROM articles WHERE ' + where, (legislation_id,)).fetchone()[0]
    rows = con.execute('SELECT id FROM articles WHERE ' + where + ' ORDER BY document_version_id, seq, id LIMIT ? OFFSET ?', (legislation_id, size, (page-1)*size)).fetchall()
    return {'items': [article_payload(con, r[0]) for r in rows], 'page': page, 'page_size': size, 'total': total, 'historical': historical}


def amendment_page(con, page, size):
    total = con.execute('SELECT count(*) FROM amendments').fetchone()[0]
    rows = con.execute('SELECT id, amending_legislation_id, target_title, target_legislation_id, match_method FROM amendments ORDER BY id LIMIT ? OFFSET ?', (size, (page-1)*size)).fetchall()
    return {'items': [dict(r) for r in rows], 'page': page, 'page_size': size, 'total': total,
            'notice': 'Links are extracted records, not verified statements of legal effect.'}


def compare_articles(con, before_id, after_id):
    before, after = article_payload(con, before_id), article_payload(con, after_id)
    if not before or not after:
        raise LookupError('Article not found')
    a, b = before['article'], after['article']
    # Without the same known provision identity a comparison could falsely imply an amendment.
    if (before['legislation']['id'] != after['legislation']['id'] or a['number'] is None
            or a['number'] != b['number'] or a['kind'] != 'article' or b['kind'] != 'article'):
        raise ValueError('Articles do not identify the same numbered provision')
    left, right = a['text'].splitlines(keepends=True), b['text'].splitlines(keepends=True)
    changes = [{'operation': tag, 'before': ''.join(left[i:j]), 'after': ''.join(right[k:l])}
               for tag, i, j, k, l in SequenceMatcher(None, left, right, autojunk=False).get_opcodes()]
    return {'before': before, 'after': after, 'changes': changes,
            'notice': 'Textual differences only; this does not establish amendment, current law, or legal effect.'}

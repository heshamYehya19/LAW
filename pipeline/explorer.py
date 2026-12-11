"""Read-only, paginated access to existing legislation and amendment records."""
from .search import article_payload
from difflib import SequenceMatcher
from .arabic import normalize


def page_args(params):
    try:
        page = int(params.get('page', ['1'])[0])
        size = int(params.get('page_size', ['20'])[0])
    except (ValueError, TypeError, IndexError) as exc:
        raise ValueError('Invalid pagination') from exc
    if page < 1 or not 1 <= size <= 100 or page > 100000:
        raise ValueError('Invalid pagination')
    return page, size


def legislation_page(con, page, size, query='', category='', number=None, year=None):
    where, args = [], []
    if query:
        where.append("title_normalized LIKE ? ESCAPE '\\'")
        value = normalize(query).replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')
        args.append('%' + value + '%')
    if category:
        where.append('leg_type=?')
        args.append(category)
    if number is not None:
        where.append('number=?')
        args.append(number)
    if year is not None:
        where.append('year=?')
        args.append(year)
    clause = ' WHERE ' + ' AND '.join(where) if where else ''
    total = con.execute('SELECT count(*) FROM legislation' + clause, args).fetchone()[0]
    rows = con.execute('SELECT id, official_title, leg_type, number, year, issuing_authority, publication_date, status, consolidation FROM legislation' + clause + ' ORDER BY id LIMIT ? OFFSET ?', (*args, size, (page-1)*size)).fetchall()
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


def article_versions(con, article_id):
    item = article_payload(con, article_id)
    if not item:
        raise LookupError('Article not found')
    number = item['article']['number']
    if number is None or item['article']['kind'] != 'article':
        return {'items': [item], 'notice': 'Article identity is uncertain; other versions cannot be inferred.'}
    rows = con.execute("SELECT id FROM articles WHERE legislation_id=? AND kind='article' AND article_number=? ORDER BY document_version_id, seq, id", (item['legislation']['id'], number)).fetchall()
    return {'items': [article_payload(con, row[0]) for row in rows],
            'notice': 'Matching numbers are candidate versions; legal effect is not established.'}


def knowledge_graph(con, page, size):
    """Return stored amendment edges, including unmatched edges and their source provenance."""
    data = amendment_page(con, page, size)
    for item in data['items']:
        item['evidence'] = [dict(r) for r in con.execute(
            'SELECT dv.id AS version_id, dv.sha256, d.url, s.name AS source_name FROM legislation_versions lv '
            'JOIN document_versions dv ON dv.id=lv.document_version_id JOIN documents d ON d.id=dv.document_id '
            'JOIN sources s ON s.id=d.source_id WHERE lv.legislation_id=? ORDER BY dv.id',
            (item['amending_legislation_id'],)).fetchall()]
    return data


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

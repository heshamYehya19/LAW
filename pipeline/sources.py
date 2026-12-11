"""Official sources and discovery. Only plain public pages are fetched; pagination uses the
page's own ASP.NET form postback (what the 'next page' button does in a browser).
Bot-protection challenges are detected and reported, never bypassed."""
from __future__ import annotations

import re
import time
import urllib.parse

import requests
from bs4 import BeautifulSoup

from . import db
from .arabic import to_western_digits

USER_AGENT = 'LawSimplyIngest/0.1 (educational legal-information prototype; polite crawler)'
DELAY_S = 1.0

SOURCES = [
    {'key': 'lob', 'name': 'ديوان التشريع والرأي', 'base': 'https://lob.gov.jo', 'kind': 'lob', 'authority': 'ديوان التشريع والرأي', 'lists': ['/']},
    {'key': 'moj', 'name': 'وزارة العدل', 'base': 'https://www.moj.gov.jo', 'kind': 'ebv4', 'authority': 'وزارة العدل', 'lists': ['/AR/List/القوانين']},
    {'key': 'sjd', 'name': 'دائرة قاضي القضاة', 'base': 'https://sjd.gov.jo', 'kind': 'ebv4', 'authority': 'دائرة قاضي القضاة', 'lists': ['/AR/List/التشريعات_الأردنية']},
    {'key': 'mol', 'name': 'وزارة العمل', 'base': 'https://www.mol.gov.jo', 'kind': 'ebv4', 'authority': 'وزارة العمل', 'lists': ['/AR/List/القوانين']},
    {'key': 'mit', 'name': 'وزارة الصناعة والتجارة والتموين', 'base': 'https://www.mit.gov.jo', 'kind': 'ebv4', 'authority': 'وزارة الصناعة والتجارة والتموين', 'lists': ['/Ar/List/القوانين']},
]


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update({'User-Agent': USER_AGENT, 'Accept-Language': 'ar,en;q=0.5'})
    return s


def is_bot_challenge(html: str) -> bool:
    return bool(re.search(r'TSPD|bobcmn|_Incapsula_|cf-chl|challenge-platform|captcha', html[:20000], re.I))


def ensure_sources(con) -> None:
    for s in SOURCES:
        con.execute(
            'INSERT INTO sources(key,name,base_url,authority,kind,list_paths) VALUES (?,?,?,?,?,?) '
            'ON CONFLICT(key) DO UPDATE SET name=excluded.name, base_url=excluded.base_url, authority=excluded.authority, '
            'kind=excluded.kind, list_paths=excluded.list_paths',
            (s['key'], s['name'], s['base'], s['authority'], s['kind'], '|'.join(s['lists'])),
        )
    con.commit()


def _parse_ebv4(html: str, page_url: str) -> tuple[list[dict], tuple[int, int] | None]:
    soup = BeautifulSoup(html, 'html.parser')
    rows = []
    for row in soup.select('[id*="lvDocumentLibraryView_RowItem_"]'):
        label = row.find('label')
        link = row.find('a', href=re.compile(r'root_storage', re.I))
        if not link:
            continue
        size = row.select_one('.file-size')
        url = urllib.parse.urljoin(page_url, link['href'])
        rows.append({
            'url': url,
            'title': label.get_text(' ', strip=True) if label else None,
            'size': size.get_text(strip=True) if size else None,
            'ext': (re.search(r'\.([a-z0-9]{2,5})(?:$|\?)', url, re.I) or [None, None])[1],
        })
    m = re.search(r'صفحة\s*(\d+)\s*من\s*(\d+)', to_western_digits(soup.get_text(' ')))
    return rows, (int(m.group(1)), int(m.group(2))) if m else None


def _next_postback(html: str) -> dict | None:
    soup = BeautifulSoup(html, 'html.parser')
    btn = next((i for i in soup.select('input[alt="Next"]') if not i.has_attr('disabled')), None)
    if not btn:
        return None
    form = {i['name']: i.get('value', '') for i in soup.select('input[type=hidden][name]')}
    form[btn['name'] + '.x'] = '5'
    form[btn['name'] + '.y'] = '5'
    return form


def discover(con, only: list[str] | None = None, max_pages: int = 50) -> dict:
    ensure_sources(con)
    sess = session()
    summary = {}
    for src in con.execute('SELECT * FROM sources').fetchall():
        if only and src['key'] not in only:
            continue
        found = 0
        status, note = 'ok', None
        for path in src['list_paths'].split('|'):
            url = urllib.parse.urljoin(src['base_url'], urllib.parse.quote(path, safe='/'))
            try:
                r = sess.get(url, timeout=40)
            except requests.RequestException as e:
                status, note = 'unreachable', str(e)[:300]
                db.log(con, 'error', 'discover', f'{src["key"]} unreachable: {e}', url)
                continue
            if r.status_code != 200:
                status, note = 'http_error', f'HTTP {r.status_code}'
                db.log(con, 'error', 'discover', f'{src["key"]} HTTP {r.status_code}', url)
                continue
            if is_bot_challenge(r.text):
                status = 'blocked_bot_protection'
                note = 'The site answers with a JavaScript bot-protection challenge (F5/TSPD). Not bypassed by design.'
                db.log(con, 'warn', 'discover', f'{src["key"]}: bot-protection challenge, skipped', url)
                continue
            if src['kind'] != 'ebv4':
                status, note = 'unsupported_layout', 'No parser for this site layout yet.'
                continue
            html, page_url, pages_seen = r.text, url, 0
            while True:
                pages_seen += 1
                rows, pager = _parse_ebv4(html, page_url)
                for row in rows:
                    cur = con.execute('SELECT id FROM documents WHERE url=?', (row['url'],)).fetchone()
                    if cur:
                        con.execute('UPDATE documents SET last_seen_at=?, list_title=COALESCE(?, list_title), file_size_label=? WHERE id=?',
                                    (db.now(), row['title'], row['size'], cur['id']))
                    else:
                        con.execute('INSERT INTO documents(source_id,url,list_page_url,list_title,file_size_label,file_ext,discovered_at,last_seen_at) '
                                    'VALUES (?,?,?,?,?,?,?,?)', (src['id'], row['url'], url, row['title'], row['size'], (row['ext'] or '').lower(), db.now(), db.now()))
                        found += 1
                con.commit()
                if not pager or pager[0] >= pager[1] or pages_seen >= max_pages:
                    break
                form = _next_postback(html)
                if not form:
                    db.log(con, 'warn', 'discover', f'{src["key"]}: pager says {pager} but no next button', url)
                    break
                time.sleep(DELAY_S)
                r = sess.post(url, data=form, timeout=40)
                if r.status_code != 200 or is_bot_challenge(r.text):
                    db.log(con, 'error', 'discover', f'{src["key"]}: pagination failed HTTP {r.status_code}', url)
                    break
                html = r.text
                newp = _parse_ebv4(html, page_url)[1]
                if newp and pager and newp[0] <= pager[0]:
                    db.log(con, 'warn', 'discover', f'{src["key"]}: pagination did not advance ({newp})', url)
                    break
            db.log(con, 'info', 'discover', f'{src["key"]}: {pages_seen} list page(s), {found} new document(s)', url)
        con.execute('UPDATE sources SET access_status=?, access_note=?, last_crawled_at=? WHERE id=?', (status, note, db.now(), src['id']))
        con.commit()
        summary[src['key']] = {'status': status, 'new_documents': found}
        time.sleep(DELAY_S)
    return summary

"""Legal coverage registry: what legislation the database holds, how far it can be relied on, and what is missing.

    python -m pipeline.coverage [out.md]      writes pipeline/evaluation/coverage.md and coverage.json

For every legislation held: its type and year, live and superseded articles, how its text was extracted (OCR or PDF
text), whether any article was verified by a person, the laws recorded as amending it, whether the source publishes it
consolidated, and which areas of the assistant rely on it. Flags:
  unverified          no article of it has been verified by a person (all text is machine-extracted)
  amended_not_merged  amending laws are recorded and the source does not say the text is consolidated, so a provision
                      shown may be outdated
  newer_law_exists    a newer text is known to replace it (situations.NEWER_LAW_NOTICE)
For every text the assistant's domains rely on but the database does not hold: whether a crawled official source lists
it (not ingested) or it was not seen at any source we can crawl. Not seen is never reported as nonexistent: the main
official register (lob.gov.jo) refuses automated access. No document, link or article number is made up here.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from . import db
from .arabic import normalize
from .legal_issues import ISSUES
from .matching import DOMAINS
from .situations import AREAS, MISSING_LAW_NAMES, NEWER_LAW_NOTICE, NOT_IN_DATABASE

# Missing texts by subject, so the gaps read as a list of what to collect.
MISSING_GROUPS = {
    'higher_education': ('التعليم العالي والجامعات', ('قانون التعليم العالي والبحث العلمي', 'قانون الجامعات الأردنية')),
    'university_regulations': ('أنظمة الجامعات وتعليماتها', ('أنظمة الجامعة المعنية وتعليماتها (تختلف من جامعة لأخرى)',
                                                            'أنظمة المنح والبعثات لدى الجهة المانحة أو الجامعة')),
    'copyright': ('حق المؤلف والملكية الفكرية', ('قانون حماية حق المؤلف والحقوق المجاورة',)),
    'personal_status': ('الأحوال الشخصية', ('قانون الأحوال الشخصية',)),
    'landlord_tenant': ('المالكين والمستأجرين', ('قانون المالكين والمستأجرين رقم 11 لسنة 1994 وتعديلاته',)),
    'cybercrime': ('الجرائم الإلكترونية', ('قانون الجرائم الإلكترونية',)),
    'medical': ('المسؤولية الطبية', ('قانون المسؤولية الطبية والصحية',)),
}
EXPECTED_MISSING = sorted({m for d in DOMAINS.values() for m in d['missing']} | set(MISSING_LAW_NAMES.values()) |
                          set(NOT_IN_DATABASE.values()) | {m for _, names in MISSING_GROUPS.values() for m in names} |
                          {i.missing for i in ISSUES if i.missing})
# Held texts a newer one replaces (situations.NEWER_LAW_NOTICE names the newer texts).
NEWER_TITLES = {'civil_service': 'نظام الخدمة المدنية'}


def _users(title: str) -> list[str]:
    """The assistant's areas and domains that name this legislation as governing law."""
    n = normalize(title)
    out = [label for key, label, _p, laws, _t in AREAS if any(normalize(f) in n for f in laws)]
    out += [d['label'] for d in DOMAINS.values() if any(normalize(f) in n for f in d['laws'])]
    return sorted(set(out))


def held(con) -> list[dict]:
    amended_by: dict[int, list[str]] = {}
    for target, title in con.execute('SELECT a.target_legislation_id, l.official_title FROM amendments a JOIN legislation l '
                                     'ON l.id = a.amending_legislation_id WHERE a.target_legislation_id IS NOT NULL'):
        amended_by.setdefault(target, []).append(title)
    stats = {r[0]: r[1:] for r in con.execute(
        "SELECT legislation_id, SUM(superseded_at IS NULL), SUM(superseded_at IS NOT NULL), "
        "SUM(superseded_at IS NULL AND extraction_method = 'ocr'), SUM(superseded_at IS NULL AND verification_status = 'verified'), "
        "SUM(superseded_at IS NULL AND article_number IS NOT NULL) "
        "FROM articles WHERE kind != 'preamble' GROUP BY legislation_id")}
    newer = [normalize(NEWER_TITLES[k]) for k in NEWER_LAW_NOTICE if k in NEWER_TITLES]
    rows = []
    for lid, title, typ, year, status, consolidation in con.execute(
            'SELECT id, official_title, leg_type, year, status, consolidation FROM legislation ORDER BY leg_type, official_title'):
        live, superseded, ocr, verified, numbered = (stats.get(lid) or (0, 0, 0, 0, 0))
        flags = []
        if live and not verified:
            flags.append('unverified')
        if amended_by.get(lid) and consolidation != 'publisher_consolidated':
            flags.append('amended_not_merged')
        if any(n in normalize(title) for n in newer):
            flags.append('newer_law_exists')
        # Category: historical (replaced, or every article superseded) / partial (a law or bylaw of 3 articles or fewer:
        # the extraction likely stopped early) / verified (an article checked by a person) / needs_review.
        category = ('historical' if 'newer_law_exists' in flags or (superseded and not live) or (status or '').startswith('repeal') else
                    'partial' if typ in ('law', 'regulation') and (live or 0) <= 3 else
                    'verified' if verified else 'needs_review')
        rows.append({'id': lid, 'title': title, 'type': typ, 'year': year, 'status': status, 'consolidation': consolidation,
                     'category': category, 'numbered_share': round((numbered or 0) / live, 2) if live else None,
                     'articles': live or 0, 'superseded_articles': superseded or 0,
                     'ocr_share': round((ocr or 0) / live, 2) if live else None, 'verified_articles': verified or 0,
                     'amended_by': amended_by.get(lid, []), 'used_by': _users(title), 'flags': flags})
    return rows


def missing(con) -> list[dict]:
    titles = [t for (t,) in con.execute('SELECT official_title FROM legislation')]
    listed = [(t, u) for t, u in con.execute('SELECT list_title, url FROM documents')]
    group_of = {m: key for key, (_l, names) in MISSING_GROUPS.items() for m in names}
    rows, seen_core = [], set()
    for name in sorted(EXPECTED_MISSING, key=len, reverse=True):  # the fullest name of a text first
        core = ' '.join(normalize(name.split('(')[0]).replace('وتعديلاته', '').split()[:4])
        if any(c.startswith(core) or core.startswith(c) for c in seen_core) or any(core in normalize(t) for t in titles):
            continue
        seen_core.add(core)
        seen = [(t, u) for t, u in listed if t and core in normalize(t)]
        rows.append({'text': name, 'group': group_of.get(name, 'other'),
                     'status': 'listed_not_indexed' if seen else 'not_seen_at_crawled_sources',
                     'listed_at': seen[0][1] if seen else None})
    return rows


def audit(con) -> dict:
    sources = [{'key': k, 'access': a, 'note': n} for k, a, n in con.execute('SELECT key, access_status, access_note FROM sources')]
    return {'held': held(con), 'missing': missing(con), 'sources': sources}


FLAG_AR = {'unverified': 'غير متحقق منه بشرياً', 'amended_not_merged': 'عُدّل وقد لا تكون التعديلات مدمجة',
           'newer_law_exists': 'يوجد تشريع أحدث يحل محله'}
STATUS_AR = {'listed_not_indexed': 'مدرج في مصدر رسمي ولم يُستورد',
             'not_seen_at_crawled_sources': 'لم يظهر في المصادر التي يمكننا جمعها (قد يكون موجوداً)'}


CATEGORY_AR = {'verified': 'متوفر ومتحقق منه', 'needs_review': 'متوفر ويحتاج مراجعة بشرية', 'partial': 'متوفر جزئياً',
               'historical': 'تاريخي أو حلّ محله تشريع أحدث'}


def _pct(v):
    return '' if v is None else f'{v:.0%}'


def report(reg: dict) -> str:
    h, m = reg['held'], reg['missing']
    out = ['# Legal coverage registry', '',
           'Generated by `python -m pipeline.coverage` from the database itself. "Not seen" means not seen at the sources we '
           'can crawl, not that the text does not exist: lob.gov.jo blocks automated access.', '',
           f"- Legislation held: {len(h)} ({sum(r['articles'] for r in h)} live articles)",
           f"- Articles verified by a person: {sum(r['verified_articles'] for r in h)}",
           f"- Amended, consolidation not confirmed: {sum('amended_not_merged' in r['flags'] for r in h)}",
           f"- Replaced by a newer text we do not hold: {sum('newer_law_exists' in r['flags'] for r in h)}",
           f"- Texts the assistant needs that are missing: {len(m)}", '',
           '| Category | Legislation |', '|---|---|',
           *[f"| {CATEGORY_AR[c]} | {sum(r['category'] == c for r in h)} |" for c in CATEGORY_AR],
           f"| مفقود كلياً | {len(m)} |", '',
           'Article numbers are readable (not lost to OCR) for '
           f"{sum(round((r['numbered_share'] or 0) * r['articles']) for r in h)} of {sum(r['articles'] for r in h)} articles; "
           'a citation then names the article by its position and law instead of its number.', '',
           '## Missing legislation', '', '| Subject | Text | Status |', '|---|---|---|']
    for r in sorted(m, key=lambda r: (r['group'], r['text'])):
        subject = MISSING_GROUPS.get(r['group'], ('أخرى',))[0]
        out.append(f"| {subject} | {r['text']} | {STATUS_AR[r['status']]}{' ' + r['listed_at'] if r['listed_at'] else ''} |")
    out += ['', '## Legislation the assistant relies on', '',
            '| Legislation | Category | Type | Year | Articles | Numbers readable | OCR | Amended by | Used for | Flags |',
            '|---|---|---|---|---|---|---|---|---|---|']
    for r in [r for r in h if r['used_by']]:
        out.append(f"| {r['title']} | {CATEGORY_AR[r['category']]} | {r['type']} | {r['year'] or ''} | {r['articles']} | "
                   f"{_pct(r['numbered_share'])} | {_pct(r['ocr_share'])} | "
                   f"{'؛ '.join(r['amended_by'][:3])} | {'، '.join(r['used_by'])} | {'، '.join(FLAG_AR[f] for f in r['flags'])} |")
    out += ['', '## Other legislation held', '', '| Legislation | Category | Type | Year | Articles | Flags |', '|---|---|---|---|---|---|']
    for r in [r for r in h if not r['used_by']]:
        out.append(f"| {r['title']} | {CATEGORY_AR[r['category']]} | {r['type']} | {r['year'] or ''} | {r['articles']} | "
                   f"{'، '.join(FLAG_AR[f] for f in r['flags'])} |")
    out += ['', '## Sources', ''] + [f"- {s['key']}: {s['access']}{' (' + s['note'] + ')' if s['note'] else ''}" for s in reg['sources']]
    return '\n'.join(out) + '\n'


def main():
    con = db.connect_ro()
    reg = audit(con)
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / 'evaluation' / 'coverage.md'
    target.write_text(report(reg), encoding='utf-8')
    target.with_suffix('.json').write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding='utf-8')
    print(f"held {len(reg['held'])}, missing {len(reg['missing'])} -> {target}")


if __name__ == '__main__':
    main()

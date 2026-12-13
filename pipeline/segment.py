"""Metadata parsing and article segmentation. Only facts literally present in the source title or
text are recorded; anything else stays NULL / 'unknown'."""
from __future__ import annotations

import re

from .arabic import clean_extracted, normalize, to_western_digits

MAX_GAP = 6  # tolerated jump between consecutive detected article numbers (missed headings)

ORDINALS = {
    'الاولي': 1, 'الاولى': 1, 'الثانيه': 2, 'الثالثه': 3, 'الرابعه': 4, 'الخامسه': 5,
    'السادسه': 6, 'السابعه': 7, 'الثامنه': 8, 'التاسعه': 9, 'العاشره': 10,
}

# Heading at line start: "المادة (12)", "المادة 12 -", "مادة ١٢:", "- المادة 1 -", "المادة الأولى", "المادة -" (OCR lost digit)
HEAD_RE = re.compile(
    r'^[ \t\-–—_ـ•*()\[\]]*(?P<kw>(?:ال)?مـ*اـ*دـ*[ةه])[ \t]*[\(\[{]?[ \t]*[-–—]?[ \t]*'
    r'(?P<num>[0-9٠-٩۰-۹]{1,3}|ال[اأإ]ول[ىي]|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|الثامنة|التاسعة|العاشرة)?'
    r'[ \t]*(?P<bis>مكرر[ةه]?)?[ \t]*[\)\]}]?[ \t]*(?P<sep>[-–—:.“”"،])?',
    re.M,
)


# OCR of right-to-left headings often reverses them: "7١ المادة -", "7١] المادة -", or mid-line after a sentence end
# (". 71٠4 المادة - لكل عامل"). The digits are unreliable; the heading only splits the text (OCR text only).
REV_HEAD_RE = re.compile(
    r'(?:^[ \t]*|(?<=[.:؛])[ \t]+)(?P<num>[0-9٠-٩۰-۹|\]\[]{1,5})[ \t]*\]?[ \t]*(?:ال)?مـ*اـ*دـ*[ةه][ \t]*[-–—]',
    re.M,
)


def parse_title(title: str | None) -> dict:
    t = to_western_digits(clean_extracted(title or '')).strip()
    t = re.sub(r'ـ+', '', t)
    n = normalize(t)
    if 'دستور' in n:
        typ = 'constitution'
    elif re.search(r'^(?:قانون\s+)?معدل\s+ل?قانون|^قانون\s+معدل', n):
        typ = 'amending_law'
    elif re.search(r'^(?:نظام\s+)?معدل\s+ل?نظام|^نظام\s+معدل|^النظام\s+المعدل', n):
        typ = 'amending_regulation'
    elif n.startswith('قانون'):
        typ = 'law'
    elif n.startswith('نظام'):
        typ = 'regulation'
    elif n.startswith('تعليمات'):
        typ = 'instructions'
    else:
        typ = 'other'
    m = re.search(r'رقم\s*\(?\s*(\d{1,4})\s*\)?\s*لسن[ةه]\s*\(?\s*(\d{4})', t)
    number, year = (int(m.group(1)), int(m.group(2))) if m else (None, None)
    if year is None:
        y = re.search(r'لسن[ةه]\s*(\d{4})', t) or re.search(r'\b(19\d{2}|20\d{2})\b', t)
        year = int(y.group(1)) if y else None
    consolidated = bool(re.search(r'وتعديلاته|محدث|المعدل\s+حتى', n))
    target = None
    if typ in ('amending_law', 'amending_regulation'):
        mt = re.search(r'معدل\s+(ل?(?:قانون|نظام)\s+.+?)(?:\s+رقم|\s+لسن|$)', t)
        if mt:
            target = re.sub(r'^ل', '', mt.group(1)).strip()
    return {'title': t, 'type': typ, 'number': number, 'year': year, 'publisher_consolidated': consolidated, 'amends': target}


def parse_text_metadata(text: str) -> dict:
    t = to_western_digits(clean_extracted(text[:6000]))
    out: dict = {}
    m = re.search(r'(?:المنشور|المنشورة|نشر)\s+على\s+الصفحة\s*\(?(\d+)\)?\s+من\s+عدد\s+الجريدة\s+الرسمية\s+رقم\s*\(?(\d+)\)?\s+(?:الصادر\s+)?بتاريخ\s*(\d{1,2}\s*/\s*\d{1,2}\s*/\s*\d{4})', t)
    if m:
        out['gazette_number'] = m.group(2)
        out['publication_date'] = re.sub(r'\s', '', m.group(3))
        out['publication_evidence'] = m.group(0)[:300]
    e = re.search(r'(ويعمل\s+به[^.\n]{0,160})', t)
    if e:
        out['effective_rule'] = e.group(1).strip()
    c = re.search(r'يسمى\s+هذا\s+(?:القانون|النظام)\s*\(?([^)\n]{5,150})\)?', t)
    if c:
        out['cited_title'] = c.group(1).strip(' ()')
    return out


def _num(raw: str | None) -> int | None:
    if not raw:
        return None
    w = to_western_digits(raw)
    if w.isdigit():
        return int(w)
    return ORDINALS.get(normalize(raw))


def segment(pages: list[tuple[int, str]], trust_numbers: bool = True) -> list[dict]:
    """pages: [(page_no, text)]. Returns chunks with exact text and page span.
    Numbered headings are accepted only if they keep a plausible increasing sequence, which rejects
    in-text references like 'المادة (5) من القانون الأصلي' that happen to start a line.
    trust_numbers=False (OCR): headings still split the text, but no article number is assigned; the label shows
    the raw OCR reading so nothing is presented as a confirmed number."""
    full, offsets = '', []
    for no, txt in pages:
        offsets.append((len(full), no))
        full += clean_extracted(txt).rstrip() + '\n'

    def page_at(pos: int) -> int:
        cur = offsets[0][1] if offsets else 1
        for start, no in offsets:
            if start <= pos:
                cur = no
            else:
                break
        return cur

    # 1) collect candidate headings
    cands = []  # (pos, num|None, bis, short_line, has_sep)
    for m in HEAD_RE.finditer(full):
        line_end = full.find('\n', m.start())
        line = full[m.start(): line_end if line_end != -1 else len(full)]
        rest = full[m.end(): m.end() + 40]
        # in-text cross reference ("المادة (5) من هذا القانون") -> not a heading
        if re.match(r'\s*(?:من|في|و|او|أو|السابقة|المذكورة)\b', rest) and not m.group('sep'):
            continue
        raw = full[m.end('kw'): m.end()].strip(' 	-–—:.')[:12]
        cands.append((m.start(), _num(m.group('num')), bool(m.group('bis')), len(line.strip()) <= 30, bool(m.group('sep')), raw))
    if not trust_numbers:
        taken = {p for p, *_ in cands}
        for m in REV_HEAD_RE.finditer(full):
            pos = m.start('num')
            if not any(abs(pos - p) <= 8 for p in taken):
                cands.append((pos, None, False, True, True, m.group('num').strip('[]| ')))
        cands.sort(key=lambda c: c[0])

    # 2) longest plausible increasing chain of numbered headings (robust to OCR digit errors / missed headings)
    numbered = [c for c in cands if c[1] is not None and c[1] > 0] if trust_numbers else []
    n = len(numbered)
    best = [1] * n
    prev = [-1] * n
    for i in range(n):
        for j in range(max(0, i - 60), i):
            a, b = numbered[j][1], numbered[i][1]
            if (a < b <= a + MAX_GAP) or (a == b and numbered[i][2]):
                if best[j] + 1 > best[i]:
                    best[i], prev[i] = best[j] + 1, j
    chain = set()
    if n:
        k = max(range(n), key=lambda i: (best[i], -numbered[i][1]))
        while k != -1:
            chain.add(numbered[k][0])
            k = prev[k]

    heads = []
    for pos, num, bis, short, sep, raw in cands:
        if not trust_numbers:
            if short or sep or num is not None:
                heads.append((pos, None, False, 'ocr:' + raw))
        elif num is not None and pos in chain:
            heads.append((pos, num, bis, 'article'))
        elif num is not None and short:
            heads.append((pos, None, False, 'uncertain'))  # looks like a heading but its number breaks the sequence
        elif num is None and sep and short:
            heads.append((pos, None, False, 'unreadable'))
    chunks = []
    if heads and heads[0][0] > 0:
        pre = full[: heads[0][0]].strip()
        if len(pre) > 30:
            chunks.append({'kind': 'preamble', 'number': None, 'label': 'الديباجة / العنوان', 'text': pre, 'page_from': page_at(0), 'page_to': page_at(heads[0][0])})
    for i, (pos, num, bis, how) in enumerate(heads):
        end = heads[i + 1][0] if i + 1 < len(heads) else len(full)
        body = full[pos:end].strip()
        if not body:
            continue
        if how.startswith('ocr:'):
            r = how[4:].strip()
            label, kind = (f'مادة — رقمها كما قرأه OCR «{r}» (غير مؤكد)' if r else 'مادة — رقمها غير مقروء (OCR)'), 'unnumbered'
        elif how == 'unreadable':
            label, kind = 'مادة رقمها غير مقروء', 'unnumbered'
        elif how == 'uncertain':
            label, kind = 'مادة رقمها غير مؤكد', 'unnumbered'
        else:
            label, kind = f'المادة ({num}){" مكررة" if bis else ""}', 'article'
        chunks.append({'kind': kind, 'number': num, 'label': label, 'text': body, 'page_from': page_at(pos), 'page_to': page_at(max(pos, end - 1))})
    if not heads and full.strip():
        chunks.append({'kind': 'unnumbered', 'number': None, 'label': 'نص غير مقسّم إلى مواد', 'text': full.strip(), 'page_from': page_at(0), 'page_to': page_at(len(full) - 1)})
    return chunks

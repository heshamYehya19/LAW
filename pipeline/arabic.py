"""Arabic text utilities: digit normalization, search normalization, light stemming,
and text-layer quality scoring. Stored legal text is never rewritten by these helpers
except `clean_extracted`, which only removes invisible bidi control characters."""
from __future__ import annotations

import re
import unicodedata

ARABIC_INDIC = str.maketrans('٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹', '01234567890123456789')
BIDI_CONTROLS = re.compile('[‎‏‪-‮⁦-⁩﻿]')
DIACRITICS = re.compile('[ؐ-ًؚ-ٰٟۖ-ۭـ]')  # tashkeel + tatweel
NON_WORD = re.compile(r'[^ء-ي0-9a-z\s]')

STOPWORDS = {
    'في', 'من', 'على', 'الى', 'او', 'ان', 'عن', 'مع', 'هذا', 'هذه', 'ذلك', 'التي', 'الذي', 'الذين', 'ما', 'لا', 'لم',
    'كان', 'اي', 'كل', 'بعد', 'قبل', 'به', 'بها', 'له', 'لها', 'هو', 'هي', 'او', 'ثم', 'اذا', 'قد', 'و', 'يا', 'شو',
    'انا', 'انت', 'بدي', 'بدو', 'اله', 'الي', 'عشان', 'ليش', 'كيف', 'هل', 'وين', 'متى', 'كم', 'حقوقي', 'حقي', 'بيحقله',
    'بيحق', 'لازم', 'اعرف', 'ولا', 'بدون', 'اشي', 'شي', 'مثل', 'عند', 'عندي',
    # generic legal words: present in nearly every article, so they are not evidence of relevance
    'لي', 'لك', 'يحق', 'يجوز', 'ممكن', 'بقدر', 'اقدر', 'حقوقي', 'انه', 'انها', 'قانون', 'القانون', 'قان', 'نظام', 'النظام', 'ماده', 'الماده', 'مواد', 'تشريع', 'اردني', 'الاردني', 'اردن',
}

# Dialect / everyday words -> formal legal vocabulary. Search-time query expansion only; never stored as law.
EXPANSIONS = {
    'فنش': ['انهاء', 'فصل'], 'فنشني': ['انهاء', 'فصل'], 'فنشوني': ['انهاء', 'فصل'], 'فصلني': ['انهاء', 'فصل'], 'فصلوني': ['انهاء', 'فصل'], 'طردوني': ['فصل', 'انهاء'],
    'رفدوني': ['فصل'], 'شغل': ['عمل'], 'الشغل': ['عمل'], 'شغلي': ['عمل'], 'معاش': ['اجر', 'راتب'], 'راتبي': ['اجر', 'راتب'],
    'اجار': ['ايجار', 'اجره'], 'الاجار': ['ايجار', 'اجره'], 'يطلعني': ['اخلاء'], 'طلعني': ['اخلاء'],
    'بضاعه': ['سلعه'], 'خربانه': ['عيب'], 'خربان': ['عيب'], 'معيوب': ['عيب'], 'يرجعها': ['اعاده', 'استرداد'],
    'ترجيع': ['اعاده', 'استرداد'], 'اوفرتايم': ['اضافي'], 'اجازه': ['اجازه'], 'سجن': ['حبس'], 'حبسوني': ['حبس', 'توقيف'],
    'وقفوني': ['توقيف', 'قبض'], 'انهي': ['انهاء'], 'انهى': ['انهاء'], 'نهى': ['انهاء'], 'مسكوني': ['قبض'], 'مخالفه': ['مخالفه'], 'العربيه': ['العربيه', 'لغه'],
}

# Common variants are search alternatives only. In particular, "طرد" can
# refer to dismissal or eviction; the other query concepts must disambiguate.
EXPANSIONS.update({
    'طردني': ['فصل', 'اخلاء'], 'طردتني': ['فصل', 'اخلاء'],
    'طردونا': ['فصل', 'اخلاء'], 'طردته': ['فصل', 'اخلاء'],
    'اشتغلت': ['عمل'], 'بشتغل': ['عمل'], 'يشتغل': ['عمل'],
    'رواتب': ['اجر', 'راتب'], 'راتبنا': ['اجر', 'راتب'],
    'معاشي': ['اجر', 'راتب'], 'اجور': ['اجر', 'راتب'],
})

PREFIXES = ('وبال', 'وال', 'بال', 'كال', 'فال', 'لل', 'ال', 'وب', 'ول', 'و')
SUFFIXES = ('هما', 'كما', 'ات', 'ون', 'ين', 'ها', 'هم', 'ية', 'يه', 'ه', 'ة', 'ي')


def to_western_digits(s: str) -> str:
    return s.translate(ARABIC_INDIC)


def clean_extracted(s: str) -> str:
    """Remove invisible bidi marks and normalize Unicode compatibility forms (presentation-form glyphs).
    Does not change wording."""
    s = BIDI_CONTROLS.sub('', s)
    s = unicodedata.normalize('NFKC', s)
    return s.replace('\r', '')


def normalize(s: str) -> str:
    """Search normalization (lossy, for indexing only)."""
    s = to_western_digits(clean_extracted(s)).lower()
    s = DIACRITICS.sub('', s)
    s = re.sub('[إأآٱ]', 'ا', s)
    s = s.replace('ى', 'ي').replace('ة', 'ه').replace('ؤ', 'و').replace('ئ', 'ي')
    s = NON_WORD.sub(' ', s)
    return re.sub(r'\s+', ' ', s).strip()


def stem(tok: str) -> str:
    if len(tok) <= 3 or tok.isdigit():
        return tok
    for p in PREFIXES:
        if tok.startswith(p) and len(tok) - len(p) >= 3:
            tok = tok[len(p):]
            break
    for suf in SUFFIXES:
        if tok.endswith(suf) and len(tok) - len(suf) >= 3:
            tok = tok[: -len(suf)]
            break
    return tok


def index_text(s: str) -> str:
    return ' '.join(stem(t) for t in normalize(s).split())


_STOP_NORM: set | None = None


def _stop() -> set:
    global _STOP_NORM
    if _STOP_NORM is None:  # compare in normalized form (على -> علي, إلى -> الي ...)
        _STOP_NORM = {normalize(w) for w in STOPWORDS} | {stem(normalize(w)) for w in STOPWORDS}
    return _STOP_NORM


def query_term_groups(q: str) -> list[list[str]]:
    """Keep synonyms as alternatives for one concept, not independent evidence."""
    toks = [t for t in normalize(q).split() if t not in _stop() and len(t) > 1]
    groups: list[list[str]] = []
    for t in toks:
        group: list[str] = []
        for x in [t, *EXPANSIONS.get(t, [])]:
            st = stem(x)
            if st not in group and st not in _stop():
                group.append(st)
        if group and group not in groups:
            groups.append(group)
    return groups


def query_terms(q: str) -> list[str]:
    out: list[str] = []
    for group in query_term_groups(q):
        for term in group:
            if term not in out:
                out.append(term)
    return out


# ---------- text-layer quality ----------
# Telltale artefacts of broken ToUnicode maps in Word-exported Arabic PDFs (lam-alef reversed, etc.)
GARBLE_PATTERNS = re.compile(r'(?:^|\s)(?:املادة|إال|اإل|األ|اال|إلى\S*ال\b)|\bال\s*\)|[À-ÿ]{2,}')
COMMON = {'في', 'من', 'على', 'او', 'ان', 'التي', 'الذي', 'هذا', 'القانون', 'المادة', 'وفق', 'احكام', 'لسنة'}


def text_quality(text: str) -> dict:
    t = clean_extracted(text)
    letters = re.findall(r'\w', t)
    arabic = re.findall(r'[ء-ي]', t)
    words = normalize(t).split()
    n = max(1, len(words))
    garble = len(GARBLE_PATTERNS.findall(t))
    common = sum(1 for w in words if w in COMMON)
    heads = len(re.findall(r'(?:^|\s)ال?ماد[ةه]\s*[\(\-–]?\s*[0-9٠-٩]', t))
    ratio = len(arabic) / max(1, len(letters))
    score = 0.0
    if words:
        score = min(1.0, ratio) * 0.5 + min(1.0, common / n * 8) * 0.3 + (0.2 if heads else 0.0)
        score -= min(0.6, garble / n * 40)
    return {
        'chars': len(t), 'words': len(words), 'arabic_ratio': round(ratio, 3), 'common_rate': round(common / n, 3),
        'garble_hits': garble, 'article_heads': heads, 'score': round(max(0.0, score), 3),
    }


# ---------- cross-check helpers ----------
MIRROR = str.maketrans('()[]{}', ')(][}{')


def reverse_visual_line(line: str) -> str:
    """Convert a visually-ordered RTL line (words reversed, brackets mirrored) to logical order.
    Words themselves are untouched."""
    lead = len(line) - len(line.lstrip())
    toks = line.split()
    return ' ' * lead + ' '.join(reversed(toks)).translate(MIRROR)


def token_overlap(a: str, b: str) -> float:
    ta, tb = set(normalize(a).split()), set(normalize(b).split())
    ta = {t for t in ta if len(t) > 2}
    tb = {t for t in tb if len(t) > 2}
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / min(len(ta), len(tb))


def bigrams(s: str) -> set:
    out = set()
    for line in s.splitlines():
        w = [t for t in normalize(line).split() if len(t) > 1]
        out |= set(zip(w, w[1:]))
    return out

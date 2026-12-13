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
    # dialect fillers that carry no legal meaning
    'فيه', 'فيها', 'بيحقلي', 'بيحقلهم', 'بيحقلها', 'بيحقلك', 'بعمل', 'اعمل', 'بسوي', 'اسوي', 'هيك', 'لو', 'يعني', 'واحد', 'وحده', 'حدا',
    'لسنه', 'سنه', 'بقدر', 'بقدرش', 'بتقول', 'بيقول', 'شو', 'ايش', 'اذا', 'بدي', 'بده', 'بدها', 'مين', 'ليه', 'نص', 'حسب', 'هي', 'ما', 'ماهي', 'هو',
    # Jordanian function words (negation, "also", "still", "now", "which", "only", "how much"): grammar, not content
    'مش', 'مو', 'كمان', 'وكمان', 'لسا', 'لسه', 'هلا', 'هلق', 'هسا', 'هسه', 'اللي', 'بس', 'قديش', 'شقد', 'كتير', 'شوي',
    'طيب', 'برضو', 'بعدين', 'بصير', 'بيصير', 'رح', 'راح',
    # prepositions with a pronoun and dialect modal verbs («ما عادت تقدر» = no longer able)
    'عني', 'فيي', 'معي', 'مني', 'عليي', 'الو', 'الها', 'الهم', 'عنه', 'عنها', 'منه', 'منها', 'معه', 'معها', 'عندو', 'عندها',
    'عاد', 'عادت', 'عادو', 'تقدر', 'يقدر', 'نقدر', 'بتقدر', 'بيقدر', 'بنقدر', 'صار', 'صارت', 'صارلي', 'صرلي', 'منشان', 'مشان', 'هاد', 'هاي', 'هدول', 'كيفك', 'بدنا', 'بدهم', 'بدك',
    # words that phrase a request ("give me all articles related to ..."), not content
    'اعطني', 'اعطيني', 'اريد', 'نريد', 'يريد', 'المتعلقه', 'متعلقه', 'المتعلق', 'بخصوص', 'جميع', 'المواد', 'لماذا', 'اين', 'يجب', 'خلال', 'الان', 'شخص', 'اجل',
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
    # Jordanian / Levantine everyday vocabulary -> wording used in the legislation (search-time only)
    'طردني': ['فصل', 'انهاء'], 'فصلني': ['فصل', 'انهاء'], 'فصلوني': ['فصل', 'انهاء'], 'سرحوني': ['فصل', 'انهاء'],
    'خربانه': ['معيبه', 'عيب'], 'خربان': ['معيب', 'عيب'], 'معطله': ['معيبه', 'عيب'], 'معطوبه': ['معيبه', 'عيب'], 'مضروبه': ['معيبه', 'عيب'],
    'ارجعها': ['ارجاع', 'رد'], 'ارجعه': ['ارجاع', 'رد'], 'رجعها': ['ارجاع', 'رد'], 'ارجاعها': ['ارجاع', 'رد'],
    'مصاري': ['ثمن', 'مال'], 'مصريات': ['ثمن', 'مال'], 'فلوس': ['مال', 'ثمن'], 'فلوسي': ['مال', 'ثمن'], 'مصاريي': ['مال', 'ثمن'],
    'اشتريت': ['مستهلك', 'سلعه', 'شراء'], 'البضاعه': ['سلعه'], 'الغرض': ['سلعه'],
    'البيت': ['مسكن', 'مساكن', 'منزل'], 'بيتي': ['مسكن', 'مساكن', 'منزل'], 'الدار': ['مسكن', 'مساكن', 'منزل'], 'المسكن': ['مسكن', 'مساكن'], 'المنزل': ['منزل', 'مسكن', 'مساكن'], 'يدخلوا': ['دخول'], 'يدخل': ['دخول'], 'يفتشوا': ['تفتيش'],
    'الشرطه': ['ضابطه'], 'الامن': ['ضابطه'],
    'تعويض': ['تعويض', 'ضمان'], 'ضرر': ['ضرر', 'اضرار'], 'سببلي': ['ضرر'], 'اذاني': ['ضرر', 'ايذاء'], 'ضربني': ['ايذاء', 'ضرب'],
    'حامل': ['حامل', 'حمل'], 'الحامل': ['حامل', 'حمل'], 'ولاده': ['وضع', 'امومه'], 'خلفت': ['وضع', 'امومه'],
    'متساوون': ['سواء', 'تمييز'], 'متساويين': ['سواء', 'تمييز'], 'تمييز': ['تمييز'],
    'راتب': ['راتب', 'اجر'], 'الراتب': ['راتب', 'اجر'], 'معاشي': ['اجر', 'راتب'], 'زياده': ['زياده', 'علاوه'],
    'مرضيه': ['مرضيه'], 'مرضي': ['مرضيه'], 'عيان': ['مرض', 'مرضيه'],
    'شركاء': ['شريك', 'شخص'], 'شريك': ['شريك', 'شخص'],
    'مسروق': ['سرقه'], 'سرقني': ['سرقه'], 'سرق': ['سرقه'], 'نصب': ['احتيال'], 'نصبوا': ['احتيال'], 'نصاب': ['احتيال'],
    'رشوه': ['رشوه'], 'مخدرات': ['مخدرات'],
    'المستثناه': ['استثناء', 'مستثني', 'يشمل'], 'مستثناه': ['استثناء', 'مستثني', 'يشمل'], 'المستثنيه': ['استثناء', 'مستثني', 'يشمل'],
    'التاجر': ['تاجر', 'تجار'], 'تاجر': ['تاجر', 'تجار'], 'التجار': ['تجار', 'تاجر'],
    'الشركاء': ['شريك', 'شركاء', 'شخص'], 'القبض': ['قبض', 'يقبض'], 'توقيفه': ['توقيف', 'يوقف'], 'توقيف': ['توقيف', 'يوقف'],
    # children / age: legislation says الحدث / الاحداث / الطفل / القاصر and السن
    'ولد': ['ولد', 'حدث', 'طفل'], 'اولاد': ['اولاد', 'حدث', 'احداث', 'طفل'], 'ولاد': ['اولاد', 'حدث', 'احداث', 'طفل'], 'اطفال': ['اطفال', 'طفل', 'حدث', 'احداث'],
    'صغار': ['حدث', 'احداث', 'قاصر'], 'قاصر': ['قاصر', 'حدث'], 'عمر': ['عمر', 'سن'], 'عمره': ['عمر', 'سن'], 'عمري': ['عمر', 'سن'],
    # broken plurals of time units (the stemmer only handles sound plurals)
    'يوم': ['يوم', 'ايام'], 'ايام': ['ايام', 'يوم'], 'شهر': ['شهر', 'اشهر', 'شهور'], 'اشهر': ['اشهر', 'شهر'],
    # other everyday words
    'اشغل': ['تشغيل', 'يشغل'], 'بشغل': ['تشغيل', 'يشغل'], 'يشغلوا': ['تشغيل', 'يشغل'], 'مرتي': ['زوجه'], 'زوجتي': ['زوجه'], 'جوزي': ['زوج'], 'حرامي': ['سرقه', 'سارق'], 'مديون': ['مدين', 'دين'],
    'متقاعد': ['تقاعد', 'متقاعد'], 'الحكومه': ['حكومه', 'دوله'], 'كفيل': ['كفيل', 'كفاله'],
}

# Words that ask for a definition; they are not content to look for, but favour definitional text ("X هو ...").
DEFINITION_WORDS = {'تعريف', 'معني', 'مفهوم', 'المقصود', 'يقصد', 'تعرف', 'يعرف', 'بتعريف'}
DEFINITION_OPENERS = ('من هو', 'من هم', 'ما هو', 'ما هي', 'شو يعني', 'شو هو', 'شو هي', 'ما معني', 'ما المقصود')

# Multi-word dialect expressions -> legal wording (applied to the normalized query before tokenizing).
PHRASES = {
    'بدون سبب': 'تعسفي', 'من غير سبب': 'تعسفي', 'بلا سبب': 'تعسفي',
    'بدون انذار': 'اشعار', 'من غير انذار': 'اشعار', 'بدون اشعار': 'اشعار',
    'بدون اذن': 'اذن', 'من غير اذن': 'اذن', 'اخذ مصاري': 'رد ثمن', 'ترجع المصاري': 'رد ثمن', 'ارجاع المصاري': 'رد ثمن',
    'اخذ حقي': 'حق', 'ساعات اضافيه': 'اضافي ساعات', 'وقت اضافي': 'اضافي ساعات',
}

# Ordinal article numbers ("المادة الثانية") -> digits, in normalized form.
ORDINALS = {
    'الاولي': 1, 'الاول': 1, 'الثانيه': 2, 'الثاني': 2, 'الثالثه': 3, 'الثالث': 3, 'الرابعه': 4, 'الرابع': 4,
    'الخامسه': 5, 'الخامس': 5, 'السادسه': 6, 'السادس': 6, 'السابعه': 7, 'السابع': 7, 'الثامنه': 8, 'الثامن': 8,
    'التاسعه': 9, 'التاسع': 9, 'العاشره': 10, 'العاشر': 10,
}

# Common variants are search alternatives only. In particular, "طرد" can
# refer to dismissal or eviction; the other query concepts must disambiguate.
for _key, _values in {
    'طردني': ['فصل', 'اخلاء'], 'طردتني': ['فصل', 'اخلاء'],
    'طردونا': ['فصل', 'اخلاء'], 'طردته': ['فصل', 'اخلاء'],
    'اشتغلت': ['عمل'], 'بشتغل': ['عمل'], 'يشتغل': ['عمل'],
    'رواتب': ['اجر', 'راتب'], 'راتبنا': ['اجر', 'راتب'],
    'معاشي': ['اجر', 'راتب'], 'اجور': ['اجر', 'راتب'],
}.items():
    EXPANSIONS.setdefault(_key, _values)

PREFIXES = ('وبال', 'وال', 'بال', 'كال', 'فال', 'لل', 'ال', 'وب', 'ول', 'و')
SUFFIXES = ('هما', 'كما', 'ات', 'ون', 'ين', 'ها', 'هم', 'ية', 'يه', 'ه', 'ة', 'ي')


def to_western_digits(s: str) -> str:
    return s.translate(ARABIC_INDIC)


# A PDF font in the civil-service bylaw renders the kashida (tatweel) as «ѧ» (U+0467): «الموظѧѧف», «إجѧѧازة». Inside an
# Arabic word it is never a letter; left in, it splits words, so search and the citation checks cannot match them.
PDF_FILL = re.compile('\u0467+')


def strip_fill(s: str) -> str:
    return PDF_FILL.sub('', s)


def clean_extracted(s: str) -> str:
    """Remove invisible bidi marks and normalize Unicode compatibility forms (presentation-form glyphs).
    Does not change wording."""
    s = BIDI_CONTROLS.sub('', s)
    s = unicodedata.normalize('NFKC', s)
    return strip_fill(s).replace('\r', '')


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


def apply_phrases(qn: str) -> str:
    """Append legal wording for multi-word dialect expressions found in a normalized query."""
    extra = [legal for phrase, legal in PHRASES.items() if f' {phrase} ' in f' {qn} ']
    return qn + (' ' + ' '.join(extra) if extra else '')


def _expansion_key(tok: str) -> str | None:
    """Find the dictionary form of a token, tolerating attached prefixes (و ف ب ل لل ال وال بال ...)."""
    if tok in EXPANSIONS:
        return tok
    for p in ('وبال', 'وال', 'بال', 'فال', 'كال', 'لل', 'ال', 'وب', 'ول', 'و', 'ف', 'ب', 'ل'):
        if tok.startswith(p) and len(tok) - len(p) >= 2:
            rest = tok[len(p):]
            for cand in (rest, 'ال' + rest):
                if cand in EXPANSIONS:
                    return cand
    return None


def verb_variants(st: str) -> list[str]:
    """Present-tense forms for a root / masdar, so a question's noun finds the law's verb:
    قبض -> يقبض, توقيف -> يوقف. Search-time only."""
    if st.isdigit():
        return []
    if len(st) == 3:
        return ['ي' + st, 'ت' + st]
    if len(st) == 5 and st[0] == 'ت' and st[3] == 'ي':  # تفعيل masdar
        return ['ي' + st[1] + st[2] + st[4]]
    return []


def is_definition_question(q: str) -> bool:
    n = normalize(q)
    return any(n.startswith(o) or f' {o} ' in f' {n} ' for o in DEFINITION_OPENERS) or any(t in DEFINITION_WORDS for t in n.split())


def query_concepts(q: str, variants: bool = True) -> list[list[str]]:
    """Meaningful query words, each with its search-time expansions, as stemmed alternatives.
    A concept is matched by an article when any of its alternatives occurs."""
    toks = [t for t in apply_phrases(normalize(q)).split() if t not in _stop() and len(t) > 1 and t not in DEFINITION_WORDS]
    out: list[list[str]] = []
    seen: set[str] = set()
    for t in toks:
        key = _expansion_key(t)
        exp = EXPANSIONS.get(key, []) if key else []
        # Pure dialect words (their expansions do not include the word itself) are replaced, not kept:
        # their light stem can collide with unrelated legal words (الشرطه -> شرط "condition").
        base = [t] if not exp or key in exp else []
        alts = []
        for x in [*base, *exp]:
            st = stem(x)
            if st not in _stop() and st not in alts and len(st) > 1:
                alts.append(st)
        if variants:
            for a in list(alts):
                alts += [v for v in verb_variants(a) if v not in alts]
        alts = [a for a in alts if a not in seen]
        if alts:
            seen.update(alts)
            out.append(alts)
    return out


def query_term_groups(q: str) -> list[list[str]]:
    return query_concepts(q, variants=False)


def query_terms(q: str) -> list[str]:
    return [t for alts in query_concepts(q, variants=False) for t in alts]


# ---------- merged articles ----------
_HEAD_WORDS = {'الماده', 'ماده'}
_NOT_HEAD = {'في', 'من', 'هذه', 'هذا', 'او', 'علي', 'الي', 'عن', 'ان', 'كل', 'لكل'}


def _is_heading(line):
    """A line that is only an (often garbled) article heading: «المادة (9):», «7١ المادة -», «- المادة مه]»."""
    if len(line) > 25:
        return False
    toks = normalize(line).split()
    rest = [t for t in toks if t not in _HEAD_WORDS]
    return len(rest) < len(toks) and len(rest) <= 3 and not set(rest) & _NOT_HEAD and all(t.isdigit() or len(t) <= 3 for t in rest)


def article_blocks(text):
    """OCR sometimes merges consecutive articles into one record. Split at heading lines -> [(heading, body), ...];
    the text itself is unchanged and nothing is dropped."""
    blocks, head, cur = [], None, []
    for line in text.splitlines():
        if _is_heading(line):
            if cur:
                blocks.append((head, ' '.join(cur)))
            head, cur = ' '.join(line.split()), []
        elif line.strip():
            cur.append(' '.join(line.split()))
    if cur:
        blocks.append((head, ' '.join(cur)))
    return blocks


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

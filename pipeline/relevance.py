"""Question-to-article relevance: the stage between retrieval and the model.

Retrieval casts a wide net (an area's legal vocabulary, the user's own words, legal sub-questions, issues). This stage
decides what actually reaches the model.

Why a separate matcher. The search index stores light stems, and the stemmer conflates words that matter here
(«عربون» and «العربية» both index as «عرب»; «الضمان الاجتماعي» is two unrelated stems). Relevance is therefore judged on
the articles' own normalized words, through a read-only in-memory lexicon built once from the live articles (the database
is never written):

1. Concepts. Each content word of the question (stopwords and Jordanian function words removed) becomes a concept with
   alternatives: the word without attached clitics («بالأجر» -> «اجر»), without pronoun endings with the tā' marbūṭa
   restored («جوالي» -> «جوال», «قطتي» -> «قطه»), without the dialect present-tense «ب» («بنفذ» -> «نفذ»), plus the formal
   expansions of dialect words already used by search (arabic.EXPANSIONS). Adjacent concepts that form a collocation in
   the corpus («الضمان الاجتماعي», «براءة الاختراع») also form a phrase concept, matched only when the words are adjacent.
2. Weights. A concept weighs its IDF in the lexicon. A concept in a large share of articles is generic and weighs little;
   a concept absent from every article is not held against an article but is counted: a question made mostly of words the
   legislation never uses is not about the legislation.
3. Candidates are the pipeline's hits plus, when retrieval was confined to the law of a detected area or to legal
   sub-questions, the best hits of an unconfined search: an area is a phrase-based guess, and a wrong guess must not hide
   the law the question's own words point to. Each is scored by the weighted share of the question's concepts it contains;
   boilerplate (short title, definitions list, enforcement clause) is discounted unless a definition is asked. Candidates
   far below the best are dropped; the rest are ordered by score.
4. With nothing adequately relevant and nothing tying the question to law (no area, issue, domain, named law, article
   number or conversation), the question is classified before any model call: off-topic when its words are mostly foreign
   to the legislation, otherwise not covered by the texts we hold.

Nothing here writes legal content: it selects among retrieved articles and explains a refusal.
"""
from __future__ import annotations

import bisect
import math
import re
from functools import lru_cache

from .arabic import EXPANSIONS, _stop, is_definition_question, normalize
from .dialect import restate

GENERIC_SHARE = 0.06      # a concept in more than this share of live articles is generic
GENERIC_FACTOR = 0.25     # weight of a generic concept relative to its IDF
FORMAL_FACTOR = 0.6       # weight of a concept that only comes from the formal restatement of a dialect question
KEEP_RATIO = 0.55         # keep candidates scoring at least this share of the best candidate
KEEP_MIN = 0.2            # and at least this absolute score
STRONG_MATCH = 0.75       # a question with no legal cue is answered only on a strong match (score and word share)
NOTHING_MATCHED = 0.05    # a legal question is refused as not covered only when nothing matched at all
NOTHING_SHARED = 0.01     # ... (no distinctive word of the question in any candidate)
CONFIDENT_COVERAGE = 0.6  # a top-3 retrieval hit with this concept coverage (retrieval's own measure, which also reads
                          # the dialect restatement) is never dropped, and a legal question with one is never refused
LEGAL_DF = 10             # a word used in at least this many articles is part of the legislation's vocabulary (reported)
BOILERPLATE_FACTOR = 0.5
EXTRA_GLOBAL = 8          # unconfined candidates considered when retrieval was confined
AREA_FIT = 0.45           # unconfined candidates are considered only when the best confined one fits the question less

OFF_TOPIC_NOTICE = ('يبدو أن سؤالك لا يتعلق بمسألة قانونية تنظمها التشريعات الأردنية المتوفرة لدينا، لذلك لم نرسل '
                    'إليه أي نص قانوني ولم نكتب إجابة. إن كان وراءه موقف قانوني (عقد، عمل، شكوى، حق مالي...) '
                    'فاكتب الوقائع وسنبحث في التشريعات المناسبة.')
NOT_COVERED_NOTICE = ('بحثنا في التشريعات المتوفرة في قاعدة بياناتنا ولم نجد نصاً يتعلق مباشرة بهذه المسألة، وقد يكون '
                      'التشريع الذي ينظمها غير موجود لدينا. لم نكتب إجابة حتى لا نعتمد على نصوص لا تخصها. راجع الجهة '
                      'المختصة أو محامياً.')

# Words that mark a question as legal: rights and permission, sanctions and offences, courts and procedure, contracts
# and money, work, family, administration, property, consumer and intellectual property. They are mostly stopwords for
# search (they occur everywhere in the legislation), which is exactly why the intent is invisible to relevance scores.
# Matched as the start of a word without its clitics. A cue only decides whether a weak match is refused as off-topic
# or as not covered; it never selects evidence.
LEGAL_CUES = tuple(normalize(w) for w in '''
يجوز جائز يحق بيحق حق حقوق حقي مسموح ممنوع يمنع شرعي قانون قانوني مخالف الزام ملزم بزبط اجباري
عقوب يعاقب بتعاقب بعاقب غرامه حبس سجن مسجون جريم جنايه جنحه شرطه مخفر نيابه مدعي اشتكي يشتكي شكوى شكوي بلاغ
سرق نصب احتيال تزوير زور رشوه رشوة اعتدا ايذاء قتل ذبح اذبح هدد تهديد تحرش ابتزاز مخدرات سلاح سكين ضرب مسووليه مسؤوليه
محكمه قاضي دعوى دعوي قضيه حكم استئناف تمييز محامي كاتب وكاله تنفيذ حجز توقيف قبض
عقد عقود اتفاق كمبياله شيك دين ديون دفع يدفع بدفع استاجر اهليه بالغ قاصر قرض كفيل كفاله عربون ايجار اجار مستاجر مؤجر موجر بيع بعت اشتري اشتريت بايع تاجر
ضمان تعويض ضرر خساره ورث ميراث وصيه هديه هبه
شغل اشتغل بشتغل عامل عمال موظف وظيف راتب معاش اجر اجره اجاز فصل فنش طرد استقال دوام مدير مديري تامين
طلاق طلق زواج تجوز نفقه حضان
جنسيه اقامه جواز رخصه ترخيص ضريب جمارك رسوم دائره وزاره بلديه حكومه دستور مواطن انتخاب حزب تعليم مدرس طالب جامع
ملك عقار ارض شقه جار بناء
مستهلك عيب خلل براءه اختراع علامه ماركه نشر شركه شريك مساهم بيانات خصوصيه
تجار تسجيل سجل اسجل منشاه وكيل وكاله تحمل يتحمل بتحمل استعار اعار'''.split())


def legal_cue(text: str) -> bool:
    """Whether the question uses a word that marks a legal question (see LEGAL_CUES)."""
    for t in normalize(text).split():
        for f in (t, *_alternatives(t)):
            if any(f.startswith(c) for c in LEGAL_CUES if len(c) >= 3) or f in LEGAL_CUES:
                return True
    return False


_BOILERPLATE = re.compile(r'(يسمي هذا (القانون|النظام)|تسمي هذه التعليمات|يكون للكلمات والعبارات التاليه|'
                          r'يكون للكلمات والعبارات الوارده|مكلفون بتنفيذ احكام|يعمل به من تاريخ نشره)')
_CLITICS = ('وبال', 'وال', 'فال', 'بال', 'كال', 'ولل', 'لل', 'ال')
_ONE = 'وفبلك'
_ENDINGS = ('تني', 'وني', 'تها', 'تهم', 'تنا', 'تكم', 'ولي', 'لهم', 'لها', 'ها', 'هم', 'نا', 'كم', 'ني', 'لي', 'وا', 'ك', 'ي', 'ت')


@lru_cache(maxsize=200_000)
def forms(tok: str) -> tuple[str, ...]:
    """Forms of an article word: itself and without an attached definite article («والعامل» -> «عامل»). A single-letter
    prefix («ب», «ل», «و», «ف», «ك») is ambiguous («براءة» is not «ب» + «راءة»); it is handled at match time."""
    for c in _CLITICS:
        if tok.startswith(c) and len(tok) - len(c) >= 2:
            return (tok, tok[len(c):])
    return (tok,)


def _endings(b: str) -> list[str]:
    for e in _ENDINGS:
        if b.endswith(e) and len(b) - len(e) >= 3:
            r = b[: -len(e)]
            return ([r[:-1] + 'ه'] if r.endswith('ت') else []) + [r]  # «قطتي» -> «قطه», «اجازتي» -> «اجازه»
    return []


def _alternatives(tok: str) -> list[str]:
    """Every form a question word may take in the legislation (used to recognise overlaps)."""
    out = [tok]
    for c in _CLITICS:
        if tok.startswith(c) and len(tok) - len(c) >= 2:
            out.append(tok[len(c):])
            break
    if tok[:1] in _ONE and len(tok) >= 4:
        out.append(tok[1:])
        if tok[:1] == 'ب' and tok[1:2] in 'يتنا' and len(tok) >= 5:
            out.append(tok[2:])
    for b in list(out):
        out += _endings(b)
    return [a for a in dict.fromkeys(out) if len(a) >= 3]


def _choose(lex, tok: str) -> str:
    """The form of a question word to look for: without a definite article; without a single-letter prefix only when the
    bare word is clearly the more common one in the legislation («بنفذ» -> «نفذ», but «براءة» stays); the word itself if
    the legislation uses it, otherwise without a pronoun or verb ending («مسجلتني» -> «مسجل», «اخترعت» -> «اخترع»)."""
    def attested(w):
        if len(w) >= 3 and lex.articles((w,)):
            return w, len(lex.articles((w,)))
        for r in _endings(w):
            if lex.articles((r,)):
                return r, len(lex.articles((r,)))
        return w, 0

    for c in _CLITICS:
        if tok.startswith(c) and len(tok) - len(c) >= 2:
            return attested(tok[len(c):])[0]
    form, df = attested(tok)
    if tok[:1] in _ONE and len(tok) >= 4:
        bares = ([tok[2:]] if tok[:1] == 'ب' and tok[1:2] in 'يتنا' and len(tok) >= 5 else []) + [tok[1:]]
        for bare in bares:
            if len(bare) < 3:
                continue
            bform, bdf = attested(bare)
            if bdf and (bdf >= 3 * max(1, df) or not df):
                return bform
    return form if len(form) >= 3 else tok


def _matches(form: str, alt: str) -> bool:
    if form == alt:
        return True
    if not form.startswith(alt):
        return False
    return len(alt) >= 4 or len(form) - len(alt) <= 1


class Lexicon:
    """Normalized words of the live articles: for each form, the articles containing it (read-only, in memory)."""

    def __init__(self, con):
        self.docs: dict[int, list[str]] = {}
        index: dict[str, set] = {}
        self.leg: dict[int, int] = {}
        for aid, text, leg in con.execute("SELECT id, text, legislation_id FROM articles WHERE superseded_at IS NULL "
                                          "AND verification_status != 'rejected'"):
            toks = normalize(text or '').split()
            self.docs[aid] = toks
            self.leg[aid] = leg
            for t in set(toks):
                for f in forms(t):
                    index.setdefault(f, set()).add(aid)
        self.n = max(1, len(self.docs))
        # Title words of each legislation (without the words every title has): an article is read in the context of its
        # law, so «الضمان الاجتماعي» in a question matches an article of that law even where the article says «هذا القانون».
        self.titles: dict[int, list[str]] = {}
        for lid, title in con.execute('SELECT id, official_title FROM legislation'):
            words = [w for w in normalize(title or '').split() if not w.isdigit() and w not in _TITLE_NOISE and len(w) >= 3]
            self.titles[lid] = [f for w in words for f in forms(w)]
        self.vocab = sorted(index)
        self.index = index
        self._df: dict = {}

    def articles(self, alts: tuple[str, ...]) -> set:
        key = alts
        if key not in self._df:
            out = set()
            for a in alts:
                for p in ('', *_ONE):
                    i = bisect.bisect_left(self.vocab, p + a)
                    while i < len(self.vocab) and self.vocab[i].startswith(p + a):
                        if _matches(self.vocab[i][len(p):], a):
                            out |= self.index[self.vocab[i]]
                        i += 1
            self._df[key] = out
        return self._df[key]

    def positions(self, aid: int, alts: tuple[str, ...]) -> list[int]:
        return [i for i, t in enumerate(self.docs.get(aid, ()))
                if any(_matches(f, a) or (f[:1] in _ONE and _matches(f[1:], a)) for f in forms(t) for a in alts)]


_TITLE_NOISE = {'قانون', 'القانون', 'نظام', 'النظام', 'تعليمات', 'التعليمات', 'وتعديلاته', 'تعديلاته', 'معدل', 'المعدل',
                'المعدله', 'لقانون', 'لسنه', 'رقم', 'المؤقت', 'وملحقاته', 'التطبيقيه', 'التنظيميه', 'لنظام', 'لتعليمات', 'الاردني', 'الاردنيه', 'الاردن',
                'حمايه', 'مكافحه', 'تنظيم', 'تشكيل'}


def _title_match(w: str, a: str) -> bool:
    """A title word and a question word: the same word, or singular and plural («الجمعيات» / «جمعية», «براءات» / «براءة»)."""
    if _matches(w, a):
        return True
    root = w[:-2] if w.endswith('ات') and len(w) >= 6 else w[:-1] if w.endswith('ه') and len(w) >= 5 else w
    if len(root) >= 4 and a.startswith(root) and len(a) - len(root) <= 2:
        return True
    # Broken plurals keep the singular's letters at the start («الأسماء» / «اسم», «الحقوق» / «حق» are too short to risk).
    return len(a) >= 3 and w.startswith(a) and len(w) - len(a) <= 2 and not a.isdigit()


def title_laws(lex, alts: tuple) -> set:
    return {lid for lid, words in lex.titles.items() if any(_title_match(w, a) for w in words for a in alts)}


_lexicons: dict = {}


def _db_key(con):
    """The database a connection reads: its file and modification time (the API opens a connection per request; the
    lexicon is built once per database file, and again only if the file changes). In-memory databases: the connection."""
    try:
        path = next((r[2] for r in con.execute('PRAGMA database_list') if r[1] == 'main'), '')
    except Exception:  # noqa: BLE001
        path = ''
    if not path:
        return ('conn', id(con))
    import os
    try:
        st = os.stat(path)
        return (path, st.st_mtime_ns, st.st_size)
    except OSError:
        return (path,)


def lexicon(con) -> Lexicon:
    key = _db_key(con)
    if key not in _lexicons:
        _lexicons.clear()
        _lexicons[key] = Lexicon(con)
    return _lexicons[key]


def _content_words(text: str) -> list[str]:
    stop = _stop()
    def stopped(t):
        return t in stop or (t[:1] in 'وف' and t[1:] in stop) or any(a in stop for a in _alternatives(t)[1:3])
    return [t for t in normalize(text).split() if not t.isdigit() and len(t) >= 2 and not stopped(t)]


def profile(con, text: str) -> dict:
    """The question's concepts (with alternatives and weights), phrase concepts, and the share of foreign words."""
    lex = lexicon(con)
    concepts = []
    for tok in _content_words(text):
        cands = _alternatives(tok)
        if not cands:
            continue
        chosen = _choose(lex, tok)
        alts = [chosen]
        # The bare word of a word with a pronoun or verb ending also counts where the legislation uses it
        # («طلبت» -> «طلب», «اذني» -> «اذن», «اجازتي» -> «اجازه»): the ending is the user's, not the law's.
        for r in _endings(chosen):
            if r not in alts and lex.articles((r,)):
                alts.append(r)
                break
        # A present-tense verb also matches its bare stem where the legislation uses it («يدفع» -> «دفع», «تندفع» -> «دفع»).
        for pre in ('تن', 'ين', 'ي', 'ت', 'ن'):
            if chosen.startswith(pre) and len(chosen) - len(pre) >= 3 and lex.articles((chosen[len(pre):],)):
                alts.append(chosen[len(pre):])
                break
        alts += [normalize(x) for a in cands for x in EXPANSIONS.get(a, [])]
        concepts.append({'word': tok, 'alts': tuple(dict.fromkeys(alts)), 'formal': False})
    formal = restate(text)
    if formal != text:  # formal wording of dialect phrases adds vocabulary the user's words lack
        have = {a for c in concepts for a in c['alts']} | {a for t in _content_words(text) for a in _alternatives(t)}
        for tok in _content_words(formal):
            cands = _alternatives(tok)
            alts = (_choose(lex, tok),) if cands else ()
            if alts and not set(cands) & have:
                concepts.append({'word': tok, 'alts': alts, 'formal': True})
                have |= set(alts)
    for c in concepts:
        c['laws'] = title_laws(lex, c['alts'])
        docs = lex.articles(c['alts'])
        df = len(docs)
        c['docs'], c['df'], c['absent'] = docs, df, df == 0
        c['generic'] = df > GENERIC_SHARE * lex.n
        w = math.log(1 + lex.n / (1 + df)) if df else 0.0
        c['weight'] = w * (GENERIC_FACTOR if c['generic'] else 1.0) * (FORMAL_FACTOR if c['formal'] else 1.0)
    phrases = []
    own = [c for c in concepts if not c['formal']]
    for a, b in zip(own, own[1:]):
        if a['absent'] or b['absent'] or (a['generic'] and b['generic']):
            continue
        both = a['docs'] & b['docs']
        if len(both) < 2:
            continue
        adjacent = {d for d in both if _adjacent(lex, d, a['alts'], b['alts'])}
        if len(adjacent) >= 2 and len(adjacent) <= 0.5 * min(a['df'], b['df']):
            phrases.append({'word': f"{a['word']} {b['word']}", 'pair': (a['alts'], b['alts']), 'docs': adjacent,
                            'df': len(adjacent), 'weight': math.log(1 + lex.n / (1 + len(adjacent)))})
    content = [c for c in own if not c['generic']]
    foreign = sum(c['absent'] for c in content) / len(content) if content else 1.0
    legal = sum(c['df'] >= LEGAL_DF or c['generic'] for c in own) / len(own) if own else 0.0
    return {'concepts': concepts, 'phrases': phrases, 'foreign_share': foreign, 'legal_share': legal,
            'definition': is_definition_question(text),
            'n_content': len(content)}


def _adjacent(lex: Lexicon, aid: int, a: tuple, b: tuple) -> bool:
    pa = lex.positions(aid, a)
    if not pa:
        return False
    pb = set(lex.positions(aid, b))
    return any(p + 1 in pb or p + 2 in pb for p in pa)


def named_laws(con, text: str) -> list[int]:
    """Legislation the question names informally («مسجلني بالضمان الاجتماعي», «حسب الدستور», «إعسار», «كمستهلك»): most of
    the distinctive words of its title occur in the question («اسم» alone does not name «قانون الأسماء التجارية»), and not
    only generic ones."""
    lex = lexicon(con)
    prof = profile(con, text)
    own = [c for c in prof['concepts'] if not c['formal'] and not c['absent']]
    out = []
    for lid, words in lex.titles.items():
        distinct = list(dict.fromkeys(w for w in words if not any(w == f for t in _TITLE_NOISE for f in forms(t))))
        bare = [w for w in distinct if not any(w != x and w.endswith(x) for x in distinct)] or distinct
        if not bare:
            continue
        hit = [c for c in own if any(_title_match(w, a) for w in bare for a in c['alts'])]
        covered = {w for w in bare if any(_title_match(w, a) for c in hit for a in c['alts'])}
        # Most of the title's distinctive words, at least one of them not a generic word («العمل» alone names nothing).
        if covered and 2 * len(covered) > len(bare) and (len(covered) >= 2 or any(not c['generic'] for c in hit)):
            out.append(lid)
    return out


ABSENT_FACTOR = 0.5       # an absent word counts this share of the mean weight of the present ones


def score(con, hit: dict, prof: dict) -> float:
    lex = lexicon(con)
    present = [c for c in prof['concepts'] if not c['absent']]
    # Words the legislation never uses are not held against an article, but a match on two words of a six-word question
    # is weaker evidence than a match on two words of a two-word question: absent words keep part of the denominator.
    absent = [c for c in prof['concepts'] if c['absent'] and not c['formal']]
    mean_w = sum(c['weight'] for c in present) / len(present) if present else 0.0
    total = (sum(c['weight'] for c in present) + sum(p['weight'] for p in prof['phrases'])
             + ABSENT_FACTOR * mean_w * len(absent))
    if not total:
        return 0.0
    aid = hit['id']
    leg = lex.leg.get(aid)
    got = sum(c['weight'] for c in present if aid in c['docs'] or leg in c['laws'])
    got += sum(p['weight'] for p in prof['phrases'] if aid in p['docs'])
    s = got / total
    if not prof['definition'] and _BOILERPLATE.search(normalize(hit['article']['text'][:400])):
        s *= BOILERPLATE_FACTOR
    return round(s, 4)


def select(con, text: str, hits: list[dict], *, extra: list[dict] | None = None, protected: set | None = None,
           anchored: bool = False, explicit_law: bool = False, derived: list[str] | None = None) -> dict:
    """Score and filter the candidates.

    text     the question (with the conversation's earlier messages for a follow-up)
    hits     the pipeline's candidates, in retrieval order
    extra    candidates of an unconfined search, when the pipeline's search was confined to a guessed area
    derived  legal vocabulary the pipeline derived from the question (area terms, issue and sub-question queries,
             legal-term expansion): a candidate is judged on the user's words and on this vocabulary

    Returns the kept hits (protected first, then by score), the scores and a verdict: 'answerable', 'off_topic' or
    'not_covered' (the last two only when nothing anchors the question to law)."""
    protected = protected or set()
    prof = profile(con, text)
    dprof = profile(con, ' '.join(t for t in (derived or []) if t)) if any(derived or []) else None
    primary = list({h['id']: h for h in hits}.values())
    ids = {h['id'] for h in primary}
    extras = [h for h in {h['id']: h for h in (extra or [])}.values() if h['id'] not in ids]
    q = {h['id']: score(con, h, prof) for h in primary + extras}
    d = {h['id']: score(con, h, dprof) for h in primary} if dprof else {}
    s = {h['id']: round((q[h['id']] + d[h['id']]) / 2, 4) if dprof else q[h['id']] for h in primary}
    free = [h for h in primary if h['id'] not in protected]
    best_s = max((s[h['id']] for h in free), default=0.0)
    best_q_primary = max((q[h['id']] for h in free), default=0.0)
    floor = max(KEEP_MIN, KEEP_RATIO * best_s)
    confident = {h['id'] for h in primary[:3] if ((h.get('signals') or {}).get('coverage') or 0) >= CONFIDENT_COVERAGE}
    kept_primary = [h for h in free if s[h['id']] >= floor or h['id'] in confident]
    # A confined search can miss the law the question is about (a phrase-based area guess was wrong): an unconfined
    # candidate is kept when the user's own words fit it clearly better than anything the confined search found.
    content_ids = [c for c in prof['concepts'] if not c['formal'] and not c['generic'] and not c['absent']]
    def n_matched(h):
        return sum(h['id'] in c['docs'] for c in content_ids)
    # An unconfined candidate is admitted only when it covers a distinctive word of the question that none of the
    # confined candidates covers (the observable sign that the area guess missed part of the question), and fits the
    # question's words at least as well as the best confined candidate.
    covered = {i for i, c in enumerate(content_ids) for h in kept_primary if h['id'] in c['docs']}
    def adds(h):
        return any(h['id'] in c['docs'] for i, c in enumerate(content_ids) if i not in covered)
    # The guessed area fits badly: its best article matches neither the user's words nor the legal vocabulary derived
    # from them (the area recognised «خبطني» as an assault; the assault articles say «ضرب», not «خبط»).
    poor_fit = max((s[h['id']] for h in primary), default=0.0) < AREA_FIT
    kept_extra = [h for h in extras if poor_fit and q[h['id']] >= max(KEEP_MIN, best_q_primary) and n_matched(h) >= 2
                  and adds(h)]
    for h in kept_extra:
        s[h['id']] = q[h['id']]
    order = {h['id']: i for i, h in enumerate(primary + extras)}
    rest = sorted(kept_primary + kept_extra, key=lambda h: (-s[h['id']], order[h['id']]))
    kept = [h for h in primary if h['id'] in protected] + rest
    content = [c for c in prof['concepts'] if not c['formal'] and not c['generic'] and not c['absent']]
    n_content = max(1, prof['n_content'])
    pool = primary + extras
    best_q = max((q[h['id']] for h in pool if h['id'] not in protected), default=0.0)
    best_share = max((sum(h['id'] in c['docs'] for c in content) / n_content for h in pool), default=0.0)
    # Nothing ties the question to law (no area, issue, domain, named law, article number or conversation):
    #  - without any legal cue, it is answered only on a strong match, otherwise it is off-topic;
    #  - with a legal cue, it is refused only when nothing at all matched (not covered by the texts we hold).
    verdict = 'answerable'
    cue = legal_cue(text)
    if not (anchored or explicit_law) and not protected:
        if not cue and (best_q < STRONG_MATCH or best_share < STRONG_MATCH):
            verdict = 'off_topic'
        elif cue and best_q < NOTHING_MATCHED and best_share < NOTHING_SHARED and not confident:
            verdict = 'not_covered'
    return {'hits': kept, 'scores': s, 'best': best_q, 'best_share': round(best_share, 3), 'verdict': verdict, 'legal_cue': cue,
            'foreign_share': round(prof['foreign_share'], 3), 'legal_share': round(prof['legal_share'], 3), 'dropped': [h['id'] for h in primary if h not in kept],
            'extra_kept': [h['id'] for h in kept_extra],
            'concepts': [(c['word'], c['df']) for c in prof['concepts']], 'phrases': [p['word'] for p in prof['phrases']]}

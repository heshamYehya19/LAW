"""Legal matching: from a real-life situation to the legal questions it raises, and from each question to the evidence.

1. understand(question)   the facts stated (parties, amounts, dates, documents, the right claimed), deterministically.
2. domains(question)      every area of law the situation may touch, not only the first one recognised.
3. plan(facts, domains)   the legal sub-questions worth investigating, chosen from the facts (a tax question only
                          when a prize above the taxable threshold is mentioned, an invention question only when a
                          project or invention is, ...).
4. investigate(con, ...)  each sub-question is searched in the legislation that governs it; the result says, per
                          sub-question, whether evidence was found, whether the governing text is not in the database,
                          or whether the answer depends on a document only the user has (a contract, competition terms,
                          a university's own rules).
5. findings(answer, ...)  every conclusion classified by what supports it.

Nothing here writes legal content of its own: sub-questions, follow-up questions and notices describe what was searched
and what is missing. Legal statements come only from the model's claims, which pass the citation checks of
intelligence.sanitize_answer against the exact article they cite.
"""
from __future__ import annotations

import re

from .arabic import normalize
from .dialect import restate
from .situations import AREAS, CRIMES, law_ids

def _forms(question: str) -> str:
    # Normalized forms for matching, plus the raw text for signs normalization drops (a percentage sign).
    return ' '.join([normalize(question), normalize(restate(question)), re.sub(r'[^%٪]', ' ', question)])


# ---- 1. facts -------------------------------------------------------------------------------------------------------

_PARTIES = [
    ('university', 'الجامعة', r'(جامع|كليه|الدكتور|دكتور الماده|عماده)'),
    ('student', 'طالب', r'((?<!\S)(?:طالب|طالبه|طلاب)(?!\S)|مشروع تخرج|مشروع التخرج|دراستي|بدرس)'),
    ('employer', 'صاحب العمل', r'(صاحب العمل|الشركه|المدير|مديري|المعلم تبعي|الشغل|شغلي|المصنع|المؤسسه)'),
    ('employee', 'عامل أو موظف', r'(موظف|موظفه|عامل|عامله|بشتغل|اشتغلت|اشتغل)'),
    ('landlord', 'المؤجر', r'(المؤجر|الموجر|صاحب البيت|صاحب الشقه|صاحب العماره|المالك|صاحب الدار)'),
    ('tenant', 'المستأجر', r'(المستاجر|مستاجر|ساكن)'),
    ('organizer', 'الجهة المنظمة', r'(منظم|الجهه المنظمه|الراعي|راعي|شركه راعيه|سبونسر|رعايه)'),
    ('sponsor', 'جهة مانحة أو راعية', r'(منحه|بعثه|ابتعاث|الجهه المانحه|راعي|رعايه|ممول|تمويل)'),
    ('seller', 'البائع أو التاجر', r'(البائع|التاجر|المحل|الوكيل|الشركه البايعه)'),
    ('state', 'جهة حكومية', r'(الحكومه|وزاره|دايره|ضريبه الدخل|الضريبه)'),
]
_DOCUMENTS = [
    ('contract', 'عقد أو اتفاقية', r'(عقد|اتفاقيه|اتفاق|وقعت|موقع|ورقه|تعهد|كمبياله)'),
    ('competition_terms', 'شروط المسابقة', r'(شروط المسابقه|شروط|تعليمات المسابقه|اعلان المسابقه)'),
    ('policy', 'أنظمة أو تعليمات الجهة', r'(نظام الجامعه|تعليمات الجامعه|سياسه|لايحه|انظمه)'),
    ('receipt', 'إيصال أو فاتورة', r'(فاتوره|ايصال|وصل|كفاله)'),
    ('cheque', 'شيك', r'(شيك|(?<!\S)شك(?!\S))'),
]
_CLAIMS = [
    ('share', 'المطالبة بنسبة أو حصة', r'(%|٪|بالميه|بالميه|نسبه|حصه|حصته|نص الجايزه|نص المبلغ|اكثر من الباقي|بتنقسم|نتقاسم|جزء من|نص|ربع|تاخذ من|ياخذ من|تقتطع|يقتطع|خصم)'),
    ('ownership', 'ملكية شيء', r'(ملك|ملكيه|حقوق|براءه|مين صاحب|لمين)'),
    ('payment', 'المطالبة بمبلغ', r'(ارجع المبلغ|ارجع المنحه|المترتب علي|يدفع|يدفعلي|ادفع|يرجع|يرجعلي|ترجع|تعويض|مستحقات|مصاري|فلوس)'),
    ('termination', 'إنهاء علاقة', r'(فصل|فصلني|يطلعني|اخلاء|فسخ|انهاء|استقال)'),
]
_AMOUNT = re.compile(r'(\d[\d,٬.]*)\s*(الف|آلاف|الاف|ألف)?\s*(دينار|دنانير|ليره|ليرة|jd|JD)?')
_DIGITS = str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789')
_DURATION = re.compile(r'(\d+|سنه|سنتين|شهر|شهرين|اسبوع|يوم|يومين|تلات|ثلاث|اربع|خمس|ست)\s*(سنوات|سنين|سنه|سنتين|شهور|اشهر|شهر|شهرين|ايام|يوم|اسابيع|اسبوع)')
_WORD_NUM = {'الف': 1000, 'الفين': 2000, 'الفي': 2000, 'مية': 100, 'ميه': 100, 'ميتين': 200, 'خمسميه': 500, 'خمسمية': 500}


def _amounts(text: str) -> list[float]:
    out = []
    t = text.translate(_DIGITS)
    for m in re.finditer(r'(\d[\d,٬.]*)\s*(الف|آلاف|الاف|ألف)?', t):
        raw = m.group(1).replace(',', '').replace('٬', '').rstrip('.')
        try:
            v = float(raw)
        except ValueError:
            continue
        if m.group(2):
            v *= 1000
        tail = t[m.end():m.end() + 12]
        if re.search(r'(دينار|دنانير|ليره|ليرة|jd)', tail, re.I) or m.group(2):
            out.append(v)
    n = normalize(text)
    for w, v in _WORD_NUM.items():
        if re.search(rf'(?<!\S){w}(?!\S)\s*(دينار|ليره)', n):
            out.append(float(v))
    return out


def understand(question: str) -> dict:
    """The facts the user stated, by pattern only (no model call): who is involved, the amounts, the durations, the
    documents mentioned, and what is being claimed. Missing facts are worked out per sub-question in plan()."""
    forms = _forms(question)
    pick = lambda table: [{'key': k, 'label': lab} for k, lab, p in table if re.search(p, forms)]
    return {
        'parties': pick(_PARTIES),
        'amounts': _amounts(question),
        'durations': [m.group(0) for m in _DURATION.finditer(normalize(question))],
        'documents': pick(_DOCUMENTS),
        'claims': pick(_CLAIMS),
    }


# ---- 2. domains -----------------------------------------------------------------------------------------------------

# Domains beyond the everyday areas of situations.AREAS, for situations that cross several laws. Each names the
# legislation that governs it when it is in the database (title fragments, as in AREAS) and, by name only, the texts
# that govern it but are not in the database. A university's own regulations differ from one university to another
# and are never assumed.
UNIVERSITY_TEXTS = ('قانون التعليم العالي والبحث العلمي', 'قانون الجامعات الأردنية',
                    'أنظمة الجامعة المعنية وتعليماتها (تختلف من جامعة لأخرى)')
DOMAINS = {
    'university': {
        'label': 'الجامعات وحقوق الطلبة', 'pattern': r'(جامع|كليه|عماده|(?<!\S)(?:طالب|طالبه|طلاب)(?!\S)|مشروع تخرج|مشروع التخرج|مبتعث)',
        'laws': (), 'missing': UNIVERSITY_TEXTS},
    'competition': {
        'label': 'المسابقات والجوائز', 'pattern': r'(مسابق|جايز|جوايز|ربحت|فزت|كسبت|المركز الاول|مركز اول|هاكاثون|تحدي)',
        'laws': ('القانون المدني',), 'missing': ()},
    'intellectual_property': {
        'label': 'الملكية الفكرية', 'pattern': r'(اختراع|براءه|ملكيه فكريه|فكرتي|تصميم|برنامج|تطبيق|ابتكار|مشروع|بحث|اطروحه|رساله|حقوق النشر|علامه تجاريه|علامتي|العلامه التجاريه|ماركه|رسم صناعي|نموذج صناعي)',
        'laws': ('قانون براءات الاختراع', 'قانون الرسوم الصناعية', 'قانون العلامات التجارية'),
        'missing': ('قانون حماية حق المؤلف والحقوق المجاورة',)},
    'tax': {
        'label': 'ضريبة الدخل', 'pattern': r'(ضريب|ضرايب|دايره الضريبه|اقتطاع)',
        'laws': ('قانون ضريبة الدخل',), 'missing': ()},
    'contract': {
        'label': 'العقود والالتزامات', 'pattern': r'(عقد|اتفاقيه|اتفقنا|وقعت|تعهد|شروط|التزام|ما التزم|اخل)',
        'laws': ('القانون المدني',), 'missing': ()},
    'scholarship': {
        'label': 'المنح والبعثات والالتزامات المالية', 'pattern': r'(منحه|بعثه|ابتعاث|مبتعث|كفاله دراسيه|سلفه دراسيه|قرض دراسي|ارجع المنحه|ارجاع المنحه)',
        'laws': ('القانون المدني',), 'missing': ('أنظمة المنح والبعثات لدى الجهة المانحة أو الجامعة',)},
}
AREA_DOMAIN_LABEL = {key: label for key, label, *_ in AREAS}


def domains(question: str) -> list[dict]:
    """Every domain the situation may touch: the everyday areas it matches (all of them, in AREAS order) and the
    cross-cutting domains above. Each says which governing texts we hold and which we do not."""
    forms = _forms(question)
    out = []
    for key, label, pattern, laws, terms in AREAS:
        if re.search(pattern, forms):
            out.append({'key': key, 'label': label, 'laws': laws, 'terms': terms, 'missing': () if laws else ('see_notice',),
                        'kind': 'area'})
    if out and out[0]['key'] == 'personal_status' and any(d['key'] in CRIMES for d in out):
        out = [d for d in out if d['key'] != 'personal_status'] + [d for d in out if d['key'] == 'personal_status']
    def add(key, kind):
        if key not in {d['key'] for d in out}:
            d = DOMAINS[key]
            out.append({'key': key, 'label': d['label'], 'laws': d['laws'], 'terms': '', 'missing': d['missing'], 'kind': kind})
    for key, d in DOMAINS.items():
        if re.search(d['pattern'], forms):
            add(key, 'domain')
    keys = {d['key'] for d in out}
    # Implied by the situation: a prize or a university claim may rest on an agreement, and a prize above the taxable
    # threshold raises the income-tax question even when the user does not ask about tax.
    claims = ({k for k, _, p in _CLAIMS if k != 'termination' and re.search(p, forms)} |
              {k for k, _, p in _DOCUMENTS if re.search(p, forms)})
    if (keys & {'competition', 'university'} and claims) or 'scholarship' in keys:
        add('contract', 'implied')
    if 'competition' in keys and any(a > 1000 for a in _amounts(question)):
        add('tax', 'implied')
    return out


# ---- 3. sub-questions -----------------------------------------------------------------------------------------------

# Sub-questions: (key, domain, the question in plain Arabic, applies(facts, forms) -> bool, search query in the wording of
# the governing text, expect: a pattern the governing article's normalized text must contain to count as found,
# basis: 'law' (answered by legislation) | 'document' (answered by a contract, terms or a policy only the user has),
# follow-up (question, why it matters) asked only when the stated facts do not settle it,
# settled: a pattern on the question that already answers the follow-up).
def _any(*keys):
    return lambda f, forms: any(k in {x['key'] for x in f['parties'] + f['documents'] + f['claims']} for k in keys)


def _prize_over_threshold(f, forms):
    if not re.search(r'(جايز|مسابق|يانصيب|سحب|ربحت|فزت|هاكاثون)', forms):
        return False
    return any(a > 1000 for a in f['amounts']) or bool(re.search(r'(ضريب|اقتطاع)', forms))


SUBQUESTIONS = [
    ('prize_owner', 'competition', 'لمن تُستحق الجائزة الموعود بها عن عمل معين بحسب القانون المدني؟',
     lambda f, forms: _any('share', 'ownership', 'university', 'organizer', 'employer', 'sponsor')(f, forms),
     'من وجه للجمهور وعدا بجائزة يعطيها عن عمل معين التزم باعطاء الجائزة لمن قام بهذا العمل', r'(وعدا بجايزه|الوعد بالجايزه|الجعل)', 'law',
     ('هل الجائزة مُنحت لك شخصياً أم لفريق أو للجامعة؟', 'من تُمنح له الجائزة بحسب شروطها هو صاحب الحق فيها.'),
     r'(لي شخصيا|باسمي|الي لحالي|للفريق|لفريق)'),
    ('organizer', 'competition', 'من نظّم المسابقة وما شروطها المكتوبة؟',
     lambda f, forms: _any('share', 'ownership', 'university', 'organizer', 'employer', 'sponsor')(f, forms), None, None, 'document',
     ('هل نظّمت الجامعة المسابقة أم جهة خارجية؟ وهل لها شروط مكتوبة؟', 'شروط المسابقة هي التي تحدد توزيع الجائزة، ولا يوجد نص عام يغني عنها.'),
     r'(منظمه الجامعه|نظمتها الجامعه|جهه خارجيه|شركه خارجيه|الشروط بتقول|حسب الشروط)'),
    ('university_share', 'university', 'هل يوجد نص يعطي الجامعة حقاً في نسبة من جائزة الطالب أو عوائده؟',
     lambda f, forms: bool(re.search(r'جامع', forms)) and _any('share')(f, forms), None, None, 'document',
     ('هل وقّعت مع الجامعة أي تعهد أو اتفاقية عن توزيع الجوائز أو العوائد؟', 'إن وُجد اتفاق مكتوب فهو الذي يحكم، وإن لم يوجد فلا نعرف نصاً عاماً يمنح الجامعة نسبة.'),
     r'(ما وقعت|ما في اتفاقيه|ما في عقد|وقعت تعهد|وقعت اتفاقيه)'),
    ('team_split', 'competition', 'كيف تُقسم جائزة ربحها فريق إذا لم يُتفق على التوزيع؟',
     lambda f, forms: bool(re.search(r'(فريق|كفريق|زملايي|زميلي|شركايي|بتنقسم|نتقاسم|نقسم)', forms)),
     'اذا تملك اثنان او اكثر شيئا دون ان تفرز حصة كل منهم فهم شركاء على الشيوع وتحسب حصص كل منهم متساوية', r'الشيوع', 'law',
     ('هل اتفق أعضاء الفريق أو نصّت شروط المسابقة على طريقة توزيع الجائزة؟', 'الاتفاق المكتوب أو شروط المسابقة قد تحدد نسباً مختلفة عن القاعدة العامة.'),
     r'(اتفقنا|في اتفاق|حسب الشروط|الشروط بتقول)'),
    ('agreement', 'contract', 'هل يلزم اتفاقٌ موقّع أطرافه بما ورد فيه؟', lambda f, forms: True,
     'يجب تنفيذ العقد طبقا لما اشتمل عليه وبطريقة تتفق مع ما يوجبه حسن النية', r'تنفيذ العقد', 'law', None, None),
    ('invention_owner', 'intellectual_property', 'لمن تؤول ملكية الاختراع أو المشروع إذا استُخدمت فيه موارد جهة أخرى؟',
     lambda f, forms: bool(re.search(r'(اختراع|براءه|مشروع|ابتكار|برنامج|تطبيق)', forms)),
     'الحق في البراءة لصاحب العمل اذا استخدم العامل خبرات صاحب العمل او ادواته او مواده', r'(البراءه|الاختراع)', 'law',
     ('هل استُخدمت في الوصول إلى الاختراع موارد جهة أخرى (تمويل أو أدوات أو معلومات جامعة أو صاحب عمل)؟ وهل يوجد اتفاق خطي على ملكيته؟',
      'قانون براءات الاختراع يحدد صاحب الحق بحسب استخدام موارد صاحب العمل ووجود اتفاق خطي، ونصه عن العامل وصاحب العمل لا عن الطالب والجامعة.'),
     r'(عل[يى] حسابي|من جيبي|ما استخدمت|موله الجامعه|ممول من الجامعه|مختبرات الجامعه|ادوات الشركه|معلومات الشركه|ادوات صاحب العمل)'),
    ('trademark', 'intellectual_property', 'ما حق مالك العلامة التجارية المسجلة تجاه من يستعمل علامة مشابهة؟',
     lambda f, forms: bool(re.search(r'(علامه تجاريه|علامتي|العلامه التجاريه|ماركه)', forms)),
     'يقتصر الحق في استعمال العلامة التجارية المسجلة على مالكها وله الحق في منع الغير', r'العلامه التجاريه', 'law', None, None),
    ('industrial_design', 'intellectual_property', 'ما حماية الرسم أو النموذج الصناعي المسجل من النسخ؟',
     lambda f, forms: bool(re.search(r'(رسم صناعي|نموذج صناعي|تصميم)', forms)),
     'يكتسب مالك الرسم الصناعي او النموذج الصناعي بعد تسجيله الحق في حمايته', r'الرسم الصناعي', 'law',
     ('هل سجّلت التصميم رسماً أو نموذجاً صناعياً؟', 'الحماية في قانون الرسوم الصناعية تُكتسب بعد التسجيل.'), r'(سجلته|مسجل|سجلت)'),
    ('copyright', 'intellectual_property', 'هل تحمي حقوق المؤلف المشروع أو البرنامج؟',
     lambda f, forms: bool(re.search(r'(برنامج|تطبيق|بحث|كتاب|اطروحه|رساله|حقوق النشر|مؤلف)', forms)), None, None, 'law', None, None),
    ('university_rules', 'university', 'ما الذي تقرره أنظمة الجامعة وتعليماتها في هذه المسألة؟',
     lambda f, forms: not re.search(r'(مسابق|جايز|اختراع|براءه|مشروع|تطبيق|برنامج|بحث|منحه|بعثه|مبتعث)', forms), None, None, 'law', None, None),
    ('prize_tax', 'tax', 'هل تخضع الجائزة لضريبة الدخل؟', _prize_over_threshold,
     'الدخل من ارباح الجوائز واليانصيب اذا زاد مقدار او قيمة كل منها على الف دينار', r'(جوايز|اليانصيب)', 'law', None, None),
    ('income_taxable', 'tax', 'هل يخضع هذا الدخل لضريبة الدخل في الأردن؟',
     # Income tax only: sales tax and customs are other laws (customs is held and found by the general search).
     lambda f, forms: not re.search(r'(جايز|مسابق|يانصيب|سحب|مبيعات|جمرك|جمارك|رسوم)', forms),
     'يخضع للضريبة أي دخل يتأتى في المملكة لأي شخص أو يجنيه منها بغض النظر عن مكان الوفاء', r'يخضع للضريبه', 'law', None, None),
    ('scholarship_terms', 'scholarship', 'ما الذي تعهّدت به مقابل المنحة وهل يلزمك إرجاعها؟', lambda f, forms: True,
     'يجب تنفيذ العقد طبقا لما اشتمل عليه وبطريقة تتفق مع ما يوجبه حسن النية', r'تنفيذ العقد', 'law',
     ('هل وقّعت تعهداً أو عقد منحة؟ وماذا ينص عن الإرجاع أو الخدمة بعد التخرج؟', 'الالتزام بإرجاع المنحة يأتي من العقد الموقّع وأنظمة الجهة المانحة.'),
     r'(وقعت تعهد|وقعت عقد|ما وقعت)'),
]
SUB_BY_KEY = {s[0]: s for s in SUBQUESTIONS}


def plan(question: str, facts: dict, found_domains: list[dict]) -> list[dict]:
    """The sub-questions to investigate: those of the domains found whose condition the facts meet."""
    forms = _forms(question)
    keys = {d['key'] for d in found_domains}
    out = []
    for key, domain, text, applies, query, expect, basis, follow, settled in SUBQUESTIONS:
        if domain in keys and applies(facts, forms):
            out.append({'key': key, 'domain': domain, 'question': text, 'query': query, 'expect': expect, 'basis': basis,
                        'follow_up': None if (not follow or (settled and re.search(settled, forms))) else
                        {'question': follow[0], 'why': follow[1]}})
    return out


# Sub-questions an everyday area already answers with its own tuned retrieval.
AREA_COVERS = {'prize_tax': {'prize_tax'}}


def needs_investigation(found_domains: list[dict], subs: list[dict], area_key: str | None = None) -> bool:
    """The multi-domain engine runs when a cross-cutting domain is involved (a university, a competition, an invention,
    a scholarship) and the situation raises more than one legal question, or one that a document decides. Everyday
    questions, and a single question an area already answers (a prize's tax), keep the retrieval they are tuned for."""
    cross = any(d['kind'] == 'domain' and d['key'] in ('university', 'competition', 'intellectual_property', 'scholarship', 'tax')
                for d in found_domains)
    covered = AREA_COVERS.get(area_key or '', set())
    return cross and bool(subs) and (len(subs) >= 2 or any(s['basis'] == 'document' or not s['query'] for s in subs)
                                     or not all(s['key'] in covered for s in subs))


# ---- 4. investigation -----------------------------------------------------------------------------------------------

def _scope(con, domain: dict) -> list[int]:
    return law_ids(con, {'laws': domain['laws']}) if domain['laws'] else []


def investigate(con, question: str, k: int = 20, retrieve=None, evidence_status=None) -> dict:
    """Search each sub-question in the legislation that governs it, then the user's own words across all of them.
    Returns the merged hits (each sub-question's best evidence first) and, per sub-question, what was found."""
    facts = understand(question)
    found = domains(question)
    subs = plan(question, facts, found)
    by_domain = {d['key']: d for d in found}
    cache: dict[tuple, list] = {}

    def search(q, scope, size):
        key = (q, tuple(scope), size)
        if key not in cache:
            cache[key] = retrieve(con, q, page=1, page_size=size, scope_ids=scope)['hits'] if scope else []
        return cache[key]

    lists, seen_any = [], set()
    for s in subs:
        d = by_domain[s['domain']]
        scope = _scope(con, d)
        s['laws_missing'] = [m for m in d['missing'] if m != 'see_notice']
        if s['basis'] == 'document':
            s['status'] = 'depends_on_document'
            s['sources'] = []
            continue
        if not s['query'] or not scope:
            s['status'] = 'not_indexed' if s['laws_missing'] else 'no_rule_found'
            s['sources'] = []
            continue
        hits = [h for h in search(s['query'], scope, 6) if not evidence_status or evidence_status(h)]
        good = [h for h in hits if s['expect'] and re.search(s['expect'], normalize(h['article']['text']))][:2]
        s['status'] = 'found' if good else ('not_indexed' if s['laws_missing'] else 'no_rule_found')
        s['sources'] = [h['id'] for h in good]
        if good:
            lists.append(good)
            seen_any.update(h['id'] for h in good)
    # The user's own words, across every law of the domains found (areas included), when some evidence was found: when
    # every governing text is missing, articles matched on the user's words alone would answer from the wrong law.
    if not lists and not any(d['kind'] == 'area' for d in found):
        return {'facts': facts, 'domains': found, 'subquestions': subs, 'hits': [], 'concepts': []}
    scope_all = sorted({i for d in found for i in _scope(con, d)})
    own_result = retrieve(con, question, page=1, page_size=k, scope_ids=scope_all) if scope_all else retrieve(con, question, page=1, page_size=k)
    own = [h for h in own_result['hits'] if not evidence_status or evidence_status(h)]
    merged, seen = [], set()
    for group in lists:  # each sub-question's evidence, in plan order
        for h in group:
            if h['id'] not in seen:
                seen.add(h['id'])
                merged.append(h)
    for h in own:
        if h['id'] not in seen and len(merged) < k:
            seen.add(h['id'])
            merged.append(h)
    return {'facts': facts, 'domains': found, 'subquestions': subs, 'hits': merged, 'concepts': own_result.get('concepts') or []}


def analysis_payload(inv: dict) -> dict:
    """What the user sees of the investigation: no search terms, no internals."""
    return {
        'facts': inv['facts'],
        'domains': [{'key': d['key'], 'label': d['label'],
                     'missing_laws': [m for m in d['missing'] if m != 'see_notice']} for d in inv['domains']],
        'subquestions': [{'key': s['key'], 'domain': s['domain'], 'question': s['question'], 'status': s['status'],
                          'sources': s['sources'], 'missing_laws': s['laws_missing']} for s in inv['subquestions']],
        'follow_ups': [s['follow_up'] for s in inv['subquestions'] if s['follow_up']],
    }


def model_note(inv: dict) -> str:
    """Tells the model what was investigated and what is not among the sources, so it neither assumes the content of a
    missing text nor a document only the user has."""
    lines = ['(تحليل الموقف: هذه المسائل الفرعية بُحث عنها في التشريعات المتوفرة:']
    for s in inv['subquestions']:
        state = {'found': 'وُجد نص', 'depends_on_document': 'تعتمد على وثيقة لدى المستخدم غير مرفقة',
                 'not_indexed': 'التشريع الذي يحكمها غير متاح', 'no_rule_found': 'لم يوجد نص'}[s['status']]
        lines.append(f"- {s['question']} ({state})")
    missing = sorted({m for s in inv['subquestions'] for m in s['laws_missing']})
    if missing:
        lines.append('غير متاح بين المصادر: ' + '، '.join(missing) + '.')
    if any(s['key'] == 'invention_owner' for s in inv['subquestions']) and any(p['key'] == 'student' or p['key'] == 'university'
                                                                              for p in inv['facts']['parties']):
        lines.append('نص براءات الاختراع المرفق عن العامل وصاحب العمل؛ لا تطبقه على طالب وجامعة إلا بشرط صريح أن الطالب يعمل لديها.')
    lines.append('اكتب ما تثبته المصادر المرفقة عن كل مسألة فرعية وُجد لها نص، ولا تمتنع عن الإجابة كلها لأن جزءاً من السؤال يعتمد '
                 'على وثيقة غير مرفقة. لا تفترض محتوى شروط مسابقة أو عقد أو أنظمة جهة غير مرفقة، ولا تقل إن لجهة حقاً لم يرد في نص مرفق.)')
    return '\n'.join(lines)


MISSING_TEXTS_NOTICE = ('موقفك تحكمه نصوص غير موجودة في قاعدة بياناتنا: {laws}. عدم وجودها لدينا لا يعني أنها غير موجودة، '
                        'ولن نجيب من قوانين أخرى لا تحكم هذه المسألة. راجع تلك النصوص أو محامياً.')


# ---- 5. findings ----------------------------------------------------------------------------------------------------

_CONDITIONAL = re.compile(r'(?<!\S)(اذا|ان كان|ما لم|بشرط|شريطه|في حال|الا اذا|يجوز)(?!\S)')
LAW_TYPES = ('law', 'constitution', 'amending_law')
REGULATION_TYPES = ('regulation', 'amending_regulation', 'instructions')


def findings(answer: dict, sources: list[dict], inv: dict | None) -> list[dict]:
    """Each conclusion with what supports it:
      confirmed_by_law        a claim whose cited article is in a law (official text, as published at the source)
      supported_by_regulation a claim whose cited article is in a regulation or instructions
      conditional             a claim that holds only under a condition the article states (facts decide it)
      depends_on_document     a sub-question only a contract, competition terms or a policy can settle
      not_indexed             a sub-question governed by a text not in our database (a rule may exist)
      not_established         a sub-question searched in the legislation that governs it, with no text found
    """
    of = {h['id']: h for h in sources}
    out = []
    for c in answer.get('claims') or []:
        cited = [of[a] for a in c.get('citations', []) if a in of]
        if not cited:
            continue
        types = {h['legislation'].get('type') for h in cited}
        status = ('conditional' if _CONDITIONAL.search(normalize(c['text'])) else
                  'confirmed_by_law' if types & set(LAW_TYPES) else
                  'supported_by_regulation' if types & set(REGULATION_TYPES) else 'confirmed_by_law')
        out.append({'status': status, 'text': c['text'], 'citations': c['citations'],
                    'sources': [{'id': h['id'], 'law': h['legislation']['title'], 'article': h['article'].get('number'),
                                 'type': h['legislation'].get('type'), 'url': (h.get('document') or {}).get('url'),
                                 'verification': h['article'].get('verification')} for h in cited]})
    for s in (inv or {}).get('subquestions', []):
        if s['status'] == 'found':
            continue
        out.append({'status': {'depends_on_document': 'depends_on_document', 'not_indexed': 'not_indexed'}.get(s['status'], 'not_established'),
                    'text': s['question'], 'citations': [], 'sources': [], 'missing_laws': s['laws_missing']})
    return out

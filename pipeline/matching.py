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
    ('client', 'زبون أو صاحب العمل المتفق معه', r'((?<!\S)(?:ل|ال|لل)?(?:زبون|عميل)(?!\S)|اتفقت مع شركه|طلب مني|طلبت مني)'),
    ('supervisor', 'المشرف أو الأستاذ', r'(مشرفي|المشرف|الدكتور|الاستاذ|دكتور)'),
    ('team', 'فريق أو شركاء', r'(فريق|كفريق|زملايي|زميلي|شريكي|شركايي|شركاء|مع صاحبي|مع صحابي|مع رفيقي|ربحنا|فزنا)'),
    ('spouse', 'الزوج أو الزوجة', r'(زوجي|زوجتي|جوزي|مرتي|طليقي|طليقتي)'),
    ('family', 'أحد الأقارب', r'(ابوي|امي|اخوي|اختي|ابن عمي|عمي|خالي|ستي|جدي|ولادي)'),
    ('creditor', 'دائن أو مدين', r'(الو مصاري عندي|اله مصاري عندي|الي مصاري عنده|دين علي|مديون|ديني|استلف|سلفته)'),
]
_DOCUMENTS = [
    ('contract', 'عقد أو اتفاقية', r'(عقد|اتفاقيه|اتفاق|وقعت|موقع|ورقه|تعهد|كمبياله)'),
    ('competition_terms', 'شروط المسابقة', r'(شروط المسابقه|شروط|تعليمات المسابقه|اعلان المسابقه)'),
    ('policy', 'أنظمة أو تعليمات الجهة', r'(نظام الجامعه|تعليمات الجامعه|سياسه|لايحه|انظمه)'),
    ('receipt', 'إيصال أو فاتورة', r'(فاتوره|ايصال|وصل|كفاله)'),
    ('cheque', 'شيك', r'(شيك|(?<!\S)شك(?!\S))'),
]
_CLAIMS = [
    ('share', 'المطالبة بنسبة أو حصة', r'(%|٪|بالميه|بالميه|نسبه|حصه|حصته|نص الجايزه|نص المبلغ|اكثر من الباقي|بتنقسم|نتقاسم|جزء من|نص|ربع|تاخذ من|ياخذ من|تقتطع|يقتطع|خصم(?!\S*\s+(?:\S+\s+)?(?:ال)?ضريب))'),
    # «حقوق» alone is any right («ما حقوقي»): only rights over a thing count as an ownership claim.
    ('ownership', 'ملكية شيء', r'(ملك|ملكيه|حقوق (?:الملكيه|النشر|التاليف|الاختراع)|براءه|مين صاحب|لمين)'),
    ('payment', 'المطالبة بمبلغ', r'(ما دفع(?!\S)|تدفعلي|تدفعولي|يدفعولي|ما تدفع|ما سلموني|ما استلمت|ما عطوني|ما دفعولي|رفض يدفع|يرجعولي|ترجعلي|ارجع المبلغ|ارجع المنحه|المترتب علي|يدفع|يدفعلي|ادفع|يرجع|يرجعلي|ترجع|تعويض|مستحقات|مصاري|فلوس)'),
    ('refund', 'استرداد مبلغ مدفوع', r'(يرجعولي|ترجعلي|يرجعلي|استرداد|ترجيع|رد الرسوم|رد الثمن)'),
    ('attribution', 'نسبة العمل إلى صاحبه', r'(باسمه|بدون ما يذكر|سرق فكرتي|نسب|حقوق النشر)'),
    ('termination', 'إنهاء علاقة', r'(فصل|فصلني|يطلعني|اخلاء|فسخ|انهاء|استقال)'),
]
_EVENTS = [
    ('won', 'فوز بمسابقة أو جائزة', r'(ربحت|ربحنا|فزت|فزنا|كسبت|المركز الاول)'),
    ('created', 'إنشاء عمل أو اختراع', r'(طورت|اخترعت|صممت|صنعت|ابتكرت|برمجت|عملت برنامج|عملت تطبيق|كتبت|توصلت)'),
    ('not_paid', 'عدم الدفع', r'(ما دفع|ما دفعولي|ما دفعلي|رفض يدفع|ما بدفع|ما سدد|ما سلموني|ما عطوني|ما عطاني|ما رجعولي)'),
    ('dismissed', 'إنهاء العمل', r'(فصلوني|فصلني|فنشوني|طردوني|استغنوا عني)'),
    ('withdrew', 'انسحاب', r'(انسحبت|سحبت المواد|سحبت|استقلت|بدي استقيل)'),
    ('copied', 'نسخ أو استعمال دون إذن', r'(نسخ|نسخت|طبع|سرق فكرتي|نشر.{0,10}باسمه|بنفس اسم|اسم قريب|بدون اذني)'),
    ('defect', 'عيب أو عطل', r'(خربت|خرب|معيوب|معيوبه|فيها عيب|عطلت|تعطلت)'),
    ('injured', 'إيذاء أو إصابة', r'(ضربني|خبطني|انصبت|تصاوبت|انكسر|تقرير طبي)'),
]
_DATE = re.compile(r'(\d{1,2}[/\-.]\d{1,2}[/\-.]\d{2,4}|(?:19|20)\d{2}|(?:من|قبل|بعد)\s+(?:\d+\s+)?(?:يوم|يومين|اسبوع|شهر|شهرين|سنه|سنتين|ايام|شهور|اشهر|سنين|سنوات))')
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
        'dates': [m.group(0) for m in _DATE.finditer(normalize(question).translate(_DIGITS))],
        'events': pick(_EVENTS),
        'documents': pick(_DOCUMENTS),
        'claims': pick(_CLAIMS),
    }


def merge_facts(earlier: dict, latest: dict) -> dict:
    """Facts of the conversation: everything stated earlier, with the latest message's amounts replacing older ones
    (a follow-up that changes the amount changes the situation). Facts from earlier messages are marked as such."""
    def union(a, b):
        keys = {x['key'] for x in b}
        return b + [dict(x, from_context=True) for x in a if x['key'] not in keys]
    out = {k: union(earlier.get(k, []), latest.get(k, [])) for k in ('parties', 'documents', 'claims', 'events')}
    out['amounts'] = latest['amounts'] or earlier['amounts']
    out['durations'] = latest['durations'] or earlier['durations']
    out['dates'] = latest.get('dates') or earlier.get('dates', [])
    out['from_context'] = True
    return out


_SPLIT = re.compile(r'(?<=[؟?])\s+|(?:\.|،)\s+(?=(?:وكمان|كمان|وكذلك|وهل|هل|وكم|كم|ومين|مين|وشو|شو|ووين|وين|وإذا|واذا|طيب)\s)')


def split_questions(question: str) -> list[str]:
    """The separate questions of one message («كم الضريبة؟ وهل الجامعة إلها نسبة؟»), when there is more than one."""
    parts = [p.strip(' .،') for p in _SPLIT.split(question.strip()) if p and len(p.strip(' .،')) > 6]
    asks = [p for p in parts if re.search(r'[؟?]|(?<!\S)(?:هل|كم|قديش|مين|شو|وين|متى|كيف|ليش|بحق|بيحق|بقدر|مسموح)', normalize(p) + p)]
    return asks if len(asks) >= 2 else []


# ---- 2. domains -----------------------------------------------------------------------------------------------------

# Domains beyond the everyday areas of situations.AREAS, for situations that cross several laws. Each names the
# legislation that governs it when it is in the database (title fragments, as in AREAS) and, by name only, the texts
# that govern it but are not in the database. A university's own regulations differ from one university to another
# and are never assumed.
UNIVERSITY_TEXTS = ('قانون التعليم العالي والبحث العلمي', 'قانون الجامعات الأردنية',
                    'أنظمة الجامعة المعنية وتعليماتها (تختلف من جامعة لأخرى)')
DOMAINS = {
    'university': {
        'label': 'الجامعات وحقوق الطلبة', 'pattern': r'(جامع|كليه|عماده|(?<!\S)(?:طالب|طالبه|طلاب)(?!\S)|مشروع تخرج|مشروع التخرج|مبتعث|سحبت المواد|الفصل الدراسي|العلامه النهاييه|رسوم الجامعه|الرسوم الجامعيه|مشرفي)',
        'laws': (), 'missing': UNIVERSITY_TEXTS},
    'competition': {
        'label': 'المسابقات والجوائز', 'pattern': r'(مسابق|جايز|جوايز|ربحت|ربحنا|فزت|فزنا|المركز الاول|مركز اول|هاكاثون|يانصيب|سحب على|بالسحب على|اسمي طلع|طلع اسمي)',
        'laws': ('القانون المدني',), 'missing': ()},
    'intellectual_property': {
        'label': 'الملكية الفكرية', 'pattern': r'(اختراع|براءه|ملكيه فكريه|فكرتي|برنامج|تطبيق|ابتكار|مشروع|بحث|اطروحه|رساله|حقوق النشر|علامه تجاريه|علامتي التجاريه|العلامه التجاريه|ماركه|رسم صناعي|نموذج صناعي|تصميم المنتج|'
                   r'(?:طورت|اخترعت|صنعت|ابتكرت|برمجت|عملت)\S*.{0,15}(?:اله|جهاز|برنامج|تطبيق|نظام|طريقه)|كتابي|طبع كتاب|ألفت|الفت|لحن|اغني\S*|قصيد\S*|رواي\S*|مقال\S*|كتابي|قصتي|لحني)',
        'laws': ('قانون براءات الاختراع', 'قانون الرسوم الصناعية', 'قانون العلامات التجارية'),
        'missing': ('قانون حماية حق المؤلف والحقوق المجاورة',)},
    'tax': {
        'label': 'ضريبة الدخل', 'pattern': r'(ضريب|ضرايب|دايره الضريبه|اقتطاع)',
        'laws': ('قانون ضريبة الدخل',), 'missing': ()},
    'contract': {
        'label': 'العقود والالتزامات', 'pattern': r'(عقد|اتفاقيه|اتفقنا|اتفقت|وقعت|تعهد|شروط|التزام|ما التزم|اخل|'
                   r'صممت|اصمم|صمملها|صمملهم|برمجت|ابرمج|ابرمجله|لوغو|شعار|موقع الكتروني|تصميم موقع|متجر الكتروني|طلب مني)',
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
    # A university named only as the place where something happened («سرق تلفوني من الجامعة») is not a university matter.
    if 'university' in {d['key'] for d in out} and any(d['key'] in CRIMES for d in out):
        unlocated = re.sub(r'(?<!\S)(?:من|في|ب|بال|عند|جنب|قدام)\s*(?:ال)?(?:جامعه|كليه)\S*', ' ', forms)
        unlocated = re.sub(r'(?<!\S)(?:بالجامعه|بالكليه|فالجامعه)\S*', ' ', unlocated)
        if not re.search(DOMAINS['university']['pattern'], unlocated):
            out = [d for d in out if d['key'] != 'university']
    keys = {d['key'] for d in out}
    # Implied by the situation: a prize or a university claim may rest on an agreement, and a prize above the taxable
    # threshold raises the income-tax question even when the user does not ask about tax.
    claims = ({k for k, _, p in _CLAIMS if k != 'termination' and re.search(p, forms)} |
              {k for k, _, p in _DOCUMENTS if re.search(p, forms)})
    # A university claim rests on an agreement only when one is mentioned or a share or ownership is claimed: a fee
    # refund is a matter of the university's own rules, not of contract law.
    if ('competition' in keys and claims) or ('university' in keys and claims & {'share', 'ownership', 'contract'}) \
            or 'scholarship' in keys or ('intellectual_property' in keys and claims & {'payment'}):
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
     lambda f, forms: _any('share', 'ownership', 'payment', 'university', 'organizer', 'employer', 'sponsor', 'team')(f, forms),
     'من وجه للجمهور وعدا بجائزة يعطيها عن عمل معين التزم باعطاء الجائزة لمن قام بهذا العمل', r'(وعدا بجايزه|الوعد بالجايزه|الجعل)', 'law',
     ('هل الجائزة مُنحت لك شخصياً أم لفريق أو للجامعة؟', 'من تُمنح له الجائزة بحسب شروطها هو صاحب الحق فيها.'),
     r'(لي شخصيا|باسمي|الي لحالي|للفريق|لفريق)'),
    ('organizer', 'competition', 'من نظّم المسابقة وما شروطها المكتوبة؟',
     lambda f, forms: _any('share', 'ownership', 'payment', 'university', 'organizer', 'employer', 'sponsor')(f, forms), None, None, 'document',
     ('هل نظّمت الجامعة المسابقة أم جهة خارجية؟ وهل لها شروط مكتوبة؟', 'شروط المسابقة هي التي تحدد توزيع الجائزة، ولا يوجد نص عام يغني عنها.'),
     r'(منظمه الجامعه|نظمتها الجامعه|جهه خارجيه|شركه خارجيه|الشروط بتقول|حسب الشروط|شركه عملت مسابقه|نظمته شركه|شركه نظمت)'),
    ('university_share', 'university', 'هل يوجد نص يعطي الجامعة حقاً في نسبة من جائزة الطالب أو عوائده؟',
     lambda f, forms: bool(re.search(r'جامع', forms)) and _any('share')(f, forms), None, None, 'document',
     ('هل وقّعت مع الجامعة أي تعهد أو اتفاقية عن توزيع الجوائز أو العوائد؟', 'إن وُجد اتفاق مكتوب فهو الذي يحكم، وإن لم يوجد فلا نعرف نصاً عاماً يمنح الجامعة نسبة.'),
     r'(ما وقعت|ما في اتفاقيه|ما في عقد|وقعت تعهد|وقعت اتفاقيه)'),
    ('team_split', 'competition', 'كيف تُقسم جائزة ربحها فريق إذا لم يُتفق على التوزيع؟',
     lambda f, forms: bool(re.search(r'(فريق|كفريق|زملايي|زميلي|شركايي|بتنقسم|نتقاسم|نقسم|مع صاحبي|مع صحابي|ربحنا|فزنا|كل واحد ياخد|كل واحد قديش)', forms)),
     'اذا تملك اثنان او اكثر شيئا دون ان تفرز حصة كل منهم فهم شركاء على الشيوع وتحسب حصص كل منهم متساوية', r'الشيوع', 'law',
     ('هل اتفق أعضاء الفريق أو نصّت شروط المسابقة على طريقة توزيع الجائزة؟', 'الاتفاق المكتوب أو شروط المسابقة قد تحدد نسباً مختلفة عن القاعدة العامة.'),
     r'(اتفقنا|في اتفاق|حسب الشروط|الشروط بتقول)'),
    ('work_payment', 'contract', 'متى يُستحق بدل عمل أُنجز لشخص أو جهة اتفقت معها؟',
     lambda f, forms: bool(re.search(r'(صممت|اصمم|صمملها|صمملهم|برمجت|ابرمج|ابرمجله|لوغو|شعار|موقع|متجر|خلصت الشغل|سلمته|استلموه|بعد ما خلصت)', forms))
     and _any('payment', 'client')(f, forms),
     'يلتزم صاحب العمل بدفع الاجر عند تسلم المعقود عليه', r'(تسلم المعقود عليه|عقد المقاوله|المقاوله عقد)', 'law',
     ('هل الاتفاق مكتوب، وهل حدد المبلغ وموعد الدفع؟ وهل استلم الطرف الآخر العمل؟', 'موعد استحقاق البدل يتبع الاتفاق، وإلا فتسلّم العمل.'),
     r'(استلموه|استلمه|سلمته|بعد ما استلم)'),
    ('agreement', 'contract', 'هل يلزم اتفاقٌ موقّع أطرافه بما ورد فيه؟', lambda f, forms: True,
     'يجب تنفيذ العقد طبقا لما اشتمل عليه وبطريقة تتفق مع ما يوجبه حسن النية', r'تنفيذ العقد', 'law', None, None),
    ('invention_owner', 'intellectual_property', 'لمن تؤول ملكية الاختراع أو المشروع إذا استُخدمت فيه موارد جهة أخرى؟',
     lambda f, forms: bool(re.search(r'(اختراع|براءه|مشروع|ابتكار|برنامج|تطبيق|(?:طورت|صنعت|ابتكرت)\S*.{0,15}(?:اله|جهاز|نظام|طريقه))', forms)),
     'الحق في البراءة لصاحب العمل اذا استخدم العامل خبرات صاحب العمل او ادواته او مواده', r'(البراءه|الاختراع)', 'law',
     ('هل استُخدمت في الوصول إلى الاختراع موارد جهة أخرى (تمويل أو أدوات أو معلومات جامعة أو صاحب عمل)؟ وهل يوجد اتفاق خطي على ملكيته؟',
      'قانون براءات الاختراع يحدد صاحب الحق بحسب استخدام موارد صاحب العمل ووجود اتفاق خطي، ونصه عن العامل وصاحب العمل لا عن الطالب والجامعة.'),
     r'(عل[يى] حسابي|من جيبي|ما استخدمت|موله الجامعه|ممول من الجامعه|مختبرات الجامعه|ادوات الشركه|معلومات الشركه|ادوات صاحب العمل|'
     r'بوقتي الخاص|بجهدي|بجهد شخصي|بدون ادوات|من غير ادوات|مش بشغلي|خارج الدوام|مواد المصنع|ادوات المصنع|ببيتي|بالبيت|بالويكند|بعطلتي|من مصاري)'),
    ('trademark', 'intellectual_property', 'ما حق مالك العلامة التجارية المسجلة تجاه من يستعمل علامة مشابهة؟',
     lambda f, forms: bool(re.search(r'(علامه تجاريه|علامتي التجاريه|العلامه التجاريه|ماركه)', forms)),
     'يقتصر الحق في استعمال العلامة التجارية المسجلة على مالكها وله الحق في منع الغير', r'العلامه التجاريه', 'law', None, None),
    ('industrial_design', 'intellectual_property', 'ما حماية الرسم أو النموذج الصناعي المسجل من النسخ؟',
     lambda f, forms: bool(re.search(r'(رسم صناعي|نموذج صناعي|تصميم المنتج|تصميم منتج)', forms)),
     'يكتسب مالك الرسم الصناعي او النموذج الصناعي بعد تسجيله الحق في حمايته', r'الرسم الصناعي', 'law',
     ('هل سجّلت التصميم رسماً أو نموذجاً صناعياً؟', 'الحماية في قانون الرسوم الصناعية تُكتسب بعد التسجيل.'), r'(سجلته|مسجل|سجلت)'),
    ('copyright', 'intellectual_property', 'هل تحمي حقوق المؤلف المشروع أو البرنامج؟',
     lambda f, forms: bool(re.search(r'(برنامج|تطبيق|بحث|كتاب|اطروحه|رساله|حقوق النشر|مؤلف|الفت|لحن|اغني|قصيده|روايه|مقال)', forms)), None, None, 'law', None, None),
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
     r'(ما وقعت|التعهد بنص|العقد بنص|بنص على|مكتوب فيه|الشرط انه)'),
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
AREA_COVERS = {'prize_tax': {'prize_tax'}, 'contract': {'agreement'}}
CROSS_DOMAINS = ('university', 'competition', 'intellectual_property', 'scholarship', 'tax')
# Everyday areas whose words are common in any money dispute («يرجعولي», «مصاري»): they do not by themselves make the
# user's own words worth searching when every governing text of the situation is missing.
GENERIC_AREAS = {'debt', 'contract', 'consumer'}


def needs_investigation(found_domains: list[dict], subs: list[dict], area_key: str | None = None) -> bool:
    """The multi-domain engine runs when a cross-cutting domain is involved (a university, a competition, an invention,
    a scholarship) and the situation raises more than one legal question, or one that a document decides. Everyday
    questions, and a single question an area already answers (a prize's tax), keep the retrieval they are tuned for."""
    # The everyday contract area counts too: a work-for-hire payment question needs its own sub-question.
    cross = (any(d['kind'] == 'domain' and d['key'] in CROSS_DOMAINS for d in found_domains)
             or any(s['key'] == 'work_payment' for s in subs))
    covered = AREA_COVERS.get(area_key or '', set())
    return cross and bool(subs) and (len(subs) >= 2 or any(s['basis'] == 'document' or not s['query'] for s in subs)
                                     or not all(s['key'] in covered for s in subs))


# ---- 4. investigation -----------------------------------------------------------------------------------------------

_SCOPE_CACHE: dict[tuple, list[int]] = {}


def _scope(con, domain: dict) -> list[int]:
    """Ids of the domain's legislation; cached per database file (titles do not change while it is open)."""
    if not domain['laws']:
        return []
    try:
        dbfile = con.execute('PRAGMA database_list').fetchone()[2]
    except Exception:  # noqa: BLE001 - a test double without PRAGMA support
        dbfile = id(con)
    key = (dbfile, tuple(domain['laws']))
    if key not in _SCOPE_CACHE:
        _SCOPE_CACHE[key] = law_ids(con, {'laws': domain['laws']})
    return _SCOPE_CACHE[key]


# Everyday words mapped to the wording of the law, added to the user's own words when they are searched.
LEGAL_TERMS = [
    (r'(لوغو|شعار|تصميم موقع|موقع الكتروني|متجر الكتروني|ابرمجله|صمملها|برمجت|صممت)', 'عقد المقاولة يصنع شيئا او يؤدي عملا لقاء بدل'),
    (r'(ما دفعولي|رفض يدفع|ما دفع|ما سلموني)', 'دفع الاجر البدل المستحق'),
    (r'(جايزه|جايزتي|مسابقه)', 'الوعد بالجائزة'),
    (r'(اختراع|طورت|ابتكرت)', 'الاختراع البراءة'),
    (r'(ماركه|علامتي التجاريه)', 'العلامة التجارية المسجلة'),
    (r'(الو مصاري عندي|دين علي|ما بقدر ادفع)', 'المدين الوفاء بالدين'),
]


def expand(question: str) -> str:
    """The user's words plus the legal terms they stand for."""
    forms = _forms(question)
    extra = [terms for pattern, terms in LEGAL_TERMS if re.search(pattern, forms)]
    return ' '.join([question, *extra])


def investigate(con, question: str, k: int = 20, retrieve=None, evidence_status=None, facts=None, found=None) -> dict:
    """Search each sub-question in the legislation that governs it, then the user's own words across all of them.
    Returns the merged hits (each sub-question's best evidence first) and, per sub-question, what was found."""
    facts = facts if facts is not None else understand(question)
    found = found if found is not None else domains(question)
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
    if not lists and not any(d['kind'] == 'area' and d['key'] not in GENERIC_AREAS for d in found):
        return {'facts': facts, 'domains': found, 'subquestions': subs, 'hits': [], 'concepts': [], 'searches': len(cache)}
    scope_all = sorted({i for d in found for i in _scope(con, d)})
    own_q = expand(question)
    own_result = retrieve(con, own_q, page=1, page_size=k, scope_ids=scope_all) if scope_all else retrieve(con, own_q, page=1, page_size=k)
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
    return {'facts': facts, 'domains': found, 'subquestions': subs, 'hits': merged, 'concepts': own_result.get('concepts') or [],
            'searches': len(cache) + 1}


def sufficiency(inv: dict) -> str:
    """How far the evidence reaches: 'sufficient' when every sub-question a law answers has its text, 'partial' when some
    have, 'none' when none has (or every governing text is missing)."""
    law_subs = [s for s in inv['subquestions'] if s['basis'] == 'law']
    found = [s for s in law_subs if s['status'] == 'found']
    if not law_subs:
        return 'none'
    return 'sufficient' if len(found) == len(law_subs) else 'partial' if found else 'none'


_LIMITING = re.compile(r'(ما لم يتفق|ما لم ينص|الا اذا|باستثناء|لا تسري|لا يسري|مع مراعاه|ما لم يكن|خلافا ل|علي ان|علي الا|علي ان لا|بشرط|شريطه)')


def _sentences(text: str) -> list[str]:
    parts = re.split(r'(?<=[.؛:])\s+|\s(?=\d\s?[-.]\s)|\s(?=[أابجده]\s?[-.]\s)', ' '.join(text.split()))
    return [p.strip() for p in parts if len(p.strip()) > 25]


def provisions(con, inv: dict, sources: list[dict]) -> list[dict]:
    """Per sub-question with evidence: the governing article(s), the passage of each that bears on it (verbatim, the
    passage sharing most words with the sub-question's legal wording), whether the article limits itself (an exception
    or a condition), and the laws that amended the article's law. No text is written here: every passage is quoted."""
    of = {h['id']: h for h in sources}
    amended = {}
    if con is not None:
        try:
            for target, title in con.execute('SELECT a.target_legislation_id, l.official_title FROM amendments a '
                                             'JOIN legislation l ON l.id = a.amending_legislation_id WHERE a.target_legislation_id IS NOT NULL'):
                amended.setdefault(target, []).append(title)
        except Exception:  # noqa: BLE001 - a database without the amendments table
            pass
    out = []
    for s in inv['subquestions']:
        if s['status'] != 'found':
            continue
        words = set(normalize(s['query'] or '').split())
        items = []
        for aid in s['sources']:
            h = of.get(aid)
            if not h:
                continue
            sents = _sentences(h['article']['text'])
            best = max(sents, key=lambda x: len(words & set(normalize(x).split())), default=h['article']['text'][:300])
            limit = next((x for x in sents if _LIMITING.search(normalize(x))), None)
            items.append({'id': aid, 'law': h['legislation']['title'], 'article': h['article'].get('number'),
                          'label': h['article'].get('label'), 'passage': best[:500], 'limiting_passage': (limit or '')[:400] or None,
                          'amended_by': amended.get(h['legislation'].get('id'), [])[:3],
                          'url': (h.get('document') or {}).get('url'), 'verification': h['article'].get('verification')})
        if items:
            out.append({'key': s['key'], 'question': s['question'], 'sources': items})
    return out


def analysis_payload(inv: dict) -> dict:
    """What the user sees of the investigation: no search terms, no internals."""
    return {
        'facts': inv['facts'],
        'domains': [{'key': d['key'], 'label': d['label'],
                     'missing_laws': [m for m in d['missing'] if m != 'see_notice']} for d in inv['domains']],
        'subquestions': [{'key': s['key'], 'domain': s['domain'], 'question': s['question'], 'status': s['status'],
                          'sources': s['sources'], 'missing_laws': s['laws_missing']} for s in inv['subquestions']],
        'follow_ups': [s['follow_up'] for s in inv['subquestions'] if s['follow_up']],
        'sufficiency': sufficiency(inv),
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


# ---- clarification ----------------------------------------------------------------------------------------------

_GENERIC = set('شو ايش ما هي هو هي هل في عندي عندك بدي بدنا اريد ممكن لو سمحت مساعده مساعدتك ساعدني سؤال استفسار استشاره مشكله '
               'قانونيه قانوني القانون قانون حقوقي حقي حقوق حقوقنا وضعي موضوع قضيه بخصوص عن من على الى في و او يا مرحبا السلام عليكم '
               'كيف شلون وين ايش اعمل بعمل اسوي نعمل لازم اشي شي كثير كتير بليز please help '
               'ظلمني ظلمتني ظلموني مظلوم ظلم الشركه الشغل المدير الناس واحد حدا'.split())
CLARIFY_NOTICE = ('سؤالك عام ولا يذكر ما حدث، فلا يمكن ربطه بقانون معيّن دون افتراض. صف الموقف: من الطرف الآخر، وماذا حدث، '
                  'ومتى، وما الذي تريد معرفته أو المطالبة به.')
CLARIFY_QUESTIONS = ('ما الذي حدث بالتحديد، ومن الطرف الآخر (صاحب عمل، مؤجر، بائع، جامعة، شخص آخر)؟',
                     'ما الذي تريد معرفته أو المطالبة به (مبلغ، حق، إجراء)؟')


def too_vague(question: str) -> bool:
    """No fact at all: every word is a generic word («شو حقوقي؟», «عندي مشكلة قانونية بدي مساعدة»), no number, no
    law named, and no domain found."""
    n = normalize(question)
    if re.search(r'\d', question.translate(_DIGITS)) or domains(question):
        return False
    words = [w for w in re.findall(r'[\u0621-\u064Aa-z]+', n) if len(w) > 1]
    return bool(words) and len(words) <= 8 and all(w in _GENERIC or w.removeprefix('ال') in _GENERIC for w in words)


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

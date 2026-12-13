"""Real-life situation -> area of law. Deterministic and fast (no model call): a question such as «فصلوني من الشغل» is
mapped to the legislation that governs it and to the legal vocabulary its articles use, so retrieval searches the right
law with the right words instead of matching everyday words anywhere in the corpus.

Each area lists title fragments of the legislation that governs it (matched against the titles in the database, so no
ids are hard-coded) and formal terms added to the search. An area whose governing law is not in the database
(personal status: inheritance, divorce, custody) is reported as missing instead of being answered from unrelated law.
Patterns are matched against the normalized question (arabic.normalize) and its formal restatement (dialect.restate).
"""
from __future__ import annotations

import re

from .arabic import normalize
from .dialect import restate

LABOR = ('قانون العمل رقم',)
CIVIL_SERVICE = ('نظام الخدمة المدنية', 'تعليمات الدوام الرسمي والإجازات')
SOCIAL_SECURITY = ('قانون الضمان الاجتماعي',)
CIVIL = ('القانون المدني',)
EXECUTION = ('قانون التنفيذ', 'قانون معدل لقانون التنفيذ')
CIVIL_PROCEDURE = ('قانون اصول المحاكمات المدنية', 'قانون معدل لقانون اصول المحاكمات المدنية')
PENAL = ('قانون العقوبات', 'قانون معدل لقانون العقوبات')
CRIMINAL_PROCEDURE = ('قانون اصول المحاكمات الجزائية',)
CONSUMER = ('قانون حماية المستهلك',)
COMMERCE = ('قانون التجارة وتعديلاته',)
DATA = ('قانون حماية البيانات الشخصية',)
INCOME_TAX = ('قانون ضريبة الدخل',)

PUBLIC_SECTOR = r'(موظف حكومي|موظفه حكومي|موظف بالحكومه|موظفه بالحكومه|القطاع العام|قطاع عام|الخدمه المدنيه|دائره حكومي|وزاره)'

# (key, label, pattern, laws, search terms). Order matters: the first areas are the most specific.
AREAS: list[tuple[str, str, str, tuple[str, ...], str]] = [
    ('personal_status', 'الأحوال الشخصية (الميراث والزواج والطلاق والحضانة)',
     r'(ورث|ورثه|الورثه|ميراث|الميراث|تركه|التركه|انقسام الورث|وصيه|طلاق|طلقني|طلقها|اتطلق|يطلقني|تطلق|طليقي|طليقتي|نفقه|حضانه|زواج|مهر|خلع|حضانة|'
     r'يتجوز|اتجوز|يتزوج|اتزوج|تتزوج|زوجه ثانيه|(?:جوزي|زوجي) ما (?:بصرف|يصرف|بيصرف)|(?:مرتي|زوجتي) (?:تركت|طلعت من) البيت|'
     r'(?:اشوف|اشوف|رؤيه|مشاهده) (?:ولادي|اولادي|ابني|بنتي))', (), ''),
    # Eviction, renewal and rent increases between landlord and tenant are governed by قانون المالكين والمستأجرين, which
    # is not in the database. The Civil Code's general lease articles do not decide these questions, so none are used.
    # Both a tenancy word and an eviction/renewal/increase word are required, so «يطلعني من الشغل» stays a labour question.
    ('tenancy_eviction', 'إخلاء المأجور وتجديد الإيجار وزيادة الأجرة (علاقة المالك بالمستأجر)',
     r'(?=.*(مستاجر|موجر|المالك|صاحب البيت|صاحب الشقه|صاحب العماره|ايجار|اجار|الاجره|الماجور|الشقه|البيت|المسكن|المحل|العقار))'
     r'(?=.*(اخلاء|اخلي|يخليني|يخلينا|تخليه|يطلعني|يطلعنا|يطلعه|بطلعه|اطلعه|نطلعه|بطلعهم|يطردني من|طردني من|يطرده|زياده الاجره|زياده الاجار|زياده الايجار|يرفع الاجار|يرفع الايجار|رفع الاجار|رفع الايجار|يزيد الاجار|يزيد الايجار|يزيد علي الاجار|تجديد العقد|يجدد العقد|ما بدو يجدد|ينهي العقد|انهاء عقد الايجار|فسخ عقد الايجار))',
     (), ''),
    # «فزت بمسابقة، هل عليها ضريبة؟»: the Income Tax Law speaks of «أرباح الجوائز واليانصيب», words a user rarely
    # uses. Both a tax word and a prize/competition word are required, so other tax or competition questions are unaffected.
    ('prize_tax', 'ضريبة الدخل على الجوائز واليانصيب', r'(?=.*(ضريب|ضرائب))(?=.*(جائز|جوائز|مسابق|يانصيب|فزت|ربحت|كسبت|سحب علي|سحوبات))',
     INCOME_TAX, 'الدخل من أرباح الجوائز واليانصيب ألف دينار نقدية أو عينية اقتطاع الضريبة'),
    ('civil_service', 'الوظيفة العامة (نظام الخدمة المدنية)', PUBLIC_SECTOR, CIVIL_SERVICE,
     'إجازة سنوية الموظف'),
    ('work_injury', 'إصابات العمل', r'(اصابه عمل|اصابات العمل|تصاوب|انصاب|اصبت|انكسر|انجرح|حادث عمل|حادث بالشغل|حادث بالعمل)',
     SOCIAL_SECURITY + LABOR, 'إصابة العمل المؤمن عليه تعويض العجز العلاج الإبلاغ عن الإصابة'),
    ('dismissal', 'إنهاء عقد العمل والفصل', r'(فصلني|فصلوني|فصلت من|فنش|طرد|رفد|سرح|انهى عقد|انهاء عقد|انهوا عقد|استغني|استغنوا|فصل تعسفي|فصلا تعسفيا)',
     LABOR, 'فصل العامل تعسفيا دعوى تعويض بدل الإشعار مكافأة نهاية الخدمة'),
    ('wages', 'الأجور', r'(راتب|رواتب|معاشي|اجري|اجوري|الاجور|اجر العامل|ما دفعلي|ما بدفعلي|ما عطاني|خصم من)',
     LABOR, 'دفع الأجر استحقاق الأجر سلطة الأجور اقتطاع'),
    ('annual_leave', 'الإجازة السنوية', r'(اجاز\w*\s+(ال)?سنوي|(ال)?سنويه\s+(ال)?اجاز|اجاز\w* سنويه)',
     LABOR, 'إجازة سنوية بأجر كامل سنة خدمة تأجيل الإجازة رفض طلب العامل'),
    ('working_conditions', 'الإجازات وساعات العمل', r'(اجازه|اجازتي|اجازات|ساعات العمل|ساعات الدوام|الدوام|اوفرتايم|عمل اضافي|العمل الاضافي|استقال|استقيل)',
     LABOR, 'إجازة سنوية مدفوعة الأجر ساعات العمل'),
    ('lease', 'الإيجار', r'(موجر|مؤجر|مستاجر|ايجار|اجار|الاجره|اجره البيت|اجره الشقه|يخليني|اخلاء|يطلعني من|اطلع من الشقه|المأجور|الماجور|شقه|عقد الايجار|'
     r'صاحب البيت|صاحب العماره|صاحب البنايه|المالك|الساكن|ساكن عندي|اجرت (?:بيتي|شقتي|محلي|البيت|الشقه|المحل))',
     CIVIL + EXECUTION, 'المستأجر أداء الأجرة المأجور فسخ الإيجار انتهاء الإيجار'),
    ('cheque', 'الشيكات', r'(شيك|شيكات)', PENAL + COMMERCE, 'الشيك ليس له مقابل وفاء'),
    ('consumer', 'حماية المستهلك', r'(اشتريت|اشتري|سلعه|منتج|معيب|فيه عيب|فيها عيب|عيب|المحل|البائع|التاجر|يرجعه|ارجاع|استبدال|يبدله|فاتوره|كفاله)',
     CONSUMER + CIVIL, 'المزود السلعة معيبة إرجاعها رد ثمنها استبدالها العيب المبيع'),
    ('data_privacy', 'حماية البيانات الشخصية', r'(بياناتي|البيانات الشخصيه|بيانات شخصيه|معلوماتي الشخصيه|خصوصيتي|صوري|رقمي نشر)',
     DATA, 'البيانات الشخصية موافقة الشخص المعني شكوى'),
    ('threats', 'التهديد والابتزاز', r'(هدد|تهديد|يهدد|بهدد|ابتز|ابتزاز)', PENAL + CRIMINAL_PROCEDURE, 'توعد آخر بجناية تهديد'),
    ('assault', 'الاعتداء والإيذاء', r'(ضربني|ضربوني|ضرب|اعتدى|اعتداء|ايذاء|اذاني|تقرير طبي|جرحني|يعتدي)',
     PENAL + CRIMINAL_PROCEDURE, 'الإيذاء الضرب تعطيل عن العمل'),
    ('theft_fraud', 'السرقة والاحتيال', r'(سرق|سرقه|سرقوا|حرامي|احتال|احتيال|نصب علي|نصاب)', PENAL + CRIMINAL_PROCEDURE, 'السرقة الاحتيال الشكوى'),
    ('defamation', 'الذم والقدح والتحقير', r'(شتمني|سبني|ذم|قدح|تحقير|فضحني|تشهير)', PENAL + CRIMINAL_PROCEDURE, 'الذم القدح التحقير'),
    ('debt', 'الديون والمطالبات المالية', r'(دين|دينت|ديني|استدان|قرض|سلفه|مصاري|فلوس|ما رجع|ما رجعهم|يرجعلي|بحصل حقي|المدين)',
     CIVIL + EXECUTION + CIVIL_PROCEDURE, 'الدائن المدين الوفاء بالدين المطالبة القضائية'),
    ('contract', 'العقود والالتزامات', r'(مقاول|عقد|اتفاقيه|اتفقنا|ما التزم|اخل|تاخر بالتسليم|ما سلم|ما خلص)',
     CIVIL, 'عقد المقاولة المقاول انجاز العمل فسخ العقد التعويض'),
]

# Words that open the article governing the area (its own wording or the chapter heading the OCR kept, e.g. «إيذاء
# الأشخاص», «انتهاء الايجار», «التزامات المقاول»). Used to rerank within the area's law: an article that *is about* the
# subject outranks one that only mentions it.
HEADINGS = {
    'dismissal': r'(فصل|انهاء|انهي|تعسفي)', 'wages': r'(الاجر|اجور|الاجور)', 'working_conditions': r'(اجاز|ساعات العمل)',
    'work_injury': r'(اصاب|المصاب)', 'civil_service': r'(اجاز)', 'lease': r'(ايجار|الماجور|المستاجر|الاجره)',
    'cheque': r'(شيك)', 'consumer': r'(المزود|معيب|العيب|المستهلك)', 'data_privacy': r'(البيانات|المعالجه)',
    'threats': r'(تهديد|توعد)', 'assault': r'(ايذاء|ضرب|جرح)', 'theft_fraud': r'(سرق|احتيال)', 'defamation': r'(ذم|قدح|تحقير)',
    'debt': r'(الدين|الوفاء|المدين|الدائن)', 'contract': r'(مقاول|المقاوله)',
}


def heading_match(area, text, chars=160):
    """True if the opening of an article (its first `chars` characters) is about the area's subject."""
    pattern = HEADINGS.get(area['key']) if area else None
    return bool(pattern and re.search(pattern, normalize(text[:chars])))


# Laws that govern part of an area but are not in the database: named when the laws we do hold do not answer.
NOT_IN_DATABASE = {'lease': 'قانون المالكين والمستأجرين'}
# Areas whose text in the database has been replaced by newer legislation that the database does not hold. Answers are
# still given from the text we have, with this warning (checked on government sites, 2026-12: the civil-service bylaw
# of 2020 and the public-sector HR bylaw No. 33 of 2024 both postdate bylaw No. 82 of 2013).
NEWER_LAW_NOTICE = {
    # Landlord-tenant law No. 11 of 1994 (amended 2009, 2011, 2013) governs eviction grounds and rent increases for
    # real-estate leases; only the Civil Code's general lease rules are in the database.
    'lease': ('قانون المالكين والمستأجرين رقم 11 لسنة 1994 وتعديلاته، الذي ينظم إخلاء المأجور وأسبابه وزيادة الأجرة، '
              'غير موجود في قاعدة بياناتنا. هذه الإجابة من الأحكام العامة للإيجار في القانون المدني فقط، '
              'وقد ينص ذلك القانون على غيرها. تحقّق منه أو راجع محامياً قبل أي إجراء.'),
    'civil_service': ('نصوص الوظيفة العامة في قاعدة بياناتنا مأخوذة من نظام الخدمة المدنية رقم 82 لسنة 2013 وتعليماته، '
                      'وقد صدر بعده نظام الخدمة المدنية لسنة 2020 ونظام إدارة الموارد البشرية في القطاع العام رقم 33 لسنة 2024، '
                      'وهما غير موجودين في قاعدة بياناتنا. تحقّق من النص النافذ قبل الاعتماد على هذه الإجابة.'),
}

# Governing law of an area answered as missing (named in the notice so the reader knows what to consult).
# Areas whose evidence must be about one subject: an article reaches the model only if its normalized text matches.
AREA_FOCUS = {'annual_leave': r'(اجاز\w*|الاجاز\w*)\s+(ال)?سنوي'}

MISSING_LAW_NAMES = {'tenancy_eviction': 'قانون المالكين والمستأجرين رقم 11 لسنة 1994 وتعديلاته'}

NO_DIRECT_TEXT_NOTICE = ('بحثنا في التشريع الذي ينظم «{label}» ({laws}) ولم نجد فيه نصاً يجيب مباشرة عن موقفك{gap}. '
                         'لن نخمّن الإجراء أو المدة. راجع محامياً أو الجهة المختصة.')

# No area applied and the model found no text that answers the question: say so plainly, without a legal conclusion.
NO_EVIDENCE_NOTICE = ('لم نجد في النصوص المتوفرة لدينا مادة تجيب مباشرة عن سؤالك، لذلك لم نكتب شرحاً حتى لا نخمّن حكماً قانونياً. '
                      'النصوص المعروضة أدناه هي الأقرب من حيث الكلمات فقط ({laws})، وقد لا تنطبق على حالتك. '
                      'جرّب صياغة سؤالك بمصطلحات قانونية أدق، أو راجع محامياً أو الجهة المختصة.')

MISSING_LAW_NOTICE = ('هذا السؤال يتعلق بـ«{label}»، والتشريع الذي ينظمه{law} غير موجود في قاعدة بياناتنا حالياً. '
                      'لن نجيب من قوانين أخرى لا تحكم هذه المسألة. راجع محامياً أو المحكمة المختصة.')


def detect_area(question: str, context: list[str] | None = None) -> dict | None:
    """The area of law of the question (or, for a follow-up such as «وكم التعويض؟», of the conversation), else None."""
    def find(text):
        forms = ' '.join({normalize(text), normalize(restate(text))})
        for key, label, pattern, laws, terms in AREAS:
            if re.search(pattern, forms):
                return {'key': key, 'label': label, 'laws': laws, 'terms': terms, 'missing': not laws}
        return None
    area = find(question)
    if area is None and context:
        area = find(' '.join(context))
        if area:
            area['from_context'] = True
    if area and area['key'] == 'civil_service' and not re.search(r'(اجاز|دوام|راتب|علاو|ترفيع|استقال|عقوب|فصل|انهاء)', normalize(question)):
        # Being a civil servant is a fact about the asker, not the subject; leave other subjects to the general search.
        return find_without(question, 'civil_service')
    return area


def find_without(question, skip):
    forms = ' '.join({normalize(question), normalize(restate(question))})
    for key, label, pattern, laws, terms in AREAS:
        if key != skip and re.search(pattern, forms):
            return {'key': key, 'label': label, 'laws': laws, 'terms': terms, 'missing': not laws}
    return None


def law_ids(con, area: dict) -> list[int]:
    """Ids of the legislation in the database whose title contains one of the area's title fragments."""
    if not area or not area['laws']:
        return []
    ids = []
    for lid, title in con.execute('SELECT id, official_title FROM legislation'):
        t = normalize(title)
        if any(normalize(f) in t for f in area['laws']):
            ids.append(lid)
    return ids

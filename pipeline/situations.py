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

PUBLIC_SECTOR = r'(موظف\S* (?:ب|في )?(?:ال)?حكوم|موظف حكومي|موظفه حكومي|موظف بالحكومه|موظفه بالحكومه|القطاع العام|قطاع عام|الخدمه المدنيه|دائره حكومي|وزاره|بالدوله|موظفه بالدوله|موظف بالدوله|موظف دوله|موظفه دوله|الحكومه)'

CRIMES = ('threats', 'assault', 'theft_fraud', 'defamation')

# (key, label, pattern, laws, search terms). Order matters: the first areas are the most specific.
AREAS: list[tuple[str, str, str, tuple[str, ...], str]] = [
    ('personal_status', 'الأحوال الشخصية (الميراث والزواج والطلاق والحضانة)',
     r'(ورث|ورثه|الورثه|ميراث|الميراث|تركه|التركه|انقسام الورث|وصيه|طلاق|(?<!\S)(?:اطلق|نطلق|بطلق)(?! النار| سراح)|طلقني|طلقها|اتطلق|يطلقني|تطلق|طليقي|طليقتي|نفقه|حضانه|زواج|مهر|خلع|حضانة|'
     r'يتجوز|اتجوز|يتزوج|اتزوج|تتزوج|زوجه ثانيه|(?:جوزي|زوجي) ما (?:بصرف|يصرف|بيصرف)|(?:مرتي|زوجتي) (?:تركت|طلعت من) البيت|'
     r'(?:اشوف|اشوف|رؤيه|مشاهده) (?:ولادي|اولادي|ابني|بنتي)|(?:الولد|ابني|بنتي|ولادي|اولادي|البنات|الاولاد)\S*.{0,40}(?:اشوف|شوف)|'
     r'(?:مات|ماتت|توفي|توفت|توفى|توفاه)\S*.{0,40}(?:الارض|ارض|البيت|الدار|املاك|الاملاك|مسك|اخد|اخذ|حصه|حصتي|تقسيم))', (), ''),
    # Eviction, renewal and rent increases between landlord and tenant are governed by قانون المالكين والمستأجرين, which
    # is not in the database. The Civil Code's general lease articles do not decide these questions, so none are used.
    # Both a tenancy word and an eviction/renewal/increase word are required, so «يطلعني من الشغل» stays a labour question.
    ('tenancy_eviction', 'إخلاء المأجور وتجديد الإيجار وزيادة الأجرة (علاقة المالك بالمستأجر)',
     r'(?=.*(مستاجر|موجر|المالك|صاحب البيت|صاحب الشقه|صاحب العماره|ايجار|اجار|الاجره|الماجور|الشقه|البيت|المسكن|المحل|العقار))'
     r'(?=.*(اخلاء|اخلي|يخليني|يخلينا|تخليه|يطلعني|يطلعنا|يطلعه|بطلعه|اطلعه|نطلعه|بطلعهم|يطردني من|طردني من|يطرده|زياده الاجره|(?:ي|ب|بي)?رفع\S* (?:علي )?(?:ال)?(?:اجره|اجار|ايجار)|زياده الاجار|زياده الايجار|يرفع الاجار|يرفع الايجار|رفع الاجار|رفع الايجار|يزيد الاجار|يزيد الايجار|يزيد علي الاجار|تجديد العقد|يجدد العقد|ما بدو يجدد|ينهي العقد|انهاء عقد الايجار|فسخ عقد الايجار))',
     (), ''),
    # Major Jordanian laws not in the database. A question about these is answered with the name of the governing law
    # and no article from other laws (they would not decide it). Patterns describe the subject, not any test question.
    ('traffic', 'السير والمرور (المخالفات ورخص القيادة وحوادث السير)',
     r'(مخالف\S* (?:ال)?(?:سير|مرور|سرعه|وقوف|اصطفاف)|رادار|رخص\S* (?:ال)?(?:سواق|قياد)|(?:ال)?(?:سواقه|قياده) (?:بدون|بلا|من غير) رخص|'
     r'حادث\S* (?:ال)?سير|حوادث (?:ال)?سير|نمر\S* (?:ال)?سياره|ترخيص (?:ال)?سياره|سحب (?:ال)?رخص|حجز (?:ال)?سياره)', (), ''),
    ('planning', 'تنظيم المدن والأبنية (رخص البناء والإفراز)',
     r'(رخص\S* (?:ال)?بناء|ترخيص (?:ال)?بناء|اذن (?:ال)?اشغال|بناء مخالف|مخالف\S* (?:ال)?بناء|تنظيم (?:ال)?مدن|افراز (?:ال)?ارض|'
     r'(?:ال)?بلديه\S* .{0,25}(?:بناء|هدم|تنظيم|ترخيص)|هدم (?:ال)?بناء)', (), ''),
    ('passports_residency', 'الجوازات والجنسية والإقامة',
     r'(جواز (?:ال)?سفر|جوازي|جواز سفره|(?:ال)?جنسيه (?:ال)?اردنيه|(?:اخذ|احصل|سحب|تجنيس)\S* .{0,15}جنسيه|اقام\S* .{0,15}(?:اجنبي|اجانب|سنويه)|شؤون (?:ال)?اجانب)', (), ''),
    ('sales_tax', 'الضريبة العامة على المبيعات', r'(ضريب\S* (?:ال)?مبيعات|(?:ال)?ضريبه (?:ال)?عامه علي (?:ال)?مبيعات)', (), ''),
    # «فزت بمسابقة، هل عليها ضريبة؟»: the Income Tax Law speaks of «أرباح الجوائز واليانصيب», words a user rarely
    # uses. Both a tax word and a prize/competition word are required, so other tax or competition questions are unaffected.
    ('prize_tax', 'ضريبة الدخل على الجوائز واليانصيب', r'(?=.*(ضريب|ضرائب))(?=.*(جائز|جوائز|مسابق|يانصيب|فزت|ربحت|كسبت|سحب علي|سحوبات))',
     INCOME_TAX, 'الدخل من أرباح الجوائز واليانصيب ألف دينار نقدية أو عينية اقتطاع الضريبة'),
    ('civil_service', 'الوظيفة العامة (نظام الخدمة المدنية)', PUBLIC_SECTOR, CIVIL_SERVICE,
     'إجازة سنوية الموظف'),
    ('work_injury', 'إصابات العمل', r'(اصابه عمل|اصابات العمل|تصاوب|انصاب|اصبت|انكسر|انجرح|حادث عمل|حادث بالشغل|حادث بالعمل|'
     r'(?:وقعت|وقع|كسرت|انحرقت|انجرحت|انقطع)\S*.{0,30}(?:بالشغل|بالعمل|بالورشه|بالمصنع|السقاله|بالموقع)|(?:بالشغل|بالورشه|بالمصنع|السقاله)\S*.{0,30}(?:كسرت|وقعت|انكسر|انجرح))',
     SOCIAL_SECURITY + LABOR, 'إصابة العمل المؤمن عليه تعويض العجز العلاج الإبلاغ عن الإصابة'),
    ('dismissal', 'إنهاء عقد العمل والفصل', r'(فصلني|فصلوني|فصلت من|الفصل من العمل|الفصل عن العمل|فصل العامل|فنش|طرد|رفد|سرح|انهى عقد|انهاء عقد|انهوا عقد|(?:انهت|انهى|انهوا|فسخت|فسخ)\s+عقد\s+(?:عملي|العمل|شغلي)|استغني|استغنوا|فصل تعسفي|فصلا تعسفيا|لا تيجي|ما تيجي|ما في شغل الك|مش محتاجينك|ما بدهم اياني|طلعوني من الشغل|شالوني)',
     LABOR, 'فصل العامل تعسفيا دعوى تعويض بدل الإشعار مكافأة نهاية الخدمة'),
    ('wages', 'الأجور', r'(راتب|رواتب|معاشي|اجري|اجوري|الاجور|اجر العامل|ما دفعلي|ما بدفعلي|ما عطاني|خصم من)',
     LABOR, 'دفع الأجر استحقاق الأجر سلطة الأجور اقتطاع'),
    ('annual_leave', 'الإجازة السنوية', r'(اجاز\w*\s+(ال)?سنوي|(ال)?سنويه\s+(ال)?اجاز|اجاز\w* سنويه)',
     LABOR, 'إجازة سنوية بأجر كامل سنة خدمة تأجيل الإجازة رفض طلب العامل'),
    ('working_conditions', 'الإجازات وساعات العمل', r'(اجازه|اجازتي|اجازات|عطله سنويه|عطل سنويه|يوم عطله|ساعات العمل|ساعات الدوام|الدوام|اوفرتايم|عمل اضافي|العمل الاضافي|ساعات زياده|ساعات اضافيه|بدل اضافي|بدل الاضافي|استقال|استقيل)',
     LABOR, 'إجازة سنوية مدفوعة الأجر ساعات العمل'),
    ('lease', 'الإيجار', r'(موجر|مؤجر|مستاجر|ايجار|اجار|الاجره|اجره البيت|اجره الشقه|يخليني|اخلاء|يطلعني من|اطلع من الشقه|المأجور|الماجور|شقه|عقد الايجار|'
     r'صاحب البيت|صاحب العماره|صاحب البنايه|المالك|الساكن|ساكن عندي|اجرت (?:بيتي|شقتي|محلي|البيت|الشقه|المحل)|صاحب الدار|ساكن (?:بشقتي|ببيتي|بداري|عندي)|بشقتي)',
     CIVIL + EXECUTION, 'المستأجر أداء الأجرة المأجور فسخ الإيجار انتهاء الإيجار'),
    ('cheque', 'الشيكات', r'(شيك|شيكات|(?<!\S)(?:ال)?شك(?!\S).{0,30}(?:رصيد|البنك|بنك|راجع|رجع))', PENAL + COMMERCE, 'الشيك ليس له مقابل وفاء'),
    ('consumer', 'حماية المستهلك', r'(اشتريت|اشتري|سلعه|منتج|معيب|فيه عيب|فيها عيب|عيب|المحل|البائع|التاجر|يرجعه|ارجاع|استبدال|يبدله|فاتوره|كفاله)',
     CONSUMER + CIVIL, 'المزود السلعة معيبة إرجاعها رد ثمنها استبدالها العيب المبيع'),
    ('threats', 'التهديد والابتزاز', r'(هدد|تهديد|يهدد|بهدد|ابتز|ابتزاز|(?:رح|راح|بدو|رايح) (?:ي|ب)?نشر\S*.{0,30}(?:اذا|ان ما)|اذا ما (?:دفعت|بعتت|عطيت)\S*.{0,20}(?:بنشر|رح ينشر|بفضح))', PENAL + CRIMINAL_PROCEDURE, 'توعد آخر بجناية تهديد'),
    ('data_privacy', 'حماية البيانات الشخصية', r'(بياناتي|البيانات الشخصيه|بيانات شخصيه|معلوماتي الشخصيه|خصوصيتي|صوري|رقمي نشر)',
     DATA, 'البيانات الشخصية موافقة الشخص المعني شكوى'),
    ('assault', 'الاعتداء والإيذاء', r'(ضربني|ضربوني|ضرب|بضربني|لطشني|لطش|بكسني|خبطني|كسرلي|كفني|اعتدى|اعتداء|ايذاء|اذاني|جرحني|يعتدي)',
     PENAL + CRIMINAL_PROCEDURE, 'الإيذاء الضرب تعطيل عن العمل'),
    ('theft_fraud', 'السرقة والاحتيال', r'(سرق|سرقه|سرقوا|حرامي|احتال|احتيال|نصب علي|نصاب)', PENAL + CRIMINAL_PROCEDURE, 'السرقة الاحتيال الشكوى'),
    ('defamation', 'الذم والقدح والتحقير', r'(شتمني|سبني|ذم|قدح|تحقير|فضحني|تشهير|تحكي عني|بتحكي عني|يحكي عني|بحكي عني|سمعتي|بشوه سمعتي|تسب علي)', PENAL + CRIMINAL_PROCEDURE, 'الذم القدح التحقير'),
    ('debt', 'الديون والمطالبات المالية', r'(دين(?!ار)|سلفت|سلفته|استلف|يتهرب مني|دينت|ديني|استدان|قرض|سلفه|مصاري|فلوس|ما رجع|ما رجعهم|يرجعلي|بحصل حقي|المدين)',
     CIVIL + EXECUTION + CIVIL_PROCEDURE, 'الدائن المدين الوفاء بالدين المطالبة القضائية'),
    ('contract', 'العقود والالتزامات', r'(مقاول|البناي|بناي|العربون|عربون|عقد|اتفاقيه|اتفقنا|ما التزم|اخل|تاخر بالتسليم|ما سلم|ما خلص)',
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
# Narrower questions inside an area, searched with the wording of the article that governs them: unpaid rent is answered
# from the Civil Code's articles on when rent is due (the eviction rules are in the landlord-tenant law, not held).
SUBTOPICS = {
    'lease': [(r'(ما دفع|ما بدفع|ما بيدفع|مش دافع|ما دافع|ما سدد|ما بسدد|متاخر|تاخر|دفع الاجره|الاجره|الاجار|الايجار المتاخر)',
               ('ميعاد دفع الاجرة', 'تعجيل الاجرة او تاجيلها او تقسيطها'))],
    # The debtor's side: what may follow when a debt cannot be paid (execution: a settlement in proportion to the
    # debtor's means, imprisonment of the debtor, a travel ban).
    'debt': [(r'(ما بقدر ادفع|ما بقدر اسدد|مش قادر ادفع|مش قادر اسدد|ما معي ادفع|عاجز عن السداد|مديون|شو ممكن يصير|بحبسوني|بنحبس|منع سفر)',
              ('حبس المدين تسوية تتناسب ومقدرته المالية', 'منع المدين من السفر'))],
}


def subtopic_terms(area, question):
    """Searches (each a few words of the governing article) for the narrower question inside the area, or None."""
    for pattern, terms in SUBTOPICS.get(area['key'], []) if area else []:
        if re.search(pattern, normalize(question)):
            return terms
    return None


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

# The governing special law is missing (we searched only the general law we hold): a missing source, not a lack of evidence.
GOVERNING_LAW_MISSING_NOTICE = ('القانون الذي ينظم هذه المسألة أساساً هو «{gap}»، وهو غير موجود في قاعدة بياناتنا. '
                                'بحثنا في الأحكام العامة ({laws}) ولم نجد فيها نصاً يجيب عن موقفك، فلن نجيب من غير المصدر الذي يحكمها. '
                                'راجع ذلك القانون أو محامياً.')
# Governing law of an area answered as missing (named in the notice so the reader knows what to consult).
# Areas whose evidence must be about one subject: an article reaches the model only if its normalized text matches.
AREA_FOCUS = {'annual_leave': r'(اجاز\w*|الاجاز\w*)\s+(ال)?سنوي'}

MISSING_LAW_NAMES = {'tenancy_eviction': 'قانون المالكين والمستأجرين رقم 11 لسنة 1994 وتعديلاته',
                     'traffic': 'قانون السير',
                     'planning': 'قانون تنظيم المدن والقرى والأبنية وأنظمة الأبنية',
                     'passports_residency': 'قانون جوازات السفر وقانون الجنسية الأردنية وقانون الإقامة وشؤون الأجانب',
                     'sales_tax': 'قانون الضريبة العامة على المبيعات'}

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
        hits = [a for a in AREAS if re.search(a[2], forms)]
        if not hits:
            return None
        # A crime against the asker (a threat or a beating by a spouse or ex-spouse) is answered from the penal law we
        # hold, not refused as a family matter because a spouse is named.
        if hits[0][0] == 'personal_status':
            hits = [a for a in hits if a[0] in CRIMES] or hits
        key, label, pattern, laws, terms = hits[0]
        return {'key': key, 'label': label, 'laws': laws, 'terms': terms, 'missing': not laws}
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

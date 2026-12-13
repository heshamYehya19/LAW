"""Legal issues: the specific legal questions a situation raises, recognised from what people say, not from legal terms.

A user rarely names the rule that governs their situation («شغلوني تحت التجربة وقالولي ما بدنا اياك»). Each issue below
links everyday descriptions (triggers) to the rule that governs them, described by the wording of that rule (query) and
checked on the retrieved article (expect). The catalogue holds no legal content of its own: a rule reaches the user only
through an article retrieved from the database and the citation checks.

Each issue also says how it relates to other issues:
  with       issues retrieved together because one cannot be answered without the other (a general rule and its
             exception, a right and its remedy), each with the kind of relation
  missing    the governing text when the database does not hold it (then nothing is retrieved for the issue, and the
             answer says which text governs it instead of answering from another law)

Issues are found on the whole conversation (a follow-up «طيب وإذا صار العكس؟» keeps the issues of the message it
answers, and adds the reverse ones), searched in their own law (an issue of the Civil Code is searched there even when the
everyday area is consumer protection), and verified: a retrieved article counts only when its text matches `expect`.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .arabic import normalize
from .dialect import restate
from .situations import (CIVIL, CIVIL_PROCEDURE, COMMERCE, CONSUMER, EXECUTION, LABOR, PENAL, SOCIAL_SECURITY)

RELATION_LABEL = {'exception': 'استثناء أو قيد', 'remedy': 'ما يترتب على المخالفة', 'condition': 'شرط', 'general_rule': 'القاعدة العامة',
                  'special_rule': 'القاعدة الخاصة', 'procedure': 'الإجراء', 'related': 'مسألة مرتبطة'}


@dataclass(frozen=True)
class Issue:
    key: str
    area: str                      # the everyday area (situations.AREAS key) the issue belongs to
    question: str                  # the legal question, in plain Arabic
    triggers: str                  # everyday descriptions (regex on normalized text)
    laws: tuple = ()               # title fragments of the law that governs it
    query: str | None = None       # the wording of the governing rule, for the search
    expect: str | None = None      # the retrieved article must contain this (normalized)
    with_: tuple = ()              # (issue key, relation)
    missing: str | None = None     # the governing text when it is not in the database
    requires: str | None = None    # a second pattern that must also match (both a defect and a purchase)


_FIRED = r'(فصلوني|فصلني|فصلتني|فنشوني|طردوني|طردني|استغنوا عني|ما بدنا اياك|ما بدهم اياني|سرحوني|انهوا عقدي|انهاء عقدي|مفصول)'
ISSUES = [
    # ---- labour -----------------------------------------------------------------------------------------------------
    Issue('notice', 'dismissal', 'هل يلزم إشعار مسبق لإنهاء عقد العمل، وما مدته؟',
          rf'({_FIRED[1:-1]}|بدون انذار|بدون اشعار|بلا انذار|ما انذروني|بدي استقيل|بدي اترك الشغل|استقلت|استقيل)',
          LABOR, 'اشعار الطرف الاخر خطيا برغبته في انهاء العقد قبل شهر واحد', r'اشعار الطرف الاخر'),
    Issue('arbitrary_dismissal', 'dismissal', 'متى يكون الفصل تعسفياً وما الذي يترتب عليه؟',
          rf'({_FIRED[1:-1]}|تعسف)', LABOR,
          'الفصل كان تعسفيا ومخالفا لاحكام هذا القانون اعاده العامل الى عمله او بدفع تعويض', r'تعسفي',
          with_=(('dismissal_cases', 'exception'), ('notice', 'related'))),
    Issue('dismissal_cases', 'dismissal', 'في أي حالات يجوز فصل العامل دون إشعار؟',
          r'(بسبب الغياب|غبت|تغيبت|غلطت|خطا|سكران|زورت|ضربت زميل|افشيت|بدون اشعار بسبب)', LABOR,
          'لصاحب العمل فصل العامل دون اشعار في اي من الحالات التاليه', r'فصل العامل دون اشعار',
          requires=r'(العمل|شغل|فصل|عامل|موظف|المدير|الشركه)'),
    Issue('resignation', 'dismissal', 'متى يحق للعامل أن يترك العمل دون إشعار؟',
          r'(بدي استقيل|استقلت|استقيل|بدي اترك الشغل|اترك الشغل|اترك العمل|تركت الشغل|بدي اطلع من الشغل|انا اللي بدي اترك)', LABOR,
          'يحق للعامل ان يترك العمل دون اشعار صاحب العمل', r'يترك العمل', with_=(('notice', 'general_rule'),)),
    Issue('probation', 'dismissal', 'ما أحكام العامل قيد التجربة؟', r'(تحت التجربه|قيد التجربه|فتره تجربه|فتره التجربه|مده التجربه|عالتجربه)',
          LABOR, 'استخدام العامل قيد التجربه للتحقق من كفاءته مده التجربه ثلاثه اشهر', r'قيد التجربه'),
    Issue('end_of_service', 'dismissal', 'هل يستحق العامل مكافأة نهاية خدمة؟', r'(نهايه الخدمه|نهايه خدمه|مكافاه|مكافئه|تعويض نهايه)',
          LABOR, 'مكافاه نهايه الخدمه بمعدل اجر شهر عن كل سنه من خدمته', r'نهايه الخدمه'),
    Issue('service_certificate', 'dismissal', 'هل يمكن للعامل طلب شهادة خدمة عند انتهاء عمله؟',
          r'(شهاده (?:خدمه|الخبره|خبره)|شهاده الخدمه)', LABOR,
          'على صاحب العمل ان يعطي للعامل عند انتهاء خدمته بناء على طلبه شهادة خدمة', r'شهاده خدمه',
          requires=r'(العمل|شغل|شركه|المدير|صاحب العمل|عامل|موظف)'),
    Issue('wage_payment', 'wages', 'متى يجب دفع الأجر؟',
          # Pay for employment only: «ما دفعولي» alone is also a client who did not pay a freelancer.
          r'(ما قبضت|ما عطوني راتب|راتبي متاخر|معاشي|راتبي|رواتب|اجري|اجرتي)', LABOR,
          'يدفع الاجر وبدل العمل الاضافي خلال مده لا تزيد على سبعه ايام من تاريخ استحقاقه', r'سبعه ايام'),
    Issue('wage_deduction', 'wages', 'متى يجوز الحسم من أجر العامل؟', r'(خصم|خصموا|خصملي|حسم|حسموا|قصوا من|نقصوا من راتبي|نقصولي)',
          LABOR, 'لا يجوز حسم اي مبلغ من اجر العامل الا في الحالات التاليه', r'حسم'),
    Issue('minimum_wage', 'wages', 'ما جزاء دفع أجر أقل من الحد الأدنى؟', r'(الحد الادني|اقل من الحد|تحت الحد الادني)',
          LABOR, 'يدفع فيها الى عامل اجرا يقل عن الحد الادني للاجور', r'الحد الادني للاجور'),
    Issue('overtime', 'working_conditions', 'كيف يُحسب أجر العمل الإضافي؟',
          r'(ساعات زياده|ساعات اضافيه|اضافي|اوفرتايم|بعد الدوام|بيوم العطله|يوم عطلتي|بالعطله الرسميه)', LABOR,
          'يتقاضي العامل عن ساعه العمل الاضافيه اجرا لا يقل عن', r'الاضافي'),
    Issue('annual_leave_days', 'annual_leave', 'كم يوماً يستحق العامل إجازة سنوية؟',
          r'(اجاز\S*\s+(?:ال)?سنوي\S*|عطله سنويه|كم يوم اجازه|قديش اجازتي|قديش الاجازه)', LABOR,
          'لكل عامل الحق باجازه سنويه باجر كامل لمده اربعه عشر يوما', r'اربعه عشر يوما', with_=(('leave_waiver', 'condition'),)),
    Issue('leave_waiver', 'annual_leave', 'هل يصح تنازل العامل عن إجازته السنوية؟',
          r'(تنازل|متنازل|اتنازل|بدل اجازه|بدل الاجازه|مقابل مصاري.{0,20}اجاز|اجاز.{0,30}مقابل مصاري)', LABOR,
          'يعتبر باطلا كل اتفاق يقضي بتنازل العامل عن اجازته السنويه', r'باطلا'),
    Issue('maternity', 'working_conditions', 'ما مدة إجازة الأمومة وأجرها؟', r'(امومه|حامل|ولاده|الوضع|وضعت|خلفت|ولدت)',
          LABOR, 'للمراه العامله الحق في الحصول على اجازه امومه باجر كامل', r'امومه'),
    Issue('injury_insurance', 'work_injury', 'ما الذي يشمله تأمين إصابات العمل؟',
          r'(انصبت|انصاب|تصاوبت|اصابه عمل|اصابه بالشغل|حادث بالشغل|حادث عمل|اصبت بالشغل|اصبت بالعمل)', SOCIAL_SECURITY,
          'تشمل خدمات تامين اصابات العمل العنايه الطبيه', r'اصابات العمل'),
    Issue('injury_trainee', 'work_injury', 'هل يشمل تأمين إصابات العمل المتدربين؟', r'(متدرب|بتدرب|تدريب)', SOCIAL_SECURITY,
          'المتدربين على العمل الذين لم يكملوا ست عشره سنه', r'المتدربين',
          requires=r'(انصبت|انصاب|تصاوبت|اصابه|اصبت|حادث|انكسر|انجرح)'),
    # ---- contracts and sale ---------------------------------------------------------------------------------------
    Issue('earnest', 'contract', 'ما حكم العربون إذا عدل أحد الطرفين عن العقد؟', r'(عربون|العربون|دفعه اولي.{0,20}غيرت رايي)',
          CIVIL, 'دفع العربون وقت ابرام العقد يفيد ان لكل من المتعاقدين الحق في العدول عنه', r'العربون'),
    Issue('contract_performance', 'contract', 'هل يلزم الطرف الآخر بتنفيذ ما اتفقتما عليه؟',
          r'(ما التزم|خالف الاتفاق|ما نفذ|اخل بالاتفاق|اخل بالعقد|ما سلم|تاخر بالتسليم|ما خلص الشغل|خالف العقد|ما وفي)', CIVIL,
          'يجب تنفيذ العقد طبقا لما اشتمل عليه وبطريقه تتفق مع ما يوجبه حسن النيه', r'تنفيذ العقد',
          with_=(('rescission', 'remedy'),)),
    Issue('rescission', 'contract', 'متى يجوز فسخ العقد لعدم التنفيذ؟', r'(فسخ|افسخ|الغي العقد|الغاء العقد|الغاء الاتفاق|بدي اطلع من العقد)',
          CIVIL, 'اذا لم يوف احد العاقدين بما وجب عليه بالعقد جاز للعاقد الاخر بعد اعذاره المدين ان يطالب بتنفيذ العقد او فسخه', r'فسخه'),
    Issue('hidden_defect', 'consumer', 'هل يحق فسخ البيع لعيب قديم في المبيع؟', r'(عيب|معيوب|معيوبه|خربت|خرب|عطلت|تعطلت|مضروب)',
          CIVIL, 'خيار العيب يثبت حق فسخ العقد بخيار العيب العيب قديما', r'خيار العيب',
          with_=(('consumer_defect', 'special_rule'),), requires=r'(اشتريت|شريت|الشرا|بعد ما اشتريت|البايع|البائع|التاجر|المحل|سياره مستعمله)'),
    Issue('consumer_defect', 'consumer', 'ما التزام البائع إذا كانت السلعة معيبة؟', r'(عيب|معيوب|معيوبه|خربت|خرب|عطلت|تعطلت|مضروب|غلط|مش زي الصوره)',
          CONSUMER, 'يلتزم المزود في حال كانت السلعه معيبه بارجاعها ورد ثمنها', r'معيبه',
          with_=(('hidden_defect', 'general_rule'),), requires=r'(اشتريت|شريت|الشرا|طلبت|اونلاين|البايع|البائع|التاجر|المحل)'),
    Issue('debtor_unable', 'debt', 'ما الذي قد يترتب على مدين لا يستطيع السداد؟',
          r'(ما بقدر ادفع|ما بقدر اسدد|مش قادر ادفع|مش قادر اسدد|ما معي ادفع|عاجز عن السداد|بحبسوني|بنحبس|منع سفر)', EXECUTION,
          'يجوز للدائن ان يطلب حبس مدينه اذا لم يسدد الدين او يعرض تسويه تتناسب ومقدرته الماليه', r'حبس مدينه',
          requires=r'(دين(?!ار)|مديون|مدين|دائن|قرض|استلف|سلفت|سلفه|اسدد|السداد)'),
    Issue('cheque_no_funds', 'cheque', 'ما حكم إصدار شيك ليس له رصيد؟', r'(شيك|(?<!\S)(?:ال)?شك(?!\S))', COMMERCE,
          'لا يجوز اصدار شيك ما لم يكن للساحب لدى المسحوب عليه نقود يستطيع التصرف فيها', r'اصدار شيك',
          requires=r'(رصيد|راجع|رجع|ما انصرف|ما صرف|مرتجع)'),
    # ---- crimes -----------------------------------------------------------------------------------------------------
    Issue('theft', 'theft_fraud', 'ما هي السرقة في القانون؟', r'(سرق|سرقه|سرقوا|حرامي|نشل|نشلوا)', PENAL,
          'السرقه هي اخذ مال الغير المنقول دون رضاه', r'اخذ مال الغير'),
    Issue('fraud', 'theft_fraud', 'ما هو الاحتيال في القانون؟',
          r'(نصب علي|نصبوا|نصاب|احتال|احتيال|ضحك علي|خدعني|اخد مني مصاري على اساس|اخذ مني مصاري على اساس|وما بعتلي)', PENAL,
          'كل من حمل الغير على تسليمه مالا منقولا او غير منقول فاستولى عليه احتيالا باستعمال طرق احتياليه', r'احتيال'),
    Issue('threat_weapon', 'threats', 'ما عقوبة التهديد بالسلاح؟', r'(سلاح|مسدس|سكين|شبريه|موس|فرد|بارود|بالسلاح)', PENAL,
          'من هدد اخر بشهر السلاح عليه', r'بشهر السلاح', requires=r'(هدد|تهديد|يهدد|بهدد|شهر)'),
    Issue('assault_injury', 'assault', 'ما عقوبة الإيذاء بحسب مدة التعطيل؟', r'(ضربني|ضربوني|ضربته|انضربت|اعتدى|ايذاء|جرحني|خبطني)',
          PENAL, 'اذا لم ينجم عن الافعال المبينه مرض او تعطيل عن العمل مدته لم تزد على العشرين يوما', r'تعطيل',
          with_=(('self_defence', 'exception'),)),
    Issue('self_defence', 'assault', 'متى يُعد الفعل دفاعاً مشروعاً؟',
          r'(دافعت عن حالي|دافعت عن نفسي|دفاع عن النفس|دفاعا عن|هجم علي|كان بدو يضربني|بدو يقتلني|ضربته لانه)', PENAL,
          'تعد الافعال الاتيه دفاعا مشروعا فعل من يقتل غيره او يصيبه دفاعا عن نفسه', r'دفاعا مشروعا'),
    Issue('defamation_forms', 'defamation', 'متى يكون الذم أو القدح معاقباً عليه؟', r'(شتمني|سبني|ذم|قدح|تحقير|فضحني|تشهير|بوست عني|سمعتي)',
          PENAL, 'لكي يستلزم الذم او القدح العقاب يشترط فيه ان يقع على صوره من الصور الاتيه', r'الذم او القدح'),
    # ---- governed by texts we do not hold -------------------------------------------------------------------------
    Issue('online_offence', 'defamation', 'ما حكم الإساءة أو التهديد عبر الإنترنت ووسائل التواصل؟',
          r'(فيسبوك|فيس بوك|انستغرام|انستا|واتس|تيك توك|تويتر|سوشال|سوشيال|اونلاين|عالنت|على النت|بوست|ستوري|رساله على)',
          missing='قانون الجرائم الإلكترونية', requires=r'(شتم|سب|ذم|قدح|فضح|هدد|تهديد|ابتز|تشهير|بوست عني|نشر صور|نشر عني)'),
    Issue('custody', 'personal_status', 'من له حق الحضانة ولأي سن؟', r'(حضان|حاضن|حضانه)', missing='قانون الأحوال الشخصية'),
    Issue('inheritance', 'personal_status', 'كيف تُقسم التركة؟', r'(ورث|ورثه|الورثه|ميراث|تركه|توفي|توفى|مات ابوي|ماتت امي)',
          missing='قانون الأحوال الشخصية', requires=r'(ورث|ميراث|تركه|بتنقسم|نقسم|حصه|حصتي)'),
    Issue('alimony', 'personal_status', 'ما أحكام النفقة؟', r'(نفقه|مصروف الولاد|مصروف الاولاد)', missing='قانون الأحوال الشخصية'),
    Issue('medical_error', 'medical', 'ما المسؤولية عن الخطأ الطبي؟',
          r'(خطا طبي|غلط طبي|غلط بالتشخيص|خطا بالتشخيص|الدكتور غلط|الطبيب غلط|العمليه خربت|بعد العمليه|اهمال طبي|المستشفي غلط)',
          missing='قانون المسؤولية الطبية والصحية'),
    Issue('rent_increase', 'tenancy_eviction', 'هل يجوز للمؤجر رفع الأجرة أو إخلاء المستأجر؟',
          r'(يرفع الاجار|رفع الاجار|زياده الاجره|يزيد الاجار|بدو يطلعني|يخليني|اخلاء)', missing='قانون المالكين والمستأجرين'),
]
BY_KEY = {i.key: i for i in ISSUES}


def _forms(text: str) -> str:
    return ' '.join({normalize(text), normalize(restate(text))})


# A follow-up that asks about the opposite case («طيب وإذا صار العكس؟») of an issue: the reverse issue is added.
REVERSE = {'notice': 'resignation', 'arbitrary_dismissal': 'resignation', 'resignation': 'arbitrary_dismissal',
           'theft': 'self_defence', 'assault_injury': 'self_defence'}
_REVERSE_ASK = re.compile(r'(العكس|بالعكس|الطرف الثاني|لو انا اللي|اذا انا اللي|وانا اللي)')


def detect(question: str, context: list[str] | None = None) -> list[dict]:
    """The issues the conversation raises, in catalogue order: those of the question, then those of the earlier messages
    it continues (marked from_context). A request for the opposite case adds the reverse issue."""
    found, keys = [], set()

    def scan(text, from_context):
        forms = _forms(text)
        for i in ISSUES:
            if i.key in keys or not re.search(i.triggers, forms) or (i.requires and not re.search(i.requires, forms)):
                continue
            keys.add(i.key)
            found.append({'key': i.key, 'from_context': from_context})
    scan(question, False)
    if context:
        scan(' '.join(context) + ' ' + question, True)
        if _REVERSE_ASK.search(normalize(question)):
            for k in [f['key'] for f in found if f['from_context']]:
                rev = REVERSE.get(k)
                if rev and rev not in keys:
                    keys.add(rev)
                    found.insert(0, {'key': rev, 'from_context': False, 'reverse_of': k})
    # Related issues retrieved together (a right and its remedy, a rule and the condition that limits it). An exception
    # is retrieved only when the facts point to it (self-defence when the asker says they defended themselves): for the
    # victim of an assault it is noise. When both are found, the relation is recorded.
    for f in list(found):
        for other, relation in BY_KEY[f['key']].with_:
            if other in keys:
                g = next(x for x in found if x['key'] == other)
                if not g.get('related_to'):
                    g.update(related_to=f['key'], relation=relation)
            elif relation != 'exception' and not BY_KEY[other].requires:
                keys.add(other)
                found.append({'key': other, 'from_context': f['from_context'], 'related_to': f['key'], 'relation': relation})
    return found


# Areas whose governing regime excludes the issues of another: a civil servant's leave and dismissal are governed by the
# civil-service bylaw, not the labour law.
EXCLUDES = {'civil_service': {'dismissal', 'wages', 'annual_leave', 'working_conditions'}}
# Areas the issues may not overrule: a specialised regime the words point to (a civil servant, a prize's tax), or a
# missing law that must be said rather than answered from another law.
FIXED_AREAS = {'civil_service', 'prize_tax', 'personal_status', 'tenancy_eviction'}


def for_area(issues: list[dict], area_key: str | None) -> list[dict]:
    """The issues that apply under the area's regime."""
    skip = EXCLUDES.get(area_key or '', set())
    return [i for i in issues if BY_KEY[i['key']].area not in skip]


def primary_area(issues: list[dict]) -> str | None:
    """The everyday area of the first issue the question itself raises."""
    own = [i for i in issues if not i.get('from_context') and not i.get('related_to')]
    return BY_KEY[(own or issues)[0]['key']].area if issues else None


# The articles found for each issue's rule, per database file: the same for every question while the database is open
# (an issue's search does not depend on the user's words). Bounded by the catalogue's size.
_CACHE: dict[tuple, list] = {}


def retrieve_issues(con, issues: list[dict], retrieve, scope_of, evidence_status=None, cache=None) -> list[dict]:
    """Search each issue in its own law; keep the best article whose text matches the issue's rule. Returns the issues
    with status ('found', 'not_indexed' when the governing text is missing, 'no_rule_found') and the hits found."""
    cache = _CACHE if cache is None else cache
    try:
        dbfile = con.execute('PRAGMA database_list').fetchone()[2] if con is not None else None
    except Exception:  # noqa: BLE001 - a test double
        dbfile = id(con)
    out = []
    for f in issues:
        i = BY_KEY[f['key']]
        rec = {**f, 'question': i.question, 'area': i.area, 'missing_law': i.missing, 'hits': [],
               'relation_label': RELATION_LABEL.get(f.get('relation')) if f.get('relation') else None}
        if i.missing or not i.query:
            rec['status'] = 'not_indexed' if i.missing else 'no_rule_found'
            out.append(rec)
            continue
        scope = scope_of(i.laws)
        key = (dbfile, i.query, tuple(scope))
        if key not in cache:
            cache[key] = retrieve(con, i.query, page=1, page_size=5, scope_ids=scope)['hits'] if scope else []
        good = [h for h in cache[key] if (not evidence_status or evidence_status(h))
                and re.search(i.expect, normalize(h['article']['text']))][:1]
        rec['status'] = 'found' if good else 'no_rule_found'
        rec['hits'] = good
        out.append(rec)
    return out


def payload(found: list[dict]) -> list[dict]:
    """What the user sees: each issue, how it relates to the others, and the article found (no search terms)."""
    return [{'key': f['key'], 'question': f['question'], 'status': f['status'], 'sources': [h['id'] for h in f['hits']],
             'missing_law': f['missing_law'], 'from_context': f['from_context'], 'related_to': f.get('related_to'),
             'relation': f.get('relation'), 'relation_label': f.get('relation_label'), 'reverse_of': f.get('reverse_of')}
            for f in found]


def model_note(found: list[dict], parts: list[str]) -> str:
    """Tells the model which legal issues the conversation raises, how they relate, and which part of the message each
    question is, so it answers each one and does not answer an issue whose governing text is missing from another law."""
    lines = []
    if parts:
        lines.append('الرسالة تتضمن أكثر من سؤال؛ أجب عن كل منها على حدة: ' + ' | '.join(f'{n}) {p}' for n, p in enumerate(parts, 1)))
    if found:
        lines.append('المسائل القانونية التي يثيرها الموقف:')
        for f in found:
            state = {'found': 'وُجد نص بين المصادر', 'not_indexed': f"يحكمها «{f['missing_law']}» وهو غير متاح بين المصادر",
                     'no_rule_found': 'لم يوجد نص'}[f['status']]
            rel = f" ({f['relation_label']} للمسألة السابقة)" if f.get('relation_label') else ''
            lines.append(f"- {f['question']}{rel}: {state}")
        if any(f['status'] == 'not_indexed' for f in found):
            lines.append('لا تجب عن مسألة نصها غير متاح من قانون آخر؛ قل إن نصها غير متاح.')
        if any(f.get('relation') == 'exception' for f in found):
            lines.append('إن كان في المصادر استثناء أو شرط يقيّد القاعدة فاذكره مع القاعدة.')
    return '(' + '\n'.join(lines) + ')' if lines else ''


MISSING_ISSUE_NOTICE = 'جزء من موقفك ({questions}) يحكمه {laws}، وهو غير موجود في قاعدة بياناتنا؛ لم نُجب عن هذا الجزء من قوانين أخرى.'


CLASSIFY_PROMPT = (
    'You map a person\'s description of their situation (Arabic, often Jordanian dialect) to legal issues. Choose only '
    'from the numbered list. Return JSON {"issues": [numbers]}: every issue the situation raises, best first, at most 4; '
    'an empty list when none applies. Do not answer the question and do not add issues that are not in the list.')


def classify_with_model(classify, question: str, context: list[str] | None = None) -> list[str]:
    """Issue keys a model picks from the catalogue for a description the patterns do not recognise. `classify(system,
    user) -> dict` is the provider's JSON call. Only numbers of the list are accepted; anything else is ignored, and
    every issue picked is still searched in its own law and verified on the article like a pattern match."""
    listing = '\n'.join(f'{n}. {i.question}' for n, i in enumerate(ISSUES, 1))
    text = question if not context else f"{question}\n(previous messages: {' | '.join(context)})"
    try:
        raw = classify(CLASSIFY_PROMPT, f'{listing}\n\nSituation: {text}')
    except Exception:  # noqa: BLE001 - understanding by model is optional; the patterns stand alone
        return []
    picked = raw.get('issues') if isinstance(raw, dict) else None
    if not isinstance(picked, list):
        return []
    out = []
    for n in picked[:4]:
        if isinstance(n, int) and 1 <= n <= len(ISSUES) and ISSUES[n - 1].key not in out:
            out.append(ISSUES[n - 1].key)
    return out

"""Checks that keep each claim tied to the article that says it, and keep OCR misreadings out of answers."""
import os
import unittest

from pipeline.arabic import index_text, normalize
from pipeline.intelligence import _content, _idf, _support, _weighted_support, authorities_in, complaint_rule_reversed, payment_default_unsupported, garbled_ratios, numbers_in, reversed_conditions, sanitize_answer
from pipeline.situations import NEWER_LAW_NOTICE, detect_area

LEAVE = 'يستحق العامل اجازة سنوية باجر كامل مدتها اربعة عشر يوما عن كل سنة خدمة'
WAGES = 'تقدم دعوى الاجور الى سلطة الاجور خلال ستة اشهر من تاريخ استحقاق الاجر'
INJURY = 'تعويض يساوي اجر الف ومئتي يوم عمل على ان لا يتجاوز التعويض خمسة الاف دينار ولا يقل عن الفي دينار'
OCR_SHARE = 'في حال تاخر المنشاة عن اشعار المؤسسة تتحمل ما نسبته (9/619) من تكاليف العناية الطبية'


def evidence(*texts):
    return [{'ref': i, 'id': 100 + i, 'text': t, 'title': 'قانون العمل'} for i, t in enumerate(texts, 1)]


def answer(*claims):
    return {'claims': [{'text': t, 'citations': c, 'kind': k} for t, c, k in claims], 'questions': [], 'insufficient_evidence': False}


class NumberTests(unittest.TestCase):
    def test_compound_number_is_one_value(self):
        self.assertEqual(numbers_in(INJURY), {1200, 5000, 2000})

    def test_parts_of_a_compound_do_not_support_a_claim(self):
        out, rep = sanitize_answer(answer(('يستحق تعويضاً لا يقل عن ألف دينار', [1], 'right')), evidence(INJURY))
        self.assertEqual(out['claims'], [])
        self.assertEqual(rep['dropped'][0]['reason'], 'number_not_in_source')

    def test_simple_compounds_still_read(self):
        self.assertEqual(numbers_in('أربعة عشر يوماً'), {14})
        self.assertEqual(numbers_in('مائة وخمسين دينارا'), {150})

    def test_misread_share_is_not_stated(self):
        out, rep = sanitize_answer(answer(('تتحمل المنشأة نسبة (9/619) من تكاليف العناية الطبية', [1], 'rule')), evidence(OCR_SHARE))
        self.assertEqual(out['claims'], [])
        self.assertEqual(rep['dropped'][0]['reason'], 'garbled_number_in_source')

    def test_real_shares_dates_and_law_numbers_are_kept(self):
        for text in ('ثلاثة أرباع (3/4) من الأجر', 'حتى 31/12', 'في 1/1/2024', 'القانون رقم 8/1996', 'خلال 60 يوماً'):
            self.assertEqual(garbled_ratios(text), [], text)
        self.assertEqual(garbled_ratios('بدل يعادل (ه٠961) من أجره'), ['ه٠961'])


class ArticleAttributionTests(unittest.TestCase):
    def test_claim_moves_to_the_article_that_says_it(self):
        out, rep = sanitize_answer(answer(('يحق لك إجازة سنوية بأجر كامل مدتها أربعة عشر يوماً عن كل سنة خدمة', [2], 'right')),
                                   evidence(LEAVE, WAGES))
        self.assertEqual(out['claims'][0]['citations'][0], 101)
        self.assertEqual(rep['citations_reattributed'], 1)

    def test_invented_court_is_dropped(self):
        out, rep = sanitize_answer(answer(('تقدم دعوى الأجور إلى محكمة الصلح خلال ستة أشهر', [1], 'where')), evidence(WAGES))
        self.assertEqual(out['claims'], [])
        self.assertEqual(rep['dropped'][0]['reason'], 'authority_not_in_source')

    def test_court_named_in_the_source_is_kept(self):
        out, _ = sanitize_answer(answer(('تقدم دعوى الأجور إلى سلطة الأجور خلال ستة أشهر من تاريخ استحقاق الأجر', [1], 'step')),
                                 evidence(WAGES))
        self.assertEqual(len(out['claims']), 1)
        self.assertIn(('سلطه', 'اجور'), authorities_in(WAGES))


class OcrTextTests(unittest.TestCase):
    def test_pdf_fill_glyph_does_not_split_words(self):
        self.assertEqual(normalize('يسѧѧتحق الموظѧѧف إجѧѧازة'), normalize('يستحق الموظف إجازة'))
        self.assertEqual(index_text('الموظѧѧف'), index_text('الموظف'))

    def test_civil_service_answers_warn_that_newer_bylaws_exist(self):
        self.assertIn('رقم 33 لسنة 2024', NEWER_LAW_NOTICE['civil_service'])


# Penal Code art. 334 as stored (OCR text, two paragraphs).
ASSAULT_334 = ('- 1إذا لم ينجم عن الأفعال المبينة في المادة السابقة أي مرض او تعطيل عن العمل او نجم عنها\n'
               'مرض او تعطيل ولكن مدته لم تزد على العشرين يوما عوقب الفاعل بالحبس مدة لا تزيد على سنة\n'
               'او بغرامة لا تزيد على مائة دينار او بكلتا هاتين العقوبتين.\n'
               '- 2اذا لم ينجم عن الأفعال المبينة في المادة السابقة مرض أو تعطيل عن العمل تزيد مدته على\n'
               'عشرة أيام ؛ فلا يجوز تعقب الدعوى بدون شكوى المتضرر كتابة او شفهيا')
ASSAULT_333 = 'كل من أقدم قصدا على ضرب شخص نجم عنه مرض أو تعطيل عن العمل مدة تزيد على عشرين يوما عوقب بالحبس من ثلاثة أشهر الى ثلاث سنوات.'


class ConditionTests(unittest.TestCase):
    def test_reversed_complaint_condition_is_caught(self):
        for claim in ('إذا كان الإيذاء قد أدى إلى مرض يستمر أكثر من عشرة أيام، لا يجوز متابعة الدعوى إلا بشكوى المتضرر.',
                      'تُعقّب جريمة الضرب التي تُحدث تعطيلاً تزيد مدته على عشرة أيام ولا يجوز متابعة الدعوى دون شكوى.'):
            self.assertEqual(reversed_conditions(claim, [ASSAULT_334]), [10], claim)

    def test_correct_complaint_condition_is_kept(self):
        for claim in ('إذا لم ينجم عن الضرب تعطيل عن العمل تزيد مدته على عشرة أيام فلا تلاحق الدعوى إلا بشكوى المتضرر.',
                      'في حال عدم حدوث مرض أو تعطيل يزيد عن عشرة أيام، لا يجوز متابعة الدعوى إلا بشكوى.',
                      'إذا كانت مدة التعطيل عشرة أيام أو أقل فلا تلاحق الدعوى إلا بشكوى.',
                      'إذا لم تزد مدة التعطيل على عشرين يوماً يعاقب الفاعل بالحبس مدة لا تزيد على سنة.'):
            self.assertEqual(reversed_conditions(claim, [ASSAULT_334]), [], claim)

    def test_injury_duration_goes_with_its_own_penalty(self):
        self.assertEqual(reversed_conditions('إذا زاد التعطيل على عشرين يوماً يعاقب بالحبس مدة لا تزيد على سنة', [ASSAULT_334]), [20])
        self.assertEqual(reversed_conditions('إذا زاد التعطيل على عشرين يوماً يعاقب بالحبس من ثلاثة أشهر إلى ثلاث سنوات', [ASSAULT_333]), [])
        self.assertEqual(reversed_conditions('إذا لم يزد التعطيل على عشرين يوماً يعاقب بالحبس من ثلاثة أشهر إلى ثلاث سنوات', [ASSAULT_333]), [20])


class ComplaintRuleTests(unittest.TestCase):
    def test_short_injury_prosecuted_without_complaint_is_caught(self):
        for claim in ('في حال كانت الإصابة لا تتجاوز عشرة أيام من التعطيل، يمكن للسلطات ملاحقة الجاني دون الحاجة إلى شكوى.',
                      'في حالة التعطيل عن العمل الذي لا يتجاوز عشرة أيام يمكن للمتضرر تقديم الشكوى طواعيةً دون شرط قانوني خاص.'):
            self.assertEqual(complaint_rule_reversed(claim, [ASSAULT_334]), [10], claim)

    def test_both_correct_readings_are_kept(self):
        for claim in ('إذا لم تتجاوز مدة التعطيل عشرة أيام فلا تجوز ملاحقة الجاني إلا بشكوى المتضرر.',
                      'إذا لم ينتج عن الضرب تعطيل عن العمل يزيد عن عشرة أيام فإن ملاحقة الجاني تعتمد على شكوى المتضرر.',
                      'إذا زاد التعطيل عن العمل على عشرة أيام تلاحق النيابة الجاني دون الحاجة إلى شكوى.'):
            self.assertEqual(complaint_rule_reversed(claim, [ASSAULT_334]), [], claim)


RENT_UNITS = ('اذا عقد الايجار على شيء معين باجرة اجمالية وذكر عدد وحداته دون بيان اجرة كل وحدة منها فظهرت وحداته ازيد او '
              'انقص كانت الاجرة هي المسماة في العقد وفي حالة النقصان للمستاجر الخيار في فسخ العقد')
RENT_DUE = ('اذا لم يبين في العقد ميعاد دفع الاجرة استحقت الاجرة المحددة للمنفعة بصورة مطلقة بعد استيفاء المنفعة')


class PaymentDefaultTests(unittest.TestCase):
    def test_unpaid_rent_claim_needs_a_source_about_paying_rent(self):
        claim = 'يمكن للمؤجر فسخ عقد الإيجار إذا تخلف المستأجر عن دفع الأجرة لعدة أشهر.'
        self.assertTrue(payment_default_unsupported(claim, [RENT_UNITS]))
        self.assertFalse(payment_default_unsupported(claim, [RENT_DUE]))
        out, rep = sanitize_answer(answer((claim, [1], 'right')), evidence(RENT_UNITS, RENT_DUE))
        self.assertTrue(all(101 not in c['citations'] for c in out['claims']))

    def test_claims_not_about_default_are_untouched(self):
        self.assertFalse(payment_default_unsupported('ينتهي الإيجار بانتهاء المدة المحددة في العقد', [RENT_UNITS]))


class RentCitationTests(unittest.TestCase):
    def test_words_every_source_shares_weigh_less_than_the_claims_own_condition(self):
        sources = {i: _content(t) for i, t in enumerate((
            'عقد الايجار للمستاجر فسخ العقد اذا ظهرت وحدات الماجور انقص', 'المستاجر يلتزم بالاجرة في عقد الايجار',
            'للمستاجر فسخ عقد الايجار اذا هلك الماجور', 'على المؤجر تسليم الماجور للمستاجر بموجب عقد الايجار'))}
        claim = _content('للمؤجر فسخ عقد الإيجار إذا تخلف المستأجر عن دفع الأجرة')
        idf = _idf(sources)
        self.assertGreater(_support(claim, sources[0]), 0.5)           # plain overlap looks supported
        self.assertLess(_weighted_support(claim, sources[0], idf), 0.5)  # the condition (تخلف عن دفع) is not there


@unittest.skipUnless(os.getenv('LAW_TEST_RECOVERED_DB'), 'recovered corpus path not supplied')
class RentCitationCorpusTests(unittest.TestCase):
    """On the real retrieval for «the tenant has not paid rent for four months»: the Civil Code has no article on evicting
    for unpaid rent (that is the landlord-tenant law), so a claim saying so is not pinned on the unit-count article."""
    def setUp(self):
        from pipeline import db
        self.con = db.connect_ro(os.environ['LAW_TEST_RECOVERED_DB'])

    def tearDown(self):
        self.con.close()

    def evidence(self):
        from pipeline.intelligence import _retrieve_situation, build_context, evidence_status
        q = 'المستأجر ما دفع الأجرة من أربع شهور، كيف بطلعه من البيت؟'
        ret = _retrieve_situation(self.con, q, detect_area(q), 20)
        ev, _ = build_context([h for h in ret['hits'] if evidence_status(h)], budget_chars=7000, max_items=16,
                              concepts=ret.get('concepts') or None)
        return ev

    def test_rent_default_claim_on_the_unit_count_article_is_dropped(self):
        ev = self.evidence()
        units = next((e for e in ev if 'عدد وحداته' in e['text']), None)
        if units is None:
            self.skipTest('unit-count article not retrieved')
        raw = answer(('يمكن للمؤجر فسخ عقد الإيجار إذا تخلف المستأجر عن دفع الأجرة لعدة أشهر.', [units['ref']], 'right'))
        out, rep = sanitize_answer(raw, ev, self.con)
        self.assertEqual(out['claims'], [])

    def test_claim_saying_what_its_article_says_is_kept(self):
        ev = self.evidence()
        after = next((e for e in ev if 'اجر المثل' in e['text']), None)
        if after is None:
            self.skipTest('after-expiry article not retrieved')
        raw = answer(('إذا استعمل المستأجر المأجور بدون حق بعد انقضاء مدة الإيجار يلزمه أجر المثل ويضمن الضرر.', [after['ref']], 'right'))
        out, _ = sanitize_answer(raw, ev, self.con)
        self.assertEqual(len(out['claims']), 1)


class MissingLawDetectionTests(unittest.TestCase):
    def test_personal_status_questions_in_dialect(self):
        for q in ('بدي أتطلق من زوجي كيف؟', 'زوجي ما بصرف على البيت', 'مرتي تركت البيت', 'أبوي مات وما في وصية',
                  'جوزي بدو يتجوز علي', 'بدي أشوف ولادي طليقتي مانعتني'):
            area = detect_area(q)
            self.assertEqual(area['key'], 'personal_status', q)
            self.assertTrue(area['missing'], q)

    def test_violence_by_a_spouse_is_still_assault(self):
        self.assertEqual(detect_area('زوجي ضربني')['key'], 'assault')

    def test_landlord_tenant_questions_get_the_missing_law_warning(self):
        for q in ('المالك رافض يرجعلي التأمين', 'الساكن عندي ما بدو يطلع', 'صاحب العمارة قطع عني المي'):
            self.assertEqual(detect_area(q)['key'], 'lease', q)
        # Rent increases, eviction and renewal are decided by the Landlord and Tenant Law itself, which is not in the
        # database: they are not answered from the Civil Code at all (tenancy_eviction, reported as a missing law).
        area = detect_area('صاحب البيت بدو يرفع الإيجار علي')
        self.assertEqual((area['key'], area['missing']), ('tenancy_eviction', True))
        self.assertIn('قانون المالكين والمستأجرين رقم 11 لسنة 1994', NEWER_LAW_NOTICE['lease'])

    def test_shop_complaint_stays_consumer(self):
        self.assertEqual(detect_area('صاحب المحل رافض يرجع التلفون')['key'], 'consumer')


if __name__ == '__main__':
    unittest.main()

"""Checks that keep each claim tied to the article that says it, and keep OCR misreadings out of answers."""
import json
import os
import unittest
from pathlib import Path

from pipeline.arabic import index_text, normalize
from pipeline.intelligence import _content, _idf, _support, _weighted_support, authorities_in, complaint_rule_reversed, optional_complaint_unsupported, payment_default_unsupported, garbled_ratios, numbers_in, reversed_conditions, sanitize_answer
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
    def test_high_overlap_is_not_a_verbatim_quote(self):
        from pipeline.intelligence import support_kind
        source = 'إذا كان الإشعار من طرف صاحب العمل فله أن يعفي العامل من العمل خلال مدته'
        claim = 'إذا كان الإشعار من صاحب العمل يجب أن يعفى العامل من العمل خلال مدته'
        self.assertNotEqual(support_kind(claim, [source]), 'quote')
        self.assertEqual(support_kind(source, [source]), 'quote')

    def test_permission_to_exempt_is_not_a_mandatory_exemption(self):
        src = 'إذا كان الإشعار من طرف صاحب العمل فله أن يعفي العامل من العمل خلال مدته وله أن يشغله'
        claim = 'إذا كان الإشعار من صاحب العمل يجب أن يعفى العامل من العمل خلال مدة الإشعار'
        out, report = sanitize_answer(answer((claim, [1], 'rule')), evidence(src))
        self.assertEqual(out['claims'], [])
        self.assertIn('mandatory_action_not_in_source', [x['reason'] for x in report['dropped']])

    def test_conditional_filing_is_not_an_order_to_sue(self):
        src = 'إذا تبين للمحكمة في دعوى أقامها العامل خلال ستين يوما أن الفصل كان تعسفيا جاز لها إصدار أمر'
        claim = 'يجب على العامل رفع دعوى خلال ستين يوما من تاريخ فصله'
        out, report = sanitize_answer(answer((claim, [1], 'step')), evidence(src))
        self.assertEqual(out['claims'], [])
        self.assertIn('mandatory_action_not_in_source', [x['reason'] for x in report['dropped']])

    def test_final_citations_are_rechecked_after_attribution(self):
        from pipeline.intelligence import revalidate_final_citations
        sources = evidence(LEAVE, WAGES)
        # Simulate a later ranking step replacing the source with one that lacks the stated duration.
        result = answer(('يحق للعامل إجازة سنوية مدتها أربعة عشر يوماً', [102], 'right'))
        report = {}
        checked = revalidate_final_citations(result, sources, None, '', report)
        self.assertEqual(checked['claims'], [])
        self.assertTrue(checked['insufficient_evidence'])
        self.assertEqual(report['final_citation_recheck_dropped'], 1)

    def test_final_citation_recheck_keeps_supported_claim(self):
        from pipeline.intelligence import revalidate_final_citations
        result = answer(('يحق للعامل إجازة سنوية مدتها أربعة عشر يوماً', [101], 'right'))
        checked = revalidate_final_citations(result, evidence(LEAVE, WAGES), None, '', {})
        self.assertEqual(checked['claims'][0]['citations'], [101])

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

    def evidence(self, q='المستأجر ما دفع الأجرة من أربع شهور، كيف بطلعه من البيت؟'):
        from pipeline.intelligence import _retrieve_situation, build_context, evidence_status
        ret = _retrieve_situation(self.con, q, detect_area(q), 20)
        ev, _ = build_context([h for h in ret['hits'] if evidence_status(h)], budget_chars=7000, max_items=16,
                              concepts=ret.get('concepts') or None)
        return ev

    def test_unpaid_rent_evidence_starts_with_when_rent_is_due(self):
        # Eviction is the landlord-tenant law's (answered as missing); the rent owed is the Civil Code's.
        self.assertEqual(detect_area('المستأجر ما دفع الأجرة، كيف بطلعه من البيت؟')['key'], 'tenancy_eviction')
        q = 'المستأجر ما دفع الأجرة من أربع شهور'
        self.assertEqual(detect_area(q)['key'], 'lease')
        self.assertTrue(any('ميعاد دفع الاجرة' in e['text'] for e in self.evidence(q)[:2]))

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


FIXTURES = Path(__file__).resolve().parent / 'fixtures'


class ClaimRegressionTests(unittest.TestCase):
    """Every claim from today's live answers, with the stored text of the articles it cites: the condition, payment-default
    and optional-complaint checks must flag exactly the claims hand-checked as wrong, and nothing else."""
    def test_verdicts_on_past_claims_do_not_change(self):
        data = json.loads((FIXTURES / 'claim_regression.json').read_text(encoding='utf-8'))
        changed = []
        for c in data['claims']:
            src = [data['articles'][str(i)] for i in c['cites']]
            flags = [n for n, fn in (('condition_reversed', lambda t, s: reversed_conditions(t, s) or complaint_rule_reversed(t, s)),
                                     ('payment_default', payment_default_unsupported),
                                     ('optional_complaint', optional_complaint_unsupported)) if fn(c['text'], src)]
            if flags != c['flags']:
                changed.append((c['scenario'], c['text'][:80], c['flags'], flags))
        self.assertGreaterEqual(len(data['claims']), 325)
        self.assertEqual(changed, [])


class OptionalComplaintTests(unittest.TestCase):
    def test_complaint_called_optional_needs_the_article_to_say_so(self):
        for claim in ('يمكن للمتضرر تقديم الشكوى طواعيةً دون شرط قانوني خاص.', 'تقديم الشكوى يبقى مستحباً لتوثيق الحادث.'):
            self.assertTrue(optional_complaint_unsupported(claim, [ASSAULT_334]), claim)
        self.assertFalse(optional_complaint_unsupported('للمجني عليه حق تقديم شكوى مكتوبة أو شفهية.', [ASSAULT_334]))


class DialectTests(unittest.TestCase):
    def rows(self, name):
        return [json.loads(l) for l in (FIXTURES / name).read_text(encoding='utf-8').splitlines() if l.strip()]

    def test_dialect_set_maps_to_its_area(self):
        for r in self.rows('unseen_dialect.jsonl'):
            self.assertEqual((detect_area(r['q']) or {}).get('key'), r['area'], r['q'])

    def test_held_out_set_does_not_regress(self):
        """Written after the vocabulary was widened and never used to tune it: 14 of 24 on 2026-12-13. An unrecognised
        question still gets a whole-corpus search; a wrong area is worse, so at most one may be misrouted."""
        rows = self.rows('heldout_dialect.jsonl')
        found = [(detect_area(r['q']) or {}).get('key') for r in rows]
        self.assertGreaterEqual(sum(f == r['area'] for f, r in zip(found, rows)), 14)
        self.assertLessEqual(sum(f not in (None, r['area']) for f, r in zip(found, rows)), 1)

    def test_threat_from_an_ex_spouse_is_a_threat(self):
        self.assertEqual(detect_area('طليقي بهددني انه رح ياخد الولاد بالقوة')['key'], 'threats')


class AbstentionTests(unittest.TestCase):
    def test_missing_law_and_insufficient_evidence_are_told_apart(self):
        from unittest.mock import patch
        from pipeline.intelligence import answer_question
        hit = {'id': 1, 'legislation': {'title': 'القانون المدني', 'status': 'unknown'},
               'article': {'label': 'مادة', 'kind': 'article', 'number': None, 'text': 'ينتهي الايجار بانتهاء المدة', 'verification': 'unverified'}}

        class Abstains:
            name, model, streams = 'fake', 'x', False

            def answer(self, q, ev, **k):
                return {'claims': [], 'questions': [], 'insufficient_evidence': True}
        out = {}
        for q in ('المستأجر ما دفع الأجرة', 'جاري ضربني'):
            with patch('pipeline.intelligence._retrieve_situation', return_value={'hits': [dict(hit)], 'total': 1}), \
                    patch('pipeline.intelligence.evidence_status', return_value='unverified'), \
                    patch('pipeline.intelligence._live_ids', side_effect=lambda con, ids: set(ids)):
                out[q] = answer_question(None, q, provider=Abstains(), provider_consent=True)
        self.assertEqual(out['المستأجر ما دفع الأجرة']['abstention'], 'governing_law_not_in_database')
        self.assertIn('قانون المالكين والمستأجرين', out['المستأجر ما دفع الأجرة']['notice'])
        self.assertEqual(out['جاري ضربني']['abstention'], 'insufficient_evidence')
        missing = answer_question(None, 'بدي أتطلق من زوجي كيف؟', provider_consent=True)
        self.assertEqual(missing['abstention'], 'law_not_in_database')


if __name__ == '__main__':
    unittest.main()

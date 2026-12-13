"""Legal issues: everyday descriptions mapped to the rule that governs them, related rules, follow-ups, and the checks on
unsupported details. No model is called."""
import os
import unittest
from unittest.mock import patch

from pipeline import legal_issues as L
from pipeline import matching as M


def keys(q, context=None):
    return [i['key'] for i in L.detect(q, context)]


class DetectionTests(unittest.TestCase):
    def test_medical_report_alone_does_not_establish_assault(self):
        from pipeline.situations import detect_area
        self.assertNotIn('assault_injury', keys('مرضت وجبت تقرير طبي من الدكتور'))
        area = detect_area('مرضت وجبت تقرير طبي من الدكتور')
        self.assertTrue(area is None or area['key'] != 'assault')

    def test_intoxication_alone_does_not_establish_employment(self):
        self.assertNotIn('dismissal_cases', keys('واحد سكران عمل مشاكل بالشارع'))
        self.assertIn('dismissal_cases', keys('المدير فصل العامل لأنه كان سكران في العمل'))

    def test_service_certificate_dialect_is_detected(self):
        from pipeline.legal_issues import detect
        for question in ('المدير مش راضي يعطيني شهادة خبرة', 'كيف أطلب شهادة خدمة من صاحب العمل؟'):
            with self.subTest(question=question):
                self.assertIn('service_certificate', [i['key'] for i in detect(question)])

    def test_imprisonment_question_is_not_automatically_a_debt(self):
        from pipeline.legal_issues import detect
        self.assertNotIn('debtor_unable', [i['key'] for i in detect('حدا أخذ ولد قاصر من أهله، قديش بنحبس؟')])

    def test_debt_context_identifies_a_prison_follow_up(self):
        from pipeline.legal_issues import detect
        issues = detect('بحبسوني؟', ['علي دين وما بقدر ادفع'])
        self.assertIn('debtor_unable', [i['key'] for i in issues])
    def test_everyday_wording_reaches_the_rule(self):
        cases = {
            'شغلوني تحت التجربة وبعد شهرين قالولي ما بدنا اياك': 'probation',
            'دفعت عربون لشقة وبعدين غيرت رأيي': 'earnest',
            'واحد هجم علي وانا دافعت عن حالي وضربته': 'self_defence',
            'جاري هددني بالسلاح': 'threat_weapon',
            'وقعت ورقة إني متنازل عن إجازتي السنوية مقابل مصاري': 'leave_waiver',
            'اشتريت سيارة وطلع فيها عيب قديم ما حكالي عنه البايع': 'hidden_defect',
        }
        for q, k in cases.items():
            self.assertIn(k, keys(q), q)

    def test_general_and_special_rules_come_together(self):
        found = L.detect('اشتريت غسالة من المحل وخربت بعد يومين')
        self.assertTrue({'hidden_defect', 'consumer_defect'} <= {f['key'] for f in found})

    def test_an_exception_is_not_added_for_the_victim(self):
        self.assertNotIn('self_defence', keys('واحد ضربني وعندي تقرير طبي'))

    def test_reverse_follow_up(self):
        self.assertIn('resignation', keys('طيب وإذا صار العكس؟', ['فصلوني من الشغل بدون إنذار']))

    def test_civil_servants_are_not_answered_from_the_labour_law(self):
        found = L.for_area(L.detect('أنا موظف حكومي، قديش إجازتي السنوية؟'), 'civil_service')
        self.assertNotIn('annual_leave_days', [f['key'] for f in found])

    def test_missing_texts_are_named(self):
        self.assertEqual(L.BY_KEY['custody'].missing, 'قانون الأحوال الشخصية')
        self.assertIn('medical_error', keys('الدكتور غلط بالتشخيص'))
        self.assertIn('online_offence', keys('واحد شتمني على فيسبوك'))

    def test_model_note_names_each_part_and_missing_text(self):
        note = L.model_note([{'question': 'س', 'status': 'not_indexed', 'missing_law': 'قانون الأحوال الشخصية', 'relation_label': None}],
                            ['كم الضريبة؟', 'وهل الجامعة إلها نسبة؟'])
        self.assertIn('أجب عن كل منها', note)
        self.assertIn('قانون الأحوال الشخصية', note)


class ConversationTests(unittest.TestCase):
    def test_latest_amount_replaces_earlier_one(self):
        facts = M.merge_facts(M.understand('ربحت جائزة 5000 دينار'), M.understand('طيب وإذا المبلغ كان 500 دينار بس؟'))
        self.assertEqual(facts['amounts'], [500.0])

    def test_several_questions_in_one_message(self):
        self.assertEqual(len(M.split_questions('ربحت جائزة 3000 دينار. كم الضريبة؟ وهل الجامعة إلها نسبة؟')), 2)
        self.assertEqual(M.split_questions('فصلوني من الشغل، شو حقي؟'), [])


class UnsupportedDetailTests(unittest.TestCase):
    def test_penalty_and_share_in_words(self):
        from pipeline.intelligence import fraction_not_in_source, penalty_not_in_source, support_kind
        self.assertEqual(penalty_not_in_source('يعاقب بغرامة', ['عوقب بالحبس مدة سنة']), ['غرامه'])
        self.assertEqual(penalty_not_in_source('يعاقب بالحبس', ['عوقب بالحبس مدة سنة']), [])
        self.assertEqual(fraction_not_in_source('يستحق ضعف الأجر', ['اجر نصف شهر']), ['ضعف'])
        self.assertEqual(support_kind('لكل عامل الحق باجازة سنوية بأجر كامل لمدة أربعة عشر يوما',
                                      ['لكل عامل الحق باجازة سنوية بأجر كامل لمدة أربعة عشر يوما عن كل سنة خدمة']), 'quote')


@unittest.skipUnless(os.getenv('LAW_TEST_RECOVERED_DB'), 'needs the real database')
class CorpusTests(unittest.TestCase):
    def setUp(self):
        from pipeline import db
        self.con = db.connect_ro(os.environ['LAW_TEST_RECOVERED_DB'])

    def tearDown(self):
        self.con.close()

    def test_employment_certificate_retrieval_with_unverified_disclosure(self):
        from pipeline.intelligence import answer_question
        with patch.dict(os.environ, {'LAW_ALLOW_UNVERIFIED': '1', 'LAW_ENABLE_SEMANTIC': '0'}):
            result = answer_question(self.con, 'مديري رفض يعطيني شهادة خبرة بعد ما تركت الشغل', evidence_only=True)
        self.assertIn(16269, [h['id'] for h in result['sources']])
        self.assertEqual(result['claims'], [])
        self.assertNotEqual(next(h for h in result['sources'] if h['id'] == 16269)['article']['verification'], 'verified')

    def test_every_issue_with_a_held_text_finds_its_article(self):
        from pipeline.intelligence import evidence_status
        from pipeline.retrieval import retrieve
        res = L.retrieve_issues(self.con, [{'key': i.key, 'from_context': False} for i in L.ISSUES], retrieve,
                                lambda laws: M._scope(self.con, {'laws': laws}), evidence_status)
        for r in res:
            self.assertEqual(r['status'], 'not_indexed' if r['missing_law'] else 'found', r['key'])

    def test_answers_route_by_issue(self):
        from pipeline.intelligence import answer_question

        class Stand:
            name, model, streams = 's', 'x', False

            def answer(self, q, ev, **k):
                self.ev = [e['id'] for e in ev]
                return {'claims': [], 'questions': [], 'insufficient_evidence': True}
        s = Stand()
        r = answer_question(self.con, 'دفعت عربون لشقة وبعدين غيرت رأيي، برجعلي العربون؟', provider=s, provider_consent=True)
        self.assertEqual(r['area']['key'], 'contract')
        self.assertEqual(s.ev[0], 13443)
        r = answer_question(self.con, 'الدكتور بالعيادة غلط بالتشخيص', provider=Stand(), provider_consent=True)
        self.assertEqual(r['abstention'], 'governing_law_not_in_database')


class ModelUnderstandingTests(unittest.TestCase):
    def test_only_catalogue_issues_are_accepted(self):
        n = next(i for i, x in enumerate(L.ISSUES, 1) if x.key == 'threat_weapon')
        self.assertEqual(L.classify_with_model(lambda s, u: {'issues': [n, 999, 'x', n]}, 'طلع علي سكين وقلي رح أذبحك'), ['threat_weapon'])
        self.assertEqual(L.classify_with_model(lambda s, u: {'answer': 'المادة 349'}, 'س'), [])

        def broken(s, u):
            raise OSError('offline')
        self.assertEqual(L.classify_with_model(broken, 'س'), [])

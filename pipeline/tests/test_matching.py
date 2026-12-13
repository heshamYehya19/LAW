"""Legal matching: situation facts, every domain touched, sub-questions chosen from the facts, evidence per sub-question,
and findings classified by what supports them."""
import json
import os
import unittest
from pathlib import Path

from pipeline import matching as M

ROOT = Path(__file__).resolve().parents[1]
PRIZE = 'ربحت مسابقة جامعية وجائزتي 5,000 دينار. هل الجامعة إلها حق تأخذ نسبة من المبلغ؟'


class FactsTests(unittest.TestCase):
    def test_prize_facts(self):
        f = M.understand(PRIZE)
        self.assertEqual(f['amounts'], [5000.0])
        self.assertIn('university', {p['key'] for p in f['parties']})
        self.assertIn('share', {c['key'] for c in f['claims']})

    def test_percentage_is_a_share_claim(self):
        self.assertIn('share', {c['key'] for c in M.understand('الجامعة بدها 20% من أرباح مشروعي')['claims']})


class DomainTests(unittest.TestCase):
    def test_prize_question_touches_every_relevant_domain(self):
        keys = [d['key'] for d in M.domains(PRIZE)]
        for k in ('university', 'competition', 'contract', 'tax'):
            self.assertIn(k, keys)
        self.assertNotIn('debt', keys)  # «دينار» is not «دين»

    def test_demand_is_not_a_student(self):
        self.assertNotIn('university', [d['key'] for d in M.domains('المقاول تأخر بتسليم البيت، بقدر أطالبه بتعويض؟')])

    def test_small_prize_without_tax_words_raises_no_tax_question(self):
        self.assertNotIn('tax', [d['key'] for d in M.domains('فزت بمسابقة الجامعة بجائزة 300 دينار والدكتور بدو نصها')])


class PlanTests(unittest.TestCase):
    def plan(self, q):
        return {s['key']: s for s in M.plan(q, M.understand(q), M.domains(q))}

    def test_prize_sub_questions_and_follow_ups(self):
        subs = self.plan(PRIZE)
        self.assertEqual(set(subs), {'prize_owner', 'organizer', 'university_share', 'agreement', 'prize_tax'})
        self.assertEqual(subs['university_share']['basis'], 'document')
        self.assertIsNotNone(subs['organizer']['follow_up'])

    def test_stated_fact_settles_its_follow_up(self):
        subs = self.plan('اخترعت جهاز وأنا طالب على حسابي الخاص، لمين بيكون الحق بالبراءة؟')
        self.assertIsNone(subs['invention_owner']['follow_up'])

    def test_everyday_questions_keep_their_retrieval(self):
        """The tuned single-area path stays for every existing situation scenario."""
        from pipeline.situations import detect_area
        for name in ('situations.jsonl', 'targeted_cases.jsonl'):
            for line in (ROOT / 'evaluation' / name).read_text(encoding='utf-8').splitlines():
                q = json.loads(line)['question']
                area = detect_area(q)
                found = M.domains(q)
                self.assertFalse(M.needs_investigation(found, M.plan(q, M.understand(q), found), area['key'] if area else None), q)


class FindingsTests(unittest.TestCase):
    def src(self, i, kind):
        return {'id': i, 'legislation': {'title': 't', 'type': kind}, 'article': {'number': 1, 'verification': 'unverified'},
                'document': {'url': 'https://www.moj.gov.jo/x.pdf'}}

    def test_classification(self):
        answer = {'claims': [{'text': 'يلتزم الواعد بإعطاء الجائزة لمن قام بالعمل.', 'citations': [1]},
                             {'text': 'إذا زادت الجائزة على ألف دينار خضعت للضريبة.', 'citations': [2]},
                             {'text': 'يستحق الموظف إجازة.', 'citations': [3]}]}
        inv = {'subquestions': [{'key': 'organizer', 'question': 'من نظم المسابقة؟', 'status': 'depends_on_document', 'laws_missing': []},
                                {'key': 'copyright', 'question': 'حق المؤلف؟', 'status': 'not_indexed', 'laws_missing': ['قانون حماية حق المؤلف']}]}
        got = [f['status'] for f in M.findings(answer, [self.src(1, 'other'), self.src(2, 'law'), self.src(3, 'regulation')], inv)]
        self.assertEqual(got, ['confirmed_by_law', 'conditional', 'supported_by_regulation', 'depends_on_document', 'not_indexed'])


class MissingTextTests(unittest.TestCase):
    def test_university_rules_question_is_answered_as_missing_texts(self):
        from pipeline.intelligence import answer_question

        class Never:
            name, model, streams = 'never', 'x', False

            def answer(self, *a, **k):
                raise AssertionError('no model call when the governing texts are missing')
        r = answer_question(None, 'الجامعة رافضة تعطيني شهادتي لأني ما دفعت باقي الرسوم، إلها حق؟', provider=Never(), provider_consent=True)
        self.assertEqual(r['abstention'], 'governing_law_not_in_database')
        self.assertIn('قانون الجامعات الأردنية', r['notice'])
        self.assertEqual([f['status'] for f in r['findings']], ['not_indexed'])


@unittest.skipUnless(os.getenv('LAW_TEST_RECOVERED_DB'), 'needs the real database')
class InvestigationCorpusTests(unittest.TestCase):
    def setUp(self):
        from pipeline import db
        self.con = db.connect_ro(os.environ['LAW_TEST_RECOVERED_DB'])

    def tearDown(self):
        self.con.close()

    def investigate(self, q):
        from pipeline.intelligence import evidence_status
        from pipeline.retrieval import retrieve
        return M.investigate(self.con, q, retrieve=retrieve, evidence_status=evidence_status)

    def test_prize_evidence(self):
        inv = self.investigate(PRIZE)
        ids = [h['id'] for h in inv['hits']]
        for aid in (13582, 13532, 17336):  # promise of a prize, contract performance, prize income tax
            self.assertIn(aid, ids)
        status = {s['key']: s['status'] for s in inv['subquestions']}
        self.assertEqual(status['university_share'], 'depends_on_document')

    def test_missing_copyright_law_gives_no_evidence(self):
        inv = self.investigate('الدكتور نشر بحثي باسمه بدون ما يذكر اسمي، شو حقي؟')
        self.assertEqual(inv['hits'], [])
        self.assertEqual([s['status'] for s in inv['subquestions']], ['not_indexed'])

    def test_scenario_sets_reach_their_articles(self):
        """Offline evaluation as a test: expected articles reach the model, missing laws are said, follow-ups match."""
        from pipeline.intelligence import answer_question

        class Capture:
            name, model, streams = 'c', 'x', False

            def answer(self, q, ev, **k):
                self.ev = [e['id'] for e in ev]
                return {'claims': [], 'questions': [], 'insufficient_evidence': True}
        for line in (ROOT / 'evaluation' / 'matching_scenarios.jsonl').read_text(encoding='utf-8').splitlines():
            c = json.loads(line)
            cap = Capture()
            r = answer_question(self.con, c['question'], provider=cap, provider_consent=True)
            if c['expect_articles']:
                self.assertTrue(set(c['expect_articles']) & set(getattr(cap, 'ev', [])), c['id'])
            if c['expect_outcome'] == 'missing_law':
                self.assertIn(r['abstention'], ('law_not_in_database', 'governing_law_not_in_database'), c['id'])
            self.assertEqual(bool((r.get('analysis') or {}).get('follow_ups')), c['expect_follow_ups'], c['id'])

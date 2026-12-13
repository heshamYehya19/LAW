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


class UnderstandingTests(unittest.TestCase):
    def test_events_relationships_and_dates(self):
        f = M.understand('صممت لوغو لمطعم من شهرين واتفقنا على 300 دينار وما دفعولي')
        self.assertIn('created', {e['key'] for e in f['events']})
        self.assertIn('not_paid', {e['key'] for e in f['events']})
        self.assertEqual(f['amounts'], [300.0])
        self.assertTrue(f['dates'])
        self.assertIn('spouse', {p['key'] for p in M.understand('طليقي بدو ياخد الحضانة')['parties']})

    def test_vague_questions_ask_for_facts(self):
        for q in ('شو حقوقي؟', 'عندي مشكلة قانونية بدي مساعدة'):
            self.assertTrue(M.too_vague(q), q)
        for q in ('ما هي المادة 5 من قانون العمل', 'شو حكم السرقة؟', 'ما هو قانون العمل'):
            self.assertFalse(M.too_vague(q), q)


class KnownCasesTests(unittest.TestCase):
    """The cases the first live run classified wrongly."""

    def keys(self, q):
        return [d['key'] for d in M.domains(q)]

    def subs(self, q):
        found = M.domains(q)
        return [s['key'] for s in M.plan(q, M.understand(q), found)]

    def test_machine_built_with_personal_effort_is_an_invention_question_settled_by_the_facts(self):
        q = 'أنا مهندس بمصنع وطورت آلة جديدة بوقتي الخاص وبدون أدوات المصنع، المصنع إله حق فيها؟'
        self.assertIn('intellectual_property', self.keys(q))
        plan = M.plan(q, M.understand(q), M.domains(q))
        inv = next(s for s in plan if s['key'] == 'invention_owner')
        self.assertIsNone(inv['follow_up'])  # «بوقتي الخاص وبدون أدوات المصنع» already answers it

    def test_website_design_is_a_work_for_hire_payment_question(self):
        q = 'اتفقت مع شركة أصمملها موقع وسلمته وما دفعولي، بقدر أطالبهم؟'
        self.assertIn('contract', self.keys(q))
        self.assertIn('work_payment', self.subs(q))
        found = M.domains(q)
        self.assertTrue(M.needs_investigation(found, M.plan(q, M.understand(q), found), 'contract'))

    def test_fee_refund_is_a_university_rules_question_not_a_debt_or_contract(self):
        q = 'انسحبت من الجامعة بأول أسبوع، بيحقلي يرجعولي الرسوم؟'
        keys = self.keys(q)
        self.assertIn('university', keys)
        self.assertNotIn('contract', keys)
        self.assertEqual(self.subs(q), ['university_rules'])

    def test_tax_deduction_is_not_a_share_claim(self):
        self.assertNotIn('share', {c['key'] for c in M.understand('ربحت جائزه 2500 دينار، بتنخصم ضريبه؟')['claims']})

    def test_lease_contract_words_do_not_start_an_investigation(self):
        q = 'عقد الايجار خلص وصاحب الشقة بدو يرفع الاجار'
        found = M.domains(q)
        self.assertFalse(M.needs_investigation(found, M.plan(q, M.understand(q), found), 'lease'))


class GroundingCheckTests(unittest.TestCase):
    """Deterministic checks on invented details (no model is called)."""

    def test_period_in_words_must_be_in_the_source(self):
        from pipeline.intelligence import period_not_in_source
        src = ['يدفع الأجر خلال مدة لا تزيد على سبعة أيام من تاريخ استحقاقه']
        self.assertEqual(period_not_in_source('يجب أن تقدم الطلب خلال أسبوع', src), ['اسبوع'])
        self.assertEqual(period_not_in_source('يُدفع الأجر خلال سبعة أيام', src), [])

    def test_procedure_must_be_in_the_source(self):
        from pipeline.intelligence import procedure_not_in_source
        src = ['يجب تنفيذ العقد طبقا لما اشتمل عليه وبطريقة تتفق مع ما يوجبه حسن النية']
        self.assertEqual(procedure_not_in_source('يمكنك رفع دعوى لإلزامه بتنفيذ العقد', src), ['دعوى'])
        self.assertEqual(procedure_not_in_source('يجب تنفيذ العقد بحسن نية', src), [])

    def test_provisions_quote_the_article_verbatim(self):
        text = ('1. من وجه للجمهور وعدا بجائزة يعطيها عن عمل معين التزم باعطاء الجائزة لمن قام بهذا العمل. '
                '2. وإذا لم يعين الواعد أجلا للقيام بالعمل جاز له الرجوع في وعده بإعلان للجمهور على ألا يؤثر ذلك في حق من أتم العمل.')
        hit = {'id': 1, 'legislation': {'id': 9, 'title': 'القانون المدني', 'type': 'law'},
               'article': {'text': text, 'number': '255', 'label': 'المادة 255', 'verification': 'verified'}, 'document': {}}
        inv = {'subquestions': [{'key': 'prize_owner', 'question': 'لمن الجائزة؟', 'status': 'found', 'sources': [1],
                                 'query': M.SUB_BY_KEY['prize_owner'][4]}]}
        out = M.provisions(None, inv, [hit])
        passage = out[0]['sources'][0]['passage']
        self.assertIn(passage, ' '.join(text.split()))
        self.assertIn('الجائزة', passage)
        self.assertIn('على ألا يؤثر', out[0]['sources'][0]['limiting_passage'])


@unittest.skipUnless(os.getenv('LAW_TEST_RECOVERED_DB'), 'needs the real database')
class MockModelTests(unittest.TestCase):
    """The response pipeline with stand-in models (deterministic). These test the checks and the fallbacks, not the
    quality of a live model's answer."""

    def setUp(self):
        from pipeline import db
        self.con = db.connect_ro(os.environ['LAW_TEST_RECOVERED_DB'])

    def tearDown(self):
        self.con.close()

    def run_with(self, answer):
        from pipeline.intelligence import answer_question

        class Stand:
            name, model, streams = 'stand-in', 'x', False

            def answer(self, q, ev, **k):
                return answer(ev)
        return answer_question(self.con, PRIZE, provider=Stand(), provider_consent=True)

    def test_faithful_claim_is_kept(self):
        def faithful(ev):
            e = next(e for e in ev if 'وعدا بجائزة' in e['text'] or 'وعدا بجايزة' in e['text'])
            return {'claims': [{'text': 'من وجه للجمهور وعدا بجائزة عن عمل معين التزم بإعطاء الجائزة لمن قام بهذا العمل.',
                                'citations': [e['ref']]}], 'questions': [], 'insufficient_evidence': False}
        r = self.run_with(faithful)
        self.assertEqual(r['diagnosis']['stage'], 'answered')
        self.assertIn(13582, {a for c in r['claims'] for a in c['citations']})

    def test_abstention_with_evidence_shows_the_governing_provisions(self):
        r = self.run_with(lambda ev: {'claims': [], 'questions': [], 'insufficient_evidence': True})
        self.assertEqual(r['diagnosis']['stage'], 'model_abstained')
        self.assertIn(r['diagnosis']['evidence'], ('sufficient', 'partial'))
        quoted = {s['id'] for p in r['provisions'] for s in p['sources']}
        self.assertIn(13582, quoted)
        texts = {h['id']: ' '.join(h['article']['text'].split()) for h in r['sources']}
        for p in r['provisions']:
            for s in p['sources']:
                self.assertIn(s['passage'], texts[s['id']])  # verbatim, never written by us

    def test_invented_deadline_and_procedure_are_dropped(self):
        def inventing(ev):
            e = next(e for e in ev if 'وعدا بجائزة' in e['text'] or 'وعدا بجايزة' in e['text'])
            return {'claims': [{'text': 'من وجه للجمهور وعدا بجائزة التزم بإعطائها، ويجب رفع دعوى خلال شهر.', 'citations': [e['ref']]}],
                    'questions': [], 'insufficient_evidence': False}
        r = self.run_with(inventing)
        self.assertEqual(r['claims'], [])
        self.assertEqual(r['diagnosis']['stage'], 'validation_rejected')


class SecondSetFixesTests(unittest.TestCase):
    """Cases the second independent set found (fixed after its first run, which is reported as is)."""

    def test_generic_rights_question_is_not_an_ownership_claim(self):
        q = 'الجامعة فصلتني فصل نهائي بسبب الغياب، شو بعمل؟'
        self.assertNotIn('contract', [d['key'] for d in M.domains(q)])

    def test_song_is_a_copyright_question(self):
        q = 'مغني استعمل لحن أغنيتي بدون إذن'
        self.assertIn('intellectual_property', [d['key'] for d in M.domains(q)])
        self.assertEqual([s['key'] for s in M.plan(q, M.understand(q), M.domains(q))], ['copyright'])

    def test_dialect_cheque(self):
        from pipeline.situations import detect_area
        self.assertEqual(detect_area('الشك اللي اخدتو طلع راجع، بقدر اشتكي عليه؟')['key'], 'cheque')

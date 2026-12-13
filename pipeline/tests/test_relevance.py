"""Relevance stage (pipeline/relevance.py) and the coverage registry of missing laws (situations.AREAS).

The relevance tests run on a small in-memory corpus; they need no database file and no model."""
import sqlite3
import unittest
from unittest.mock import patch

from pipeline import relevance
from pipeline.situations import MISSING_LAW_NAMES, detect_area

LAWS = {1: 'قانون العمل رقم 8 لسنة 1996', 2: 'القانون المدني رقم 43 لسنة 1976', 3: 'قانون حماية اللغة العربية',
        4: 'قانون الضمان الاجتماعي', 5: 'قانون العقوبات'}
ARTICLES = [
    (1, 1, 'لكل عامل الحق باجازة سنوية بأجر كامل لمدة أربعة عشر يوما عن كل سنة خدمة'),
    (2, 1, 'لا يجوز حسم أي مبلغ من أجر العامل إلا في الحالات التالية'),
    (3, 2, 'دفع العربون وقت ابرام العقد يفيد ان لكل من المتعاقدين الحق في العدول عنه'),
    (4, 3, 'تلتزم الوزارات باستخدام اللغة العربية في اجتماعاتها ومعاملاتها العربية'),
    (5, 4, 'على المنشأة شمول العاملين لديها وتسديد الاشتراكات عنهم خلال المدة المحددة'),
    (6, 5, 'يعاقب على الذم والقدح والتحقير بالحبس أو بالغرامة'),
    (7, 2, 'يسمى هذا القانون القانون المدني ويعمل به من تاريخ نشره'),
    (8, 2, 'كل اضرار بالغير يلزم فاعله ولو غير مميز بضمان الضرر'),
]


def corpus():
    con = sqlite3.connect(':memory:')
    con.executescript('CREATE TABLE legislation (id INTEGER PRIMARY KEY, official_title TEXT);'
                      'CREATE TABLE articles (id INTEGER PRIMARY KEY, legislation_id INTEGER, text TEXT, '
                      'superseded_at TEXT, verification_status TEXT);')
    con.executemany('INSERT INTO legislation VALUES (?, ?)', LAWS.items())
    con.executemany("INSERT INTO articles VALUES (?, ?, ?, NULL, 'unverified')", ARTICLES)
    return con


def hit(aid):
    text = next(t for i, _, t in ARTICLES if i == aid)
    return {'id': aid, 'article': {'text': text}, 'signals': {}}


class RelevanceTests(unittest.TestCase):
    def setUp(self):
        relevance._lexicons.clear()
        self.con = corpus()
        # In an 8-article corpus a word in one article is in 12% of them; «generic» must scale with the toy corpus.
        patcher = patch.object(relevance, 'GENERIC_SHARE', 0.3)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_deposit_is_not_matched_by_arabic(self):
        # The search index stems «عربون» and «العربية» alike; the relevance matcher reads the words themselves.
        prof = relevance.profile(self.con, 'دفعت عربون لشقة وتراجعت')
        self.assertGreater(relevance.score(self.con, hit(3), prof), relevance.score(self.con, hit(4), prof))
        self.assertEqual(relevance.score(self.con, hit(4), prof), 0.0)

    def test_pronoun_endings_and_clitics(self):
        prof = relevance.profile(self.con, 'رفضوا اجازتي السنوية')
        self.assertGreater(relevance.score(self.con, hit(1), prof), 0.5)

    def test_law_title_is_part_of_an_articles_context(self):
        # The article never says «الضمان الاجتماعي»; its law's title does.
        prof = relevance.profile(self.con, 'مش مسجلني بالضمان الاجتماعي')
        self.assertGreater(relevance.score(self.con, hit(5), prof), relevance.score(self.con, hit(2), prof))
        self.assertIn(4, relevance.named_laws(self.con, 'مش مسجلني بالضمان الاجتماعي'))

    def test_boilerplate_is_discounted(self):
        prof = relevance.profile(self.con, 'شو بقول القانون المدني عن الضرر')
        self.assertLess(relevance.score(self.con, hit(7), prof), relevance.score(self.con, hit(8), prof))

    def test_off_topic_question_reaches_no_article(self):
        r = relevance.select(self.con, 'كيف أعلّم قطتي العزف على البيانو؟', [hit(4), hit(1)])
        self.assertEqual(r['verdict'], 'off_topic')
        self.assertFalse(r['legal_cue'])

    def test_legal_question_with_nothing_matched_is_not_covered(self):
        r = relevance.select(self.con, 'شو عقوبة السواقة المتهورة بالطريق الصحراوي؟', [hit(4)])
        self.assertTrue(r['legal_cue'])
        self.assertEqual(r['verdict'], 'not_covered')

    def test_anchored_question_is_never_refused_here(self):
        r = relevance.select(self.con, 'كيف أعلّم قطتي العزف على البيانو؟', [hit(4)], anchored=True)
        self.assertEqual(r['verdict'], 'answerable')

    def test_unrelated_candidates_are_dropped_and_relevant_ones_lead(self):
        r = relevance.select(self.con, 'صاحب العمل رفض يعطيني اجازتي السنوية', [hit(4), hit(6), hit(1)], anchored=True)
        self.assertEqual(r['hits'][0]['id'], 1)
        self.assertNotIn(4, [h['id'] for h in r['hits']])

    def test_protected_evidence_is_kept(self):
        r = relevance.select(self.con, 'صاحب العمل رفض يعطيني اجازتي السنوية', [hit(4), hit(1)], protected={4}, anchored=True)
        self.assertEqual([h['id'] for h in r['hits']][:1], [4])

    def test_unconfined_candidates_only_when_the_area_fits_badly(self):
        # The area's article fits («اجازه سنويه»): an unconfined candidate is not added.
        r = relevance.select(self.con, 'رفضوا اجازتي السنوية وخصموا من اجري', [hit(1)], extra=[hit(2)],
                             anchored=True, derived=['اجازه سنويه'])
        self.assertEqual(r['extra_kept'], [])
        # The guessed area's articles fit badly and the unconfined one covers what they miss: it is added.
        r = relevance.select(self.con, 'دفعت عربون وبدي ارجع عن العقد', [hit(6)], extra=[hit(3)],
                             anchored=True, derived=['ذم قدح تحقير مطبوعات اعلام نشر صحف'])
        self.assertEqual(r['extra_kept'], [3])

    def test_legal_cue(self):
        self.assertTrue(relevance.legal_cue('هل يجوز لصاحب العمل خصم راتبي؟'))
        self.assertTrue(relevance.legal_cue('بيحقله يطلعني؟'))
        self.assertFalse(relevance.legal_cue('شو أطيب طريقة أطبخ فيها المنسف؟'))


class MissingLawRegistryTests(unittest.TestCase):
    def test_major_laws_not_held_are_named(self):
        for q, key in [('أخذت مخالفة سرعة وبدي أعترض', 'traffic'), ('بدي رخصة بناء لبيتي', 'planning'),
                       ('بدي أجدد جواز السفر لابني', 'passports_residency'), ('كم ضريبة المبيعات على الأجهزة؟', 'sales_tax')]:
            with self.subTest(q):
                area = detect_area(q)
                self.assertEqual(area['key'], key)
                self.assertTrue(area['missing'])
                self.assertIn(key, MISSING_LAW_NAMES)

    def test_university_matters_are_left_to_legal_matching(self):
        # University rules are handled by legal matching (matching.DOMAINS['university'], answered as missing texts).
        self.assertIsNone(detect_area('ربحت جائزة بمسابقة نظمتها الجامعة وبدهم نسبة منها'))

    def test_public_employees_are_not_routed_to_the_labour_law(self):
        self.assertEqual(detect_area('أنا موظف حكومة وبدي أعرف قديش إجازتي السنوية')['key'], 'civil_service')
        self.assertEqual(detect_area('صاحب الشركة رفض يعطيني إجازتي السنوية')['key'], 'annual_leave')

    def test_divorce_in_the_first_person(self):
        self.assertEqual(detect_area('بدي أطلق مراتي شو حقوقها')['key'], 'personal_status')
        self.assertNotEqual((detect_area('واحد أطلق النار بالعرس') or {}).get('key'), 'personal_status')


if __name__ == '__main__':
    unittest.main()

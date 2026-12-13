"""Tests for OCR heading splitting, short-title anchoring of inferred numbers, the tenancy missing-law guard and the
evidence filter."""
import sqlite3
import unittest
from unittest.mock import patch

from pipeline import retrieval
from pipeline.intelligence import _area_stems, _retrieve_situation, answer_question, filter_area_evidence
from pipeline.segment import segment
from pipeline.situations import detect_area

# Reversed OCR headings ("7١ المادة -") as they appear in the Labor Law scan: three articles in one block.
OCR_PAGE = ('- المادة 09\nأ - يجوز تشغيل العامل أكثر من ساعات العمل .\n'
            '7١ المادة -\nأ- يكون يوم الجمعة من كل أسبوع يوم العطلة الأسبوعية للعامل .\n'
            '7١] المادة -\nأ- لكل عامل الحق باجازة سنوية بأجر كامل لمدة أربعة عشر يوما عن كل سنة خدمة .\n'
            'يعتبر باطلا كل اتفاق يقضي بتنازل العامل عن اجازته السنوية . 71٠4 المادة - لكل عامل الحق في اجازة مرضية .\n')


class OcrSplittingTests(unittest.TestCase):
    def test_reversed_ocr_headings_split_articles(self):
        chunks = [c for c in segment([(1, OCR_PAGE)], trust_numbers=False) if c['kind'] != 'preamble']
        self.assertEqual(len(chunks), 4)
        self.assertTrue(chunks[2]['text'].startswith('7١] المادة'))
        self.assertIn('أربعة عشر يوما', chunks[2]['text'])
        self.assertNotIn('العطلة الأسبوعية', chunks[2]['text'])
        self.assertIn('اجازة مرضية', chunks[3]['text'])

    def test_reversed_headings_never_get_a_number(self):
        for c in segment([(1, OCR_PAGE)], trust_numbers=False):
            self.assertIsNone(c['number'])
            if c['kind'] != 'preamble':
                self.assertIn('غير', c['label'])  # «غير مؤكد» / «غير مقروء»

    def test_text_layer_documents_are_unchanged(self):
        # Reversed headings are an OCR artefact; text-layer documents keep the numbered-heading chain only.
        text = 'المادة 1 - يسمى هذا القانون.\nالمادة 2 - تعريفات.\n'
        chunks = segment([(1, text)], trust_numbers=True)
        self.assertEqual([c['number'] for c in chunks], [1, 2])

    def test_cross_reference_with_dash_inside_a_sentence_is_not_split(self):
        text = '- المادة 1\nتسري احكام هذا القانون وفقا للمادة - المذكورة ادناه على الجميع.\n'
        chunks = [c for c in segment([(1, text)], trust_numbers=False) if c['kind'] != 'preamble']
        self.assertEqual(len(chunks), 1)


def _db(rows):
    con = sqlite3.connect(':memory:')
    con.execute('CREATE TABLE articles (id INTEGER PRIMARY KEY, legislation_id INT, document_version_id INT, seq INT, kind TEXT, '
                'article_number INT, article_label TEXT, text TEXT, superseded_at TEXT)')
    for i, (label, text) in enumerate(rows, 1):
        con.execute('INSERT INTO articles VALUES (?,?,?,?,?,?,?,?,NULL)', (i, 1, 1, i, 'unnumbered', None, label, text))
    return con


class InferredNumberTests(unittest.TestCase):
    def setUp(self):
        retrieval._num_cache.clear()

    def test_short_title_article_is_article_one(self):
        # OCR misreads the first headings as 2, 3 (would shift every inferred number by one without the anchor).
        rows = [('مادة — رقمها كما قرأه OCR «2» (غير مؤكد)', '- المادة 2 يسمى هذا القانون (قانون العمل)'),
                ('مادة — رقمها كما قرأه OCR «3» (غير مؤكد)', '- المادة 3 يكون للكلمات التالية'),
                ('مادة رقمها غير مقروء', 'تطبق احكام هذا القانون')]
        nums = retrieval.inferred_numbers(_db(rows), 1)
        self.assertEqual([nums[i]['number'] for i in (1, 2, 3)], [1, 2, 3])
        self.assertTrue(all(n['basis'] != 'official' for n in nums.values()))


class TenancyMissingLawTests(unittest.TestCase):
    QUESTIONS = ['المؤجر بدو يطلعني من الشقة قبل ما يخلص عقد الإيجار، بيحقله؟',
                 'المستأجر ما دفع الأجرة من أربع شهور، كيف بطلعه من البيت؟',
                 'صاحب البيت بدو يرفع الإيجار علي، بيحقله؟']

    def test_eviction_questions_map_to_the_missing_law(self):
        for q in self.QUESTIONS:
            with self.subTest(q):
                area = detect_area(q)
                self.assertEqual(area['key'], 'tenancy_eviction')
                self.assertTrue(area['missing'])

    def test_eviction_is_never_answered_from_civil_code_articles(self):
        with patch('pipeline.intelligence.retrieve') as retrieve, patch('pipeline.intelligence.configured_provider') as provider:
            result = answer_question(None, self.QUESTIONS[0], provider_consent=True)
        retrieve.assert_not_called()
        provider.assert_not_called()
        self.assertEqual(result['reason'], 'law_not_in_database')
        self.assertEqual(result['claims'], [])
        self.assertEqual(result['sources'], [])
        self.assertIn('قانون المالكين والمستأجرين', result['notice'])

    def test_other_questions_are_not_captured(self):
        self.assertEqual(detect_area('فصلوني من الشغل بدون سبب')['key'], 'dismissal')
        self.assertNotEqual((detect_area('بدهم يطلعوني من الشغل بدون إشعار') or {}).get('key'), 'tenancy_eviction')
        self.assertEqual(detect_area('اشتريت تلفون من المحل وطلع فيه عيب')['key'], 'consumer')
        self.assertEqual(detect_area('المؤجر ما صلح الخلل بالمأجور')['key'], 'lease')  # maintenance stays a Civil Code question

    def test_personal_status_notice_is_unchanged(self):
        with patch('pipeline.intelligence.retrieve'), patch('pipeline.intelligence.configured_provider'):
            result = answer_question(None, 'أبوي توفى، كيف بتنقسم الورثة؟', provider_consent=True)
        self.assertIn('الأحوال الشخصية', result['notice'])
        self.assertNotIn('المالكين', result['notice'])


def _hit(i, text):
    return {'id': i, 'article': {'text': text}}


class EvidenceFilterTests(unittest.TestCase):
    AREA = detect_area('جاري ضربني وعندي تقرير طبي')

    def test_unrelated_articles_of_the_governing_law_are_dropped(self):
        hits = [_hit(1, 'كل من أقدم قصدا على ضرب شخص او ايذائه نجم عنه تعطيل عن العمل'),
                _hit(2, 'إذا أدى الإيذاء الى قطع عضو او تعطيل عن العمل مدة تزيد'),
                _hit(3, 'يعاقب كل ايذاء غير مقصود ضرب بالحبس'),
                _hit(4, 'من أقدم قصدا على قتل حيوان جر او حمل تخص غيره'),
                _hit(5, 'لا يعد الفعل الذي يجيزه القانون جريمة')]
        self.assertEqual([h['id'] for h in filter_area_evidence(hits, self.AREA)], [1, 2, 3])

    def test_filter_never_leaves_fewer_than_three(self):
        hits = [_hit(1, 'ضرب وايذاء'), _hit(2, 'نص عام'), _hit(3, 'نص اخر'), _hit(4, 'نص ثالث')]
        self.assertEqual([h['id'] for h in filter_area_evidence(hits, self.AREA)], [1, 2, 3])

    def test_order_is_kept_and_no_area_means_no_filter(self):
        hits = [_hit(1, 'نص'), _hit(2, 'نص')]
        self.assertEqual(filter_area_evidence(hits, None), hits)

    def test_generic_words_are_not_legal_vocabulary(self):
        self.assertNotIn('عمل', _area_stems(self.AREA))
        self.assertIn('ايذاء', _area_stems(self.AREA))

    def test_hits_found_only_by_everyday_words_need_the_area_vocabulary(self):
        area = detect_area('في واحد عم بهددني على الواتساب')
        by_terms = {'hits': [_hit(1, 'من توعد آخر بجناية تهديد'), _hit(2, 'كل تهديد آخر بانزال ضرر توعد')], 'concepts': []}
        by_words = {'hits': [_hit(3, 'كل من ترك قاصرا دون سبب مشروع'), _hit(4, 'تهديد بشهر السلاح توعد')], 'concepts': [],
                    'legislation': {}}
        with patch('pipeline.intelligence.law_ids', return_value=[1]), \
                patch('pipeline.intelligence.retrieve', side_effect=[by_terms, by_words]):
            out = _retrieve_situation(None, 'q', area, 8)
        self.assertEqual([h['id'] for h in out['hits']], [1, 2, 4])


if __name__ == '__main__':
    unittest.main()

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


class AnswerQualityTests(unittest.TestCase):
    def test_status_wording_and_filler_are_removed_from_claims(self):
        from pipeline.intelligence import clean_claim_text
        raw = ('حسناً. وفقاً للمادة غير المتحقة من بشرياً من قانون العمل رقم 8 لسنة 1996 وتعديلاته وملحقاته، '
               'إذا لم تبلغ مدة خدمة العامل السنة فيحق له إجازة.')
        self.assertEqual(clean_claim_text(raw), 'وفقاً لقانون العمل رقم 8 لسنة 1996 وتعديلاته وملحقاته، '
                                                'إذا لم تبلغ مدة خدمة العامل السنة فيحق له إجازة.')
        self.assertEqual(clean_claim_text('يحق للعامل إجازة (غير متحقق منه بشرياً).'), 'يحق للعامل إجازة.')
        legal = 'لكل عامل الحق في إجازة سنوية مدتها أربعة عشر يوماً.'
        self.assertEqual(clean_claim_text(legal), legal)

    def test_prompt_carries_no_verification_label(self):
        from pipeline.intelligence import _user_message
        msg = _user_message('سؤال', [{'ref': 1, 'title': 'قانون العمل', 'label': 'مادة', 'verification': 'unverified', 'text': 'نص'}])
        self.assertNotIn('متحقق', msg)

    def test_cleaned_claims_still_pass_every_citation_check(self):
        from pipeline.intelligence import sanitize_answer
        ev = [{'ref': 1, 'id': 7, 'title': 'قانون العمل', 'text': 'لكل عامل الحق باجازة سنوية بأجر كامل لمدة أربعة عشر يوما عن كل سنة خدمة'}]
        raw = {'claims': [{'text': 'حسناً. لكل عامل الحق في إجازة سنوية بأجر كامل أربعة عشر يوما عن كل سنة خدمة.', 'citations': [1]},
                          {'text': 'حسناً. للعامل إجازة ثلاثين يوما.', 'citations': [1]},
                          {'text': 'حسناً.', 'citations': [1]}], 'questions': [], 'insufficient_evidence': False}
        with patch('pipeline.intelligence._live_ids', return_value={7}):
            out, report = sanitize_answer(raw, ev)
        self.assertEqual([c['text'][:12] for c in out['claims']], ['لكل عامل الح'])
        self.assertEqual(report['claims_received'], 3)


class AnnualLeaveFocusTests(unittest.TestCase):
    def test_annual_leave_question_has_its_own_area(self):
        self.assertEqual(detect_area('صاحب العمل رافض يعطيني إجازتي السنوية، شو حقي؟')['key'], 'annual_leave')
        self.assertEqual(detect_area('أنا موظف حكومي، كم يوم إجازتي السنوية؟')['key'], 'civil_service')
        self.assertEqual(detect_area('بدي إجازة مرضية')['key'], 'working_conditions')

    def test_other_leave_types_never_reach_the_model(self):
        area = detect_area('صاحب العمل رافض يعطيني إجازتي السنوية')
        hits = [_hit(1, 'لكل عامل الحق في اجازة مدتها أربعة عشر يوماً في السنة مدفوعة الأجر لأداء فريضة الحج'),
                _hit(2, 'لكل عامل الحق باجازة سنوية بأجر كامل لمدة أربعة عشر يوما'),
                _hit(3, 'للمرأة العاملة اجازة امومة'),
                _hit(4, 'يعتبر باطلا كل اتفاق يقضي بتنازل العامل عن اجازته السنوية'),
                _hit(5, 'لا يجوز لصاحب العمل أنهاء خدمة العامل أو توجيه إشعار إليه لإنهاء خدمته في أي من الحالات التاليه : '
                        'المرأة العاملة الحامل خلال اجازة الأمومة، العامل المكلف بخدمة العلم في أثناء قيامه بتلك الخدمة، '
                        'العامل في أثناء اجازته السنوية أو المرضية أو الاجازة الممنوحة له لأغراض الحج')]
        self.assertEqual([h['id'] for h in filter_area_evidence(hits, area)], [2, 4])


class LatencySettingsTests(unittest.TestCase):
    def test_groq_fails_fast_and_has_a_second_model_family(self):
        import os
        from pipeline.intelligence import GroqProvider
        env = {k: v for k, v in os.environ.items() if not k.startswith('GROQ_')}
        with patch.dict(os.environ, {**env, 'GROQ_API_KEY': 'test-key'}, clear=True):
            p = GroqProvider()
        self.assertEqual(p.timeout, 20)
        self.assertEqual(p.fallbacks, ['openai/gpt-oss-120b', 'llama-3.3-70b-versatile'])

    def test_answers_report_stage_timings(self):
        from pipeline.intelligence import answer_question
        hit = {'id': 7, 'legislation': {'id': 81, 'title': 'قانون العمل'}, 'article': {'verification': 'unverified',
               'text': 'لكل عامل الحق باجازة سنوية بأجر كامل لمدة أربعة عشر يوما عن كل سنة خدمة', 'label': 'مادة'}}

        class P:
            name, streams, context_chars, context_items = 'fake', False, 3000, 4

            def answer(self, q, ev, **k):
                return {'claims': [{'text': 'لكل عامل الحق في إجازة سنوية بأجر كامل أربعة عشر يوما عن كل سنة خدمة', 'citations': [1]}],
                        'questions': [], 'insufficient_evidence': False}
        with patch('pipeline.intelligence._retrieve_situation', return_value={'hits': [hit], 'concepts': []}), \
                patch('pipeline.intelligence.evidence_status', return_value='unverified_official'), \
                patch('pipeline.intelligence.build_context', return_value=([{'ref': 1, 'id': 7, 'title': 'قانون العمل', 'text': hit['article']['text']}],
                                                                          {'included': [7]})), \
                patch('pipeline.intelligence._live_ids', return_value={7}):
            out = answer_question(None, 'صاحب العمل رافض يعطيني إجازتي السنوية', provider=P(), provider_consent=True)
        t = out['validation']['timings']
        self.assertTrue({'retrieval_ms', 'model_ms', 'validation_ms', 'total_ms'} <= set(t))
        self.assertGreaterEqual(t['total_ms'], t['model_ms'])
        self.assertEqual(len(out['claims']), 1)

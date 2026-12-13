"""Checks that keep each claim tied to the article that says it, and keep OCR misreadings out of answers."""
import unittest

from pipeline.arabic import index_text, normalize
from pipeline.intelligence import authorities_in, garbled_ratios, numbers_in, sanitize_answer
from pipeline.situations import NEWER_LAW_NOTICE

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


if __name__ == '__main__':
    unittest.main()

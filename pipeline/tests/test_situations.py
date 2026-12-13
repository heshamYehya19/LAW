import json
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.intelligence import answer_question
from pipeline.situations import detect_area

CASES = Path(__file__).resolve().parents[1] / 'evaluation' / 'situations.jsonl'
EXPECTED_AREA = {'dismissal': 'dismissal', 'unpaid_salary': 'wages', 'annual_leave': 'annual_leave', 'work_injury': 'work_injury',
                 'early_eviction': 'tenancy_eviction', 'unpaid_rent': 'tenancy_eviction', 'defective_product': 'consumer', 'contractor_delay': 'contract',
                 'bounced_cheque': 'cheque', 'unpaid_loan': 'debt', 'assault': 'assault', 'threats': 'threats',
                 'data_leak': 'data_privacy', 'civil_servant_leave': 'civil_service', 'inheritance': 'personal_status'}


class SituationTests(unittest.TestCase):
    def test_every_scenario_maps_to_its_area_of_law(self):
        for line in CASES.read_text(encoding='utf-8').splitlines():
            case = json.loads(line)
            with self.subTest(case['id']):
                self.assertEqual(detect_area(case['question'])['key'], EXPECTED_AREA[case['id']])

    def test_follow_up_takes_the_area_of_the_conversation(self):
        area = detect_area('وكم التعويض؟', ['فصلوني من الشغل بدون سبب'])
        self.assertEqual(area['key'], 'dismissal')
        self.assertTrue(area['from_context'])

    def test_formal_work_dismissal_is_distinguished_from_school(self):
        self.assertEqual(detect_area('الفصل من العمل')['key'], 'dismissal')
        area = detect_area('الفصل من الدراسة')
        self.assertTrue(area is None or area['key'] != 'dismissal')

    def test_employer_ending_my_employment_contract_is_not_generic_contract(self):
        for q in ('الشركة أنهت عقد عملي، ما هي حقوقي؟', 'الشركة فسخت عقد العمل'):
            with self.subTest(question=q):
                self.assertEqual(detect_area(q)['key'], 'dismissal')
        area = detect_area('الشركة أنهت عقد الإيجار')
        self.assertTrue(area is None or area['key'] != 'dismissal')

    def test_civil_servant_is_a_fact_not_the_subject(self):
        self.assertEqual(detect_area('أنا موظف حكومي وجاري ضربني')['key'], 'assault')

    def test_unrelated_question_has_no_area(self):
        self.assertIsNone(detect_area('ما هو تعريف العلامة التجارية؟'))

    def test_missing_law_is_never_answered_from_other_laws(self):
        with patch('pipeline.intelligence.retrieve') as retrieve, patch('pipeline.intelligence.configured_provider') as provider:
            result = answer_question(None, 'أبوي توفى، كيف بتنقسم الورثة؟', provider_consent=True)
        retrieve.assert_not_called()
        provider.assert_not_called()
        self.assertTrue(result['insufficient_evidence'])
        self.assertEqual(result['reason'], 'law_not_in_database')
        self.assertIn('الأحوال الشخصية', result['notice'])

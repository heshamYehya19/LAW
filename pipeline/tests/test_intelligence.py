import unittest
from unittest.mock import patch

from pipeline.intelligence import InvalidCitations, answer_question, validate_answer


def hit(identifier=1, verification='unverified'):
    return {'id': identifier, 'legislation': {'title': 'قانون', 'status': 'unknown'},
            'article': {'label': 'المادة 1', 'text': 'نص', 'verification': verification}}


class FakeProvider:
    def __init__(self, result):
        self.result = result
        self.called = False

    def answer(self, question, evidence):
        self.called = True
        return self.result


class IntelligenceTests(unittest.TestCase):
    def test_missing_evidence_abstains_without_provider(self):
        provider = FakeProvider({})
        with patch('pipeline.intelligence.search', return_value={'hits': []}):
            result = answer_question(None, 'سؤال قانوني', provider)
        self.assertTrue(result['insufficient_evidence'])
        self.assertFalse(provider.called)

    def test_rejected_evidence_is_excluded(self):
        provider = FakeProvider({})
        with patch('pipeline.intelligence.search', return_value={'hits': [hit(1, 'rejected')]}):
            self.assertTrue(answer_question(None, 'سؤال قانوني', provider)['insufficient_evidence'])
        self.assertFalse(provider.called)

    def test_valid_citation(self):
        result = {'claims': [{'text': 'نص', 'citations': [1]}], 'questions': [], 'insufficient_evidence': False}
        self.assertEqual(validate_answer(result, [hit()]), result)

    def test_invented_and_missing_citations_rejected(self):
        for citations in ([], [2], [True]):
            result = {'claims': [{'text': 'نص', 'citations': citations}], 'questions': [], 'insufficient_evidence': False}
            with self.subTest(citations=citations), self.assertRaises(InvalidCitations):
                validate_answer(result, [hit()])

    def test_empty_answer_must_abstain(self):
        with self.assertRaises(InvalidCitations):
            validate_answer({'claims': [], 'questions': [], 'insufficient_evidence': False}, [hit()])

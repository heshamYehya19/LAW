import unittest

from pipeline.convert_retrieval_review import convert
from pipeline.evaluate_retrieval import evaluate
from pipeline.prepare_retrieval_review import prepare


def hit():
    return {'id': 42, 'legislation': {'title': 'Example', 'status': 'unknown'},
            'article': {'label': 'Article 1', 'text': 'Example text', 'pageFrom': 1, 'pageTo': 1,
                        'verification': 'unverified', 'method': 'ocr'},
            'document': {'url': 'https://example.gov.jo/a.pdf', 'versionId': 7, 'sha256': 'a' * 64}}


class ReviewPacketTests(unittest.TestCase):
    def packet(self):
        return prepare([{'id': 'q1', 'question': 'example'}],
                       lambda _: {'hits': [hit()], 'reason': None}, 'abc')

    def test_packet_is_unreviewed_and_preserves_provenance(self):
        packet = self.packet()[0]
        self.assertFalse(packet['reviewed'])
        self.assertIsNone(packet['candidates'][0]['relevance'])
        self.assertEqual(packet['candidates'][0]['document_version_id'], 7)
        self.assertEqual(packet['candidates'][0]['verification'], 'unverified')
        with self.assertRaises(ValueError):
            convert([packet])

    def test_explicit_judgment_and_corpus_binding(self):
        row = self.packet()[0]
        row.update(reviewed=True, reviewer='reviewer', reviewed_at='2026-12-12T12:00:00+03:00', no_evidence=False)
        row['candidates'][0]['relevance'] = True
        cases = convert([row])
        self.assertEqual(cases[0]['relevant_ids'], ['42'])
        self.assertEqual(evaluate(cases, lambda _: [42], 'test', 'abc')['judged_cases'], 1)
        with self.assertRaises(ValueError):
            evaluate(cases, lambda _: [42], 'test', 'different')

    def test_no_evidence_requires_explicit_review_and_note(self):
        row = self.packet()[0]
        row.update(reviewed=True, reviewer='reviewer', reviewed_at='2026-12-12T12:00:00+03:00', no_evidence=True)
        row['candidates'][0]['relevance'] = False
        with self.assertRaises(ValueError):
            convert([row])
        row['review_note'] = 'Reviewed corpus scope'
        self.assertTrue(convert([row])[0]['no_evidence'])

    def test_requires_timezone_and_all_candidate_judgments(self):
        row = self.packet()[0]
        row.update(reviewed=True, reviewer='reviewer', reviewed_at='2026-12-12T12:00:00', no_evidence=False)
        with self.assertRaises(ValueError):
            convert([row])
        row['reviewed_at'] += '+03:00'
        with self.assertRaises(ValueError):
            convert([row])

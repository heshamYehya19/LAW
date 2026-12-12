import unittest
import os
import sqlite3
import tempfile
import json
import io
from pathlib import Path
from unittest.mock import patch

from pipeline.intelligence import InvalidCitations, answer_question, validate_answer, rank_hybrid, GroqProvider, ProviderUnavailable
from pipeline.embeddings import open_index, build_index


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
        with patch('pipeline.intelligence.retrieve', return_value={'hits': []}):
            result = answer_question(None, 'سؤال قانوني', provider)
        self.assertTrue(result['insufficient_evidence'])
        self.assertFalse(provider.called)

    def test_rejected_evidence_is_excluded(self):
        provider = FakeProvider({})
        with patch('pipeline.intelligence.retrieve', return_value={'hits': [hit(1, 'rejected')]}):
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

    def test_invented_inline_citation_rejected(self):
        result = {'claims': [{'text': 'نص [999]', 'citations': [1]}], 'questions': [], 'insufficient_evidence': False}
        with self.assertRaises(InvalidCitations):
            validate_answer(result, [hit()])

    def test_empty_answer_must_abstain(self):
        with self.assertRaises(InvalidCitations):
            validate_answer({'claims': [], 'questions': [], 'insufficient_evidence': False}, [hit()])

    def test_semantic_only_candidate_can_be_retrieved(self):
        corpus = sqlite3.connect(':memory:')
        corpus.execute('CREATE TABLE articles (id INTEGER, document_version_id INTEGER, text TEXT, superseded_at TEXT, verification_status TEXT)')
        corpus.execute("INSERT INTO articles VALUES (1, 2, 'نص', NULL, 'unverified')")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'index.db'
            index = open_index(path)
            build_index(corpus, index, lambda texts, model: [[1.0, 0.0]])
            index.close()
            provider = type('P', (), {'embed_query': lambda self, q: [1.0, 0.0]})()
            with patch('pipeline.intelligence.article_payload', return_value=hit()):
                hits, mode, fallback = rank_hybrid(corpus, 'سؤال', [], provider, path)
            self.assertEqual([h['id'] for h in hits], [1])
            self.assertEqual(mode, 'keyword_vector_rrf')
            self.assertIsNone(fallback)
        corpus.close()

    def test_missing_groq_key_is_unavailable(self):
        with patch.dict(os.environ, {'GROQ_API_KEY': ''}), self.assertRaises(ProviderUnavailable):
            GroqProvider()

    def test_groq_structured_response_and_usage(self):
        result = {'claims': [{'text': 'نص', 'citations': [1]}], 'questions': [], 'insufficient_evidence': False}
        payload = {'choices': [{'message': {'content': json.dumps(result)}}], 'usage': {'prompt_tokens': 4, 'completion_tokens': 3, 'total_tokens': 7}}
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-key'}), patch('pipeline.intelligence.urllib.request.urlopen', return_value=io.BytesIO(json.dumps(payload).encode())):
            provider = GroqProvider()
            self.assertEqual(validate_answer(provider.answer('سؤال', []), [hit()]), result)
            self.assertEqual(provider.usage['total_tokens'], 7)

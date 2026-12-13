import unittest
import os
import sqlite3
import tempfile
import json
import io
from pathlib import Path
from unittest.mock import patch

from pipeline.intelligence import InvalidCitations, answer_question, validate_answer, rank_hybrid, GroqProvider, ProviderUnavailable, ProviderConsentRequired, approved_evidence, evidence_status, UNVERIFIED_NOTICE
from pipeline.embeddings import open_index, build_index


def hit(identifier=1, verification='unverified'):
    return {'id': identifier, 'legislation': {'title': 'قانون', 'status': 'unknown'},
            'article': {'label': 'المادة 1', 'text': 'نص', 'verification': verification}}


def reviewed_hit():
    return {'id': 1, 'legislation': {'title': 'قانون', 'status': 'in_force', 'statusNote': 'reviewed against source'},
            'article': {'label': 'المادة 1', 'text': 'نص', 'verification': 'verified', 'verifiedBy': 'reviewer',
                        'verifiedAt': '2026-01-01', 'kind': 'article', 'number': 1, 'pageFrom': 2, 'superseded': False},
            'document': {'url': 'https://www.moj.gov.jo/test.pdf', 'versionId': 1, 'isCurrent': True, 'sha256': 'a' * 64}}


def official_unverified_hit(identifier=1):
    h = reviewed_hit()
    h['id'] = identifier
    h['legislation'].update(status='unknown')
    h['article'].update(verification='unverified', verifiedBy=None, verifiedAt=None, kind='unnumbered', number=None,
                        text='يستحق العامل اجازة سنوية بأجر كامل مدتها اربعة عشر يوما عن كل سنة خدمة')
    return h


class FakeProvider:
    def __init__(self, result):
        self.result = result
        self.called = False

    def answer(self, question, evidence):
        self.called = True
        return self.result


class RecoveredCorpusTests(unittest.TestCase):
    @unittest.skipUnless(os.getenv('LAW_TEST_RECOVERED_DB'), 'recovered corpus not configured')
    def test_employment_contract_termination_retrieves_labour_sources(self):
        from pipeline import db
        con = db.connect_ro(os.environ['LAW_TEST_RECOVERED_DB'])
        self.addCleanup(con.close)
        with patch.dict(os.environ, {'LAW_ENABLE_SEMANTIC': '0', 'LAW_ALLOW_UNVERIFIED': '1'}):
            result = answer_question(con, 'الشركة أنهت عقد عملي، ما هي حقوقي؟', evidence_only=True)
        self.assertEqual(result['area']['key'], 'dismissal')
        self.assertTrue(result['sources'])
        self.assertTrue(any('قانون العمل' in h['legislation']['title'] for h in result['sources']))
        self.assertEqual(result['claims'], [])

    @unittest.skipUnless(os.getenv('LAW_TEST_RECOVERED_DB'), 'recovered corpus not configured')
    def test_unverified_corpus_abstains_without_provider_call(self):
        path = Path(os.environ['LAW_TEST_RECOVERED_DB']).resolve()
        con = sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)
        con.row_factory = sqlite3.Row
        self.addCleanup(con.close)
        cases = Path(__file__).resolve().parents[1] / 'evaluation' / 'diagnostic_unreviewed.jsonl'
        question = json.loads(cases.read_text(encoding='utf-8').splitlines()[0])['question']
        with patch.dict(os.environ, {'LAW_ENABLE_SEMANTIC': '0', 'LAW_ALLOW_UNVERIFIED': '0'}), patch('pipeline.intelligence.configured_provider') as provider:
            result = answer_question(con, question, provider_consent=True)
        self.assertTrue(result['insufficient_evidence'])
        self.assertEqual(result['evidence_reason'], 'no_approved_evidence')
        self.assertEqual(result['claims'], [])
        self.assertEqual(result['sources'], [])
        provider.assert_not_called()


class IntelligenceTests(unittest.TestCase):
    def test_ambiguous_sick_followup_asks_about_employment_before_search(self):
        with patch('pipeline.intelligence.retrieve') as retrieve, patch('pipeline.intelligence.configured_provider') as provider:
            result = answer_question(None, 'وكم يوم بيحقلي بالسنة؟', context=['مرضت وجبت تقرير طبي من الدكتور'],
                                     evidence_only=True)
        self.assertEqual(result['reason'], 'needs_facts')
        self.assertTrue(any('العمل' in q for q in result['questions']))
        self.assertFalse(result['sources'])
        retrieve.assert_not_called()
        provider.assert_not_called()

    def test_ambiguous_sick_followup_does_not_use_optional_model_understanding(self):
        with patch.dict(os.environ, {'LAW_MODEL_UNDERSTANDING': '1'}), \
             patch('pipeline.intelligence.configured_provider') as provider, patch('pipeline.intelligence.retrieve') as retrieve:
            result = answer_question(None, 'وكم يوم بيحقلي بالسنة؟', context=['مرضت وجبت تقرير طبي من الدكتور'],
                                     provider_consent=True)
        self.assertEqual(result['reason'], 'needs_facts')
        provider.assert_not_called()
        retrieve.assert_not_called()

    def test_ambiguous_compensation_asks_for_context_without_search_or_provider(self):
        with patch('pipeline.intelligence.retrieve') as retrieve, patch('pipeline.intelligence.configured_provider') as provider:
            result = answer_question(None, 'التعويض عن الفصل', evidence_only=True)
        self.assertEqual(result['reason'], 'needs_facts')
        self.assertTrue(result['questions'])
        retrieve.assert_not_called()
        provider.assert_not_called()

    def test_broad_worker_rights_asks_which_situation(self):
        with patch('pipeline.intelligence.retrieve') as retrieve:
            result = answer_question(None, 'حقوق العامل', evidence_only=True)
        self.assertEqual(result['reason'], 'needs_facts')
        self.assertTrue(result['questions'])
        retrieve.assert_not_called()

    def test_evidence_only_never_calls_provider(self):
        provider = FakeProvider({})
        with patch('pipeline.intelligence.retrieve', return_value={'hits': [reviewed_hit()]}), \
             patch.dict(os.environ, {'LAW_ENABLE_SEMANTIC': '0'}):
            result = answer_question(None, 'سؤال قانوني', provider, evidence_only=True)
        self.assertEqual([h['id'] for h in result['sources']], [1])
        self.assertEqual(result['claims'], [])
        self.assertTrue(result['insufficient_evidence'])
        self.assertFalse(provider.called)

    def test_unverified_evidence_never_reaches_provider(self):
        provider = FakeProvider({})
        with patch('pipeline.intelligence.retrieve', return_value={'hits': [hit(1)]}), patch.dict(os.environ, {'LAW_ENABLE_SEMANTIC': '0'}):
            result = answer_question(None, 'سؤال قانوني', provider, provider_consent=True)
        self.assertTrue(result['insufficient_evidence'])
        self.assertEqual(result['evidence_reason'], 'no_approved_evidence')
        self.assertFalse(provider.called)

    def test_verified_record_needs_explicit_provider_consent(self):
        provider = FakeProvider({'claims': [{'text': 'نص', 'citations': [1]}], 'questions': [], 'insufficient_evidence': False})
        with patch('pipeline.intelligence.retrieve', return_value={'hits': [reviewed_hit()]}), patch.dict(os.environ, {'LAW_ENABLE_SEMANTIC': '0'}):
            with self.assertRaises(ProviderConsentRequired):
                answer_question(None, 'سؤال قانوني', provider)
            self.assertFalse(provider.called)
        self.assertFalse(provider.called)

    def test_evidence_gate_rejects_missing_provenance_and_uncertain_status(self):
        h = reviewed_hit()
        self.assertTrue(approved_evidence(h))
        for key, value in [('status', 'unknown'), ('statusNote', None)]:
            h = reviewed_hit()
            h['legislation'][key] = value
            self.assertFalse(approved_evidence(h))
        for key, value in [('verifiedAt', None), ('number', None), ('pageFrom', None), ('superseded', True)]:
            h = reviewed_hit()
            h['article'][key] = value
            self.assertFalse(approved_evidence(h))
        for key, value in [('sha256', None), ('isCurrent', False), ('url', 'https://example.com/a')]:
            h = reviewed_hit()
            h['document'][key] = value
            self.assertFalse(approved_evidence(h))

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

    def test_unverified_official_text_is_used_and_disclosed(self):
        answer = {'claims': [{'text': 'يستحق العامل اجازة سنوية بأجر كامل مدتها اربعة عشر يوما', 'citations': [1]}], 'questions': [], 'insufficient_evidence': False}
        provider = FakeProvider(answer)
        with patch('pipeline.intelligence.retrieve', return_value={'hits': [official_unverified_hit()]}), patch.dict(os.environ, {'LAW_ENABLE_SEMANTIC': '0', 'LAW_ALLOW_UNVERIFIED': '1'}):
            result = answer_question(None, 'سؤال قانوني', provider, provider_consent=True)
        self.assertTrue(provider.called)
        self.assertFalse(result['insufficient_evidence'])
        self.assertEqual(result['sources'][0]['evidenceStatus'], 'unverified')
        self.assertEqual(result['evidence_disclosure'], {'verified_sources': 0, 'unverified_sources': 1, 'notice': UNVERIFIED_NOTICE})

    def test_unverified_text_never_counts_as_verified(self):
        self.assertEqual(evidence_status(reviewed_hit()), 'verified')
        with patch.dict(os.environ, {'LAW_ALLOW_UNVERIFIED': '1'}):
            self.assertEqual(evidence_status(official_unverified_hit()), 'unverified')
            for path, key, value in [('legislation', 'status', 'repealed'), ('article', 'verification', 'rejected'), ('article', 'superseded', True),
                                     ('article', 'kind', 'preamble'), ('document', 'url', 'https://example.com/a.pdf'), ('document', 'sha256', None)]:
                h = official_unverified_hit()
                h[path][key] = value
                self.assertIsNone(evidence_status(h), (path, key, value))
        with patch.dict(os.environ, {'LAW_ALLOW_UNVERIFIED': '0'}):
            self.assertIsNone(evidence_status(official_unverified_hit()))

    def test_groq_stream_passes_each_finished_claim_and_validates(self):
        text = json.dumps({'claims': [{'text': 'أولى', 'citations': [1]}, {'text': 'ثانية', 'citations': [1]}], 'insufficient_evidence': False, 'questions': ['؟']}, ensure_ascii=False)
        pieces = [text[i:i + 7] for i in range(0, len(text), 7)]
        body = ''.join('data: ' + json.dumps({'choices': [{'delta': {'content': p}}]}) + '\n\n' for p in pieces)
        body += 'data: ' + json.dumps({'choices': [], 'x_groq': {'usage': {'prompt_tokens': 5, 'completion_tokens': 9, 'total_tokens': 14}}}) + '\n\ndata: [DONE]\n\n'
        seen = []
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-key'}), patch('pipeline.intelligence.urllib.request.urlopen', return_value=io.BytesIO(body.encode())) as post:
            provider = GroqProvider()
            raw = provider.answer('سؤال', [], on_claims=lambda c: seen.append(len(c)))
        self.assertTrue(json.loads(post.call_args[0][0].data)['stream'])
        self.assertEqual(seen, [1, 2])
        self.assertEqual([c['text'] for c in raw['claims']], ['أولى', 'ثانية'])
        self.assertEqual(provider.usage['total_tokens'], 14)

    def test_groq_malformed_stream_falls_back_to_structured(self):
        result = {'claims': [{'text': 'نص', 'citations': [1]}], 'questions': [], 'insufficient_evidence': False}
        bad = io.BytesIO(('data: ' + json.dumps({'choices': [{'delta': {'content': 'لا أعرف'}}]}) + '\n\ndata: [DONE]\n\n').encode())
        good = io.BytesIO(json.dumps({'choices': [{'message': {'content': json.dumps(result)}}], 'usage': {}}).encode())
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-key'}), patch('pipeline.intelligence.urllib.request.urlopen', side_effect=[bad, good]):
            self.assertEqual(GroqProvider().answer('سؤال', [], on_claims=lambda c: None), result)

    def test_groq_rate_limit_waits_for_retry_after_then_streams(self):
        import urllib.error
        text = json.dumps({'claims': [{'text': 'أولى', 'citations': [1]}], 'insufficient_evidence': False, 'questions': []}, ensure_ascii=False)
        ok = io.BytesIO(('data: ' + json.dumps({'choices': [{'delta': {'content': text}}]}) + '\n\ndata: [DONE]\n\n').encode())
        limited = urllib.error.HTTPError('u', 429, 'rate', {'retry-after': '2'}, None)
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-key', 'GROQ_FALLBACK_MODELS': ''}), patch('pipeline.intelligence.urllib.request.urlopen', side_effect=[limited, ok]), \
                patch('pipeline.intelligence.time.sleep') as sleep:
            raw = GroqProvider().answer('سؤال', [], on_claims=lambda c: None)
        sleep.assert_called_once_with(2.0)
        self.assertEqual(raw['claims'][0]['text'], 'أولى')

    def test_groq_long_rate_limit_is_unavailable(self):
        import urllib.error
        limited = urllib.error.HTTPError('u', 429, 'rate', {'retry-after': '50'}, None)
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-key', 'GROQ_FALLBACK_MODELS': 'b'}), patch('pipeline.intelligence.urllib.request.urlopen', side_effect=[limited, limited]):
            with self.assertRaises(ProviderUnavailable):
                GroqProvider().answer('سؤال', [], on_claims=lambda c: None)

    def test_groq_rate_limit_switches_to_fallback_model_at_once(self):
        import urllib.error
        text = json.dumps({'claims': [{'text': 'أولى', 'citations': [1]}], 'insufficient_evidence': False, 'questions': []}, ensure_ascii=False)
        ok = io.BytesIO(('data: ' + json.dumps({'choices': [{'delta': {'content': text}}]}) + '\n\ndata: [DONE]\n\n').encode())
        limited = urllib.error.HTTPError('u', 429, 'rate', {'retry-after': '30'}, None)
        with patch.dict(os.environ, {'GROQ_API_KEY': 'test-key', 'GROQ_MODEL': 'a', 'GROQ_FALLBACK_MODELS': 'b'}), \
                patch('pipeline.intelligence.urllib.request.urlopen', side_effect=[limited, ok]) as post, patch('pipeline.intelligence.time.sleep') as sleep:
            provider = GroqProvider()
            provider.answer('سؤال', [], on_claims=lambda c: None)
        sleep.assert_not_called()
        self.assertEqual(json.loads(post.call_args[0][0].data)['model'], 'b')
        self.assertEqual((provider.model, provider.fallback_used), ('b', True))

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

import json
import os
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from pipeline.api import Handler, _requests


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.url = 'http://127.0.0.1:' + str(cls.server.server_port)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join()

    def setUp(self):
        _requests.clear()

    def request(self, path, payload=None, token=None, content_type='application/json'):
        headers = {'Content-Type': content_type}
        if token:
            headers['Authorization'] = 'Bearer ' + token
        data = json.dumps(payload).encode() if payload is not None else None
        request = urllib.request.Request(self.url + path, data=data, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                return response.status, response.read().decode()
        except urllib.error.HTTPError as exc:
            return exc.code, exc.read().decode()

    def test_authentication_and_input_validation(self):
        with patch.dict(os.environ, {'LAW_API_TOKEN': 'test-token'}):
            self.assertEqual(self.request('/api/v1/assistant', {'question': 'سؤال قانوني'})[0], 401)
            self.assertEqual(self.request('/api/v1/assistant', {'question': 'abc'}, 'test-token')[0], 400)
            self.assertEqual(self.request('/api/v1/assistant', {'question': 'سؤال قانوني'}, 'test-token', 'text/plain')[0], 415)

    def test_abstention_is_buffered_for_stream(self):
        result = {'claims': [], 'questions': [], 'insufficient_evidence': True, 'sources': [], 'retrieval': 'keyword_fts5', 'retrieval_fallback': None, 'usage': None}
        with patch.dict(os.environ, {'LAW_API_TOKEN': 'test-token'}), patch('pipeline.api.db.connect_ro') as db, patch('pipeline.api.answer_question', return_value=result):
            status, body = self.request('/api/v1/assistant/stream', {'question': 'سؤال قانوني'}, 'test-token')
        self.assertEqual(status, 200)
        self.assertIn('event: answer', body)
        self.assertIn('event: done', body)
        db.return_value.close.assert_called_once()

    def test_provider_failure_has_no_sensitive_detail(self):
        from pipeline.intelligence import ProviderUnavailable
        with patch.dict(os.environ, {'LAW_API_TOKEN': 'test-token'}), patch('pipeline.api.db.connect_ro'), patch('pipeline.api.answer_question', side_effect=ProviderUnavailable('secret')):
            status, body = self.request('/api/v1/assistant', {'question': 'سؤال قانوني'}, 'test-token')
        self.assertEqual(status, 503)
        self.assertNotIn('secret', body)

    def test_legacy_requires_opt_in(self):
        with patch.dict(os.environ, {'LAW_API_TOKEN': 'test-token', 'LAW_LEGACY_AI_ENABLED': '0'}), patch('pipeline.api.answer_question') as answer:
            status, body = self.request('/api/explain', {'question': 'سؤال قانوني', 'articleIds': [1]}, 'test-token')
        self.assertEqual(status, 501)
        self.assertIn('consent_required', body)
        answer.assert_not_called()

    def test_legacy_returns_only_displayed_citations(self):
        result = {'claims': [{'text': 'نص', 'citations': [2]}], 'insufficient_evidence': False}
        with patch.dict(os.environ, {'LAW_API_TOKEN': 'test-token', 'LAW_LEGACY_AI_ENABLED': '1'}), patch('pipeline.api.db.connect_ro'), patch('pipeline.api.answer_question', return_value=result):
            status, body = self.request('/api/explain', {'question': 'سؤال قانوني', 'articleIds': [1]}, 'test-token')
        self.assertEqual(status, 503)
        self.assertNotIn('نص', body)

    def test_context_validation(self):
        with patch.dict(os.environ, {'LAW_API_TOKEN': 'test-token'}):
            self.assertEqual(self.request('/api/v1/assistant', {'question': 'سؤال قانوني', 'context': ['a'] * 4}, 'test-token')[0], 400)
            self.assertEqual(self.request('/api/v1/simulate', {'question': 'سؤال قانوني', 'facts': [False]}, 'test-token')[0], 400)
            self.assertEqual(self.request('/api/v1/assistant', {'question': 'سؤال قانوني', 'provider_consent': 'yes'}, 'test-token')[0], 400)

    def test_provider_consent_error_is_explicit(self):
        from pipeline.intelligence import ProviderConsentRequired
        with patch.dict(os.environ, {'LAW_API_TOKEN': 'test-token'}), patch('pipeline.api.db.connect_ro'), patch('pipeline.api.answer_question', side_effect=ProviderConsentRequired()):
            status, body = self.request('/api/v1/assistant', {'question': 'سؤال قانوني'}, 'test-token')
        self.assertEqual(status, 403)
        self.assertEqual(json.loads(body)['error']['code'], 'provider_consent_required')

    def test_evidence_endpoint_reuses_assistant_without_provider(self):
        result = {'claims': [], 'sources': [], 'insufficient_evidence': True}
        with patch.dict(os.environ, {'LAW_API_TOKEN': 'test-token'}), patch('pipeline.api.db.connect_ro'), \
             patch('pipeline.api.answer_question', return_value=result) as answer:
            status, body = self.request('/api/v1/assistant/evidence', {'question': 'سؤال قانوني', 'context': ['سياق سابق']}, 'test-token')
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), result)
        self.assertTrue(answer.call_args.kwargs['evidence_only'])
        self.assertEqual(answer.call_args.kwargs['context'], ['سياق سابق'])
        self.assertNotIn('provider_consent', answer.call_args.kwargs)

    def test_simulation_uses_provided_facts(self):
        result = {'claims': [], 'questions': [], 'insufficient_evidence': True, 'sources': [], 'retrieval': 'keyword_fts5'}
        with patch.dict(os.environ, {'LAW_API_TOKEN': 'test-token'}), patch('pipeline.api.db.connect_ro'), patch('pipeline.api.answer_question', return_value=result) as answer:
            status, body = self.request('/api/v1/simulate', {'question': 'سؤال قانوني', 'facts': ['عقد محدد المدة']}, 'test-token')
        self.assertEqual(status, 200)
        self.assertIn('simulation_notice', json.loads(body))
        self.assertEqual(answer.call_args.kwargs['context'], ['عقد محدد المدة'])

    def test_original_path_cannot_escape_raw_directory(self):
        with patch('pipeline.api.db.connect_ro') as connect:
            connect.return_value.execute.return_value.fetchone.return_value = {'path': '../private.pdf'}
            self.assertEqual(self.request('/api/original/1')[0], 404)

    @unittest.skipUnless(os.getenv('LAW_TEST_RECOVERED_DB'), 'recovered corpus path not supplied')
    def test_recovered_database_api(self):
        env = {'LAW_DB_PATH': os.environ['LAW_TEST_RECOVERED_DB'], 'LAW_API_TOKEN': 'test-token'}
        with patch.dict(os.environ, env):
            status, body = self.request('/api/v1/data-quality', token='test-token')
            self.assertEqual(status, 200)
            self.assertGreaterEqual(json.loads(body)['articlesLive'], 5192)
            status, body = self.request('/api/v1/legislation?page=1&page_size=2', token='test-token')
            self.assertEqual(status, 200)
            self.assertEqual(len(json.loads(body)['items']), 2)
            self.assertEqual(self.request('/api/v1/legislation?page_size=101', token='test-token')[0], 400)
            self.assertEqual(self.request('/api/v1/graph?page=1&page_size=2', token='test-token')[0], 200)

    @unittest.skipUnless(os.getenv('LAW_TEST_RECOVERED_DB') and os.getenv('LAW_TEST_SOURCE_ROOT'), 'recovered corpus or originals path not supplied')
    def test_preserved_original_pdf(self):
        from pipeline.db import connect_ro
        con = connect_ro(os.environ['LAW_TEST_RECOVERED_DB'])
        root = Path(os.environ['LAW_TEST_SOURCE_ROOT'])
        try:
            version = next(row['id'] for row in con.execute('SELECT id, path FROM document_versions') if (root / row['path']).is_file() and row['path'].lower().endswith('.pdf'))
        finally:
            con.close()
        env = {'LAW_DB_PATH': os.environ['LAW_TEST_RECOVERED_DB'], 'LAW_SOURCE_ROOT': str(root)}
        with patch.dict(os.environ, env), urllib.request.urlopen(self.url + '/api/original/' + str(version), timeout=5) as response:
            self.assertEqual(response.status, 200)
            self.assertEqual(response.headers.get_content_type(), 'application/pdf')
            self.assertEqual(response.read(5), b'%PDF-')

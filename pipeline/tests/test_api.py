import json
import os
import threading
import unittest
import urllib.error
import urllib.request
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

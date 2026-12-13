import io
import json
import os
import unittest
from unittest.mock import patch

from pipeline.intelligence import GeminiProvider, ProviderUnavailable, configured_provider


class GeminiTests(unittest.TestCase):
    def test_explicit_selection_and_structured_answer(self):
        answer = {'situation': '', 'claims': [], 'questions': [], 'insufficient_evidence': True}
        response = {'choices': [{'message': {'content': json.dumps(answer)}}],
                    'usage': {'prompt_tokens': 10, 'completion_tokens': 5, 'total_tokens': 15}}
        with patch.dict(os.environ, {'LAW_AI_PROVIDER': 'gemini', 'GEMINI_API_KEY': 'dummy'}, clear=True), \
             patch('pipeline.intelligence.urllib.request.urlopen', return_value=io.BytesIO(json.dumps(response).encode())) as post:
            provider = configured_provider()
            self.assertIsInstance(provider, GeminiProvider)
            self.assertEqual(provider.answer('fictional question', []), answer)
            request = post.call_args.args[0]
            self.assertEqual(request.full_url, 'https://generativelanguage.googleapis.com/v1beta/openai/chat/completions')
            self.assertEqual(json.loads(request.data)['response_format']['type'], 'json_schema')
            self.assertEqual(provider.usage['total_tokens'], 15)

    def test_missing_key_does_not_fall_back(self):
        with patch.dict(os.environ, {'LAW_AI_PROVIDER': 'gemini'}, clear=True):
            with self.assertRaises(ProviderUnavailable):
                configured_provider()

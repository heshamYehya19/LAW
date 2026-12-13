import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline.api import load_config


class ConfigTests(unittest.TestCase):
    def test_whitespace_and_existing_environment_precedence(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / 'test.env'
            config.write_text('GROQ_API_KEY = "test-key"\nOPENAI_API_KEY = ignored\nNOT_ALLOWED = x\n', encoding='utf-8')
            with patch.dict(os.environ, {'LAW_ENV_FILE': str(config), 'OPENAI_API_KEY': 'existing'}, clear=True):
                load_config()
                self.assertEqual(os.environ['GROQ_API_KEY'], 'test-key')
                self.assertEqual(os.environ['OPENAI_API_KEY'], 'existing')
                self.assertNotIn('NOT_ALLOWED', os.environ)

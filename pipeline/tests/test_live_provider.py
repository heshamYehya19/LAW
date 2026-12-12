"""Explicit live test: a real Arabic question through retrieval -> the configured LLM provider -> citation validation.
With a remote provider (OpenAI/Groq) this sends the question and public legal excerpts and incurs usage; with Ollama it
stays on the machine. Enable with LAW_TEST_LIVE_AI=1 and LAW_TEST_RECOVERED_DB=<path to the corpus>."""
import os
import unittest

from pipeline import db
from pipeline.api import load_config
from pipeline.intelligence import answer_question, configured_provider, validate_answer


@unittest.skipUnless(os.getenv('LAW_TEST_LIVE_AI') == '1' and os.getenv('LAW_TEST_RECOVERED_DB'), 'live provider test not enabled')
class LiveProviderTests(unittest.TestCase):
    def test_real_question_is_answered_from_real_articles(self):
        load_config()
        provider = configured_provider()
        con = db.connect_ro(os.environ['LAW_TEST_RECOVERED_DB'])
        try:
            result = answer_question(con, 'ما هي اللغة الرسمية في الأردن حسب الدستور؟', provider=provider)
            self.assertEqual(result['provider'], provider.name)
            self.assertTrue(result['usage'] and result['usage'].get('output_tokens'), 'no generation recorded')
            self.assertTrue(result['sources'], 'no evidence reached the model')
            self.assertTrue(result['claims'], 'model abstained on a question the constitution answers')
            validate_answer({k: result[k] for k in ('claims', 'questions', 'insufficient_evidence')}, result['sources'])
            cited = {i for c in result['claims'] for i in c['citations']}
            live = {r[0] for r in con.execute(f'SELECT id FROM articles WHERE superseded_at IS NULL AND id IN ({",".join("?" * len(cited))})', list(cited))}
            self.assertEqual(cited, live, 'a citation is not a live database article')
            # Article 15364: "الإسلام دين الدولة واللغة العربية لغتها الرسمية" (verified by reading the database).
            self.assertIn(15364, cited)
        finally:
            con.close()


if __name__ == '__main__':
    unittest.main()

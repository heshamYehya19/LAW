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
            result = answer_question(con, 'ما هي اللغة الرسمية في الأردن حسب الدستور؟', provider=provider, provider_consent=True)
            self.assertEqual(result['provider'], provider.name)
            self.assertTrue(result['usage'] and result['usage'].get('output_tokens'), 'no generation recorded')
            self.assertTrue(result['sources'], 'no evidence reached the model')
            self.assertTrue(result['claims'], 'model abstained on a question the constitution answers')
            validate_answer({k: result[k] for k in ('claims', 'questions', 'insufficient_evidence')}, result['sources'])
            cited = {i for c in result['claims'] for i in c['citations']}
            live = {r[0] for r in con.execute(f'SELECT id FROM articles WHERE superseded_at IS NULL AND id IN ({",".join("?" * len(cited))})', list(cited))}
            self.assertEqual(cited, live, 'a citation is not a live database article')
            # This ID was checked against the database, not professionally verified.
            self.assertIn(15364, cited)
        finally:
            con.close()


@unittest.skipUnless(os.getenv('LAW_TEST_LIVE_CLASSIFICATION') == '1', 'live classification test not enabled')
class LiveClassificationTests(unittest.TestCase):
    def test_distinguishes_employment_and_education(self):
        # Only fictional questions are sent; no database excerpts or user conversations.
        load_config()
        provider = configured_provider()
        self.assertTrue(hasattr(provider, 'classify'), 'configured provider cannot classify')
        instruction = ('Return JSON with keys domain and missing_facts. domain must be employment, education, '
                       'or unknown. Do not infer facts not stated. missing_facts must be a list of short strings.')
        for question, expected in [('فنشني من الشغل', 'employment'), ('الجامعة فصلتني من الدراسة', 'education')]:
            with self.subTest(question=question):
                response = provider.classify(instruction, question)
                self.assertEqual(response.get('domain'), expected)


if __name__ == '__main__':
    unittest.main()

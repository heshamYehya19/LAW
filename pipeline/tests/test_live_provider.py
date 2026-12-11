"""Explicit live test; sends a public legal excerpt and incurs provider usage."""
import os
import unittest

from pipeline import db
from pipeline.api import load_config
from pipeline.intelligence import GroqProvider, validate_answer
from pipeline.search import search


@unittest.skipUnless(os.getenv('LAW_TEST_LIVE_AI') == '1', 'live provider test not enabled')
class LiveProviderTests(unittest.TestCase):
    def test_groq_answer_with_recovered_evidence(self):
        load_config()
        con = db.connect_ro(os.environ['LAW_TEST_RECOVERED_DB'])
        try:
            hits = [h for h in search(con, 'إنهاء عقد العمل إشعار', 4)['hits'] if h['article']['verification'] != 'rejected']
        finally:
            con.close()
        self.assertTrue(hits)
        evidence = [{'id': h['id'], 'title': h['legislation']['title'], 'label': h['article']['label'],
                     'text': h['article']['text'][:6000], 'status': h['legislation']['status'],
                     'verification': h['article']['verification']} for h in hits]
        answer = GroqProvider().answer('ما الذي تقوله النصوص عن إنهاء عقد العمل بإشعار؟', evidence)
        validate_answer(answer, hits)

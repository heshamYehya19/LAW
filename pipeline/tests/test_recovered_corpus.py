"""Opt-in checks against the recovered working copy, never against the original."""
import os
import unittest

from pipeline import db
from pipeline.search import search, stats


@unittest.skipUnless(os.getenv('LAW_TEST_RECOVERED_DB'), 'recovered corpus path not supplied')
class RecoveredCorpusTests(unittest.TestCase):
    def setUp(self):
        self.con = db.connect_ro(os.environ['LAW_TEST_RECOVERED_DB'])

    def tearDown(self):
        self.con.close()

    def test_integrity_and_preserved_records(self):
        self.assertEqual(self.con.execute('PRAGMA integrity_check').fetchone()[0], 'ok')
        s = stats(self.con)
        self.assertGreaterEqual(s['articlesLive'], 5192)
        self.assertGreaterEqual(s['legislation'], 88)
        self.assertEqual(self.con.execute('SELECT count(*) FROM verification_log').fetchone()[0], 0)

    def test_arabic_search_returns_traceable_articles(self):
        result = search(self.con, 'إنهاء عقد العمل إشعار', 4)
        self.assertTrue(result['hits'])
        for hit in result['hits']:
            self.assertTrue(hit['id'])
            self.assertTrue(hit['document']['url'])
            self.assertIsNotNone(hit['document']['versionId'])
            self.assertTrue(hit['article']['text'])

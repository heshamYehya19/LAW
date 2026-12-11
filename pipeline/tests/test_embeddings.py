import sqlite3
import unittest

from pipeline.embeddings import build_index, open_index, vector_search


class EmbeddingTests(unittest.TestCase):
    def setUp(self):
        self.corpus = sqlite3.connect(':memory:')
        self.corpus.execute('CREATE TABLE articles (id INTEGER, document_version_id INTEGER, text TEXT, superseded_at TEXT, verification_status TEXT)')
        self.corpus.execute("INSERT INTO articles VALUES (1, 4, 'نص قانوني', NULL, 'unverified')")
        self.index = open_index(':memory:')
        self.calls = []

    def tearDown(self):
        self.corpus.close()
        self.index.close()

    def embed(self, texts, model):
        self.calls.append(texts)
        return [[1.0, 0.0] for _ in texts]

    def test_incremental_and_changed_text(self):
        self.assertEqual(build_index(self.corpus, self.index, self.embed), 1)
        self.assertEqual(build_index(self.corpus, self.index, self.embed), 0)
        self.assertEqual(vector_search(self.corpus, self.index, [1.0, 0.0])[0][1], 1)
        self.corpus.execute("UPDATE articles SET text='نص آخر'")
        self.assertEqual(vector_search(self.corpus, self.index, [1.0, 0.0]), [])
        self.assertEqual(build_index(self.corpus, self.index, self.embed), 1)

    def test_rejected_and_historical_not_returned(self):
        build_index(self.corpus, self.index, self.embed)
        for update in ("verification_status='rejected'", "superseded_at='2025'"):
            self.corpus.execute("UPDATE articles SET verification_status='unverified', superseded_at=NULL")
            self.corpus.execute('UPDATE articles SET ' + update)
            self.assertEqual(vector_search(self.corpus, self.index, [1.0, 0.0]), [])

    def test_invalid_provider_output_does_not_write(self):
        with self.assertRaises(ValueError):
            build_index(self.corpus, self.index, lambda texts, model: [[float('nan')]])
        self.assertEqual(self.index.execute('SELECT count(*) FROM embeddings').fetchone()[0], 0)

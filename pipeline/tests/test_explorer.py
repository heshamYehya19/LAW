import sqlite3
import unittest
from unittest.mock import patch

from pipeline.explorer import amendment_page, articles_page, legislation_page, page_args, compare_articles


class ExplorerTests(unittest.TestCase):
    def setUp(self):
        self.con = sqlite3.connect(':memory:')
        self.con.row_factory = sqlite3.Row
        self.con.executescript('''
            CREATE TABLE legislation (id INTEGER, official_title TEXT, leg_type TEXT, number INTEGER, year INTEGER, issuing_authority TEXT, publication_date TEXT, status TEXT, consolidation TEXT);
            CREATE TABLE amendments (id INTEGER, amending_legislation_id INTEGER, target_title TEXT, target_legislation_id INTEGER, match_method TEXT);
            CREATE TABLE articles (id INTEGER, legislation_id INTEGER, document_version_id INTEGER, seq INTEGER, superseded_at TEXT);
            INSERT INTO legislation VALUES (1, 'قانون', 'law', NULL, NULL, NULL, NULL, 'unknown', 'unknown');
            INSERT INTO amendments VALUES (1, 1, 'قانون آخر', NULL, NULL);
        ''')

    def tearDown(self):
        self.con.close()

    def test_pagination_validation(self):
        self.assertEqual(page_args({}), (1, 20))
        for params in ({'page': ['0']}, {'page_size': ['101']}, {'page': ['bad']}):
            with self.subTest(params=params), self.assertRaises(ValueError):
                page_args(params)

    def test_legislation_and_amendment_are_actual_records(self):
        self.assertEqual(legislation_page(self.con, 1, 20)['items'][0]['status'], 'unknown')
        self.assertIsNone(amendment_page(self.con, 1, 20)['items'][0]['target_legislation_id'])
        self.assertEqual(articles_page(self.con, 1, 1, 20)['total'], 0)

    def test_compare_requires_same_known_article(self):
        before = {'legislation': {'id': 1}, 'article': {'number': 2, 'kind': 'article', 'text': 'قديم'}}
        after = {'legislation': {'id': 1}, 'article': {'number': 2, 'kind': 'article', 'text': 'جديد'}}
        with patch('pipeline.explorer.article_payload', side_effect=[before, after]):
            result = compare_articles(self.con, 1, 2)
        self.assertEqual(result['changes'][0]['operation'], 'replace')
        after['article']['number'] = None
        with patch('pipeline.explorer.article_payload', side_effect=[before, after]), self.assertRaises(ValueError):
            compare_articles(self.con, 1, 2)

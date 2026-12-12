import csv
import json
import sqlite3
import tempfile
import unittest
from pathlib import Path

from pipeline.preprocess_hashem import prepare
from pipeline.search_hashem_preview import search_preview


def write_csv(path, columns, rows):
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


class HashemPreprocessingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.inputs = self.root / 'inputs'
        self.inputs.mkdir()
        write_csv(self.inputs / 'legal_documents.csv', ['id', 'title', 'year', 'source_url'], [
            {'id': 'd1', 'title': 'قانون العمل', 'year': '2022', 'source_url': 'https://www.mol.gov.jo/test.pdf'}])
        write_csv(self.inputs / 'legal_chunks.csv', ['id', 'document_id', 'article_number', 'text', 'is_active'], [
            {'id': 'a', 'document_id': 'd1', 'article_number': '2', 'text': 'المادة ١\nنص أصلي', 'is_active': 't'},
            {'id': 'b', 'document_id': 'd1', 'article_number': '3', 'text': 'المادة ٣\nإنهاء عقد العمل بإشعار', 'is_active': 't'}])
        write_csv(self.inputs / 'faqs.csv', ['id', 'question', 'answer', 'category', 'keywords', 'is_active'], [
            {'id': 'f', 'question': 'شو حقي', 'answer': 'جواب غير موثق', 'category': 'عمل', 'keywords': 'حق', 'is_active': 't'}])

    def tearDown(self):
        self.temp.cleanup()

    def test_preserves_text_flags_number_and_creates_isolated_index(self):
        output = self.root / 'output'
        manifest = prepare(self.inputs, output)
        rows = [json.loads(line) for line in (output / 'chunks.jsonl').read_text(encoding='utf-8').splitlines()]
        self.assertEqual(manifest['counts']['article_number_mismatch'], 1)
        self.assertEqual(manifest['counts']['article_number_matches'], 1)
        self.assertEqual(rows[0]['text_as_supplied'], 'المادة ١\nنص أصلي')
        self.assertEqual(rows[0]['heading_number_detected'], 1)
        self.assertEqual(rows[0]['article_number_as_supplied'], '2')
        self.assertEqual(rows[0]['verification'], 'unverified')
        self.assertIn('no_page_reference', rows[0]['review_reasons'])
        db = sqlite3.connect(output / 'search_preview.sqlite3')
        try:
            self.assertEqual(db.execute('SELECT count(*) FROM chunks').fetchone()[0], 2)
        finally:
            db.close()
        with self.assertRaises(FileExistsError):
            prepare(self.inputs, output)

    def test_orphan_record_does_not_create_output(self):
        path = self.inputs / 'legal_chunks.csv'
        write_csv(path, ['id', 'document_id', 'article_number', 'text', 'is_active'], [
            {'id': 'x', 'document_id': 'missing', 'article_number': '1', 'text': 'نص', 'is_active': 't'}])
        output = self.root / 'output'
        with self.assertRaises(ValueError):
            prepare(self.inputs, output)
        self.assertFalse(output.exists())

    def test_preview_retrieves_dialect_without_treating_it_as_verified(self):
        output = self.root / 'output'
        prepare(self.inputs, output)
        results = search_preview(output, 'فنشني من الشغل')
        self.assertEqual([r['chunk']['id'] for r in results], ['b'])
        self.assertEqual(results[0]['chunk']['verification'], 'unverified')
        self.assertEqual(search_preview(output, 'فنشني'), [])

    def test_preview_accepts_partial_concepts_but_not_a_single_match(self):
        output = self.root / 'output'
        prepare(self.inputs, output)
        results = search_preview(output, 'إنهاء عقد العمل خلال ظروف خاصة')
        self.assertEqual([r['chunk']['id'] for r in results], ['b'])
        self.assertEqual(search_preview(output, 'عمل طائرة فضاء'), [])

    def test_preview_groups_identical_text_but_keeps_other_source(self):
        write_csv(self.inputs / 'legal_documents.csv', ['id', 'title', 'year', 'source_url'], [
            {'id': 'd1', 'title': 'قانون العمل', 'year': '2022', 'source_url': 'https://www.mol.gov.jo/a.pdf'},
            {'id': 'd2', 'title': 'دليل العمل', 'year': '2022', 'source_url': 'https://www.mol.gov.jo/b.pdf'}])
        text = 'المادة ٣\nإنهاء عقد العمل بإشعار'
        write_csv(self.inputs / 'legal_chunks.csv', ['id', 'document_id', 'article_number', 'text', 'is_active'], [
            {'id': 'a', 'document_id': 'd1', 'article_number': '3', 'text': text, 'is_active': 't'},
            {'id': 'b', 'document_id': 'd2', 'article_number': '4', 'text': text, 'is_active': 't'}])
        output = self.root / 'output'
        prepare(self.inputs, output)
        results = search_preview(output, 'فنشني من الشغل')
        self.assertEqual(len(results), 1)
        self.assertEqual(len(results[0]['other_occurrences']), 1)
        self.assertEqual({results[0]['chunk']['document_id'], results[0]['other_occurrences'][0]['document_id']}, {'d1', 'd2'})
        self.assertEqual(results[0]['other_occurrences'][0]['verification'], 'unverified')

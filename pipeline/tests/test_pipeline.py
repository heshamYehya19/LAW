"""Ingestion tests (stdlib unittest; no network).  Run:  python -m unittest discover -s pipeline/tests -v"""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from pipeline import arabic, db
from pipeline.build import build_from_job
from pipeline.search import search, stats
from pipeline.segment import parse_text_metadata, parse_title, segment


class ArabicTests(unittest.TestCase):
    def test_digits(self):
        self.assertEqual(arabic.to_western_digits('المادة ٢٣ لسنة ۱۹۹۶'), 'المادة 23 لسنة 1996')

    def test_normalize_and_bidi(self):
        self.assertEqual(arabic.normalize('‏إِنْهَاء  العقدِ‎'), 'انهاء العقد')

    def test_presentation_forms(self):
        self.assertEqual(arabic.clean_extracted('ﻻ'), 'لا')  # lam-alef ligature -> letters

    def test_dialect_expansion(self):
        terms = arabic.query_terms('صاحب الشغل فنشني')
        self.assertIn(arabic.stem('عمل'), terms)
        self.assertIn(arabic.stem('انهاء'), terms)

    def test_dialect_synonyms_are_one_concept(self):
        groups = arabic.query_term_groups('فنشني من الشغل')
        self.assertEqual(len(groups), 2)
        self.assertIn(arabic.stem('انهاء'), groups[0])
        self.assertIn(arabic.stem('عمل'), groups[1])

    def test_ambiguous_dialect_variant_keeps_alternative_meanings(self):
        groups = arabic.query_term_groups('طردتني من الشغل')
        self.assertIn(arabic.stem('فصل'), groups[0])
        self.assertIn(arabic.stem('اخلاء'), groups[0])
        self.assertIn(arabic.stem('عمل'), groups[1])

    def test_visual_reorder(self):
        self.assertEqual(arabic.reverse_visual_line('( 16 ) المادة'), 'المادة ( 16 )')

    def test_garble_detection(self):
        good = arabic.text_quality('المادة 1 - يسمى هذا القانون قانون العمل ويعمل به من تاريخ نشره في الجريدة الرسمية على أن')
        bad = arabic.text_quality('):9( املادة . ال يجوز إال وفق أحكام اإلنسان األشكال إال إال')
        self.assertGreater(good['score'], bad['score'])


class SegmentTests(unittest.TestCase):
    def test_title_metadata(self):
        m = parse_title('قانون معدل لقانون العقوبات رقم (12) لسنة ٢٠٢٥')
        self.assertEqual((m['type'], m['number'], m['year']), ('amending_law', 12, 2025))
        self.assertEqual(m['amends'], 'قانون العقوبات')
        c = parse_title('قانون الجمارك رقم 20 لسنة1998 وتعديلاته')
        self.assertEqual((c['type'], c['number'], c['year'], c['publisher_consolidated']), ('law', 20, 1998, True))
        self.assertEqual(parse_title('الدستور الأردني وتعديلاته')['type'], 'constitution')

    def test_no_invented_metadata(self):
        m = parse_title('تعليمات صندوق الادخار')
        self.assertIsNone(m['number'])
        self.assertIsNone(m['year'])
        self.assertEqual(parse_text_metadata('نص بلا بيانات نشر'), {})

    def test_articles_and_cross_refs(self):
        pages = [(1, 'قانون تجريبي\nالمادة 1- يسمى هذا القانون\nالمادة (2)\nنص الثانية يشير الى\nالمادة (5) من القانون الأصلي\n'),
                 (2, 'المادة ٣ : نص الثالثة\nالمادة الرابعة - نص\nالمادة 99 من هذا القانون لا تبدأ مادة\n')]
        ch = [c for c in segment(pages) if c['kind'] == 'article']
        self.assertEqual([c['number'] for c in ch], [1, 2, 3, 4])
        self.assertIn('المادة (5) من القانون الأصلي', ch[1]['text'])  # cross-reference stays inside article 2
        self.assertEqual((ch[2]['page_from'], ch[2]['page_to']), (2, 2))

    def test_ocr_numbers_never_assigned(self):
        ch = [c for c in segment([(1, 'المادة ١ - نص\nالمادة ]] - نص آخر\n')], trust_numbers=False) if c['kind'] != 'preamble']
        self.assertEqual([c['number'] for c in ch], [None, None])
        self.assertIn('١', ch[0]['label'])
        self.assertIn('غير مؤكد', ch[0]['label'])

    def test_article_zero_rejected(self):
        ch = segment([(1, 'المادة 0 - نص\nالمادة 1 - نص\n')])
        self.assertNotIn(0, [c['number'] for c in ch])

    def test_unreadable_number_not_invented(self):
        ch = segment([(1, 'المادة 1- اول\nالمادة “- نص بلا رقم مقروء\nالمادة 3- ثالث\n')])
        self.assertEqual([c['number'] for c in ch], [1, None, 3])
        self.assertEqual(ch[1]['label'], 'مادة رقمها غير مقروء')


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.con = db.connect(Path(self.tmp.name) / 't.db')
        c = self.con
        c.execute("INSERT INTO sources(key,name,base_url,kind,list_paths) VALUES ('t','مصدر','https://x','ebv4','/')")
        c.execute("INSERT INTO documents(source_id,url,list_title,file_ext,discovered_at,last_seen_at,download_status) VALUES (1,'https://x/a.pdf','قانون العمل رقم 8 لسنة 1996','pdf','t','t','ok')")
        c.commit()

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def _version(self, sha, text, method='pdf_text'):
        c = self.con
        c.execute('UPDATE document_versions SET is_current=0, superseded_at=? WHERE document_id=1 AND is_current=1', (db.now(),))
        n = c.execute('SELECT COALESCE(MAX(version_no),0)+1 FROM document_versions').fetchone()[0]
        dv = c.execute("INSERT INTO document_versions(document_id,version_no,sha256,path,retrieved_at,last_checked_at) VALUES (1,?,?, 'x', 't','t')", (n, sha)).lastrowid
        job = c.execute("INSERT INTO extraction_jobs(document_version_id,extractor_version,method,status,started_at) VALUES (?, 'x2', ?, 'ok', 't')", (dv, method)).lastrowid
        c.execute('INSERT INTO pages(extraction_job_id,page_no,method,text,confidence) VALUES (?,1,?,?,0.9)', (job, method, text))
        c.commit()
        return build_from_job(c, job)

    def test_build_search_and_versions(self):
        r1 = self._version('a' * 64, 'المادة 1- يسمى هذا القانون قانون العمل\nالمادة 2- لا يجوز إنهاء عقد العمل إلا بإشعار خطي\n')
        self.assertEqual(r1['numbered'], 2)
        hits = search(self.con, 'إنهاء عقد العمل')['hits']
        self.assertTrue(hits and hits[0]['article']['number'] == 2)
        self.assertEqual(hits[0]['article']['verification'], 'unverified')  # never auto-verified
        self.assertEqual(search(self.con, 'براءة اختراع طائرة')['hits'], [])  # honest no-source
        self.assertEqual(search(self.con, 'المادة 2')['hits'][0]['article']['number'], 2)

        aid = hits[0]['id']
        self.con.execute("UPDATE articles SET verification_status='verified', verified_by='tester', verified_at='t' WHERE id=?", (aid,))
        self.con.commit()
        self._version('b' * 64, 'المادة 1- يسمى هذا القانون قانون العمل\nالمادة 2- نص جديد معدل للإشعار\n')
        s = stats(self.con)
        self.assertEqual(s['articlesSuperseded'], 2)            # old version kept, not overwritten
        self.assertEqual(s['articlesLive'], 2)
        self.assertEqual(s['articlesVerified'], 0)              # changed text -> verification does not carry over
        self.assertEqual(s['supersededVersions'], 1)
        old = self.con.execute('SELECT verification_status, superseded_at FROM articles WHERE id=?', (aid,)).fetchone()
        self.assertEqual(old['verification_status'], 'verified')
        self.assertIsNotNone(old['superseded_at'])

    def test_ocr_stays_unverified(self):
        self._version('c' * 64, 'المادة 1- نص مستخرج بالتعرف الضوئي على الحروف\n', method='ocr')
        s = stats(self.con)
        self.assertEqual(s['ocrArticlesAwaitingVerification'], 1)
        self.assertEqual(s['articlesVerified'], 0)

    def test_rejected_article_is_not_returned(self):
        self._version('d' * 64, 'المادة 1- لا يجوز إنهاء عقد العمل إلا بإشعار خطي\n')
        self.assertTrue(search(self.con, 'إنهاء عقد العمل إشعار')['hits'])
        self.con.execute("UPDATE articles SET verification_status='rejected'")
        self.con.commit()
        self.assertEqual(search(self.con, 'إنهاء عقد العمل إشعار')['hits'], [])

    def test_title_match_does_not_replace_body_evidence(self):
        self._version('e' * 64, 'المادة 1- يسمى هذا القانون ويعمل به من تاريخ نشره\n')
        self.assertEqual(search(self.con, 'إنهاء عقد العمل إشعار')['hits'], [])

    def test_jordanian_dialect_retrieves_formal_provision(self):
        self._version('f' * 64, 'المادة 1- إنهاء عقد العمل يتطلب إشعاراً خطياً\n')
        hits = search(self.con, 'فنشني من الشغل')['hits']
        self.assertTrue(hits)
        self.assertEqual(hits[0]['article']['number'], 1)
        self.assertEqual(hits[0]['article']['verification'], 'unverified')

    def test_ambiguous_dialect_without_context_abstains(self):
        self._version('1' * 64, 'المادة 1- إنهاء عقد العمل يتطلب إشعاراً خطياً\n')
        result = search(self.con, 'فنشني')
        self.assertEqual(result['hits'], [])
        self.assertEqual(result['reason'], 'insufficient_evidence')


if __name__ == '__main__':
    unittest.main()

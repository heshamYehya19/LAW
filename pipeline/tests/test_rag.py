"""Retrieval-augmented answering: query analysis, retrieval on a small corpus, context building, provider selection,
citation sanitization. Offline; the real-corpus check runs only when LAW_TEST_RECOVERED_DB is set."""
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from pipeline import db
from pipeline.arabic import query_concepts, is_definition_question
from pipeline.build import build_from_job
from pipeline.intelligence import (InvalidCitations, OllamaProvider, ProviderUnavailable, answer_question, build_context,
                                   configured_provider, sanitize_answer, validate_answer)
from pipeline import retrieval


def hit(i, text='نص المادة', kind='article', verification='unverified', title='قانون العمل'):
    return {'id': i, 'legislation': {'title': title, 'status': 'unknown'},
            'article': {'label': f'المادة {i}', 'text': text, 'verification': verification, 'kind': kind, 'number': i}}


class QueryAnalysisTests(unittest.TestCase):
    def test_ocr_section_digit_is_removed_only_from_glued_words(self):
        self.assertEqual(retrieval._scoring_token('1السرق'), 'سرق')
        self.assertEqual(retrieval._scoring_token('2024'), '2024')
        self.assertEqual(retrieval._scoring_token('سرق'), 'سرق')

    def test_dialect_is_mapped_to_legal_wording(self):
        flat = [t for alts in query_concepts('صاحب الشغل فنشني بدون سبب') for t in alts]
        for term in ('عمل', 'فصل', 'انهاء', 'تعسف'):
            self.assertIn(term, flat)
        self.assertNotIn('فنشن', flat)  # pure dialect replaced, not searched literally

    def test_prefixed_dialect_word_is_recognised(self):
        flat = [t for alts in query_concepts('بيحقلهم للشرطة يدخلوا البيت') for t in alts]
        self.assertIn('ضابط', flat)
        self.assertNotIn('شرط', flat)  # would collide with شرط "condition"
        self.assertIn('مسكن', flat)

    def test_definition_intent(self):
        self.assertTrue(is_definition_question('ما هو تعريف السرقة'))
        self.assertTrue(is_definition_question('شو يعني تزوير'))
        self.assertFalse(is_definition_question('كم مدة الاجازة'))

    def test_article_numbers_digits_and_ordinals(self):
        self.assertEqual(retrieval.article_numbers('المادة ٢٠٣ من قانون الجمارك'), [203])
        self.assertEqual(retrieval.article_numbers('ما نص المادة الثانية من الدستور'), [2])


class CorpusTests(unittest.TestCase):
    """A tiny real database built by the ingestion code (FTS index included)."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.con = db.connect(Path(self.tmp.name) / 't.db')
        c = self.con
        c.execute("INSERT INTO sources(key,name,base_url,kind,list_paths) VALUES ('t','مصدر','https://x','ebv4','/')")
        docs = [('https://x/a.pdf', 'قانون العمل رقم 8 لسنة 1996',
                 'المادة 1- يسمى هذا القانون قانون العمل\nالمادة 2- اذا رغب احد الطرفين في انهاء عقد العمل فعليه اشعار الطرف الاخر خطيا قبل شهر\n'
                 'المادة 3- لكل عامل الحق باجازه سنويه باجر كامل لمده اربعه عشر يوما\n'),
                ('https://x/b.pdf', 'قانون الجمارك رقم 20 لسنة1998',
                 'المادة 1- يسمى هذا القانون قانون الجمارك\nالمادة 2- التهريب هو ادخال البضائع الى البلاد او اخراجها منها بصورة مخالفة للتشريعات\n')]
        for n, (url, title, text) in enumerate(docs, 1):
            c.execute("INSERT INTO documents(source_id,url,list_title,file_ext,discovered_at,last_seen_at,download_status) VALUES (1,?,?,'pdf','t','t','ok')", (url, title))
            dv = c.execute("INSERT INTO document_versions(document_id,version_no,sha256,path,retrieved_at,last_checked_at) VALUES (?,1,?,'x','t','t')", (n, str(n) * 64)).lastrowid
            job = c.execute("INSERT INTO extraction_jobs(document_version_id,extractor_version,method,status,started_at) VALUES (?,'x2','pdf_text','ok','t')", (dv,)).lastrowid
            c.execute("INSERT INTO pages(extraction_job_id,page_no,method,text,confidence) VALUES (?,1,'pdf_text',?,0.9)", (job, text))
            c.commit()
            build_from_job(c, job)
        self.env = patch.dict(os.environ, {'LAW_ENABLE_SEMANTIC': '0', 'LAW_RERANK': '0'})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.con.close()
        self.tmp.cleanup()

    def test_review_queue_is_read_only_and_preserves_source_metadata(self):
        from pipeline.review_queue import candidates
        before = self.con.total_changes
        rows = candidates(self.con, 2)
        self.assertEqual(len(rows), 2)
        self.assertEqual(self.con.total_changes, before)
        self.assertTrue(all(r['verification_status'] == 'unverified' for r in rows))
        self.assertTrue(all(r['url'] and r['sha256'] and r['version_id'] for r in rows))
        with self.assertRaises(ValueError):
            candidates(self.con, 0)

    def test_named_law_is_detected_even_with_glued_year(self):
        legs = retrieval.detect_legislation(self.con, 'ما هو تعريف التهريب في قانون الجمارك')
        title = self.con.execute('SELECT official_title FROM legislation WHERE id=?', (legs['explicit'][0],)).fetchone()[0]
        self.assertIn('الجمارك', title)

    def test_dialect_question_finds_notice_article(self):
        r = retrieval.retrieve(self.con, 'بدي انهي عقد الشغل لازم اعطي اشعار؟', page_size=5)
        self.assertTrue(r['hits'])
        self.assertIn('اشعار', r['hits'][0]['article']['text'])

    def test_specific_article_of_named_law(self):
        r = retrieval.retrieve(self.con, 'المادة 2 من قانون الجمارك', page_size=5)
        top = r['hits'][0]
        self.assertEqual(top['article']['number'], 2)
        self.assertIn('التهريب', top['article']['text'])
        self.assertEqual(top['signals']['articleLookup'], 'official')

    def test_pagination_reports_total_and_pages(self):
        first = retrieval.retrieve(self.con, 'يسمى', page=1, page_size=1)  # article 1 of both laws
        self.assertGreaterEqual(first['total'], 2)
        second = retrieval.retrieve(self.con, 'يسمى', page=2, page_size=1)
        self.assertNotEqual(first['hits'][0]['id'], second['hits'][0]['id'])
        self.assertEqual(first['pages'], first['total'])

    def test_unrelated_question_has_no_evidence(self):
        self.assertEqual(retrieval.retrieve(self.con, 'براءة اختراع طائرة فضائية')['hits'], [])

    def test_end_to_end_with_fake_provider_cites_real_ids(self):
        class P:
            name, model, context_chars = 'fake', 'fake-1', 7000
            def answer(self, q, evidence):
                self.evidence = evidence
                self.ref = next(e for e in evidence if 'اشعار' in e['text'] or 'إشعار' in e['text'])
                r = self.ref['ref']
                return {'claims': [{'text': f'يجب الإشعار قبل شهر [{r}]', 'citations': [r]}], 'questions': [], 'insufficient_evidence': False}
        p = P()
        with patch('pipeline.intelligence.approved_evidence', return_value=True):
            result = answer_question(self.con, 'هل يلزم اشعار لانهاء عقد العمل', provider=p, provider_consent=True)
        cited = result['claims'][0]['citations'][0]
        self.assertEqual(cited, p.ref['id'])
        self.assertIn(cited, [s['id'] for s in result['sources']])
        self.assertNotIn(f"[{p.ref['ref']}]", result['claims'][0]['text'])
        self.assertEqual(result['validation']['claims_kept'], 1)

    def test_inferred_numbers_follow_sequence_and_agree_with_ocr_reads(self):
        # Simulate an OCR'd law: unnumbered articles whose labels carry the (sometimes misread) number.
        leg = self.con.execute("SELECT id FROM legislation WHERE official_title LIKE '%العمل%'").fetchone()[0]
        self.con.execute("UPDATE articles SET kind='unnumbered', article_number=NULL, article_label='مادة — رقمها كما قرأه OCR «0» (غير مؤكد)' WHERE legislation_id=?", (leg,))
        self.con.commit()
        retrieval._num_cache.clear()
        nums = retrieval.inferred_numbers(self.con, leg)
        ordered = [v['number'] for _, v in sorted(nums.items())]
        self.assertEqual(ordered, [1, 2, 3])
        # the fixture text still begins "المادة N-", so the OCR read agrees with the sequence
        self.assertTrue(all(v['basis'] == 'ocr_and_sequence' for v in nums.values()))
        r = retrieval.retrieve(self.con, 'المادة 3 من قانون العمل', page_size=3)
        self.assertEqual(r['hits'][0]['article']['inferredNumber'], 3)
        self.assertIn('اجازه', r['hits'][0]['article']['text'])


class ContextTests(unittest.TestCase):
    def test_nothing_is_dropped_silently(self):
        hits = [hit(i, 'كلمة ' * 400) for i in range(1, 12)]
        evidence, report = build_context(hits, budget_chars=5000, max_items=6, terms=['كلمة'])
        self.assertEqual(len(evidence), len(report['included']))
        self.assertEqual(set(report['included']) | {e['id'] for e in report['excluded']}, set(range(1, 12)))
        self.assertTrue(all(e['excerpt_note'] for e in evidence))  # long texts are marked excerpts
        self.assertTrue(all(x['reason'] in ('context_budget', 'item_limit') for x in report['excluded']))
        self.assertLessEqual(report['used_chars'], 5000)

    def test_excerpt_prefers_passage_covering_distinct_concepts(self):
        # A merged OCR segment: a weekly-rest paragraph repeating "يوم" precedes the annual-leave rule.
        filler = 'يكون يوم الجمعة يوم العطلة الأسبوعية ويستحق أجر يوم العطلة عن كل يوم عمل فيه. ' * 12
        rule = 'لكل عامل الحق بإجازة سنوية بأجر كامل لمدة أربعة عشر يوما عن كل سنة خدمة.'
        text = filler + rule + ' ' + filler
        concepts = [['يوم'], ['اجاز'], ['سنو'], ['عامل']]
        evidence, report = build_context([hit(1, text)], budget_chars=1200, concepts=concepts)
        self.assertEqual(report['excerpted'], [1])
        self.assertIn('بإجازة سنوية', evidence[0]['text'])
        self.assertLessEqual(len(evidence[0]['text']), 1200)

    def test_excerpt_does_not_repeat_text(self):
        words = [f'كلمة{i}' for i in range(600)]
        evidence, _ = build_context([hit(1, ' '.join(words))], budget_chars=1500, concepts=[['كلمه1']])
        sent = evidence[0]['text'].replace('…', ' ').split()
        self.assertEqual(len(sent), len(set(sent)))

    def test_item_cap_is_reported_separately_from_budget(self):
        hits = [hit(i, 'نص قصير') for i in range(1, 6)]
        evidence, report = build_context(hits, budget_chars=7000, max_items=3)
        self.assertEqual(len(evidence), 3)
        self.assertEqual([x['reason'] for x in report['excluded']], ['item_limit', 'item_limit'])

    def test_short_articles_sent_whole_and_rejected_excluded(self):
        evidence, report = build_context([hit(1, 'نص قصير'), hit(2, 'مرفوض', verification='rejected')])
        self.assertEqual(evidence[0]['text'], 'نص قصير')
        self.assertIsNone(evidence[0]['excerpt_note'])
        self.assertEqual(report['excluded'], [{'id': 2, 'reason': 'rejected_by_reviewer'}])


class CitationTests(unittest.TestCase):
    evidence = [{'ref': 1, 'id': 501}, {'ref': 2, 'id': 777}]

    def test_refs_are_mapped_to_article_ids(self):
        out, rep = sanitize_answer({'claims': [{'text': 'أ [2]', 'citations': ['1']}], 'questions': [], 'insufficient_evidence': False}, self.evidence)
        self.assertEqual(out['claims'], [{'text': 'أ', 'citations': [501, 777]}])
        validate_answer(out, [hit(501), hit(777)])

    def test_invented_or_missing_citations_drop_the_claim(self):
        raw = {'claims': [{'text': 'صحيح', 'citations': [1]}, {'text': 'مخترع', 'citations': [9]}, {'text': 'بلا مصدر', 'citations': []}],
               'questions': [], 'insufficient_evidence': False}
        out, rep = sanitize_answer(raw, self.evidence)
        self.assertEqual([c['text'] for c in out['claims']], ['صحيح'])
        self.assertEqual(sorted(d['reason'] for d in rep['dropped']), ['invalid_citation', 'no_citation'])

    def test_all_claims_invalid_means_abstain(self):
        out, _ = sanitize_answer({'claims': [{'text': 'x', 'citations': [42]}], 'questions': [], 'insufficient_evidence': False}, self.evidence)
        self.assertEqual(out['claims'], [])
        self.assertTrue(out['insufficient_evidence'])

    def test_ids_not_live_in_database_are_rejected(self):
        class Con:
            def execute(self, sql, args):
                return [(501,)]  # 777 is superseded / missing
        out, rep = sanitize_answer({'claims': [{'text': 'x', 'citations': [2]}], 'questions': [], 'insufficient_evidence': False}, self.evidence, Con())
        self.assertEqual(out['claims'], [])

    def test_well_supported_citation_is_not_pruned_by_a_wordier_source(self):
        # Regression: annual-leave claim cited both the annual-leave article and a hajj-leave article that shares more
        # surface words; the correct citation must survive.
        evidence = [{'ref': 1, 'id': 16298, 'text': 'لكل عامل الحق في اجازة مدتها اربعة عشر يوما في السنة مدفوعة الاجر لاداء فريضة الحج'},
                    {'ref': 2, 'id': 16295, 'text': 'لكل عامل الحق باجازة سنوية باجر كامل لمدة اربعة عشر يوما عن كل سنة خدمة'}]
        raw = {'claims': [{'text': 'يحق للعامل الحصول على إجازة سنوية مدتها أربعة عشر يوماً في السنة مدفوعة الأجر', 'citations': [1, 2]}],
               'questions': [], 'insufficient_evidence': False}
        out, rep = sanitize_answer(raw, evidence)
        self.assertIn(16295, out['claims'][0]['citations'])

    def test_unrelated_citation_is_still_pruned(self):
        evidence = [{'ref': 1, 'id': 1, 'text': 'لكل عامل الحق باجازة سنوية باجر كامل لمدة اربعة عشر يوما'},
                    {'ref': 2, 'id': 2, 'text': 'تسقط دعوى الحق العام بوفاة المشتكى عليه او بالعفو العام'}]
        raw = {'claims': [{'text': 'للعامل اجازة سنوية باجر كامل اربعة عشر يوما', 'citations': [1, 2]}], 'questions': [], 'insufficient_evidence': False}
        out, rep = sanitize_answer(raw, evidence)
        self.assertEqual(out['claims'][0]['citations'], [1])
        self.assertEqual(rep['citations_pruned'], 1)

    def test_number_words_are_read(self):
        from pipeline.intelligence import numbers_in
        self.assertTrue({14, 21, 60, 16, 10000, 2} <= numbers_in(
            'اربعه عشر يوما و واحداً وعشرين يوماً خلال ستين يوما الحدث الذي لم يكمل السادسة عشرة عشرة آلاف دينار سنتين'))
        self.assertIn(1996, numbers_in('قانون العمل رقم 8 لسنة ١٩٩٦'))

    def test_claim_with_number_absent_from_source_is_dropped(self):
        # Real failure: the model wrote "10 days" for a 60-day limit.
        evidence = [{'ref': 1, 'id': 16265, 'title': 'قانون العمل رقم 8 لسنة 1996', 'kind': 'unnumbered',
                     'text': 'اذا تبين للمحكمة المختصة في دعوى اقامها العامل خلال ستين يوما من تاريخ فصله ان الفصل كان تعسفيا'}]
        bad = {'claims': [{'text': 'يمكن للعامل أن يتقدم بطلب تعويض الفصل التعسفي خلال 10 أيام من تاريخ الفصل', 'citations': [1]}],
               'questions': [], 'insufficient_evidence': False}
        out, rep = sanitize_answer(bad, evidence)
        self.assertEqual(out['claims'], [])
        self.assertEqual(rep['dropped'][0]['reason'], 'number_not_in_source')
        good = {'claims': [{'text': 'يمكن للعامل أن يقيم دعوى الفصل التعسفي خلال 60 يوماً من تاريخ فصله', 'citations': [1]}],
                'questions': [], 'insufficient_evidence': False}
        out, _ = sanitize_answer(good, evidence)
        self.assertEqual(len(out['claims']), 1)

    def test_numbers_from_the_question_are_allowed(self):
        evidence = [{'ref': 1, 'id': 1, 'title': 'قانون العمل', 'kind': 'unnumbered',
                     'text': 'لا يجوز بأي حال تشغيل الحدث الذي لم يكمل السادسة عشرة من عمره'}]
        raw = {'claims': [{'text': 'لا يجوز تشغيل حدث عمره 14 سنة لأنه لم يكمل السادسة عشرة من عمره', 'citations': [1]}],
               'questions': [], 'insufficient_evidence': False}
        out, _ = sanitize_answer(raw, evidence, question='بقدر أشغل ولد عمره 14 سنة؟')
        self.assertEqual(len(out['claims']), 1)

    def test_ocr_article_number_is_removed_from_claim(self):
        # Real failure: the model called article 23 of the Labour Law "مادة 7" from the OCR reading in the label.
        evidence = [{'ref': 1, 'id': 16263, 'title': 'قانون العمل رقم 8 لسنة 1996', 'kind': 'unnumbered', 'official_number': None,
                     'text': 'الماده 7 اذا رغب احد الطرفين في انهاء عقد العمل فيترتب عليه اشعار الطرف الاخر قبل شهر واحد علي الاقل'}]
        raw = {'claims': [{'text': 'يجب إشعار الطرف الآخر قبل شهر واحد على الأقل، وهذا من مادة 7 من قانون العمل', 'citations': [1]}],
               'questions': [], 'insufficient_evidence': False}
        out, rep = sanitize_answer(raw, evidence)
        self.assertNotIn('7', out['claims'][0]['text'])
        self.assertIn('من قانون العمل', out['claims'][0]['text'])
        self.assertEqual(rep['article_numbers_removed'], 1)

    def test_inferred_article_number_is_not_presented_as_official(self):
        evidence = [{'ref': 1, 'id': 1, 'title': 'قانون العمل', 'kind': 'unnumbered',
                     'inferred_number': 7, 'official_number': None,
                     'text': 'يترتب على الطرف اشعار الطرف الاخر قبل شهر'}]
        raw = {'claims': [{'text': 'توجب المادة 7 اشعار الطرف الاخر قبل شهر', 'citations': [1]}],
               'questions': [], 'insufficient_evidence': False}
        out, report = sanitize_answer(raw, evidence)
        self.assertEqual(report['article_numbers_removed'], 1)
        self.assertNotIn('7', out['claims'][0]['text'])

    def test_official_article_number_is_kept(self):
        evidence = [{'ref': 1, 'id': 16905, 'title': 'قانون الجمارك', 'kind': 'article', 'official_number': 203,
                     'text': 'الماده 203 التهريب هو ادخال البضايع الي البلاد او اخراجها منها بصوره مخالفه للتشريعات ويستثني البضايع المشار اليها في الماده 197'}]
        raw = {'claims': [{'text': 'تعرّف المادة 203 من قانون الجمارك التهريب بأنه إدخال البضائع أو إخراجها بصورة مخالفة، مع استثناء ما في المادة 197', 'citations': [1]}],
               'questions': [], 'insufficient_evidence': False}
        out, rep = sanitize_answer(raw, evidence)
        self.assertIn('203', out['claims'][0]['text'])
        self.assertIn('197', out['claims'][0]['text'])
        self.assertEqual(rep['article_numbers_removed'], 0)

    def test_prompt_label_hides_ocr_number_of_unnumbered_article(self):
        h = hit(5, 'الماده 7 نص', kind='unnumbered')
        h['article']['number'] = None
        h['article']['label'] = 'مادة — رقمها كما قرأه OCR «7» (غير مؤكد)'
        evidence, _ = build_context([h])
        self.assertNotIn('7', evidence[0]['label'])

    def test_attribution_moves_citation_to_the_source_that_holds_the_claim(self):
        from pipeline.intelligence import attribute_citations
        # Real failure: the notice rule (article 16263) was cited to 16266 (fixed-term contracts).
        evidence = [{'id': 16263, 'text': 'اذا كان الاشعار من طرف صاحب العمل فله ان يعفي العامل من العمل خلال مدته'},
                    {'id': 16266, 'text': 'اذا انهي صاحب العمل عقد العمل محدد المده قبل انتهاء مدته'}]
        scores = {16263: 9.35, 16266: 0.76}
        scorer = lambda pairs: [scores[16263] if 'يعفي' in w else scores[16266] for _, w in pairs]  # noqa: E731
        answer = {'claims': [{'text': 'إذا كان الإشعار من صاحب العمل فله أن يعفي العامل من العمل خلال مدته', 'citations': [16266]}]}
        rep = {}
        attribute_citations(answer, evidence, rep, scorer)
        self.assertEqual(answer['claims'][0]['citations'], [16263])
        self.assertEqual((rep['citations_added_by_attribution'], rep['citations_pruned_by_attribution']), (1, 1))

    def test_attribution_keeps_model_citation_when_margin_is_small(self):
        from pipeline.intelligence import attribute_citations
        # Real case: union-rep article 16333 scored 3.78 vs the correct 16265 at 1.73; it must not be added.
        evidence = [{'id': 16265, 'text': 'الفصل التعسفي تعويض'}, {'id': 16333, 'text': 'ممثل النقابه الفصل'}]
        scorer = lambda pairs: [1.73 if 'تعسفي' in w else 3.78 for _, w in pairs]  # noqa: E731
        answer = {'claims': [{'text': 'إذا فصل صاحب العمل العامل دون سبب فله المطالبة بتعويض الفصل التعسفي', 'citations': [16265]}]}
        attribute_citations(answer, evidence, {}, scorer)
        self.assertEqual(answer['claims'][0]['citations'], [16265])

    def test_attribution_never_drops_the_source_holding_a_stated_number(self):
        from pipeline.intelligence import attribute_citations
        evidence = [{'id': 1, 'text': 'اجازه سنويه باجر كامل لمده اربعه عشر يوما'}, {'id': 2, 'text': 'اجازه سنويه'}]
        scorer = lambda pairs: [-4.0 if 'عشر' in w else 6.0 for _, w in pairs]  # noqa: E731
        answer = {'claims': [{'text': 'للعامل إجازة سنوية 14 يوما', 'citations': [1, 2]}]}
        attribute_citations(answer, evidence, {}, scorer)
        self.assertIn(1, answer['claims'][0]['citations'])

    def test_non_dict_response_rejected(self):
        with self.assertRaises(InvalidCitations):
            sanitize_answer('not json', self.evidence)


class RefMarkerTests(unittest.TestCase):
    """Source markers written inside a claim («ref 1») are citations, never legal numbers."""
    EV = [{'ref': 1, 'id': 100, 'title': 'الدستور الأردني', 'label': 'مادة', 'kind': 'article_unnumbered',
           'text': 'الإسلام دين الدولة واللغة العربية لغتها الرسمية'},
          {'ref': 2, 'id': 200, 'title': 'قانون العمل', 'label': 'مادة', 'kind': 'article_unnumbered',
           'text': 'لكل عامل الحق بإجازة سنوية لمدة أربعة عشر يوما'}]

    def run_one(self, text, cites):
        return sanitize_answer({'claims': [{'text': text, 'citations': cites}], 'questions': [], 'insufficient_evidence': False}, self.EV)

    def test_ref_markers_are_not_numbers(self):
        for m in ('(ref 1)', '[ref 1]', '[1]', '(Ref. 1)', '(ref: 1)', 'ref 1', '(المصدر 1)', '(المصدر رقم ١)', '(ref ١)', '(refs 1)', '(/ من الدستور، ref 1)'):
            a, rep = self.run_one(f'اللغة الرسمية في الدولة هي اللغة العربية {m}.', [1])
            self.assertEqual([c['citations'] for c in a['claims']], [[100]], (m, rep))
            self.assertNotRegex(a['claims'][0]['text'], r'(?i)ref|[0-9١]|المصدر|\(\s*\)', m)

    def test_inline_marker_supplies_the_citation(self):
        a, _ = self.run_one('اللغة الرسمية في الدولة هي اللغة العربية (ref 1)', [])
        self.assertEqual(a['claims'][0]['citations'], [100])

    def test_marker_for_unknown_source_is_still_rejected(self):
        a, rep = self.run_one('اللغة الرسمية في الدولة هي اللغة العربية (ref 9)', [1])
        self.assertEqual((a['claims'], rep['dropped'][0]['reason']), ([], 'invalid_citation'))

    def test_real_unsupported_number_next_to_a_marker_is_still_dropped(self):
        a, rep = self.run_one('للعامل إجازة سنوية لمدة 30 يوما (ref 2)', [2])
        self.assertEqual((a['claims'], rep['dropped'][0]['numbers']), ([], [30]))

    def test_several_refs_in_one_marker(self):
        a, rep = self.run_one('اللغة العربية لغة الدولة ولكل عامل الحق بإجازة سنوية (ref 1، 2)', [1, 2])
        self.assertEqual((sorted(a['claims'][0]['citations']), rep['dropped']), ([100, 200], []))

    def test_prompt_boilerplate_is_removed(self):
        a, _ = self.run_one('اللغة الرسمية هي اللغة العربية، وفقًا للمادة (رقم المادة غير مقروء بدقة في النص المستخرج) من الدستور (ref 1)', [1])
        self.assertNotIn('غير مقروء', a['claims'][0]['text'])


class DialectAndEvidenceTests(unittest.TestCase):
    def test_restatement_keeps_who_did_what(self):
        from pipeline.dialect import restate
        r = restate('صاحب الشغل فنشني بدون سبب، شو بعمل؟')
        self.assertIn('صاحب العمل فصلني من العمل', r)
        self.assertIn('تعسفيا', r)
        formal = 'ما هي مدة الطعن بالاستئناف في القضايا الحقوقية؟'
        self.assertEqual(restate(formal), formal)

    def test_restatement_leaves_numbers_and_unknown_words(self):
        from pipeline.dialect import restate
        self.assertEqual(restate('شو بتقول المادة 8 من قانون العلامات؟'), 'ما نص المادة 8 من قانون العلامات؟')

    def test_general_giving_and_payment_do_not_assume_wages(self):
        from pipeline.dialect import restate
        self.assertIn('يعطيني شهادة خبرة', restate('المدير مش راضي يعطيني شهادة خبرة'))
        self.assertNotIn('يدفع لي شهادة', restate('المدير مش راضي يعطيني شهادة خبرة'))
        self.assertNotIn('الأجر', restate('المشتري بدو يدفعلي ثمن البضاعة'))
        self.assertIn('لم يدفع لي', restate('صاحب العمل ما دفعلي راتبي'))

    def test_merged_articles_are_split_and_only_the_relevant_one_is_excerpted(self):
        rest = 'يكون يوم الجمعة من كل أسبوع يوم العطلة للعامل بأجر كامل. ' * 12
        leave = 'لكل عامل الحق باجازة سنوية لمدة أربعة عشر يوما وتكون واحدا وعشرين يوما بعد خمس سنوات متصلة.'
        ev, rep = build_context([hit(1, f'- المادة 09\n{rest}\n7١ المادة -\n{leave}', kind='unnumbered')], budget_chars=4200,
                                per_item_chars=400, concepts=[['اجاز'], ['سنو'], ['عامل']])
        self.assertIn(leave, ev[0]['text'])
        self.assertNotIn('الجمعة', ev[0]['text'])
        self.assertEqual(rep['excerpted'], [1])

    def test_sentences_mentioning_an_article_are_not_headings(self):
        from pipeline.arabic import _is_heading
        for line in ('- المادة مه]', '7١ المادة -', ':)٠١( المادة', 'المادة ( 755('):
            self.assertTrue(_is_heading(line), line)
        for line in ('من هذه المادة', 'أحكام المادة السابقة', 'القانون'):
            self.assertFalse(_is_heading(line), line)

    def test_claims_about_another_subject_are_dropped(self):
        from pipeline.intelligence import drop_irrelevant_claims
        a = {'claims': [{'text': 'شرطة', 'citations': [1]}, {'text': 'ضريبة', 'citations': [2]}, {'text': 'تفصيل', 'citations': [1]}]}
        rep = {'dropped': []}
        s = {'شرطة': 1.0, 'ضريبة': -3.1, 'تفصيل': -3.5}
        drop_irrelevant_claims(a, 'q', rep, lambda pairs: [s[c] for _, c in pairs])
        self.assertEqual([c['text'] for c in a['claims']], ['شرطة', 'تفصيل'])  # same source as the best claim is kept
        self.assertEqual(rep['dropped'][0]['reason'], 'not_about_the_question')

    def test_source_about_another_type_is_pruned(self):
        from pipeline.intelligence import prune_off_topic
        ev = [{'id': 1, 'text': 'لكل عامل اجازة مدتها اربعة عشر يوما في السنة لأداء فريضة الحج'},
              {'id': 2, 'text': 'لكل عامل الحق باجازة سنوية لمدة اربعة عشر يوما'}]
        a = {'claims': [{'text': 'للعامل إجازة سنوية مدتها أربعة عشر يوما', 'citations': [1, 2]},
                        {'text': 'للعامل إجازة لأداء الحج', 'citations': [1]}]}
        prune_off_topic(a, ev, [['اجاز'], ['سنو'], ['عامل']], {})
        self.assertEqual([c['citations'] for c in a['claims']], [[2], [1]])


class AbstentionRetryTests(unittest.TestCase):
    def test_one_retry_after_abstention_and_answer_is_validated(self):
        from pipeline import intelligence as I
        calls = []

        class P:
            name = 'fake'
            context_chars = 7000

            def answer(self, q, ev):
                calls.append(q)
                if len(calls) == 1:
                    return {'claims': [], 'questions': [], 'insufficient_evidence': True}
                return {'claims': [{'text': 'نص المادة', 'citations': [1]}], 'questions': [], 'insufficient_evidence': False}
        retrieved = {'hits': [hit(7)], 'concepts': [['نص']], 'mode': 'keyword_fts5', 'total': 1}
        with patch.object(I, 'retrieve', return_value=retrieved), patch.object(I, 'approved_evidence', return_value=True), patch.object(I, 'attribute_citations', side_effect=lambda a, e, r: a):
            out = I.answer_question(None, 'سؤال', provider=P(), provider_consent=True)
        self.assertEqual(len(calls), 2)
        self.assertEqual(out['claims'], [{'text': 'نص المادة', 'citations': [7]}])
        self.assertTrue(out['validation']['retried_after_abstention'])

    def test_no_retry_when_the_model_answers(self):
        from pipeline import intelligence as I
        calls = []

        class P:
            name = 'fake'
            context_chars = 7000

            def answer(self, q, ev):
                calls.append(q)
                return {'claims': [{'text': 'نص المادة', 'citations': [1]}], 'questions': [], 'insufficient_evidence': False}
        retrieved = {'hits': [hit(7)], 'concepts': [['نص']], 'mode': 'keyword_fts5', 'total': 1}
        with patch.object(I, 'retrieve', return_value=retrieved), patch.object(I, 'approved_evidence', return_value=True), patch.object(I, 'attribute_citations', side_effect=lambda a, e, r: a):
            I.answer_question(None, 'سؤال', provider=P(), provider_consent=True)
        self.assertEqual(len(calls), 1)


class ProviderTests(unittest.TestCase):
    def _ollama(self, content, done_reason):
        responses = [io.BytesIO(json.dumps({'models': [{'name': 'llama3.1:8b'}]}).encode()),
                     io.BytesIO(json.dumps({'message': {'content': content}, 'done_reason': done_reason,
                                            'prompt_eval_count': 10, 'eval_count': 1600}).encode())]
        with patch.dict(os.environ, {'OLLAMA_MODEL': 'llama3.1:8b'}), \
                patch('pipeline.intelligence.urllib.request.urlopen', side_effect=lambda req, timeout=0: responses.pop(0)):
            p = OllamaProvider()
            return p, p.answer('سؤال', [{'ref': 1, 'id': 9, 'title': 't', 'label': 'l', 'text': 'نص'}])

    def test_answer_cut_off_by_token_limit_keeps_complete_claims_only(self):
        cut = '{"claims": [{"text": "جملة كاملة", "citations": [1]}, {"text": "جملة مقطو'
        p, raw = self._ollama(cut, 'length')
        self.assertEqual(raw['claims'], [{'text': 'جملة كاملة', 'citations': [1]}])
        self.assertTrue(p.usage['truncated'])

    def test_malformed_json_that_was_not_truncated_is_a_failure(self):
        with self.assertRaises(ProviderUnavailable):
            self._ollama('{"claims": [', 'stop')

    def test_ollama_structured_call(self):
        answer = {'claims': [{'text': 'نص', 'citations': [1]}], 'questions': [], 'insufficient_evidence': False}
        responses = [io.BytesIO(json.dumps({'models': [{'name': 'llama3.1:8b'}]}).encode()),
                     io.BytesIO(json.dumps({'message': {'content': json.dumps(answer)}, 'prompt_eval_count': 10, 'eval_count': 5}).encode())]
        sent = []
        def fake(req, timeout=0):
            sent.append(req)
            return responses.pop(0)
        with patch.dict(os.environ, {'OLLAMA_MODEL': 'llama3.1:8b'}), patch('pipeline.intelligence.urllib.request.urlopen', side_effect=fake):
            p = OllamaProvider()
            self.assertEqual(p.answer('سؤال', [{'ref': 1, 'title': 'ق', 'label': 'م', 'text': 'نص'}]), answer)
        body = json.loads(sent[1].data)
        self.assertEqual(body['format']['required'], ['claims', 'questions', 'insufficient_evidence'])
        self.assertIn('[ref 1]', body['messages'][1]['content'])
        self.assertEqual(p.usage['total_tokens'], 15)

    def test_missing_ollama_model_unavailable(self):
        with patch.dict(os.environ, {'OLLAMA_MODEL': 'absent'}), patch('pipeline.intelligence.ollama_models', return_value=['llama3.1:8b']):
            with self.assertRaises(ProviderUnavailable):
                OllamaProvider()

    def test_auto_prefers_configured_remote_then_local(self):
        env = {'LAW_AI_PROVIDER': 'auto', 'OPENAI_API_KEY': '', 'GROQ_API_KEY': 'k', 'OLLAMA_MODEL': 'llama3.1:8b'}
        with patch.dict(os.environ, env):
            self.assertEqual(configured_provider().name, 'groq')
        env['GROQ_API_KEY'] = ''
        with patch.dict(os.environ, env), patch('pipeline.intelligence.ollama_models', return_value=['llama3.1:8b']):
            self.assertEqual(configured_provider().name, 'ollama')
        with patch.dict(os.environ, env), patch('pipeline.intelligence.ollama_models', side_effect=OSError()):
            with self.assertRaises(ProviderUnavailable):
                configured_provider()


@unittest.skipUnless(os.getenv('LAW_TEST_RECOVERED_DB'), 'recovered corpus not supplied')
class RealCorpusRecallTests(unittest.TestCase):
    def test_judged_set_recall(self):
        from pipeline.evaluation.run_retrieval_eval import run
        with patch.dict(os.environ, {'LAW_DB_PATH': os.environ['LAW_TEST_RECOVERED_DB']}):
            summary = run('new')['summary']
        self.assertGreaterEqual(summary['recall@10'], 0.9)
        self.assertGreaterEqual(summary['recall@20'], 0.95)


if __name__ == '__main__':
    unittest.main()

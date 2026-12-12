# Hashem dataset: preparation and offline preview

The three original CSV files remain unchanged in `data/hashem/`. A separate run creates a new directory containing `documents.jsonl`, `chunks.jsonl`, `faq_questions.jsonl`, `review.jsonl`, `manifest.json`, and `search_preview.sqlite3`. Input SHA-256 hashes and counts are recorded in the manifest. Existing output directories are never overwritten. To rerun, choose a new output directory:

```powershell
py -3 -m pipeline.preprocess_hashem --input data\hashem --output data\hashem\processed-v2
py -3 -m pipeline.search_hashem_preview "فنشني من الشغل" --directory data\hashem\processed-v1 --limit 3
```

`text_as_supplied` preserves the extracted chunk; `search_text` is a separate lossy Arabic-normalized index field. Numeric article metadata is compared only against a clearly numbered leading heading. Both values are retained separately, without guessing which is correct. A `matches` result merely means the two supplied values agree; it does **not** mean they match the original document. Every chunk is marked unverified and appears in the review list because no page reference, extraction method, or human verification was supplied.

Document records with the same normalized URL and exact chunk duplicates are flagged, not deleted. Only one copy of an exact chunk is added to the preview index. FAQ questions and original answers are retained separately; the FAQ answers are not indexed or served as legal evidence because they have no per-answer source citations. The preview is local, keyword-based, and for evaluation only. It has no bearing on the production database or the assistant, and neither the source texts nor citations should be considered legally validated.

Before production use: establish dataset rights and freshness; check document identity and versions against the official PDFs; verify extraction and page locations; resolve article-number inconsistencies; review the FAQs and their sources; and evaluate retrieval using a human-reviewed Jordanian legal question set. A keyword match does not establish legal relevance or a correct answer.

The preview groups exact matching chunk hashes among retrieved candidates and preserves other source references in `other_occurrences`. It does not merge near-duplicates or establish that any occurrence is verified. This grouping does not change the input files or production database.

Preview retrieval uses FTS5/BM25 to find up to 300 candidates, then requires at least two distinct query concept groups, at least half of the groups overall, and at least one body match. Synonyms count as one concept. This partial matching can return more irrelevant candidates than an all-terms query; it is a candidate search, not an evidence or legal-validity judgment. The preview is still not connected to the website. Common Jordanian word variants are expanded in the shared search normalizer, including variants with more than one possible meaning; another query concept is required for ambiguous single-concept questions.

`pipeline.evaluate_retrieval` can reproduce diagnostic results for the main database and the preview. The supplied cases are unreviewed and measure only operational behavior such as empty results and local latency; they cannot establish relevance or answer accuracy. A separate human-reviewed set with documented relevant article IDs is required for retrieval metrics:

```powershell
py -3 -m pipeline.evaluate_retrieval --cases pipeline/evaluation/diagnostic_unreviewed.jsonl --corpus main --db data/lawsimply-working-recovery.db
py -3 -m pipeline.evaluate_retrieval --cases pipeline/evaluation/diagnostic_unreviewed.jsonl --corpus hashem
```

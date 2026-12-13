# LAW SIMPLY: Legal intelligence pipeline repair

Date: 2026-12-13. Base: `main` at `7d62903` (pipeline code identical to `cc56411`).

**What this report proves, and what it does not.**
- Every number here comes from offline runs of the real pipeline: understanding, classification, retrieval, ranking, relevance filtering, context construction and missing-law handling.
- The model was replaced by a capture-only stand-in. It records exactly which articles would be sent to the model, then abstains.
- No Groq or other external model was called (none was available). So these numbers measure **what reaches the model**, not the quality of the answers a real model would write.
- The citation validation was exercised end-to-end through the HTTP API with a scripted provider (§5.4). That is engineering verification, not proof of real-AI answer quality.
- Nothing here is legal approval. No Jordanian legal professional has reviewed any answer, label or coverage claim.

## 1. Method

### 1.1 Independent test sets (new)

| Set | File | Role | Items |
|---|---|---|---|
| A | `repair_set_a.jsonl` | Diagnosis and development | 31 supported, 3 mixed, 4 follow-ups, 9 missing-law, 12 off-topic |
| B | `repair_set_b_holdout.jsonl` | Held out: written before any change, first run only after the repair was built | 18 supported, 2 mixed, 2 follow-ups, 4 missing-law, 7 off-topic |
| C | `repair_set_c_verify.jsonl` | Fresh verification: written after B's first run, before running it | 17 supported, 1 mixed, 2 follow-ups, 4 missing-law, 6 off-topic |

- **Coverage:** the sets span labour, social security, civil (deposit, liability, defects, limitation, duress, gifts, loans, loan-for-use), penal (theft, defamation, assault, bribery, forgery, threats, fraud, embezzlement, drunkenness), cheques and bills, companies, consumer, data protection, access to information, civil service, insolvency, execution, criminal procedure, constitution, trademarks, patents, customs, trade names, associations, agents, competition, money laundering and notary.
- **Style:** questions are in Jordanian dialect, with mixed questions, follow-ups with context, laws absent from the database, and unrelated questions.

**Labels.** Each supported item names:
- the law(s) that govern it;
- each provision the answer needs, as keyword groups matched on the normalized article text inside those laws.

Labels were checked against the database text only (never against system output). Each labelled provision exists, and labels matching more than about 25–40 articles were tightened before the first run (`repair_labels.py`).

**Disclosures.**
- Set B covers domains that also have new missing-law registry entries (traffic, for example). Those entries are written as general descriptions of each law's subject, not in B's wording.
- Two general fixes (§3.8) were made after diagnosing B's first run. B's first-run figures are reported unchanged.
- One fix (§3.9) was made after C's first run. C's first-run figures are reported too.

### 1.2 Metrics (`run_repair_eval.py`)
Measured on the evidence actually sent to the model:
- **Precision:** share of that evidence that is relevant by the labels.
- **Off-law share:** share of that evidence from a law the question does not concern.
- **Recall:** share of the needed provisions present.
- **All needs met:** questions with every needed provision present.
- **MRR:** mean reciprocal rank of the first relevant article.
- **False refusals:** supported questions refused before the model.
- **Missing-law handling:** refused before the model and naming the missing law.
- **Off-topic:** stopped before the model, and the number of articles sent.

### 1.3 Regression guards (unchanged existing evaluators, on the original DB copy)
- `run_retrieval_eval.py` on `eval_set`, `heldout`, `heldout2–4`.
- Roaa Homaidat's `run_matching_eval.py` on `matching_scenarios`, `matching_heldout`, `independent_set` and `independent_set_2`.
- The full unit-test suite.

## 2. Root causes found (by stage)

| Stage | Root cause | Example |
|---|---|---|
| Dialect understanding | Jordanian function words were search concepts: «مش، كمان، لسا، اللي، بس، قديش، بعدين، عني، فيي، ما عادت تقدر» | «مش» matched «مشروع», «مشترك» |
| Normalization | The index stemmer conflates words: «عربون» and «العربية» both index as «عرب»; «براءة» lost its «ب» as if it were a preposition | The deposit question received articles of the Arabic Language Law |
| Multi-word concepts | «الضمان الاجتماعي», «براءة الاختراع» were treated as unrelated words | Company-law articles with «ضمان» and «اجتماع الهيئة» ranked with social-security articles |
| Law naming | A law named informally («بالضمان الاجتماعي», «بالدستور», «إعسار», «كمستهلك») was only a ranking hint, and articles rarely repeat their law's name | Social-security and insolvency questions missed their law |
| Lexical scoring | `lexical()` coverage excludes rare concepts from the denominator, so one common word can score 1.0 | «قطتي» matched «يقطع» in the Civil Retirement Law at coverage 1.0 |
| Classification | One phrase-based area wins and confines retrieval to its law; incidental words decide it | «أنا موظف حكومة» + leave → Labour Law; «الجامعة فصلتني» → labour dismissal |
| Context construction | Area vocabulary was interleaved 2:1 with the user's words, flooding context; definitions, short-title and enforcement clauses ranked high | «عربون» received 11 contracting articles; about 9.2 articles sent per question, 36% from unrelated laws |
| Off-topic | Nothing detected unrelated questions | 12/12 off-topic questions in A reached the model with 150 articles |
| Missing laws | Detection limited to tenancy, personal status and copyright patterns | Traffic, building permits, passports and sales tax got unrelated articles |
| Classification | Labour-law issues fired on student matters | «الجامعة فصلتني» sent Labour Law dismissal articles |

## 3. Fixes (all general; no answer, article or test question hard-coded)

1. **Relevance stage** (`pipeline/relevance.py`, new). It runs between retrieval and the model and decides what reaches the model.
   - **Read-only lexicon.** Built in memory from the live articles' own normalized words (the DB is never written): once per database file, about 0.9 s, warmed at API start-up.
   - **Question concepts.** Clitics are stripped; pronoun and verb endings are removed with the «ة» restored («قطتي» → «قطه», «اجازتي» → «اجازه»); the dialect «ب» prefix is removed only when the corpus shows the bare word is the more common one («بنفذ» → «نفذ», but «براءة» stays). Present-tense stems are added where attested («يدفع» → «دفع»), along with the formal expansions already used by search.
   - **Phrase concepts.** Adjacent words that form a corpus collocation count as a phrase.
   - **Title context.** An article matches a concept found in its own law's title.
   - **Two scores.** Each candidate is scored on the user's words and on the legal vocabulary the pipeline derived (area terms, issue queries, matching sub-questions, legal-term expansion). Boilerplate is discounted; candidates far below the best are dropped; the rest are ordered by score.
   - **Protected evidence.** Kept as chosen: verified issue articles, Roaa's legal-matching sub-question evidence, and sub-topic leads.
   - **Off-topic and not-covered gate.** It applies only when nothing ties the question to law: no area, issue, domain, named law, article number or conversation.
     - Without a legal cue (a general lexicon of rights, sanctions, procedure, contracts, work, family, administration, property, consumer and IP words), the question is off-topic unless the article match is strong.
     - With a legal cue, it is refused only when nothing at all matched. The notices explain the refusal; no legal content is generated.
2. **Corpus-wide candidates when an area guess is wrong.** They are considered only when the area's best article fits badly on both the user's words and the derived vocabulary. They are admitted only if they cover a distinctive word that no area article covers.
3. **Informally named laws** (most of the title's distinctive words present, singular and plural matched). Their articles become candidates and the question counts as anchored.
4. **Stopwords** (`arabic.py`): Jordanian function words, prepositions with pronouns, and modal verbs.
5. **Missing-law registry** (`situations.py`): areas and official law names for traffic, town planning and building, passports/nationality/residency, and general sales tax; first-person divorce («أطلّق», excluding «أطلق النار/سراح»); rent increases («يرفع الأجرة»).
6. **Classification:**
   - The public-sector pattern («موظف حكومة») routes public employees to the Civil Service rules.
   - A detected missing-law area is no longer overridden by an issue of another area (the same rule as `legal_issues.FIXED_AREAS`).
   - In a student context with no employment word, labour-law issues are not raised.
7. **Retrieval marks sub-topic leads** (`signals.subtopic`) so later stages keep them.
8. *(after B's first run)* Commercial-registration and contract cue words; broken-plural title matching («الأسماء» / «اسم»).
9. *(after C's first run)* Informal law naming requires a majority of the title's distinctive words, with «حماية / مكافحة / تنظيم / تشكيل» treated as filler; liability cues («يتحمل», «استعار»); the duplicate university area was removed so Roaa's legal-matching handling and domain reporting apply.

`LAW_RELEVANCE=0` switches the relevance stage off.

## 4. Results

### 4.1 Repair sets (working DB; baseline = the unmodified pipeline from a clean worktree)

| Metric | A base | A after | B base | B first run | B after | C base | C first run | C after |
|---|---|---|---|---|---|---|---|---|
| False refusals | 0 | 0 | 0 | 1 | 0 | 0 | 1 | 0 |
| Precision of evidence sent | 0.379 | **0.502** | 0.375 | 0.505 | **0.512** | 0.218 | 0.283 | **0.269** |
| Share from unrelated laws | 0.361 | **0.298** | 0.320 | 0.273 | **0.264** | 0.412 | 0.408 | 0.438 |
| Recall of needed provisions | 0.789 | **0.842** | 0.773 | 0.727 | **0.773** | 0.500 | 0.550 | **0.550** |
| All needs met | 30/38 | **32/38** | 17/22 | 16/22 | 17/22 | 10/20 | 11/20 | **11/20** |
| MRR | 0.681 | **0.702** | 0.585 | 0.577 | **0.623** | 0.368 | 0.387 | **0.387** |
| Articles sent per question | 9.2 | **6.6** | 9.5 | 6.1 | **6.2** | 10.9 | 7.8 | **7.6** |
| Missing law refused before model | 2/9 | **9/9** | 3/4 | 4/4 | **4/4** | 2/4 | 2/4 | 2/4 |
| Missing law named | 3/9 | **9/9** | 3/4 | 4/4 | **4/4** | 2/4 | 2/4 | 2/4 |
| Off-topic stopped | 0/12 | **11/12** | 2/7 | 7/7 | **7/7** | 0/6 | 6/6 | **6/6** |
| Articles sent on off-topic questions | 150 | **4** | 44 | 0 | **0** | 82 | 0 | **0** |
| Median pipeline time (s) | 0.07 | 0.16 | 0.10 | 0.17 | 0.14 | 0.09 | 0.18 | 0.16 |

Follow-up recall in A went from 0.75 to 1.0. Mixed questions: all needs met before and after.

### 4.2 Regression guards (original DB)

| Guard | Before | After |
|---|---|---|
| Retrieval recall@10: eval / heldout / heldout2 / heldout3 | 0.879 / 0.9 / 0.682 / 0.923 | unchanged |
| Retrieval recall@10: heldout4 | 0.2 | **0.3** |
| Matching domain recall (4 sets) | 32/32, 11/12, 24/24, 20/20 | unchanged |
| Matching: expected article in top 5 | 25/25, 10/10, 18/19, 14/15 | 25/25, 10/10, 18/19, **15/15** |
| Matching: evidence from the expected law | 0.95, 0.74, 0.89, 0.86 | 0.92, **0.82**, **0.90**, 0.85 |
| Matching: missing law handled; follow-ups | all | unchanged |
| Unit tests | 243 | **258** (15 new in `test_relevance.py`); failures only `test_judged_set_recall` (no reranker in the test VM, 0.879 as before) and `test_preserved_original_pdf` (raw PDFs absent in the test clone; passes on the Windows machine) |

### 4.3 Through the HTTP API (scripted provider; routing only, not real AI)
All seven cases from the live-validation request:

| Case | Area | What reached the model |
|---|---|---|
| Annual leave | annual_leave | Labour Law art. leave articles |
| University prize share | Legal matching | Civil Code public-promise-of-prize article |
| Scholarship refund | dismissal | Civil Code contract and Labour Law resignation articles (see §5) |
| Leave + deduction | wages | Leave and deduction articles both present |
| Cheque (dialect) | cheque | Commercial Code cheque articles |
| University expulsion | — | Stopped before the model: university texts not held |
| Cats and music | — | Stopped as off-topic: no article sent, no model call |

In every answered case, the scripted provider's invented-number claim and fake citation were dropped by the unchanged citation validation.

## 5. Remaining problems (not fixed; need semantic understanding, data or review)

1. **Area misrouting by incidental words.** Phrase areas are single-winner regexes:
   - «كم ضرب سبعة في ثمانية» → assault, so one off-topic question in A still reaches the model;
   - «سب شرطي وهو بالدوام» → working hours;
   - «تقرير طبي» → assault in sick-leave questions;
   - «أستقيل» → dismissal for the scholarship refund.

   Recommended: enable the existing optional model-based understanding (`LAW_MODEL_UNDERSTANDING=1`) after live testing, or require two signals for an area.
2. **Vocabulary gaps between dialect and legal wording** («مسجلني بالضمان» / «الشمول», «معلوماتي» / «البيانات الشخصية», «سب» / «ذم وقدح», «يرفعوا الأسعار» / Competition Law wording).
   - Keyword search alone cannot bridge these. Semantic retrieval exists but is off in the demo (`LAW_ENABLE_SEMANTIC=0`), and the cross-encoder reranker is absent in the test VM (present on the Windows machine).
   - Set C's low absolute recall (0.55) mostly comes from these gaps.
3. **Two missing-law cases in C** are not detected: a private-school fee increase and municipal towing. The registry covers
   major laws only (custody and inheritance in C were caught).
4. **Roaa's law-precision proxy** is slightly lower on two of her sets (0.95 → 0.92, 0.86 → 0.85). The difference is mostly Companies Law partnership articles added to the partnership-breach scenario, which a lawyer may consider relevant.
5. **OCR defect.** In the Trade Agents Law the stored normalized text reads «الوالاء» for «الوكلاء». Its articles are hard to reach by the word «وكيل». The database was not modified; the OCR needs re-extraction.
6. **Real answer quality is untested in this repair.** Run the seven demo questions live with Groq before the demo and check claims against the cited articles. Two known model slips from earlier live runs are still not caught by validation: «إرفاق إثبات قيمة الجائزة» and «تقديم طلب كتابي للإجازة».
7. **Latency.** The relevance stage adds about 0.07–0.1 s per question, offline and excluding model time.

## 6. Files

**New:**
- `pipeline/relevance.py`
- `pipeline/tests/test_relevance.py`
- `pipeline/evaluation/run_repair_eval.py`, `repair_labels.py`
- `pipeline/evaluation/repair_set_a.jsonl`, `repair_set_b_holdout.jsonl`, `repair_set_c_verify.jsonl`
- `pipeline/evaluation/results_repair.json`
- this report

**Changed:**
- `pipeline/intelligence.py`: relevance stage wiring, missing-area fix, student-context rule, sub-topic marking
- `pipeline/situations.py`: registry, public-sector and personal-status patterns, rent increases
- `pipeline/arabic.py`: stopwords
- `pipeline/api.py`: lexicon warm-up
- `pipeline/tests/test_ocr_and_evidence_fixes.py`: two tests updated, because sales tax is now answered as a missing law

**Not modified:**
- databases and `.env`
- Roaa's `matching.py` and `legal_issues.py`
- Hesham's judicial simulation
- the frontend

Reproduce:

```
LAW_AI_PROVIDER=none LAW_ENABLE_SEMANTIC=0 python -m pipeline.evaluation.run_repair_eval \
  --db data/lawsimply-working-ocr.db --set pipeline/evaluation/repair_set_b_holdout.jsonl --out results.json
```

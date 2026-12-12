# LAW SIMPLY | قانونك ببساطة

منصة تعليمية عربية (RTL) تعرض نصوص التشريعات الأردنية كما وردت في وثائق رسمية، مع مصدر كل مادة وحالة التحقق منها.
**معلومات تعليمية، وليست استشارة قانونية.**

## Run

```bash
npm install
npm run dev:all        # API (python, :8787) + Vite (:5173); or run `npm run api` and `npm run dev` separately
npm run build          # typecheck + production build
npm run test:pipeline  # ingestion unit tests
```

Requirements: Python 3.10+ with `PyMuPDF`, `requests`, `beautifulsoup4` (all stdlib otherwise); Tesseract 5 for OCR
with the Arabic model at `pipeline/tessdata/ara.traineddata` (from github.com/tesseract-ocr/tessdata_best).

On Windows, the npm commands use the standard `py -3` launcher. If Python lives in a virtual environment or a
non-standard location, set `PYTHON` to that interpreter before running the commands.

## Updating the database

```bash
python -m pipeline update                 # discover → download new/changed → extract → build (incremental)
python -m pipeline discover --source moj  # one source only
python -m pipeline download --refresh     # re-check every file for content changes (new versions are kept, old ones superseded)
python -m pipeline extract --reprocess    # re-run extraction with the current extractor version
python -m pipeline extract --no-ocr       # text layers only (fast); scanned files are marked needs_ocr
python -m pipeline report                 # data-status counts (also at /#/data in the app)
python -m pipeline search "المادة 12 قانون الجمارك"
python -m pipeline verify --article 123 --by "Name" --note "checked against p.4 of original"   # human verification
python -m pipeline verify --article 123 --by "Name" --reject --note "OCR error in line 2"
```

## Architecture

```
official sites ──discover──▶ documents ──download──▶ document_versions (sha256, file kept in data/raw/)
                                                         │
                                       extract: PDF text layer ──cross-check vs OCR sample──▶ pages
                                                └─ OCR (Tesseract ara) if missing/garbled ──┘
                                                         │
                             build: legislation + articles (per-article chunks, page span) + FTS5 index
                                                         │
                       pipeline/api.py (read-only JSON)  ◀── Vite proxy /api ◀── React app
```

| Path | Role |
|---|---|
| `pipeline/sources.py` | Source registry + discovery (EBV4 CMS list pages; ASP.NET postback pagination; bot-challenge detection) |
| `pipeline/fetch.py` | Polite downloads (1 s delay), sha256 versioning, originals preserved |
| `pipeline/extract.py` | Text-layer quality scoring, OCR cross-check, visual-order line repair, full OCR fallback |
| `pipeline/segment.py` | Metadata from titles/text (no inference), article boundary detection |
| `pipeline/build.py` | Legislation/article records, history (`superseded_at`), amendment links, FTS index |
| `pipeline/search.py` | Article payloads, legacy keyword search (CLI tests), stats |
| `pipeline/api.py` | Legislation API and optional server-side AI explanation grounded in retrieved articles |
| `data/lawsimply.db` | SQLite database (schema in `pipeline/db.py`) |

### Legal-accuracy rules enforced in code
- Article text is stored exactly as extracted (only invisible bidi marks removed, Unicode presentation forms normalized). Visual-order lines are re-ordered word-for-word, flagged as `pdf_text_reordered`.
- Nothing is marked verified automatically. `verified` only comes from `python -m pipeline verify`, logged in `verification_log`. A verification survives re-extraction only if the text is byte-identical from the same file version.
- OCR output is always `unverified` until a human checks it.
- Unreadable article numbers are labelled "مادة رقمها غير مقروء", never guessed.
- `status` (in force / amended / repealed) stays `unknown` unless a source states it. Amending laws are typed `amending_law` and marked as "not consolidated text". Publisher titles saying "وتعديلاته"/"محدث" are recorded as *publisher-claimed* consolidation.
- Search returns "insufficient evidence" when fewer than 2 meaningful query terms appear in an article.

### Retrieval and AI answers (RAG)
Pipeline: question → Arabic analysis (normalization, Jordanian-dialect → legal wording, named legislation, article numbers
incl. ordinals) → FTS5/BM25 with concept coverage → local semantic search → reciprocal-rank fusion → cross-encoder rerank →
evidence context → LLM → citation validation (live article ids + grounding check) → Arabic answer.

| Path | Role |
|---|---|
| `pipeline/retrieval.py` | Hybrid retrieval, legislation detection, article lookup (official / flagged inferred numbers), pagination |
| `pipeline/vectors.py` | Local multilingual embedding index (`intfloat/multilingual-e5-small`), stored in `data/lawsimply-vectors.db` |
| `pipeline/intelligence.py` | Providers (OpenAI, Groq, local Ollama), evidence context, citation sanitization |
| `pipeline/evaluation/` | Judged retrieval sets, retrieval and end-to-end LLM evaluation scripts, results |

Setup:
```bash
python -m pip install -r pipeline/requirements-ai.txt
python -m pipeline.vectors build        # one-off, ~15 min on CPU; incremental afterwards; nothing leaves the machine
python -m pipeline.api --port 8787
```
AI provider (`LAW_AI_PROVIDER`, default `auto`): OpenAI if `OPENAI_API_KEY` is set (`OPENAI_REASONING_MODEL`), else Groq if
`GROQ_API_KEY` is set (`GROQ_MODEL`), else a local [Ollama](https://ollama.com) server (`OLLAMA_MODEL`, default `llama3.1:8b`;
`OLLAMA_URL`). Keys go in the server environment or the ignored `scripts/.env`. With a remote provider the question and the
retrieved excerpts are sent to that provider; with Ollama nothing leaves the machine. `/api/v1/readiness` reports the active
provider, model and semantic-index coverage. Evidence sent to the model is budgeted by characters (`LAW_CONTEXT_CHARS`, default
7000 for Ollama, 20000 Groq, 24000 OpenAI) and by item count (`LAW_CONTEXT_ITEMS`: 10 for Ollama, whose small model answers worse from many sources, otherwise 16; from the top 20). Long articles are sent as marked excerpts made of
the passages that cover the most distinct question concepts, and any article left out is listed in the response
(`context.excluded`, reason `context_budget` or `item_limit`), so nothing is cut silently.
`GET /api/v1/search?q=&page=&page_size=&legislation_id=` returns every matching article with pagination.

Citation validation (`pipeline/intelligence.py`, reported per answer in `validation`): every cited ref must map to a live
article that was in the evidence; a claim must share content words with a cited source; an article number written in a
claim is removed unless it is an official (or flagged inferred) number of a cited article; a claim stating a number (days,
years, amounts, in digits or words) that is in neither its cited sources nor the question is dropped; finally the
cross-encoder re-attributes citations, adding a source that supports a claim far better than the cited ones and removing a
cited source far weaker than the best (`LAW_ATTRIB_ADD_MARGIN`, `LAW_ATTRIB_PRUNE_MARGIN`).

The API loads the vector index, embedding model and reranker in the background at startup (`LAW_WARMUP=0` disables this);
Ollama keeps the model loaded between questions (`OLLAMA_KEEP_ALIVE`, default `30m`). On a CPU-only machine one answer from
`llama3.1:8b` takes about 3–5 minutes (most of it prompt evaluation). A GPU, or a remote provider key, makes this much faster.

Database path: the API reads `LAW_DB_PATH` (then `LAWSIMPLY_DB`, then `data/lawsimply.db`). A worktree that holds a copy under
another name, such as `data/lawsimply-working.db`, must set `LAW_DB_PATH`; the API refuses to start rather than create an empty
database.

Evaluation (judged sets in `pipeline/evaluation/`; every expected id was found by reading the database):
```bash
python -m pipeline.evaluation.run_retrieval_eval --set heldout2_set.json        # Recall@5/10/20, MRR, LLM-context recall
python -I pipeline/evaluation/baseline_main.py <main-code-dir> . <db> out.json  # pre-fix baseline with main's own code
python -m pipeline.evaluation.run_llm_eval --url http://127.0.0.1:8787 --out llm.json --ids ...   # real LLM answers + citation checks
LAW_TEST_LIVE_AI=1 LAW_TEST_RECOVERED_DB=<db> python -m unittest pipeline.tests.test_live_provider   # live end-to-end test
```

Article numbers: OCR could not read most article numbers (4,467 of 5,192 live articles are `unnumbered`). For a request such as
"المادة 2 من الدستور" the retriever may return a candidate whose number is *inferred* from article order and the OCR reading; such
hits carry `article.inferredNumber` and the model is told the number is uncertain. Inferred numbers are never stored.

AI explanations are educational and may be inaccurate; always review the displayed source text and its verification status.

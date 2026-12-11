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
| `pipeline/search.py` | Keyword retrieval (FTS5 + BM25), article-number lookup, evidence threshold, stats |
| `pipeline/api.py` | Read-only API; `/api/explain` is a deliberate 501 stub (no LLM configured; keys would stay server-side) |
| `data/lawsimply.db` | SQLite database (schema in `pipeline/db.py`) |

### Legal-accuracy rules enforced in code
- Article text is stored exactly as extracted (only invisible bidi marks removed, Unicode presentation forms normalized). Visual-order lines are re-ordered word-for-word, flagged as `pdf_text_reordered`.
- Nothing is marked verified automatically. `verified` only comes from `python -m pipeline verify`, logged in `verification_log`. A verification survives re-extraction only if the text is byte-identical from the same file version.
- OCR output is always `unverified` until a human checks it.
- Unreadable article numbers are labelled "مادة رقمها غير مقروء", never guessed.
- `status` (in force / amended / repealed) stays `unknown` unless a source states it. Amending laws are typed `amending_law` and marked as "not consolidated text". Publisher titles saying "وتعديلاته"/"محدث" are recorded as *publisher-claimed* consolidation.
- Search returns "insufficient evidence" when fewer than 2 meaningful query terms appear in an article.

### Retrieval / RAG readiness
Chunks = one article each, with legislation metadata, page span, document version and verification status. Search is keyword FTS5 only;
**semantic search and AI explanations are not implemented** (no embedding model or LLM is configured). To add them, embed `articles.text`
per chunk server-side and call the LLM from `pipeline/api.py` with retrieved chunks only.

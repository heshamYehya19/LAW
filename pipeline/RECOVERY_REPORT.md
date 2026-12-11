# Backend recovery report

Worktree: `C:\Users\hesha\LAW\.work-backend`; branch: `feature/law-ai-backend-recovery`, based on main `58f1127`. The existing `feature/law-ai-backend` was not moved. No changes were merged or pushed to main.

The original `C:\Users\hesha\LAW\data\lawsimply.db` was opened read-only. The working database is `C:\Users\hesha\LAW\data\lawsimply-working-recovery.db`, created with SQLite's online backup API. Both passed `PRAGMA integrity_check`. Bidirectional SQL EXCEPT checks found zero row differences in articles, legislation, documents, document_versions and verification_log after testing. Both contain 90 documents, 88 legislation records, 18,017 total article records, 5,192 live articles, all 5,192 live articles unverified, and zero verification-log records. Historical extraction-job statuses include 68 needs-OCR and one failed; these are historical job counts, not necessarily current unresolved counts. Source records report the Legislation and Opinion Bureau as blocked by bot protection and four other registered government sources as accessible at their last crawl. Coverage and currency are not established.

API was started against the working copy on port 8799 with `LAW_DB_PATH` and `LAW_SOURCE_ROOT` set; `/api/v1/health`, `/api/v1/data-quality`, and paginated `/api/v1/legislation` returned expected counts. Recovered-database tests exercised Arabic keyword search and opening a preserved original PDF. Offline vector tests use fake embeddings, not a live embedding service. The Groq live test sent a non-personal question and public excerpt to the configured endpoint and received HTTP 403; the cause is unverified. OpenAI key and SDK were unavailable in the execution environment. An attempt to create a virtual environment with the available pgAdmin Python failed because that distribution lacks the `venv` module.

Normal Windows setup with a full Python 3.10+ installation:

```powershell
py -3 -m venv data\.venv
.\data\.venv\Scripts\python.exe -m pip install -r pipeline\requirements-ai.txt
$env:LAW_DB_PATH='C:\Users\hesha\LAW\data\lawsimply-working-recovery.db'
$env:LAW_SOURCE_ROOT='C:\Users\hesha\LAW'
$env:LAW_ENV_FILE='C:\Users\hesha\LAW\scripts\.env'
$env:LAW_AI_PROVIDER='groq' # or openai with an OpenAI key
.\data\.venv\Scripts\python.exe -m pipeline.api --port 8787
```

To run recovered-corpus tests, additionally set `LAW_TEST_RECOVERED_DB` to the working database path and `LAW_TEST_SOURCE_ROOT` to the original project root; run `python -m unittest discover -s pipeline/tests -t .`. Never set `LAW_TEST_LIVE_AI=1` without expecting an external request and possible charge. Semantic indexing requires a separate explicit command and an OpenAI key; see `BACKEND_ARCHITECTURE.md`. Do not turn on the legacy automatic explanation flag until the frontend has a provider-data disclosure.

Remaining blockers: no human-reviewed legal corpus, no live successful provider call, no calibrated semantic index or judged retrieval set, no evidence that citation IDs entail the generated claims, no full frontend consent/integration flow, no full application end-to-end verification, no production authentication for all legacy routes, no distributed rate limits, no backend Arabic PDF/voice endpoints, and no production deployment readiness. The simulator is a bounded question-plus-facts request; the graph exposes recorded amendment edges rather than comprehensive legal relationships. Usage counts are per request only and costs are not calculated. See the contract and architecture notes for details.

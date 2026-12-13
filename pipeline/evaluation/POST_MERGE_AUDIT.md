# LAW SIMPLY: Post-merge audit

Date: 2026-12-13. Audited commit: `cc56411` (local `main` = `origin/main`), plus one local test-only fix described below.

**Scope of verification.** Everything in this report is engineering verification run offline. No Groq or other external LLM was called during this audit. Answer-pipeline runs used either no provider or a **scripted mock provider**, so they show how the system routes, retrieves, validates and serialises. They say nothing about the quality of real model output. Nothing here is legal approval: no Jordanian legal professional has reviewed the answers, the simulator stories or the legal-coverage claims.

## 1. Git and integration status

| Item | Result |
|---|---|
| Branch | `main`. Fast-forwarded `4a7b211 → cc56411`; 0 ahead / 0 behind `origin/main` before the local fix |
| Incoming commits | 9: Roaa Homaidat (legal matching: `047dc1b`, `d2d63a0`, `d458a6d`); Hesham Yehya (judicial simulator, narrative engine, pilot story, pitch deck: `8eb16a1`, `e6b0bc9`, `091f121`, `4a8e195`, `db9aab3`, `cc56411`) |
| Merge state | No merge in progress, no stash, no conflicts |
| Untracked | `start-api.cmd`, `start-frontend.cmd` (local launchers, intentionally not committed) |
| Secrets | No `.env`, key-shaped string or private key in the incoming diff (57 files, +12,254/−50). `scripts/.env` is untracked and its checksum is unchanged |
| Databases | `data/lawsimply.db` (`f8b1511a…`) and `data/lawsimply-working-ocr.db` (`0802fa48…`) are byte-identical to before the pull. All tests ran on copies |
| Contracts | `contracts/backend/openapi.yaml` was extended for the matching fields (`analysis`, `findings`, `provisions`, `diagnosis`, `abstention`, new `evidence_reason` values). Every value observed in live responses is in the schema |

## 2. Legal Matching Engine (Roaa)

### 2.1 Offline matching evaluation
`pipeline/evaluation/run_matching_eval.py` makes no model call. It was run on both databases; working-DB article IDs were remapped by exact text (24 remaps, 3 split articles), and the results were **identical** on both.

| Set | Questions | Domain | Expected article in top 5 | Evidence found | Missing-law detection | Follow-up |
|---|---|---|---|---|---|---|
| matching_scenarios | 32 | 32/32 | 25/25 | 25/25 | 32/32 | 32/32 |
| matching_heldout | 12 | 11/12 | 10/10 | 10/10 | 12/12 | 11/12 |
| independent_set | 24 | 24/24 | 18/19 | 18/19 | 23/23 | 23/24 |
| independent_set_2 | 20 | 20/20 | 14/15 | 15/15 | 20/20 | 18/20 |

Median matching time is about 0.3 s per question, keyword-only.

### 2.2 End-to-end through the real HTTP API (scripted mock provider)
The real `pipeline.api` server was run on a copy of the working DB, with `configured_provider` replaced by a scripted provider. For each question the provider returned three claims:
- one copied verbatim from the first source;
- one with an invented deadline ("97 days");
- one citing a non-existent source.

| Question | Area | Result |
|---|---|---|
| Annual leave refused + salary deduction (dialect) | wages | 7 sources, which include **both** the annual-leave article and the wage-deduction article. Before the pull the leave article was missing, so this is an improvement |
| Follow-up with conversation context | working_conditions | Context carried; 13 sources |
| Landlord eviction | tenancy_eviction | Abstains: `law_not_in_database`, names the missing law, 0 sources |
| Prize tax | prize_tax | Searched Income Tax Law; no direct text found, so insufficient-evidence notice with 5 sources and no claims kept |
| Custody after divorce | personal_status | Abstains: `law_not_in_database` |
| Hackathon prize + university share + idea ownership | multi-domain | Civil Code public-promise-of-prize article first, plus the Patents law |
| Off-topic (cat playing piano) | none | See finding M1 |

In **every** case the invented-number claim was dropped (`number_not_in_source`) and so was the fake citation (`invalid_citation`). Only the verbatim claim survived. Streaming emitted `sources → sources → answer → done`. Responses took 0.0–0.2 s, excluding model time.

### 2.3 Database integrity and coverage (on copies)

| Check | Original | Working (demo) |
|---|---|---|
| `PRAGMA integrity_check` | ok | ok |
| Foreign-key violations | 0 | 0 |
| Articles (all versions) / live | 18,017 / 5,192 | 22,709 / 5,385 |
| FTS rows = live articles, no orphans | yes | yes |
| Legislation | 88 | 88 |
| Original rows preserved, same text | — | 18,017 / 18,017 |
| Human-verified articles | 0 | 0 |

Coverage registry check: every law that `AREAS` and the matching `DOMAINS` declare as held exists in the DB. Every law declared missing is absent: Landlords & Tenants, Personal Status, Copyright, General Sales Tax, Higher Education, Jordanian Universities. The registry is consistent with the data.

## 3. Judicial Simulation (Hesham)

All browser suites were run against the live Vite app in headless Chromium at desktop and mobile widths.

| Suite | Result |
|---|---|
| `judicial.e2e.mjs` | PASS. Seven cases, evidence, jurisdiction guide, persistence, empty/failed search recovery, alternate branch, legacy-progress migration, RTL, no overflow at 1440 and 390 px, ten other routes render without exceptions. First case opens in about 0.8 s |
| `employment-story.e2e.mjs` | PASS. All four annual-leave paths with unique evidence at 1440 and 390 px; restored path, path-dependent report, keyboard, speech (mocked), reduced motion; malformed saved state rejected; backtracking removes abandoned evidence; pre-adapter progress restored |
| `pilot-story.e2e.mjs` | PASS. All four pilot paths, desktop and mobile; backtracking |
| `narrative-validation.e2e.mjs` | PASS. Rejects invalid references and IDs, dead ends, bad endings, unreachable scenes and accidental cycles; accepts bounded intentional cycles |

- **Boundary:** the simulator is frontend-only and does not call the matching engine. The legacy answer-page `Simulation.tsx` and the `/api/v1/simulate` endpoint are unchanged. The reusable template (`caseTemplate.ts`) is unregistered, as documented.
- **Links:** all external links point to official `gov.jo` sources.
- **Legal review:** `src/judicial/LEGAL_REVIEW.md` is marked *awaiting independent review by a qualified Jordanian legal professional*.

## 4. Full-app tests

| Check | Result |
|---|---|
| Backend unit/integration (offline, no key, original-DB copy) | 243 run, 1 failure: `test_judged_set_recall` 0.879 < 0.9. This is environmental: the test VM has no `sentence_transformers`, so no reranker. The figure is the same as before the pull |
| Same suite on the working DB | Also 5 failures + 1 error in tests that pin **original-DB** article IDs (for example 13582 → 18773, 13443 → 18634; same text). These tests are designed for `LAW_TEST_RECOVERED_DB` (the original corpus). The text-remapped matching eval is identical on both DBs (finding L1) |
| `npm run build` (tsc + vite) | Pass. Only a size warning for the lazily loaded `html2pdf` chunk (934 kB, Reports page only) |
| `oxlint src` | 0 errors, 12 warnings: 11 pre-existing, plus 1 new `only-export-components` in `Investigation.tsx` (dev-only fast refresh) |
| `redesign.e2e.mjs` (shared regression) | **Failed before fix** (finding M2); **51/51 after fix**. Covers every route at desktop/mobile/tablet, RTL, assistant fallback and AI rendering, source links, reports PDF download, FAQ search, mobile menu (7 links), no uncaught page errors |
| `app.e2e.mjs` (original prototype suite) | Fails: it targets pre-redesign markup (finding L2). Pre-existing, not caused by this pull |
| API routes | All 10 GET routes return 200 (health, readiness, stats, data-quality, legislation, amendments, graph, search, v1/search). Server logs show no tracebacks |
| Consent gate | `/api/v1/assistant` without `provider_consent` returns 403. With consent and no provider configured, it returns 503 `answer_unavailable/provider_unavailable`. Exception text is not echoed |

## 5. Findings

No Critical or High findings.

| ID | Severity | Finding | Owner | Action |
|---|---|---|---|---|
| M1 | Medium (pre-existing) | A question with no legal area (for example the cat/piano question) still retrieves 12 unrelated articles (Civil Retirement, Civil Code) and sends them to the model. Validation keeps any claim copied verbatim from them, so the answer relies on the model abstaining. Same behaviour at `4a7b211` | Matching / retrieval | **Not fixed.** A relevance gate changes recall on the judged sets and needs live-model testing, which was not authorised. Recommend a minimum-relevance or no-area abstention check, tested with Groq before the demo |
| M2 | Medium (merge integration) | `e2e/redesign.e2e.mjs` still drove the old simulator markup (`[role=radio]`, `#sim-title`). It timed out at the simulator and **every later check never ran** (reports PDF, FAQ, mobile menu, page errors). Hesham's README flagged it as needing a coordinated update | Shared test file | **Fixed (test only):** the simulator block now opens the catalog and the annual-leave case through accessible roles; the deep checks stay in `judicial.e2e.mjs`. Rerun: 51/51. No app code changed |
| L1 | Low | Corpus tests pin original-DB article IDs while the demo runs the rebuilt working DB. Behaviour is equal, but the demo DB has no ID-pinned test coverage of its own | Tests / config | Documented. Teammates' tests left unchanged |
| L2 | Low (pre-existing) | `e2e/app.e2e.mjs` expects the prototype single-page answer and "نسخ الإجابة" button, so it crashes at the copy step. It is superseded by `redesign.e2e.mjs` | Shared test file | Documented. Retire or rewrite it in a coordinated change |
| L3 | Low | New lint warning `only-export-components` at `src/components/Investigation.tsx:123` | Roaa | Documented |
| L4 | Low (environment) | `test_judged_set_recall` needs the cross-encoder reranker; the test VM lacks it. The Windows API loads it | Environment | Run on Windows before the demo |
| I1 | Info | 0 of the live articles are human-verified. All answers carry the unverified label, by design | Data | Legal review |

## 6. Fixes applied

1. `e2e/redesign.e2e.mjs`: simulator section updated to the new judicial catalog (M2). The commit is local only and **not pushed**.

No application code, database, API contract, legal text or teammate test was modified.

## 7. Remaining blockers and legal review requirements

- **Live model behaviour is unverified by this audit.** Before the demo, with Groq authorised, run the demo questions plus the off-topic question (M1) and check latency and abstention wording. Known model slips from the previous live run («إرفاق إثبات قيمة الجائزة», «تقديم طلب كتابي للإجازة») are not caught by validation.
- **Simulator legal review is pending.** Every row in `src/judicial/LEGAL_REVIEW.md` needs sign-off: court categories, Sharia jurisdiction wording, the Labour Law Art. 61 reference and its page and version.
- **Assistant legal review is pending.** All corpus articles are OCR-extracted and unverified. Missing laws (Landlords & Tenants, Personal Status, Copyright, Sales Tax, Higher Education, Universities) are correctly refused, but they limit coverage.
- **Push.** The local commit must be pushed by the user from their own terminal; device push is blocked.

## 8. Demo readiness

**Ready for a demonstration as an educational prototype, with conditions.**
- Both systems integrate cleanly, build, and pass their browser suites on desktop and mobile.
- The answer pipeline routes, abstains on missing laws, and rejects unsupported numbers and citations.
- The databases are intact.

Conditions:
1. Do one live Groq rehearsal of the demo questions (not done here, by instruction).
2. Avoid off-topic questions until M1 is addressed.
3. Present legal content as unreviewed: neither the assistant answers nor the simulator stories have had professional legal approval.

# LAW SIMPLY 2.0 — Frontend

## Run
```bash
npm install
npm run dev:all      # API on :8787 + site on http://localhost:5173
npm run build        # typecheck + production build
```

## Pages (hash routes)
| Route | Page | Endpoints |
|---|---|---|
| `#/` | Home: hero, search, suggestions, domains, capabilities, workflow, live stats, CTAs | `/api/stats` |
| `#/assistant?q=` | Legal assistant: AI explanation (validated citations) vs original wording vs sources vs limitations; copy, PDF, audio, follow-ups, local history | `POST /api/v1/assistant/stream`, `/api/v1/readiness`; falls back to `/api/search` and says why |
| `#/answer?q=` | Classic answer page | `/api/search` |
| `#/explorer?id=` | Legislation library: title/year/type/method filters, article-number search, reader, version history, original PDF | `/api/legislation`, `/api/legislation/:id`, `/api/original/:v` |
| `#/simulator` | Guided scenario by domain with evidence | `/api/search` |
| `#/graph` | Legal map: zoom, pan, search, relation filter, amendment edges, node details → library | `/api/legislation`, `/api/v1/amendments` |
| `#/compare` | (1) versions of the same article, server diff; (2) law vs amending law, word diff | `/api/v1/legislation/:id/articles?historical=true`, `/api/v1/compare`, `/api/v1/amendments` |
| `#/reports` | Report preview + PDF/print | `/api/search` |
| `#/data` | Data quality + service readiness | `/api/stats`, `/api/v1/readiness` |
| `#/how`, `#/about`, `#/faq`, `#/disclaimer`, `#/history` | Static/explanatory pages | — |

## Design system
`src/components/ui.tsx`: PageHead, Page, Badge, Skeleton, EmptyState, ErrorState, Tabs (RTL arrow keys), Dialog, Toast, SearchInput, Stat, `useAsync` (loading/error/retry).
CSS tokens/utilities in `src/index.css` and `tailwind.config.js` (emerald `forest`, ivory `cream`, `gold`). `prefers-reduced-motion` is respected.

## API layer
`src/lib/api.ts` only. Typed responses, `ApiError` (`offline` / `unavailable` / `http`), one retry on network failure. No fake data: unavailable features show a truthful notice.

## Remaining backend dependencies
1. **PDF service**: no backend PDF endpoint exists in `contracts/backend/openapi.yaml`, so reports are rendered in the browser (html2pdf). Switch `downloadReportPdf` when one is added.
2. **Token streaming**: `/assistant/stream` sends one buffered answer event; the UI handles it. True token streaming needs a contract change.
3. **Graph data**: there is no graph endpoint; the map uses legislation types plus `/api/v1/amendments`.
4. **Bearer token**: if `LAW_API_TOKEN` is set, v1 needs `Authorization`; the frontend shows the 401 reason and falls back to retrieval.
5. AI answers need an OpenAI key on the server (`/api/v1/readiness` → `openai_configured`).

## Tests
```bash
npx tsc -b && npx oxlint && npm run build
npm run api & npx vite preview --port 4173 &
PLAYWRIGHT_DIR=<dir with playwright> CHROME_PATH=<chrome> node e2e/redesign.e2e.mjs
```
`e2e/redesign.e2e.mjs`: 73 checks (every route, RTL, overflow, desktop/tablet/mobile, search → answer → source record, explorer filters, simulator, graph, compare, PDF download, FAQ search). The AI-answer UI check intercepts the stream in the test only, using real sources from `/api/search`.

# LAW SIMPLY 2.0 — Frontend

## Run
```bash
npm install
npm run dev:all      # API on :8787 + site on http://localhost:5173
npm run build        # typecheck + production build
```

## Pages (hash routes)
| Route | Page | Data source |
|---|---|---|
| `#/` | Home: hero, question box, features, workflow, live DB stats | `/api/stats` |
| `#/assistant?q=` | Legal assistant (chat, 7 answer sections, copy, PDF, audio, follow-ups, history) | `/api/search`, `/api/explain` |
| `#/simulator` | Scenario simulator by topic | `/api/search` + `src/data/scenarios.ts` |
| `#/explorer?id=` | Legislation explorer: search, filters, article reader, document version history | `/api/legislation`, `/api/legislation/:id`, `/api/original/:v` |
| `#/graph` | Knowledge graph (zoom, search, node details → explorer) | `/api/legislation` |
| `#/compare` | Word-level comparison of any two articles | `/api/legislation/:id` |
| `#/reports` | Arabic report preview + PDF/print | `/api/search` |
| `#/data` | Data-quality dashboard | `/api/stats` |
| `#/about`, `#/history`, `#/answer?q=` | About, past questions, classic answer page | — |

## Design system
`src/components/ui.tsx`: PageHead, Page, Badge, Skeleton, EmptyState, ErrorState, Tabs (RTL arrow keys), Dialog, Toast, SearchInput, Stat, `useAsync` (loading/error/retry).
CSS tokens/utilities in `src/index.css` and `tailwind.config.js` (emerald `forest`, ivory `cream`, `gold`). `prefers-reduced-motion` is respected.

## API layer
`src/lib/api.ts` only. Typed responses, `ApiError` (`offline` / `unavailable` / `http`), one retry on network failure. No fake data: unavailable features show a truthful notice.

## Backend contracts still needed (not invented by the frontend)
1. `POST /api/explain` → `{ text }` (currently 501 `ai_not_configured`). Sections "الشرح المبسّط" and "تطبيق النص على الحالة" show an "unavailable" notice until it exists. Streaming would need SSE.
2. `GET /api/article/:id/versions` → superseded versions of an article (table rows exist with `superseded_at`) — for amendment comparison.
3. `GET /api/amendments` → stored amendment links (`amendments` table) — to draw amendment edges in the graph.

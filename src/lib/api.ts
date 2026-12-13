/** Client for the legislation API (pipeline/api.py). All legal text shown in the app comes from here. */

export interface Hit {
  id: number;
  score: number;
  matchedTerms: string[];
  legislation: {
    id: number; title: string; type: string; number: number | null; year: number | null;
    status: string; statusNote: string | null; consolidation: string; consolidationNote: string | null;
    publicationDate: string | null; gazetteNumber: string | null; effectiveRule: string | null; issuingAuthority: string | null;
  };
  article: {
    kind: 'article' | 'preamble' | 'unnumbered'; number: number | null; label: string; text: string;
    pageFrom: number | null; pageTo: number | null; method: 'pdf_text' | 'pdf_text_reordered' | 'ocr' | string; confidence: number | null;
    verification: 'unverified' | 'verified' | 'rejected'; verifiedBy: string | null; verifiedAt: string | null; superseded: boolean;
  };
  document: {
    versionId: number; url: string; listTitle: string | null; listPageUrl: string | null; sourceName: string; sourceKey: string;
    versionNo: number; sha256: string; retrievedAt: string; isCurrent: boolean;
  };
  /** Set by the assistant: 'verified' only after human review; everything else is shown as unverified. */
  evidenceStatus?: 'verified' | 'unverified';
}

export interface SearchResult {
  query: string; terms: string[]; articleNumbers: number[]; hits: Hit[]; mode: string; reason: string | null;
}

export interface Stats {
  sources: { key: string; name: string; baseUrl: string; accessStatus: string; accessNote: string | null; lastCrawledAt: string | null }[];
  documentsDiscovered: number; documentsDownloaded: number; downloadFailed: number; unsupportedFormat: number;
  documentVersions: number; supersededVersions: number; extractedOk: number; extractedByMethod: Record<string, number>;
  lowQualityExtractions: number; needsOcr: number; pendingExtraction: number; resolvedErrors: number; extractionFailed: number; legislation: number; legislationByType: Record<string, number>;
  articlesLive: number; articlesNumbered: number; articlesVerified: number; articlesUnverified: number; ocrArticlesAwaitingVerification: number;
  articlesSuperseded: number; errors: { at: string; stage: string; ref: string | null; message: string }[]; lastIngestion: string | null;
  semanticSearch: boolean; searchMode: string;
}

export interface LegislationRow {
  id: number; official_title: string; leg_type: string; number: number | null; year: number | null; status: string;
  consolidation: string; publication_date: string | null; articles: number; verified: number; methods: string | null; sources: string | null;
}

export interface Health { ok: boolean; searchMode: string; semanticSearch: boolean; ai: boolean }
export interface ExplainUnavailable { error: string; detail?: string }

/** Typed error: `offline` = browser offline, `unavailable` = API not running/not JSON, `http` = API answered with an error. */
export class ApiError extends Error {
  kind: 'offline' | 'unavailable' | 'http'; status: number; body: unknown;
  constructor(kind: ApiError['kind'], status = 0, body: unknown = null) { super(`API ${kind} ${status}`); this.kind = kind; this.status = status; this.body = body; }
}

async function req<T>(path: string, init?: RequestInit, retries = 1): Promise<T> {
  if (typeof navigator !== 'undefined' && !navigator.onLine) throw new ApiError('offline');
  let r: Response;
  try { r = await fetch(path, { headers: { Accept: 'application/json', 'Content-Type': 'application/json' }, ...init }); }
  catch { if (retries > 0) return req<T>(path, init, retries - 1); throw new ApiError('unavailable'); }
  const ct = r.headers.get('content-type') ?? '';
  if (!ct.includes('json')) throw new ApiError('unavailable', r.status);
  const body = await r.json();
  if (!r.ok) throw new ApiError('http', r.status, body);
  return body as T;
}
const get = <T,>(path: string) => req<T>(path);

export const api = {
  search: (q: string, limit = 4) => get<SearchResult>(`/api/search?${new URLSearchParams({ q, limit: String(limit) })}`),
  stats: () => get<Stats>('/api/stats'),
  legislation: () => get<LegislationRow[]>('/api/legislation'),
  legislationArticles: (id: number) => get<Hit[]>(`/api/legislation/${id}`),
  article: (id: number) => get<Hit>(`/api/article/${id}`),
  health: () => get<Health>('/api/health'),
  /** Backend currently answers 501 `ai_not_configured`; callers must show that truthfully. */
  explain: (question: string, articleIds: number[]) => req<{ text: string }>('/api/explain', { method: 'POST', body: JSON.stringify({ question, articleIds }) }, 0),
};

export const originalUrl = (versionId: number) => `/api/original/${versionId}`;

export const METHOD_LABEL: Record<string, string> = {
  pdf_text: 'طبقة النص في ملف PDF',
  pdf_text_reordered: 'طبقة النص في PDF (أُعيد ترتيب الأسطر آلياً)',
  ocr: 'تعرّف ضوئي على الحروف (OCR)',
};

export const TYPE_LABEL: Record<string, string> = {
  constitution: 'دستور', law: 'قانون', amending_law: 'قانون معدِّل', regulation: 'نظام', amending_regulation: 'نظام معدِّل',
  instructions: 'تعليمات', other: 'وثيقة تشريعية',
};

export const STATUS_LABEL: Record<string, string> = {
  in_force: 'ساري', amended: 'معدَّل', repealed: 'ملغى', unknown: 'حالة السريان غير مؤكدة',
};

export function isVerifiedHit(h: Hit) {
  return h.article.verification === 'verified' && !!h.article.verifiedAt;
}

/* ---------- Versioned backend contract: contracts/backend/openapi.yaml (/api/v1) ---------- */

export interface Page<T> { items: T[]; page: number; page_size: number; total: number; notice?: string }
export interface Readiness { database: string; openai_configured: boolean; model_access_verified: boolean; provider?: string | null; model?: string | null }
export interface DataQuality {
  documentsDiscovered: number; documentsDownloaded: number; legislation: number; articlesLive: number; articlesVerified: number;
  articlesUnverified: number; ocrArticlesAwaitingVerification: number; articlesSuperseded: number; needsOcr: number; extractionFailed: number; lastIngestion: string | null;
}
export interface Amendment { id: number; amending_legislation_id: number; target_title: string; target_legislation_id: number | null; match_method: string }
export type ClaimKind = 'right' | 'step' | 'deadline' | 'document' | 'where' | 'rule';
export interface Claim { text: string; citations: number[]; kind?: ClaimKind }
export interface AssistantAnswer {
  claims: Claim[]; questions: string[]; insufficient_evidence: boolean; sources: Hit[];
  retrieval: 'keyword_fts5' | 'keyword_vector_rrf' | string; retrieval_fallback?: string | null; model_fallback?: boolean;
  /** The server already validated this answer to the same question earlier in this run. */
  cached?: boolean;
  evidence_disclosure?: { verified_sources: number; unverified_sources: number; notice: string | null } | null;
  provider?: string | null; model?: string | null;
  /** The asker's facts as the model understood them (no legal content), the area of law, and the laws actually cited. */
  situation?: string | null; area?: { key: string; label: string } | null; applicable_laws?: string[];
  /** Set when the governing law is not in the database: the question is not answered from other laws. */
  notice?: string | null; reason?: string | null; evidence_reason?: string | null;
  /** Why there is no answer: the governing law is missing, or the laws searched hold no text on this situation. */
  abstention?: 'law_not_in_database' | 'governing_law_not_in_database' | 'insufficient_evidence' | 'needs_facts' | null;
  /** The situation as investigated: facts stated, every domain it touches, the legal sub-questions searched. */
  analysis?: SituationAnalysis | null;
  /** Each conclusion with what supports it, and each sub-question no text settles. */
  findings?: Finding[];
  /** Per legal sub-question with evidence: the governing passage, quoted verbatim from the article found. */
  provisions?: Provision[];
  /** Per claim, in order: how it relates to its cited text (quote, paraphrase, explanation, inference across articles). */
  claim_support?: ('quote' | 'paraphrase' | 'explanation' | 'inference')[];
  /** Where an unanswered question failed: no evidence, the model abstained, or every sentence failed the checks. */
  diagnosis?: { stage: 'answered' | 'retrieval' | 'model_abstained' | 'validation_rejected' | 'needs_facts'; evidence: 'sufficient' | 'partial' | 'none'; raw_claims: number; kept_claims: number } | null;
}
export interface Provision {
  key: string; question: string;
  sources: { id: number; law: string; article: string | null; label?: string | null; passage: string; limiting_passage: string | null; amended_by: string[]; url?: string | null; verification?: string }[];
}
export interface SituationAnalysis {
  facts: { parties: { key: string; label: string }[]; amounts: number[]; durations: string[]; documents: { key: string; label: string }[]; claims: { key: string; label: string }[] };
  domains: { key: string; label: string; missing_laws: string[] }[];
  subquestions: { key: string; domain: string; question: string; status: 'found' | 'depends_on_document' | 'not_indexed' | 'no_rule_found'; sources: number[]; missing_laws: string[] }[];
  follow_ups: { question: string; why: string }[];
  sufficiency?: 'sufficient' | 'partial' | 'none';
  /** The specific legal issues the situation raises, each searched in its own law, and how they relate. */
  issues?: LegalIssue[];
  /** The separate questions of a message that asks several. */
  parts?: string[];
}
export interface LegalIssue {
  key: string; question: string; status: 'found' | 'not_indexed' | 'no_rule_found'; sources: number[]; missing_law: string | null;
  from_context: boolean; related_to: string | null; relation: string | null; relation_label: string | null; reverse_of: string | null;
}
export type FindingStatus = 'confirmed_by_law' | 'supported_by_regulation' | 'conditional' | 'depends_on_document' | 'not_indexed' | 'not_established';
export interface Finding { status: FindingStatus; text: string; citations: number[]; missing_laws?: string[] }
/** Options for one assistant request. `context` holds up to 3 earlier user questions of the same conversation. */
export interface AssistantOptions { context?: string[]; providerConsent?: boolean; onProgress?: (p: AssistantProgress) => void; signal?: AbortSignal }
/** Progress of a streamed answer. `claims` only ever holds sentences that passed the server's citation checks. */
export interface AssistantProgress { sources: Hit[]; claims: Claim[] }

/** v1 error bodies are `{ error: { code, message } }`. */
export function apiErrorCode(e: unknown): string | null {
  const b = e instanceof ApiError ? (e.body as { error?: { code?: string } | string } | null) : null;
  return typeof b?.error === 'string' ? b.error : b?.error?.code ?? null;
}

/** Reads the SSE answer as it arrives: `sources`, then `claims` as they are checked, then the authoritative `answer`. */
async function assistantStream(question: string, { context = [], providerConsent = false, onProgress, signal }: AssistantOptions = {}): Promise<AssistantAnswer> {
  if (!navigator.onLine) throw new ApiError('offline');
  // The server accepts at most 3 context entries of 1–500 characters each.
  const ctx = context.map((c) => c.trim().slice(0, 500)).filter(Boolean).slice(-3);
  let r: Response;
  try {
    r = await fetch('/api/v1/assistant/stream', { method: 'POST', signal, headers: { 'Content-Type': 'application/json', Accept: 'text/event-stream' },
      body: JSON.stringify({ question, context: ctx, provider_consent: providerConsent }) });
  } catch (e) { if ((e as Error).name === 'AbortError') throw e; throw new ApiError('unavailable'); }
  const ct = r.headers.get('content-type') ?? '';
  if (!r.ok) throw new ApiError(ct.includes('json') ? 'http' : 'unavailable', r.status, ct.includes('json') ? await r.json() : null);
  if (!ct.includes('event-stream')) throw new ApiError('unavailable', r.status);
  if (!r.body) throw new ApiError('unavailable', r.status);
  const reader = r.body.getReader();
  const decoder = new TextDecoder();
  const progress: AssistantProgress = { sources: [], claims: [] };
  let buffer = '';
  for (;;) {
    let chunk: ReadableStreamReadResult<Uint8Array>;
    try { chunk = await reader.read(); } catch (e) { if ((e as Error).name === 'AbortError') throw e; throw new ApiError('unavailable'); }
    buffer += decoder.decode(chunk.value, { stream: !chunk.done });
    for (let end = buffer.indexOf('\n\n'); end >= 0; end = buffer.indexOf('\n\n')) {
      const m = buffer.slice(0, end).match(/^event: (\w+)\ndata: (.*)$/);
      buffer = buffer.slice(end + 2);
      if (!m) continue;
      const data = JSON.parse(m[2]);
      if (m[1] === 'answer') { void reader.cancel().catch(() => undefined); return data as AssistantAnswer; }
      if (m[1] === 'error') throw new ApiError('http', data.status, data);
      if (m[1] === 'sources') progress.sources = data.sources;
      if (m[1] === 'claims') progress.claims = data.claims;
      onProgress?.({ ...progress });
    }
    if (chunk.done) throw new ApiError('http', 502);
  }
}

export const v1 = {
  evidence: (question: string, context: string[] = []) => req<AssistantAnswer>('/api/v1/assistant/evidence', { method: 'POST', body: JSON.stringify({ question, context: context.slice(-3) }) }, 0),
  readiness: () => get<Readiness>('/api/v1/readiness'),
  dataQuality: () => get<DataQuality>('/api/v1/data-quality'),
  legislation: (page = 1, size = 100) => get<Page<LegislationRow>>(`/api/v1/legislation?page=${page}&page_size=${size}`),
  articles: (id: number, page = 1, historical = false, size = 100) =>
    get<Page<Hit> & { historical: boolean }>(`/api/v1/legislation/${id}/articles?page=${page}&page_size=${size}&historical=${historical}`),
  /** Fetches every page (bounded) of a legislation's articles. */
  allArticles: async (id: number, historical = false) => {
    const first = await v1.articles(id, 1, historical);
    const pages = Math.min(30, Math.ceil(first.total / first.page_size));
    const rest = await Promise.all(Array.from({ length: pages - 1 }, (_, i) => v1.articles(id, i + 2, historical)));
    return [first, ...rest].flatMap((p) => p.items);
  },
  amendments: async () => {
    const first = await get<Page<Amendment>>('/api/v1/amendments?page=1&page_size=100');
    return first;
  },
  assistant: assistantStream,
};

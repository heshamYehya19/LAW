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

async function get<T>(path: string): Promise<T> {
  const r = await fetch(path, { headers: { Accept: 'application/json' } });
  if (!r.ok) throw new Error(`API ${r.status}`);
  const ct = r.headers.get('content-type') ?? '';
  if (!ct.includes('json')) throw new Error('API unavailable');
  return r.json() as Promise<T>;
}

export const api = {
  search: (q: string, limit = 4) => get<SearchResult>(`/api/search?${new URLSearchParams({ q, limit: String(limit) })}`),
  stats: () => get<Stats>('/api/stats'),
  legislation: () => get<LegislationRow[]>('/api/legislation'),
  legislationArticles: (id: number) => get<Hit[]>(`/api/legislation/${id}`),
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

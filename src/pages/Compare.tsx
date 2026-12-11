import { useMemo, useState } from 'react';
import { api, TYPE_LABEL, type Hit } from '../lib/api';
import { diffWords } from '../lib/diff';
import { legCitation } from '../components/SourceCard';
import { Icon } from '../components/Icon';
import { EmptyState, ErrorState, Page, PageHead, Skeleton, useAsync } from '../components/ui';

function Picker({ label, value, onChange }: { label: string; value: Hit | null; onChange: (h: Hit | null) => void }) {
  const rows = useAsync(() => api.legislation(), []);
  const [leg, setLeg] = useState<number | null>(null);
  const arts = useAsync(() => (leg ? api.legislationArticles(leg) : Promise.resolve([] as Hit[])), [leg]);
  return (
    <fieldset className="card p-5 space-y-3">
      <legend className="sr-only">{label}</legend>
      <p className="font-semibold text-forest-900">{label}</p>
      {rows.loading ? <Skeleton lines={2} /> : rows.error ? <ErrorState error={rows.error} onRetry={rows.retry} /> : (
        <select className="input text-sm" value={leg ?? ''} onChange={(e) => { setLeg(Number(e.target.value) || null); onChange(null); }} aria-label={`${label}: التشريع`}>
          <option value="">اختر التشريع…</option>
          {rows.data!.map((r) => <option key={r.id} value={r.id}>{TYPE_LABEL[r.leg_type] ?? ''} · {r.official_title}</option>)}
        </select>
      )}
      {leg && (arts.loading ? <Skeleton lines={1} /> : (
        <select className="input text-sm" value={value?.id ?? ''} aria-label={`${label}: المادة`}
          onChange={(e) => onChange(arts.data?.find((h) => h.id === Number(e.target.value)) ?? null)}>
          <option value="">اختر المادة…</option>
          {arts.data!.map((h) => <option key={h.id} value={h.id}>{h.article.label}</option>)}
        </select>
      ))}
      {value && <p className="text-xs text-ink-500">{legCitation(value)} · النسخة {value.document.versionNo} · {value.document.retrievedAt.slice(0, 10)}</p>}
    </fieldset>
  );
}

export function ComparePage() {
  const [a, setA] = useState<Hit | null>(null);
  const [b, setB] = useState<Hit | null>(null);
  const parts = useMemo(() => (a && b ? diffWords(a.article.text, b.article.text) : null), [a, b]);
  const changed = parts?.filter((p) => p.t !== 'same').length ?? 0;
  return (
    <Page wide>
      <PageHead eyebrow="مقارنة النصوص والتعديلات" title="ما الذي تغيّر بالضبط؟" icon="diff">
        اختر مادتين (مثلاً مادة في القانون الأصلي ونصها في القانون المعدِّل) لعرض الفرق كلمةً بكلمة. النصوص كما استُخرجت من الوثائق دون أي تعديل.
      </PageHead>
      <div className="mt-8 grid md:grid-cols-2 gap-4">
        <Picker label="النص السابق" value={a} onChange={setA} />
        <Picker label="النص الحالي / المعدِّل" value={b} onChange={setB} />
      </div>
      <div className="mt-6">
        {!parts ? <EmptyState icon="diff" title="اختر مادتين لبدء المقارنة">ستظهر الإضافات باللون الأخضر والحذف باللون الأحمر.</EmptyState> : (
          <div className="card p-6">
            <div className="flex flex-wrap items-center gap-3 text-sm mb-4">
              <span className="chip bg-[#fbeee9] text-[#8a3f2a]">محذوف</span><span className="chip bg-forest-100 text-forest-800">مضاف</span>
              <span className="text-ink-500">{changed ? `${changed.toLocaleString('ar-JO')} موضع تغيير` : 'النصان متطابقان'}</span>
            </div>
            <p className="legal-text">
              {parts.map((p, i) => p.t === 'same' ? <span key={i}>{p.s} </span>
                : p.t === 'del' ? <del key={i} className="bg-[#fbeee9] text-[#8a3f2a] rounded px-0.5">{p.s} </del>
                : <ins key={i} className="bg-forest-100 text-forest-800 no-underline rounded px-0.5">{p.s} </ins>)}
            </p>
          </div>
        )}
      </div>
      <p className="mt-4 text-xs text-ink-500"><Icon name="info" className="w-3.5 h-3.5 inline" /> النسخ السابقة المحفوظة للمادة نفسها موجودة في قاعدة البيانات، لكن الخادم لا يوفّر لها نقطة وصول بعد؛ عند إضافتها ستظهر هنا تلقائياً كخيار.</p>
    </Page>
  );
}

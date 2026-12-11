import { useMemo, useState } from 'react';
import { api, v1, TYPE_LABEL, apiErrorCode, type Hit } from '../lib/api';
import { StatusBadge } from '../components/SourceCard';
import { diffWords } from '../lib/diff';
import { legCitation } from '../components/SourceCard';
import { Icon } from '../components/Icon';
import { Badge, EmptyState, ErrorState, Page, PageHead, Skeleton, Tabs, useAsync } from '../components/ui';

function Picker({ label, value, onChange, preset }: { label: string; value: Hit | null; onChange: (h: Hit | null) => void; preset?: number | null }) {
  const rows = useAsync(() => api.legislation(), []);
  const [leg, setLeg] = useState<number | null>(preset ?? null);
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

function Words({ a, b }: { a: string; b: string }) {
  const parts = useMemo(() => diffWords(a, b), [a, b]);
  return (
    <p className="legal-text">
      {parts.map((p, i) => p.t === 'same' ? <span key={i}>{p.s} </span>
        : p.t === 'del' ? <del key={i} className="bg-[#fbeee9] text-[#8a3f2a] rounded px-0.5">{p.s} </del>
        : <ins key={i} className="bg-forest-100 text-forest-800 no-underline rounded px-0.5">{p.s} </ins>)}
    </p>
  );
}

function Meta({ h, title }: { h: Hit; title: string }) {
  return (
    <div className="rounded-xl bg-cream-50 ring-1 ring-cream-200 p-4 text-sm">
      <p className="text-xs font-semibold text-ink-500">{title}</p>
      <p className="mt-1 font-semibold text-forest-900">{legCitation(h)} · {h.article.label}</p>
      <p className="mt-1 text-ink-500">النسخة {h.document.versionNo} · استُرجعت {h.document.retrievedAt.slice(0, 10)} · {h.document.sourceName}</p>
      <div className="mt-2 flex flex-wrap gap-2"><StatusBadge hit={h} />{h.article.superseded ? <Badge>نسخة سابقة</Badge> : <Badge tone="green">النسخة الحالية</Badge>}</div>
    </div>
  );
}

/** Versions of the same numbered article, compared by the backend (/api/v1/compare). */
function Versions() {
  const rows = useAsync(() => api.legislation(), []);
  const [leg, setLeg] = useState<number | null>(null);
  const arts = useAsync(() => (leg ? v1.allArticles(leg, true) : Promise.resolve([] as Hit[])), [leg]);
  const groups = useMemo(() => {
    const m = new Map<number, Hit[]>();
    for (const h of arts.data ?? []) if (h.article.kind === 'article' && h.article.number != null) m.set(h.article.number, [...(m.get(h.article.number) ?? []), h]);
    return [...m.entries()].filter(([, v]) => v.length > 1).sort((x, y) => x[0] - y[0]);
  }, [arts.data]);
  const [num, setNum] = useState<number | null>(null);
  const vers = groups.find(([n]) => n === num)?.[1] ?? [];
  const cur = vers.find((h) => !h.article.superseded) ?? vers[vers.length - 1];
  const [before, setBefore] = useState<number | null>(null);
  const b = before ?? vers.find((h) => h.id !== cur?.id)?.id ?? null;
  const cmp = useAsync(() => (b && cur ? v1.compare(b, cur.id) : Promise.resolve(null)), [b, cur?.id]);

  return (
    <div className="space-y-5">
      <div className="card p-5 grid md:grid-cols-3 gap-3">
        {rows.loading ? <Skeleton lines={1} /> : rows.error ? <ErrorState error={rows.error} onRetry={rows.retry} /> : (
          <select className="input text-sm" value={leg ?? ''} aria-label="التشريع" onChange={(e) => { setLeg(Number(e.target.value) || null); setNum(null); setBefore(null); }}>
            <option value="">١. اختر التشريع…</option>
            {rows.data!.map((r) => <option key={r.id} value={r.id}>{TYPE_LABEL[r.leg_type] ?? ''} · {r.official_title}</option>)}
          </select>
        )}
        {leg && (arts.loading ? <Skeleton lines={1} /> : (
          <select className="input text-sm" value={num ?? ''} aria-label="المادة" onChange={(e) => { setNum(Number(e.target.value) || null); setBefore(null); }} disabled={!groups.length}>
            <option value="">{groups.length ? `٢. اختر مادة لها أكثر من نسخة (${groups.length.toLocaleString('ar-JO')})` : 'لا توجد مواد بأكثر من نسخة'}</option>
            {groups.map(([n, v]) => <option key={n} value={n}>المادة ({n}) · {v.length.toLocaleString('ar-JO')} نسخ</option>)}
          </select>
        ))}
        {vers.length > 2 && (
          <select className="input text-sm" value={b ?? ''} aria-label="النسخة السابقة" onChange={(e) => setBefore(Number(e.target.value))}>
            {vers.filter((h) => h.id !== cur?.id).map((h) => <option key={h.id} value={h.id}>النسخة {h.document.versionNo} · {h.document.retrievedAt.slice(0, 10)}</option>)}
          </select>
        )}
      </div>
      {!!arts.error && <ErrorState error={arts.error} onRetry={arts.retry} />}
      {!num ? <EmptyState icon="diff" title="اختر تشريعاً ثم مادة">نعرض فقط المواد التي حفظت قاعدة البيانات لها أكثر من نسخة، ويقارنها الخادم سطراً بسطر.</EmptyState>
        : cmp.loading ? <div className="card p-6"><Skeleton lines={6} /></div>
        : cmp.error ? (apiErrorCode(cmp.error) ? <EmptyState icon="alert" title="لا يمكن مقارنة هاتين النسختين">رفض الخادم المقارنة لأنهما لا تمثلان المادة المرقّمة نفسها.</EmptyState> : <ErrorState error={cmp.error} onRetry={cmp.retry} />)
        : cmp.data && (
          <div className="card p-6 space-y-5">
            <div className="grid md:grid-cols-2 gap-4"><Meta h={cmp.data.before} title="قبل" /><Meta h={cmp.data.after} title="بعد" /></div>
            <p className="text-sm text-ink-500">{cmp.data.changes.filter((c) => c.operation !== 'equal').length.toLocaleString('ar-JO')} موضع تغيير · الفرق نصي فقط ولا يثبت تعديلاً قانونياً أو أثراً سارياً.</p>
            <div className="space-y-3">
              {cmp.data.changes.map((c, i) => c.operation === 'equal'
                ? <p key={i} className="legal-text text-ink-500 whitespace-pre-line">{c.before}</p>
                : <div key={i} className="rounded-xl ring-1 ring-gold-300 bg-gold-300/10 p-3"><Words a={c.before} b={c.after} /></div>)}
            </div>
          </div>
        )}
    </div>
  );
}

/** A law and the law that amends it (from /api/v1/amendments), compared article by article. */
function Amendments() {
  const am = useAsync(() => v1.amendments(), []);
  const rows = useAsync(() => api.legislation(), []);
  const [sel, setSel] = useState<number | null>(null);
  const m = am.data?.items.find((x) => x.id === sel);
  const [a, setA] = useState<Hit | null>(null);
  const [b, setB] = useState<Hit | null>(null);
  const title = (id: number | null) => rows.data?.find((r) => r.id === id)?.official_title ?? '—';
  if (am.loading) return <div className="card p-6"><Skeleton lines={4} /></div>;
  if (am.error) return <ErrorState error={am.error} onRetry={am.retry} />;
  if (!am.data?.items.length) return <EmptyState icon="diff" title="لا توجد روابط تعديل مستخرجة بعد" />;
  return (
    <div className="space-y-5">
      <ul className="grid md:grid-cols-2 gap-3">
        {am.data.items.map((x) => (
          <li key={x.id}>
            <button onClick={() => { setSel(x.id); setA(null); setB(null); }} aria-pressed={sel === x.id}
              className={`card card-hover w-full text-start p-4 ${sel === x.id ? '!border-gold-400 ring-2 ring-gold-300/50' : ''}`}>
              <p className="text-xs text-ink-500">التشريع المعدِّل</p><p className="font-semibold text-forest-900 text-sm leading-6">{title(x.amending_legislation_id)}</p>
              <p className="text-xs text-ink-500 mt-2">يعدّل</p><p className="font-semibold text-forest-900 text-sm leading-6">{x.target_title}</p>
              {!x.target_legislation_id && <Badge tone="gold">التشريع الأصلي غير موجود في قاعدة البيانات</Badge>}
            </button>
          </li>
        ))}
      </ul>
      <p className="text-xs text-ink-500"><Icon name="info" className="w-3.5 h-3.5 inline" /> روابط مستخرجة آلياً من العناوين، وليست تقريراً قانونياً موثّقاً بأثر التعديل.</p>
      {m && (
        <>
          <div className="grid md:grid-cols-2 gap-4">
            <Picker key={'a' + m.id} label="النص في التشريع الأصلي" value={a} onChange={setA} preset={m.target_legislation_id} />
            <Picker key={'b' + m.id} label="النص في التشريع المعدِّل" value={b} onChange={setB} preset={m.amending_legislation_id} />
          </div>
          {a && b ? <div className="card p-6"><div className="grid md:grid-cols-2 gap-4 mb-5"><Meta h={a} title="الأصلي" /><Meta h={b} title="المعدِّل" /></div><Words a={a.article.text} b={b.article.text} /></div>
            : <EmptyState icon="diff" title="اختر المادتين لعرض الفرق كلمة بكلمة" />}
        </>
      )}
    </div>
  );
}

export function ComparePage() {
  const [tab, setTab] = useState<'versions' | 'amend'>('versions');
  return (
    <Page wide>
      <PageHead eyebrow="مقارنة التشريعات" title="ما الذي تغيّر بالضبط؟" icon="diff">
        قارن نسختين محفوظتين للمادة نفسها، أو تصفّح روابط التعديل بين قانون وقانونه المعدِّل. النصوص كما استُخرجت من الوثائق، ولا نخترع نص تعديل غير موجود.
      </PageHead>
      <div className="mt-8 mb-5"><Tabs label="نوع المقارنة" value={tab} onChange={setTab} items={[{ id: 'versions', label: 'نسخ المادة' }, { id: 'amend', label: 'القانون وتعديله' }]} /></div>
      {tab === 'versions' ? <Versions /> : <Amendments />}
    </Page>
  );
}

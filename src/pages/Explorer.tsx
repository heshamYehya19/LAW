import { useMemo, useState } from 'react';
import { api, METHOD_LABEL, STATUS_LABEL, TYPE_LABEL, originalUrl, type LegislationRow } from '../lib/api';
import { navigate } from '../lib/route';
import { SourceCard } from '../components/SourceCard';
import { Icon } from '../components/Icon';
import { Badge, EmptyState, ErrorState, Page, PageHead, SearchInput, Skeleton, fmt, useAsync } from '../components/ui';

function Reader({ row }: { row: LegislationRow }) {
  const arts = useAsync(() => api.legislationArticles(row.id), [row.id]);
  const [q, setQ] = useState('');
  const num = Number(q.replace(/[٠-٩]/g, (d) => String('٠١٢٣٤٥٦٧٨٩'.indexOf(d))));
  const list = (arts.data ?? []).filter((h) => !q || (num ? h.article.number === num : h.article.text.includes(q) || h.article.label.includes(q)));
  const versions = [...new Map((arts.data ?? []).map((h) => [h.document.versionId, h.document])).values()];
  return (
    <div className="min-w-0">
      <div className="card p-6">
        <div className="flex flex-wrap gap-2">
          <Badge tone="gold">{TYPE_LABEL[row.leg_type] ?? row.leg_type}</Badge>
          <Badge>{STATUS_LABEL[row.status] ?? row.status}</Badge>
          {row.verified > 0 ? <Badge tone="green">{fmt(row.verified)} مادة موثّقة</Badge> : <Badge>غير متحقق منه بشرياً</Badge>}
        </div>
        <h2 className="font-display font-semibold tracking-tight text-2xl text-forest-900 mt-3 leading-snug">{row.official_title}</h2>
        <dl className="mt-4 grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
          <div><dt className="text-ink-500 text-xs">الرقم / السنة</dt><dd className="font-semibold">{row.number ?? '—'} / {row.year ?? '—'}</dd></div>
          <div><dt className="text-ink-500 text-xs">المواد</dt><dd className="font-semibold">{fmt(row.articles)}</dd></div>
          <div><dt className="text-ink-500 text-xs">تاريخ النشر</dt><dd className="font-semibold">{row.publication_date ?? 'غير مذكور'}</dd></div>
          <div><dt className="text-ink-500 text-xs">المصدر</dt><dd className="font-semibold truncate">{row.sources ?? '—'}</dd></div>
        </dl>
        {versions.length > 0 && (
          <details className="mt-4 text-sm">
            <summary className="cursor-pointer font-semibold text-forest-800">سجل نسخ الوثيقة ({fmt(versions.length)})</summary>
            <ul className="mt-2 space-y-1.5">
              {versions.map((d) => (
                <li key={d.versionId} className="flex flex-wrap items-center gap-2">
                  النسخة {d.versionNo} · استُرجعت {d.retrievedAt.slice(0, 10)} {d.isCurrent ? <Badge tone="green">الحالية</Badge> : <Badge>سابقة</Badge>}
                  <a className="text-forest-700 underline" href={originalUrl(d.versionId)} target="_blank" rel="noreferrer">الملف الأصلي</a>
                  <code dir="ltr" className="text-[11px] text-ink-500">sha256 {d.sha256.slice(0, 12)}</code>
                </li>
              ))}
            </ul>
          </details>
        )}
      </div>
      <div className="mt-5"><SearchInput value={q} onChange={setQ} label="ابحث داخل التشريع" placeholder="ابحث بكلمة أو اكتب رقم المادة (مثلاً 23)…" /></div>
      <div className="mt-5 grid gap-4">
        {arts.loading && <div className="card p-6"><Skeleton lines={6} /></div>}
        {!!arts.error && <ErrorState error={arts.error} onRetry={arts.retry} />}
        {arts.data && !list.length && <EmptyState title="لا توجد مواد مطابقة" />}
        {list.slice(0, 60).map((h) => <SourceCard key={h.id} hit={h} />)}
        {list.length > 60 && <p className="text-sm text-ink-500 text-center">يُعرض أول ٦٠ مادة. استخدم البحث لتضييق النتائج.</p>}
      </div>
    </div>
  );
}

export function ExplorerPage({ id }: { id?: number }) {
  const rows = useAsync(() => api.legislation(), []);
  const [q, setQ] = useState('');
  const [type, setType] = useState('all');
  const [method, setMethod] = useState('all');
  const [year, setYear] = useState('all');
  const years = useMemo(() => [...new Set((rows.data ?? []).map((r) => r.year).filter(Boolean))].sort((a, b) => b! - a!), [rows.data]);
  const types = useMemo(() => [...new Set((rows.data ?? []).map((r) => r.leg_type))], [rows.data]);
  const list = (rows.data ?? []).filter((r) =>
    (type === 'all' || r.leg_type === type) &&
    (method === 'all' || (r.methods ?? '').includes(method)) &&
    (year === 'all' || String(r.year) === year) &&
    (!q || r.official_title.includes(q) || String(r.year ?? '').includes(q) || String(r.number ?? '') === q));
  const sel = rows.data?.find((r) => r.id === id);

  return (
    <Page wide>
      <PageHead eyebrow="مكتبة التشريعات" title="كل نص، بمصدره ونسخته." icon="book">
        تصفّح التشريعات المستخرجة من المصادر الرسمية، وافتح أي تشريع لقراءة مواده مع رقم الصفحة وطريقة الاستخراج وحالة التحقق.
      </PageHead>
      <div className="mt-8 grid lg:grid-cols-[360px_1fr] gap-6 items-start">
        <div className="lg:sticky lg:top-20 space-y-3">
          <SearchInput value={q} onChange={setQ} label="بحث في العناوين" placeholder="ابحث بالعنوان أو السنة أو الرقم" />
          <div className="grid grid-cols-3 gap-2">
            <select className="input !py-2 text-sm" value={type} onChange={(e) => setType(e.target.value)} aria-label="نوع التشريع">
              <option value="all">كل الأنواع</option>{types.map((t) => <option key={t} value={t}>{TYPE_LABEL[t] ?? t}</option>)}
            </select>
            <select className="input !py-2 text-sm" value={method} onChange={(e) => setMethod(e.target.value)} aria-label="طريقة الاستخراج">
              <option value="all">كل طرق الاستخراج</option>{Object.entries(METHOD_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}
            </select>
            <select className="input !py-2 text-sm" value={year} onChange={(e) => setYear(e.target.value)} aria-label="السنة">
              <option value="all">كل السنوات</option>{years.map((y) => <option key={y} value={String(y)}>{y}</option>)}
            </select>
          </div>
          {rows.loading && <div className="card p-4"><Skeleton lines={8} /></div>}
          {!!rows.error && <ErrorState error={rows.error} onRetry={rows.retry} />}
          {rows.data && <p className="text-xs text-ink-500">{fmt(list.length)} من {fmt(rows.data.length)} تشريع</p>}
          <ul className="card divide-y divide-cream-200 max-h-[65vh] overflow-auto">
            {list.map((r) => (
              <li key={r.id}>
                <button onClick={() => navigate(`/explorer?id=${r.id}`)} aria-current={r.id === id}
                  className={`w-full text-start px-4 py-3 hover:bg-cream-50 ${r.id === id ? 'bg-cream-100 border-s-4 border-gold-400' : ''}`}>
                  <span className="block text-[14px] font-medium text-forest-900 leading-6 line-clamp-2">{r.official_title}</span>
                  <span className="block text-xs text-ink-500 mt-0.5">{TYPE_LABEL[r.leg_type] ?? r.leg_type} · {fmt(r.articles)} مادة</span>
                </button>
              </li>
            ))}
          </ul>
        </div>
        {sel ? <Reader row={sel} /> : (
          <EmptyState icon="book" title="اختر تشريعاً من القائمة">ستظهر هنا بيانات التشريع ومواده كاملة مع سجل نسخ الوثيقة الأصلية.</EmptyState>
        )}
      </div>
      {id && rows.data && !sel && <p className="mt-4 text-sm text-[#8a3f2a]"><Icon name="alert" className="w-4 h-4 inline" /> التشريع المطلوب غير موجود.</p>}
    </Page>
  );
}

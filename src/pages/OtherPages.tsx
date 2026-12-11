import { useEffect, useMemo, useState } from 'react';
import { TOPICS } from '../data/topics';
import { api, METHOD_LABEL, TYPE_LABEL, type Hit, type LegislationRow, type Stats } from '../lib/api';
import { clearHistory, loadHistory } from '../lib/storage';
import { askHref } from '../lib/route';
import { Icon } from '../components/Icon';
import { SourceCard } from '../components/SourceCard';
import { Disclaimer } from '../components/Layout';

function PageHead({ eyebrow, title, children }: { eyebrow: string; title: string; children?: React.ReactNode }) {
  return (
    <header className="animate-rise">
      <a href="#/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-forest-800 hover:text-forest-600"><Icon name="back" className="w-4 h-4" /> الرئيسية</a>
      <p className="eyebrow mt-6">{eyebrow}</p>
      <h1 className="font-serif text-4xl sm:text-5xl text-forest-900 mt-2">{title}</h1>
      {children && <div className="mt-3 text-ink-500 leading-8 max-w-3xl">{children}</div>}
    </header>
  );
}

function ApiError({ onRetry }: { onRetry: () => void }) {
  return (
    <div className="mt-8 card p-6" role="alert">
      <p className="font-semibold text-forest-900">تعذّر الاتصال بخادم البيانات.</p>
      <p className="text-sm text-ink-500 mt-1">شغّل <code dir="ltr" className="bg-cream-100 px-1.5 rounded">python -m pipeline.api</code> ثم أعد المحاولة.</p>
      <button className="btn-ghost mt-3" onClick={onRetry}><Icon name="refresh" className="w-4 h-4" /> إعادة المحاولة</button>
    </div>
  );
}

export function SourcesPage() {
  const [rows, setRows] = useState<LegislationRow[] | null>(null);
  const [err, setErr] = useState(false);
  const [n, setN] = useState(0);
  const [filter, setFilter] = useState('');
  const [type, setType] = useState('all');
  const [openId, setOpenId] = useState<number | null>(null);
  const [arts, setArts] = useState<Hit[] | null>(null);

  useEffect(() => { setErr(false); api.legislation().then(setRows).catch(() => setErr(true)); }, [n]);
  useEffect(() => { if (openId != null) { setArts(null); api.legislationArticles(openId).then(setArts).catch(() => setArts([])); } }, [openId]);

  const list = useMemo(() => (rows ?? []).filter((r) => (type === 'all' || r.leg_type === type) && (!filter || r.official_title.includes(filter))), [rows, filter, type]);
  const types = useMemo(() => [...new Set((rows ?? []).map((r) => r.leg_type))], [rows]);

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
      <PageHead eyebrow="من وثائق رسمية" title="قاعدة التشريعات">
        تشريعات جُمعت من مواقع حكومية أردنية رسمية، مقسّمة إلى مواد. النصوص مستخرجة آلياً؛ لا يُعدّ أي نص «موثّقاً» إلا بعد مراجعة بشرية مقابل الوثيقة الأصلية.
        <a href="#/data" className="mr-1 text-forest-800 underline decoration-gold-400 underline-offset-4">حالة البيانات</a>
      </PageHead>
      {err && <ApiError onRetry={() => setN((x) => x + 1)} />}
      {!rows && !err && <div className="mt-8 h-40 rounded-2xl bg-cream-200/60 animate-pulse" />}
      {rows && (
        <>
          <div className="mt-8 flex flex-wrap gap-2 items-center">
            <input value={filter} onChange={(e) => setFilter(e.target.value)} placeholder="ابحث في العناوين…" className="rounded-xl border border-cream-200 bg-white px-3 py-2 text-sm w-full sm:w-64" aria-label="تصفية العناوين" />
            <div className="flex flex-wrap gap-2" role="tablist" aria-label="نوع التشريع">
              {['all', ...types].map((t) => (
                <button key={t} role="tab" aria-selected={type === t} onClick={() => setType(t)}
                  className={`rounded-full px-3 py-1.5 text-sm font-semibold border transition ${type === t ? 'bg-forest-800 text-cream-50 border-forest-800' : 'bg-white border-cream-200 text-ink-700 hover:border-gold-400'}`}>
                  {t === 'all' ? 'الكل' : TYPE_LABEL[t] ?? t} <span className="opacity-60">({t === 'all' ? rows.length : rows.filter((r) => r.leg_type === t).length})</span>
                </button>
              ))}
            </div>
          </div>
          <ul className="mt-5 card divide-y divide-cream-200" data-legislation-list>
            {list.map((r) => (
              <li key={r.id}>
                <button className="w-full text-right flex flex-wrap items-center gap-3 p-4 hover:bg-cream-50" onClick={() => setOpenId(openId === r.id ? null : r.id)} aria-expanded={openId === r.id}>
                  <span className="flex-1 min-w-[200px]">
                    <span className="block font-semibold text-forest-900">{r.official_title}</span>
                    <span className="block text-xs text-ink-500 mt-0.5">{TYPE_LABEL[r.leg_type] ?? r.leg_type} · {r.sources} · {(r.methods ?? '').split(',').map((m) => METHOD_LABEL[m] ?? m).join('، ')}</span>
                  </span>
                  <span className="chip bg-cream-100 text-ink-700">{r.articles} مادة</span>
                  <span className={`chip ${r.verified ? 'bg-forest-100 text-forest-800' : 'bg-gold-300/25 text-gold-600'}`}>{r.verified} موثّقة</span>
                </button>
                {openId === r.id && (
                  <div className="p-4 bg-cream-50/60 grid gap-4">
                    {!arts && <div className="h-24 rounded-xl bg-cream-200/60 animate-pulse" />}
                    {arts && arts.slice(0, 5).map((h) => <SourceCard key={h.id} hit={h} />)}
                    {arts && arts.length > 5 && <p className="text-sm text-ink-500">تُعرض أول 5 من {arts.length} مقطعاً. ابحث برقم المادة واسم القانون من الصفحة الرئيسية للوصول لمادة محددة.</p>}
                  </div>
                )}
              </li>
            ))}
            {list.length === 0 && <li className="p-6 text-center text-ink-500">لا توجد نتائج.</li>}
          </ul>
        </>
      )}
    </div>
  );
}

const ACCESS_LABEL: Record<string, string> = {
  ok: 'متاح', blocked_bot_protection: 'محجوب بحماية ضد البرامج الآلية (لم نتجاوزها)', http_error: 'خطأ HTTP', unreachable: 'غير متاح', unknown: 'لم يُفحص',
  unsupported_layout: 'بنية غير مدعومة',
};

export function DataPage() {
  const [s, setS] = useState<Stats | null>(null);
  const [err, setErr] = useState(false);
  const [n, setN] = useState(0);
  useEffect(() => { setErr(false); api.stats().then(setS).catch(() => setErr(true)); }, [n]);

  const tiles: [string, number | string, string?][] = s ? [
    ['وثائق مكتشفة', s.documentsDiscovered],
    ['وثائق نُزّلت', s.documentsDownloaded, s.downloadFailed ? `${s.downloadFailed} فشل` : undefined],
    ['وثائق استُخرج نصها', s.extractedOk, Object.entries(s.extractedByMethod).map(([k, v]) => `${METHOD_LABEL[k] ?? k}: ${v}`).join(' · ')],
    ['بانتظار OCR / قيد المعالجة / فشل', `${s.needsOcr} / ${s.pendingExtraction} / ${s.extractionFailed}`],
    ['تشريعات', s.legislation],
    ['مواد ومقاطع حالية', s.articlesLive, `${s.articlesNumbered} مادة مرقّمة`],
    ['مواد موثّقة بمراجعة بشرية', s.articlesVerified],
    ['غير متحقق منها', s.articlesUnverified],
    ['مواد OCR بانتظار التحقق', s.ocrArticlesAwaitingVerification],
    ['نسخ سابقة محفوظة', s.articlesSuperseded, `${s.supersededVersions} نسخة وثيقة سابقة`],
  ] : [];

  return (
    <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
      <PageHead eyebrow="لوحة داخلية" title="حالة البيانات">أرقام فعلية من قاعدة البيانات، تُقرأ مباشرة من <code dir="ltr" className="bg-cream-100 px-1.5 rounded text-sm">data/lawsimply.db</code>.</PageHead>
      {err && <ApiError onRetry={() => setN((x) => x + 1)} />}
      {s && (
        <>
          <div className="mt-8 grid grid-cols-2 md:grid-cols-5 gap-3" data-stats>
            {tiles.map(([label, val, sub]) => (
              <div key={label} className="card p-4">
                <p className="text-xs text-ink-500">{label}</p>
                <p className="font-serif text-3xl text-forest-900 mt-1 tabular-nums">{val}</p>
                {sub && <p className="text-[11px] text-ink-500 mt-1 leading-5">{sub}</p>}
              </div>
            ))}
          </div>
          <p className="mt-3 text-sm text-ink-500">آخر عملية جمع: {s.lastIngestion ? new Date(s.lastIngestion).toLocaleString('ar-JO') : '—'} · البحث: كلمات مفتاحية (SQLite FTS5) · البحث الدلالي: {s.semanticSearch ? 'مفعّل' : 'غير مفعّل'}</p>

          <h2 className="mt-10 font-bold text-lg text-forest-900">المصادر الرسمية</h2>
          <ul className="mt-3 card divide-y divide-cream-200">
            {s.sources.map((src) => (
              <li key={src.key} className="p-4 flex flex-wrap items-center gap-3">
                <span className="flex-1 min-w-[200px]"><span className="font-semibold text-forest-900">{src.name}</span> <a href={src.baseUrl} target="_blank" rel="noreferrer" className="text-xs text-ink-500 underline" dir="ltr">{src.baseUrl.replace('https://', '')}</a>
                  {src.accessNote && <span className="block text-xs text-ink-500 mt-1">{src.accessNote}</span>}</span>
                <span className={`chip ${src.accessStatus === 'ok' ? 'bg-forest-100 text-forest-800' : 'bg-[#f6e3dc] text-[#8a3f2a]'}`}>{ACCESS_LABEL[src.accessStatus] ?? src.accessStatus}</span>
              </li>
            ))}
          </ul>

          <h2 className="mt-10 font-bold text-lg text-forest-900">أخطاء غير محلولة</h2>
          {s.resolvedErrors > 0 && <p className="mt-1 text-xs text-ink-500">{s.resolvedErrors} خطأ تنزيل سابق حُلّ بإعادة المحاولة (محفوظ في السجل).</p>}
          {s.errors.length === 0 ? <p className="mt-2 text-sm text-ink-500">لا أخطاء مسجّلة.</p> : (
            <ul className="mt-3 card divide-y divide-cream-200 text-sm">
              {s.errors.map((e, i) => <li key={i} className="p-3"><span className="text-xs text-ink-500" dir="ltr">{e.at} · {e.stage}</span><p className="text-ink-700 break-all">{e.message}</p></li>)}
            </ul>
          )}
        </>
      )}
    </div>
  );
}

export function HistoryPage() {
  const [items, setItems] = useState(loadHistory);
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
      <PageHead eyebrow="محفوظة على جهازك فقط" title="أسئلتي السابقة">تُحفظ أسئلتك في متصفحك فقط؛ يُرسل نص السؤال إلى خادم البحث المحلي لاسترجاع النصوص.</PageHead>
      {items.length === 0 ? (
        <div className="mt-10 card p-10 text-center">
          <span className="mx-auto grid place-items-center w-14 h-14 rounded-2xl bg-cream-100 text-gold-500"><Icon name="clock" className="w-7 h-7" /></span>
          <h2 className="mt-4 font-bold text-lg text-forest-900">لا توجد أسئلة بعد</h2>
          <p className="text-ink-500 mt-1">اطرح سؤالك الأول وسيظهر هنا.</p>
          <a href="#/" className="btn-primary mt-5">اطرح سؤالاً</a>
        </div>
      ) : (
        <>
          <ul className="mt-8 card divide-y divide-cream-200">
            {items.map((h) => (
              <li key={h.id}>
                <a href={askHref(h.question, h.topic ?? undefined)} className="flex items-center gap-4 p-4 sm:p-5 hover:bg-cream-50 transition">
                  <span className="grid place-items-center w-10 h-10 rounded-xl bg-cream-100 text-forest-800 shrink-0"><Icon name="clock" className="w-5 h-5" /></span>
                  <span className="flex-1 min-w-0">
                    <span className="block font-semibold text-forest-900 truncate">{h.question}</span>
                    <span className="block text-xs text-ink-500 mt-0.5">
                      {h.topic ? TOPICS[h.topic]?.label : 'بلا موضوع محدد'} · {new Date(h.createdAt).toLocaleString('ar-JO', { dateStyle: 'medium', timeStyle: 'short' })}
                    </span>
                  </span>
                  <Icon name="back" className="w-4 h-4 rotate-180 text-ink-500" />
                </a>
              </li>
            ))}
          </ul>
          <button className="btn-ghost mt-4" onClick={() => { clearHistory(); setItems([]); }}><Icon name="trash" className="w-4 h-4" /> مسح السجل</button>
        </>
      )}
    </div>
  );
}

export function AboutPage() {
  return (
    <div className="max-w-4xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
      <PageHead eyebrow="المنهجية" title="كيف تعمل المنصة؟" />
      <div className="mt-8 grid gap-5">
        {[
          ['جمع من مصادر رسمية', 'نقرأ قوائم التشريعات المنشورة علناً على مواقع حكومية أردنية (وزارة العدل، دائرة قاضي القضاة، وزارة العمل، وزارة الصناعة والتجارة)، وننزّل الملفات ونحتفظ بنسخة مطابقة مع بصمتها (sha256). موقع ديوان التشريع والرأي يفرض حماية ضد البرامج الآلية، ولا نتجاوزها.'],
          ['استخراج قابل للتتبع', 'نستخرج النص من طبقة النص في ملف PDF، ونقارنه بالتعرّف الضوئي على عيّنة صفحات. إن لم يتطابقا نستخدم التعرّف الضوئي (OCR) للوثيقة كاملة. كل مادة مرتبطة برقم الصفحة ونسخة الملف الأصلي.'],
          ['لا نصوص من الذاكرة', 'كل نص قانوني يظهر في المنصة مأخوذ من وثيقة رسمية محفوظة. لا نولّد نصوصاً أو أرقام مواد أو تواريخ. إن لم يُقرأ رقم مادة نكتب «رقمها غير مقروء».'],
          ['التحقق بشري فقط', 'لا يصبح النص «موثّقاً» لمجرد أنه من موقع رسمي. التوثيق يتم بمراجعة إنسان للنص مقابل الأصل، ويُسجّل اسمه وتاريخه. نصوص OCR تبقى غير موثّقة حتى تُراجع.'],
          ['النسخ والتعديلات', 'إذا تغيّر ملف على الموقع الرسمي نحفظه كنسخة جديدة ونُبقي القديمة. نميّز القوانين الأصلية عن القوانين المعدِّلة، وحالة السريان تبقى «غير مؤكدة» ما لم يثبتها مصدر.'],
          ['البحث', 'بحث نصي بالكلمات المفتاحية (SQLite FTS5) مع تطبيع عربي وتوسيع لبعض كلمات العامية. لا يوجد بحث دلالي ولا ذكاء اصطناعي مفعّل حالياً؛ إن لم يكفِ الدليل نقول ذلك.'],
          ['المحاكاة', 'سيناريوهات تعليمية افتراضية تعرض بجانبها نصوصاً مسترجعة من القاعدة. تعليقاتها إرشادات عامة وليست تفسيراً للنصوص.'],
        ].map(([t, d]) => (
          <div key={t} className="card p-6">
            <h2 className="font-bold text-lg text-forest-900">{t}</h2>
            <p className="mt-2 text-ink-700 leading-8">{d}</p>
          </div>
        ))}
        <Disclaimer />
      </div>
    </div>
  );
}

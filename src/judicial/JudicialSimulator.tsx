import { Component, lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react';
import { api, type Hit } from '../lib/api';
import { originalUrl } from '../lib/api';
import { CATALOG, loadCase, type CaseId } from './catalog';
import { COURTS, type CaseFile, type Court } from './types';
import { decisionFor } from './branches';
const EmploymentStory=lazy(()=>import('./narrative/EmploymentStory'));
const PilotStory=lazy(()=>import('./narrative/DeliveryPilot'));

class StoryErrorBoundary extends Component<{children:ReactNode;onClose:()=>void},{failed:boolean}> {
  state={failed:false};
  static getDerivedStateFromError(){return {failed:true};}
  render(){return this.state.failed?<div role="alert" className="mt-8 rounded-xl bg-white p-6">تعذر تحميل القصة. <button className="underline" onClick={()=>window.location.reload()}>تحديث الصفحة</button> <button className="mr-3 underline" onClick={this.props.onClose}>كل الملفات</button></div>:this.props.children;}
}

type Progress = { stage:number; court:Court|null; picks:(number|null)[] };
const initial = ():Progress => ({stage:0,court:null,picks:[null,null]});
const labels=['ملف القضية','الأدلة','الاختصاص','القرار الأول','القرار الثاني','الخلاصة'];
// Changed branching invalidates the previous version's second-choice meanings.
const storageKey=(id:CaseId)=>`law-simply-judicial-v2:${id}`;
const statusLabel:Record<string,string>={in_force:'ساري وفق السجل',amended:'معدل وفق السجل',repealed:'ملغى وفق السجل',unknown:'غير معروفة'};
function sourceUrl(raw: string | null | undefined): string | null {
  try { const u=new URL(raw || ''); return (u.protocol==='https:' || u.protocol==='http:') && !u.username && !u.password ? u.href : null; }
  catch { return null; }
}

function CourtGuide() {
  return <details className="mt-8 rounded-2xl border border-cream-300 bg-white p-5 sm:p-7"><summary className="cursor-pointer font-bold text-forest-900">دليل مختصر للمحاكم ومصادر رسمية</summary>
    <p className="mt-3 text-sm leading-7 text-ink-500">هذا دليل عام وليس مخططاً إلزامياً لكل قضية. الاختصاص وطرق الطعن تتوقف على نوع القضية والقرار والصفة والشروط السارية.</p>
    <dl className="mt-4 grid gap-4 sm:grid-cols-2"><div><dt className="font-bold">الصلح والبداية</dt><dd className="mt-1 text-sm leading-7">محاكم نظامية بدرجة أولى في قضايا تدخل ضمن اختصاص كل منها، وقد تنظر البداية بصفتها الاستئنافية في بعض الطعون.</dd></div>
      <div><dt className="font-bold">الاستئناف والتمييز</dt><dd className="mt-1 text-sm leading-7">تختلف الجهة التي تنظر الطعن بحسب الحكم والقانون. التمييز محكمة قانون وليست مرحلة تلقائية لكل قضية.</dd></div>
      <div><dt className="font-bold">القضاء الشرعي</dt><dd className="mt-1 text-sm leading-7">يختص بمسائل الأحوال الشخصية للمسلمين وفق القانون، وتختلف الشروط باختلاف الأطراف والموضوع.</dd></div>
      <div><dt className="font-bold">القضاء الإداري والجهات المتخصصة</dt><dd className="mt-1 text-sm leading-7">توجد محاكم إدارية وجهات متخصصة، ويحدد القانون نطاق اختصاص كل منها. لا نفترض انطباقها على الواقعة دون مراجعة.</dd></div></dl>
    <div className="mt-4 flex flex-wrap gap-x-5 gap-y-2 text-sm font-semibold text-forest-700"><a className="underline" href="https://moj.gov.jo/AR/Pages/مصطلحات_قانونية" target="_blank" rel="noreferrer">مصطلحات وزارة العدل ↗</a><a className="underline" href="https://www.moj.gov.jo/EchoBusV3.0/SystemAssets/90374ea3-c4af-4e2d-a47c-6817edcfd582.pdf" target="_blank" rel="noreferrer">قانون محاكم الصلح ↗</a><a className="underline" href="https://sjd.gov.jo/AR/Pages/نبذة_عن_الدائرة" target="_blank" rel="noreferrer">دائرة قاضي القضاة ↗</a></div>
  </details>;
}

function readProgress(id:CaseId):Progress {
  try {
    const current=localStorage.getItem(storageKey(id));
    const legacy=current===null ? localStorage.getItem(`law-simply-judicial-v1:${id}`) : null;
    const p=JSON.parse(current ?? legacy ?? 'null') as Progress|null;
    if (!p || !Number.isInteger(p.stage) || p.stage<0 || p.stage>5 || !Array.isArray(p.picks) || p.picks.length!==2 || p.picks.some(x=>x!==null && x!==0 && x!==1) || (p.court!==null && !COURTS.some(c=>c.id===p.court))) return initial();
    // Do not restore an impossible future state after stale or corrupted storage.
    if ((p.stage>=3 && !p.court) || (p.stage>=4 && p.picks[0]===null) || (p.stage>=5 && p.picks[1]===null)) return initial();
    // The alternate second decision has new content; retain the earlier
    // progress while requiring that decision to be made again.
    if (legacy && p.picks[0]===1 && p.stage>=4) return {...p,stage:4,picks:[1,null]};
    return p;
  } catch { return initial(); }
}

function EvidenceSearch({ query }: {query:string}) {
  const [status,setStatus]=useState<'idle'|'loading'|'done'|'error'>('idle');
  const [hits,setHits]=useState<Hit[]>([]);
  async function search() {
    setStatus('loading');
    try { const r=await api.search(query,4); setHits(r.hits); setStatus('done'); }
    catch { setStatus('error'); }
  }
  return <section className="mt-8 rounded-2xl border border-cream-300 bg-cream-50 p-5" aria-labelledby="search-evidence-title">
    <h3 id="search-evidence-title" className="font-bold text-forest-900">استكشاف نصوص من قاعدة البيانات</h3>
    <p className="mt-2 text-sm leading-7 text-ink-700">البحث اختياري. النتائج مرشحة للقراءة وليست دليلاً مؤكداً على انطباقها على القصة؛ تحقق من المصدر والحالة والتاريخ.</p>
    <button className="btn-ghost mt-3" onClick={search} disabled={status==='loading'}>{status==='loading'?'جارٍ البحث…':status==='error'?'إعادة المحاولة':'ابحث عن نصوص ذات صلة'}</button>
    <div aria-live="polite">{status==='error' && <p className="mt-3 text-sm text-[#8a3f2a]">تعذر الاتصال بخدمة البحث. يمكنك متابعة القصة ومراجعة المصدر الرسمي أدناه.</p>}
      {status==='done' && !hits.length && <p className="mt-3 text-sm">لم نجد نصوصاً لهذا البحث. لا يعني ذلك عدم وجود قانون منطبق.</p>}
      {status==='done' && hits.map(h=><article key={h.id} className="mt-3 rounded-xl border border-cream-300 bg-white p-4">
        <p className="font-bold text-forest-900">{h.legislation.title} — {h.article.label}</p>
        <p className="mt-1 text-xs text-ink-500">{h.article.verification==='verified'?'مسجل كمراجع بشرياً':'غير مراجع بشرياً'} · حالة التشريع: {statusLabel[h.legislation.status] ?? 'غير معروفة'}</p>
        <p className="mt-1 text-xs text-ink-500">الصفحة: {h.article.pageFrom ?? 'غير متاحة'} · طريقة الاستخراج: {h.article.method === 'ocr' ? 'تعرّف ضوئي' : h.article.method?.startsWith('pdf_text') ? 'نص PDF' : 'غير محددة'}</p>
        <p className="mt-2 text-sm leading-7">{h.article.text.slice(0,350)}{h.article.text.length>350?'…':''}</p>
        <a className="mt-2 inline-block text-sm font-semibold text-forest-700 underline" href={originalUrl(h.document.versionId)} target="_blank" rel="noreferrer">فتح المستند المحفوظ، إن توفر</a>
        {sourceUrl(h.document.url) && <a className="mr-4 mt-2 inline-block text-sm font-semibold text-forest-700 underline" href={sourceUrl(h.document.url)!} target="_blank" rel="noopener noreferrer">زيارة رابط المصدر المسجل</a>}
      </article>)}
    </div>
  </section>;
}

function Story({ scenario, onClose }:{scenario:CaseFile; onClose:()=>void}) {
  const id=scenario.id as CaseId;
  const [progress,setProgress]=useState<Progress>(()=>readProgress(id));
  const [document,setDocument]=useState(0);
  useEffect(()=>{try {localStorage.setItem(storageKey(id),JSON.stringify(progress));} catch {/* storage is optional */}},[id,progress]);
  const {stage,court,picks}=progress;
  const advance=()=>setProgress(p=>({...p,stage:Math.min(5,p.stage+1)}));
  const back=()=>setProgress(p=>({...p,stage:Math.max(0,p.stage-1)}));
  const setCourt=(value:Court)=>setProgress(p=>({...p,court:value}));
  const choose=(index:number)=>setProgress(p=>{const next=[...p.picks];const step=p.stage-3;next[step]=index;if(step===0)next[1]=null;return {...p,picks:next};});
  const selection=stage>=3 && stage<5 ? picks[stage-3] : null;
  const decision=stage>=3 && stage<5 ? decisionFor(scenario,stage-3,picks[0]) : null;
  return <section dir="rtl" className="mt-8 overflow-hidden rounded-3xl border border-cream-300 bg-white shadow-sm" aria-labelledby="case-title">
    <div className="bg-forest-900 px-5 py-7 text-cream-50 sm:px-9 sm:py-10">
      <button className="text-sm text-gold-300 underline underline-offset-4" onClick={onClose}>كل الملفات</button>
      <div className="mt-5 flex flex-wrap items-start justify-between gap-4"><div><p className="text-xs font-bold tracking-wide text-gold-300">ملف افتراضي / {scenario.subtitle}</p><h2 id="case-title" className="mt-2 font-display text-3xl font-bold sm:text-4xl">{scenario.title}</h2><p className="mt-3 max-w-3xl text-sm leading-7 text-cream-100">{scenario.setting}</p></div><span className="rounded-full border border-white/30 px-3 py-1 text-xs">قصة تعليمية</span></div>
      <p className="mt-5 text-xs leading-6 text-cream-200">الوقائع والمستندات افتراضية. لا يصدر هنا حكم أو تمثيل قانوني، ولا تُضمن نتيجة قضائية.</p>
    </div>
    <div className="p-5 sm:p-9">
      <div className="mb-3 flex justify-between text-xs font-semibold text-ink-500"><span>رحلتك في القضية</span><span>المرحلة {stage+1} من {labels.length}</span></div><div className="mb-4 h-1.5 overflow-hidden rounded-full bg-cream-200" role="progressbar" aria-label="التقدم في القضية" aria-valuemin={1} aria-valuemax={labels.length} aria-valuenow={stage+1}><div className="h-full bg-forest-600 transition-[width] motion-reduce:transition-none" style={{width:`${(stage+1)*100/labels.length}%`}} /></div>
      <nav aria-label="مراحل القضية" className="overflow-x-auto"><ol className="flex min-w-[620px] gap-2">{labels.map((label,i)=><li key={label} className="flex-1"><button onClick={()=>i<=stage&&setProgress(p=>({...p,stage:i}))} disabled={i>stage} aria-current={i===stage?'step':undefined} className={`w-full rounded-xl border px-2 py-3 text-right text-xs ${i===stage?'border-forest-600 bg-forest-50 font-bold text-forest-900':'border-cream-200 text-ink-500'} disabled:opacity-50`}><span className="block text-gold-600">{String(i+1).padStart(2,'0')}</span>{label}</button></li>)}</ol></nav>
      <div className="mt-8 min-h-[300px]" aria-live="polite">
        {stage===0 && <div className="grid gap-8 lg:grid-cols-2"><div><p className="eyebrow">المشهد الأول</p><h3 className="mt-2 text-2xl font-bold text-forest-900">من هم أطراف القصة؟</h3><div className="mt-5 grid gap-3 sm:grid-cols-2">{scenario.parties.map(p=><div key={p.name} className="rounded-2xl bg-cream-100 p-4"><span className="text-xl text-gold-600">◈</span><p className="mt-2 font-bold">{p.name}</p><p className="mt-1 text-sm text-ink-500">{p.role}</p></div>)}</div><div className="mt-6 rounded-xl border-r-4 border-gold-400 bg-cream-50 p-4"><p className="text-xs font-bold text-ink-500">السؤال القانوني التعليمي</p><p className="mt-2 font-semibold leading-8">{scenario.issue}</p></div></div><div><p className="eyebrow">تسلسل الأحداث</p><ol className="mt-4 space-y-4 border-r-2 border-forest-200 pr-5">{scenario.events.map(e=><li key={e.time}><p className="text-xs font-bold text-forest-700">{e.time}</p><p className="mt-1 leading-7">{e.description}</p></li>)}</ol></div></div>}
        {stage===1 && <div><p className="eyebrow">غرفة الأدلة</p><h3 className="mt-2 text-2xl font-bold text-forest-900">افحص المستندات</h3><p className="mt-2 text-sm leading-7 text-ink-500">كل ما في ملف القصة افتراضي. وجود مستند لا يعني صحة محتواه أو حسم النزاع.</p><div className="mt-5 grid gap-4 lg:grid-cols-[240px_1fr]"><div className="grid content-start gap-2">{scenario.documents.map((d,i)=><button key={d.title} onClick={()=>setDocument(i)} aria-pressed={document===i} className={`rounded-xl border p-4 text-right ${document===i?'border-forest-600 bg-forest-50':'border-cream-300'}`}>{d.title}</button>)}</div><article className="rounded-2xl border border-cream-300 bg-cream-50 p-6"><p className="text-xs font-bold text-gold-600">مستند افتراضي</p><h4 className="mt-3 text-xl font-bold">{scenario.documents[document].title}</h4><p className="mt-4 leading-8">{scenario.documents[document].content}</p><p className="mt-5 border-t border-cream-300 pt-4 text-sm leading-7 text-ink-500">حدود المستند: {scenario.documents[document].limitation}</p></article></div></div>}
        {stage===2 && <div><p className="eyebrow">خريطة الاختصاص</p><h3 className="mt-2 text-2xl font-bold text-forest-900">أي مسار يستحق البحث؟</h3><p className="mt-2 text-sm leading-7 text-ink-500">اختر فئة عامة للتعلم. المحكمة المحددة والاختصاص يتوقفان على الوقائع والقانون الساري.</p><div className="mt-5 grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="المسار القضائي">{COURTS.map(c=><button key={c.id} role="radio" aria-checked={court===c.id} onClick={()=>setCourt(c.id)} className={`rounded-xl border p-4 text-right ${court===c.id?'border-forest-600 bg-forest-50 ring-2 ring-forest-100':'border-cream-300'}`}><span className="font-bold text-forest-900">{c.label}</span><span className="mt-1 block text-sm leading-6 text-ink-500">{c.description}</span></button>)}</div>{court && <div className="mt-5 rounded-xl bg-cream-100 p-5"><p className="font-bold text-forest-900">{court===scenario.court?'مسار محتمل للدراسة':'راجع طبيعة النزاع'}</p><p className="mt-2 leading-8">{scenario.courtExplanation}</p><p className="mt-2 text-sm leading-7 text-ink-700">{scenario.appeal}</p><a href={scenario.source.url} target="_blank" rel="noreferrer" className="mt-3 inline-block text-sm font-semibold text-forest-700 underline">{scenario.source.label} ↗</a></div>}</div>}
        {decision && <div><p className="eyebrow">اختيارك في القصة</p>{stage===4 && picks[0]!==null && <div className="mt-3 rounded-xl border-r-4 border-gold-400 bg-cream-50 p-4 text-sm leading-7"><strong>بناءً على اختيارك السابق: </strong>{scenario.decisions[0].options[picks[0]].consequence}</div>}<h3 className="mt-2 text-2xl font-bold text-forest-900">{decision.prompt}</h3><div className="mt-5 grid gap-3" role="radiogroup" aria-label={decision.prompt}>{decision.options.map((o,i)=><button key={o.label} role="radio" aria-checked={selection===i} onClick={()=>choose(i)} className={`rounded-xl border p-5 text-right leading-7 ${selection===i?'border-forest-600 bg-forest-50 ring-2 ring-forest-100':'border-cream-300 hover:bg-cream-50'}`}>{o.label}</button>)}</div>{selection!==null && <div className="mt-5 rounded-xl bg-cream-100 p-5"><p className="font-bold text-forest-900">ماذا يعني هذا الاختيار؟</p><p className="mt-2 leading-8">{decision.options[selection].consequence}</p><p className="mt-2 text-xs leading-6 text-ink-500">شرح تعليمي محتمل وليس قراراً قضائياً أو ضماناً لنتيجة.</p></div>}</div>}
        {stage===5 && <div><p className="eyebrow">نهاية الملف</p><h3 className="mt-2 text-2xl font-bold text-forest-900">خلاصة ما تعلمته</h3><div className="mt-5 rounded-2xl bg-forest-900 p-6 text-cream-50"><p className="font-semibold leading-8">{scenario.issue}</p><p className="mt-3 text-sm leading-7 text-cream-200">{scenario.courtExplanation}</p><ol className="mt-5 space-y-3">{scenario.decisions.map((_,i)=>{const d=decisionFor(scenario,i,picks[0]);return <li key={i} className="rounded-xl bg-white/10 p-4"><p className="text-xs text-gold-300">{d.prompt}</p><p className="mt-1 font-bold">{d.options[picks[i] ?? 0].label}</p><p className="mt-2 text-sm leading-7 text-cream-200">{d.options[picks[i] ?? 0].consequence}</p></li>})}</ol><p className="mt-5 text-sm leading-7 text-cream-200">{scenario.appeal}</p></div><a className="mt-4 inline-block text-sm font-semibold text-forest-700 underline" href={scenario.source.url} target="_blank" rel="noreferrer">المصدر الرسمي: {scenario.source.label} ↗</a><EvidenceSearch query={scenario.query}/><button className="btn-ghost mt-5" onClick={()=>setProgress(initial())}>ابدأ القصة من جديد</button></div>}
      </div>
      {stage<5 && <div className="mt-8 flex gap-3 border-t border-cream-200 pt-5">{stage>0 && <button className="btn-ghost" onClick={back}>السابق</button>}<button className="btn-primary flex-1 sm:flex-none" onClick={advance} disabled={(stage===2&&!court)||(stage>=3&&selection===null)}>{stage===4?'عرض الخلاصة':'المرحلة التالية'}</button></div>}
    </div>
  </section>;
}

export function JudicialSimulator() {
  const [selected,setSelected]=useState<CaseId|null>(null);
  const [scenario,setScenario]=useState<CaseFile|null>(null);
  const [pilot,setPilot]=useState(false);
  const [status,setStatus]=useState<'idle'|'loading'|'ready'|'error'>('idle');
  const [legacyLabor,setLegacyLabor]=useState(false);
  const request=useRef(0);
  useEffect(()=>()=>{request.current++;},[]);
  async function openCase(id:CaseId) {
    const current=++request.current;setSelected(id);setScenario(null);setStatus('loading');
    try {const data=await loadCase(id);if(request.current===current){setScenario(data);setStatus('ready');}}
    catch {if(request.current===current)setStatus('error');}
  }
  function closeCase(){request.current++;setSelected(null);setScenario(null);setStatus('idle');setLegacyLabor(false);setPilot(false);}
  return <main dir="rtl" className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14"><header className="overflow-hidden rounded-3xl bg-forest-900 p-7 text-cream-50 sm:p-12"><p className="text-xs font-bold tracking-wide text-gold-300">محاكاة قضائية تعليمية</p><h1 className="mt-3 font-display text-4xl font-bold leading-tight sm:text-5xl">ادخل القصة.<br/>وافهم طريق العدالة.</h1><p className="mt-5 max-w-2xl leading-8 text-cream-200">افحص الأدلة الافتراضية، اختر مساراً، واكتشف ما تحتاج معرفته قبل الاستنتاج. كل قصة للتعلّم وليست حكماً أو مشورة قانونية.</p></header>
    {!selected && !pilot && <section className="mt-10" aria-labelledby="catalog-title"><div><p className="eyebrow">اختر ملفاً</p><h2 id="catalog-title" className="mt-2 text-2xl font-bold text-forest-900">اختر قصة لتبدأ</h2><p className="mt-2 text-sm leading-7 text-ink-500">يمكنك العودة إلى كل قصة من حيث توقفت على هذا الجهاز.</p></div><div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{CATALOG.map(c=><button key={c.id} onClick={()=>void openCase(c.id)} className="group rounded-2xl border border-cream-300 bg-white p-5 text-right transition hover:-translate-y-0.5 hover:border-gold-400 hover:shadow-md motion-reduce:transform-none"><span className="grid h-10 w-10 place-items-center rounded-xl bg-forest-900 text-xl text-gold-300">{c.icon}</span><p className="mt-4 text-xs font-bold text-forest-700">{c.label}</p><h3 className="mt-1 text-lg font-bold text-forest-900">{c.title}</h3><p className="mt-3 text-sm text-ink-500">افتح الملف ←</p></button>)}<button onClick={()=>setPilot(true)} className="rounded-2xl border border-cream-300 bg-white p-5 text-right transition hover:border-gold-400 hover:shadow-md motion-reduce:transition-none"><span className="grid h-10 w-10 place-items-center rounded-xl bg-forest-900 text-xl text-gold-300">◇</span><p className="mt-4 text-xs font-bold text-forest-700">قصة تجريبية / تحتاج مراجعة قانونية</p><h3 className="mt-1 text-lg font-bold text-forest-900">الطلبية التي لم تكتمل</h3><p className="mt-3 text-sm text-ink-500">افتح الملف ←</p></button></div></section>}
    {status==='loading'&&<p role="status" className="mt-8 rounded-xl bg-white p-6">جارٍ فتح ملف القضية…</p>}
    {status==='error'&&<div role="alert" className="mt-8 rounded-xl bg-white p-6">تعذر فتح الملف. <button className="text-forest-700 underline" onClick={()=>selected&&void openCase(selected)}>حاول مجدداً</button> <button className="mr-3 underline" onClick={closeCase}>كل الملفات</button></div>}
    {status==='ready'&&scenario&&(scenario.id==='labor'?<div><button className="btn-ghost mt-5 text-sm" onClick={()=>setLegacyLabor(v=>!v)}>{legacyLabor?'فتح القصة الجديدة':'فتح المحاكاة السابقة واستكمال التقدم'}</button>{legacyLabor?<Story key="labor-legacy" scenario={scenario} onClose={closeCase}/>:<StoryErrorBoundary onClose={closeCase}><Suspense fallback={<p role="status" className="mt-8 rounded-xl bg-white p-6">جارٍ تحميل القصة…</p>}><EmploymentStory onClose={closeCase}/></Suspense></StoryErrorBoundary>}</div>:<Story key={scenario.id} scenario={scenario} onClose={closeCase}/>)}
    {pilot && <StoryErrorBoundary onClose={closeCase}><Suspense fallback={<p role="status" className="mt-8 rounded-xl bg-white p-6">جارٍ تحميل القصة…</p>}><PilotStory onClose={closeCase}/></Suspense></StoryErrorBoundary>}
    <CourtGuide />
  </main>;
}

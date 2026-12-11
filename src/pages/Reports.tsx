import { useState } from 'react';
import { answerQuestion, type Answer } from '../lib/match';
import { buildReportHtml, downloadReportPdf, printReport } from '../lib/pdf';
import { loadHistory } from '../lib/storage';
import { Icon } from '../components/Icon';
import { EmptyState, ErrorState, Page, PageHead, Skeleton, useToast } from '../components/ui';

export function ReportsPage() {
  const toast = useToast();
  const history = loadHistory();
  const [q, setQ] = useState(history[0]?.question ?? '');
  const [rep, setRep] = useState<Answer | null>(null);
  const [state, setState] = useState<'idle' | 'loading' | 'pdf'>('idle');
  const [err, setErr] = useState<unknown>(null);

  const build = async (text = q) => {
    if (text.trim().length < 4) return;
    setState('loading'); setErr(null);
    try { setRep(await answerQuestion(text)); } catch (e) { setErr(e); } finally { setState('idle'); }
  };
  const pdf = async () => {
    if (!rep) return;
    setState('pdf');
    try { await downloadReportPdf(rep, null); toast('تم تنزيل التقرير'); } catch { toast('تعذّر إنشاء PDF، جرّب الطباعة'); } finally { setState('idle'); }
  };

  return (
    <Page>
      <PageHead eyebrow="التقارير" title="تقرير عربي منظّم بمصادره." icon="doc">
        أنشئ تقريراً من أي سؤال يتضمن المواد المسترجعة ومصادرها الرسمية وحالة التحقق، ثم عاينه ونزّله بصيغة PDF أو اطبعه.
      </PageHead>
      <form className="mt-8 card p-4 flex flex-col sm:flex-row gap-3" onSubmit={(e) => { e.preventDefault(); build(); }}>
        <label htmlFor="rq" className="sr-only">موضوع التقرير</label>
        <input id="rq" className="input flex-1" value={q} onChange={(e) => setQ(e.target.value)} placeholder="اكتب السؤال أو الموضوع" list="rh" />
        <datalist id="rh">{history.map((h) => <option key={h.id} value={h.question} />)}</datalist>
        <button className="btn-primary" disabled={state !== 'idle' || q.trim().length < 4}><Icon name="sparkle" className="w-4 h-4" /> إنشاء المعاينة</button>
      </form>
      <div className="mt-6">
        {state === 'loading' && <div className="card p-6"><Skeleton lines={6} /></div>}
        {!!err && <ErrorState error={err} onRetry={() => build()} />}
        {!rep && state === 'idle' && !err && <EmptyState icon="doc" title="لا توجد معاينة بعد">اكتب سؤالاً أو اختر من أسئلتك السابقة.</EmptyState>}
        {rep && state !== 'loading' && (
          <>
            <div className="flex flex-wrap gap-2 mb-4 no-print">
              <button className="btn-primary" onClick={pdf} disabled={state === 'pdf' || !rep.hits.length}><Icon name="download" className="w-4 h-4" /> {state === 'pdf' ? 'جارٍ الإنشاء…' : 'تنزيل PDF'}</button>
              <button className="btn-ghost" onClick={() => { if (!printReport(rep, null)) toast('سمح بالنوافذ المنبثقة للطباعة'); }}>طباعة</button>
            </div>
            {rep.hits.length ? (
              <div className="card p-2 sm:p-6 overflow-auto bg-cream-100">
                {/* buildReportHtml escapes every value it inserts */}
                <div className="mx-auto bg-white shadow-card max-w-[820px]" dangerouslySetInnerHTML={{ __html: buildReportHtml(rep, null) }} />
              </div>
            ) : <EmptyState icon="alert" title="لا توجد أدلة كافية لإنشاء تقرير">جرّب صياغة أدق للسؤال.</EmptyState>}
          </>
        )}
      </div>
    </Page>
  );
}

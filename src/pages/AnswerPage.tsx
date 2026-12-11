import { useCallback, useEffect, useState } from 'react';
import { TOPICS, type TopicId } from '../data/topics';
import { SAMPLE_QUESTIONS } from '../data/samples';
import { answerQuestion, evidenceCaveats, type Answer } from '../lib/match';
import { isVerifiedHit } from '../lib/api';
import { pushHistory } from '../lib/storage';
import { askHref } from '../lib/route';
import { downloadReportPdf, printReport } from '../lib/pdf';
import { Icon } from '../components/Icon';
import { Disclaimer } from '../components/Layout';
import { SourceCard, legCitation } from '../components/SourceCard';
import { AudioPlayer } from '../components/AudioPlayer';
import { Simulation, type SimulationSummary } from '../components/Simulation';

type PdfState = 'idle' | 'working' | 'done' | 'error';

const excerpt = (t: string, n = 320) => (t.length > n ? t.slice(0, n).replace(/\s+\S*$/, '') + ' …' : t);

export function AnswerPage({ q, topic }: { q: string; topic?: string }) {
  const forced = topic && topic in TOPICS ? (topic as TopicId) : undefined;
  const [answer, setAnswer] = useState<Answer | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [attempt, setAttempt] = useState(0);
  const [copied, setCopied] = useState(false);
  const [pdf, setPdf] = useState<PdfState>('idle');
  const [popupBlocked, setPopupBlocked] = useState(false);
  const [sim, setSim] = useState<SimulationSummary | null>(null);
  const [explanation, setExplanation] = useState<string | null>(null);
  const [aiState, setAiState] = useState<'idle' | 'loading' | 'error'>('idle');
  const onSummary = useCallback((s: SimulationSummary) => setSim(s), []);

  useEffect(() => {
    let live = true;
    setAnswer(null);
    setError(null);
    answerQuestion(q, forced)
      .then((a) => { if (!live) return; setAnswer(a); pushHistory(a); })
      .catch((e) => { if (live) { console.error('[LawSimply] search failed', e); setError('تعذّر الاتصال بقاعدة التشريعات.'); } });
    return () => { live = false; };
  }, [q, forced, attempt]);

  if (error) {
    return (
      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-12">
        <div className="card p-6 sm:p-8" role="alert">
          <h1 className="font-bold text-xl text-forest-900 flex items-center gap-2"><Icon name="alert" className="w-5 h-5 text-[#8a3f2a]" /> {error}</h1>
          <p className="mt-2 text-ink-700 leading-8">خادم البيانات غير متاح الآن، لذلك لا نعرض أي إجابة: لا نُظهر نصوصاً قانونية من غير قاعدة البيانات. شغّل الخادم بالأمر <code dir="ltr" className="bg-cream-100 px-1.5 rounded text-sm">python -m pipeline.api</code> ثم أعد المحاولة.</p>
          <div className="mt-5 flex gap-2">
            <button className="btn-primary" onClick={() => setAttempt((n) => n + 1)}><Icon name="refresh" className="w-4 h-4" /> إعادة المحاولة</button>
            <a href="#/" className="btn-ghost">الرئيسية</a>
          </div>
        </div>
      </div>
    );
  }

  if (!answer) {
    return (
      <div className="max-w-6xl mx-auto px-4 sm:px-6 py-12" aria-busy="true">
        <div className="flex items-center gap-3 text-forest-800">
          <span className="w-5 h-5 rounded-full border-2 border-gold-400 border-t-transparent animate-spin" />
          <span className="font-semibold">نبحث في نصوص التشريعات…</span>
        </div>
        <div className="mt-6 grid gap-4">{[1, 2, 3].map((i) => <div key={i} className="h-28 rounded-2xl bg-cream-200/60 animate-pulse" />)}</div>
      </div>
    );
  }

  const hits = answer.hits;
  const explain = async () => {
    setAiState('loading');
    try {
      const response = await fetch('/api/explain', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ q }) });
      if (!response.ok) throw new Error('unavailable');
      const result = await response.json();
      if (!result.explanation) throw new Error('no evidence');
      setExplanation(result.explanation);
      setAiState('idle');
    } catch { setAiState('error'); }
  };
  const top = hits.slice(0, 2);
  const caveats = evidenceCaveats(hits);
  const anyVerified = hits.some(isVerifiedHit);
  const ttsText = [
    `سؤالك: ${answer.question}.`,
    ...top.map((h) => `وجدنا في ${legCitation(h)}، ${h.article.label}، النص التالي: ${excerpt(h.article.text, 600)}`),
    anyVerified ? '' : 'تنبيه: هذه النصوص مستخرجة آلياً ولم يتحقق منها إنسان بعد.',
    'هذه معلومات تعليمية وليست استشارة قانونية.',
  ].filter(Boolean).join('\n');

  const copy = async () => {
    const text = [
      `سؤالي: ${answer.question}`, '',
      ...hits.map((h) => `${legCitation(h)} — ${h.article.label} (صفحة ${h.article.pageFrom}) [${isVerifiedHit(h) ? 'موثّق' : h.article.method === 'ocr' ? 'OCR · يحتاج التحقق' : 'غير متحقق منه'}]\n${excerpt(h.article.text, 700)}\nالمصدر: ${h.document.url}`),
      '', 'تنبيه: نصوص مستخرجة آلياً من وثائق رسمية لأغراض تعليمية، وليست استشارة قانونية. — قانونك ببساطة | LAW SIMPLY',
    ].join('\n\n');
    try { await navigator.clipboard.writeText(text); } catch {
      const ta = document.createElement('textarea'); ta.value = text; document.body.appendChild(ta); ta.select(); document.execCommand('copy'); ta.remove();
    }
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const download = async () => {
    setPdf('working');
    try { await downloadReportPdf(answer, sim); setPdf('done'); setTimeout(() => setPdf('idle'), 3000); } catch (e) { console.error('[LawSimply] PDF failed', e); setPdf('error'); }
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 sm:py-12">
      <div className="flex flex-wrap items-center justify-between gap-3 no-print">
        <a href="#/" className="inline-flex items-center gap-1.5 text-sm font-semibold text-forest-800 hover:text-forest-600"><Icon name="back" className="w-4 h-4" /> سؤال جديد</a>
        <span className="chip bg-cream-200 text-ink-700">
          <Icon name="sparkle" className="w-3.5 h-3.5" /> نموذج تعليمي أولي · بحث في وثائق رسمية
        </span>
      </div>

      <header className="mt-6 animate-rise">
        <p className="eyebrow">ما تسأل عنه</p>
        <h1 className="font-serif text-3xl sm:text-5xl leading-[1.35] text-forest-900 mt-2">«{answer.question}»</h1>
        {answer.topic && <p className="mt-3 text-ink-500 text-[15px]">الموضوع العام: {TOPICS[answer.topic].label}</p>}
      </header>

      {hits.length === 0 ? (
        <section className="mt-8 card p-6 sm:p-8 animate-rise" data-no-source>
          <div className="flex gap-4">
            <span className="grid place-items-center w-12 h-12 rounded-xl bg-gold-300/25 text-gold-600 shrink-0"><Icon name="info" className="w-6 h-6" /></span>
            <div>
              <h2 className="font-bold text-xl text-forest-900">لا يوجد دليل كافٍ في قاعدة التشريعات الحالية</h2>
              <p className="mt-2 text-ink-700 leading-8">
                لم نجد مادة تتضمن ما يكفي من كلمات سؤالك. بدلاً من تخمين مادة أو اختراع استشهاد، نقول ذلك بوضوح. قد يكون التشريع المتعلق بسؤالك غير موجود بعد في الوثائق التي جمعناها.
              </p>
              <ul className="mt-3 text-sm text-ink-500 list-disc pr-5 leading-7">
                <li>جرّب كلمات أقرب للغة القانون (مثلاً «إنهاء عقد العمل» بدل «فنشوني»)، أو اذكر رقم المادة واسم القانون.</li>
                <li>استعرض <a className="text-forest-800 underline" href="#/sources">التشريعات المتوفرة</a> أو <a className="text-forest-800 underline" href="#/data">حالة البيانات</a>.</li>
              </ul>
              <div className="mt-5 flex flex-wrap gap-2">
                {SAMPLE_QUESTIONS.slice(0, 3).map((s) => <a key={s.q} href={askHref(s.q, s.topic)} className="rounded-full border border-cream-200 bg-cream-50 px-3 py-1.5 text-sm hover:border-gold-400">{s.q}</a>)}
              </div>
            </div>
          </div>
          <div className="mt-6"><Disclaimer compact /></div>
        </section>
      ) : (
        <>
          <section className="mt-8 card p-6" aria-labelledby="ai-explanation">
            <h2 id="ai-explanation" className="font-bold text-xl text-forest-900">شرح بمساعدة الذكاء الاصطناعي</h2>
            <p className="mt-2 text-sm text-ink-700 leading-7">عند طلب الشرح، يُرسل سؤالك والنصوص المسترجعة إلى Groq وقد تُرسل إلى Google Gemini عند تعذّر الأول. قد تستخدم Google بيانات المستوى المجاني لتحسين منتجاتها؛ تجنّب إدخال المعلومات الشخصية أو السرية.</p>
            {!explanation && <button className="btn-primary mt-4" onClick={explain} disabled={aiState === 'loading'}>{aiState === 'loading' ? 'جارٍ إعداد الشرح…' : 'طلب شرح بالذكاء الاصطناعي'}</button>}
            {aiState === 'error' && <p role="alert" className="mt-3 text-sm text-[#8a3f2a]">تعذّر إعداد الشرح حالياً. يمكنك إعادة المحاولة أو مراجعة النصوص أدناه.</p>}
            {explanation && <p className="mt-4 whitespace-pre-wrap leading-8 text-ink-900">{explanation}</p>}
            {explanation && <p className="mt-3 text-sm text-ink-500">شرح مولّد آلياً وقد يخطئ. راجع النصوص ومصادرها أدناه وحالة التحقق والسريان.</p>}
          </section>
          <div className="mt-8 grid lg:grid-cols-[1.4fr_1fr] gap-6 items-start">
            <section className="card p-6 sm:p-8 animate-rise" aria-labelledby="exp">
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="eyebrow">ما وجدناه</p>
                  <h2 id="exp" className="font-bold text-xl text-forest-900 mt-1">أقرب النصوص التشريعية لسؤالك</h2>
                </div>
                <span className="chip bg-cream-100 text-ink-500 border border-cream-200 shrink-0">مقتطفات حرفية — بلا تفسير مولَّد</span>
              </div>
              <p className="mt-3 text-[13px] text-gold-600 leading-6">
                {anyVerified ? 'بعض النصوص راجعها إنسان مقابل الأصل.' : 'هذه النصوص مستخرجة آلياً ولم يراجعها إنسان بعد.'} للتوعية فقط، وليس استشارة قانونية.
              </p>
              <div className="mt-4 grid gap-5">
                {top.map((h) => (
                  <div key={h.id}>
                    <h3 className="text-sm font-bold text-gold-600 mb-1">{legCitation(h)} — {h.article.label}</h3>
                    <p className="font-serif text-[18px] leading-[2.05] text-ink-900 whitespace-pre-line">{excerpt(h.article.text)}</p>
                    <a href={`#ev-${h.id}`} className="text-xs font-semibold text-forest-800 underline decoration-gold-400 underline-offset-4">النص الكامل ومصدره</a>
                  </div>
                ))}
              </div>
              <div className="mt-6"><AudioPlayer text={ttsText} /></div>
              <div className="mt-4 flex flex-wrap gap-2 no-print">
                <button className="btn-ghost" onClick={copy} aria-live="polite"><Icon name={copied ? 'check' : 'copy'} className="w-4 h-4" /> {copied ? 'تم النسخ' : 'نسخ الإجابة'}</button>
                <button className="btn-gold" onClick={download} disabled={pdf === 'working'}>
                  {pdf === 'working' ? <span className="w-4 h-4 rounded-full border-2 border-forest-900 border-t-transparent animate-spin" /> : <Icon name={pdf === 'done' ? 'check' : 'download'} className="w-4 h-4" />}
                  {pdf === 'working' ? 'جارِ إنشاء التقرير…' : pdf === 'done' ? 'تم تنزيل التقرير' : 'تنزيل تقرير PDF'}
                </button>
                {answer.topic && <a href="#simulation" className="btn-ghost"><Icon name="sparkle" className="w-4 h-4" /> جرّب المحاكاة</a>}
              </div>
              {pdf === 'error' && (
                <p role="alert" className="mt-3 text-sm text-[#8a3f2a] leading-7">
                  تعذّر إنشاء ملف PDF في هذا المتصفح.{' '}
                  <button className="underline font-semibold" onClick={() => { if (!printReport(answer, sim)) setPopupBlocked(true); }}>افتح نسخة الطباعة واحفظها كـ PDF</button>
                  {popupBlocked && <span className="block">المتصفح منع النافذة المنبثقة — اسمح بها ثم حاول مجدداً.</span>}
                </p>
              )}
            </section>

            <aside className="card p-6 animate-rise" style={{ animationDelay: '.06s' }}>
              <p className="eyebrow">انتبه</p>
              <h2 className="font-bold text-lg text-forest-900 mt-1">أمور قد تغيّر الفهم</h2>
              <ul className="mt-4 grid gap-3">
                {caveats.map((c) => (
                  <li key={c} className="flex gap-3 text-[15px] leading-7 text-ink-700"><span className="mt-2 w-2 h-2 rounded-full bg-gold-400 shrink-0" />{c}</li>
                ))}
              </ul>
              <div className="mt-5"><Disclaimer compact /></div>
            </aside>
          </div>

          <section className="mt-10" aria-labelledby="src">
            <div className="flex flex-wrap items-end justify-between gap-2 mb-4">
              <div>
                <p className="eyebrow">الأدلة</p>
                <h2 id="src" className="font-serif text-3xl text-forest-900 mt-1">النصوص المسترجعة ومصادرها</h2>
              </div>
              <a href="#/about" className="text-sm text-forest-800 underline decoration-gold-400 underline-offset-4">كيف نجمع النصوص ونتحقق منها؟</a>
            </div>
            <div className="grid gap-5">{hits.map((h, i) => <div key={h.id} id={`ev-${h.id}`}><SourceCard hit={h} index={i} /></div>)}</div>
          </section>

          {answer.topic && (
            <div className="mt-10"><Simulation topic={answer.topic} evidence={hits} onSummary={onSummary} /></div>
          )}

          <div className="mt-10 card p-6 flex flex-wrap items-center justify-between gap-4 no-print">
            <div>
              <h2 className="font-bold text-forest-900 text-lg">احفظ ما وجدته</h2>
              <p className="text-sm text-ink-500 mt-1">التقرير يشمل سؤالك والنصوص المسترجعة ومصادرها وحالة التحقق وخلاصة المحاكاة والتنبيه.</p>
            </div>
            <div className="flex gap-2">
              <button className="btn-gold" onClick={download} disabled={pdf === 'working'}><Icon name="download" className="w-4 h-4" /> {pdf === 'working' ? 'جارِ الإنشاء…' : 'تنزيل PDF'}</button>
              <a href="#/" className="btn-ghost"><Icon name="home" className="w-4 h-4" /> الرئيسية</a>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

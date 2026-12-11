import { useEffect, useRef, useState } from 'react';
import { answerQuestion, evidenceCaveats, type Answer } from '../lib/match';
import { api, ApiError, type Health } from '../lib/api';
import { pushHistory, loadHistory } from '../lib/storage';
import { downloadReportPdf } from '../lib/pdf';
import { useSpeechInput } from '../lib/speech';
import { SAMPLE_QUESTIONS } from '../data/samples';
import { SourceCard, legCitation } from '../components/SourceCard';
import { AudioPlayer } from '../components/AudioPlayer';
import { Icon } from '../components/Icon';
import { Badge, ErrorState, Skeleton, useToast } from '../components/ui';

type Explain = { state: 'ok'; text: string } | { state: 'unavailable'; detail: string } | { state: 'error' };
type Turn = { id: string; q: string; answer?: Answer; error?: unknown; explain?: Explain };

function Section({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-cream-200 pt-5 mt-5 first:border-0 first:pt-0 first:mt-0">
      <h3 className="flex items-center gap-2.5 font-semibold text-forest-900">
        <span className="grid place-items-center w-6 h-6 rounded-full bg-forest-800 text-gold-300 text-xs tabular-nums">{n}</span>{title}
      </h3>
      <div className="mt-3 text-[15px] leading-8 text-ink-700">{children}</div>
    </section>
  );
}

function Unavailable({ ex }: { ex?: Explain }) {
  if (!ex) return <Skeleton lines={2} />;
  if (ex.state === 'ok') return <p className="whitespace-pre-line">{ex.text}</p>;
  return (
    <p className="rounded-xl bg-cream-100 border border-cream-200 p-3 text-sm">
      <Icon name="info" className="w-4 h-4 inline text-gold-600 me-1" />
      {ex.state === 'unavailable'
        ? 'الشرح المولَّد غير مفعّل: لا يوجد نموذج لغوي مهيأ على الخادم، لذلك لا نكتب شرحاً من عندنا. اقرأ النصوص الرسمية أدناه.'
        : 'تعذّر طلب الشرح من الخادم.'}
    </p>
  );
}

function AnswerView({ t, onAsk }: { t: Turn; onAsk: (q: string) => void }) {
  const toast = useToast();
  const [pdf, setPdf] = useState(false);
  const a = t.answer!;
  const hits = a.hits;
  const summary = hits.length
    ? `وجدنا ${hits.length.toLocaleString('ar-JO')} ${hits.length > 2 ? 'مواد' : 'مادة'} قد تتصل بسؤالك، أبرزها ${hits[0].article.label} من ${legCitation(hits[0])}. هذه نصوص مسترجَعة بالكلمات المفتاحية، وليست حكماً في حالتك.`
    : 'لم نجد في قاعدة البيانات نصاً يكفي للإجابة عن هذا السؤال بثقة. جرّب صياغة أخرى أو كلمات أدق.';
  const plain = [summary, ...hits.map((h) => `${h.article.label} من ${legCitation(h)}: ${h.article.text.slice(0, 600)}`)].join('\n\n');
  const followUps = [
    ...hits.slice(0, 2).map((h) => `ما المواد الأخرى في ${h.legislation.title}؟`),
    ...(a.terms.length ? [`${a.terms.slice(0, 3).join(' ')} الحقوق والإجراءات`] : []),
  ].slice(0, 3);

  const copy = async () => {
    try { await navigator.clipboard.writeText(plain); toast('نُسخت الإجابة'); } catch { toast('تعذّر النسخ'); }
  };
  const download = async () => {
    setPdf(true);
    try { await downloadReportPdf(a, null); toast('تم تنزيل ملف PDF'); } catch { toast('تعذّر إنشاء PDF'); } finally { setPdf(false); }
  };

  return (
    <div className="card p-5 sm:p-7 animate-rise">
      <Section n={1} title="ملخص الإجابة"><p>{summary}</p></Section>
      <Section n={2} title="الوقائع كما وردت في سؤالك"><blockquote className="border-s-4 border-gold-300 ps-4 text-ink-900">{a.question}</blockquote></Section>
      {hits.length > 0 && <>
        <Section n={3} title="النصوص القانونية">
          <div className="grid gap-4">{hits.map((h, i) => <SourceCard key={h.id} hit={h} index={i} />)}</div>
        </Section>
        <Section n={4} title="الشرح المبسّط"><Unavailable ex={t.explain} /></Section>
        <Section n={5} title="تطبيق النص على الحالة"><Unavailable ex={t.explain} /></Section>
      </>}
      <Section n={hits.length ? 6 : 3} title="حدود الإجابة">
        <ul className="list-disc ps-5 space-y-1 text-sm">{evidenceCaveats(hits).map((c) => <li key={c}>{c}</li>)}</ul>
      </Section>
      {hits.length > 0 && <Section n={7} title="المصادر">
        <ol className="list-decimal ps-5 space-y-1 text-sm">
          {hits.map((h) => <li key={h.id}>{legCitation(h)} — {h.article.label} · {h.document.sourceName}
            {' '}<a className="text-forest-700 underline" href={h.document.url} target="_blank" rel="noreferrer">الرابط الرسمي</a></li>)}
        </ol>
      </Section>}

      <div className="mt-6 pt-5 border-t border-cream-200 flex flex-wrap gap-2 no-print">
        <button className="btn-ghost" onClick={copy}><Icon name="copy" className="w-4 h-4" /> نسخ</button>
        <button className="btn-ghost" onClick={download} disabled={pdf || !hits.length}><Icon name="download" className="w-4 h-4" /> {pdf ? 'جارٍ الإنشاء…' : 'تنزيل PDF'}</button>
      </div>
      {hits.length > 0 && <div className="mt-4"><AudioPlayer text={plain} /></div>}
      {followUps.length > 0 && (
        <div className="mt-5">
          <p className="text-xs font-semibold text-ink-500">أسئلة متابعة مقترحة</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {followUps.map((f) => <button key={f} className="chip bg-cream-100 text-forest-800 hover:bg-cream-200 ring-1 ring-cream-300" onClick={() => onAsk(f)}>{f}</button>)}
          </div>
        </div>
      )}
    </div>
  );
}

export function AssistantPage({ initial }: { initial?: string }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [q, setQ] = useState('');
  const [busy, setBusy] = useState(false);
  const [health, setHealth] = useState<Health | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const speech = useSpeechInput((t) => setQ(t));
  const history = loadHistory().slice(0, 6);

  useEffect(() => { api.health().then(setHealth).catch(() => setHealth(null)); }, []);
  useEffect(() => { if (initial) ask(initial); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [initial]);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [turns.length]);

  const patch = (id: string, p: Partial<Turn>) => setTurns((ts) => ts.map((t) => (t.id === id ? { ...t, ...p } : t)));

  async function ask(text: string) {
    const question = text.trim();
    if (question.length < 4 || busy) return;
    const id = Date.now().toString(36);
    setTurns((ts) => [...ts, { id, q: question }]);
    setQ(''); setBusy(true);
    try {
      const answer = await answerQuestion(question);
      patch(id, { answer });
      pushHistory(answer);
      if (answer.hits.length) {
        api.explain(question, answer.hits.map((h) => h.id))
          .then((r) => patch(id, { explain: { state: 'ok', text: r.text } }))
          .catch((e) => patch(id, { explain: e instanceof ApiError && e.status === 501 ? { state: 'unavailable', detail: String((e.body as { detail?: string })?.detail ?? '') } : { state: 'error' } }));
      }
    } catch (error) { patch(id, { error }); } finally { setBusy(false); }
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 grid lg:grid-cols-[260px_1fr] gap-8">
      <aside className="hidden lg:block no-print">
        <div className="sticky top-24 space-y-5">
          <div className="card p-4 text-sm">
            <p className="font-semibold text-forest-900">حالة المساعد</p>
            <ul className="mt-2 space-y-1.5 text-ink-500">
              <li className="flex justify-between">الخادم {health ? <Badge tone="green">متصل</Badge> : <Badge tone="red">غير متصل</Badge>}</li>
              <li className="flex justify-between">البحث <span dir="ltr" className="text-xs">{health?.searchMode ?? '—'}</span></li>
              <li className="flex justify-between">الشرح بالذكاء الاصطناعي {health?.ai ? <Badge tone="green">مفعّل</Badge> : <Badge>غير مهيأ</Badge>}</li>
            </ul>
          </div>
          {history.length > 0 && (
            <div>
              <p className="text-xs font-semibold text-ink-500 mb-2">محادثات سابقة</p>
              <ul className="space-y-1">{history.map((h) => <li key={h.id}><button className="w-full text-start text-sm rounded-lg px-3 py-2 hover:bg-cream-100 line-clamp-2" onClick={() => ask(h.question)}>{h.question}</button></li>)}</ul>
            </div>
          )}
        </div>
      </aside>

      <div className="min-w-0">
        <header className="mb-6">
          <p className="eyebrow">المساعد القانوني</p>
          <h1 className="font-serif text-3xl sm:text-4xl text-forest-900 mt-1">اسأل، ونعرض لك النص والمصدر.</h1>
        </header>

        <div className="space-y-6" aria-live="polite">
          {turns.length === 0 && (
            <div className="grid sm:grid-cols-2 gap-3">
              {SAMPLE_QUESTIONS.slice(0, 4).map((s) => (
                <button key={s.q} className="card card-hover p-4 text-start text-[15px] leading-7" onClick={() => ask(s.q)}>
                  <Icon name="sparkle" className="w-4 h-4 text-gold-500 mb-1" />{s.q}
                </button>
              ))}
            </div>
          )}
          {turns.map((t) => (
            <div key={t.id} className="space-y-3">
              <div className="flex justify-start"><p className="max-w-[85%] rounded-2xl rounded-ss-sm bg-forest-800 text-cream-50 px-4 py-3 leading-8">{t.q}</p></div>
              {t.answer ? <AnswerView t={t} onAsk={ask} />
                : t.error ? <ErrorState error={t.error} onRetry={() => { setTurns((ts) => ts.filter((x) => x.id !== t.id)); ask(t.q); }} />
                : <div className="card p-6"><Skeleton lines={4} /></div>}
            </div>
          ))}
          <div ref={endRef} />
        </div>

        <form className="sticky bottom-4 mt-8 card p-2 flex items-end gap-2 no-print" onSubmit={(e) => { e.preventDefault(); ask(q); }}>
          <label htmlFor="aq" className="sr-only">سؤالك</label>
          <textarea id="aq" rows={1} value={q} maxLength={500} onChange={(e) => setQ(e.target.value)}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); ask(q); } }}
            placeholder="اكتب سؤالك… مثلاً: هل يحق للمؤجر رفع الأجرة؟" className="flex-1 resize-none bg-transparent px-3 py-2.5 text-[16px] focus:outline-none" />
          {speech.supported && (
            <button type="button" className={`btn ${speech.listening ? 'bg-[#8a3f2a] text-white' : 'btn-ghost'} !p-2.5`} aria-pressed={speech.listening}
              aria-label={speech.listening ? 'إيقاف الإدخال الصوتي' : 'إدخال صوتي'} onClick={() => (speech.listening ? speech.stop() : speech.start())}>
              <Icon name="mic" className="w-4 h-4" />
            </button>
          )}
          <button className="btn-primary !p-2.5" disabled={busy || q.trim().length < 4} aria-label="إرسال"><Icon name="send" className="w-4 h-4 -scale-x-100" /></button>
        </form>
      </div>
    </div>
  );
}

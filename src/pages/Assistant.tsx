import { useEffect, useRef, useState } from 'react';
import { evidenceCaveats, type Answer } from '../lib/match';
import { apiErrorCode, originalUrl, v1, type AssistantAnswer, type Claim, type ClaimKind, type Readiness } from '../lib/api';
import { detectTopic } from '../data/topics';
import { pushHistory, loadHistory } from '../lib/storage';
import { downloadReportPdf } from '../lib/pdf';
import { useSpeechInput } from '../lib/speech';
import { SAMPLE_QUESTIONS } from '../data/samples';
import { SourceCard, legCitation } from '../components/SourceCard';
import { AudioPlayer } from '../components/AudioPlayer';
import { Icon } from '../components/Icon';
import { Badge, ErrorState, Skeleton, useToast } from '../components/ui';
import { DomainsLine, FindingsView, IssuesView, MissingFacts, ProvisionsView, SUPPORT_LABEL } from '../components/Investigation';

type Mode = { kind: 'ai'; ai: AssistantAnswer; writing?: boolean } | { kind: 'retrieval'; why: string; consentRequired?: boolean };
type Turn = { id: string; q: string; answer?: Answer; mode?: Mode; error?: unknown };

function Section({ n, title, tone = 'plain', children }: { n: number; title: string; tone?: 'plain' | 'ai' | 'law' | 'warn'; children: React.ReactNode }) {
  const box = { plain: '', ai: 'rounded-2xl bg-forest-50 ring-1 ring-forest-200 p-4 sm:p-5', law: '', warn: 'rounded-2xl bg-gold-300/15 ring-1 ring-gold-300 p-4 sm:p-5' }[tone];
  return (
    <section className="border-t border-cream-200 pt-5 mt-5 first:border-0 first:pt-0 first:mt-0">
      <h3 className="flex items-center gap-2.5 font-semibold text-forest-900">
        <span className="grid place-items-center w-6 h-6 rounded-full bg-forest-900 text-gold-300 text-xs tabular-nums">{n.toLocaleString('ar-JO')}</span>{title}
      </h3>
      <div className={`mt-3 text-[15px] leading-8 text-ink-700 ${box}`}>{children}</div>
    </section>
  );
}

const RETRIEVAL_LABEL: Record<string, string> = { keyword_fts5: 'بحث بالكلمات المفتاحية', keyword_vector_rrf: 'بحث بالكلمات + ترتيب دلالي' };
const WHY: Record<string, string> = {
  answer_unavailable: 'لم يتمكن الخادم من إنتاج شرح موثّق الاستشهادات (النموذج غير مهيأ أو فشل التحقق من الاستشهادات).',
  rate_limited: 'تجاوزت عدد الطلبات المسموح به للشرح بالذكاء الاصطناعي. حاول بعد دقيقة.',
  unauthorized: 'الخادم يتطلب رمز دخول للشرح بالذكاء الاصطناعي.',
  provider_consent_required: 'الشرح بالذكاء الاصطناعي يحتاج موافقتك على إرسال السؤال والمواد المسترجعة إلى مزوّد النموذج.',
};
const EVIDENCE_REASON: Record<string, string> = {
  no_approved_evidence: 'لم نجد نصوصاً تستوفي شروط التحقق المطلوبة للعرض في هذا الوضع.',
  insufficient_evidence: 'لم نجد أدلة كافية للإجابة عن السؤال.',
  needs_facts: 'نحتاج تفاصيل إضافية عن الموقف قبل تحديد النصوص ذات الصلة.',
};
const CONSENT_KEY = 'lawsimply.aiConsent';
const KIND_ORDER: { kind: ClaimKind; title: string }[] = [
  { kind: 'right', title: 'حقوقك' }, { kind: 'step', title: 'ماذا تفعل الآن' }, { kind: 'deadline', title: 'المدد والمواعيد' },
  { kind: 'document', title: 'الوثائق والإثباتات' }, { kind: 'where', title: 'الجهة المختصة' }, { kind: 'rule', title: 'أحكام أخرى ذات صلة' },
];
const readConsent = () => { try { return localStorage.getItem(CONSENT_KEY) === '1'; } catch { return false; } };

function AnswerView({ t, onAsk, onConsent, busy }: { t: Turn; onAsk: (q: string) => void; onConsent: () => void; busy: boolean }) {
  const toast = useToast();
  const [pdf, setPdf] = useState(false);
  const a = t.answer!;
  const hits = a.hits;
  const ai = t.mode?.kind === 'ai' ? t.mode.ai : null;
  const writing = t.mode?.kind === 'ai' && !!t.mode.writing;
  const idx = (id: number) => hits.findIndex((h) => h.id === id);
  const summary = writing
    ? `وجدنا مواد قد تتصل بسؤالك، أبرزها ${hits[0].article.label} من ${legCitation(hits[0])}. نصوصها الأصلية معروضة أدناه، والشرح المبسّط قيد الكتابة والتحقق من مصادره.`
    : ai?.notice ? ai.notice
    : !ai && !hits.length && t.mode?.kind === 'retrieval' ? t.mode.why
    : ai?.insufficient_evidence || !hits.length
    ? 'لا توجد في قاعدة البيانات نصوص كافية للإجابة عن هذا السؤال بثقة. لن نخمّن إجابة. جرّب صياغة أدق.'
    : ai ? `الشرح أدناه مولَّد من ${hits.length.toLocaleString('ar-JO')} ${hits.length > 2 ? 'مواد' : 'مادة'} مسترجعة، وكل جملة مرتبطة بمصدرها.`
    : `وجدنا ${hits.length.toLocaleString('ar-JO')} ${hits.length > 2 ? 'مواد' : 'مادة'} قد تتصل بسؤالك، أبرزها ${hits[0].article.label} من ${legCitation(hits[0])}. هذه نصوص مسترجعة وليست حكماً في حالتك.`;
  const plain = [summary, ...(ai?.claims.map((c) => c.text) ?? []), ...hits.map((h) => `${h.article.label} من ${legCitation(h)}: ${h.article.text.slice(0, 600)}`)].join('\n\n');
  // Unique suggestions: two sources from the same law used to give the same chip twice (and a duplicate React key).
  const followUps = [...new Set(ai?.questions.length ? ai.questions : hits.map((h) => `ما المواد الأخرى في ${h.legislation.title}؟`))].slice(0, ai?.questions.length ? 4 : 2);
  const copy = async () => { try { await navigator.clipboard.writeText(plain); toast('نُسخت الإجابة'); } catch { toast('تعذّر النسخ'); } };
  const download = async () => { setPdf(true); try { await downloadReportPdf(a, null); toast('تم تنزيل ملف PDF'); } catch { toast('تعذّر إنشاء PDF'); } finally { setPdf(false); } };
  const jump = (id: number) => document.getElementById(`src-${t.id}-${id}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });

  return (
    <div className="card p-5 sm:p-7 animate-rise">
      <div className="flex flex-wrap gap-2 mb-4">
        {ai ? <Badge tone="green"><Icon name="sparkle" className="w-3.5 h-3.5" /> شرح بالذكاء الاصطناعي مقيّد بالمصادر</Badge> : <Badge>نصوص مسترجعة فقط</Badge>}
        {ai?.cached && <Badge>إجابة محفوظة لسؤال سابق مطابق</Badge>}
        {ai && <Badge>{RETRIEVAL_LABEL[ai.retrieval] ?? ai.retrieval}</Badge>}
        {hits.some((h) => h.article.verification !== 'verified') && <Badge tone="gold">نصوص غير متحقق منها بشرياً</Badge>}
      </div>
      <Section n={1} title="ملخص الإجابة">
        {ai?.situation && <p className="mb-2"><span className="font-semibold text-forest-900">فهمنا من سؤالك: </span>{ai.situation}</p>}
        <p>{summary}</p>
        {t.mode?.kind === 'retrieval' && t.mode.consentRequired && (
          <div className="mt-3 rounded-xl bg-gold-300/15 ring-1 ring-gold-300 p-3 text-sm no-print">
            <p>لإظهار الشرح، سنرسل سؤالك والمواد المسترجعة إلى مزوّد الذكاء الاصطناعي. قد يتضمن سؤالك بيانات شخصية.</p>
            <button type="button" className="btn-primary mt-3" disabled={busy} onClick={onConsent}>أوافق وأعرض الشرح</button>
          </div>
        )}
        {ai?.analysis && <DomainsLine analysis={ai.analysis} />}
        {!writing && !!ai?.analysis?.issues?.length && <IssuesView issues={ai.analysis.issues} cite={(id) => idx(id) >= 0 && (
          <button onClick={() => jump(id)} className="align-super text-[11px] font-bold text-forest-700 hover:underline ms-0.5" aria-label={`افتح المصدر ${idx(id) + 1}`}>[{(idx(id) + 1).toLocaleString('ar-JO')}]</button>)} />}
        {!!ai?.applicable_laws?.length && <p className="mt-2 text-sm"><span className="font-semibold text-forest-900">التشريع المطبق: </span>{ai.applicable_laws.join('، ')}</p>}
        {ai?.evidence_disclosure?.notice && <p className="mt-3 rounded-xl bg-gold-300/15 ring-1 ring-gold-300 p-3 text-sm" role="note"><Icon name="info" className="w-4 h-4 inline text-gold-600 me-1" />{ai.evidence_disclosure.notice}</p>}
      </Section>
      <Section n={2} title="الوقائع كما وردت في سؤالك"><blockquote className="border-s-4 border-gold-300 ps-4 text-ink-900">{a.question}</blockquote></Section>
      {hits.length > 0 && <>
        <Section n={3} title="الشرح المبسّط" tone={ai ? 'ai' : 'plain'}>
          {ai && ai.claims.length ? (
            <div className="space-y-4">
              {KIND_ORDER.map(({ kind, title }) => {
                const group = ai.claims.filter((c: Claim) => (c.kind ?? 'rule') === kind);
                if (!group.length) return null;
                const List = kind === 'step' ? 'ol' : 'ul';
                return (
                  <div key={kind}>
                    {ai.claims.some((c) => c.kind) && <p className="font-semibold text-forest-900 mb-1">{title}</p>}
                    <List className={`space-y-2 ps-5 ${kind === 'step' ? 'list-decimal' : 'list-disc'}`}>
                      {group.map((c, i) => (
                        <li key={i}>{c.text}{' '}
                          {(() => { const k = ai.claim_support?.[ai.claims.indexOf(c)]; return k && SUPPORT_LABEL[k] ? <span className="text-[11px] text-ink-500">({SUPPORT_LABEL[k]})</span> : null; })()}{' '}
                          {c.citations.map((id) => idx(id) >= 0 && (
                            <button key={id} onClick={() => jump(id)} className="align-super text-[11px] font-bold text-forest-700 hover:underline ms-0.5" aria-label={`افتح المصدر ${idx(id) + 1}`}>[{(idx(id) + 1).toLocaleString('ar-JO')}]</button>
                          ))}
                        </li>
                      ))}
                    </List>
                  </div>
                );
              })}
            </div>
          ) : writing ? null : ai?.provisions?.length ? (
            <ProvisionsView provisions={ai.provisions} cite={(id) => idx(id) >= 0 && (
              <button onClick={() => jump(id)} className="align-super text-[11px] font-bold text-forest-700 hover:underline ms-0.5" aria-label={`افتح المصدر ${idx(id) + 1}`}>[{(idx(id) + 1).toLocaleString('ar-JO')}]</button>)} />
          ) : (
            <p className="text-sm"><Icon name="info" className="w-4 h-4 inline text-gold-600 me-1" />{t.mode?.kind === 'retrieval' ? t.mode.why : 'لم يُنتج الخادم شرحاً لهذا السؤال.'} اقرأ النصوص الرسمية أدناه.</p>
          )}
          {writing && (
            <p className={`flex items-center gap-2 text-sm text-ink-500 ${ai?.claims.length ? 'mt-3' : ''}`} role="status">
              <span className="w-4 h-4 rounded-full border-2 border-gold-400 border-t-transparent animate-spin" />
              {ai?.claims.length ? 'نكتب بقية الشرح…' : 'نقرأ المواد ونكتب الشرح. تظهر كل جملة بعد التحقق من مصدرها…'}
            </p>
          )}
        </Section>
        <Section n={4} title="تطبيق النص على الحالة">
          {!writing && ai?.findings?.length ? <div className="mb-3"><FindingsView findings={ai.findings} skipEstablished cite={(id) => idx(id) >= 0 && (
            <button onClick={() => jump(id)} className="align-super text-[11px] font-bold text-forest-700 hover:underline ms-0.5" aria-label={`افتح المصدر ${idx(id) + 1}`}>[{(idx(id) + 1).toLocaleString('ar-JO')}]</button>)} /></div> : null}
          {!writing && !!ai?.analysis?.follow_ups.length && (
            <div className="mb-3 rounded-2xl bg-gold-300/15 ring-1 ring-gold-300 p-4">
              <p className="font-semibold text-forest-900 mb-2">معلومات قد تغيّر الجواب</p>
              <MissingFacts analysis={ai.analysis} />
            </div>
          )}
          <p className="text-sm">لا نطبّق النص على حالتك تلقائياً: الحكم يتوقف على وقائع وتواريخ وأدلة لا نعرفها. جرّب <a className="text-forest-700 underline" href="#/simulator">المحاكي</a> لتتبّع موقفك خطوة بخطوة، أو راجع محامياً.</p>
        </Section>
        <Section n={5} title="النصوص القانونية الأصلية" tone="law">
          <div className="grid gap-4">{hits.map((h, i) => <div key={h.id} id={`src-${t.id}-${h.id}`} className="scroll-mt-24"><SourceCard hit={h} index={i} /></div>)}</div>
        </Section>
      </>}
      <Section n={hits.length ? 6 : 3} title="حدود الإجابة" tone="warn">
        <ul className="list-disc ps-5 space-y-1 text-sm">
          {ai && <li>التحقق من الاستشهادات يضمن أن كل جملة مرتبطة بمادة مسترجعة، لكنه لا يثبت أن المادة تؤدي إلى هذا الاستنتاج ولا أنها سارية حالياً.</li>}
          {evidenceCaveats(hits).map((c) => <li key={c}>{c}</li>)}
        </ul>
      </Section>
      {hits.length > 0 && <Section n={7} title="المصادر">
        <ol className="list-decimal ps-5 space-y-1.5 text-sm">
          {hits.map((h) => <li key={h.id}>{legCitation(h)} — {h.article.label} · {h.document.sourceName}{' · '}
            <a className="text-forest-700 underline" href={originalUrl(h.document.versionId)} target="_blank" rel="noreferrer">النسخة المحفوظة</a>{' · '}
            <a className="text-forest-700 underline" href={h.document.url} target="_blank" rel="noreferrer">الرابط الرسمي</a></li>)}
        </ol>
      </Section>}
      {!writing && <div className="mt-6 pt-5 border-t border-cream-200 flex flex-wrap gap-2 no-print">
        <button className="btn-ghost" onClick={copy}><Icon name="copy" className="w-4 h-4" /> نسخ</button>
        <button className="btn-ghost" onClick={download} disabled={pdf || !hits.length}><Icon name="download" className="w-4 h-4" /> {pdf ? 'جارٍ الإنشاء…' : 'تنزيل التقرير PDF'}</button>
      </div>}
      {!writing && hits.length > 0 && <div className="mt-4"><AudioPlayer text={plain} /></div>}
      {!writing && followUps.length > 0 && (
        <div className="mt-5">
          <p className="text-xs font-semibold text-ink-500">{ai?.questions.length ? 'أسئلة يقترحها المساعد لاستكمال المعلومات' : 'أسئلة متابعة مقترحة'}</p>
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
  const [health, setHealth] = useState<Readiness | null>(null);
  const [consent, setConsent] = useState(readConsent);
  const endRef = useRef<HTMLDivElement>(null);
  // Earlier questions of this conversation, sent as context so follow-ups («وكم التعويض؟») are understood.
  const asked = useRef<string[]>([]);
  const giveConsent = () => { try { localStorage.setItem(CONSENT_KEY, '1'); } catch { /* storage unavailable */ } setConsent(true); };
  const newConversation = () => { asked.current = []; setTurns([]); };
  const speech = useSpeechInput((t) => setQ(t));
  const history = loadHistory().slice(0, 6);

  useEffect(() => { v1.readiness().then(setHealth).catch(() => setHealth(null)); }, []);
  useEffect(() => { if (initial) ask(initial); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [initial]);
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [turns.length]);

  const patch = (id: string, p: Partial<Turn>) => setTurns((ts) => ts.map((t) => (t.id === id ? { ...t, ...p } : t)));

  async function runTurn(question: string, id: string, context: string[], providerConsent: boolean) {
    try {
      try {
        const toAnswer = (hits: Answer['hits'], ai?: AssistantAnswer): Answer => ({ id, question, topic: detectTopic(question), hits, terms: [], reason: ai?.insufficient_evidence ? 'insufficient_evidence' : null, createdAt: new Date().toISOString(), mode: ai?.retrieval ?? 'keyword_vector_rrf' });
        const ai = await v1.assistant(question, { context, providerConsent, onProgress: ({ sources, claims }) => {
          if (sources.length) patch(id, { answer: toAnswer(sources), mode: { kind: 'ai', writing: true, ai: { claims, questions: [], insufficient_evidence: false, sources, retrieval: 'keyword_vector_rrf' } } });
        } });
        const answer = toAnswer(ai.sources, ai);
        patch(id, { answer, mode: { kind: 'ai', ai } });
        pushHistory(answer);
      } catch (e) {
        // Use the assistant's evidence selection without contacting a provider.
        const code = apiErrorCode(e);
        const evidence = await v1.evidence(question, context);
        const answer: Answer = { id, question, topic: detectTopic(question), hits: evidence.sources, terms: [],
          reason: evidence.reason ?? null, createdAt: new Date().toISOString(), mode: evidence.retrieval ?? 'keyword_fts5' };
        const why = [WHY[code ?? ''] ?? 'خدمة الشرح بالذكاء الاصطناعي غير متاحة الآن.', evidence.notice ?? EVIDENCE_REASON[evidence.evidence_reason ?? '']].filter(Boolean).join(' ');
        patch(id, { answer, mode: { kind: 'retrieval', why, consentRequired: code === 'provider_consent_required' } });
        pushHistory(answer);
      }
    } catch (error) { patch(id, { error }); } finally { setBusy(false); }
  }

  async function ask(text: string) {
    const question = text.trim();
    if (question.length < 4 || busy) return;
    const id = Date.now().toString(36);
    setTurns((ts) => [...ts, { id, q: question }]);
    setQ(''); setBusy(true);
    const context = asked.current.slice(-3);
    asked.current = [...asked.current, question];
    await runTurn(question, id, context, consent || readConsent());
  }

  async function consentAndRetry(turn: Turn) {
    if (busy) return;
    giveConsent();
    const index = turns.findIndex((item) => item.id === turn.id);
    const context = turns.slice(0, Math.max(0, index)).map((item) => item.q).slice(-3);
    setBusy(true);
    patch(turn.id, { answer: undefined, mode: undefined, error: undefined });
    await runTurn(turn.q, turn.id, context, true);
  }

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 grid lg:grid-cols-[260px_1fr] gap-8">
      <aside className="hidden lg:block no-print">
        <div className="sticky top-24 space-y-5">
          <div className="card p-4 text-sm">
            <p className="font-semibold text-forest-900">حالة المساعد</p>
            <ul className="mt-2 space-y-1.5 text-ink-500">
              <li className="flex justify-between">الخادم {health ? <Badge tone="green">متصل</Badge> : <Badge tone="red">غير متصل</Badge>}</li>
              <li className="flex justify-between">قاعدة البيانات {health?.database === 'ready' ? <Badge tone="green">جاهزة</Badge> : <Badge>—</Badge>}</li>
              <li className="flex justify-between">الشرح بالذكاء الاصطناعي {health?.openai_configured ? <Badge tone="green">مهيأ{health.provider ? ` (${health.provider})` : ''}</Badge> : <Badge>غير مهيأ</Badge>}</li>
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
          <h1 className="font-display font-semibold tracking-tight text-3xl sm:text-4xl text-forest-900 mt-1">اسأل، ونعرض لك النص والمصدر.</h1>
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
              {t.answer ? <AnswerView t={t} onAsk={ask} onConsent={() => { void consentAndRetry(t); }} busy={busy} />
                : t.error ? <ErrorState error={t.error} onRetry={() => { setTurns((ts) => ts.filter((x) => x.id !== t.id)); ask(t.q); }} />
                : <div className="card p-6"><Skeleton lines={4} /></div>}
            </div>
          ))}
          <div ref={endRef} />
        </div>

        {!consent && (
          <div className="mt-8 card p-4 text-sm leading-7 no-print" role="region" aria-label="الموافقة على الشرح بالذكاء الاصطناعي">
            <p>لكتابة شرح مبسّط نرسل سؤالك والمواد القانونية المسترجعة إلى مزوّد نموذج الذكاء الاصطناعي{health?.provider ? ` (${health.provider})` : ''}. قد يتضمن سؤالك بيانات شخصية. بدون موافقتك نعرض النصوص المسترجعة فقط.</p>
            <button className="btn-primary mt-3" disabled={busy} onClick={() => {
              const pending = [...turns].reverse().find((turn) => turn.mode?.kind === 'retrieval' && turn.mode.consentRequired);
              if (pending) void consentAndRetry(pending); else giveConsent();
            }}>أوافق على إرسال السؤال للشرح</button>
          </div>
        )}
        {turns.length > 0 && <div className="mt-6 flex justify-end no-print"><button className="btn-ghost text-sm" onClick={newConversation} disabled={busy}>محادثة جديدة</button></div>}
        <form className="sticky bottom-4 mt-4 card p-2 flex items-end gap-2 no-print" onSubmit={(e) => { e.preventDefault(); ask(q); }}>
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

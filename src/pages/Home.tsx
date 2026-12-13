import { useEffect, useRef, useState } from 'react';
import { TOPICS, type TopicId } from '../data/topics';
import { api, type Stats } from '../lib/api';
import { SAMPLE_QUESTIONS } from '../data/samples';
import { askHref, navigate } from '../lib/route';
import { useSpeechInput } from '../lib/speech';
import { loadHistory } from '../lib/storage';
import { Icon } from '../components/Icon';
import { Disclaimer } from '../components/Layout';

const TOPIC_ICON: Record<TopicId, string> = { labor: 'briefcase', rent: 'key', contracts: 'doc', consumer: 'bag' };
const MAX = 500;
const FEATURES = [
  { href: '#/assistant', icon: 'chat', title: 'المساعد القانوني', body: 'محادثة عربية تعرض المواد ذات الصلة بسؤالك مع مصادرها وحالة التحقق.' },
  { href: '#/simulator', icon: 'route', title: 'محاكي المواقف', body: 'عِش موقفاً واقعياً خطوة بخطوة وشاهد أثر كل خيار.' },
  { href: '#/data', icon: 'chart', title: 'جودة البيانات', body: 'أرقام حقيقية عن الاستخراج والتعرف الضوئي والتحقق البشري.' },
];

export function Home() {
  const [q, setQ] = useState('');
  const [topic, setTopic] = useState<TopicId | null>(null);
  const [error, setError] = useState<string | null>(null);
  const base = useRef('');
  const speech = useSpeechInput((t, final) => {
    setQ((base.current ? base.current + ' ' : '') + t);
    if (final) base.current = '';
  });
  const recent = loadHistory().slice(0, 3);
  const [stats, setStats] = useState<Stats | null>(null);
  const [statsErr, setStatsErr] = useState(false);
  useEffect(() => { api.stats().then(setStats).catch(() => setStatsErr(true)); }, []);

  const submit = (text = q) => {
    const t = text.trim();
    if (t.length < 4) { setError('اكتب سؤالك بجملة واضحة (أربعة أحرف على الأقل).'); return; }
    setError(null);
    navigate(topic ? askHref(t, topic).slice(1) : `/assistant?q=${encodeURIComponent(t)}`);
  };

  const toggleMic = () => {
    if (speech.listening) speech.stop();
    else { base.current = q.trim(); speech.start(); }
  };

  const samples = topic ? SAMPLE_QUESTIONS.filter((s) => s.topic === topic) : SAMPLE_QUESTIONS.slice(0, 4);

  return (
    <div>
      {/* HERO */}
      <section className="relative overflow-hidden">
        <div className="absolute inset-0 pointer-events-none" aria-hidden>
          <svg className="absolute -left-24 top-10 w-[420px] opacity-[.07] text-forest-900" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth=".6"><path d="M12 4v16M8 20h8M5 8h14M5 8l-3 6h6zM19 8l-3 6h6z" /></svg>
        </div>
        <div className="max-w-6xl mx-auto px-4 sm:px-6 pt-12 sm:pt-20 pb-10 relative">
          <div className="max-w-3xl animate-rise">
            <p className="eyebrow">LAW SIMPLY · منصة التشريعات الأردنية</p>
            <h1 className="font-display font-semibold tracking-tight text-[44px] leading-[1.25] sm:text-7xl sm:leading-[1.15] text-forest-900 mt-3">
              افهم موقفك. <span className="whitespace-nowrap">اكتشف حقك.</span><br className="hidden sm:block" /> <span className="text-gold-600">واعرف السند القانوني.</span>
            </h1>
            <p className="mt-5 text-lg leading-9 text-ink-700 max-w-2xl">
              اسأل بالعامية أو الفصحى عن العمل أو الإيجار أو العقود أو حقوقك كمستهلك. نشرح لك بلغة بسيطة، ونعرض المادة القانونية ومصدرها بوضوح — مع فصل تام بين الشرح والنص الرسمي.
            </p>
          </div>

          {/* ASK BOX */}
          <form className="mt-8 card p-3 sm:p-4 max-w-3xl animate-rise" style={{ animationDelay: '.08s' }} onSubmit={(e) => { e.preventDefault(); submit(); }}>
            <label htmlFor="q" className="sr-only">اكتب سؤالك القانوني</label>
            <textarea
              id="q" value={q} maxLength={MAX} rows={3}
              onChange={(e) => { setQ(e.target.value); if (error) setError(null); }}
              onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit(); } }}
              placeholder="مثلاً: صاحب الشغل فنشني بدون إشعار، شو حقوقي؟"
              className="w-full resize-none bg-transparent px-3 py-2 text-xl leading-9 placeholder:text-ink-500/60 focus:outline-none"
            />
            <div className="flex flex-wrap items-center gap-2 border-t border-cream-200 pt-3 px-1">
              <button type="button" onClick={toggleMic}
                className={`btn ${speech.listening ? 'bg-[#8a3f2a] text-white' : 'btn-ghost'}`}
                aria-pressed={speech.listening} aria-label={speech.listening ? 'إيقاف التسجيل' : 'اسأل بصوتك'}>
                <span className="relative grid place-items-center">
                  {speech.listening && <span className="absolute inset-[-6px] rounded-full bg-white/30 animate-ping" />}
                  <Icon name="mic" className="w-4 h-4" />
                </span>
                {speech.listening ? 'أستمع إليك… اضغط للإيقاف' : 'اسأل بصوتك'}
              </button>
              {!speech.supported && <span className="text-xs text-ink-500">الإدخال الصوتي غير مدعوم في هذا المتصفح — اكتب سؤالك.</span>}
              {topic && (
                <span className="chip bg-forest-50 text-forest-800 border border-forest-200">
                  الموضوع: {TOPICS[topic].label}
                  <button type="button" onClick={() => setTopic(null)} aria-label="إلغاء الموضوع"><Icon name="x" className="w-3.5 h-3.5" /></button>
                </span>
              )}
              <span className="text-xs text-ink-500 ms-auto tabular-nums">{q.length}/{MAX}</span>
              <button type="submit" className="btn-primary !px-6 !py-3 text-base"><Icon name="send" className="w-4 h-4 -scale-x-100" /> اشرح لي</button>
            </div>
            {(error || speech.error) && (
              <p role="alert" className="mt-3 mx-1 text-sm text-[#8a3f2a] flex items-center gap-2"><Icon name="alert" className="w-4 h-4" /> {error ?? speech.error}</p>
            )}
          </form>

          <p className="mt-3 max-w-3xl text-[13px] text-ink-500 flex items-center gap-2"><Icon name="shield" className="w-4 h-4 text-gold-500 shrink-0" /> نموذج تعليمي أولي (نسخة هاكاثون): الإجابات للتوعية فقط وليست استشارة قانونية، والنصوص مستخرجة آلياً من وثائق رسمية ولم تُراجع بشرياً بعد.</p>

          {/* TOPICS */}
          <div className="mt-8 max-w-4xl">
            <p className="text-sm font-semibold text-ink-500 mb-3">اختر موضوعاً</p>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              {(Object.keys(TOPICS) as TopicId[]).map((t) => {
                const active = topic === t;
                return (
                  <button key={t} onClick={() => setTopic(active ? null : t)} aria-pressed={active}
                    className={`text-right rounded-2xl border p-4 transition group ${active ? 'border-forest-700 bg-forest-800 text-cream-50 shadow-card' : 'border-cream-200 bg-white hover:border-gold-400 hover:-translate-y-0.5'}`}>
                    <span className={`grid place-items-center w-9 h-9 rounded-lg ${active ? 'bg-gold-400 text-forest-900' : 'bg-cream-100 text-forest-800'}`}><Icon name={TOPIC_ICON[t]} className="w-5 h-5" /></span>
                    <span className="block mt-3 font-bold text-[17px]">{TOPICS[t].label}</span>
                    <span className={`block text-xs mt-1 leading-5 ${active ? 'text-cream-200' : 'text-ink-500'}`}>{TOPICS[t].blurb}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* SAMPLES */}
          <div className="mt-8 max-w-4xl">
            <p className="text-sm font-semibold text-ink-500 mb-3">{topic ? `أسئلة جاهزة عن ${TOPICS[topic].label}` : 'جرّب سؤالاً جاهزاً'}</p>
            <div className="flex flex-wrap gap-2">
              {samples.map((s) => (
                <a key={s.q} href={askHref(s.q, s.topic)}
                  className="rounded-full border border-cream-200 bg-white px-4 py-2 text-sm text-ink-700 hover:border-gold-400 hover:text-forest-900 transition">
                  {s.q}
                </a>
              ))}
            </div>
          </div>
        </div>
      </section>

      {/* HOW IT WORKS */}
      <section className="border-y border-cream-200 bg-white/70">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-14 grid md:grid-cols-3 gap-8">
          {[
            { n: '١', t: 'اسأل بلغتك', d: 'نبحث في نصوص التشريعات بكلمات سؤالك، مع فهم بعض كلمات العامية، ونوضح ما قد يغيّر الصورة.' },
            { n: '٢', t: 'النص الرسمي ومصدره', d: 'نص المادة كما ورد في وثيقة رسمية، مع رقم الصفحة ورابط الأصل وحالة التحقق — دون أي نص مولَّد.' },
            { n: '٣', t: 'جرّب الموقف بنفسك', d: 'محاكاة تفاعلية لموقف من الحياة اليومية، واستماع صوتي، وتقرير PDF للحفظ.' },
          ].map((s) => (
            <div key={s.n} className="flex gap-4">
              <span className="font-display text-5xl text-gold-400 leading-none">{s.n}</span>
              <div>
                <h3 className="font-bold text-forest-900 text-lg">{s.t}</h3>
                <p className="text-ink-500 leading-7 mt-1 text-[15px]">{s.d}</p>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* FEATURES + WORKFLOW */}
      <section className="max-w-6xl mx-auto px-4 sm:px-6 py-16">
        <p className="eyebrow">ماذا تستطيع أن تفعل</p>
        <h2 className="font-display font-semibold tracking-tight text-3xl sm:text-4xl text-forest-900 mt-2">أدوات مبنية على النص الرسمي، لا على التخمين.</h2>
        <div className="mt-8 grid sm:grid-cols-2 gap-4">
          {FEATURES.map((f) => (
            f.href === '#/assistant' ? (
              // The assistant is the main tool: a full-width card in the brand colour, above the supporting tools.
              <a key={f.href} href={f.href} className="sm:col-span-2 rounded-2xl bg-forest-800 text-cream-50 shadow-card p-7 sm:p-8 group flex flex-col sm:flex-row sm:items-center gap-5 hover:bg-forest-900 transition">
                <span className="grid place-items-center w-14 h-14 shrink-0 rounded-2xl bg-gold-400 text-forest-900"><Icon name={f.icon} className="w-7 h-7" /></span>
                <span className="flex-1">
                  <span className="block font-semibold text-xl">{f.title}</span>
                  <span className="block mt-1 text-[15px] text-cream-200 leading-7">{f.body}</span>
                </span>
                <span className="inline-flex items-center gap-1 font-semibold text-gold-300 group-hover:text-gold-400 whitespace-nowrap">اسأل الآن <Icon name="arrow" className="w-4 h-4" /></span>
              </a>
            ) : (
              <a key={f.href} href={f.href} className="card card-hover p-6 group">
                <span className="grid place-items-center w-11 h-11 rounded-xl bg-forest-800 text-gold-300 group-hover:bg-gold-400 group-hover:text-forest-900 transition"><Icon name={f.icon} /></span>
                <p className="mt-4 font-semibold text-forest-900 text-lg">{f.title}</p>
                <p className="mt-1 text-sm text-ink-500 leading-7">{f.body}</p>
              </a>
            )
          ))}
        </div>
        <ol className="mt-14 grid md:grid-cols-4 gap-4">
          {['تسأل بلغتك اليومية', 'نبحث في نصوص التشريعات المستخرجة من المصادر الرسمية', 'نعرض المادة كما وردت مع صفحتها ومصدرها', 'نوضح حالة التحقق وحدود الإجابة بصراحة'].map((s, i) => (
            <li key={s} className="relative rounded-2xl border border-cream-200 bg-white/70 p-5">
              <span className="font-display text-4xl text-gold-400 tabular-nums">{(i + 1).toLocaleString('ar-JO')}</span>
              <p className="mt-2 text-[15px] leading-7 text-ink-700">{s}</p>
            </li>
          ))}
        </ol>
        <div className="mt-8 flex flex-wrap gap-3">
          <a href="#/how" className="btn-primary">كيف تعمل المنصة؟</a>
          <a href="#/assistant" className="btn-ghost">اسأل المساعد القانوني</a>
          <a href="#/disclaimer" className="btn-ghost">إخلاء المسؤولية</a>
        </div>
      </section>

      <section className="max-w-6xl mx-auto px-4 sm:px-6 py-12 grid lg:grid-cols-[1fr_1fr] gap-6 items-start">
        <div className="card p-6">
          <p className="eyebrow">شفافية المصادر</p>
          <h2 className="font-display font-semibold tracking-tight text-2xl text-forest-900 mt-1" data-home-stats>
            {stats ? `${stats.articlesLive.toLocaleString('ar-JO')} مادة من ${stats.legislation.toLocaleString('ar-JO')} تشريعاً` : statsErr ? 'خادم البيانات غير متاح' : '…'}
          </h2>
          <p className="text-ink-500 leading-7 mt-2 text-[15px]">
            {stats ? `مستخرجة من ${stats.extractedOk} وثيقة رسمية. موثّق بمراجعة بشرية: ${stats.articlesVerified}. البقية غير متحقق منها، ومُعلَّمة بوضوح.` : 'نصوص مستخرجة من وثائق منشورة على مواقع حكومية أردنية، مع رابط الأصل وحالة التحقق لكل مادة.'}
          </p>
          <a href="#/data" className="btn-ghost mt-4">اطّلع على جودة البيانات <Icon name="back" className="w-4 h-4 rotate-180" /></a>
        </div>
        {recent.length > 0 ? (
          <div className="card p-6">
            <p className="eyebrow">أسئلتك الأخيرة</p>
            <ul className="mt-3 divide-y divide-cream-200">
              {recent.map((h) => (
                <li key={h.id}><a href={askHref(h.question, h.topic ?? undefined)} className="flex items-center gap-2 py-3 text-ink-700 hover:text-forest-900"><Icon name="clock" className="w-4 h-4 text-gold-500 shrink-0" /><span className="truncate">{h.question}</span></a></li>
              ))}
            </ul>
            <a href="#/history" className="text-sm font-semibold text-forest-800 underline decoration-gold-400 underline-offset-4">كل الأسئلة</a>
          </div>
        ) : (
          <Disclaimer />
        )}
      </section>
    </div>
  );
}

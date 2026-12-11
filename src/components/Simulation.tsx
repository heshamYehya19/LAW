import { useEffect, useMemo, useState } from 'react';
import { SCENARIOS, type Scenario, type SceneSpec } from '../data/scenarios';
import type { TopicId } from '../data/topics';
import type { Hit } from '../lib/api';
import { Scene } from './Scene';
import { Icon } from './Icon';
import { StatusBadge, legCitation } from './SourceCard';

export interface SimulationSummary {
  title: string;
  lines: { step: string; choice: string; meaning: string }[];
}

const VERDICT = {
  good: { label: 'خطوة تحمي حقوقك', cls: 'bg-forest-100 text-forest-800 border-forest-200' },
  caution: { label: 'انتبه', cls: 'bg-gold-300/25 text-gold-600 border-gold-300' },
  risk: { label: 'قد يُضعف موقفك', cls: 'bg-[#f6e3dc] text-[#8a3f2a] border-[#e8c3b6]' },
} as const;

export function summarize(s: Scenario, picks: (number | null)[]): SimulationSummary {
  return {
    title: s.title,
    lines: s.steps.flatMap((st, i) => {
      const p = picks[i];
      return p == null ? [] : [{ step: st.title, choice: st.choices[p].label, meaning: st.choices[p].meaning }];
    }),
  };
}

export function Simulation({ topic, evidence, onSummary }: { topic: TopicId; evidence: Hit[]; onSummary?: (s: SimulationSummary) => void }) {
  const scenario = SCENARIOS[topic];
  const [step, setStep] = useState(0);
  const [picks, setPicks] = useState<(number | null)[]>(() => scenario.steps.map(() => null));

  useEffect(() => { setStep(0); setPicks(scenario.steps.map(() => null)); }, [scenario]);
  useEffect(() => { onSummary?.(summarize(scenario, picks)); }, [scenario, picks, onSummary]);

  const done = step >= scenario.steps.length;
  const current = scenario.steps[Math.min(step, scenario.steps.length - 1)];
  const pick = picks[step] ?? null;

  const spec: SceneSpec = useMemo(() => {
    if (pick == null) return current.scene;
    const c = current.choices[pick].scene;
    return { ...current.scene, ...c, left: c.left ?? current.scene.left, right: c.right ?? current.scene.right };
  }, [current, pick]);

  const record = evidence.length ? evidence[Math.min(step, scenario.steps.length - 1) % evidence.length] : null;
  const choose = (i: number) => setPicks((p) => p.map((v, k) => (k === step ? i : v)));
  const restart = () => { setStep(0); setPicks(scenario.steps.map(() => null)); };
  const goodCount = scenario.steps.reduce((n, st, i) => n + (picks[i] != null && st.choices[picks[i]!].verdict === 'good' ? 1 : 0), 0);

  return (
    <section id="simulation" className="card p-5 sm:p-7" aria-labelledby="sim-title">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow">محاكاة تفاعلية</p>
          <h2 id="sim-title" className="font-display font-semibold text-3xl text-forest-900 mt-1">{scenario.title}</h2>
          <p className="text-sm text-ink-500 mt-1">{scenario.hero}</p>
        </div>
        <span className="chip bg-cream-200 text-ink-700 border border-cream-300"><Icon name="info" className="w-3.5 h-3.5" /> سيناريو افتراضي — ليس تنبؤاً ولا حكماً قضائياً</span>
      </div>

      {/* progress */}
      <ol className="mt-6 grid gap-2" style={{ gridTemplateColumns: `repeat(${scenario.steps.length}, minmax(0,1fr))` }} aria-label="مراحل السيناريو">
        {scenario.steps.map((st, i) => (
          <li key={i}>
            <button
              onClick={() => i <= step && setStep(i)}
              disabled={i > step}
              className={`w-full text-right rounded-lg px-2 py-2 border transition ${i === step && !done ? 'border-gold-400 bg-gold-300/15' : picks[i] != null ? 'border-forest-200 bg-forest-50' : 'border-cream-200 bg-white'} disabled:cursor-default`}
              aria-current={i === step ? 'step' : undefined}
            >
              <span className="block text-[10px] font-bold text-gold-600">{i + 1}</span>
              <span className="block text-[12px] sm:text-[13px] font-semibold text-forest-900 truncate">{st.title}</span>
            </button>
          </li>
        ))}
      </ol>

      {!done ? (
        <div className="mt-6 grid lg:grid-cols-[1.25fr_1fr] gap-6">
          <div>
            <Scene spec={spec} />
            <p key={step} className="mt-4 font-serif text-xl leading-9 text-ink-900 animate-rise">{current.narrative}</p>
          </div>
          <div className="flex flex-col">
            <h3 className="font-bold text-forest-900 text-lg">{current.question}</h3>
            <div className="mt-3 grid gap-2.5" role="radiogroup" aria-label={current.question}>
              {current.choices.map((c, i) => {
                const active = pick === i;
                return (
                  <button key={i} role="radio" aria-checked={active} onClick={() => choose(i)}
                    className={`text-right rounded-xl border px-4 py-3 text-[15px] leading-7 transition ${active ? 'border-forest-600 bg-forest-50 ring-2 ring-forest-200' : 'border-cream-200 bg-white hover:border-gold-400 hover:bg-cream-50'}`}>
                    <span className="inline-grid place-items-center w-6 h-6 rounded-full bg-cream-200 text-forest-900 text-xs font-bold ml-2 align-middle">{'أبج'[i] ?? i + 1}</span>
                    {c.label}
                  </button>
                );
              })}
            </div>

            {pick != null && (
              <div key={`${step}-${pick}`} className="mt-4 rounded-xl border p-4 animate-rise bg-white border-cream-200">
                <span className={`chip border ${VERDICT[current.choices[pick].verdict].cls}`}>{VERDICT[current.choices[pick].verdict].label}</span>
                <p className="mt-2 text-[15px] leading-8 text-ink-700"><strong className="text-forest-900">ماذا يعني هذا؟ </strong>{current.choices[pick].meaning}</p>
              </div>
            )}

            {record ? (
              <aside className="mt-4 rounded-xl bg-cream-100 border border-cream-200 p-4 text-sm" data-sim-evidence>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold text-ink-500">نص مسترجع من قاعدة البيانات</span>
                  <StatusBadge hit={record} />
                </div>
                <p className="mt-2 font-semibold text-forest-900">{legCitation(record)} — {record.article.label}</p>
                <p className="mt-1 text-ink-700 leading-7 line-clamp-3">{record.article.text.slice(0, 220)}…</p>
              </aside>
            ) : (
              <aside className="mt-4 rounded-xl bg-cream-100 border border-cream-200 p-4 text-sm text-ink-700">لم نسترجع نصاً تشريعياً مرتبطاً بهذه المرحلة.</aside>
            )}
            <p className="mt-2 text-[11px] text-ink-500 leading-5">تعليقات «ماذا يعني هذا؟» إرشادات تعليمية عامة عن السلوك الحكيم، وليست مستخرجة من النص ولا تفسيراً قانونياً له.</p>

            <div className="mt-auto pt-5 flex gap-2">
              {step > 0 && <button className="btn-ghost" onClick={() => setStep((s) => s - 1)}>السابق</button>}
              <button className="btn-primary flex-1" disabled={pick == null} onClick={() => setStep((s) => s + 1)}>
                {step === scenario.steps.length - 1 ? 'عرض الخلاصة' : 'المرحلة التالية'}
                <Icon name="back" className="w-4 h-4 rotate-180" />
              </button>
            </div>
          </div>
        </div>
      ) : (
        <div className="mt-6 animate-rise">
          <div className="rounded-2xl bg-forest-900 text-cream-50 p-6 sm:p-8">
            <p className="eyebrow !text-gold-300">خلاصة المحاكاة</p>
            <p className="font-display font-semibold tracking-tight text-2xl mt-2">اخترت {goodCount} من {scenario.steps.length} خطوات تحمي حقوقك.</p>
            <ol className="mt-5 grid gap-3">
              {summarize(scenario, picks).lines.map((l, i) => (
                <li key={i} className="rounded-xl bg-white/5 border border-white/10 p-4">
                  <p className="text-xs text-gold-300 font-bold">{i + 1}. {l.step}</p>
                  <p className="font-semibold mt-1">{l.choice}</p>
                  <p className="text-sm text-cream-200 mt-1 leading-7">{l.meaning}</p>
                </li>
              ))}
            </ol>
            <p className="text-xs text-cream-200/80 mt-5">هذا سيناريو تعليمي افتراضي. النتيجة الفعلية لأي حالة تعتمد على وقائعها وأدلتها وقرار الجهة المختصة.</p>
          </div>
          <button className="btn-ghost mt-4" onClick={restart}><Icon name="refresh" className="w-4 h-4" /> أعد المحاكاة بخيارات مختلفة</button>
        </div>
      )}
    </section>
  );
}

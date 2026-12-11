import { useState } from 'react';
import { TOPICS, type TopicId } from '../data/topics';
import { api } from '../lib/api';
import { Simulation } from '../components/Simulation';
import { Icon } from '../components/Icon';
import { ErrorState, Page, PageHead, Skeleton, useAsync } from '../components/ui';

const ICON: Record<TopicId, string> = { labor: 'briefcase', rent: 'key', contracts: 'doc', consumer: 'bag' };

function Run({ topic }: { topic: TopicId }) {
  // Evidence comes from the real search API, using the topic's own keywords.
  const ev = useAsync(() => api.search(`${TOPICS[topic].label} ${TOPICS[topic].keywords.slice(0, 4).join(' ')}`, 4), [topic]);
  if (ev.loading) return <div className="card p-6 mt-8"><Skeleton lines={5} /></div>;
  if (ev.error) return <div className="mt-8"><ErrorState error={ev.error} onRetry={ev.retry} /></div>;
  return <div className="mt-8"><Simulation key={topic} topic={topic} evidence={ev.data?.hits ?? []} /></div>;
}

export function SimulatorPage() {
  const [topic, setTopic] = useState<TopicId | null>(null);
  return (
    <Page>
      <PageHead eyebrow="محاكي المواقف القانونية" title="جرّب الموقف قبل أن تعيشه." icon="route">
        اختر مجالاً، ثم امشِ خطوة بخطوة في موقف واقعي. في كل خطوة تختار تصرفاً، وفي النهاية نعرض لك ملخص اختياراتك مع المواد المرتبطة من قاعدة البيانات.
      </PageHead>
      <div className="mt-8 grid grid-cols-2 lg:grid-cols-4 gap-3" role="radiogroup" aria-label="المجال">
        {(Object.keys(TOPICS) as TopicId[]).map((t) => (
          <button key={t} role="radio" aria-checked={topic === t} onClick={() => setTopic(t)}
            className={`card card-hover p-5 text-start ${topic === t ? '!border-gold-400 ring-2 ring-gold-300/50' : ''}`}>
            <span className="grid place-items-center w-10 h-10 rounded-xl bg-forest-800 text-gold-300"><Icon name={ICON[t]} /></span>
            <p className="mt-3 font-semibold text-forest-900">{TOPICS[t].label}</p>
            <p className="text-xs text-ink-500 mt-1 leading-6">{TOPICS[t].blurb}</p>
          </button>
        ))}
      </div>
      {topic && <Run topic={topic} />}
    </Page>
  );
}

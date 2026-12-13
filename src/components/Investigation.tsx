import type { Finding, FindingStatus, LegalIssue, Provision, SituationAnalysis } from '../lib/api';
import { Badge } from './ui';
import { Icon } from './Icon';

/** The legal areas a situation touches, and the texts that govern an area but are not in our database. */
export function DomainsLine({ analysis }: { analysis: SituationAnalysis }) {
  if (!analysis.domains.length) return null;
  const missing = [...new Set(analysis.domains.flatMap((d) => d.missing_laws))];
  return (
    <div className="mt-3">
      <p className="text-sm font-semibold text-forest-900">المجالات القانونية التي يمسّها موقفك</p>
      <div className="mt-1.5 flex flex-wrap gap-1.5">{analysis.domains.map((d) => <Badge key={d.key} tone={d.missing_laws.length ? 'gold' : 'green'}>{d.label}</Badge>)}</div>
      {missing.length > 0 && (
        <p className="mt-2 text-sm text-ink-500">نصوص تحكم جزءاً من موقفك وليست في قاعدة بياناتنا بعد: {missing.join('، ')}. عدم وجودها لدينا لا يعني أنها غير موجودة.</p>
      )}
    </div>
  );
}

const GROUPS: { status: FindingStatus[]; title: string; tone: string; icon: 'check' | 'info' | 'alert' }[] = [
  { status: ['confirmed_by_law', 'supported_by_regulation'], title: 'ما يثبته النص', tone: 'text-forest-700', icon: 'check' },
  { status: ['conditional'], title: 'ما يتوقف على وقائع موقفك', tone: 'text-gold-600', icon: 'info' },
  { status: ['depends_on_document'], title: 'ما يحدده اتفاق أو شروط أو أنظمة الجهة (لا نملك نصها)', tone: 'text-gold-600', icon: 'info' },
  { status: ['not_indexed'], title: 'قد يحكمه نص غير موجود في قاعدة بياناتنا', tone: 'text-[#8a3f2a]', icon: 'alert' },
  { status: ['not_established'], title: 'لم نجد نصاً يثبته في التشريعات المتوفرة', tone: 'text-[#8a3f2a]', icon: 'alert' },
];

/** What is established and what is not: each conclusion grouped by what supports it. */
export function FindingsView({ findings, cite, skipEstablished = false }: { findings: Finding[]; cite: (id: number) => React.ReactNode; skipEstablished?: boolean }) {
  const groups = skipEstablished ? GROUPS.slice(1) : GROUPS;
  if (!findings.some((f) => groups.some((g) => g.status.includes(f.status)))) return null;
  return (
    <div className="space-y-4">
      {groups.map((g) => {
        const items = findings.filter((f) => g.status.includes(f.status));
        if (!items.length) return null;
        return (
          <div key={g.title}>
            <p className={`font-semibold flex items-center gap-1.5 ${g.tone}`}><Icon name={g.icon} className="w-4 h-4" />{g.title}</p>
            <ul className="mt-1 list-disc ps-5 space-y-1.5">
              {items.map((f, i) => (
                <li key={i}>{f.text}{' '}{f.citations.map((id) => <span key={id}>{cite(id)}</span>)}
                  {f.status === 'supported_by_regulation' && <span className="text-xs text-ink-500"> (نظام أو تعليمات)</span>}
                  {!!f.missing_laws?.length && <span className="block text-xs text-ink-500">النص الذي يحكمه: {f.missing_laws.join('، ')}</span>}
                </li>
              ))}
            </ul>
          </div>
        );
      })}
    </div>
  );
}

/** Facts that would change the answer, with why each matters. */
export function MissingFacts({ analysis }: { analysis: SituationAnalysis }) {
  if (!analysis.follow_ups.length) return null;
  return (
    <ul className="space-y-3">
      {analysis.follow_ups.map((f) => (
        <li key={f.question}>
          <p className="font-semibold text-forest-900">{f.question}</p>
          <p className="text-sm text-ink-500">{f.why}</p>
        </li>
      ))}
      <li className="text-xs text-ink-500">اكتب الإجابة في رسالتك التالية، ونعيد البحث مع مراعاة ما ذكرته.</li>
    </ul>
  );
}

/** The governing passages, quoted verbatim, one group per legal sub-question; shown when no explanation passed the checks. */
export function ProvisionsView({ provisions, cite }: { provisions: Provision[]; cite: (id: number) => React.ReactNode }) {
  if (!provisions.length) return null;
  return (
    <div className="space-y-4">
      {provisions.map((p) => (
        <div key={p.key}>
          <p className="font-semibold text-forest-900">{p.question}</p>
          {p.sources.map((s) => (
            <div key={s.id} className="mt-1.5">
              <blockquote className="border-s-4 border-forest-700/40 ps-3 text-ink-900">«{s.passage}» {cite(s.id)}</blockquote>
              <p className="text-xs text-ink-500 mt-0.5">{s.label ?? (s.article ? `المادة ${s.article}` : '')}{s.label || s.article ? ' من ' : ''}{s.law}</p>
              {s.limiting_passage && s.limiting_passage !== s.passage && (
                <p className="text-sm mt-1"><span className="font-semibold text-gold-600">قيد أو استثناء في المادة نفسها: </span>«{s.limiting_passage}»</p>
              )}
              {s.amended_by.length > 0 && <p className="text-xs text-ink-500 mt-0.5">عُدّل هذا القانون بـ: {s.amended_by.join('، ')}. تحقّق من أن النص المعروض هو النافذ.</p>}
            </div>
          ))}
        </div>
      ))}
    </div>
  );
}

const ISSUE_STATE: Record<LegalIssue['status'], { label: string; tone: 'green' | 'gold' | undefined }> = {
  found: { label: 'وجدنا النص', tone: 'green' }, not_indexed: { label: 'نصه غير متوفر لدينا', tone: 'gold' }, no_rule_found: { label: 'لم نجد نصاً', tone: undefined },
};

/** The legal questions the situation raises, how they relate (an exception, a remedy, the general rule), and which
 * of them a text we do not hold governs. */
export function IssuesView({ issues, cite }: { issues: LegalIssue[]; cite: (id: number) => React.ReactNode }) {
  if (!issues.length) return null;
  const q = (key: string | null) => issues.find((i) => i.key === key)?.question;
  return (
    <div className="mt-3">
      <p className="text-sm font-semibold text-forest-900">المسائل القانونية في موقفك</p>
      <ul className="mt-1.5 space-y-1.5 text-sm">
        {issues.map((i) => (
          <li key={i.key} className="flex flex-wrap items-baseline gap-1.5">
            <span>{i.question}</span>
            <Badge tone={ISSUE_STATE[i.status].tone}>{ISSUE_STATE[i.status].label}</Badge>
            {i.sources.map((id) => <span key={id}>{cite(id)}</span>)}
            {i.relation_label && q(i.related_to) && <span className="text-xs text-ink-500">({i.relation_label} لمسألة: {q(i.related_to)})</span>}
            {i.missing_law && <span className="text-xs text-ink-500">يحكمها {i.missing_law}</span>}
            {i.from_context && <span className="text-xs text-ink-500">(من رسائلك السابقة)</span>}
          </li>
        ))}
      </ul>
    </div>
  );
}

export const SUPPORT_LABEL: Record<string, string> = {
  quote: 'نص المادة', paraphrase: 'بتصرف من نص المادة', explanation: 'شرح للمادة', inference: 'استنتاج من أكثر من مادة',
};

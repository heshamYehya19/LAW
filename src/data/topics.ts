/**
 * Everyday-topic classifier used ONLY to pick an educational simulation and suggested questions.
 * It contains no legal content; all legal text comes from the ingested database via /api.
 */
export type TopicId = 'labor' | 'rent' | 'contracts' | 'consumer';

export const TOPICS: Record<TopicId, { label: string; blurb: string; keywords: string[] }> = {
  labor: {
    label: 'العمل', blurb: 'الفصل، الإشعار، الإجازات، ساعات العمل',
    keywords: ['عمل', 'شغل', 'فنش', 'فصل', 'طرد', 'رفد', 'استقال', 'اشعار', 'راتب', 'اجر', 'اجاز', 'دوام', 'اوفرتايم', 'اضافي', 'موظف', 'عامل', 'مدير'],
  },
  rent: {
    label: 'الإيجار', blurb: 'المالك والمستأجر، الإخلاء، عقد الإيجار',
    keywords: ['ايجار', 'اجار', 'مستاجر', 'مؤجر', 'موجر', 'مالك', 'اخلاء', 'شقه', 'بيت', 'يطلعني', 'طلعني', 'اجره'],
  },
  consumer: {
    label: 'حقوق المستهلك', blurb: 'السلع المعيبة، المعلومات، الاسترجاع',
    keywords: ['مستهلك', 'محل', 'تاجر', 'بضاع', 'سلع', 'خربان', 'معيوب', 'عيب', 'ارجاع', 'رجع', 'استبدال', 'فاتور', 'كفال', 'اشتريت', 'غش'],
  },
  contracts: {
    label: 'العقود', blurb: 'متى يصبح الاتفاق ملزماً وماذا يعني التوقيع',
    keywords: ['عقد', 'عقود', 'اتفاق', 'وقع', 'توقيع', 'ملزم', 'التزام', 'شيك', 'كمبيال', 'شريك', 'شراك', 'بيع', 'شراء'],
  },
};

const norm = (s: string) =>
  s.replace(/[\u064B-\u0652\u0640]/g, '').replace(/[إأآٱ]/g, 'ا').replace(/ى/g, 'ي').replace(/ة/g, 'ه').replace(/[ؤئ]/g, 'و');

export function detectTopic(q: string, forced?: TopicId): TopicId | null {
  if (forced) return forced;
  const n = norm(q);
  let best: TopicId | null = null;
  let bestScore = 0;
  for (const t of Object.keys(TOPICS) as TopicId[]) {
    const s = TOPICS[t].keywords.filter((k) => n.includes(norm(k))).length;
    if (s > bestScore) { best = t; bestScore = s; }
  }
  return best;
}

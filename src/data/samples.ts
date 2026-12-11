import type { TopicId } from './topics';

// Sample questions chosen because the ingested corpus contains relevant official text for them.
// (No Owners & Tenants Law is in the corpus yet, so rent questions currently return an honest "no source".)
export const SAMPLE_QUESTIONS: { q: string; topic?: TopicId }[] = [
  { q: 'صاحب العمل أنهى عقد العمل بدون إشعار', topic: 'labor' },
  { q: 'كم مدة الإجازة السنوية للعامل بأجر كامل؟', topic: 'labor' },
  { q: 'اشتريت سلعة معيبة، ما هي حقوقي كمستهلك؟', topic: 'consumer' },
  { q: 'متى يحق لي فسخ عقد التأجير التمويلي؟', topic: 'contracts' },
  { q: 'ما هو حقي في الحصول على المعلومات من الدوائر الحكومية؟' },
  { q: 'المادة 12 قانون الجمارك' },
];

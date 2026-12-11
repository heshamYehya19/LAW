import { detectTopic, type TopicId } from '../data/topics';
import { api, type Hit } from './api';

export interface Answer {
  id: string;
  question: string;
  topic: TopicId | null;
  hits: Hit[];
  terms: string[];
  reason: string | null;
  createdAt: string;
  mode: string;
}

/** Retrieves article-level evidence from the legislation database. No text is generated. */
export async function answerQuestion(question: string, forcedTopic?: TopicId): Promise<Answer> {
  const r = await api.search(question, 4);
  return {
    id: Date.now().toString(36),
    question: question.trim(),
    topic: detectTopic(question, forcedTopic),
    hits: r.hits,
    terms: r.terms,
    reason: r.reason,
    createdAt: new Date().toISOString(),
    mode: r.mode,
  };
}

/** Plain-language framing derived only from metadata of retrieved evidence (not from model memory). */
export function evidenceCaveats(hits: Hit[]): string[] {
  const out: string[] = [];
  if (hits.some((h) => h.article.method === 'ocr')) out.push('بعض النصوص مستخرجة بالتعرّف الضوئي على الحروف، وقد تحتوي أخطاء في الكلمات أو أرقام المواد.');
  if (hits.some((h) => h.article.method === 'pdf_text_reordered')) out.push('في بعض الوثائق أُعيد ترتيب الأسطر آلياً من ترتيب العرض إلى ترتيب القراءة.');
  if (hits.some((h) => h.legislation.consolidation === 'amending')) out.push('من بين النتائج قانون أو نظام معدِّل: يحتوي نصوص التعديل فقط، لا النص الكامل للتشريع الأصلي.');
  if (hits.some((h) => h.legislation.consolidation === 'publisher_consolidated')) out.push('يصف الناشر بعض الوثائق بأنها شاملة للتعديلات، لكننا لم نتحقق من أنها أحدث نسخة سارية.');
  if (hits.some((h) => h.legislation.status === 'unknown')) out.push('حالة السريان (ساري / معدَّل / ملغى) غير مؤكدة لهذه التشريعات في قاعدة البيانات.');
  if (hits.some((h) => h.article.verification !== 'verified')) out.push('لم يراجع إنسان هذه النصوص مقابل الوثيقة الأصلية بعد.');
  out.push('المطابقة تمت بالكلمات المفتاحية؛ قد توجد مواد أخرى أكثر صلة بحالتك لم تظهر هنا.');
  out.push('تفاصيل حالتك (التواريخ، نوع العقد، الأدلة) قد تغيّر الحكم المطبق.');
  return out;
}

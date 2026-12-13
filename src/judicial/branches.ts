import type { CaseFile } from './types';

// The second scene follows the earlier decision. These are learning prompts,
// not procedural predictions or statements that any document proves a claim.
export function decisionFor(scenario: CaseFile, index: number, firstPick: number | null) {
  if (index !== 1 || firstPick !== 1) return scenario.decisions[index];
  return {
    prompt: 'بعد هذا الاختيار، كيف تتعامل مع المعلومات الناقصة؟',
    options: [
      { label: 'أعود إلى المستندات وأطلب مشورة قبل الاستنتاج', consequence: 'العودة إلى المستندات تساعد على تمييز ما نعرفه مما يحتاج إلى تحقق. لا يمكن ضمان قرار الجهة المختصة.' },
      { label: 'أتمسك باستنتاجي دون مراجعة المعلومات', consequence: 'قد تبقى وقائع مهمة غير مفحوصة؛ لا يمكن تحديد النتيجة من الافتراض وحده.' },
    ],
  };
}

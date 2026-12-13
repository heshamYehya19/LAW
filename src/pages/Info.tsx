import { useState } from 'react';
import { Icon } from '../components/Icon';
import { EmptyState, Page, PageHead, SearchInput } from '../components/ui';

const STEPS = [
  { t: 'اطرح سؤالك القانوني', d: 'اكتب بالعامية أو الفصحى، أو استخدم الإدخال الصوتي إن كان متصفحك يدعمه.', i: 'chat' },
  { t: 'يفهم النظام السؤال والسياق', d: 'نستخرج الكلمات المهمة وأرقام المواد ونحدد المجال (عمل، إيجار، عقود، مستهلك).', i: 'sparkle' },
  { t: 'يبحث في التشريعات الأردنية المتاحة', d: 'بحث بالكلمات المفتاحية في نصوص مستخرجة من وثائق رسمية، مع ترتيب دلالي اختياري إن كان مهيأً على الخادم.', i: 'search' },
  { t: 'يستخرج المواد ذات الصلة', d: 'كل نتيجة مادة كاملة بنصها كما ورد، مع رقم الصفحة ونسخة الوثيقة.', i: 'book' },
  { t: 'يتحقق من الاستشهادات', d: 'إذا وُلّد شرح، يرفض الخادم أي جملة لا تستند إلى مادة مسترجعة فعلاً.', i: 'shield' },
  { t: 'يصيغ الشرح بلغة بسيطة', d: 'عند تهيئة نموذج لغوي فقط. وإلا نعرض النصوص الرسمية دون شرح مولّد، ونقول ذلك صراحة.', i: 'doc' },
  { t: 'يعرض المصادر والنصوص الأصلية', d: 'الشرح منفصل بصرياً عن النص الرسمي، ولكل مادة رابط لمصدرها والملف الأصلي.', i: 'link' },
  { t: 'تابع السؤال أو أنشئ تقريراً', d: 'أسئلة متابعة، ونسخ، واستماع، وتقرير PDF يتضمن المصادر وحدود الإجابة.', i: 'download' },
];

const GUIDES = [
  { t: 'ماذا يفعل الذكاء الاصطناعي؟', d: 'يلخّص المواد المسترجعة فقط، ويربط كل جملة برقم مصدرها. لا يبحث في الإنترنت ولا يعتمد على ذاكرته، ولا يقرر نتيجة قضيتك.' },
  { t: 'ماذا تحتوي قاعدة البيانات؟', d: 'تشريعات أردنية نُزّلت من مواقع رسمية، واستُخرج نصها مادةً مادة بطبقة النص في PDF أو بالتعرف الضوئي.' },
  { t: 'كيف تعمل الاستشهادات؟', d: 'الرقم [١] بجانب الجملة يفتح المادة المسترجعة نفسها، مع صفحتها ونسختها ورابط الملف الأصلي.' },
  { t: 'لماذا يهم التحقق من المصدر؟', d: 'النصوص المستخرجة آلياً قد تحتوي أخطاء، والتشريع قد يكون عُدّل. لذلك نعرض حالة التحقق البشري وطريقة الاستخراج لكل مادة.' },
  { t: 'ماذا لو لم تكفِ الأدلة؟', d: 'نقول بوضوح إنه لا يوجد نص كافٍ، ولا نخمّن إجابة.' },
  { t: 'المحاكي', d: 'اختر مجالاً وامشِ في موقف خطوة بخطوة؛ النتيجة ملخص لاختياراتك مع المواد المرتبطة، وليست حكماً.', href: '#/simulator' },
  { t: 'التقارير', d: 'أنشئ معاينة لأي سؤال ونزّلها PDF أو اطبعها.', href: '#/reports' },
];

export function HowPage() {
  return (
    <Page>
      <PageHead eyebrow="كيف تعمل المنصة؟" title="كيف تعمل منصة قانونك ببساطة؟" icon="route">
        من سؤالك إلى النص الرسمي في ثماني خطوات، مع فصل واضح بين ما يكتبه النظام وما ورد في التشريع.
      </PageHead>
      <ol className="mt-10 relative border-s-2 border-cream-300 ms-5 space-y-8">
        {STEPS.map((s, i) => (
          <li key={s.t} className="ps-8 relative animate-rise" style={{ animationDelay: `${i * 0.04}s` }}>
            <span className="absolute -start-[21px] top-0 grid place-items-center w-10 h-10 rounded-full bg-forest-900 text-gold-300 ring-4 ring-cream-50">
              <Icon name={s.i} className="w-4 h-4" />
            </span>
            <p className="text-xs font-bold text-gold-600">الخطوة {(i + 1).toLocaleString('ar-JO')}</p>
            <h2 className="font-display font-semibold text-xl text-forest-900 mt-1">{s.t}</h2>
            <p className="mt-1 text-ink-500 leading-8">{s.d}</p>
          </li>
        ))}
      </ol>
      <h2 className="font-display font-semibold text-3xl text-forest-900 mt-16">أسئلة تهمك قبل البدء</h2>
      <div className="mt-6 grid md:grid-cols-2 xl:grid-cols-4 gap-4">
        {GUIDES.map((g) => (
          <div key={g.t} className="card p-5">
            <p className="font-semibold text-forest-900">{g.t}</p>
            <p className="mt-2 text-sm text-ink-500 leading-7">{g.d}</p>
            {g.href && <a className="mt-3 inline-flex items-center gap-1 text-sm font-semibold text-forest-700 hover:underline" href={g.href}>جرّبها <Icon name="arrow" className="w-4 h-4" /></a>}
          </div>
        ))}
      </div>
      <div className="mt-12 flex flex-wrap gap-3"><a className="btn-primary" href="#/assistant">ابدأ بسؤال</a><a className="btn-ghost" href="#/disclaimer">اقرأ إخلاء المسؤولية</a></div>
    </Page>
  );
}

const FAQ: { c: string; q: string; a: string }[] = [
  { c: 'المساعد', q: 'هل المساعد محامٍ؟', a: 'لا. هو أداة تعليمية تعرض نصوصاً تشريعية ذات صلة وقد تشرحها. لا يقدّم رأياً قانونياً في حالتك.' },
  { c: 'المساعد', q: 'لماذا تظهر أحياناً نصوص بلا شرح؟', a: 'عندما لا يكون نموذج الذكاء الاصطناعي مهيأً على الخادم أو لا يجتاز الشرح التحقق من الاستشهادات، نعرض النصوص الرسمية فقط ونوضح السبب.' },
  { c: 'المساعد', q: 'هل أستطيع طرح سؤال متابعة؟', a: 'نعم. اضغط أحد الأسئلة المقترحة أو اكتب سؤالاً جديداً في المحادثة نفسها.' },
  { c: 'المصادر', q: 'من أين تأتي النصوص؟', a: 'من وثائق PDF منشورة على مواقع رسمية أردنية. نحفظ الملف الأصلي وبصمته (sha256) وتاريخ استرجاعه.' },
  { c: 'المصادر', q: 'هل النص المعروض هو النص الساري حالياً؟', a: 'ليس بالضرورة. حالة السريان غير مؤكدة لمعظم التشريعات، وقد تكون هناك تعديلات لاحقة. تحقق دائماً من المصدر الرسمي.' },
  { c: 'الموثوقية', q: 'ما معنى "غير متحقق منه"؟', a: 'لم يقارن إنسان هذا النص المستخرج بالوثيقة الأصلية بعد. قد يحتوي أخطاء استخراج، خاصة في نصوص OCR.' },
  { c: 'الموثوقية', q: 'هل يعني رقم الاستشهاد أن الشرح صحيح؟', a: 'يعني أن الجملة مرتبطة بمادة مسترجعة فعلاً، لا أن المادة تؤدي حتماً إلى هذا الاستنتاج.' },
  { c: 'التغطية', q: 'هل كل القوانين الأردنية موجودة؟', a: 'لا. التغطية محدودة بما تم تنزيله واستخراجه.' },
  { c: 'الخصوصية', q: 'أين تُحفظ أسئلتي؟', a: 'سجل أسئلتك محفوظ في متصفحك فقط ويمكنك حذفه من صفحة أسئلتي السابقة. عند تفعيل الشرح بالذكاء الاصطناعي، يُرسَل السؤال والمقتطفات المسترجعة إلى مزوّد النموذج من الخادم.' },
  { c: 'التقارير', q: 'ماذا يحتوي تقرير PDF؟', a: 'السؤال، والمواد المسترجعة بنصها، ومصادرها ونسخها، وحالة التحقق، وحدود الإجابة.' },
  { c: 'المحاكي', q: 'هل نتيجة المحاكي حكم قانوني؟', a: 'لا. هي ملخص لاختياراتك مع المواد المرتبطة، لمساعدتك على فهم الموقف وما ينبغي السؤال عنه.' },
];

export function FaqPage() {
  const [q, setQ] = useState('');
  const list = FAQ.filter((f) => !q || f.q.includes(q) || f.a.includes(q) || f.c.includes(q));
  return (
    <Page>
      <PageHead eyebrow="الأسئلة الشائعة" title="إجابات واضحة عن المنصة." icon="info" />
      <div className="mt-8 max-w-xl"><SearchInput value={q} onChange={setQ} label="ابحث في الأسئلة" placeholder="ابحث: المصادر، الخصوصية، التقارير…" /></div>
      <div className="mt-6 space-y-3">
        {list.map((f) => (
          <details key={f.q} className="card p-5 group">
            <summary className="cursor-pointer list-none flex items-center justify-between gap-4 font-semibold text-forest-900">
              <span><span className="chip bg-cream-100 text-gold-600 me-2">{f.c}</span>{f.q}</span>
              <Icon name="back" className="w-4 h-4 transition group-open:-rotate-90 shrink-0" />
            </summary>
            <p className="mt-3 text-ink-700 leading-8">{f.a}</p>
          </details>
        ))}
        {!list.length && <EmptyState title="لا توجد أسئلة مطابقة">جرّب كلمة أخرى أو <a className="underline" href="#/assistant">اسأل المساعد</a>.</EmptyState>}
      </div>
    </Page>
  );
}

export function DisclaimerPage() {
  const items = [
    ['للتعليم والمعلومات فقط', 'المحتوى يساعدك على فهم التشريعات الأردنية بشكل عام، ولا يُعد استشارة قانونية ولا ينشئ علاقة محامٍ بموكل.'],
    ['لا يغني عن المحامي', 'لكل حالة وقائعها وتواريخها وأدلتها. للتصرف في حالتك راجع محامياً مرخصاً أو الجهة الرسمية المختصة.'],
    ['التغطية محدودة', 'قاعدة البيانات لا تضم كل التشريعات الأردنية، وقد تنقصها تعديلات أو أنظمة أو تعليمات ذات صلة.'],
    ['حدود الاستخراج والتعرف الضوئي', 'النصوص مستخرجة آلياً، وبعضها بالتعرف الضوئي على الحروف، وقد تحتوي أخطاء في الكلمات أو أرقام المواد. معظمها لم يراجعه إنسان بعد.'],
    ['تحقق من النص الساري', 'حالة السريان غير مؤكدة لمعظم التشريعات. تحقق دائماً من النسخة الرسمية الحالية لدى الجهة المختصة أو الجريدة الرسمية.'],
    ['لا نتائج مضمونة', 'لا يتنبأ أي جزء من المنصة، بما فيه المحاكي والشرح المولّد، بنتيجة أي نزاع أو قرار.'],
  ];
  return (
    <Page>
      <PageHead eyebrow="إخلاء المسؤولية" title="اقرأ هذا قبل الاعتماد على أي نتيجة." icon="shield" />
      <div className="mt-8 grid md:grid-cols-2 gap-4">
        {items.map(([t, d], i) => (
          <div key={t} className="card p-6">
            <span className="font-display text-3xl text-gold-400">{(i + 1).toLocaleString('ar-JO')}</span>
            <h2 className="mt-2 font-semibold text-lg text-forest-900">{t}</h2>
            <p className="mt-2 text-ink-700 leading-8">{d}</p>
          </div>
        ))}
      </div>
    </Page>
  );
}

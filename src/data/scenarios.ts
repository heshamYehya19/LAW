import type { TopicId } from './topics';

export type Mood = 'neutral' | 'worried' | 'happy' | 'firm';
export type Setting = 'office' | 'home' | 'shop' | 'desk';
export type Prop = 'letter' | 'contract' | 'receipt' | 'key' | 'clock' | 'box' | 'scale' | null;

export interface SceneSpec {
  setting: Setting;
  left: { name: string; mood: Mood; tone: 'green' | 'gold' | 'clay' };
  right: { name: string; mood: Mood; tone: 'green' | 'gold' | 'clay' };
  prop: Prop;
  bubble?: string;
}

export interface Choice {
  label: string;
  /** ماذا يعني هذا الخيار تعليمياً */
  meaning: string;
  verdict: 'good' | 'caution' | 'risk';
  scene: Partial<SceneSpec>;
}

export interface Step {
  title: string;
  narrative: string;
  scene: SceneSpec;
  question: string;
  choices: Choice[];
}

export interface Scenario {
  topic: TopicId;
  title: string;
  hero: string;
  steps: Step[];
}

export const SCENARIOS: Record<TopicId, Scenario> = {
  labor: {
    topic: 'labor',
    title: 'سامي وصباح الأحد',
    hero: 'سامي يعمل محاسباً منذ ثلاث سنوات بعقد غير محدد المدة.',
    steps: [
      {
        title: 'المفاجأة',
        narrative: 'يدخل سامي المكتب صباحاً، فيخبره المدير شفهياً: "من بكرة ما في داعي تيجي."',
        scene: {
          setting: 'office',
          left: { name: 'سامي', mood: 'worried', tone: 'green' },
          right: { name: 'المدير', mood: 'firm', tone: 'clay' },
          prop: null,
          bubble: 'من بكرة ما في داعي تيجي',
        },
        question: 'ماذا يفعل سامي أولاً؟',
        choices: [
          {
            label: 'يطلب قرار الإنهاء مكتوباً ومؤرخاً',
            meaning: 'خطوة ذكية: الإشعار المكتوب يحدد تاريخ الإنهاء وسببه، وهو أساس أي مطالبة لاحقة ببدل الإشعار أو التعويض.',
            verdict: 'good',
            scene: { prop: 'letter', bubble: 'ممكن القرار مكتوب لو سمحت؟', left: { name: 'سامي', mood: 'firm', tone: 'green' } },
          },
          {
            label: 'يغادر غاضباً دون أن يطلب شيئاً',
            meaning: 'مفهوم إنسانياً، لكنه يُضعف موقفه: بلا وثيقة قد يصعب لاحقاً إثبات من أنهى العقد ومتى.',
            verdict: 'risk',
            scene: { bubble: '...', left: { name: 'سامي', mood: 'worried', tone: 'green' } },
          },
          {
            label: 'يوقّع فوراً على ورقة "استقالة" قُدمت له',
            meaning: 'خطر كبير: توقيع الاستقالة قد يُفهم أنه هو من أنهى العقد بإرادته، فيفقد بعض الحقوق المرتبطة بالفصل.',
            verdict: 'risk',
            scene: { prop: 'contract', bubble: 'وقّع هون بس', right: { name: 'المدير', mood: 'happy', tone: 'clay' } },
          },
        ],
      },
      {
        title: 'السبب',
        narrative: 'في الرسالة المكتوبة، السبب المذكور: "إعادة هيكلة". لم يرتكب سامي أي مخالفة، ولم يُعطَ أي إنذار سابق.',
        scene: {
          setting: 'desk',
          left: { name: 'سامي', mood: 'neutral', tone: 'green' },
          right: { name: 'صديقته المحامية', mood: 'neutral', tone: 'gold' },
          prop: 'letter',
          bubble: 'إعادة هيكلة؟',
        },
        question: 'كيف يفهم سامي وضعه؟',
        choices: [
          {
            label: 'يقارن السبب بحالات الفصل دون إشعار في القانون',
            meaning: 'صحيح: القانون يحدد حالات معينة فقط يجوز فيها الفصل دون إشعار. إن لم يكن السبب ضمنها فالإشعار أو بدله واجب.',
            verdict: 'good',
            scene: { prop: 'scale', bubble: 'خلّينا نشوف النص', right: { name: 'صديقته المحامية', mood: 'happy', tone: 'gold' } },
          },
          {
            label: 'يفترض أن صاحب العمل حرّ تماماً في قراره',
            meaning: 'غير دقيق: لصاحب العمل إنهاء العقد، لكن ضمن شروط وإجراءات يحددها القانون، وإلا ترتبت عليه التزامات.',
            verdict: 'caution',
            scene: { bubble: 'يمكن ما إلي حق', left: { name: 'سامي', mood: 'worried', tone: 'green' } },
          },
        ],
      },
      {
        title: 'جمع الأدلة',
        narrative: 'قرر سامي أن يفهم حقوقه جيداً قبل أي خطوة.',
        scene: {
          setting: 'desk',
          left: { name: 'سامي', mood: 'firm', tone: 'green' },
          right: { name: 'صديقته المحامية', mood: 'neutral', tone: 'gold' },
          prop: 'box',
          bubble: 'شو بحتاج؟',
        },
        question: 'ما الذي يحتفظ به؟',
        choices: [
          {
            label: 'العقد + كشوف الرواتب + كشف الضمان الاجتماعي + رسالة الإنهاء',
            meaning: 'ممتاز: هذه الوثائق تثبت العلاقة العمالية ومدتها والأجر وتاريخ الإنهاء — وهي أساس حساب أي مستحقات.',
            verdict: 'good',
            scene: { prop: 'receipt', bubble: 'كل شي موثّق', left: { name: 'سامي', mood: 'happy', tone: 'green' } },
          },
          {
            label: 'لا شيء — "كل شي معروف"',
            meaning: 'ما هو معروف للجميع لا يعني أنه مُثبت أمام جهة رسمية. غياب الأدلة أكبر نقطة ضعف.',
            verdict: 'risk',
            scene: { prop: null, bubble: 'كل شي معروف...' },
          },
        ],
      },
      {
        title: 'الخطوة التالية',
        narrative: 'لدى سامي الآن صورة أوضح. الوقت عامل مهم لأن للمطالبات مدداً قانونية.',
        scene: {
          setting: 'office',
          left: { name: 'سامي', mood: 'firm', tone: 'green' },
          right: { name: 'موظف مديرية العمل', mood: 'neutral', tone: 'gold' },
          prop: 'clock',
          bubble: 'بدي أفهم حقوقي',
        },
        question: 'أين يتجه سامي؟',
        choices: [
          {
            label: 'يراجع مديرية العمل أو محامياً مختصاً سريعاً',
            meaning: 'الخيار الأسلم: الجهة المختصة أو المحامي يقيّم الحالة الفعلية، ويضمن عدم فوات المدد القانونية.',
            verdict: 'good',
            scene: { bubble: 'تمام، خلّينا نبدأ', right: { name: 'موظف مديرية العمل', mood: 'happy', tone: 'gold' } },
          },
          {
            label: 'ينتظر بضعة أشهر ليرى ما يحدث',
            meaning: 'قد يكون مكلفاً: بعض المطالبات تسقط إن لم تُرفع خلال مدة محددة من تاريخ الإنهاء.',
            verdict: 'caution',
            scene: { bubble: 'بستنى شوي', left: { name: 'سامي', mood: 'worried', tone: 'green' } },
          },
        ],
      },
    ],
  },
  rent: {
    topic: 'rent',
    title: 'ليلى والمفتاح',
    hero: 'ليلى تستأجر شقة في عمّان منذ سنتين بعقد مكتوب وتدفع الأجرة بانتظام.',
    steps: [
      {
        title: 'الطلب المفاجئ',
        narrative: 'يتصل المالك: "بدي البيت آخر الشهر، دبّري حالك."',
        scene: {
          setting: 'home',
          left: { name: 'ليلى', mood: 'worried', tone: 'gold' },
          right: { name: 'المالك', mood: 'firm', tone: 'clay' },
          prop: 'key',
          bubble: 'بدي البيت آخر الشهر',
        },
        question: 'ما أول ما تفعله ليلى؟',
        choices: [
          {
            label: 'تراجع عقد الإيجار: مدته وشروط إنهائه',
            meaning: 'البداية الصحيحة: العقد المكتوب ومدته وتاريخه يحددون الكثير من حقوقها والتزاماتها.',
            verdict: 'good',
            scene: { prop: 'contract', bubble: 'خلّيني أشوف العقد', left: { name: 'ليلى', mood: 'firm', tone: 'gold' } },
          },
          {
            label: 'تبدأ بتعبئة الأغراض فوراً',
            meaning: 'طلب شفهي من المالك لا يعني بالضرورة أن الإخلاء واجب. الإخلاء ينظمه القانون والعقد.',
            verdict: 'caution',
            scene: { prop: 'box', bubble: 'شكلي لازم أطلع' },
          },
        ],
      },
      {
        title: 'تغيير القفل',
        narrative: 'بعد أيام، تعود ليلى لتجد أن المالك يهدد بتغيير القفل وقطع الماء.',
        scene: {
          setting: 'home',
          left: { name: 'ليلى', mood: 'worried', tone: 'gold' },
          right: { name: 'المالك', mood: 'firm', tone: 'clay' },
          prop: 'key',
          bubble: 'رح أغيّر القفل',
        },
        question: 'كيف تفهم ليلى هذا التصرف؟',
        choices: [
          {
            label: 'الإخلاء لا يتم بالقوة بل عبر الجهات المختصة',
            meaning: 'صحيح: القانون يحدد أسباب الإخلاء وإجراءاته؛ والإخراج الذاتي بالقوة أو بقطع الخدمات قد يعرّض المالك للمساءلة.',
            verdict: 'good',
            scene: { prop: 'scale', bubble: 'في إجراءات قانونية', left: { name: 'ليلى', mood: 'firm', tone: 'gold' } },
          },
          {
            label: 'المالك صاحب البيت ويحق له ما يشاء',
            meaning: 'غير دقيق: الملكية لا تُلغي حقوق المستأجر الثابتة بالعقد والقانون.',
            verdict: 'risk',
            scene: { bubble: 'هو صاحب البيت...' },
          },
        ],
      },
      {
        title: 'الدليل',
        narrative: 'تريد ليلى أن تكون مستعدة لأي إجراء رسمي.',
        scene: {
          setting: 'desk',
          left: { name: 'ليلى', mood: 'neutral', tone: 'gold' },
          right: { name: 'جارتها', mood: 'neutral', tone: 'green' },
          prop: 'receipt',
          bubble: 'شو لازم أجهّز؟',
        },
        question: 'ماذا تجمع؟',
        choices: [
          {
            label: 'إيصالات الأجرة + العقد + أي رسالة أو إنذار من المالك',
            meaning: 'ممتاز: إيصالات الدفع تنفي سبب "عدم دفع الأجرة"، والعقد يحدد المدة، والرسائل توثّق ما جرى.',
            verdict: 'good',
            scene: { bubble: 'كل الإيصالات معي', left: { name: 'ليلى', mood: 'happy', tone: 'gold' } },
          },
          {
            label: 'تعتمد على ذاكرتها وشهادة الجيران',
            meaning: 'الشهادة قد تفيد، لكن الإيصالات المكتوبة أقوى بكثير في إثبات الدفع.',
            verdict: 'caution',
            scene: { bubble: 'الجيران بيعرفوا' },
          },
        ],
      },
    ],
  },
  consumer: {
    topic: 'consumer',
    title: 'عمر والغسالة',
    hero: 'اشترى عمر غسالة جديدة، وبعد أسبوع توقفت عن العمل.',
    steps: [
      {
        title: 'العطل',
        narrative: 'يعود عمر إلى المحل، فيقول البائع: "البضاعة المباعة لا ترد ولا تستبدل."',
        scene: {
          setting: 'shop',
          left: { name: 'عمر', mood: 'worried', tone: 'green' },
          right: { name: 'البائع', mood: 'firm', tone: 'clay' },
          prop: 'box',
          bubble: 'البضاعة المباعة لا ترد',
        },
        question: 'كيف يرد عمر؟',
        choices: [
          {
            label: 'يوضح أن العيب ظهر خلال أيام دون سوء استعمال',
            meaning: 'نقطة جوهرية: حق المستهلك يتعلق بعيب في السلعة نفسها، وليس بضرر ناتج عن سوء الاستعمال.',
            verdict: 'good',
            scene: { bubble: 'العيب من المصنع', left: { name: 'عمر', mood: 'firm', tone: 'green' } },
          },
          {
            label: 'يقتنع بالعبارة المكتوبة على الفاتورة ويغادر',
            meaning: 'عبارة "لا ترد ولا تستبدل" لا تلغي بالضرورة حقوق المستهلك التي يقررها القانون في حالة العيب.',
            verdict: 'risk',
            scene: { bubble: 'طيب...', left: { name: 'عمر', mood: 'worried', tone: 'green' } },
          },
        ],
      },
      {
        title: 'الإثبات',
        narrative: 'يطلب البائع "إثبات" أن الغسالة اشتُريت من عنده.',
        scene: {
          setting: 'shop',
          left: { name: 'عمر', mood: 'neutral', tone: 'green' },
          right: { name: 'البائع', mood: 'neutral', tone: 'clay' },
          prop: 'receipt',
          bubble: 'وين الفاتورة؟',
        },
        question: 'ماذا يقدم عمر؟',
        choices: [
          {
            label: 'الفاتورة وبطاقة الكفالة',
            meaning: 'هذا ما يثبت تاريخ الشراء ومصدره وشروط الكفالة — احتفظ بها دائماً.',
            verdict: 'good',
            scene: { bubble: 'تفضل الفاتورة', left: { name: 'عمر', mood: 'happy', tone: 'green' }, right: { name: 'البائع', mood: 'neutral', tone: 'clay' } },
          },
          {
            label: 'لا شيء — رمى الفاتورة',
            meaning: 'يصعّب الموقف كثيراً؛ قد يفيد كشف البطاقة البنكية كبديل جزئي للإثبات.',
            verdict: 'caution',
            scene: { prop: null, bubble: 'ما ظلّت معي' },
          },
        ],
      },
      {
        title: 'الشكوى',
        narrative: 'رفض البائع الحل. يفكّر عمر في خطوته الأخيرة.',
        scene: {
          setting: 'desk',
          left: { name: 'عمر', mood: 'firm', tone: 'green' },
          right: { name: 'موظف حماية المستهلك', mood: 'neutral', tone: 'gold' },
          prop: 'letter',
          bubble: 'بدي أقدم شكوى',
        },
        question: 'إلى أين يتجه؟',
        choices: [
          {
            label: 'يقدّم شكوى للجهة الرسمية المختصة بحماية المستهلك',
            meaning: 'خطوة مناسبة: الجهات الرسمية تتابع شكاوى المستهلكين، ويمكن أن تُحل المشكلة دون نزاع قضائي.',
            verdict: 'good',
            scene: { bubble: 'رح نتابعها', right: { name: 'موظف حماية المستهلك', mood: 'happy', tone: 'gold' } },
          },
          {
            label: 'ينشر عن المحل على وسائل التواصل بأسماء وإساءات',
            meaning: 'حذار: التشهير والإساءة قد يعرّضانك أنت للمساءلة، حتى لو كان معك حق في الأصل.',
            verdict: 'risk',
            scene: { bubble: 'رح أفضحهم!', left: { name: 'عمر', mood: 'firm', tone: 'green' } },
          },
        ],
      },
    ],
  },
  contracts: {
    topic: 'contracts',
    title: 'رنا والشراكة',
    hero: 'عرض صديق على رنا شراكة في مشروع قهوة صغير، وقدّم لها ورقة للتوقيع.',
    steps: [
      {
        title: 'الورقة',
        narrative: 'يقول الصديق: "وقّعي هون بسرعة، شكليات بس."',
        scene: {
          setting: 'desk',
          left: { name: 'رنا', mood: 'neutral', tone: 'gold' },
          right: { name: 'الشريك', mood: 'happy', tone: 'clay' },
          prop: 'contract',
          bubble: 'شكليات بس',
        },
        question: 'ماذا تفعل رنا؟',
        choices: [
          {
            label: 'تقرأ كل بند وتأخذ نسخة قبل التوقيع',
            meaning: 'صحيح: التوقيع دليل قوي على الموافقة على كل البنود. لا يوجد "شكليات" في العقد.',
            verdict: 'good',
            scene: { bubble: 'بدي أقرأها أول', left: { name: 'رنا', mood: 'firm', tone: 'gold' } },
          },
          {
            label: 'توقّع ثقةً بالصديق',
            meaning: 'الثقة جميلة، لكن العقد يُلزم بما فيه لا بما قيل شفهياً. قد تلتزم ببنود لم تقرأها.',
            verdict: 'risk',
            scene: { bubble: 'تمام، وقّعت', left: { name: 'رنا', mood: 'happy', tone: 'gold' } },
          },
        ],
      },
      {
        title: 'البند الغامض',
        narrative: 'في العقد بند: "يتحمل الطرف الثاني أي خسائر." رنا هي الطرف الثاني.',
        scene: {
          setting: 'desk',
          left: { name: 'رنا', mood: 'worried', tone: 'gold' },
          right: { name: 'الشريك', mood: 'neutral', tone: 'clay' },
          prop: 'contract',
          bubble: 'أي خسائر؟!',
        },
        question: 'كيف تتعامل مع البند؟',
        choices: [
          {
            label: 'تطلب تعديله كتابةً قبل التوقيع',
            meaning: 'العقد يقوم على توافق الإرادتين؛ ما دام لم يُوقّع، يمكن التفاوض وتعديل البنود بوضوح.',
            verdict: 'good',
            scene: { bubble: 'نعدّلها: الخسائر مناصفة', left: { name: 'رنا', mood: 'firm', tone: 'gold' }, right: { name: 'الشريك', mood: 'neutral', tone: 'clay' } },
          },
          {
            label: 'تكتفي بوعد شفهي "ما رح يصير إشي"',
            meaning: 'الوعد الشفهي المخالف لنص مكتوب يصعب إثباته؛ النص المكتوب هو الأقوى عادة.',
            verdict: 'caution',
            scene: { bubble: 'ما رح يصير إشي' },
          },
        ],
      },
      {
        title: 'النسخة النهائية',
        narrative: 'اتفقا على الصيغة الجديدة.',
        scene: {
          setting: 'desk',
          left: { name: 'رنا', mood: 'happy', tone: 'gold' },
          right: { name: 'الشريك', mood: 'happy', tone: 'clay' },
          prop: 'scale',
          bubble: 'اتفقنا',
        },
        question: 'ما الخطوة الأخيرة؟',
        choices: [
          {
            label: 'نسختان موقعتان ومؤرختان، لكل طرف نسخة',
            meaning: 'ممتاز: نسخة لكل طرف تمنع الخلاف حول "ما الذي وقّعنا عليه".',
            verdict: 'good',
            scene: { prop: 'contract', bubble: 'نسخة إلك ونسخة إلي' },
          },
          {
            label: 'نسخة واحدة يحتفظ بها الشريك',
            meaning: 'يضعف موقف رنا عند أي نزاع؛ احتفظي دائماً بنسخة موقعة.',
            verdict: 'caution',
            scene: { bubble: 'خلّيها معي' },
          },
        ],
      },
    ],
  },
};

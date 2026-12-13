import type { StoryDefinition } from './engine';
/** All people, transactions and evidence below are fictional. No legal rule is asserted. */
export const pilotStory:StoryDefinition={id:'delivery-pilot',version:1,title:'الطلبية التي لم تكتمل',subtitle:'قصة استهلاكية تجريبية تحتاج مراجعة قانونية',start:'opening',
 characters:{
  buyer:{id:'buyer',name:'هالة',role:'المشترية في القصة',fictional:true},
  seller:{id:'seller',name:'رامي',role:'ممثل المتجر',fictional:true},
  courier:{id:'courier',name:'سليم',role:'مندوب توصيل',fictional:true},
  guide:{id:'guide',name:'ملاحظة تعليمية',role:'ملاحظة من المحاكاة',fictional:false},
 },
 report:{uncertainties:['ما الذي اتفق عليه الطرفان بالضبط؟','هل حالة السلعة والوثائق مؤكدتان من مصادر مستقلة؟'],discuss:['الفاتورة','تفاصيل الطلب','المراسلات','أي صور أو سجل تسليم']},
 documents:{
  receipt:{id:'receipt',title:'ملخص الطلب',from:'المتجر إلى هالة',date:'السبت',body:'طلب خيالي لسماعات وتوصيل إلى المنزل، مع رقم طلب افتراضي.',caveat:'لا يثبت هذا الملخص وحده حالة السلعة عند التسليم.'},
  message:{id:'message',title:'رسالة المتجر',from:'رامي إلى هالة',date:'الأحد',body:'وصلتنا ملاحظتك. نريد الاطلاع على صور العبوة وما كان في الطلب قبل مناقشة الحل.',caveat:'مراسلة خيالية؛ ليست إقراراً بمسؤولية.'},
  call:{id:'call',title:'ملاحظة المكالمة',from:'هالة',date:'الأحد',body:'تحدثت مع المتجر هاتفياً. فهمت أنهم يريدون معلومات إضافية، لكن لم يتم الاتفاق على حل.',caveat:'تذكر خيالي للمكالمة وليس تسجيلاً مستقلاً.'},
  photos:{id:'photos',title:'وصف صور العبوة',from:'هالة',date:'الاثنين',body:'صور خيالية توضح العبوة من الخارج ومحتوياتها عند فتحها.',caveat:'لا يمكن افتراض وقت التصوير أو سبب الحالة دون تحقق.'},
  order:{id:'order',title:'تفاصيل الطلب',from:'سجل المتجر',date:'الاثنين',body:'سجل خيالي يصف الصنف المطلوب وموعد إرسال الطلب.',caveat:'يحتاج السجل إلى مطابقة الفاتورة والسلعة الفعلية.'},
  courier_note:{id:'courier_note',title:'رسالة مندوب التوصيل',from:'سليم',date:'الاثنين',body:'سلمت العبوة كما استلمتها. لم أفحص محتوياتها.',caveat:'رواية خيالية محدودة ولا تحدد ما حدث قبل التسليم.'},
  notes:{id:'notes',title:'مقارنة الملاحظات',from:'هالة',date:'الاثنين',body:'قائمة خيالية تجمع الاختلاف بين وصف الطلب وما وجدته هالة داخل العبوة.',caveat:'القائمة تحتاج إلى مقارنة مستقلة بالمستندات.'},
 },
 scenes:{
  opening:{id:'opening',chapter:'المشهد ١ / وصول الطلب',title:'محتويات مختلفة',narrator:'تصل طلبية هالة وتلاحظ أن المحتويات تبدو مختلفة عما تذكرته من وصف الطلب.',speaker:'buyer',dialogue:'أريد أن أفهم ما حدث قبل أن أستنتج من المسؤول.',facts:['هالة تقول إن المحتويات بدت مختلفة.'],documents:['receipt'],questions:['ما الوصف الذي تأكد عند الشراء؟'],choices:[{id:'write',label:'أرسل للمتجر رسالة مكتوبة',next:'written'},{id:'call',label:'أتصل بالمتجر وأدوّن الحديث',next:'phone'}]},
  written:{id:'written',chapter:'المشهد ٢ / المراسلة',title:'المتجر يطلب تفاصيل',narrator:'يرد رامي بأنه يحتاج إلى معلومات إضافية قبل مناقشة الموقف.',speaker:'seller',dialogue:'أرسلوا لنا تفاصيل الطلب وصور العبوة لنفهم المشكلة.',facts:['طلب المتجر معلومات إضافية.'],documents:['message'],choices:[{id:'photos',label:'أفحص وصف صور العبوة',next:'photos'},{id:'order',label:'أقارن تفاصيل الطلب',next:'order'}]},
  phone:{id:'phone',chapter:'المشهد ٢ / المكالمة',title:'حديث دون اتفاق',narrator:'تدوّن هالة ما تتذكره من المكالمة، ولم يتفق الطرفان على حل.',speaker:'buyer',dialogue:'سأراجع التفاصيل قبل إرسال أي استنتاج.',facts:['لم يتأكد وجود اتفاق بعد المكالمة.'],documents:['call'],choices:[{id:'courier',label:'أسأل مندوب التوصيل عما شاهده',next:'courier'},{id:'notes',label:'أرتب الاختلافات في قائمة',next:'notes'}]},
  photos:{id:'photos',chapter:'المشهد ٣ / الصور',title:'صورة تحتاج سياقاً',narrator:'تظهر صور خيالية للعبوة، لكنها لا تحدد وحدها ما حدث قبل التصوير.',speaker:'buyer',dialogue:'أحتاج إلى تأكيد متى التُقطت الصور ومقارنتها بالطلب.',facts:['الصور لا تثبت توقيت الحالة وحدها.'],documents:['photos'],takeaway:'الصور تحتاج إلى سياق ومقارنة.',uncertainties:['وقت التصوير'],choices:[{id:'end',label:'عرض تقرير التعلم',next:'ending'}]},
  order:{id:'order',chapter:'المشهد ٣ / الطلب',title:'وصف قابل للمقارنة',narrator:'يساعد السجل الخيالي على مقارنة وصف الطلب بالفاتورة والسلعة.',speaker:'seller',dialogue:'هذا ما يظهر في سجل الطلب، وتحتاج بقية التفاصيل للمراجعة.',facts:['يوجد سجل طلب خيالي للمقارنة.'],documents:['order'],takeaway:'وصف الطلب لا يحسم حالة السلعة وحده.',uncertainties:['مطابقة السجل للفواتير'],choices:[{id:'end',label:'عرض تقرير التعلم',next:'ending'}]},
  courier:{id:'courier',chapter:'المشهد ٣ / المندوب',title:'شهادة محدودة',narrator:'يصف سليم مرحلة التسليم فقط ولم يشاهد محتويات العبوة.',speaker:'courier',dialogue:'لم أفتح العبوة، وأعرف فقط ما حدث عند التسليم.',facts:['المندوب لم يفحص المحتويات.'],documents:['courier_note'],takeaway:'منظور المندوب يقتصر على ما شاهده.',uncertainties:['ما حدث قبل التسليم'],choices:[{id:'end',label:'عرض تقرير التعلم',next:'ending'}]},
  notes:{id:'notes',chapter:'المشهد ٣ / المقارنة',title:'أسئلة محددة',narrator:'ترتب هالة الاختلافات في قائمة استعداداً لمقارنتها بالمستندات.',speaker:'buyer',dialogue:'هذه نقاط للمراجعة وليست نتيجة نهائية.',facts:['القائمة تعكس ملاحظات هالة فقط.'],documents:['notes'],takeaway:'القائمة تساعد في تنظيم الأسئلة ولا تحسم المسؤولية.',uncertainties:['صحة الملاحظات بعد المقارنة'],choices:[{id:'end',label:'عرض تقرير التعلم',next:'ending'}]},
  ending:{id:'ending',chapter:'الخلاصة / تقرير التعلم',title:'ما الذي يحتاج للتحقق؟',narrator:'هذه قصة تعليمية تجريبية. لا تحسم الوقائع أو أي حق قانوني.',speaker:'guide',dialogue:'ناقش المستندات الفعلية مع مختص عند الحاجة.',facts:[],documents:[],choices:[],ending:true},
 }};

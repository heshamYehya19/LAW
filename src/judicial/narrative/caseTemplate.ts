import type { StoryDefinition } from './engine';

/** Authoring scaffold only: replace the example content and complete legal review before publishing. */
export function createCaseTemplate(id:string):StoryDefinition {
  return {id,version:1,title:'قصة للتأليف',subtitle:'مثال غير منشور',start:'opening',characters:{'شخصية خيالية':{id:'شخصية خيالية',name:'شخصية خيالية',role:'مثال',fictional:true},'ملاحظة تعليمية':{id:'ملاحظة تعليمية',name:'ملاحظة تعليمية',role:'ملاحظة',fictional:false}},report:{uncertainties:['واقعة تحتاج إلى مراجعة'],discuss:['مستند قد يفيد المختص']},
    documents:{sample:{id:'sample',title:'مستند خيالي',from:'شخصية خيالية',date:'تاريخ افتراضي',body:'محتوى افتراضي للتوضيح.',caveat:'هذا مثال ولا يثبت واقعة.'}},
    scenes:{opening:{id:'opening',chapter:'بداية افتراضية',title:'افتتاح القصة',narrator:'مشهد خيالي يحتاج إلى استكمال.',speaker:'شخصية خيالية',dialogue:'حوار افتراضي.',facts:['واقعة خيالية'],documents:['sample'],choices:[{id:'inspect',label:'متابعة التحقيق',next:'ending'}]},
      ending:{id:'ending',chapter:'تقرير تعليمي',title:'نهاية القصة',narrator:'لا يمثل هذا حكماً.',speaker:'ملاحظة تعليمية',dialogue:'راجع مختصاً.',facts:[],documents:[],choices:[],ending:true}}};
}

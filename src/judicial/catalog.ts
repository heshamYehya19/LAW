import type { CaseFile } from './types';
export const CATALOG = [
  {id:'labor', label:'العمل', title:'الإجازة المؤجلة', icon:'◈'},
  {id:'rent', label:'الإيجار', title:'إشعار على الباب', icon:'⌂'},
  {id:'civil', label:'مدني', title:'مبلغ محل خلاف', icon:'◉'},
  {id:'criminal', label:'جزائي', title:'واقعة متنازع عليها', icon:'§'},
  {id:'family', label:'أحوال شخصية', title:'مسألة نفقة', icon:'◇'},
  {id:'admin', label:'إداري', title:'قرار من جهة عامة', icon:'▤'},
  {id:'commercial', label:'تجاري', title:'فاتورة بين شركتين', icon:'▦'},
] as const;
export type CaseId = typeof CATALOG[number]['id'];
const loaders:Record<CaseId, () => Promise<{default: CaseFile}>> = {
  labor:()=>import('./cases/labor'), rent:()=>import('./cases/rent'), civil:()=>import('./cases/civil'),
  criminal:()=>import('./cases/criminal'), family:()=>import('./cases/family'), admin:()=>import('./cases/admin'), commercial:()=>import('./cases/commercial'),
};
const cache = new Map<CaseId, CaseFile>();
export async function loadCase(id:CaseId):Promise<CaseFile> {
  const prior=cache.get(id); if(prior) return prior;
  const result=(await loaders[id]()).default; cache.set(id,result); return result;
}

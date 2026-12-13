export type Court = 'regular' | 'criminal' | 'sharia' | 'administrative';
export interface CaseFile {
  id: string; title: string; subtitle: string; setting: string; issue: string;
  parties: { name: string; role: string }[]; events: { time: string; description: string }[];
  documents: { title: string; content: string; limitation: string }[];
  court: Court; courtExplanation: string; appeal: string; query: string;
  decisions: { prompt: string; options: { label: string; consequence: string }[] }[];
  source: { label: string; url: string };
}
export const COURTS: { id: Court; label: string; description: string }[] = [
  { id: 'regular', label: 'القضاء النظامي الحقوقي', description: 'النزاعات المدنية والتجارية وغيرها بحسب الاختصاص' },
  { id: 'criminal', label: 'المسار الجزائي', description: 'النيابة والقضاء الجزائي بحسب طبيعة الواقعة' },
  { id: 'sharia', label: 'القضاء الشرعي', description: 'الأحوال الشخصية للمسلمين ضمن الاختصاص القانوني' },
  { id: 'administrative', label: 'القضاء الإداري', description: 'الطعون الإدارية ضمن اختصاصه القانوني' },
];

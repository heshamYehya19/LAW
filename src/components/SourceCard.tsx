import { useState } from 'react';
import { METHOD_LABEL, STATUS_LABEL, TYPE_LABEL, isVerifiedHit, originalUrl, type Hit } from '../lib/api';
import { Icon } from './Icon';

export function StatusBadge({ hit }: { hit: Hit }) {
  if (isVerifiedHit(hit)) {
    return <span className="chip bg-forest-100 text-forest-800"><Icon name="check" className="w-3.5 h-3.5" /> موثّق بمراجعة بشرية</span>;
  }
  const ocr = hit.article.method === 'ocr';
  return (
    <span className="chip bg-gold-300/30 text-gold-600 border border-gold-300" title="لم يراجع إنسان هذا النص مقابل الوثيقة الأصلية بعد">
      <Icon name="alert" className="w-3.5 h-3.5" /> {ocr ? 'OCR · يحتاج التحقق' : 'غير متحقق منه · يحتاج التحقق'}
    </span>
  );
}

const fmtDate = (iso: string) => {
  try { return new Date(iso).toLocaleDateString('ar-JO', { year: 'numeric', month: 'long', day: 'numeric' }); } catch { return iso; }
};

export function legCitation(h: Hit) {
  const l = h.legislation;
  return `${l.title}${l.number && l.year && !l.title.includes(String(l.number)) ? ` رقم (${l.number}) لسنة ${l.year}` : ''}`;
}

export function SourceCard({ hit, index }: { hit: Hit; index?: number }) {
  const [open, setOpen] = useState(false);
  const a = hit.article;
  const long = a.text.length > 900;
  const pages = a.pageFrom === a.pageTo ? `صفحة ${a.pageFrom}` : `الصفحات ${a.pageFrom}–${a.pageTo}`;
  return (
    <article className="card overflow-hidden animate-rise" data-evidence={hit.id}>
      <header className="flex flex-wrap items-start justify-between gap-3 p-5 sm:p-6 border-b border-cream-200 bg-cream-50/60">
        <div className="min-w-0">
          <p className="eyebrow">{index !== undefined ? `الدليل ${index + 1}` : 'نص تشريعي'} · {TYPE_LABEL[hit.legislation.type] ?? 'تشريع'}</p>
          <h3 className="mt-1 text-lg font-bold text-forest-900">{legCitation(hit)}</h3>
          <p className="mt-1 text-sm text-ink-700"><span className="font-semibold text-forest-800">{a.label}</span> · {pages} من الوثيقة الأصلية</p>
        </div>
        <StatusBadge hit={hit} />
      </header>

      <div className="p-5 sm:p-6 grid gap-5">
        <section>
          <h4 className="text-xs font-bold text-ink-500 mb-2 flex items-center gap-2"><Icon name="book" className="w-4 h-4" /> النص كما استُخرج من الوثيقة الرسمية (دون تعديل)</h4>
          <blockquote className={`legal-text whitespace-pre-line border-r-4 border-gold-400 bg-cream-50 rounded-l-xl p-4 !text-[17px] !leading-[2] ${long && !open ? 'max-h-72 overflow-hidden relative' : ''}`}>
            {a.text}
            {long && !open && <span className="absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-cream-50" />}
          </blockquote>
          {long && <button className="mt-2 text-sm font-semibold text-forest-800 underline decoration-gold-400 underline-offset-4" onClick={() => setOpen((o) => !o)}>{open ? 'عرض أقل' : 'عرض النص كاملاً'}</button>}
          {a.method !== 'pdf_text' && (
            <p className="mt-2 text-xs text-gold-600 leading-6">
              {a.method === 'ocr'
                ? 'هذا النص ناتج عن التعرّف الضوئي على صور الصفحات، وقد يحتوي أخطاء في الكلمات أو الأرقام. راجع الأصل قبل الاعتماد عليه.'
                : 'كانت أسطر هذه الوثيقة مخزّنة بترتيب العرض؛ أعدنا ترتيب الكلمات آلياً إلى ترتيب القراءة دون تغيير أي كلمة.'}
            </p>
          )}
        </section>

        <dl className="grid sm:grid-cols-2 gap-3 text-sm">
          <div className="rounded-xl bg-cream-100 p-3">
            <dt className="text-xs text-ink-500 mb-1">المصدر الرسمي</dt>
            <dd className="grid gap-1">
              <a href={hit.document.url} target="_blank" rel="noreferrer" className="text-forest-800 font-semibold underline decoration-gold-400 underline-offset-4 hover:text-forest-600 inline-flex items-start gap-1 break-all">
                <Icon name="link" className="w-4 h-4 mt-0.5 shrink-0" /> الوثيقة على موقع {hit.document.sourceName}
              </a>
              <a href={originalUrl(hit.document.versionId)} target="_blank" rel="noreferrer" className="text-xs text-forest-800 underline underline-offset-4">النسخة المحفوظة لدينا من الملف الأصلي</a>
            </dd>
          </div>
          <div className="rounded-xl bg-cream-100 p-3">
            <dt className="text-xs text-ink-500 mb-1">نسخة الوثيقة</dt>
            <dd className="text-ink-700">النسخة {hit.document.versionNo} · استُرجعت {fmtDate(hit.document.retrievedAt)}</dd>
            <dd className="text-[11px] text-ink-500 mt-1 font-mono" dir="ltr">sha256 {hit.document.sha256.slice(0, 16)}…</dd>
          </div>
          <div className="rounded-xl bg-cream-100 p-3">
            <dt className="text-xs text-ink-500 mb-1">طريقة الاستخراج</dt>
            <dd className="text-ink-700">{METHOD_LABEL[a.method] ?? a.method}{a.confidence != null && <> · ثقة تقديرية {Math.round(a.confidence * 100)}%</>}</dd>
          </div>
          <div className="rounded-xl bg-cream-100 p-3">
            <dt className="text-xs text-ink-500 mb-1">حالة التحقق</dt>
            <dd className="font-semibold text-forest-900">
              {isVerifiedHit(hit) ? `تحقق منه ${a.verifiedBy} في ${fmtDate(a.verifiedAt!)}` : 'لم يتحقق منه إنسان مقابل الأصل بعد'}
            </dd>
          </div>
          <div className="rounded-xl bg-cream-100 p-3 sm:col-span-2">
            <dt className="text-xs text-ink-500 mb-1">حالة التشريع</dt>
            <dd className="text-ink-700 leading-7">
              <strong className="text-forest-900">{STATUS_LABEL[hit.legislation.status] ?? hit.legislation.status}.</strong> {hit.legislation.consolidationNote}
              {hit.legislation.publicationDate && <> · منشور في الجريدة الرسمية رقم {hit.legislation.gazetteNumber} بتاريخ {hit.legislation.publicationDate} (مستخرج من نص الوثيقة)</>}
            </dd>
          </div>
        </dl>
      </div>
    </article>
  );
}

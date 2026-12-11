import type { Answer } from './match';
import type { SimulationSummary } from '../components/Simulation';
import { METHOD_LABEL, STATUS_LABEL, TYPE_LABEL, isVerifiedHit } from './api';
import { evidenceCaveats } from './match';
import { legCitation } from '../components/SourceCard';

const ESC: Record<string, string> = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ESC[c]);

const REPORT_CSS = `
.report{font-family:'IBM Plex Sans Arabic',sans-serif;color:#1b1e19;background:#fff;width:720px;padding:36px 40px;font-size:13px;line-height:1.95;box-sizing:border-box}
.report *{letter-spacing:0!important}
.brand{display:flex;justify-content:space-between;align-items:center;border-bottom:3px solid #113823;padding-bottom:14px}
.brand h1{font-family:Amiri,serif;font-size:28px;margin:0;color:#113823}
.brand .en{font-size:10px;color:#946f2a;font-weight:700}
.gold{height:3px;background:#cfa95a;width:90px;margin-top:4px}
.report h2{font-family:Amiri,serif;font-size:20px;color:#113823;margin:22px 0 6px;border-right:4px solid #cfa95a;padding-right:10px}
.q{background:#f8f3e8;border-radius:10px;padding:12px 14px;font-size:15px;font-weight:600}
.muted{color:#5b5f58;font-size:12px}
.rec{border:1px solid #efe6d2;border-radius:12px;padding:14px;margin:10px 0;page-break-inside:avoid}
.rec-h{display:flex;justify-content:space-between;gap:10px;align-items:flex-start}
.badge{font-size:10px;font-weight:700;border-radius:20px;padding:2px 10px;white-space:nowrap}
.badge.demo{background:#f6ecd5;color:#946f2a;border:1px solid #e2c78b}.badge.ok{background:#d5e7db;color:#113823}
.lbl{font-size:11px;font-weight:700;color:#5b5f58;margin:12px 0 6px;line-height:1.6}
.quote{font-family:Amiri,serif;font-size:15px;background:#fdfbf6;border-right:3px solid #cfa95a;padding:8px 12px}
.missing{border:1px dashed #cfa95a;border-radius:8px;padding:8px 12px;background:#fbf6ea;font-size:12px}
.report table{width:100%;border-collapse:collapse;margin-top:8px;font-size:12px}.report td{border-top:1px solid #efe6d2;padding:6px 4px;vertical-align:top}
.report td.k{width:130px;color:#5b5f58;font-weight:600}.url{font-size:10px;color:#1f5a3a;word-break:break-all}
.report ul,.report ol{margin:4px 0;padding-right:20px}.report li{margin:3px 0}
.disc{margin-top:22px;border:1px solid #e2c78b;background:#fbf6ea;border-radius:10px;padding:12px 14px;font-size:12px;page-break-inside:avoid}
.foot{margin-top:18px;font-size:10px;color:#5b5f58;display:flex;justify-content:space-between}
.sim li{page-break-inside:avoid}
`;

export function buildReportHtml(a: Answer, sim: SimulationSummary | null): string {
  const date = new Date().toLocaleDateString('ar-JO', { year: 'numeric', month: 'long', day: 'numeric' });
  const recs = a.hits
    .map((h) => {
      const v = isVerifiedHit(h);
      const pages = h.article.pageFrom === h.article.pageTo ? `صفحة ${h.article.pageFrom}` : `الصفحات ${h.article.pageFrom}–${h.article.pageTo}`;
      let url = h.document.url;
      try { url = decodeURI(url); } catch { /* keep raw */ }
      return `
      <div class="rec">
        <div class="rec-h"><div><b>${esc(legCitation(h))}</b><div class="muted">${esc(h.article.label)} · ${esc(pages)} · ${esc(TYPE_LABEL[h.legislation.type] ?? '')}</div></div>
          <span class="badge ${v ? 'ok' : 'demo'}">${v ? 'موثّق بمراجعة بشرية' : h.article.method === 'ocr' ? 'OCR · يحتاج التحقق' : 'غير متحقق منه'}</span></div>
        <div class="lbl">النص كما استُخرج من الوثيقة الرسمية</div>
        <div class="quote">${esc(h.article.text.length > 1800 ? h.article.text.slice(0, 1800) + ' …[مقتطع، راجع الأصل]' : h.article.text)}</div>
        <table><tr><td class="k">المصدر الرسمي</td><td>${esc(h.document.sourceName)}<br/><span class="url" dir="ltr">${esc(url)}</span></td></tr>
        <tr><td class="k">نسخة الوثيقة</td><td>النسخة ${h.document.versionNo} · استُرجعت ${esc(h.document.retrievedAt.slice(0, 10))} · sha256 ${esc(h.document.sha256.slice(0, 16))}</td></tr>
        <tr><td class="k">طريقة الاستخراج</td><td>${esc(METHOD_LABEL[h.article.method] ?? h.article.method)}${h.article.confidence != null ? ` · ثقة تقديرية ${Math.round(h.article.confidence * 100)}%` : ''}</td></tr>
        <tr><td class="k">التحقق</td><td>${v ? `تحقق منه ${esc(h.article.verifiedBy ?? '')} في ${esc((h.article.verifiedAt ?? '').slice(0, 10))}` : 'لم يتحقق منه إنسان مقابل الأصل بعد'}</td></tr>
        <tr><td class="k">حالة التشريع</td><td>${esc(STATUS_LABEL[h.legislation.status] ?? h.legislation.status)}. ${esc(h.legislation.consolidationNote ?? '')}</td></tr></table>
      </div>`;
    })
    .join('');

  const found = a.hits.length
    ? `<p>وجدنا ${a.hits.length} ${a.hits.length === 1 ? 'نصاً' : 'نصوص'} في قاعدة التشريعات تتضمن كلمات من سؤالك. لم نُنشئ أي شرح بالذكاء الاصطناعي؛ اقرأ النصوص أدناه كما وردت.</p>`
    : '<p>لا يوجد نص مطابق بما يكفي في قاعدة البيانات الحالية.</p>';
  const conditions = evidenceCaveats(a.hits).map((c) => `<li>${esc(c)}</li>`).join('');
  const simHtml =
    sim && sim.lines.length
      ? `<ol class="sim">${sim.lines.map((l) => `<li><b>${esc(l.step)}:</b> ${esc(l.choice)}<div class="muted">${esc(l.meaning)}</div></li>`).join('')}</ol>`
      : '<p class="muted">لم تُستكمل أي مرحلة من المحاكاة التفاعلية قبل إنشاء التقرير.</p>';

  return `
  <div class="report" dir="rtl" lang="ar">
    <style>${REPORT_CSS}</style>
    <div class="brand"><div><h1>قانونك ببساطة</h1><div class="gold"></div></div><div style="text-align:left"><div class="en">LAW SIMPLY</div><div class="muted">تقرير تعليمي · ${esc(date)}</div></div></div>
    <h2>سؤالك</h2><div class="q">${esc(a.question)}</div>
    <h2>ما وجدناه</h2>
    <p class="muted">استرجاع بالكلمات المفتاحية من وثائق رسمية منشورة على مواقع حكومية أردنية. لا ذكاء اصطناعي.</p>
    ${found}
    <h2>أمور قد تغيّر الفهم</h2><ul>${conditions}</ul>
    ${sim ? `<h2>ملخص المحاكاة: ${esc(sim.title)}</h2>
    <p class="muted">سيناريو افتراضي لأغراض تعليمية، ليس تنبؤاً ولا حكماً قضائياً. التعليقات إرشادات عامة وليست مستخرجة من النصوص.</p>
    ${simHtml}` : ''}
    <h2>النصوص التشريعية المسترجعة</h2>
    ${recs || '<p>لا يوجد نص مطابق. لم نُدرج أي استشهاد حتى لا نقدم معلومة غير مثبتة.</p>'}
    <div class="disc"><b>تنبيه تعليمي:</b> هذه معلومات قانونية عامة لأغراض التوعية فقط، وليست استشارة قانونية ولا تنبؤاً بنتيجة أي نزاع. النصوص مستخرجة آلياً ولم يراجعها إنسان ما لم يُذكر خلاف ذلك، وحالة سريانها غير مؤكدة. للتصرف في حالتك راجع محامياً مرخصاً أو الجهة الرسمية المختصة.</div>
    <div class="foot"><span>LAW SIMPLY | قانونك ببساطة</span><span>${new Date().toISOString().slice(0, 10)}</span></div>
  </div>`;
}

/** يُنشئ ملف PDF فعلياً عبر html2pdf؛ يُرسم المحتوى بمحرك المتصفح فيحافظ على تشكيل الحروف العربية. */
export async function downloadReportPdf(a: Answer, sim: SimulationSummary | null) {
  const { default: html2pdf } = await import('html2pdf.js');
  await document.fonts.ready;
  const host = document.createElement('div');
  host.style.cssText = 'position:fixed;left:-10000px;top:0;z-index:-1';
  host.innerHTML = buildReportHtml(a, sim);
  document.body.appendChild(host);
  try {
    await html2pdf()
      .set({
        margin: [8, 0, 10, 0],
        filename: `law-simply-report-${new Date().toISOString().slice(0, 10)}.pdf`,
        image: { type: 'jpeg', quality: 0.95 },
        html2canvas: { scale: 2, useCORS: true, backgroundColor: '#ffffff' },
        jsPDF: { unit: 'mm', format: 'a4', orientation: 'portrait' },
        // @ts-expect-error pagebreak is supported at runtime but missing from bundled types
        pagebreak: { mode: ['css', 'legacy'], avoid: ['.rec', '.sim li', '.disc'] },
      })
      .from(host.firstElementChild as HTMLElement)
      .save();
  } finally {
    host.remove();
  }
}

/** بديل احتياطي: نافذة طباعة ثم "حفظ كـ PDF" */
export function printReport(a: Answer, sim: SimulationSummary | null): boolean {
  const w = window.open('', '_blank');
  if (!w) return false;
  w.document.write(
    '<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>تقرير قانونك ببساطة</title>' +
      '<link href="https://fonts.googleapis.com/css2?family=Amiri:wght@400;700&family=IBM+Plex+Sans+Arabic:wght@400;600;700&display=swap" rel="stylesheet">' +
      '<style>@page{size:A4;margin:12mm}body{margin:0}.report{margin:auto}</style></head><body>' +
      buildReportHtml(a, sim) +
      '<scr' + 'ipt>document.fonts.ready.then(function(){setTimeout(function(){print()},400)})</scr' + 'ipt></body></html>',
  );
  w.document.close();
  return true;
}

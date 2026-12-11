import { useState, type ReactNode } from 'react';
import { Icon } from './Icon';
import type { Route } from '../lib/route';

const NAV = [
  { href: '#/', label: 'الرئيسية', match: 'home', icon: 'home' },
  { href: '#/assistant', label: 'المساعد القانوني', match: 'assistant', icon: 'chat' },
  { href: '#/explorer', label: 'مكتبة التشريعات', match: 'explorer', icon: 'book' },
  { href: '#/simulator', label: 'المحاكي', match: 'simulator', icon: 'route' },
  { href: '#/graph', label: 'الخريطة القانونية', match: 'graph', icon: 'graph' },
  { href: '#/compare', label: 'مقارنة التشريعات', match: 'compare', icon: 'diff' },
  { href: '#/reports', label: 'التقارير', match: 'reports', icon: 'doc' },
  { href: '#/data', label: 'جودة البيانات', match: 'data', icon: 'chart' },
  { href: '#/how', label: 'كيف تعمل؟', match: 'how', icon: 'route' },
  { href: '#/about', label: 'عن المنصة', match: 'about', icon: 'info' },
  { href: '#/faq', label: 'الأسئلة الشائعة', match: 'faq', icon: 'info' },
  { href: '#/disclaimer', label: 'إخلاء المسؤولية', match: 'disclaimer', icon: 'shield' },
];

export function Logo() {
  return (
    <a href="#/" className="flex items-center gap-3 group" aria-label="LAW SIMPLY — الرئيسية">
      <span className="grid place-items-center w-10 h-10 rounded-xl bg-forest-800 text-gold-400 shadow-card group-hover:rotate-[-4deg] transition">
        <Icon name="scale" className="w-5 h-5" />
      </span>
      <span className="leading-tight">
        <span className="block font-bold text-forest-900 text-[17px]">قانونك ببساطة</span>
        <span className="block text-[10px] font-bold tracking-[.28em] text-gold-600" dir="ltr">LAW SIMPLY</span>
      </span>
    </a>
  );
}

export function Layout({ route, children }: { route: Route; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="min-h-screen flex flex-col">
      <div className="bg-forest-900 text-cream-100 text-[12px] text-center py-1.5 px-4 no-print">
        منصة تعليمية — المعلومات هنا ليست استشارة قانونية. · <span className="text-gold-300">نموذج أولي: نصوص مستخرجة آلياً من وثائق رسمية ولم تُراجع بشرياً بعد</span>
      </div>
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:start-2 focus:z-50 btn-primary">تخطَّ إلى المحتوى</a>
      <header className="sticky top-0 z-30 bg-cream-50/85 backdrop-blur-md border-b border-cream-200 no-print">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <Logo />
          <nav className="hidden xl:flex items-center gap-0.5" aria-label="التنقل الرئيسي">
            {NAV.slice(1, 9).map((n) => (
              <a key={n.href} href={n.href} aria-current={route.name === n.match ? 'page' : undefined}
                className={`px-2.5 py-2 rounded-lg text-[13.5px] font-medium transition whitespace-nowrap ${route.name === n.match ? 'text-forest-900 bg-cream-200' : 'text-ink-500 hover:text-forest-800 hover:bg-cream-100'}`}>
                {n.label}
              </a>
            ))}
          </nav>
          <div className="flex items-center gap-2">
            <a href="#/assistant" className="btn-primary hidden sm:inline-flex !py-2"><Icon name="chat" className="w-4 h-4" /> اسأل الآن</a>
            <button className="xl:hidden btn-ghost !px-2.5" onClick={() => setOpen((o) => !o)} aria-label="القائمة" aria-expanded={open} aria-controls="mnav">
              <Icon name={open ? 'x' : 'menu'} />
            </button>
          </div>
        </div>
        {open && (
          <nav id="mnav" className="xl:hidden border-t border-cream-200 bg-cream-50 px-4 py-3 grid sm:grid-cols-2 gap-1 animate-rise" aria-label="التنقل">
            {NAV.map((n) => (
              <a key={n.href} href={n.href} onClick={() => setOpen(false)} aria-current={route.name === n.match ? 'page' : undefined}
                className={`flex items-center gap-3 px-3 py-3 rounded-lg text-[15px] ${route.name === n.match ? 'bg-cream-200 text-forest-900 font-semibold' : 'text-ink-700 hover:bg-cream-100'}`}>
                <Icon name={n.icon} className="w-4 h-4 text-gold-600" />{n.label}
              </a>
            ))}
          </nav>
        )}
      </header>
      <main id="main" className="flex-1">{children}</main>
      <footer className="mt-16 bg-forest-900 text-cream-200 no-print">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-12 grid gap-10 md:grid-cols-[1.4fr_1fr_1fr]">
          <div>
            <div className="[&_*]:!text-cream-50 [&_span.block:last-child]:!text-gold-300"><Logo /></div>
            <p className="mt-4 font-display text-lg text-gold-300">افهم موقفك. اكتشف حقك. واعرف السند القانوني.</p>
            <p className="mt-3 max-w-md text-sm leading-7 text-cream-200/80">
              محتوى تعليمي لفهم التشريعات الأردنية من نصوصها الرسمية. لا يُغني عن مراجعة محامٍ أو الجهة الرسمية المختصة، ولا يُعد رأياً قانونياً في حالتك.
            </p>
          </div>
          <div>
            <p className="text-xs font-bold tracking-widest text-gold-300">المنتج</p>
            <ul className="mt-3 space-y-2 text-sm">{NAV.slice(1, 8).map((n) => <li key={n.href}><a className="hover:text-white" href={n.href}>{n.label}</a></li>)}</ul>
          </div>
          <div>
            <p className="text-xs font-bold tracking-widest text-gold-300">الشفافية</p>
            <ul className="mt-3 space-y-2 text-sm">{NAV.slice(8).map((n) => <li key={n.href}><a className="hover:text-white" href={n.href}>{n.label}</a></li>)}<li><a className="hover:text-white" href="#/history">أسئلتي السابقة</a></li></ul>
          </div>
        </div>
        <div className="border-t border-white/10 text-center text-xs py-4 text-cream-200/60">© {new Date().getFullYear()} LAW SIMPLY · قانونك ببساطة</div>
      </footer>
    </div>
  );
}

export function Disclaimer({ compact = false }: { compact?: boolean }) {
  return (
    <div className={`flex gap-3 rounded-2xl border border-gold-300/60 bg-gold-300/10 ${compact ? 'p-3 text-[13px]' : 'p-5 text-sm'} text-ink-700 leading-7`} role="note">
      <Icon name="shield" className="w-5 h-5 shrink-0 text-gold-600 mt-1" />
      <p>
        <strong className="text-forest-900">تنبيه تعليمي: </strong>
        هذه معلومات قانونية عامة لأغراض التوعية فقط، وليست استشارة قانونية ولا تنبؤاً بنتيجة أي نزاع. كل حالة تختلف بحسب وقائعها وتاريخها والتعديلات التشريعية. للتصرف في حالتك راجع محامياً مرخصاً أو الجهة الرسمية المختصة.
      </p>
    </div>
  );
}

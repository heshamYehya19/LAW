import { useState, type ReactNode } from 'react';
import { Icon } from './Icon';
import type { Route } from '../lib/route';

const NAV = [
  { href: '#/', label: 'الرئيسية', match: 'home' },
  { href: '#/sources', label: 'التشريعات', match: 'sources' },
  { href: '#/data', label: 'حالة البيانات', match: 'data' },
  { href: '#/history', label: 'أسئلتي السابقة', match: 'history' },
  { href: '#/about', label: 'عن المنصة', match: 'about' },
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
      <header className="sticky top-0 z-30 bg-cream-50/85 backdrop-blur border-b border-cream-200 no-print">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between">
          <Logo />
          <nav className="hidden md:flex items-center gap-1">
            {NAV.map((n) => (
              <a key={n.href} href={n.href}
                className={`px-3 py-2 rounded-lg text-sm font-medium transition ${route.name === n.match ? 'text-forest-900 bg-cream-200' : 'text-ink-500 hover:text-forest-800 hover:bg-cream-100'}`}>
                {n.label}
              </a>
            ))}
          </nav>
          <button className="md:hidden btn-ghost !px-2.5" onClick={() => setOpen((o) => !o)} aria-label="القائمة" aria-expanded={open}>
            <Icon name={open ? 'x' : 'menu'} />
          </button>
        </div>
        {open && (
          <nav className="md:hidden border-t border-cream-200 bg-cream-50 px-4 py-2 animate-rise">
            {NAV.map((n) => (
              <a key={n.href} href={n.href} onClick={() => setOpen(false)}
                className={`block px-3 py-3 rounded-lg text-[15px] ${route.name === n.match ? 'bg-cream-200 text-forest-900 font-semibold' : 'text-ink-700'}`}>
                {n.label}
              </a>
            ))}
          </nav>
        )}
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-cream-200 bg-white/60 no-print">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 grid gap-4 md:grid-cols-[1fr_auto] items-start text-sm text-ink-500">
          <div>
            <Logo />
            <p className="mt-3 max-w-xl leading-7">
              محتوى تعليمي لمساعدتك على فهم التشريعات الأردنية. لا يُغني عن مراجعة محامٍ أو الجهة الرسمية المختصة، ولا يُعد رأياً قانونياً في حالتك.
            </p>
          </div>
          <div className="flex gap-4">
            <a href="#/sources" className="hover:text-forest-800">التشريعات</a>
            <a href="#/data" className="hover:text-forest-800">حالة البيانات</a>
            <a href="#/about" className="hover:text-forest-800">المنهجية</a>
          </div>
        </div>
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

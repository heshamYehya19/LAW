/** LAW SIMPLY design system: small, dependency-free primitives shared by every page. */
import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from 'react';
import { ApiError } from '../lib/api';
import { Icon } from './Icon';

export function PageHead({ eyebrow, title, icon, children }: { eyebrow: string; title: string; icon?: string; children?: ReactNode }) {
  return (
    <header className="animate-rise">
      <p className="eyebrow flex items-center gap-2">{icon && <Icon name={icon} className="w-4 h-4" />}{eyebrow}</p>
      <h1 className="font-display font-semibold tracking-tight text-4xl sm:text-5xl text-forest-900 mt-2 leading-tight">{title}</h1>
      {children && <div className="mt-3 text-ink-500 leading-8 max-w-3xl">{children}</div>}
    </header>
  );
}

export function Page({ children, wide = false }: { children: ReactNode; wide?: boolean }) {
  return <div className={`${wide ? 'max-w-7xl' : 'max-w-6xl'} mx-auto px-4 sm:px-6 py-10 sm:py-14`}>{children}</div>;
}

type Tone = 'green' | 'gold' | 'gray' | 'red';
const TONE: Record<Tone, string> = {
  green: 'bg-forest-50 text-forest-700 ring-forest-200', gold: 'bg-gold-300/20 text-gold-600 ring-gold-300',
  gray: 'bg-cream-100 text-ink-500 ring-cream-300', red: 'bg-[#fbeee9] text-[#8a3f2a] ring-[#e9c2b5]',
};
export function Badge({ tone = 'gray', children }: { tone?: Tone; children: ReactNode }) {
  return <span className={`chip ring-1 ring-inset ${TONE[tone]}`}>{children}</span>;
}

export function Skeleton({ lines = 3, className = '' }: { lines?: number; className?: string }) {
  return (
    <div className={`space-y-3 ${className}`} aria-busy="true" aria-label="جارٍ التحميل">
      {Array.from({ length: lines }, (_, i) => <div key={i} className="skeleton h-4" style={{ width: `${95 - i * 13}%` }} />)}
    </div>
  );
}

export function EmptyState({ icon = 'info', title, children }: { icon?: string; title: string; children?: ReactNode }) {
  return (
    <div className="card p-8 text-center">
      <span className="mx-auto grid place-items-center w-12 h-12 rounded-2xl bg-cream-100 text-gold-600"><Icon name={icon} /></span>
      <p className="mt-4 font-semibold text-forest-900">{title}</p>
      {children && <div className="mt-2 text-sm text-ink-500 leading-7 max-w-md mx-auto">{children}</div>}
    </div>
  );
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const e = error instanceof ApiError ? error : null;
  const msg = e?.kind === 'offline' ? 'أنت غير متصل بالإنترنت.'
    : e?.kind === 'http' ? `ردّ الخادم بخطأ (${e.status}).`
    : 'تعذّر الاتصال بخادم البيانات.';
  return (
    <div className="card p-6 border-[#e9c2b5]" role="alert">
      <div className="flex gap-3">
        <Icon name="alert" className="w-5 h-5 text-[#8a3f2a] shrink-0 mt-0.5" />
        <div>
          <p className="font-semibold text-forest-900">{msg}</p>
          {e?.kind !== 'offline' && <p className="text-sm text-ink-500 mt-1">تأكد من تشغيل الخادم: <code dir="ltr" className="bg-cream-100 px-1.5 rounded">npm run api</code></p>}
          {onRetry && <button className="btn-ghost mt-3" onClick={onRetry}><Icon name="refresh" className="w-4 h-4" /> إعادة المحاولة</button>}
        </div>
      </div>
    </div>
  );
}

/** Loads data with loading / error / retry state. */
export function useAsync<T>(fn: () => Promise<T>, deps: unknown[] = []) {
  const [state, set] = useState<{ data: T | null; error: unknown; loading: boolean }>({ data: null, error: null, loading: true });
  const [n, setN] = useState(0);
  useEffect(() => {
    let live = true;
    set((s) => ({ ...s, loading: true, error: null }));
    fn().then((data) => live && set({ data, error: null, loading: false }), (error) => live && set({ data: null, error, loading: false }));
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [...deps, n]);
  return { ...state, retry: () => setN((x) => x + 1) };
}

export function Tabs<T extends string>({ value, onChange, items, label }: { value: T; onChange: (v: T) => void; items: { id: T; label: string }[]; label: string }) {
  const refs = useRef<(HTMLButtonElement | null)[]>([]);
  const onKey = (e: React.KeyboardEvent, i: number) => {
    // RTL: ArrowLeft moves forward
    const d = e.key === 'ArrowLeft' ? 1 : e.key === 'ArrowRight' ? -1 : 0;
    if (!d) return;
    const k = (i + d + items.length) % items.length;
    refs.current[k]?.focus(); onChange(items[k].id);
  };
  return (
    <div role="tablist" aria-label={label} className="inline-flex flex-wrap gap-1 p-1 rounded-xl bg-cream-100 border border-cream-200">
      {items.map((it, i) => (
        <button key={it.id} ref={(el) => { refs.current[i] = el; }} role="tab" aria-selected={value === it.id} tabIndex={value === it.id ? 0 : -1}
          onKeyDown={(e) => onKey(e, i)} onClick={() => onChange(it.id)}
          className={`px-3.5 py-1.5 rounded-lg text-sm font-semibold transition ${value === it.id ? 'bg-white text-forest-900 shadow-card' : 'text-ink-500 hover:text-forest-800'}`}>
          {it.label}
        </button>
      ))}
    </div>
  );
}

export function Dialog({ open, onClose, title, children }: { open: boolean; onClose: () => void; title: string; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current; if (!d) return; if (open && !d.open) d.showModal(); if (!open && d.open) d.close(); }, [open]);
  return (
    <dialog ref={ref} onClose={onClose} aria-label={title}
      className="backdrop:bg-forest-900/40 backdrop:backdrop-blur-sm rounded-2xl p-0 w-[min(760px,94vw)] max-h-[88vh] shadow-2xl">
      <div className="flex items-center justify-between gap-3 px-6 py-4 border-b border-cream-200 sticky top-0 bg-white">
        <h2 className="font-semibold text-forest-900">{title}</h2>
        <button className="btn-ghost !p-2" onClick={onClose} aria-label="إغلاق"><Icon name="x" className="w-4 h-4" /></button>
      </div>
      <div className="p-6">{children}</div>
    </dialog>
  );
}

const ToastCtx = createContext<(msg: string) => void>(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastProvider({ children }: { children: ReactNode }) {
  const [items, setItems] = useState<{ id: number; msg: string }[]>([]);
  const push = useCallback((msg: string) => {
    const id = Date.now() + Math.random();
    setItems((x) => [...x, { id, msg }]);
    setTimeout(() => setItems((x) => x.filter((t) => t.id !== id)), 3200);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="fixed bottom-5 inset-x-0 z-50 flex flex-col items-center gap-2 pointer-events-none no-print" role="status" aria-live="polite">
        {items.map((t) => <div key={t.id} className="animate-rise rounded-xl bg-forest-900 text-cream-50 px-4 py-2.5 text-sm shadow-card">{t.msg}</div>)}
      </div>
    </ToastCtx.Provider>
  );
}

export function SearchInput({ value, onChange, placeholder, label }: { value: string; onChange: (v: string) => void; placeholder: string; label: string }) {
  return (
    <label className="relative block">
      <span className="sr-only">{label}</span>
      <Icon name="search" className="w-4 h-4 absolute top-1/2 -translate-y-1/2 start-3.5 text-ink-500" />
      <input type="search" value={value} onChange={(e) => onChange(e.target.value)} placeholder={placeholder} className="input ps-10" />
    </label>
  );
}

export function Stat({ label, value, hint }: { label: string; value: ReactNode; hint?: string }) {
  return (
    <div className="card p-5">
      <p className="text-xs font-semibold text-ink-500">{label}</p>
      <p className="mt-2 text-3xl font-bold text-forest-900 tabular-nums">{value}</p>
      {hint && <p className="mt-1 text-xs text-ink-500">{hint}</p>}
    </div>
  );
}

export const fmt = (n: number | null | undefined) => (n == null ? '—' : n.toLocaleString('ar-JO'));

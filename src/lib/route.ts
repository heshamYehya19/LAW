import { useEffect, useState } from 'react';

export type Route =
  | { name: 'home' }
  | { name: 'answer'; q: string; topic?: string }
  | { name: 'history' }
  | { name: 'about' }
  | { name: 'data' }
  | { name: 'assistant'; q?: string }
  | { name: 'simulator' }
  | { name: 'explorer'; id?: number }
  | { name: 'graph' }
  | { name: 'compare' }
  | { name: 'reports' }
  | { name: 'how' }
  | { name: 'faq' }
  | { name: 'disclaimer' };

export function parseHash(hash: string): Route {
  const h = hash.replace(/^#\/?/, '');
  const [path, query = ''] = h.split('?');
  const params = new URLSearchParams(query);
  switch (path) {
    case 'answer': {
      const q = params.get('q');
      return q ? { name: 'answer', q, topic: params.get('topic') ?? undefined } : { name: 'home' };
    }
    case 'sources': case 'explorer': { const id = Number(params.get('id')); return { name: 'explorer', id: id || undefined }; }
    case 'assistant': return { name: 'assistant', q: params.get('q') ?? undefined };
    case 'simulator': return { name: 'simulator' };
    case 'graph': return { name: 'graph' };
    case 'compare': return { name: 'compare' };
    case 'reports': return { name: 'reports' };
    case 'how': return { name: 'how' };
    case 'faq': return { name: 'faq' };
    case 'disclaimer': return { name: 'disclaimer' };
    case 'history': return { name: 'history' };
    case 'about': return { name: 'about' };
    case 'data': return { name: 'data' };
    default: return { name: 'home' };
  }
}

export function navigate(path: string) {
  window.location.hash = path;
}

export function askHref(q: string, topic?: string) {
  const p = new URLSearchParams({ q });
  if (topic) p.set('topic', topic);
  return `#/answer?${p.toString()}`;
}

export function useRoute(): Route {
  const [route, setRoute] = useState<Route>(() => parseHash(window.location.hash));
  useEffect(() => {
    const on = () => { setRoute(parseHash(window.location.hash)); window.scrollTo({ top: 0, behavior: 'smooth' }); };
    window.addEventListener('hashchange', on);
    return () => window.removeEventListener('hashchange', on);
  }, []);
  return route;
}

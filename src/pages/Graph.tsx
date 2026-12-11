import { useMemo, useRef, useState } from 'react';
import { api, v1, STATUS_LABEL, TYPE_LABEL, type LegislationRow } from '../lib/api';
import { navigate } from '../lib/route';
import { Icon } from '../components/Icon';
import { Badge, Tabs, ErrorState, Page, PageHead, SearchInput, Skeleton, fmt, useAsync } from '../components/ui';

const COLORS = ['#17482e', '#b88d3b', '#4f8a64', '#946f2a', '#1f5a3a', '#cfa95a', '#33372f'];
type Node = { id: string; x: number; y: number; r: number; label: string; color: string; row?: LegislationRow; type?: string };

/** Radial layout: database → legislation type → legislation. Edges are only relations stored in the data (type, source). */
function layout(rows: LegislationRow[]) {
  const types = [...new Set(rows.map((r) => r.leg_type))];
  const nodes: Node[] = [{ id: 'root', x: 0, y: 0, r: 26, label: 'قاعدة التشريعات', color: '#0b2618' }];
  const edges: [Node, Node][] = [];
  const total = rows.length;
  let acc = 0;
  types.forEach((t, ti) => {
    const items = rows.filter((r) => r.leg_type === t);
    const span = (items.length / total) * Math.PI * 2;
    const mid = acc + span / 2;
    const tn: Node = { id: 't' + t, x: Math.cos(mid) * 170, y: Math.sin(mid) * 170, r: 16, label: TYPE_LABEL[t] ?? t, color: COLORS[ti % COLORS.length], type: t };
    nodes.push(tn); edges.push([nodes[0], tn]);
    items.forEach((row, i) => {
      const a = acc + (span * (i + 0.5)) / items.length;
      const rad = 330 + (i % 3) * 40;
      const n: Node = { id: 'l' + row.id, x: Math.cos(a) * rad, y: Math.sin(a) * rad, r: 4 + Math.min(8, Math.sqrt(row.articles) / 2), label: row.official_title, color: tn.color, row };
      nodes.push(n); edges.push([tn, n]);
    });
    acc += span;
  });
  return { nodes, edges };
}

export function GraphPage() {
  const rows = useAsync(() => api.legislation(), []);
  const amend = useAsync(() => v1.amendments(), []);
  const [rel, setRel] = useState<'all' | 'type' | 'amend'>('all');
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const drag = useRef<{ x: number; y: number; px: number; py: number } | null>(null);
  const [zoom, setZoom] = useState(1);
  const [q, setQ] = useState('');
  const [sel, setSel] = useState<Node | null>(null);
  const g = useMemo(() => layout(rows.data ?? []), [rows.data]);
  const hit = (n: Node) => !!q && n.label.includes(q);
  const vb = 460 / zoom;
  const byId = useMemo(() => new Map(g.nodes.map((n) => [n.id, n])), [g]);
  const amendEdges = (amend.data?.items ?? []).flatMap((m) => {
    const a = byId.get('l' + m.amending_legislation_id), b = m.target_legislation_id ? byId.get('l' + m.target_legislation_id) : undefined;
    return a && b ? [[a, b] as [Node, Node]] : [];
  });
  const amendOf = (n: Node) => (amend.data?.items ?? []).filter((m) => n.row && (m.amending_legislation_id === n.row.id || m.target_legislation_id === n.row.id));
  const onDown = (e: React.PointerEvent<SVGSVGElement>) => { if ((e.target as Element).closest('g[role=button]')) return; drag.current = { x: e.clientX, y: e.clientY, px: pan.x, py: pan.y }; e.currentTarget.setPointerCapture(e.pointerId); };
  const onMove = (e: React.PointerEvent<SVGSVGElement>) => {
    const d = drag.current; if (!d) return;
    const k = (vb * 2) / e.currentTarget.clientWidth;
    setPan({ x: d.px - (e.clientX - d.x) * k, y: d.py - (e.clientY - d.y) * k });
  };

  return (
    <Page wide>
      <PageHead eyebrow="الخريطة القانونية" title="كيف تترابط التشريعات." icon="graph">
        كل نقطة تشريع حقيقي من قاعدة البيانات، مجمّع حسب نوعه، وحجمها يعكس عدد مواده. اضغط أي نقطة لرؤية تفاصيلها والانتقال إلى نصوصها.
      </PageHead>
      <div className="mt-8 grid lg:grid-cols-[1fr_320px] gap-6 items-start">
        <div className="card p-3 relative overflow-hidden">
          <div className="absolute top-3 start-3 z-10 flex gap-1 no-print">
            <button className="btn-ghost !p-2" onClick={() => setZoom((z) => Math.min(4, z * 1.4))} aria-label="تكبير">+</button>
            <button className="btn-ghost !p-2" onClick={() => setZoom((z) => Math.max(0.6, z / 1.4))} aria-label="تصغير">−</button>
            <button className="btn-ghost !p-2" onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }); }} aria-label="إعادة الضبط"><Icon name="refresh" className="w-4 h-4" /></button>
          </div>
          {rows.loading && <Skeleton lines={10} className="p-6" />}
          {!!rows.error && <ErrorState error={rows.error} onRetry={rows.retry} />}
          {rows.data && (
            <svg viewBox={`${-vb + pan.x} ${-vb + pan.y} ${vb * 2} ${vb * 2}`} className="w-full aspect-square max-h-[75vh] cursor-grab active:cursor-grabbing touch-none"
              onPointerDown={onDown} onPointerMove={onMove} onPointerUp={() => { drag.current = null; }} role="img" aria-label="خريطة ترابط التشريعات"
              onWheel={(e) => setZoom((z) => Math.max(0.6, Math.min(4, z * (e.deltaY < 0 ? 1.1 : 0.9))))}>
              {rel !== 'type' && amendEdges.map(([a, b], i) => <line key={'m' + i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#14765a" strokeWidth={2} strokeDasharray="5 4" opacity={0.85} />)}
              {rel !== 'amend' && g.edges.map(([a, b], i) => <line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke={sel && (sel === a || sel === b) ? '#b88d3b' : '#e3d5b6'} strokeWidth={sel && (sel === a || sel === b) ? 1.6 : 0.7} />)}
              {g.nodes.map((n) => (
                <g key={n.id} tabIndex={0} role="button" aria-label={n.label} className="cursor-pointer focus:outline-none"
                  onClick={() => setSel(n)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); setSel(n); } }}>
                  <circle cx={n.x} cy={n.y} r={n.r} fill={n.color} opacity={q && !hit(n) && n.row ? 0.2 : 1}
                    stroke={sel === n || hit(n) ? '#cfa95a' : '#fff'} strokeWidth={sel === n || hit(n) ? 3 : 1.5} />
                  {!n.row && <text x={n.x} y={n.y + n.r + 14} textAnchor="middle" fontSize={n.id === 'root' ? 13 : 12} fontWeight={700} fill="#0b2618" className="font-sans">{n.label}</text>}
                  <title>{n.label}</title>
                </g>
              ))}
            </svg>
          )}
        </div>
        <div className="space-y-4 lg:sticky lg:top-20">
          <Tabs label="نوع العلاقات" value={rel} onChange={setRel} items={[{ id: 'all', label: 'كل العلاقات' }, { id: 'type', label: 'التصنيف' }, { id: 'amend', label: 'التعديلات' }]} />
          <p className="text-xs text-ink-500 flex items-center gap-2"><span className="inline-block w-6 border-t-2 border-dashed border-forest-600" /> رابط تعديل مستخرج ({(amend.data?.total ?? 0).toLocaleString('ar-JO')}) · اسحب للتحريك</p>
          <SearchInput value={q} onChange={setQ} label="ابحث في الخريطة" placeholder="ابحث عن تشريع…" />
          {q && rows.data && <p className="text-xs text-ink-500">{fmt(g.nodes.filter((n) => n.row && hit(n)).length)} نتيجة مطابقة</p>}
          <div className="card p-5">
            {!sel ? <p className="text-sm text-ink-500">اختر نقطة من الخريطة.</p> : sel.row ? (
              <>
                <Badge tone="gold">{TYPE_LABEL[sel.row.leg_type] ?? sel.row.leg_type}</Badge>
                <h2 className="mt-3 font-semibold text-forest-900 leading-7">{sel.row.official_title}</h2>
                <ul className="mt-3 text-sm text-ink-500 space-y-1">
                  <li>المواد: {fmt(sel.row.articles)} · الموثّقة: {fmt(sel.row.verified)}</li>
                  <li>الحالة: {STATUS_LABEL[sel.row.status] ?? sel.row.status}</li>
                  <li>المصدر: {sel.row.sources ?? '—'}</li>
                </ul>
                {amendOf(sel).length > 0 && (
                  <div className="mt-3 text-sm">
                    <p className="font-semibold text-forest-900">علاقات التعديل</p>
                    <ul className="mt-1 space-y-1">{amendOf(sel).map((m) => (
                      <li key={m.id}>
                        {m.amending_legislation_id === sel.row!.id ? 'يعدّل: ' : 'معدَّل بـ: '}
                        <a className="text-forest-700 underline" href={`#/explorer?id=${m.amending_legislation_id === sel.row!.id ? m.target_legislation_id : m.amending_legislation_id}`}>
                          {m.amending_legislation_id === sel.row!.id ? m.target_title : rows.data?.find((r) => r.id === m.amending_legislation_id)?.official_title}
                        </a>
                      </li>))}
                    </ul>
                  </div>
                )}
                <button className="btn-primary mt-4 w-full" onClick={() => navigate(`/explorer?id=${sel.row!.id}`)}>اقرأ النصوص <Icon name="arrow" className="w-4 h-4" /></button>
              </>
            ) : (
              <>
                <h2 className="font-semibold text-forest-900">{sel.label}</h2>
                <p className="text-sm text-ink-500 mt-2">{fmt(sel.type ? rows.data?.filter((r) => r.leg_type === sel.type).length : rows.data?.length)} تشريع</p>
              </>
            )}
          </div>
          <p className="text-xs text-ink-500 leading-6">
            <Icon name="info" className="w-3.5 h-3.5 inline" /> {amend.data?.notice ? 'روابط التعديل مستخرجة آلياً من العناوين وليست تقريراً قانونياً موثّقاً بأثرها.' : amend.error ? 'تعذّر تحميل روابط التعديل من الخادم.' : ''}
          </p>
        </div>
      </div>
    </Page>
  );
}

import type { ReactElement } from 'react';
import type { Mood, Prop, SceneSpec, Setting } from '../data/scenarios';

const TONES = { green: '#1f5a3a', gold: '#b88d3b', clay: '#9a5b46' } as const;
const SKIN = ['#e7c19a', '#c9966d'];

function Backdrop({ setting }: { setting: Setting }) {
  switch (setting) {
    case 'office':
      return (
        <g>
          <rect x="0" y="0" width="400" height="240" fill="#f4eedf" />
          <rect x="150" y="26" width="100" height="70" rx="4" fill="#dfe9e2" stroke="#c7b998" strokeWidth="3" />
          {[0, 1, 2, 3, 4].map((i) => <line key={i} x1="152" x2="248" y1={36 + i * 12} y2={36 + i * 12} stroke="#c7d6cb" strokeWidth="2" />)}
          <rect x="36" y="40" width="44" height="56" rx="3" fill="#efe6d2" stroke="#d8c9a6" strokeWidth="2" />
          <line x1="44" x2="72" y1="56" y2="56" stroke="#cfa95a" strokeWidth="3" />
          <line x1="44" x2="66" y1="66" y2="66" stroke="#d8c9a6" strokeWidth="3" />
          <rect x="0" y="196" width="400" height="44" fill="#e9dfc8" />
        </g>
      );
    case 'home':
      return (
        <g>
          <rect x="0" y="0" width="400" height="240" fill="#f6efe1" />
          <rect x="168" y="40" width="64" height="156" rx="6" fill="#d9c7a1" stroke="#b9a273" strokeWidth="3" />
          <circle cx="220" cy="122" r="4" fill="#946f2a" />
          <rect x="40" y="44" width="70" height="60" rx="4" fill="#e3ede6" stroke="#c7b998" strokeWidth="3" />
          <line x1="75" x2="75" y1="44" y2="104" stroke="#c7b998" strokeWidth="3" />
          <path d="M340 196v-30M330 172q10-26 22-8M352 168q-4-22-18-20" stroke="#4f8a64" strokeWidth="4" fill="none" strokeLinecap="round" />
          <rect x="326" y="190" width="28" height="12" rx="3" fill="#b88d3b" />
          <rect x="0" y="196" width="400" height="44" fill="#eadfca" />
        </g>
      );
    case 'shop':
      return (
        <g>
          <rect x="0" y="0" width="400" height="240" fill="#f5efe2" />
          {[40, 80].map((y) => <rect key={y} x="20" y={y} width="360" height="6" rx="3" fill="#d8c9a6" />)}
          {[30, 70, 120, 250, 300, 340].map((x, i) => <rect key={x} x={x} y={i % 2 ? 54 : 18} width="26" height="22" rx="3" fill={i % 3 === 0 ? '#a9cfb6' : i % 3 === 1 ? '#e2c78b' : '#efe6d2'} />)}
          <rect x="0" y="160" width="400" height="80" fill="#e6d9bd" />
          <rect x="0" y="156" width="400" height="8" fill="#cfa95a" opacity=".55" />
        </g>
      );
    case 'desk':
    default:
      return (
        <g>
          <rect x="0" y="0" width="400" height="240" fill="#f3eddf" />
          <circle cx="200" cy="40" r="60" fill="#efe3c4" opacity=".7" />
          <path d="M330 60h30l-10 26h-10z" fill="#cfa95a" />
          <line x1="345" x2="345" y1="86" y2="160" stroke="#946f2a" strokeWidth="3" />
          <rect x="40" y="160" width="320" height="10" rx="4" fill="#b9a273" />
          <rect x="0" y="196" width="400" height="44" fill="#e9dfc8" />
        </g>
      );
  }
}

function Face({ mood }: { mood: Mood }) {
  const mouth = {
    neutral: 'M-6 10h12',
    happy: 'M-7 8q7 7 14 0',
    worried: 'M-6 12q6-5 12 0',
    firm: 'M-7 10h14',
  }[mood];
  const brows = mood === 'worried' ? 'M-12 -8l6 2M12 -8l-6 2' : mood === 'firm' ? 'M-12 -5l7 -2M12 -5l-7 -2' : 'M-11 -6h6M5 -6h6';
  return (
    <g>
      <circle cx="-7" cy="0" r="2.2" fill="#1b1e19" />
      <circle cx="7" cy="0" r="2.2" fill="#1b1e19" />
      <path d={brows} stroke="#1b1e19" strokeWidth="1.8" strokeLinecap="round" />
      <path d={mouth} stroke="#1b1e19" strokeWidth="2" fill="none" strokeLinecap="round" />
      {mood === 'worried' && <path d="M16 -14q3 6 0 8q-3-2 0-8z" fill="#7fb3d5" />}
    </g>
  );
}

function Person({ x, tone, mood, skin, flip, name }: { x: number; tone: string; mood: Mood; skin: string; flip?: boolean; name: string }) {
  const lean = mood === 'firm' ? -3 : mood === 'worried' ? 3 : 0;
  return (
    <g transform={`translate(${x} 0)`} style={{ transition: 'transform .4s' }}>
      <g transform={`rotate(${flip ? -lean : lean} 0 200) scale(${flip ? -1 : 1} 1)`} style={{ transition: 'transform .5s cubic-bezier(.3,1.4,.5,1)' }}>
        <ellipse cx="0" cy="200" rx="40" ry="6" fill="#000" opacity=".08" />
        <path d="M-34 200v-42q0-30 34-30t34 30v42z" fill={tone} />
        <path d="M-8 130l8 14 8-14" fill="#fdfbf6" />
        <rect x="-8" y="112" width="16" height="18" rx="6" fill={skin} />
        <circle cx="0" cy="92" r="26" fill={skin} />
        <path d="M-26 88q0-30 26-30t26 26q-12-12-30-8-14 2-22 12z" fill="#2c2620" />
        <g transform="translate(0 94)"><Face mood={mood} /></g>
        {mood === 'happy' && <g><circle cx="-14" cy="104" r="4" fill="#e8a38a" opacity=".5" /><circle cx="14" cy="104" r="4" fill="#e8a38a" opacity=".5" /></g>}
      </g>
      <g transform="translate(0 222)">
        <rect x={-name.length * 4 - 10} y="-11" width={name.length * 8 + 20} height="22" rx="11" fill="#fff" stroke="#e3d5b6" />
        <text textAnchor="middle" y="5" fontSize="12" fontWeight="600" fill="#113823" fontFamily="IBM Plex Sans Arabic, sans-serif">{name}</text>
      </g>
    </g>
  );
}

function PropGlyph({ prop }: { prop: Prop }) {
  if (!prop) return null;
  const g: Record<Exclude<Prop, null>, ReactElement> = {
    letter: (<g><rect x="-22" y="-28" width="44" height="56" rx="3" fill="#fff" stroke="#cfa95a" strokeWidth="2" />{[-14, -6, 2, 10].map((y) => <line key={y} x1="-14" x2="14" y1={y} y2={y} stroke="#d8c9a6" strokeWidth="2" />)}<circle cx="10" cy="20" r="5" fill="#b88d3b" /></g>),
    contract: (<g><rect x="-24" y="-30" width="48" height="60" rx="3" fill="#fff" stroke="#1f5a3a" strokeWidth="2" /><line x1="-16" x2="16" y1="-18" y2="-18" stroke="#1f5a3a" strokeWidth="3" />{[-8, 0, 8].map((y) => <line key={y} x1="-16" x2="16" y1={y} y2={y} stroke="#d8c9a6" strokeWidth="2" />)}<path d="M-14 20q6-8 10 0t10-2" stroke="#b88d3b" strokeWidth="2" fill="none" /></g>),
    receipt: (<g><path d="M-18 -28h36v56l-6-4-6 4-6-4-6 4-6-4-6 4z" fill="#fff" stroke="#cfa95a" strokeWidth="2" />{[-16, -8, 0, 8].map((y) => <line key={y} x1="-10" x2="10" y1={y} y2={y} stroke="#d8c9a6" strokeWidth="2" />)}</g>),
    key: (<g><circle cx="-12" cy="0" r="12" fill="none" stroke="#b88d3b" strokeWidth="5" /><path d="M0 0h26M16 0v8M22 0v6" stroke="#b88d3b" strokeWidth="5" strokeLinecap="round" /></g>),
    clock: (<g><circle r="24" fill="#fff" stroke="#1f5a3a" strokeWidth="3" /><path d="M0 -14v14l10 6" stroke="#b88d3b" strokeWidth="3" strokeLinecap="round" fill="none" /></g>),
    box: (<g><rect x="-26" y="-20" width="52" height="40" rx="3" fill="#d9b779" /><path d="M-26 -20l8-10h36l8 10" fill="#e2c78b" /><line x1="0" x2="0" y1="-20" y2="20" stroke="#946f2a" strokeWidth="2" /></g>),
    scale: (<g stroke="#1f5a3a" strokeWidth="3" fill="none" strokeLinecap="round"><path d="M0 -28v52M-14 24h28M-24 -18h48" /><path d="M-24 -18l-9 18h18zM24 -18l-9 18h18z" fill="#e2c78b" /></g>),
  };
  return <g transform="translate(200 140)" className="animate-floaty" style={{ transformBox: 'fill-box' }}>{g[prop]}</g>;
}

export function Scene({ spec }: { spec: SceneSpec }) {
  return (
    <div className="relative rounded-2xl overflow-hidden border border-cream-200 bg-cream-100">
      <svg viewBox="0 0 400 240" className="w-full h-auto block" role="img" aria-label={`مشهد: ${spec.left.name} و${spec.right.name}`}>
        <Backdrop setting={spec.setting} />
        {/* البطل يظهر يميناً لأن القراءة من اليمين */}
        <Person x={300} tone={TONES[spec.left.tone]} mood={spec.left.mood} skin={SKIN[0]} name={spec.left.name} flip />
        <Person x={100} tone={TONES[spec.right.tone]} mood={spec.right.mood} skin={SKIN[1]} name={spec.right.name} />
        <PropGlyph prop={spec.prop} />
      </svg>
      {spec.bubble && (
        <div key={spec.bubble} data-bubble className="absolute top-9 sm:top-3 inset-x-0 flex justify-center px-3 animate-rise">
          <div className="relative max-w-[85%] rounded-2xl bg-white/95 border border-cream-200 shadow-card px-4 py-2 text-[13px] sm:text-sm font-semibold text-forest-900">
            «{spec.bubble}»
          </div>
        </div>
      )}
      <span className="absolute top-2 left-2 chip bg-forest-900/80 text-cream-50 text-[10px]">مشهد افتراضي</span>
    </div>
  );
}

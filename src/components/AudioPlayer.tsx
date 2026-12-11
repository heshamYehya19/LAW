import { useArabicTts } from '../lib/speech';
import { Icon } from './Icon';

export function AudioPlayer({ text }: { text: string }) {
  const tts = useArabicTts();

  if (!tts.supported) {
    return (
      <div className="rounded-xl border border-cream-200 bg-cream-100 p-3 text-sm text-ink-700 flex gap-2">
        <Icon name="info" className="w-4 h-4 mt-1 shrink-0" /> متصفحك لا يدعم القراءة الصوتية. جرّب Chrome أو Edge أو Safari الحديث.
      </div>
    );
  }

  return (
    <div className="rounded-2xl border border-cream-200 bg-white p-3 sm:p-4" aria-label="الاستماع للشرح">
      <div className="flex flex-wrap items-center gap-2">
        {tts.state === 'playing' ? (
          <button className="btn-primary" onClick={tts.pause}><Icon name="pause" className="w-4 h-4" /> إيقاف مؤقت</button>
        ) : tts.state === 'paused' ? (
          <button className="btn-primary" onClick={tts.resume}><Icon name="play" className="w-4 h-4" /> متابعة</button>
        ) : (
          <button className="btn-primary" onClick={() => tts.speak(text)}><Icon name="play" className="w-4 h-4" /> استمع للشرح</button>
        )}
        <button className="btn-ghost" onClick={tts.stop} disabled={tts.state === 'idle'}><Icon name="stop" className="w-4 h-4" /> إيقاف</button>

        {tts.state !== 'idle' && (
          <span className="flex items-end gap-0.5 h-5 mx-1" aria-hidden>
            {[0, 1, 2, 3, 4].map((i) => (
              <span key={i} className={`w-1 rounded-full bg-gold-400 ${tts.state === 'playing' ? 'animate-pulse' : ''}`} style={{ height: `${8 + ((i * 7) % 12)}px`, animationDelay: `${i * 120}ms` }} />
            ))}
          </span>
        )}

        <div className="flex flex-wrap items-center gap-2 ms-auto text-xs text-ink-500">
          <label className="flex items-center gap-1">السرعة
            <select className="rounded-lg border border-cream-200 bg-cream-50 px-1.5 py-1" value={tts.rate} onChange={(e) => tts.setRate(Number(e.target.value))}>
              <option value={0.8}>بطيئة</option><option value={0.95}>عادية</option><option value={1.15}>سريعة</option>
            </select>
          </label>
          {tts.voices.length > 0 && (
            <label className="flex items-center gap-1">الصوت
              <select className="rounded-lg border border-cream-200 bg-cream-50 px-1.5 py-1 max-w-[150px]" value={tts.voiceURI} onChange={(e) => tts.setVoiceURI(e.target.value)}>
                {tts.voices.map((v) => <option key={v.voiceURI} value={v.voiceURI}>{v.name} ({v.lang})</option>)}
              </select>
            </label>
          )}
        </div>
      </div>
      {tts.voices.length === 0 && (
        <p className="mt-2 text-xs text-gold-600 leading-6">لم نجد صوتاً عربياً مثبتاً في جهازك؛ سيحاول المتصفح القراءة بالإعداد الافتراضي. لإضافة صوت عربي في Windows: الإعدادات ← الوقت واللغة ← الكلام.</p>
      )}
    </div>
  );
}

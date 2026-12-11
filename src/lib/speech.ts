import { useCallback, useEffect, useRef, useState } from 'react';

/* ---------- Text to speech ---------- */
export type TtsState = 'idle' | 'playing' | 'paused';

export function useArabicTts() {
  const supported = typeof window !== 'undefined' && 'speechSynthesis' in window;
  const [voices, setVoices] = useState<SpeechSynthesisVoice[]>([]);
  const [voiceURI, setVoiceURI] = useState<string>('');
  const [state, setState] = useState<TtsState>('idle');
  const [rate, setRate] = useState(0.95);

  useEffect(() => {
    if (!supported) return;
    const load = () => {
      const ar = speechSynthesis.getVoices().filter((v) => v.lang.toLowerCase().startsWith('ar'));
      setVoices(ar);
      setVoiceURI((cur) => cur || (ar.find((v) => /jo|sa|eg/i.test(v.lang)) ?? ar[0])?.voiceURI || '');
    };
    load();
    speechSynthesis.addEventListener('voiceschanged', load);
    return () => {
      speechSynthesis.removeEventListener('voiceschanged', load);
      speechSynthesis.cancel();
    };
  }, [supported]);

  const speak = useCallback(
    (text: string) => {
      if (!supported) return;
      speechSynthesis.cancel();
      // تقسيم النص إلى جمل لتفادي انقطاع بعض المتصفحات في النصوص الطويلة
      const parts = text.split(/(?<=[.؟!:\n])\s+/).filter((p) => p.trim());
      const voice = voices.find((v) => v.voiceURI === voiceURI);
      parts.forEach((p, i) => {
        const u = new SpeechSynthesisUtterance(p);
        u.lang = voice?.lang ?? 'ar-SA';
        if (voice) u.voice = voice;
        u.rate = rate;
        if (i === 0) u.onstart = () => setState((s) => (s === 'paused' ? s : 'playing'));
        if (i === parts.length - 1) { u.onend = () => setState('idle'); }
        u.onerror = (e) => { if (e.error !== 'interrupted' && e.error !== 'canceled') setState('idle'); };
        speechSynthesis.speak(u);
      });
      setState('playing');
    },
    [supported, voices, voiceURI, rate],
  );

  const pause = useCallback(() => { if (supported) { speechSynthesis.pause(); setState('paused'); } }, [supported]);
  const resume = useCallback(() => { if (supported) { speechSynthesis.resume(); setState('playing'); } }, [supported]);
  const stop = useCallback(() => { if (supported) { speechSynthesis.cancel(); setState('idle'); } }, [supported]);

  return { supported, voices, voiceURI, setVoiceURI, state, speak, pause, resume, stop, rate, setRate };
}

/* ---------- Speech to text ---------- */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
type AnyRecognition = any;

export function useSpeechInput(onText: (t: string, final: boolean) => void) {
  const Ctor: AnyRecognition =
    typeof window !== 'undefined' ? (window as AnyRecognition).SpeechRecognition || (window as AnyRecognition).webkitSpeechRecognition : null;
  const supported = !!Ctor;
  const [listening, setListening] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const recRef = useRef<AnyRecognition>(null);
  const cb = useRef(onText);
  cb.current = onText;

  const start = useCallback(() => {
    if (!Ctor) { setError('متصفحك لا يدعم الإدخال الصوتي. جرّب Chrome أو Edge، أو اكتب سؤالك.'); return; }
    setError(null);
    const rec = new Ctor();
    rec.lang = 'ar-JO';
    rec.interimResults = true;
    rec.continuous = false;
    rec.onresult = (e: AnyRecognition) => {
      let text = '';
      let final = false;
      for (let i = 0; i < e.results.length; i++) { text += e.results[i][0].transcript; if (e.results[i].isFinal) final = true; }
      cb.current(text, final);
    };
    rec.onerror = (e: AnyRecognition) => {
      const map: Record<string, string> = {
        'not-allowed': 'لم يُسمح باستخدام الميكروفون. فعّل الإذن من إعدادات المتصفح.',
        'no-speech': 'لم نسمع شيئاً. حاول مرة أخرى بالقرب من الميكروفون.',
        network: 'التعرّف على الصوت يحتاج اتصالاً بالإنترنت في هذا المتصفح.',
      };
      setError(map[e.error] ?? 'تعذّر التعرّف على الصوت. يمكنك كتابة سؤالك.');
      setListening(false);
    };
    rec.onend = () => setListening(false);
    recRef.current = rec;
    try { rec.start(); setListening(true); } catch { setError('تعذّر تشغيل الميكروفون.'); }
  }, [Ctor]);

  const stop = useCallback(() => { recRef.current?.stop(); setListening(false); }, []);

  return { supported, listening, error, start, stop, setError };
}

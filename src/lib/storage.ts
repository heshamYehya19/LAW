import type { TopicId } from '../data/topics';

export interface HistoryItem { id: string; question: string; topic: TopicId | null; createdAt: string }

const KEY = 'lawsimply.history.v2';

export function loadHistory(): HistoryItem[] {
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as HistoryItem[]) : [];
  } catch {
    return [];
  }
}

/** Only the question metadata is stored locally — never legal text. */
export function pushHistory(a: HistoryItem): HistoryItem[] {
  const item = { id: a.id, question: a.question, topic: a.topic, createdAt: a.createdAt };
  const list = [item, ...loadHistory().filter((x) => x.question !== a.question)].slice(0, 20);
  try { localStorage.setItem(KEY, JSON.stringify(list)); } catch { /* storage unavailable */ }
  return list;
}

export function clearHistory() {
  try { localStorage.removeItem(KEY); } catch { /* ignore */ }
}

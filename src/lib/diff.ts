/** Word-level LCS diff for Arabic legal text. Returns tokens tagged same / del (only in a) / add (only in b). */
export type DiffPart = { t: 'same' | 'del' | 'add'; s: string };

export function diffWords(a: string, b: string): DiffPart[] {
  const A = a.split(/\s+/).filter(Boolean), B = b.split(/\s+/).filter(Boolean);
  if (A.length * B.length > 4_000_000) return [{ t: 'del', s: a }, { t: 'add', s: b }];
  const n = A.length, m = B.length;
  const L = Array.from({ length: n + 1 }, () => new Uint16Array(m + 1));
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
    L[i][j] = A[i] === B[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1]);
  const out: DiffPart[] = [];
  const push = (t: DiffPart['t'], s: string) => { const last = out[out.length - 1]; if (last?.t === t) last.s += ' ' + s; else out.push({ t, s }); };
  let i = 0, j = 0;
  while (i < n && j < m) {
    if (A[i] === B[j]) { push('same', A[i]); i++; j++; }
    else if (L[i + 1][j] >= L[i][j + 1]) push('del', A[i++]);
    else push('add', B[j++]);
  }
  while (i < n) push('del', A[i++]);
  while (j < m) push('add', B[j++]);
  return out;
}

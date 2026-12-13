"""Evaluate legal matching on pipeline/evaluation/matching_scenarios.jsonl.

Each scenario states, from the database itself, the domains it touches, the articles that answer it (ids whose text was
read and checked), whether an answer is expected or the governing law is missing, and whether a follow-up question is
expected. A refusal when an expected article exists is counted as wrong.

  python pipeline/evaluation/run_matching_eval.py <repo_root> <out.json>           offline: no model call
  python pipeline/evaluation/run_matching_eval.py <repo_root> <out.json> --live    with the configured provider (Groq)
  PACE=<seconds> waits between live questions; IDS=a,b limits the scenarios; SCENARIOS=matching_heldout.jsonl runs the
  held-out set (written after tuning, never used to tune); SCENARIOS=independent_set.jsonl runs the independent set
  (written and frozen before the second round of engine changes, never used to tune).

Offline, no model is called: the scores are for retrieval, classification and missing-law handling only, and say nothing
about the quality of a live answer. expect_outcome: answer | missing_law | either | clarify (a question too vague to
answer, which must not be routed to a law).
"""
import json
import os
import sys
import time
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from pipeline import api, db  # noqa: E402
from pipeline.intelligence import answer_question  # noqa: E402

live = '--live' in sys.argv
if live:
    api.load_config()
cases = [json.loads(l) for l in (root / 'pipeline/evaluation' / os.getenv('SCENARIOS', 'matching_scenarios.jsonl')).read_text(encoding='utf-8').splitlines() if l.strip()]
only = os.getenv('IDS', '').split(',') if os.getenv('IDS') else None
con = db.connect_ro()
MISSING = ('law_not_in_database', 'governing_law_not_in_database')


class Capture:
    name, model, streams = 'offline', 'none', False

    def answer(self, q, ev, **k):
        self.called = True
        self.evidence = [e['id'] for e in ev]
        return {'claims': [], 'questions': [], 'insufficient_evidence': True}


out = []
for c in cases:
    if only and c['id'] not in only:
        continue
    if live:
        time.sleep(float(os.getenv('PACE', '0')))
    cap = Capture()
    t0 = time.perf_counter()
    try:
        res = answer_question(con, c['question'], provider=None if live else cap, provider_consent=True)
        err = None
    except Exception as e:  # noqa: BLE001
        res, err = {}, repr(e)
    secs = time.perf_counter() - t0
    an = res.get('analysis') or {}
    exp_dom = set(c['expect_domains'])
    found = {d['key'] for d in an.get('domains', [])} | ({res['area']['key']} if res.get('area') else set())
    evidence = [h['id'] for h in res.get('sources') or []] if live else getattr(cap, 'evidence', [])
    exp_art = set(c['expect_articles'])
    cited = {a for cl in res.get('claims') or [] for a in cl['citations']}
    rec = {
        'id': c['id'], 'group': c.get('group'), 'seconds': round(secs, 2), 'error': err,
        'domains_found': sorted(found),
        'domain_recall': (len(exp_dom & found) / len(exp_dom)) if exp_dom else (1.0 if not found else 0.0),
        # Domains found that the scenario does not expect (a contract is implied by many situations and is not counted).
        'extra_domains': sorted(found - exp_dom - {'contract', 'tax'}),
        'evidence_has_expected': (bool(exp_art & set(evidence)) if exp_art else None),
        'expected_articles_in_evidence': sorted(exp_art & set(evidence)),
        'abstention': res.get('abstention'),
        # Offline the stand-in model always abstains, so what is scored is the decision taken before any model call:
        # a missing-law case must stop with a missing-law abstention; an answerable case must reach the model with
        # evidence; a vague question must ask for the facts.
        'missing_handled': ((res.get('abstention') in MISSING) if c['expect_outcome'] == 'missing_law' else
                            (getattr(cap, 'called', False) if not live else res.get('abstention') not in MISSING)
                            if c['expect_outcome'] == 'answer' else
                            (res.get('abstention') == 'needs_facts') if c['expect_outcome'] == 'clarify' else None),
        'sufficiency': an.get('sufficiency'),
        'follow_ups': [f['question'] for f in an.get('follow_ups', [])],
        'follow_up_ok': bool(an.get('follow_ups')) == c['expect_follow_ups'],
        'provisions': len(res.get('provisions') or []),
        'subquestions': [(s['key'], s['status']) for s in an.get('subquestions', [])],
    }
    if live:
        answered = bool(res.get('claims'))
        rec.update({
            'answered': answered,
            # A refusal when an expected article exists is wrong; an answer when the governing law is missing is wrong.
            'outcome_ok': (answered if c['expect_outcome'] == 'answer' else (not answered and rec['missing_handled'])),
            'cites_expected': bool(cited & exp_art) if exp_art else None,
            'citations_in_evidence': cited <= set(evidence),
            'claims': [{'text': cl['text'], 'citations': cl['citations']} for cl in res.get('claims') or []],
            'findings': [(f['status'], f['text'][:120]) for f in res.get('findings') or []],
            'dropped': [(d['reason'], d['text'][:100]) for d in (res.get('validation') or {}).get('dropped', [])],
            'model': res.get('model'), 'first_claim_ms': ((res.get('validation') or {}).get('timings') or {}).get('first_claim_ms'),
        })
    out.append(rec)
    print(f"{c['id']:30s} {secs:5.2f}s dom={rec['domain_recall']:.2f} ev={rec['evidence_has_expected']} "
          f"miss={rec['missing_handled']} fu={rec['follow_up_ok']}"
          + (f" ans={rec['answered']} ok={rec['outcome_ok']} cite={rec['cites_expected']}" if live else '') + (f' {err}' if err else ''), flush=True)


def rate(key, rows):
    vals = [r[key] for r in rows if r.get(key) is not None]
    return f'{sum(bool(v) for v in vals)}/{len(vals)}' if vals else 'n/a'


summary = {
    'scenarios': len(out),
    'domain_recall_mean': round(sum(r['domain_recall'] for r in out) / max(len(out), 1), 3),
    'domain_recall_full': f"{sum(r['domain_recall'] == 1 for r in out)}/{len(out)}",
    'scenarios_with_extra_domains': sum(1 for r in out if r['extra_domains']),
    'evidence_has_expected': rate('evidence_has_expected', out),
    'missing_law_handled': rate('missing_handled', out),
    'follow_up_ok': rate('follow_up_ok', out),
    'median_seconds': sorted(r['seconds'] for r in out)[len(out) // 2] if out else None,
}
if live:
    summary.update({'outcome_ok': rate('outcome_ok', out), 'cites_expected': rate('cites_expected', out),
                    'citations_in_evidence': rate('citations_in_evidence', out),
                    'errors': sum(1 for r in out if r['error'])})
print(json.dumps(summary, ensure_ascii=False))
Path(sys.argv[2]).write_text(json.dumps({'summary': summary, 'results': out}, ensure_ascii=False, indent=1), encoding='utf-8')

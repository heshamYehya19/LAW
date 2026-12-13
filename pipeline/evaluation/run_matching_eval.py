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
import re
import sys
import time
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from pipeline import api, db  # noqa: E402
from pipeline.intelligence import answer_question  # noqa: E402

live = '--live' in sys.argv or '--stand-in' in sys.argv
stand_in = '--stand-in' in sys.argv
if live and not stand_in:
    api.load_config()
cases = [json.loads(l) for l in (root / 'pipeline/evaluation' / os.getenv('SCENARIOS', 'matching_scenarios.jsonl')).read_text(encoding='utf-8').splitlines() if l.strip()]
only = os.getenv('IDS', '').split(',') if os.getenv('IDS') else None
con = db.connect_ro()
_law = {}


def law_of(aid):
    if aid not in _law:
        row = con.execute('SELECT legislation_id FROM articles WHERE id = ?', (aid,)).fetchone()
        _law[aid] = row[0] if row else None
    return _law[aid]


MISSING = ('law_not_in_database', 'governing_law_not_in_database')


class StandIn:
    """--stand-in: runs the live suite end to end with no model call. Each answer is the opening sentence of the first
    evidence item, cited to it: this checks the suite, the context and the validation path, never answer quality."""
    name, model, streams = 'stand-in', 'quote-first-source', False

    def answer(self, q, ev, **k):
        if not ev:
            return {'claims': [], 'questions': [], 'insufficient_evidence': True}
        first = re.split(r'(?<=[.؛:])\s', ' '.join(ev[0]['text'].split()))[0][:300]
        return {'claims': [{'text': first, 'citations': [ev[0]['ref']]}], 'questions': [], 'insufficient_evidence': False}


class Capture:
    name, model, streams = 'offline', 'none', False

    def answer(self, q, ev, **k):
        self.called = True
        self.evidence = [e['id'] for e in ev]
        return {'claims': [], 'questions': [], 'insufficient_evidence': True}


out = []
# Live runs resume: results already in the output file are kept and not asked again (the daily token cap can end a run).
done = {}
if live and Path(sys.argv[2]).exists():
    done = {r['id']: r for r in json.loads(Path(sys.argv[2]).read_text(encoding='utf-8')).get('results', []) if not r.get('error')}
limited = 0
for c in cases:
    if only and c['id'] not in only:
        continue
    if c['id'] in done:
        out.append(done[c['id']])
        continue
    if live:
        if limited >= 2:
            print('stopping: the provider is rate-limited (rerun later; finished questions are kept)', flush=True)
            break
        time.sleep(0 if stand_in else float(os.getenv('PACE', '0')))
    cap = Capture()
    t0 = time.perf_counter()
    try:
        res = answer_question(con, c['question'], provider=StandIn() if stand_in else None if live else cap, provider_consent=True,
                              context=c.get('context') or None)
        err = None
    except Exception as e:  # noqa: BLE001
        res, err = {}, repr(e)
        limited = limited + 1 if '429' in err else 0
    secs = time.perf_counter() - t0
    an = res.get('analysis') or {}
    exp_dom = set(c['expect_domains'])
    outcome = 'answer' if c['expect_outcome'] == 'partial' else c['expect_outcome']
    found = {d['key'] for d in an.get('domains', [])} | ({res['area']['key']} if res.get('area') else set())
    evidence = [h['id'] for h in res.get('sources') or []] if live else getattr(cap, 'evidence', [])
    evidence_ids = evidence
    exp_art = set(c['expect_articles'])
    cited = {a for cl in res.get('claims') or [] for a in cl['citations']}
    rec = {
        'id': c['id'], 'group': c.get('group'), 'seconds': round(secs, 2), 'error': err,
        'domains_found': sorted(found),
        'domain_recall': (len(exp_dom & found) / len(exp_dom)) if exp_dom else (1.0 if not found else 0.0),
        # Domains found that the scenario does not expect (a contract is implied by many situations and is not counted).
        'extra_domains': sorted(found - exp_dom - {'contract', 'tax'}),
        # A domain the question's words suggest but the situation is not about («عقد الزواج» is not contract law).
        'forbidden_found': sorted(found & set(c.get('forbid_domains') or [])),
        'expected_rank': next((i + 1 for i, a in enumerate(evidence_ids) if a in set(c['expect_articles'])), None),
        # Share of the evidence from the laws of the expected articles (a precision proxy for cases with expected articles).
        'evidence_precision': (round(sum(1 for a in evidence_ids if law_of(a) in {law_of(x) for x in c['expect_articles']}) / len(evidence_ids), 2)
                               if c['expect_articles'] and evidence_ids else None),
        'evidence_has_expected': (bool(exp_art & set(evidence)) if exp_art else None),
        'expected_articles_in_evidence': sorted(exp_art & set(evidence)),
        'abstention': res.get('abstention'),
        # Offline the stand-in model always abstains, so what is scored is the decision taken before any model call:
        # a missing-law case must stop with a missing-law abstention; an answerable case must reach the model with
        # evidence; a vague question must ask for the facts.
        'missing_handled': ((res.get('abstention') in MISSING) if outcome == 'missing_law' else
                            (getattr(cap, 'called', False) if not live else res.get('abstention') not in MISSING)
                            if outcome == 'answer' else
                            (res.get('abstention') == 'needs_facts') if outcome == 'clarify' else None),
        'sufficiency': an.get('sufficiency'),
        'follow_ups': [f['question'] for f in an.get('follow_ups', [])],
        'follow_up_ok': bool(an.get('follow_ups') or (res.get('questions') if not live else None)) == c['expect_follow_ups'],
        'provisions': len(res.get('provisions') or []),
        'subquestions': [(s['key'], s['status']) for s in an.get('subquestions', [])],
    }
    if live and not err:
        answered = bool(res.get('claims'))
        val = res.get('validation') or {}
        raw_claims = (res.get('diagnosis') or {}).get('raw_claims') or 0
        rec.update({
            # A refusal when the expected articles reached the model is a false refusal.
            'false_refusal': (not answered and outcome == 'answer' and bool(rec['evidence_has_expected'])) if exp_art else None,
            # Share of the model's sentences the checks dropped (unsupported details), per question.
            'unsupported_rate': round(len(val.get('dropped', [])) / raw_claims, 2) if raw_claims else None,
            'diagnosis': (res.get('diagnosis') or {}).get('stage'),
            'provisions_shown': bool(res.get('provisions')),
            'claim_support': res.get('claim_support'),
            'answers_each_part': (len(res.get('claims') or []) >= len(an.get('parts') or [])) if an.get('parts') else None,
            'total_ms': (val.get('timings') or {}).get('total_ms'),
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


def rate_top(rows, k):
    vals = [r['expected_rank'] for r in rows if r['evidence_has_expected'] is not None]
    return f"{sum(1 for v in vals if v and v <= k)}/{len(vals)}" if vals else 'n/a'


def rate(key, rows):
    vals = [r[key] for r in rows if r.get(key) is not None]
    return f'{sum(bool(v) for v in vals)}/{len(vals)}' if vals else 'n/a'


summary = {
    'scenarios': len(out),
    'domain_recall_mean': round(sum(r['domain_recall'] for r in out) / max(len(out), 1), 3),
    'domain_recall_full': f"{sum(r['domain_recall'] == 1 for r in out)}/{len(out)}",
    'scenarios_with_extra_domains': sum(1 for r in out if r['extra_domains']),
    'forbidden_domain_found': sum(1 for r in out if r['forbidden_found']),
    'expected_article_top5': rate_top(out, 5),
    'evidence_precision_mean': (round(sum(r['evidence_precision'] for r in out if r['evidence_precision'] is not None) /
                                      max(1, sum(1 for r in out if r['evidence_precision'] is not None)), 2)),
    'evidence_has_expected': rate('evidence_has_expected', out),
    'missing_law_handled': rate('missing_handled', out),
    'follow_up_ok': rate('follow_up_ok', out),
    'median_seconds': sorted(r['seconds'] for r in out)[len(out) // 2] if out else None,
}
if live:
    rows = [r for r in out if not r.get('error')]
    rates = [r['unsupported_rate'] for r in rows if r.get('unsupported_rate') is not None]
    kinds = [k for r in rows for k in (r.get('claim_support') or [])]
    summary.update({'outcome_ok': rate('outcome_ok', rows), 'cites_expected': rate('cites_expected', rows),
                    'citations_in_evidence': rate('citations_in_evidence', rows),
                    'false_refusals': rate('false_refusal', rows),
                    'unsupported_claim_rate_mean': round(sum(rates) / len(rates), 2) if rates else None,
                    'claim_support': {k: kinds.count(k) for k in sorted(set(kinds))},
                    'answers_each_part': rate('answers_each_part', rows),
                    'total_ms_median': sorted(r['total_ms'] for r in rows if r.get('total_ms'))[len(rows) // 2] if rows and all(r.get('total_ms') for r in rows) else None,
                    'errors': sum(1 for r in out if r.get('error'))})
print(json.dumps(summary, ensure_ascii=False))
Path(sys.argv[2]).write_text(json.dumps({'summary': summary, 'results': out}, ensure_ascii=False, indent=1), encoding='utf-8')

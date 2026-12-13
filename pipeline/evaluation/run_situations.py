"""Run the 15 situation scenarios live and record law, claims, citations and timing. Usage: python pipeline/evaluation/run_situations.py <repo_root> <out.json> [runs] [ids,...]; PACE=<seconds> waits between questions (Groq per-minute limits)."""
import json, os, sys, time
from pathlib import Path

root = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(root))
from pipeline import api, db  # noqa
from pipeline.intelligence import answer_question  # noqa

api.load_config()
runs = int(sys.argv[3]) if len(sys.argv) > 3 else 1
cases = [json.loads(l) for l in Path(os.getenv('CASES', str(root / 'pipeline/evaluation/situations.jsonl'))).read_text(encoding='utf-8').splitlines() if l.strip()]
only = sys.argv[4].split(',') if len(sys.argv) > 4 else None
con = db.connect_ro()
out = []
for r in range(runs):
    for case in cases:
        if only and case['id'] not in only:
            continue
        import os; time.sleep(float(os.getenv('PACE', '0')))
        t0 = time.perf_counter(); first = {}

        def ev(name, data):
            if name == 'claims' and 'claims' not in first:
                first['claims'] = time.perf_counter() - t0
        try:
            res = answer_question(con, case['question'], on_event=ev, provider_consent=True)
            err = None
        except Exception as e:  # noqa
            res, err = {}, repr(e)
        dt = time.perf_counter() - t0
        src = {h['id']: (h['legislation']['title'], h['article'].get('number'), h['article']['text'][:300]) for h in res.get('sources') or []}
        claims = [{'kind': c.get('kind'), 'text': c['text'], 'cites': [(a, src.get(a, ('?',))[0][:40], src.get(a, (0, None))[1]) for a in c['citations']]}
                  for c in res.get('claims') or []]
        laws = res.get('applicable_laws') or []
        ok_law = (not case['expect'] and res.get('insufficient_evidence')) or any(any(e in l for l in laws) for e in case['expect'])
        rec = {'run': r, 'id': case['id'], 'seconds': round(dt, 2), 'first_claims_s': round(first.get('claims', 0), 2),
               'area': (res.get('area') or {}).get('key'), 'insufficient': res.get('insufficient_evidence'), 'laws': laws,
               'right_law_or_refusal': bool(ok_law), 'n_claims': len(claims), 'claims': claims,
               'dropped': (res.get('validation') or {}).get('dropped'), 'reattributed': (res.get('validation') or {}).get('citations_reattributed', 0),
               'model': res.get('model'), 'error': err, 'notice': res.get('notice'), 'disclosure': (res.get('evidence_disclosure') or {}).get('notice')}
        out.append(rec)
        print(f"{r} {case['id']:20s} {dt:5.2f}s first={rec['first_claims_s']:4.2f} ok={rec['right_law_or_refusal']} n={len(claims)} drop={len(rec['dropped'] or [])} reattr={rec['reattributed']} {err or ''}", flush=True)
Path(sys.argv[2]).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding='utf-8')

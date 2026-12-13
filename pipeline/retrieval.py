"""Hybrid legal retrieval: Arabic query analysis -> FTS5/BM25 -> local semantic search -> reciprocal-rank fusion
-> evidence-aware reranking, with explicit legislation / article-number handling and pagination.

Every hit is an existing live article (article_payload shape used by the frontend) plus `signals` that explain why
it was retrieved. Nothing here creates or edits legal text. Inferred article numbers are always flagged as such.
"""
from __future__ import annotations

import math
import os
import re
import threading
from collections import defaultdict

from . import vectors
from .arabic import ORDINALS, article_blocks, is_definition_question, normalize, query_concepts, stem, to_western_digits
from .dialect import restate
from .search import article_payload

ARTICLE_Q = re.compile(r'(?:ال)?ماد[ةه]\s*(?:رقم\s*)?\(?\s*(\d{1,3})\s*\)?|\bم\s*\.?\s*(\d{1,3})\b')
HEAD_WORDS = {'قانون', 'القانون', 'نظام', 'النظام', 'تعليمات', 'التعليمات', 'دستور', 'الدستور', 'لقانون', 'بقانون', 'وقانون'}
TITLE_NOISE = {'رقم', 'لسنه', 'سنه', 'لعام', 'وتعديلاته', 'وتعديلاتها', 'تعديلاته', 'المؤقت', 'وملحقاته', 'م', 'و', 'معدل',
               'المعدل', 'لقانون', 'لنظام', 'لتعليمات', 'قانون', 'القانون', 'نظام', 'النظام', 'تعليمات', 'التعليمات', 'دستور',
               'الدستور', 'الاردني', 'الاردنيه', 'محدث', 'ل'}
RRF_K = 60
RERANK_TOP = int(os.getenv('LAW_RERANK_TOP', '16'))
RERANK_MODEL = os.getenv('LAW_RERANK_MODEL', 'cross-encoder/mmarco-mMiniLMv2-L12-H384-v1')
LEXICAL_POOL = 1500
CHAMPION_RANK = 6
RARE_DF = 5  # of ~5,000 live articles
SEMANTIC_POOL = 150


# ---------------------------------------------------------------- query analysis

def article_numbers(q: str) -> list[int]:
    qn = to_western_digits(q)
    nums = [int(a or b) for a, b in ARTICLE_Q.findall(qn)]
    n = normalize(qn).split()
    for i, tok in enumerate(n[:-1]):
        if tok in ('الماده', 'ماده') and n[i + 1] in ORDINALS:
            nums.append(ORDINALS[n[i + 1]])
    return list(dict.fromkeys(nums))


def strip_article_refs(q: str) -> str:
    qn = ARTICLE_Q.sub(' ', to_western_digits(q))
    return ' '.join(t for t in qn.split() if normalize(t) not in ORDINALS)


_title_lock = threading.Lock()
_title_cache: dict = {}


def _legislation_titles(con) -> list[dict]:
    key = id(con), con.execute('SELECT COUNT(*), MAX(updated_at) FROM legislation').fetchone()
    with _title_lock:
        if key not in _title_cache:
            rows = []
            for r in con.execute('SELECT id, official_title, leg_type, year, number FROM legislation'):
                title = re.sub(r'(?<=[^\W\d_])(?=\d)|(?<=\d)(?=[^\W\d_])', ' ', to_western_digits(r[1]))  # لسنة1998 -> لسنة 1998
                toks = [t for t in normalize(title).split() if not t.isdigit() and t not in TITLE_NOISE and len(t) > 1]
                core = [stem(t) for t in toks]
                rows.append({'id': r[0], 'title': r[1], 'type': r[2], 'year': r[3], 'number': r[4], 'core': core,
                             'amending': r[2] in ('amending_law', 'amending_regulation') or 'معدل' in normalize(r[1]).split(),
                             'constitution': r[2] == 'constitution'})
            _title_cache.clear()
            _title_cache[key] = rows
        return _title_cache[key]


def detect_legislation(con, q: str) -> dict:
    """Legislation named in the question. explicit = named after قانون/نظام/تعليمات/الدستور (filter);
    soft = all title words occur somewhere in the question (ranking boost only)."""
    toks = normalize(to_western_digits(q)).split()
    stems = [stem(t) for t in toks]
    years = {int(t) for t in toks if t.isdigit() and 1900 <= int(t) <= 2100}
    explicit, soft = [], []
    head_pos = [i for i, t in enumerate(toks) if t in HEAD_WORDS]
    wants_amending = any(t in ('معدل', 'المعدل', 'تعديل') for t in toks)
    for leg in _legislation_titles(con):
        if leg['constitution'] and any(t in ('الدستور', 'دستور', 'الدستوري') for t in toks):
            explicit.append((10, leg))
            continue
        core = leg['core']
        if not core:
            continue
        # explicit: the title words follow a head word, in order, allowing small gaps
        for hp in head_pos:
            window = stems[hp + 1: hp + 1 + len(core) + 3]
            j = 0
            for s in window:
                if j < len(core) and (s == core[j] or (len(core[j]) > 3 and s.startswith(core[j]))):
                    j += 1
            if j == len(core):
                score = len(core) + (1 if leg['year'] in years else 0) - (0 if wants_amending or not leg['amending'] else 5)
                explicit.append((score, leg))
                break
        else:
            if len(core) >= 2 and all(c in stems for c in core):
                # contiguous title words plus the legislation's year (e.g. "العفو العام لسنة 2024") name it explicitly
                joined = ' '.join(stems)
                if leg['year'] in years and ' '.join(core) in joined:
                    explicit.append((len(core) + 1, leg))
                else:
                    soft.append((len(core), leg))
    explicit.sort(key=lambda x: -x[0])
    best = [l for s, l in explicit if s == explicit[0][0]] if explicit else []
    related = [l for s, l in explicit if l not in best]
    # A named base law also brings its amending laws (they change its text); never the other way round.
    if best and not wants_amending:
        names = {' '.join(l['core']) for l in best}
        related += [l for l in _legislation_titles(con) if l['amending'] and ' '.join(l['core']) in names and l not in best]
    return {'explicit': [l['id'] for l in best], 'related': list(dict.fromkeys(l['id'] for l in related)),
            'soft': [l['id'] for s, l in sorted(soft, key=lambda x: -x[0])], 'titles': {l['id']: l['title'] for l in best}}


def analyze(con, q: str) -> dict:
    nums = article_numbers(q)
    rest = strip_article_refs(q) if nums else q
    legs = detect_legislation(con, q)
    formal = restate(rest)
    concepts = query_concepts(rest)
    if formal != rest:  # formal wording adds vocabulary; the dialect concepts and their expansions are kept
        # A dialect word that (almost) never occurs in the corpus would get the highest IDF weight and sink every article.
        concepts = [alts for alts in concepts if max(_df(con, a) for a in alts) > 2]
        seen = {a for alts in concepts for a in alts}
        concepts += [alts for alts in query_concepts(formal) if not set(alts) & seen]
    concepts = [_with_unprefixed(con, alts) for alts in concepts]
    # Words that only name the legislation are not evidence inside its articles.
    if legs['explicit']:
        named = [l for l in _legislation_titles(con) if l['id'] in legs['explicit']]
        title_stems = {c for l in named for c in l['core']}
        title_nums = {str(v) for l in named for v in (l['year'], l['number']) if v}
        concepts = [alts for alts in concepts if not set(alts) <= title_stems and not (alts[0].isdigit() and alts[0] in title_nums)]
    return {'question': q, 'formal': formal, 'article_numbers': nums, 'concepts': concepts, 'legislation': legs,
            'definition': is_definition_question(q)}


# ---------------------------------------------------------------- lexical

def _fts_query(terms: list[str]) -> str:
    return ' OR '.join(f'"{t}"*' for t in terms if t)


def _scoring_token(token: str) -> str:
    """Recover a word glued to a leading OCR section digit for positional scoring only."""
    if re.match(r'^\d+[\u0621-\u064a]', token):
        return stem(re.sub(r'^\d+', '', token))
    return token


_df_cache: dict = {}


def _df(con, term: str) -> int:
    key = (id(con), term)
    if key not in _df_cache:
        if len(_df_cache) > 20000:
            _df_cache.clear()
        _df_cache[key] = con.execute('SELECT COUNT(*) FROM articles_fts WHERE articles_fts MATCH ?', (f'body:"{term}"*',)).fetchone()[0]
    return _df_cache[key]


def _with_unprefixed(con, alts: list[str]) -> list[str]:
    """Add the bare word of a token written with an attached preposition (بحبس -> حبس, لتأسيس -> تأسيس). The stemmer keeps
    these letters because they are often radicals (بضاعه, لغه), so the corpus decides: the bare word must be far more common."""
    out = list(alts)
    for a in alts:
        if len(a) >= 4 and a[0] in 'بلكف' and not a.isdigit():
            bare = stem(a[1:])
            if len(bare) >= 3 and bare not in out and _df(con, bare) >= 3 * max(1, _df(con, a)) and _df(con, bare) <= 1500:
                out.append(bare)
    # Personal verb endings (دفعت -> دفع, ضربني -> ضرب): same corpus test.
    for a in alts:
        for suf in ('تها', 'ته', 'ني', 'لي', 'ت', 'نا'):
            if a.endswith(suf) and len(a) - len(suf) >= 3:
                bare = a[:-len(suf)]
                if bare not in out and _df(con, bare) >= 3 * max(1, _df(con, a)) and _df(con, bare) <= 1500:
                    out.append(bare)
                break
    return out


def lexical(con, concepts: list[list[str]], allowed_legs: list[int] | None = None, definition: bool = False) -> list[dict]:
    """BM25 candidates scored by IDF-weighted concept coverage, adjacency of query words, and BM25."""
    terms = [t for alts in concepts for t in alts]
    if not terms:
        return []
    n_docs = max(1, con.execute('SELECT COUNT(*) FROM articles_fts').fetchone()[0])
    weights, rare = [], []
    for alts in concepts:
        df = max(_df(con, a) for a in alts) or 0
        weights.append(math.log(1 + n_docs / (1 + df)) if df else 0.0)
        rare.append(df <= RARE_DF)
    # Conversational words almost absent from the legislation would carry the highest IDF. They may help an article that
    # contains them, but an article is not penalised for lacking them.
    total_w = sum(w for w, r in zip(weights, rare) if not r) or sum(weights) or 1.0
    leg_clause, args = '', [_fts_query(terms)]
    if allowed_legs:
        leg_clause = f' AND a.legislation_id IN ({",".join("?" * len(allowed_legs))})'
        args += allowed_legs
    rows = con.execute(
        'SELECT f.rowid AS id, bm25(articles_fts, 0.5, 1.0) AS bm, f.body AS body, a.legislation_id AS leg FROM articles_fts f '
        'JOIN articles a ON a.id=f.rowid WHERE articles_fts MATCH ? AND a.superseded_at IS NULL '
        f"AND a.verification_status != 'rejected'{leg_clause} ORDER BY bm LIMIT {LEXICAL_POOL}", args).fetchall()
    if not rows:
        return []
    best_bm = min(r['bm'] for r in rows) or -1.0
    out = []
    for r in rows:
        body = [_scoring_token(token) for token in r['body'].split()]
        pos = defaultdict(list)
        for i, tok in enumerate(body):
            pos[tok].append(i)
        matched, hit_pos = [], []
        for ci, alts in enumerate(concepts):
            ps = [p for tok, plist in pos.items() if any(tok.startswith(a) for a in alts) for p in plist]
            if ps:
                matched.append(ci)
                hit_pos.append(ps)
        if not matched:
            continue
        coverage = min(1.0, sum(weights[i] for i in matched) / total_w)
        # proximity: concepts that occur within a short window of each other (phrases, definitions)
        prox = 0.0
        for a in range(len(hit_pos)):
            for b in range(a + 1, len(hit_pos)):
                gap = min((abs(x - y) for x in hit_pos[a][:50] for y in hit_pos[b][:50]), default=999)
                if gap <= 3:
                    prox += 1.0
                elif gap <= 12:
                    prox += 0.4
        pairs = max(1, len(concepts) * (len(concepts) - 1) / 2)
        score = 2.0 * coverage + 0.8 * min(1.0, prox / pairs) + 0.6 * (r['bm'] / best_bm)
        if definition:
            # definitional wording: "<term> هو/هي/هم ..." or "يقصد ب<term>" near a query concept
            for ps in hit_pos:
                if any(p + 1 < len(body) and body[p + 1] in ('هو', 'هي', 'هم') or (p > 0 and body[p - 1] in ('يقصد', 'يعني', 'تعني', 'يعتبر', 'يعد'))
                       for p in ps[:50]):
                    score += 0.8
                    break
        out.append({'id': r['id'], 'leg': r['leg'], 'score': score, 'coverage': coverage, 'matched': [concepts[i][0] for i in matched],
                    'bm25': r['bm']})
    out.sort(key=lambda x: -x['score'])
    return out


# ---------------------------------------------------------------- article numbers

_num_cache: dict = {}


SHORT_TITLE_RE = re.compile(r'يسمي\s+هذا\s+(?:القانون|النظام|التعليمات)|تسمي\s+هذه\s+التعليمات')


def _ocr_read(label: str, text: str) -> int | None:
    m = re.search('«([^»]*)»', label or '')
    cands = []
    if m:
        cands.append(m.group(1))
    head = normalize(text[:60])
    hm = re.match(r'\s*الماده\s*(\d{1,3})\b', head)
    if hm:
        cands.append(hm.group(1))
    for c in cands:
        d = re.sub(r'\D', '', to_western_digits(c))
        if d and len(d) <= 3 and int(d) > 0:
            return int(d)
    return None


def inferred_numbers(con, leg_id: int) -> dict[int, dict]:
    """article id -> {'number', 'basis'} for legislation whose OCR did not yield reliable article numbers.
    Basis 'ocr_and_sequence' = the OCR-read number agrees with the sequence position; 'sequence' = position only.
    These are candidates for lookup, never stored or shown as official numbers."""
    key = (id(con), leg_id)
    if key in _num_cache:
        return _num_cache[key]
    rows = con.execute("SELECT id, document_version_id, kind, article_number, article_label, text FROM articles "
                       "WHERE legislation_id=? AND superseded_at IS NULL AND kind != 'preamble' ORDER BY document_version_id, seq", (leg_id,)).fetchall()
    result: dict[int, dict] = {}
    by_version = defaultdict(list)
    for r in rows:
        by_version[r[1]].append(r)
    for version_rows in by_version.values():
        reads = [r[3] if r[2] == 'article' and r[3] else _ocr_read(r[4], r[5]) for r in version_rows]
        # starting offset that best explains the first reads
        best_off, best_hits = 0, -1
        for off in range(-2, 11):
            hits = sum(1 for i, v in enumerate(reads[:20]) if v == i + 1 + off)
            if hits > best_hits:
                best_off, best_hits = off, hits
        # The short-title article («يسمى هذا القانون/النظام») is article 1 of Jordanian legislation: it anchors the
        # sequence when OCR misreads the first headings (amending laws included, whose article 1 is also the title).
        anchored = bool(version_rows) and bool(SHORT_TITLE_RE.search(normalize(version_rows[0][5][:300])))
        if anchored:
            best_off = 0
        prev = best_off
        for i, r in enumerate(version_rows):
            expected = prev + 1
            v = reads[i]
            nxt = reads[i + 1: i + 3]
            number = expected
            if r[2] == 'article' and r[3]:
                number = r[3]
            elif v and v != expected and not (anchored and i == 0) and prev < v <= expected + 5 and (v + 1 in nxt or v + 2 in nxt):
                number = v  # re-synchronise after merged / missed article headings
            basis = 'official' if (r[2] == 'article' and r[3]) else ('ocr_and_sequence' if v == number else 'sequence')
            result[r[0]] = {'number': number, 'basis': basis}
            prev = number
    _num_cache[key] = result
    return result


def lookup_articles(con, nums: list[int], legs: list[int]) -> list[dict]:
    """Articles matching explicit numbers: official numbers first, then text headings, then inferred numbers."""
    found: list[dict] = []
    seen: set[int] = set()

    def add(aid, basis, num):
        if aid not in seen:
            seen.add(aid)
            found.append({'id': aid, 'basis': basis, 'number': num})

    leg_clause = f' AND legislation_id IN ({",".join("?" * len(legs))})' if legs else ''
    for n in nums:
        for (aid,) in con.execute(f"SELECT id FROM articles WHERE superseded_at IS NULL AND kind='article' AND article_number=?{leg_clause} ORDER BY legislation_id, seq", (n, *legs)):
            add(aid, 'official', n)
        if not legs:
            continue
        official = {r[0] for r in con.execute(f"SELECT DISTINCT legislation_id FROM articles WHERE superseded_at IS NULL AND kind='article' AND article_number IS NOT NULL{leg_clause}", legs)}
        for leg in legs:
            if leg in official:
                continue
            for aid, info in inferred_numbers(con, leg).items():
                if info['number'] == n:
                    add(aid, 'inferred_' + info['basis'], n)
    return found


# ---------------------------------------------------------------- reranking

_ce_lock = threading.Lock()
_ce: dict = {}


def rerank_enabled() -> bool:
    return os.getenv('LAW_RERANK', 'auto').lower() not in ('0', 'false', 'off')


def _cross_encoder():
    with _ce_lock:
        if RERANK_MODEL not in _ce:
            from sentence_transformers import CrossEncoder  # optional dependency
            _ce[RERANK_MODEL] = CrossEncoder(RERANK_MODEL, device='cpu', max_length=512)
        return _ce[RERANK_MODEL]


def _ranker():
    """int8 copy of the cross-encoder, used only to order candidates (2-3x faster on CPU). Citation checks keep the
    full-precision model: their score thresholds were measured on it."""
    ce = _cross_encoder()
    if os.getenv('LAW_RERANK_INT8', '1') == '0':
        return ce
    with _ce_lock:
        if 'int8' not in _ce:
            try:
                import copy
                import torch
                fast = copy.copy(ce)
                fast._modules = dict(ce._modules)  # separate module table, so the original keeps its float model
                fast.model = torch.ao.quantization.quantize_dynamic(copy.deepcopy(ce.model), {torch.nn.Linear}, dtype=torch.qint8)
                _ce['int8'] = fast
            except Exception:  # noqa: BLE001  (unsupported CPU/backend: keep full precision)
                _ce['int8'] = ce
        return _ce['int8']


def _passages_for(con, aid: int, concepts: list[list[str]]) -> list[str]:
    """What the cross-encoder reads for an article: its best window; for a record in which OCR merged several articles, the
    best window of the two most relevant ones separately, so that one rule is not diluted by its unrelated neighbour."""
    title, text = con.execute('SELECT l.official_title, a.text FROM articles a JOIN legislation l ON l.id=a.legislation_id WHERE a.id=?', (aid,)).fetchone()
    terms = [t for alts in concepts for t in alts]
    def hits(w):
        return sum(1 for tok in normalize(w).split() for t in terms if tok.startswith(t))
    bodies = [b for _, b in article_blocks(text)]
    if len(bodies) < 2:
        bodies = [text]
    best = [max(vectors.windows(b, 700, 100) or [''], key=hits) for b in bodies]
    return [f'{title}: {w}' for w in sorted(best, key=hits, reverse=True)[:2]]


def rerank(con, question: str, ordered: list[int], concepts: list[list[str]]) -> tuple[list[int], dict[int, float], str | None]:
    """Cross-encoder relevance for the top candidates, fused with the first-stage order by RRF."""
    if not rerank_enabled() or len(ordered) < 2:
        return ordered, {}, None
    head = ordered[:RERANK_TOP]
    try:
        ce = _ranker()
        pairs = [(i, p) for i, a in enumerate(head) for p in _passages_for(con, a, concepts)]
        scores = [float('-inf')] * len(head)
        for (i, _), s in zip(pairs, ce.predict([(question, p) for _, p in pairs], batch_size=16, show_progress_bar=False)):
            scores[i] = max(scores[i], float(s))
    except Exception as exc:
        return ordered, {}, f'rerank_unavailable: {type(exc).__name__}'
    ce_rank = {a: r for r, a in enumerate(sorted(head, key=lambda a: -float(scores[head.index(a)])), 1)}
    fused = {a: 1 / (RRF_K + i) + 1 / (RRF_K + ce_rank[a]) for i, a in enumerate(head, 1)}
    new_head = sorted(head, key=lambda a: -fused[a])
    return new_head + ordered[RERANK_TOP:], {a: float(scores[i]) for i, a in enumerate(head)}, None


# ---------------------------------------------------------------- fusion

def _semantic(con, question: str, allowed_legs: list[int] | None) -> tuple[list[tuple[float, int]], str | None]:
    if not vectors.semantic_enabled():
        return [], 'vector_index_unavailable'
    try:
        index = vectors.get_index(con)
        allowed = None
        if allowed_legs:
            allowed = {r[0] for r in con.execute(f'SELECT id FROM articles WHERE superseded_at IS NULL AND legislation_id IN ({",".join("?" * len(allowed_legs))})', allowed_legs)}
        return index.search(question, SEMANTIC_POOL, allowed), None
    except Exception as exc:  # model missing, index for another corpus, ...
        return [], f'semantic_unavailable: {type(exc).__name__}'


def retrieve(con, question: str, page: int = 1, page_size: int = 20, legislation_id: int | None = None,
             on_candidates=None, scope_ids: list[int] | None = None) -> dict:
    """All articles that match the question, best first, paginated. `total` counts every matching article.
    scope_ids limits the search to those legislation ids (the area of law of a real-life situation) unless the question
    names a legislation itself."""
    qa = analyze(con, question)
    legs = qa['legislation']
    scope = [legislation_id] if legislation_id else (legs['explicit'] + legs['related'] if legs['explicit'] else (scope_ids or None))
    lex = lexical(con, qa['concepts'], scope, qa['definition'])
    sem_query = qa['formal']
    sem, sem_note = _semantic(con, sem_query, scope) if (qa['concepts'] or not qa['article_numbers']) else ([], None)
    # Evidence gates: lexical candidates must cover a meaningful share of the question; semantic candidates must be
    # close to the best semantic match (scores of e5-type models are compressed, so the gate is relative).
    n_concepts = len(qa['concepts'])
    min_cov = 0.0 if n_concepts <= 1 else (0.34 if n_concepts <= 3 else 0.4)
    lex_ok = [c for c in lex if c['coverage'] >= min_cov]
    sem_ok = [(s, a) for s, a in sem if sem and s >= sem[0][0] - 0.06]
    scores: dict[int, float] = defaultdict(float)
    signals: dict[int, dict] = defaultdict(dict)
    for rank, c in enumerate(lex_ok, 1):
        scores[c['id']] += 1.0 / (RRF_K + rank)
        signals[c['id']].update(lexicalRank=rank, coverage=round(c['coverage'], 3), matchedTerms=c['matched'])
    for rank, (s, aid) in enumerate(sem_ok, 1):
        scores[aid] += 1.0 / (RRF_K + rank)
        signals[aid].update(semanticRank=rank, semanticSimilarity=round(s, 4))
    # Rerank: agreement of both retrievers and strong lexical coverage are the most reliable evidence signals.
    leg_of = {}
    if scores:
        ids = list(scores)
        for i in range(0, len(ids), 900):
            chunk = ids[i:i + 900]
            leg_of.update({r[0]: r[1] for r in con.execute(f'SELECT id, legislation_id FROM articles WHERE id IN ({",".join("?" * len(chunk))})', chunk)})
    for aid in list(scores):
        sg = signals[aid]
        bonus = 0.0
        if 'lexicalRank' in sg and 'semanticRank' in sg:
            bonus += 0.004
        bonus += 0.006 * sg.get('coverage', 0.0)
        if not scope and leg_of.get(aid) in legs['soft']:
            bonus += 0.002
        scores[aid] += bonus
        sg['rrf'] = round(scores[aid], 5)
    ordered = sorted(scores, key=lambda a: (-scores[a], a))
    if on_candidates and ordered and not qa['article_numbers']:
        on_candidates(ordered, qa)  # first-stage result, available before the slower cross-encoder pass
    ordered, ce_scores, rerank_note = rerank(con, sem_query, ordered, qa['concepts'])
    for a, v in ce_scores.items():
        signals[a]['rerankScore'] = round(v, 3)
    # The best article of any single signal is strong evidence on its own; fusion must not push it out of the first results.
    champions = [sem_ok[0][1]] if sem_ok else []
    champions += [lex_ok[0]['id']] if lex_ok else []
    champions += [max(ce_scores, key=ce_scores.get)] if ce_scores else []
    for a in dict.fromkeys(champions):
        if a in ordered[CHAMPION_RANK:]:
            ordered.remove(a)
            ordered.insert(CHAMPION_RANK - 1, a)
    # Explicit article numbers: the requested articles lead; others are kept only as clearly-labelled context.
    lookups = lookup_articles(con, qa['article_numbers'], scope or []) if qa['article_numbers'] else []
    if lookups:
        lead = [l['id'] for l in lookups]
        for l in lookups:
            signals[l['id']].update(articleLookup=l['basis'], requestedNumber=l['number'])
        ordered = lead + [a for a in ordered if a not in lead]
    total = len(ordered)
    page = max(1, page)
    start = (page - 1) * page_size
    hits = []
    for aid in ordered[start:start + page_size]:
        p = article_payload(con, aid)
        if not p:
            continue
        sg = signals[aid]
        p['score'] = sg.get('rrf', 0.0)
        p['matchedTerms'] = sg.get('matchedTerms', [])
        p['signals'] = sg
        if sg.get('articleLookup', '').startswith('inferred'):
            p['article']['inferredNumber'] = sg['requestedNumber']
            p['article']['inferredNumberBasis'] = sg['articleLookup']
        hits.append(p)
    mode = 'keyword_vector_rrf' if sem_ok else 'keyword_fts5'
    reason = None
    if not hits:
        reason = 'article_not_found' if qa['article_numbers'] else ('no_terms' if not qa['concepts'] else 'insufficient_evidence')
    return {'query': question, 'formalQuestion': qa['formal'], 'terms': [a[0] for a in qa['concepts']], 'concepts': qa['concepts'], 'articleNumbers': qa['article_numbers'],
            'legislation': {'explicit': legs['explicit'], 'related': legs['related'], 'soft': legs['soft'][:5], 'titles': legs['titles'],
                            'scoped': bool(scope)},
            'hits': hits, 'total': total, 'page': page, 'page_size': page_size, 'pages': max(1, math.ceil(total / page_size)) if total else 0,
            'mode': mode, 'semanticNote': sem_note, 'reranked': bool(ce_scores), 'rerankNote': rerank_note, 'reason': reason}


def search_compat(con, q: str, limit: int = 5) -> dict:
    """Legacy /api/search response shape (SearchResult in src/lib/api.ts)."""
    r = retrieve(con, q, 1, limit)
    return {'query': r['query'], 'terms': r['terms'], 'articleNumbers': r['articleNumbers'], 'hits': r['hits'], 'mode': r['mode'],
            'reason': r['reason'], 'total': r['total']}


__all__ = ['retrieve', 'search_compat', 'analyze', 'detect_legislation', 'inferred_numbers', 'lookup_articles']

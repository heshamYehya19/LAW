"""Text extraction: PDF text layer first; OCR (Tesseract, Arabic) when the layer is missing or garbled.
Pages are stored individually so every article can be traced to its page in the original file."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import fitz  # PyMuPDF

from . import db
from .arabic import bigrams, clean_extracted, reverse_visual_line, text_quality, token_overlap

EXTRACTOR_VERSION = 'x2'
CROSSCHECK_MIN = 0.75   # min share of OCR words that must also appear in the text layer
TESSDATA = Path(__file__).resolve().parent / 'tessdata'
GOOD_TEXT = 0.55        # document-level text-layer score needed to trust it
MIN_PAGE_CHARS = 40


def tesseract_bin() -> str | None:
    for c in [shutil.which('tesseract'), r'C:\Program Files\Tesseract-OCR\tesseract.exe']:
        if c and Path(c).exists():
            return c
    return None


def ocr_available() -> bool:
    return bool(tesseract_bin()) and (TESSDATA / 'ara.traineddata').exists()


def _tesseract(img: str, page_no: int) -> tuple[int, str, float]:
    env = {**os.environ, 'OMP_THREAD_LIMIT': '1'}  # one thread per tesseract; we parallelize across pages
    r = subprocess.run([tesseract_bin(), img, 'stdout', '--tessdata-dir', str(TESSDATA), '-l', 'ara', '--psm', '4', '-c', 'tessedit_create_tsv=1'],
                       capture_output=True, timeout=300, env=env)
    rows = [l.split('	') for l in r.stdout.decode('utf-8', 'replace').splitlines()[1:]]
    lines: dict = {}
    confs = []
    for x in rows:
        if len(x) == 12 and x[11].strip():
            lines.setdefault((int(x[2]), int(x[3]), int(x[4])), []).append(x[11])
            c = float(x[10])
            if c >= 0:
                confs.append(c)
    text = '\n'.join(' '.join(ws) for _, ws in sorted(lines.items()))
    return page_no, clean_extracted(text), (sum(confs) / len(confs) / 100) if confs else 0.0


def ocr_pages(pdf_path: str, indices: list[int], dpi: int = 300, workers: int = 4) -> list[tuple[int, str, float]]:
    """Render pages sequentially (bounded memory: one pixmap at a time, written to disk), then OCR in parallel
    external processes. Batches keep at most `workers` images on disk at once."""
    out = []
    doc = fitz.open(pdf_path)
    with tempfile.TemporaryDirectory() as td, ThreadPoolExecutor(max_workers=workers) as ex:
        for b in range(0, len(indices), workers):
            jobs = []
            for i in indices[b: b + workers]:
                img = os.path.join(td, f'{i}.png')
                pix = doc[i].get_pixmap(dpi=dpi)
                pix.save(img)
                del pix
                jobs.append(ex.submit(_tesseract, img, i + 1))
            for j in jobs:
                out.append(j.result())
            for f in os.listdir(td):
                os.remove(os.path.join(td, f))
    doc.close()
    return sorted(out)


def extract_version(con, dv, allow_ocr: bool = True, ocr_page_budget: int = 600, dpi: int = 300, workers: int = max(2, (os.cpu_count() or 4) - 1)) -> dict:
    path = db.ROOT / dv['path']
    job = con.execute('INSERT INTO extraction_jobs(document_version_id, extractor_version, status, started_at) VALUES (?,?,?,?)',
                      (dv['id'], EXTRACTOR_VERSION, 'running', db.now())).lastrowid
    con.commit()
    try:
        doc = fitz.open(str(path))
        layer = [(i + 1, clean_extracted(p.get_text())) for i, p in enumerate(doc)]
        q = text_quality('\n'.join(t for _, t in layer))
        nonblank = [t for _, t in layer if len(t.strip()) >= MIN_PAGE_CHARS]
        coverage = len(nonblank) / max(1, len(layer))
        use_layer = q['score'] >= GOOD_TEXT and coverage >= 0.5
        quality = {'text_layer': q, 'page_coverage': round(coverage, 2)}
        method = 'pdf_text'
        if use_layer and ocr_available() and allow_ocr:
            # Cross-check: OCR the 2 densest pages and compare with the text layer. Catches silently corrupted
            # font maps (statistically Arabic but wrong words) and visual-order (reversed) lines.
            sample = sorted(range(len(layer)), key=lambda i: -len(layer[i][1]))[:2]
            ocr_s = ocr_pages(str(path), sample, dpi, workers=2)
            o_txt = '\n'.join(t for _, t, _ in ocr_s)
            l_txt = '\n'.join(layer[i][1] for i in sample)
            overlap = token_overlap(l_txt, o_txt)
            ob = bigrams(o_txt)
            fwd = len(bigrams(l_txt) & ob)
            rev = len(bigrams('\n'.join(reverse_visual_line(x) for x in l_txt.splitlines())) & ob)
            quality['crosscheck'] = {'pages': [i + 1 for i in sample], 'token_overlap': round(overlap, 3), 'bigrams_forward': fwd, 'bigrams_reversed': rev}
            if overlap < CROSSCHECK_MIN:
                use_layer = False
                quality['crosscheck']['verdict'] = 'text layer disagrees with OCR -> using OCR'
            elif rev > fwd * 1.5 and rev >= 5:
                layer = [(no, '\n'.join(reverse_visual_line(x) for x in t.splitlines())) for no, t in layer]
                method = 'pdf_text_reordered'
                quality['crosscheck']['verdict'] = 'visual-order lines reversed to logical order'
            else:
                quality['crosscheck']['verdict'] = 'text layer agrees with OCR'
        if use_layer:
            pages = [(no, t, q['score']) for no, t in layer]
            conf, status = q['score'], 'ok'
        elif allow_ocr and ocr_available() and len(doc) <= ocr_page_budget:
            pages = ocr_pages(str(path), list(range(len(doc))), dpi, workers)
            conf = sum(c for _, _, c in pages) / max(1, len(pages))
            oq = text_quality('\n'.join(t for _, t, _ in pages))
            quality['ocr'] = oq
            method = 'ocr'
            status = 'ok' if conf >= 0.6 and oq['arabic_ratio'] > 0.6 else 'low_quality'
        else:
            reason = 'OCR not available' if not ocr_available() else ('OCR disabled' if not allow_ocr else f'{len(doc)} pages > OCR budget {ocr_page_budget}')
            quality['reason'] = reason
            con.execute('UPDATE extraction_jobs SET status=?, method=NULL, pages=?, quality_json=?, finished_at=? WHERE id=?',
                        ('needs_ocr', len(doc), json.dumps(quality, ensure_ascii=False), db.now(), job))
            con.commit()
            db.log(con, 'warn', 'extract', f'text layer unusable (score {q["score"]}); {reason}', dv['path'])
            return {'job': job, 'status': 'needs_ocr'}
        con.executemany('INSERT INTO pages(extraction_job_id,page_no,method,text,confidence) VALUES (?,?,?,?,?)',
                        [(job, no, method, t, c) for no, t, c in pages])
        con.execute('UPDATE extraction_jobs SET status=?, method=?, pages=?, confidence=?, quality_json=?, finished_at=? WHERE id=?',
                    (status, method, len(pages), round(conf, 3), json.dumps(quality, ensure_ascii=False), db.now(), job))
        con.commit()
        db.log(con, 'info' if status == 'ok' else 'warn', 'extract', f'{method} {len(pages)}p conf={conf:.2f} status={status}', dv['path'])
        return {'job': job, 'status': status, 'method': method}
    except Exception as e:  # noqa: BLE001
        con.execute("UPDATE extraction_jobs SET status='failed', error=?, finished_at=? WHERE id=?", (str(e)[:1000], db.now(), job))
        con.commit()
        db.log(con, 'error', 'extract', str(e), dv['path'])
        return {'job': job, 'status': 'failed'}

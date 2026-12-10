"""Provenance: the SHA-256 of every input, run product, run file read, figure and report module, hashed at report time.

Recorded hashes (check_data.json, summary.json) are compared with the files as they are now; a mismatch is shown, never
hidden. The machine record carries this table so the verifier can recompute every entry.
"""
from pathlib import Path

from .util import PKG_DIR, code_sha256, sha256


def _row(kind, label, path, recorded=None):
    p = Path(path)
    now = sha256(p) if p.is_file() else None
    return {'kind': kind, 'label': label, 'path': str(path), 'sha256_now': now, 'sha256_recorded': recorded,
            'state': ('MISSING' if now is None else 'UNCHANGED' if recorded in (None, now) else 'CHANGED')}


def build(run, rec):
    rows = []
    for f in run.json('check_data.json').get('files', []):
        rows.append(_row('input', f['role'], run.checkout_path(f['path']), f.get('sha256')))
    req, rpath, _, rsha = run.request()
    if rpath is not None:
        rows.append(_row('input', 'request', rpath, rsha))
    for p in run.summary.get('products', []):
        local = run.local(p['path'])
        rows.append(_row('product', str(local.relative_to(run.root)) if local.is_relative_to(run.root) else str(local),
                         local, p.get('sha256')))
    listed = {r['path'] for r in rows}
    for rel in rec.get('cited_run_files', []):
        p = run.path(rel)
        if str(p) not in listed:
            rows.append(_row('run file', rel, p))
    out_dir = Path(rec['_out_dir'])
    for part in rec['parts']:
        for f in part.get('figures', []):
            path = run.path(f['file']) if f['made_by'].startswith('run') else out_dir / f['file']
            if str(path) not in listed:
                rows.append(_row('figure', f['file'], path, f.get('sha256') if f['made_by'].startswith('run') else None))   # stamp C181
    for p in sorted(PKG_DIR.glob('*.py')):
        rows.append(_row('report code', f'latent_report/{p.name}', p))
    return {'rows': rows, 'report_code_sha256': code_sha256(),
            'n_changed': sum(r['state'] == 'CHANGED' for r in rows),
            'n_missing': sum(r['state'] == 'MISSING' for r in rows)}

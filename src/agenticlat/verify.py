"""verify: are the products listed in <out>/summary.json still the files the run made?

Each product's SHA-256 is recomputed and compared with the value in summary.json:
BOUND (unchanged), DRIFTED (changed since the run) or MISSING. Exit code 0 if all are bound, 1 otherwise.
Products are looked up in the folder given (paths rebased from the folder the run was made in), so a copied or moved
run is verified on its own files.
A traceability check in the sense of the PROOF ladder (Barnes 2026, arXiv:2611.23334, Level 4).
"""
import json
from pathlib import Path

from .util import sha256


def _original_out(products):
    """The folder the run was made in, for summaries written before out_dir was recorded: every product lies under
    <out>/report/ or <out>/fits/."""
    for p in products:
        parts = Path(p['path']).parts
        for k in ('report', 'fits'):
            if k in parts:
                return str(Path(*parts[:len(parts) - parts[::-1].index(k) - 1]))
    return None


def _rebase(f, made_in, out):
    """Check the files of the folder given, not the paths recorded when the run was made: a copied or moved run is
    verified on its own files (otherwise a copy would be checked against the original, and tampering in the copy
    would not be seen)."""
    if made_in:
        try:
            return out / f.relative_to(made_in)
        except ValueError:
            pass
    return f


def product_states(out):
    """(states, bad paths, summary) for the products listed in out/summary.json, rebased on `out`; None if there is
    no summary."""
    out = Path(out).resolve()
    sj = out / 'summary.json'
    if not sj.exists():
        return None
    s = json.loads(sj.read_text())
    states, bad = {'BOUND': 0, 'DRIFTED': 0, 'MISSING': 0}, []
    made_in = s.get('out_dir') or _original_out(s.get('products') or [])
    for p in s.get('products') or []:
        f = _rebase(Path(p['path']), made_in, out)
        state = 'MISSING' if not f.is_file() else ('BOUND' if sha256(f) == p['sha256'] else 'DRIFTED')
        states[state] += 1
        if state != 'BOUND':
            bad.append((state, str(f)))
    return states, bad, s


def run(out):
    out = Path(out).resolve()
    sj = out / 'summary.json'
    if not sj.exists():
        print(f'verify: no summary.json in {out}')
        return 1
    s = json.loads(sj.read_text())
    if not s.get('products'):
        print('verify: summary.json lists no products; nothing is verified')
        return 1
    states = {'BOUND': 0, 'DRIFTED': 0, 'MISSING': 0}
    made_in = s.get('out_dir') or _original_out(s['products'])
    for p in s.get('products', []):
        f = _rebase(Path(p['path']), made_in, out)
        state = 'MISSING' if not f.is_file() else ('BOUND' if sha256(f) == p['sha256'] else 'DRIFTED')
        states[state] += 1
        if state != 'BOUND':
            print(f'  {state:8s} {f}')
    print(f"verify: {states['BOUND']} bound, {states['DRIFTED']} drifted, {states['MISSING']} missing "
          f"({s.get('event')}, summary made {s.get('made_utc')})")
    from .extensions import verify_extensions
    for name, state, detail in verify_extensions(out):
        print(f'verify: extension {name}: {state} ({detail}); unreviewed extension results are not validated products')
    if s.get('run_status') != 'complete':
        print(f"verify: run_status is {s.get('run_status')!r}, not 'complete': the products are intact but the run is not")
        return 1
    return 0 if states['DRIFTED'] == states['MISSING'] == 0 else 1

"""verify: are the products listed in <out>/summary.json still the files the run made?

Each product's SHA-256 is recomputed and compared with the value in summary.json:
BOUND (unchanged), DRIFTED (changed since the run) or MISSING. Exit code 0 if all are bound, 1 otherwise.
A traceability check in the sense of the PROOF ladder (Barnes 2026, arXiv:2611.23334, Level 4).
"""
import json
from pathlib import Path

from .util import sha256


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
    for p in s.get('products', []):
        f = Path(p['path'])
        state = 'MISSING' if not f.is_file() else ('BOUND' if sha256(f) == p['sha256'] else 'DRIFTED')
        states[state] += 1
        if state != 'BOUND':
            print(f'  {state:8s} {f}')
    print(f"verify: {states['BOUND']} bound, {states['DRIFTED']} drifted, {states['MISSING']} missing "
          f"({s.get('event')}, summary made {s.get('made_utc')})")
    if s.get('run_status') != 'complete':
        print(f"verify: run_status is {s.get('run_status')!r}, not 'complete': the products are intact but the run is not")
        return 1
    return 0 if states['DRIFTED'] == states['MISSING'] == 0 else 1

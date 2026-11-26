"""Human gates: present -> approve, recorded in <out>/APPROVALS.json with sha256-bound products.

Pattern from the Two_Breaks harness (dev/live_report.py: four-part opener, products bound
by sha256 at approval, drift check). Written fresh here in ~100 lines; no code copied.
An approval is only ever written by `agenticlat approve --by <name>`; the agent presents,
a person approves. With gate "auto" in the request, the record says so.
"""
import json
from pathlib import Path

from .util import sha256, utc_now, write_json

OPENER_KEYS = ('WHAT I DID', 'WHAT I FOUND', 'WHAT I NEED FROM YOU', 'WHAT HAPPENS NEXT')


def _load(out):
    p = Path(out) / 'APPROVALS.json'
    return json.loads(p.read_text()) if p.exists() else {}


def _save(out, rec):
    write_json(Path(out) / 'APPROVALS.json', rec)


def present(out, step, opener, products, by):
    if isinstance(opener, (str, Path)) and Path(opener).is_file():
        opener = json.loads(Path(opener).read_text())
    missing = [k for k in OPENER_KEYS if not str(opener.get(k, '')).strip()]
    if missing:
        raise SystemExit(f'opener is missing: {", ".join(missing)}')
    prods = []
    for p in products:
        p = Path(p)
        if not p.is_file():
            raise SystemExit(f'product missing: {p}')
        prods.append(dict(path=str(p.resolve()), sha256=sha256(p), bytes=p.stat().st_size))
    rec = _load(out)
    if rec.get(step, {}).get('status') == 'APPROVED':
        raise SystemExit(f'step {step} is already APPROVED; present a new step name to supersede it')
    rec[step] = dict(status='PRESENTED', presented_by=by, presented_utc=utc_now(),
                     opener={k: opener[k] for k in OPENER_KEYS}, products=prods)
    _save(out, rec)
    print(f'{step}: PRESENTED with {len(prods)} products; waiting for approval')
    return 3


def approve(out, step, by, mode='human'):
    rec = _load(out)
    s = rec.get(step)
    if not s or s.get('status') != 'PRESENTED':
        raise SystemExit(f'step {step} has not been presented')
    drift = [p['path'] for p in s['products'] if not Path(p['path']).is_file() or sha256(p['path']) != p['sha256']]
    if drift:
        raise SystemExit(f'products changed since they were presented: {drift}')
    s.update(status='APPROVED', approved_by=by, approved_utc=utc_now(), approval_mode=mode)
    _save(out, rec)
    print(f'{step}: APPROVED by {by}')
    return 0


def status(out):
    rec = _load(out)
    if not rec:
        print('no gates recorded')
        return 0
    for step, s in rec.items():
        bound = all(Path(p['path']).is_file() and sha256(p['path']) == p['sha256'] for p in s['products'])
        who = s.get('approved_by') or s.get('presented_by')
        print(f"{step:>14}: {s['status']:<10} by {who:<12} products {'BOUND' if bound else 'DRIFTED'}")
    return 0

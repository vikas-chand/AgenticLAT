#!/usr/bin/env python3
"""Numerical convergence of the profile-likelihood decay fit of a finished run (3rd v3 review, finding 5).

Read-only: rebuilds the decay objective from the run's saved flux profiles and its cached gtexposure outputs (no
Fermitools tool is run), reproduces the saved fit, then refits with
  - each half of every profile grid (even / odd points: if halving the grid moves nothing, the full grid is converged),
  - 20 random starts of the minimiser (is the minimum global?),
and reports alpha1, alpha2, t_break, Delta AIC and the likelihood-ratio intervals for each variant. Writes JSON.

  python scripts/profile_convergence.py runs/v8/GRB260226A_auto --out runs/v8/convergence_GRB260226A_auto.json
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'src'))
from agenticlat import evolution as E                                           # noqa: E402


def load(run):
    from astropy.io import fits
    from astropy.table import Table
    run = Path(run).resolve()
    summ = json.loads((run / 'prepare' / 'prepare_summary.json').read_text())
    req = json.loads(Path(summ['request']).read_text())
    evj = json.loads((run / 'report' / 'evolution.json').read_text())
    pf = evj['profile_fit']
    T0w = float(req['event']['t0_met'])
    shift = float(evj['T0_decay_MET']) - T0w
    gti = [(float(a) - shift, float(b) - shift) for a, b in summ['gtis_relative_s']]
    with fits.open(Path(summ['selected']['path'])) as h:
        g = h['GTI'].data
        gti_w = list(zip(np.asarray(g['START'], float) - T0w, np.asarray(g['STOP'], float) - T0w))
    lc = {str(r['name']): r for r in Table.read(run / 'report' / 'lightcurve.ecsv')}
    win, kern, fps = [], [], []
    for n in pf['fitted_windows']:
        r = lc[n]
        w = (float(r['t0']) - shift, float(r['t1']) - shift)
        ed = np.loadtxt(run / 'report' / 'exposure_weights' / f'{n}_bins.txt', ndmin=2)
        expo = np.asarray(fits.getdata(run / 'report' / 'exposure_weights' / f'{n}_lc.fits', 'RATE')['EXPOSURE'], float)
        s0, s1 = ed[:, 0] - T0w, ed[:, 1] - T0w
        good = np.array([sum(max(0.0, min(y, v) - max(x, u)) for x, y in gti_w) for u, v in zip(s0, s1)])
        rows = (s0 - shift, s1 - shift, np.where(good > 0, expo / np.where(good > 0, good, 1), 0.0))
        kern.append(E.exposure_kernels([w], [E.good_pieces([w], gti)[0]], rows)[0])
        fps.append(json.loads((run / 'fits' / f'{n}.json').read_text())['flux_profile'])
        win.append(w)
    n_det = len(pf['fitted_windows']) - len(pf['upper_limit_windows'])
    return win, kern, fps, n_det, pf


def summarise(res, label):
    out = dict(variant=label, S_PL=res['PL']['S'], alpha_PL=res['PL']['alpha'],
               alpha_PL_err=[res['PL'].get('alpha_err_minus'), res['PL'].get('alpha_err_plus')])
    b = res.get('BPL')
    if b:
        out.update(S_BPL=b['S'], alpha1=b['alpha1'], alpha2=b['alpha2'], t_break=b['t_break'],
                   alpha2_err=[b.get('alpha2_err_minus'), b.get('alpha2_err_plus')],
                   t_break_err=[b.get('t_break_err_minus'), b.get('t_break_err_plus')],
                   dAIC=res['delta_AIC_PL_minus_BPL'], preferred=res['preferred'], converged=res['converged'])
    out['n_outside_grid'] = len(res.get('outside_grid', []))
    return out


def subset(fp, part):
    f, y = np.asarray(fp['flux']), np.asarray(fp['dloglike2'])
    o = np.argsort(f)
    f, y = f[o], y[o]
    i0 = int(np.argmin(y))
    keep = [i for i in range(len(f)) if i % 2 == part or i == i0]     # always keep the minimum
    return E.Profile(f[keep], y[keep] - y[keep].min(), fp.get('d2_at_zero_flux'))


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('run')
    ap.add_argument('--out', required=True)
    ap.add_argument('--starts', type=int, default=20)
    a = ap.parse_args(argv)
    win, kern, fps, n_det, pf = load(a.run)
    rows = [dict(variant='saved (evolution.json)', alpha2=(pf.get('BPL') or {}).get('alpha2'),
                 t_break=(pf.get('BPL') or {}).get('t_break'), dAIC=pf.get('delta_AIC_PL_minus_BPL'),
                 alpha_PL=pf['PL']['alpha'])]
    full = [E.Profile(fp['flux'], fp['dloglike2'], fp.get('d2_at_zero_flux')) for fp in fps]
    rows.append(summarise(E.fit_decay_profile(win, kern, full, n_det), 'full grid, rebuilt'))
    for part, lab in ((0, 'even grid points only'), (1, 'odd grid points only')):
        rows.append(summarise(E.fit_decay_profile(win, kern, [subset(fp, part) for fp in fps], n_det), lab))
    # random starts for the BPL: S at each converged start
    rng = np.random.default_rng(1)
    base = E.fit_decay_profile(win, kern, full, n_det, errors=False)
    S_vals = []
    if 'BPL' in base:
        b = base['BPL']
        for _ in range(a.starts):
            st = dict(PL=dict(log10_F_ref=base['PL']['log10_F_ref'] + rng.normal(0, 0.3),
                              alpha=base['PL']['alpha'] + rng.normal(0, 0.5)),
                      BPL=dict(log10_F_break=b['log10_F_break'] + rng.normal(0, 0.3), alpha1=max(1.0, b['alpha1'] + rng.normal(0, 2)),
                               alpha2=max(0.5, b['alpha2'] + rng.normal(0, 0.4)),
                               t_break=float(np.clip(b['t_break'] * np.exp(rng.normal(0, 0.4)), win[1][0], win[-2][1]))))
            r = E.fit_decay_profile(win, kern, full, n_det, start=st, errors=False)
            S_vals.append(dict(S_BPL=r['BPL']['S'], alpha2=r['BPL']['alpha2'], t_break=r['BPL']['t_break'],
                               S_PL=r['PL']['S']))
    out = dict(run=str(Path(a.run).resolve().relative_to(REPO)), variants=rows, random_starts=S_vals,
               random_starts_summary=dict(
                   S_BPL_min=min(s['S_BPL'] for s in S_vals) if S_vals else None,
                   S_BPL_max=max(s['S_BPL'] for s in S_vals) if S_vals else None,
                   alpha2_range=[min(s['alpha2'] for s in S_vals), max(s['alpha2'] for s in S_vals)] if S_vals else None,
                   n_within_0p01_of_min=sum(s['S_BPL'] - min(x['S_BPL'] for x in S_vals) < 0.01 for s in S_vals)
                   if S_vals else None))
    Path(a.out).write_text(json.dumps(out, indent=1, default=float))
    for r in rows:
        print({k: (round(v, 4) if isinstance(v, float) else v) for k, v in r.items()})
    print('random starts:', out['random_starts_summary'])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

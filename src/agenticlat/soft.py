"""soft: flag long, soft LAT emission like that of GRB 260226A (a GeV tail of an afterglow peaking in the MeV gap,
Banerjee et al. 2026, arXiv:2607.26129, where the LAT photon index stays near -3 to -4 for ~100 s).

After the peak-flux window, slide a window over the detected bins: from each start bin, add bins until the span lasts
>= `t_min` s (default 40) and holds >= 3 bins with a free index inside its fit range; compute their error-weighted mean
photon index mu +- sigma. The burst is flagged if any such window has mu <= `gamma_mean` (default -3.0) and is softer
than `gamma_soft` (default -2.5; typical LAT extended emission has an index near -2) by >= `n_sigma` (default 2) sigma.
Single noisy bins do not decide (a first version based on runs of consecutive soft bins missed GRB 260226A in its
automatic bins). The most significant window is reported.
"""
import json
from pathlib import Path

import numpy as np

from .util import utc_now, write_json


def runs_of_soft_bins(rows, gamma_soft):
    runs, cur = [], []
    for r in rows:
        ok = (r['index_free'] and not r['index_at_bound'] and np.isfinite(r['index']) and np.isfinite(r['index_err'])
              and r['index_err'] > 0 and r['index'] < gamma_soft)
        if ok:
            cur.append(r)
        elif cur:
            runs.append(cur)
            cur = []
    if cur:
        runs.append(cur)
    return runs


def summarise(run, gamma_soft):
    idx = np.array([r['index'] for r in run])
    err = np.array([r['index_err'] for r in run])
    w = 1 / err ** 2
    mu = float(np.sum(w * idx) / np.sum(w))
    sig = float(np.sqrt(1 / np.sum(w)))
    return dict(windows=[r['name'] for r in run], t_start=float(run[0]['t0']), t_stop=float(run[-1]['t1']),
                duration_s=float(run[-1]['t1'] - run[0]['t0']), n_bins=len(run), mean_index=mu, mean_index_err=sig,
                softer_than_threshold_sigma=float((gamma_soft - mu) / sig))


def run(req, out, gamma_soft=-2.5, gamma_mean=-3.0, t_min=40.0, n_sigma=2.0):
    from astropy.table import Table
    out = Path(out).resolve()
    rep = out / 'report'
    lc = Table.read(rep / 'lightcurve.ecsv')
    t0s = np.asarray(lc['t0'])
    srt = np.argsort(t0s)
    if np.any(t0s[srt][1:] < np.asarray(lc['t1'])[srt][:-1] - 1e-6):
        write_json(rep / 'soft_component.json', dict(made_utc=utc_now(), status='not a light curve (overlapping windows)'))
        print('soft: windows overlap; not a light curve')
        return 0
    rows = [dict(zip(lc.colnames, [r[c] for c in lc.colnames])) for r in lc[srt]]
    det = [r for r in rows if r['status'] == 'ok' and not r['upper_limit']]
    if len(det) < 3:
        write_json(rep / 'soft_component.json', dict(made_utc=utc_now(), status='too few detected bins', flagged=False))
        print('soft: fewer than 3 detected bins; not tested')
        return 0
    flux = np.array([r['photon_flux'] for r in det])
    after = det[int(np.argmax(flux)):]                       # from the peak-flux window on
    valid = lambda r: (r['index_free'] and not r['index_at_bound'] and np.isfinite(r['index'])
                       and np.isfinite(r['index_err']) and r['index_err'] > 0)
    cands = []
    for a in range(len(after)):
        acc = []
        for b in range(a, len(after)):
            if valid(after[b]):
                acc.append(after[b])
            if after[b]['t1'] - after[a]['t0'] >= t_min and len(acc) >= 3:
                c = summarise(acc, gamma_soft)
                c.update(t_start=float(after[a]['t0']), t_stop=float(after[b]['t1']),
                         duration_s=float(after[b]['t1'] - after[a]['t0']))
                cands.append(c)
                break
    soft_c = [c for c in cands if c['mean_index'] <= gamma_mean]
    best = max(soft_c or cands, key=lambda c: c['softer_than_threshold_sigma']) if cands else None
    flagged = bool(best and best['mean_index'] <= gamma_mean and best['softer_than_threshold_sigma'] >= n_sigma)
    allv = [r for r in after if valid(r)]
    overall = summarise(allv, gamma_soft) if len(allv) >= 2 else None
    res = dict(made_utc=utc_now(), status='tested', flagged=flagged,
               criteria=dict(gamma_soft=gamma_soft, gamma_mean=gamma_mean, t_min_s=t_min, n_sigma=n_sigma,
                             start='peak-flux window', skipped='bins with fixed or at-limit index'),
               longest_soft_run=best, n_windows_tested=len(cands), after_peak_overall=overall,
               n_detected_after_peak=len(after))
    write_json(rep / 'soft_component.json', res)
    if best:
        print(f"soft: {'FLAGGED' if flagged else 'not flagged'}; softest >= {t_min:g}-s window {best['n_bins']} bins, "
              f"{best['t_start']:.1f}-{best['t_stop']:.1f} s ({best['duration_s']:.0f} s), mean index "
              f"{best['mean_index']:.2f} +- {best['mean_index_err']:.2f} ({best['softer_than_threshold_sigma']:.1f} sigma "
              f"softer than {gamma_soft})")
    else:
        print(f'soft: not tested; no window of >= {t_min:g} s with >= 3 measured indices after the peak')
    return 0

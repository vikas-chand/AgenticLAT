"""soft: flag long, soft LAT emission like that of GRB 260226A (a GeV tail of an afterglow peaking in the MeV gap,
Banerjee et al. 2026, arXiv:2607.26129, where the LAT photon index stays near -3 to -4 for ~100 s).

After the peak-flux window, slide a window over CONSECUTIVE bins (upper limits and bins without a measured index stay in
the span): from each start bin, add bins until the span lasts >= `t_min` s (default 40), holds >= 3 bins with a free
index inside its fit range, and those bins cover >= half of the span; compute their error-weighted mean photon index
mu +- sigma. The burst is flagged if any such window has mu <= `gamma_mean` (default -3.0) and is softer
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


def _valid(r):
    return bool(r['status'] == 'ok' and not r['upper_limit'] and r['index_free'] and not r['index_at_bound']
                and np.isfinite(r['index']) and np.isfinite(r['index_err']) and r['index_err'] > 0)


def _candidates(after, gamma_soft, t_min, min_coverage, max_gap):
    """Every qualifying span after the peak (see evaluate). Each candidate also keeps the positions of its measured
    bins in `after` (key '_meas'), so the trials Monte Carlo can recompute its mean index for new index values."""
    cands = []
    for a in range(len(after)):
        if not _valid(after[a]):
            continue                                      # a span starts and ends on a measured bin
        meas, pos = [], []
        for b in range(a, len(after)):
            if b > a and after[b]['t0'] - after[b - 1]['t1'] > max_gap:
                break                                     # a gap ends the run
            if not _valid(after[b]):
                continue                                  # inside the span, not in the measured coverage
            meas.append(after[b])
            pos.append(b)
            span = after[b]['t1'] - after[a]['t0']
            if span >= t_min and len(meas) >= 3:
                cov = sum(r['t1'] - r['t0'] for r in meas) / span
                if cov >= min_coverage:
                    c = summarise(meas, gamma_soft)
                    c.update(t_start=float(after[a]['t0']), t_stop=float(after[b]['t1']), duration_s=float(span),
                             n_bins_in_span=b - a + 1, measured_coverage=float(cov), _meas=pos)
                    cands.append(c)
                break
    return cands


def trials_mc(after, cands, gamma_soft, gamma_mean, n_sigma, n_mc=10000, seed=1):
    """Trials correction for taking the best of many overlapping spans (2nd referee report, 1.10).

    Null: every measured index equals gamma_soft (the threshold; the conservative end of 'not softer'), scattered by
    its own error. The candidate spans do not depend on the index values, so each realisation recomputes their
    error-weighted means. Statistic T = the largest 'softer than gamma_soft' score among spans with mean <= gamma_mean
    (the flag's own selection). Returns p = P(T_null >= T_obs), with (k + 1) / (n + 1), and the rate at which the flag
    rule (T >= n_sigma) fires under the null. Conditional on the bins, their errors and the Gaussian approximation."""
    pos = sorted({i for c in cands for i in c['_meas']})
    col = {i: j for j, i in enumerate(pos)}
    err = np.array([after[i]['index_err'] for i in pos], float)
    w = np.zeros((len(cands), len(pos)))
    for k, c in enumerate(cands):
        for i in c['_meas']:
            w[k, col[i]] = 1 / err[col[i]] ** 2
    wsum = w.sum(axis=1)
    sig = np.sqrt(1 / wsum)

    def stat(x):                                          # x: (n, len(pos)) index values -> T per row
        mu = (x @ w.T) / wsum
        z = np.where(mu <= gamma_mean, (gamma_soft - mu) / sig, -np.inf)
        return z.max(axis=1)

    t_obs = float(stat(np.array([[after[i]['index'] for i in pos]]))[0])
    rng = np.random.default_rng(seed)
    t_null = np.concatenate([stat(gamma_soft + err * rng.standard_normal((min(2000, n_mc - m), len(pos))))
                             for m in range(0, n_mc, 2000)])
    res = dict(method='Monte Carlo over the measured indices: each drawn from N(gamma_soft, its error); spans fixed',
               null_index=gamma_soft, n_mc=int(n_mc), seed=seed, n_candidate_spans=len(cands),
               n_measured_bins=len(pos), statistic='max softer-than-threshold score over spans with mean <= gamma_mean',
               false_flag_rate_at_null=float(np.mean(t_null >= n_sigma)))
    if np.isfinite(t_obs):
        k = int(np.sum(t_null >= t_obs))
        res.update(T_obs=t_obs, n_exceed=k, p_value=(k + 1) / (n_mc + 1))
    else:
        res.update(T_obs=None, p_value=None, note='no span with mean index <= gamma_mean: nothing to test')
    return res


def evaluate(rows, gamma_soft=-2.5, gamma_mean=-3.0, t_min=40.0, n_sigma=2.0, min_coverage=0.5, max_gap=1.0,
             n_mc=10000):
    """rows: light-curve rows sorted by time (every bin: detections, upper limits, failed fits). Returns the result dict.

    A candidate is a run of CONSECUTIVE bins after the peak (no gap > max_gap s between one bin's end and the next
    bin's start) that starts and ends on a measured bin; upper limits and bins without a measured index inside it stay
    in its span but not in its measured coverage. It qualifies when it
    lasts >= t_min s, holds >= 3 measured indices, and the measured bins cover >= min_coverage of its span. So a few
    short soft bins separated by long gaps or upper limits never count as long soft emission (29 Nov review, #14).
    """
    crit = dict(gamma_soft=gamma_soft, gamma_mean=gamma_mean, t_min_s=t_min, n_sigma=n_sigma,
                min_coverage=min_coverage, max_gap_s=max_gap, start='peak-flux detected bin',
                measured='free index, inside its fit range, finite error; upper limits and other bins stay in the span')
    det = [i for i, r in enumerate(rows) if r['status'] == 'ok' and not r['upper_limit']]
    if len(det) < 3:
        return dict(status='not tested', reason=f'{len(det)} detected bins (needs >= 3)', flagged=None, criteria=crit)
    ipk = max(det, key=lambda i: rows[i]['photon_flux'])
    after = rows[ipk:]
    cands = _candidates(after, gamma_soft, t_min, min_coverage, max_gap)
    if not cands:
        return dict(status='not tested', flagged=None, criteria=crit, n_bins_after_peak=len(after),
                    reason=f'no continuous run of >= {t_min:g} s after the peak with >= 3 measured indices covering '
                           f'>= {min_coverage:.0%} of it')
    soft_c = [c for c in cands if c['mean_index'] <= gamma_mean]
    best = max(soft_c or cands, key=lambda c: c['softer_than_threshold_sigma'])
    flagged = bool(best['mean_index'] <= gamma_mean and best['softer_than_threshold_sigma'] >= n_sigma)
    trials = trials_mc(after, cands, gamma_soft, gamma_mean, n_sigma, n_mc=n_mc) if n_mc else None
    for c in cands:
        c.pop('_meas', None)
    allv = [r for r in after if _valid(r)]
    return dict(status='tested', flagged=flagged, criteria=crit, longest_soft_run=best, n_windows_tested=len(cands),
                trials=trials,
                after_peak_overall=summarise(allv, gamma_soft) if len(allv) >= 2 else None,
                n_bins_after_peak=len(after),
                note='a retrieval flag: sufficient LAT emission with an unusually soft fitted index; not by itself a '
                     'second component. The maximised local score is a ranking statistic; trials.p_value corrects it '
                     'for the many overlapping spans (conditional on the bins and their errors)')


def run(req, out, gamma_soft=-2.5, gamma_mean=-3.0, t_min=40.0, n_sigma=2.0):
    from astropy.table import Table
    out = Path(out).resolve()
    rep = out / 'report'
    lc = Table.read(rep / 'lightcurve.ecsv')
    t0s = np.asarray(lc['t0'])
    srt = np.argsort(t0s)
    if np.any(t0s[srt][1:] < np.asarray(lc['t1'])[srt][:-1] - 1e-6):
        write_json(rep / 'soft_component.json', dict(made_utc=utc_now(), status='not tested', flagged=None,
                                                     reason='not a light curve (overlapping windows)'))
        print('soft: windows overlap; not a light curve; not tested')
        return 0
    rows = [dict(zip(lc.colnames, [r[c] for c in lc.colnames])) for r in lc[srt]]
    res = evaluate(rows, gamma_soft, gamma_mean, t_min, n_sigma)
    res['made_utc'] = utc_now()
    write_json(rep / 'soft_component.json', res)
    best = res.get('longest_soft_run')
    if best:
        print(f"soft: {'FLAGGED' if res['flagged'] else 'not flagged'}; softest window {best['n_bins']} measured bins, "
              f"{best['t_start']:.1f}-{best['t_stop']:.1f} s ({best['duration_s']:.0f} s, coverage "
              f"{best['measured_coverage']:.0%}), mean index {best['mean_index']:.2f} +- {best['mean_index_err']:.2f} "
              f"({best['softer_than_threshold_sigma']:.1f} sigma softer than {gamma_soft}, local)")
        tr = res.get('trials') or {}
        if tr.get('p_value') is not None:
            print(f"soft: trials-corrected p = {tr['p_value']:.2g} ({tr['n_candidate_spans']} spans, {tr['n_mc']} "
                  f"Monte Carlo sets); flag rule fires at the null in {tr['false_flag_rate_at_null']:.1%}")
    else:
        print(f"soft: not tested; {res['reason']}")
    return 0

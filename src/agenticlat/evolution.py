"""Evolution: decay of the LAT flux after its peak — power law (PL) and sharply broken power law (BPL).

- Time origin T0_decay is stated explicitly: request "evolution": {"t0_met", "t0_source"}, or the CLI
  --t0-met/--t0-source, or else the event T0. It need not equal the T0 used to define the windows.
- Fitted windows: detections from the peak-flux window onward. Each model is averaged over the GOOD TIME inside each
  window (not evaluated at the window centre, and not over gaps), assuming a constant effective area within the good
  time; the exact observable would weight by A_eff(t), which is not computed here (29 Nov review, answer d).
- Observable: photon flux unless the request says evolution.flux_kind = 'energy'; never inferred from other files.
- Fit statistic: chi^2 on log10 flux with symmetric log errors; model choice by AIC (Delta AIC = PL - BPL).
- The decay index depends on T0_decay, so the fit is repeated over a scan of T0 shifts.
- Main result since 2 Dec 2026 (PI): `profile_fit`, the sum of each window's profile likelihood of the photon flux
  (detections and upper limits from the peak on), with each window's prediction weighted by the exposure,
  A_eff(t) at 1 GeV along the burst direction times the livetime fraction, over good time. The chi^2 fit above stays
  for the comparison with the 2nd LAT GRB catalogue. Energy flux: chi^2 only (the profiles are in photon flux).
"""
import json
import os
import subprocess
from pathlib import Path

import numpy as np

from .util import utc_now, write_json


def _pm(v, fmt='.2f'):
    """An error for printing: 'open' when the likelihood-ratio interval is open or unavailable (3rd review, finding 16)."""
    return format(v, fmt) if v is not None and np.isfinite(v) else 'open'


def _avg(f, t0, t1, pieces=None):
    """Mean of f over the good-time pieces of [t0, t1] (the whole window when pieces is None or empty)."""
    pieces = pieces or [(t0, t1)]
    num = 0.0
    for a, b in pieces:
        t = np.geomspace(a, b, 257)
        num += np.trapz(f(t), t)
    return num / sum(b - a for a, b in pieces)


def good_pieces(win, gti):
    """Good-time pieces of each window; gti None means the whole window is good."""
    if not gti:
        return [None] * len(win)
    out = []
    for a, b in win:
        pc = [(max(x, a), min(y, b)) for x, y in gti if min(y, b) > max(x, a)]
        out.append(pc or None)
    return out


def _pl(p, tref):
    return lambda t: 10 ** p[0] * (t / tref) ** (-p[1])


def _bpl(p):
    tb = 10 ** p[3]
    return lambda t: 10 ** p[0] * np.where(t < tb, (t / tb) ** (-p[1]), (t / tb) ** (-p[2]))


def _fit(win, y, sy, model, p0, bounds, pieces=None):
    from scipy.optimize import least_squares
    pieces = pieces or [None] * len(win)

    def resid(p):
        m = np.array([_avg(model(p), a, b, pc) for (a, b), pc in zip(win, pieces)])
        return (np.log10(np.clip(m, 1e-300, None)) - y) / sy
    lo, hi = np.asarray(bounds[0], float), np.asarray(bounds[1], float)
    p0 = np.clip(np.asarray(p0, float), lo + 1e-9 * (hi - lo), hi - 1e-9 * (hi - lo))   # grid edges can sit a hair outside
    r = least_squares(resid, p0, bounds=bounds, x_scale='jac')
    ok = bool(r.success) and bool(np.all(np.isfinite(r.x)))   # 2nd referee report, 1.8: never trust an unchecked fit
    J = r.jac
    try:
        cov = np.linalg.inv(J.T @ J)
        err = np.sqrt(np.clip(np.diag(cov), 0, None))
    except np.linalg.LinAlgError:
        err = np.full(len(p0), np.nan)
    chi2 = float(np.sum(r.fun ** 2))
    return r.x, err, chi2, ok


def fit_decay(win, flux, ferr, tmin_allowed=None, gti=None):
    """win: list of (t0, t1) in s from T0_decay (t0 > 0); flux, ferr: linear values; gti: good-time intervals in the
    same time frame (None: whole windows). Returns dict."""
    win = [(float(a), float(b)) for a, b in win]
    pcs = good_pieces(win, gti)
    y = np.log10(flux)
    sy = np.asarray(ferr) / np.asarray(flux) / np.log(10)
    n = len(win)
    tref = float(np.sqrt(win[0][0] * win[-1][1]))
    out = dict(n_points=n, t_ref=tref)
    p, e, chi2, ok = _fit(win, y, sy, lambda q: _pl(q, tref), [float(np.median(y)), 1.5], ([-30, -5], [5, 15]), pcs)
    out['PL'] = dict(log10_F_ref=p[0], alpha=p[1], alpha_err=e[1], chi2=chi2, dof=n - 2, AIC=chi2 + 4, converged=ok)
    if n >= 6:
        mids = np.sqrt([a * b for a, b in win])
        lo, hi = np.log10(mids[1]), np.log10(mids[-2])
        best = None
        for ltb in np.linspace(lo, hi, 25):     # profile the break time, then free it
            q, _, c, okq = _fit(win, y, sy, _bpl, [float(np.interp(ltb, np.log10(mids), y)), 3.0, 1.5, ltb],
                                ([-30, -5, -5, ltb - 1e-6], [5, 15, 15, ltb + 1e-6]), pcs)
            if okq and (best is None or c < best[1]):
                best = (q, c)
        if best is None:
            best = (np.array([float(np.median(y)), 3.0, 1.5, 0.5 * (lo + hi)]), None)
        q, e, chi2, okb = _fit(win, y, sy, _bpl, best[0], ([-30, -5, -5, lo], [5, 15, 15, hi]), pcs)
        tb = 10 ** q[3]
        if min(abs(q[3] - lo), abs(q[3] - hi)) < 0.01:
            out['BPL_warning'] = 'break time at the edge of its allowed range (second to second-last window centre)'
        out['BPL'] = dict(log10_F_break=q[0], alpha1=q[1], alpha1_err=e[1], alpha2=q[2], alpha2_err=e[2],
                          t_break=tb, t_break_err=tb * np.log(10) * e[3], chi2=chi2, dof=n - 4, AIC=chi2 + 8,
                          converged=okb)
        out['delta_AIC_PL_minus_BPL'] = out['PL']['AIC'] - out['BPL']['AIC']
        # the BPL is preferred only when both fits converged
        out['preferred'] = 'BPL' if ok and okb and out['delta_AIC_PL_minus_BPL'] > 2 else 'PL'
    else:
        out['preferred'] = 'PL'
        out['note'] = f'BPL not fitted: {n} points (needs >= 6)'
    out['adequacy'] = adequacy(out[out['preferred']], n, out.get('BPL_warning') if out['preferred'] == 'BPL' else None)
    out['converged'] = bool(out[out['preferred']]['converged'])
    return out


# ---------------- profile-likelihood decay fit (PI decisions of 2 and 3 Dec 2026) ----------------
# Main result: the decay model is fitted by summing each window's profile likelihood of the photon flux (saved by the
# fit step), which keeps lopsided errors and includes upper-limit windows. Each window's prediction is the model
# averaged with the exposure as weight, <F> = int F e(t) dt / int e(t) dt over good time (first review, answer d).
# The likelihood already folds the exposure into each window's flux for a source constant within the window; the
# within-window weights e(t) come from the Fermitools' gtexposure on time bins that follow the pointing-file rows,
# with the effective area weighted over the analysis band by the window's fitted photon index (PI, 3 Dec 2026). The
# chi^2 fit above stays beside it for the comparison with the 2nd LAT GRB catalogue, which fits flux points by chi^2.


def _run_tool(args, env):
    p = subprocess.run(args, env=env, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError(f"{args[0]} failed ({p.returncode}): {(p.stderr or p.stdout).strip()[-300:]}")


def gtexposure_rows(req, out, wins):
    """wins: [(name, t0, t1, photon index)] in s from the window T0. For each window: time bins at the pointing-file
    rows inside it, binned with gtbin from the prepared events (whose GTIs gtexposure honours), and the exposure of each
    bin from gtexposure (no aperture correction; effective area weighted over the band with the index). Returns
    ([(start, stop, weight)] per window, info), weight = exposure / good time in the bin [cm^2]."""
    from astropy.io import fits
    out = Path(out)
    summ = json.loads((out / 'prepare' / 'prepare_summary.json').read_text())
    an, ev = req['analysis'], req['event']
    if int(an['evtype']) != 3:
        raise ValueError(f"event type {an['evtype']}: gtexposure weights are set up for FRONT+BACK (3) only")
    T0w = float(ev['t0_met'])
    ft2 = str(Path(summ['ft2_path']).resolve())
    sel = str(Path(summ['selected']['path']).resolve())
    with fits.open(ft2) as h:
        fs0 = np.asarray(h['SC_DATA'].data['START'], float) - T0w
    with fits.open(sel) as h:
        g = h['GTI'].data
        gti = list(zip(np.asarray(g['START'], float) - T0w, np.asarray(g['STOP'], float) - T0w))
    work = out / 'report' / 'exposure_weights'
    (work / 'pfiles').mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, PFILES=f"{work / 'pfiles'};{os.environ['FERMI_DIR']}/syspfiles")
    rows = []
    for name, a, b, index in wins:
        edges = np.unique(np.r_[a, fs0[(fs0 > a) & (fs0 < b)], b])
        bins_txt, bins_fits, lc = work / f'{name}_bins.txt', work / f'{name}_bins.fits', work / f'{name}_lc.fits'
        np.savetxt(bins_txt, np.c_[edges[:-1] + T0w, edges[1:] + T0w], fmt='%.6f')
        _run_tool(['gtbindef', 'bintype=T', f'binfile={bins_txt}', f'outfile={bins_fits}', 'clobber=yes'], env)
        _run_tool(['gtbin', f'evfile={sel}', f'scfile={ft2}', f'outfile={lc}', 'algorithm=LC', 'tbinalg=FILE',
                   f'tbinfile={bins_fits}', f'tstart={edges[0] + T0w:.6f}', f'tstop={edges[-1] + T0w:.6f}',
                   'clobber=yes'], env)
        _run_tool(['gtexposure', f'infile={lc}', f'scfile={ft2}', f"irfs={summ['irf']}", 'srcmdl=none', 'target=none',
                   f'specin={index:.4f}', f"ra={ev['ra_deg']}", f"dec={ev['dec_deg']}", 'apcorr=no',
                   f"emin={an['emin_mev']}", f"emax={an['emax_mev']}", 'enumbins=30'], env)
        expo = np.asarray(fits.getdata(lc, 'RATE')['EXPOSURE'], float)
        if len(expo) != len(edges) - 1:
            raise RuntimeError(f'{name}: gtexposure returned {len(expo)} bins for {len(edges) - 1}')
        s0, s1 = edges[:-1], edges[1:]
        good = np.array([sum(max(0.0, min(y, v) - max(x, u)) for x, y in gti) for u, v in zip(s0, s1)])
        rows.append((s0, s1, np.where(good > 0, expo / np.where(good > 0, good, 1), 0.0)))
    info = dict(tool='gtexposure (Fermitools), apcorr=no', irf=summ['irf'], band_MeV=[an['emin_mev'], an['emax_mev']],
                bins='pointing-file rows inside each window', indices={w[0]: float(w[3]) for w in wins},
                ft2=str(summ['ft2_path']))
    return rows, info


def exposure_kernels(win, pieces, rows, n_nodes=17):
    """Quadrature for each window (decay frame): nodes T and weights Q with <F> = sum(Q F(T)) / D, the mean of F over
    the good time weighted by the per-row exposure weight. None for a window without exposure."""
    s0, s1, w = rows
    out = []
    for (a, b), pc in zip(win, pieces):
        T, Q, D = [], [], 0.0
        for x, y in (pc or [(a, b)]):
            for k in np.flatnonzero((s1 > x) & (s0 < y) & (w > 0)):
                u, v = max(x, s0[k]), min(y, s1[k])
                if v <= u:
                    continue
                t = np.geomspace(u, v, n_nodes) if u > 0 else np.linspace(u, v, n_nodes)
                q = np.zeros(n_nodes)
                dt = np.diff(t)
                q[:-1] += dt / 2
                q[1:] += dt / 2
                T.append(t)
                Q.append(q * w[k])
                D += (v - u) * w[k]
        out.append((np.concatenate(T), np.concatenate(Q), D) if D > 0 else None)
    return out


class Profile:
    """-2 Delta lnL of one window as a function of photon flux. Inside the grid: monotone cubic (PCHIP) in log flux.
    Below it (3rd review, finding 1): with the zero-flux value d2_zero (the null fit, -2 Delta lnL(0) = TS + ...),
    a parabola in flux through the lowest grid point with its slope that reaches d2_zero at zero flux (linear
    interpolation if that parabola would not rise monotonically); without it, the old flat-or-rising line, flagged.
    Above it: the parabola in flux with the last slope, centred on the profile minimum (a Gaussian continuation).
    `outside` counts the evaluations outside the grid; the decay fit reports where its best models land."""
    def __init__(self, flux, d2, d2_zero=None):
        from scipy.interpolate import PchipInterpolator
        o = np.argsort(flux)
        f, y = np.asarray(flux, float)[o], np.asarray(d2, float)[o]
        keep = np.r_[True, np.diff(np.log(f)) > 1e-9]          # near-identical fluxes: keep the first (v5 crash)
        f, y = f[keep], y[keep]
        x = np.log(f)
        self.F0, self.F1, self.x0, self.x1, self.y0, self.y1 = f[0], f[-1], x[0], x[-1], y[0], y[-1]
        self.f = PchipInterpolator(x, y, extrapolate=False)
        d = self.f.derivative()
        self.Fmin = float(f[int(np.argmin(y))])
        self.d2_zero = None if d2_zero is None or not np.isfinite(d2_zero) else float(d2_zero)
        s_lo = float(d(x[0])) / f[0]                           # dy/dF at the lowest grid point (<= 0 for a detection)
        self.lo_kind = 'line in log flux (no zero-flux value)'
        self.s0 = max((y[0] - y[1]) / (x[1] - x[0]), 0.0)
        if self.d2_zero is not None:
            c = (self.d2_zero - y[0] + s_lo * f[0]) / f[0] ** 2
            # parabola y0 + s (F - F0) + c (F - F0)^2 through (0, d2_zero): kept only if it runs monotonically
            # between the two end values and stays >= 0 on [0, F0]; otherwise a straight line between them
            ff = np.linspace(0.0, f[0], 64)
            pp = y[0] + s_lo * (ff - f[0]) + c * (ff - f[0]) ** 2
            dp = np.diff(pp)
            mono = np.all(dp <= 1e-9) if self.d2_zero >= y[0] else np.all(dp >= -1e-9)
            if mono and np.all(pp >= -1e-9):
                self.lo_kind, self.c_lo, self.s_lo = 'parabola to the zero-flux value', c, s_lo
            else:
                self.lo_kind = 'linear to the zero-flux value'
        s_hi = float(d(x[-1])) / f[-1]
        self.s_hi = max(s_hi, 0.0)
        self.c_hi = max(self.s_hi / (2 * max(f[-1] - self.Fmin, 1e-300)), 1e-300)
        self.outside = 0

    def lower(self, F):
        if self.lo_kind.startswith('parabola'):
            return self.y0 + self.s_lo * (F - self.F0) + self.c_lo * (F - self.F0) ** 2
        if self.lo_kind.startswith('linear'):
            return self.d2_zero + (self.y0 - self.d2_zero) * max(F, 0.0) / self.F0
        return self.y0 + self.s0 * (self.x0 - np.log(max(F, 1e-300)))

    def __call__(self, F):
        F = float(F)
        if F < self.F0:
            self.outside += 1
            return float(self.lower(F))
        if F > self.F1:
            self.outside += 1
            return float(self.y1 + self.s_hi * (F - self.F1) + self.c_hi * (F - self.F1) ** 2)
        return float(self.f(np.log(F)))


def _sum_profiles(model, kernels, profiles, d=0.0):
    return sum(pr(float(np.sum(q * model(T - d)) / D)) for (T, q, D), pr in zip(kernels, profiles))


def _minimise(S, p0, steps):
    """Nelder-Mead (the profiles are only C1), restarted once. Converged = the optimiser succeeded at a finite
    minimum. The Hessian (central differences; cov = 2 H^-1 because S = -2 lnL) only seeds the likelihood-ratio
    intervals; NaN when it is not positive definite. Returns (x, S_min, errors, converged)."""
    from scipy.optimize import minimize
    opts = dict(xatol=1e-6, fatol=1e-6, maxiter=20000, maxfev=20000)
    r = minimize(S, p0, method='Nelder-Mead', options=opts)
    r = minimize(S, r.x, method='Nelder-Mead', options=opts)
    x, f0 = r.x, float(r.fun)
    k = len(x)
    H = np.zeros((k, k))
    for i in range(k):
        for j in range(i, k):
            ei, ej = np.eye(k)[i] * steps[i], np.eye(k)[j] * steps[j]
            H[i, j] = H[j, i] = (S(x + ei + ej) - S(x + ei - ej) - S(x - ei + ej) + S(x - ei - ej)) / (4 * steps[i] * steps[j])
    try:
        cov = 2 * np.linalg.inv(H)
        pd = bool(np.all(np.linalg.eigvalsh(cov) > 0))
        err = np.sqrt(np.clip(np.diag(cov), 0, None))
    except np.linalg.LinAlgError:
        pd, err = False, np.full(k, np.nan)
    ok = bool(r.success) and bool(np.all(np.isfinite(x))) and np.isfinite(f0)
    if not pd:
        err = np.full(k, np.nan)                      # the step guesses for the likelihood-ratio intervals fall back
    return x, f0, err, ok


class LowerMinimum(Exception):
    """An interval search found a lower S than the fit's minimum: the fit is not at the global minimum. `z` holds the
    parameters where it was found, to restart the fit from."""
    def __init__(self, msg, z):
        super().__init__(msg)
        self.z = np.asarray(z, float)


def _lr_bound(S, x, i, Smin, direction, step, lim=None, level=1.0, notes=None):
    """Where the profile of S in parameter i (the others re-minimised) rises by `level` (1: a 68% interval for one
    parameter) on one side of the best fit. None if it does not within the limit or 40 steps, or if an inner fit
    fails twice (3rd review, finding 3: every inner minimisation is checked; a failed one is retried once from the
    best fit's other parameters). Raises LowerMinimum if an inner fit goes below Smin."""
    from scipy.optimize import minimize
    others = [j for j in range(len(x)) if j != i]
    notes = notes if notes is not None else []

    def prof(v, start):
        def f(y):
            z = np.array(x, float)
            z[others] = y
            z[i] = v
            return S(z)
        best = None
        for st in (start, np.asarray(x, float)[others]):
            r = minimize(f, st, method='Nelder-Mead', options=dict(xatol=1e-6, fatol=1e-6, maxiter=6000))
            if np.isfinite(r.fun) and np.all(np.isfinite(r.x)) and (best is None or r.fun < best.fun):
                best = r
            if best is not None and best.success:
                break
        if best is None or not best.success:
            notes.append(f'inner fit failed at parameter {i} = {v:.6g}')
            return None, start
        if best.fun < Smin - 1e-3:
            z = np.array(x, float)
            z[others] = best.x
            z[i] = v
            raise LowerMinimum(f'S = {best.fun:.4f} < S_min = {Smin:.4f} at parameter {i} = {v:.6g}', z)
        return float(best.fun) - Smin - level, best.x
    v, start = float(x[i]), np.asarray(x, float)[others]
    for _ in range(40):
        v2 = v + direction * step
        if lim is not None and (v2 - lim) * direction > 0:
            v2 = lim
        val, st2 = prof(v2, start)
        if val is None:
            return None
        if val > 0:
            break
        if lim is not None and v2 == lim:
            return None
        v, start, step = v2, st2, step * 1.6
    else:
        return None
    lo, hi = v, v2
    for _ in range(30):
        mid = 0.5 * (lo + hi)
        val, st = prof(mid, start)
        if val is None:
            return None
        if val > 0:
            hi = mid
        else:
            lo, start = mid, st
        if abs(hi - lo) < 1e-4 * max(1.0, abs(mid)):
            break
    return 0.5 * (lo + hi)


def _lr_errors(S, x, Smin, i, step, lims=(None, None), notes=None):
    """Likelihood-ratio interval (Delta S = 1) of parameter i: (minus, plus, symmetric mean); None where open or
    where an inner fit failed (said in `notes`). LowerMinimum propagates to the caller."""
    lo = _lr_bound(S, x, i, Smin, -1, step, lims[0], notes=notes)
    hi = _lr_bound(S, x, i, Smin, +1, step, lims[1], notes=notes)
    m = None if lo is None else float(x[i] - lo)
    p = None if hi is None else float(hi - x[i])
    return m, p, (0.5 * (m + p) if m is not None and p is not None else None)


def _outside_grid(res, tref, kernels, profiles, d=0.0):
    """Windows where a fitted model's predicted flux falls outside that window's profile grid (3rd review, finding 1):
    there the objective uses the tail continuation, not a likelihood evaluation."""
    out = []
    models = [('PL', _pl([res['PL']['log10_F_ref'], res['PL']['alpha']], tref))]
    if 'BPL' in res:
        b = res['BPL']
        models.append(('BPL', _bpl([b['log10_F_break'], b['alpha1'], b['alpha2'], np.log10(b['t_break'])])))
    for name, model in models:
        for k, ((T, q, D), pr) in enumerate(zip(kernels, profiles)):
            F = float(np.sum(q * model(T - d)) / D)
            if F < pr.F0 or F > pr.F1:
                out.append(dict(model=name, window=k, flux=F, grid=[float(pr.F0), float(pr.F1)],
                                side='below' if F < pr.F0 else 'above', term=float(pr(F)),
                                tail=pr.lo_kind if F < pr.F0 else 'parabola in flux (Gaussian continuation)'))
    return out


def fit_decay_profile(win, kernels, profiles, n_detected, start=None, d=0.0, errors=True):
    """Sum of window profiles for a PL and a sharply broken PL (same parameters as fit_decay). `start` (the chi^2
    result) seeds the minimiser; d shifts the time origin (T0 scan). Returns a dict like fit_decay."""
    tref = float(np.sqrt(win[0][0] * win[-1][1]))
    n = len(win)
    out = dict(n_windows=n, n_detected=int(n_detected), n_upper_limits=int(n - n_detected), t_ref=tref)
    lo_t = np.log10(np.sqrt(win[1][0] * win[1][1])) if n > 2 else None
    hi_t = np.log10(np.sqrt(win[-2][0] * win[-2][1])) if n > 2 else None
    p0 = [start['PL']['log10_F_ref'], start['PL']['alpha']] if start else [-4.0, 1.5]
    S_pl = lambda p: _sum_profiles(_pl(p, tref), kernels, profiles, d)
    p, Smin, e, ok = _minimise(S_pl, p0, [0.01, 0.01])
    notes_pl = []
    if errors:
        for _ in range(3):                    # a lower minimum found by the interval search restarts the fit there
            try:
                m_, p_, s_ = _lr_errors(S_pl, p, Smin, 1, e[1] if np.isfinite(e[1]) and e[1] > 0 else 0.1,
                                        notes=notes_pl)
                break
            except LowerMinimum as lm:
                notes_pl.append(f'restarted: {lm}')
                p, Smin, e, ok = _minimise(S_pl, lm.z, [0.01, 0.01])
        else:
            m_ = p_ = s_ = None
            ok = False
            notes_pl.append('interval search kept finding lower minima; not converged')
    out['PL'] = dict(log10_F_ref=float(p[0]), alpha=float(p[1]), alpha_err=float(e[1]), S=Smin, AIC=Smin + 4,
                     converged=ok, errors='Hessian')
    if errors:
        out['PL'].update(alpha_err=s_, alpha_err_minus=m_, alpha_err_plus=p_, errors='likelihood ratio, Delta S = 1',
                         interval_notes=notes_pl)
    if n >= 6 and n_detected >= 3:
        def S_b(q):
            if not lo_t <= q[3] <= hi_t:
                return 1e12
            return _sum_profiles(_bpl(q), kernels, profiles, d)
        sb = (start or {}).get('BPL')
        best = None
        cands = [[sb['log10_F_break'], sb['alpha1'], sb['alpha2'], np.log10(sb['t_break'])]] if sb else []
        for ltb in np.linspace(lo_t, hi_t, 9):           # seeds along the break time
            cands.append([p[0] - p[1] * (ltb - np.log10(tref)), max(p[1] + 1.0, 2.0), p[1], ltb])
        for c in cands:
            c = list(c)
            c[3] = float(np.clip(c[3], lo_t, hi_t))
            f = S_b(np.asarray(c, float))
            if best is None or f < best[1]:
                best = (np.asarray(c, float), f)
        q, Sb, eb, okb = _minimise(S_b, best[0], [0.01, 0.01, 0.01, 0.005])
        notes_b = []
        if errors:
            st = lambda k, dflt: eb[k] if np.isfinite(eb[k]) and eb[k] > 0 else dflt
            for _ in range(3):
                try:
                    a1 = _lr_errors(S_b, q, Sb, 1, st(1, 0.2), notes=notes_b)
                    a2 = _lr_errors(S_b, q, Sb, 2, st(2, 0.1), notes=notes_b)
                    lt = _lr_errors(S_b, q, Sb, 3, st(3, 0.02), (lo_t, hi_t), notes=notes_b)
                    break
                except LowerMinimum as lm:
                    notes_b.append(f'restarted: {lm}')
                    q, Sb, eb, okb = _minimise(S_b, lm.z, [0.01, 0.01, 0.01, 0.005])
            else:
                a1 = a2 = lt = (None, None, None)
                okb = False
                notes_b.append('interval search kept finding lower minima; not converged')
        tb = 10 ** q[3]
        out['BPL'] = dict(log10_F_break=float(q[0]), alpha1=float(q[1]), alpha1_err=float(eb[1]), alpha2=float(q[2]),
                          alpha2_err=float(eb[2]), t_break=float(tb), t_break_err=float(tb * np.log(10) * eb[3]),
                          S=Sb, AIC=Sb + 8, converged=okb, errors='Hessian',
                          break_at_edge=bool(min(abs(q[3] - lo_t), abs(q[3] - hi_t)) < 0.01))
        if errors:
            out['BPL'].update(interval_notes=notes_b,
                              alpha1_err=a1[2], alpha1_err_minus=a1[0], alpha1_err_plus=a1[1],
                              alpha2_err=a2[2], alpha2_err_minus=a2[0], alpha2_err_plus=a2[1],
                              t_break_err_minus=None if lt[0] is None else float(tb - 10 ** (q[3] - lt[0])),
                              t_break_err_plus=None if lt[1] is None else float(10 ** (q[3] + lt[1]) - tb),
                              t_break_err=None if lt[2] is None else float(tb * np.log(10) * lt[2]),
                              errors='likelihood ratio, Delta S = 1 (None: the interval reaches a limit)')
        out['delta_AIC_PL_minus_BPL'] = out['PL']['AIC'] - out['BPL']['AIC']
        out['preferred'] = 'BPL' if ok and okb and out['delta_AIC_PL_minus_BPL'] > 2 else 'PL'
    else:
        out['preferred'] = 'PL'
        out['note'] = f'BPL not fitted: {n} windows, {n_detected} detected (needs >= 6 and >= 3)'
    out['converged'] = bool(out[out['preferred']]['converged'])
    out['outside_grid'] = _outside_grid(out, tref, kernels, profiles, d)
    out['deviance_note'] = ('S = sum of -2 Delta lnL from each window\'s own best flux: for Gaussian windows it is '
                            'the chi^2; descriptive, not a calibrated goodness of fit')
    return out


def weighting_index(fp, fitted_index, ul_index):
    """Exposure-weighting index of a window = the index its profile used (3rd review, finding 4): the fitted index for
    a free-index profile, even when it sits at a bound; the upper-limit index for a fixed-index profile."""
    free_profile = str(fp.get('index', 'free')) == 'free'
    return float(fitted_index) if free_profile and np.isfinite(fitted_index) else float(ul_index)


def profile_decay(req, out, lc, peak_name, shift, gti, chi2_res, scan_shifts):
    """Collect the profiles from the peak window on (detections and upper limits), build the exposure kernels and fit.
    Returns the profile_fit block for evolution.json."""
    out = Path(out)
    t0s = np.asarray(lc['t0'], float)
    order = np.argsort(t0s)
    names = [str(n) for n in np.asarray(lc['name'])[order]]
    if peak_name not in names:
        return dict(status='unavailable', reason=f'peak window {peak_name} not in the light curve')
    use, missing = [], []
    for i in order[names.index(peak_name):]:
        r = lc[i]
        if r['status'] != 'ok':
            continue
        f = out / 'fits' / f"{r['name']}.json"
        fp = json.loads(f.read_text()).get('flux_profile') if f.exists() else None
        if not fp or fp.get('status') != 'ok':
            missing.append(str(r['name']))
            continue
        idx = weighting_index(fp, float(r['index']), float(req['analysis']['ul_index']))
        use.append((str(r['name']), float(r['t0']) - shift, float(r['t1']) - shift, bool(r['upper_limit']), fp, idx))
    if missing and not use:
        return dict(status='unavailable', reason='no flux profiles in the fit files (run made before 2 Dec 2026 or '
                                                 'profiles failed)', windows_without_profile=missing)
    n_det = sum(not u[3] for u in use)
    if n_det < 3:
        return dict(status='insufficient', reason=f'{n_det} detected windows with profiles from the peak on',
                    windows_without_profile=missing)
    win = [(u[1], u[2]) for u in use]
    pieces = good_pieces(win, gti)
    try:
        per, info = gtexposure_rows(req, out, [(u[0], u[1] + shift, u[2] + shift, u[5]) for u in use])
        kernels = [exposure_kernels([w_], [pc], (r[0] - shift, r[1] - shift, r[2]))[0]
                   for w_, pc, r in zip(win, pieces, per)]
        weighting = dict(kind='exposure-weighted: gtexposure, effective area weighted with each window index', **info)
    except Exception as exc:                          # tool failure or unsupported event type: plain good time, said so
        flat = (np.array([w0 for w0, _ in win]), np.array([w1 for _, w1 in win]), np.ones(len(win)))
        kernels = exposure_kernels(win, pieces, flat)
        weighting = dict(kind='good time, constant exposure (exposure weighting unavailable)', reason=repr(exc)[:300])
    keep = [k is not None for k in kernels]
    dropped = [u[0] for u, k in zip(use, keep) if not k]
    use = [u for u, k in zip(use, keep) if k]
    kernels = [k for k in kernels if k is not None]
    win = [(u[1], u[2]) for u in use]
    profiles = [Profile(u[4]['flux'], u[4]['dloglike2'], u[4].get('d2_at_zero_flux')) for u in use]
    n_det = sum(not u[3] for u in use)
    res = fit_decay_profile(win, kernels, profiles, n_det, start=chi2_res)
    for o in res.get('outside_grid', []):
        o['window'] = use[o['window']][0]
    tails = {u[0]: pr.lo_kind for u, pr in zip(use, profiles)}
    scan = []
    for dsh in scan_shifts:
        if win[0][0] - dsh <= 0:
            continue
        r2 = fit_decay_profile([(a - dsh, b - dsh) for a, b in win], kernels, profiles, n_det, start=res, d=dsh,
                               errors=False)
        scan.append(dict(t0_shift_s=float(dsh), alpha_PL=r2['PL']['alpha'], alpha1=r2.get('BPL', {}).get('alpha1'),
                         alpha2=r2.get('BPL', {}).get('alpha2'), t_break=r2.get('BPL', {}).get('t_break'),
                         preferred=r2['preferred'], converged_PL=r2['PL']['converged'],
                         converged_BPL=r2.get('BPL', {}).get('converged'),
                         n_outside_grid=len(r2.get('outside_grid', []))))
    # a window without a usable profile makes the profile fit incomplete (3rd review, finding 2): it is still recorded,
    # but the summary then falls back to the chi^2 fit over all windows instead of quoting a fit over a subset
    status = 'incomplete' if (missing or dropped) else 'ok'
    return dict(status=status, method='sum of per-window profile likelihoods of the photon flux', weighting=weighting,
                reason=(f"no usable profile for {', '.join(missing + dropped)}; fitted without them, not the main result"
                        if status == 'incomplete' else None),
                fitted_windows=[u[0] for u in use], upper_limit_windows=[u[0] for u in use if u[3]],
                windows_without_profile=missing, windows_without_exposure=dropped,
                weighting_index={u[0]: u[5] for u in use}, lower_tails=tails, **res, t0_scan=scan)


def adequacy(m, n, warning=None):
    """Separate from the AIC preference (29 Nov review, #13): goodness of fit of the preferred model. The p-value is
    descriptive only: bins and the peak are chosen from the data and upper limits are left out, so this is not a
    calibrated chi-square test."""
    from scipy.stats import chi2 as chi2_dist
    dof = int(m['dof'])
    p = float(chi2_dist.sf(m['chi2'], dof)) if dof > 0 else None
    k = n - dof
    aicc = m['AIC'] + (2 * k * (k + 1) / (n - k - 1) if n - k - 1 > 0 else float('inf'))
    return dict(chi2=float(m['chi2']), dof=dof, chi2_per_dof=float(m['chi2'] / dof) if dof > 0 else None,
                p_nominal=p, AICc=float(aicc), poor_fit=bool(p is not None and p < 0.01),
                break_at_edge=bool(warning), note='descriptive; relative preference (AIC) is not adequacy')


def run(req, out, t0_met=None, t0_source=None):
    from astropy.table import Table

    from . import style
    out = Path(out).resolve()
    rep = out / 'report'
    ev = req['event']
    evo = req.get('evolution') or {}
    T0w = float(ev['t0_met'])
    T0d = float(t0_met if t0_met is not None else evo.get('t0_met', T0w))
    src = t0_source or evo.get('t0_source') or ('event T0 (window T0)' if T0d == T0w else 'not stated')
    shift = T0d - T0w                       # t_decay = t_window - shift
    lc = Table.read(rep / 'lightcurve.ecsv')
    kind = str(evo.get('flux_kind', 'photon'))
    if kind not in ('photon', 'energy'):
        print(f"evolution: evolution.flux_kind must be 'photon' or 'energy', not {kind!r}")
        return 2
    gti_w = json.loads((out / 'prepare' / 'prepare_summary.json').read_text()).get('gtis_relative_s')
    gti = [(float(a) - shift, float(b) - shift) for a, b in gti_w] if gti_w else None
    fcol, ecol = ('energy_flux', 'energy_flux_err') if kind == 'energy' else ('photon_flux', 'photon_flux_err')
    det = (lc['status'] == 'ok') & (~lc['upper_limit']) & np.isfinite(lc[fcol]) & np.isfinite(lc[ecol]) & (lc[ecol] > 0)
    rows = lc[det]
    srt = np.argsort(np.asarray(lc['t0']))
    if np.any(np.asarray(lc['t0'])[srt][1:] < np.asarray(lc['t1'])[srt][:-1] - 1e-6):
        write_json(rep / 'evolution.json', dict(made_utc=utc_now(), event=ev['name'], status='not a light curve',
                   reason='the windows overlap (e.g. catalog GBM/LAT/BEST windows)', T0_decay_MET=T0d,
                   T0_decay_source=src, preferred=None, PL={'alpha': None}))
        print('evolution: windows overlap; not a light curve, no decay fit')
        return 0
    ipk = int(np.argmax(rows[fcol])) if len(rows) else 0
    fit_rows = rows[ipk:]
    if len(fit_rows) < 3:      # 2nd LAT GRB catalogue: a decay fit needs >= 3 detected points
        write_json(rep / 'evolution.json', dict(made_utc=utc_now(), event=ev['name'], status='insufficient',
                   reason=f'{len(fit_rows)} detected windows from the peak on; a decay fit needs >= 3',
                   T0_decay_MET=T0d, T0_decay_source=src, preferred=None, PL={'alpha': None}))
        print(f'evolution: only {len(fit_rows)} detected windows from the peak on; no decay fit (needs >= 3)')
        return 0
    win = [(a - shift, b - shift) for a, b in zip(fit_rows['t0'], fit_rows['t1'])]
    if win[0][0] <= 0:
        print('evolution: the first fitted window starts before T0_decay; cannot fit a decay in log time')
        return 1
    res = fit_decay(win, np.asarray(fit_rows[fcol]), np.asarray(fit_rows[ecol]), gti=gti)

    # T0 scan: shift the origin from well before the trigger to just before the first fitted window
    t_first = win[0][0]
    scan = []
    for d in np.linspace(-0.5 * t_first, 0.9 * t_first, 15):
        w2 = [(a - d, b - d) for a, b in win]
        g2 = [(a - d, b - d) for a, b in gti] if gti else None
        r2 = fit_decay(w2, np.asarray(fit_rows[fcol]), np.asarray(fit_rows[ecol]), gti=g2)
        scan.append(dict(t0_shift_s=float(d), alpha_PL=r2['PL']['alpha'], chi2_PL=r2['PL']['chi2'],
                         alpha1=r2.get('BPL', {}).get('alpha1'), alpha2=r2.get('BPL', {}).get('alpha2'),
                         t_break=r2.get('BPL', {}).get('t_break'), chi2_BPL=r2.get('BPL', {}).get('chi2')))
    # profile-likelihood fit (main result): photon flux only, because the profiles are in photon flux
    if kind == 'photon':
        try:
            prof = profile_decay(req, out, lc, str(fit_rows['name'][0]), shift, gti, res,
                                 np.linspace(-0.5 * t_first, 0.9 * t_first, 15))
        except Exception as exc:                      # recorded, never fatal: the chi^2 fit still stands
            prof = dict(status='failed', reason=repr(exc)[:300])
    else:
        prof = dict(status='not applicable', reason='the profiles are in photon flux; evolution.flux_kind is energy')
    first_photon = None
    phs = rep / 'photons_summary.json'
    if phs.exists():
        ps = json.loads(phs.read_text())
        if ps.get('first_above_100MeV'):
            first_photon = ps['first_above_100MeV']['t'] - shift
    result = dict(made_utc=utc_now(), event=ev['name'], T0_decay_MET=T0d, T0_decay_source=src,
                  T0_windows_MET=T0w, flux_kind=kind,
                  flux_kind_source='request evolution.flux_kind' if 'flux_kind' in evo else 'default (photon flux)',
                  window_average='model averaged over the good time in each window, constant A_eff assumed', fitted_windows=list(fit_rows['name']),
                  fit_statistic='chi2 on log10 flux; models averaged over the good time in each window', **res,
                  first_LAT_photon_P_gt_0p9_s=first_photon, t0_scan=scan, profile_fit=prof,
                  main_result='profile_fit' if prof.get('status') == 'ok' else 'chi2 (profile fit ' + prof.get('status', '?') + ')')
    write_json(rep / 'evolution.json', result)

    # ---- Fig C
    style.apply_pub_style()
    import matplotlib.pyplot as plt
    fig = plt.figure(figsize=(13, 6.2))
    gs = fig.add_gridspec(2, 2, width_ratios=[1.5, 1], height_ratios=[2.2, 1], hspace=0.06, wspace=0.28)
    ax, axr, axs = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[:, 1])
    t0s = np.array([a for a, _ in win])
    t1s = np.array([b for _, b in win])
    mid = np.sqrt(t0s * t1s)
    F, E = np.asarray(fit_rows[fcol]), np.asarray(fit_rows[ecol])
    pre = rows[:ipk]
    if len(pre):
        pm = [(max(a - shift, 1e-3), b - shift) for a, b in zip(pre['t0'], pre['t1'])]
        pmid = np.array([np.sqrt(max(a, 1e-3) * b) for a, b in pm])
        ax.errorbar(pmid, pre[fcol], yerr=pre[ecol], xerr=[pmid - [a for a, _ in pm], [b for _, b in pm] - pmid],
                    fmt='o', mfc='white', color='0.5', ms=5, elinewidth=0.9, label='before the peak (not fitted)')
    ax.errorbar(mid, F, yerr=E, xerr=[mid - t0s, t1s - mid], fmt='o', ms=5, color=style.COLORS['agent'],
                elinewidth=1.0, label='AgenticLAT (fitted)', zorder=5)
    tt = np.geomspace(t0s[0], t1s[-1], 400)
    tref = res['t_ref']
    pl = res['PL']
    ax.plot(tt, _pl([pl['log10_F_ref'], pl['alpha']], tref)(tt), '--', color='0.35', lw=1.3,
            label=rf"PL: $\alpha$ = {pl['alpha']:.2f} $\pm$ {pl['alpha_err']:.2f}  ($\chi^2$/dof = {pl['chi2']:.1f}/{pl['dof']})")
    curves = {'PL': _pl([pl['log10_F_ref'], pl['alpha']], tref)}
    if 'BPL' in res:
        b = res['BPL']
        f_b = _bpl([b['log10_F_break'], b['alpha1'], b['alpha2'], np.log10(b['t_break'])])
        curves['BPL'] = f_b
        ax.plot(tt, f_b(tt), '-', color='#c0392b', lw=1.5,
                label=rf"BPL: $\alpha_1$ = {b['alpha1']:.2f}, $\alpha_2$ = {b['alpha2']:.2f}, $t_b$ = {b['t_break']:.0f} s"
                      rf"  ($\chi^2$/dof = {b['chi2']:.1f}/{b['dof']})")
    if prof.get('status') == 'ok':
        pp = prof[prof['preferred']]
        if prof['preferred'] == 'BPL':
            f_p = _bpl([pp['log10_F_break'], pp['alpha1'], pp['alpha2'], np.log10(pp['t_break'])])
            lab = (rf"profile BPL: $\alpha_1$ = {pp['alpha1']:.2f}, $\alpha_2$ = {pp['alpha2']:.2f}, "
                   rf"$t_b$ = {pp['t_break']:.0f} s")
        else:
            f_p = _pl([pp['log10_F_ref'], pp['alpha']], prof['t_ref'])
            lab = rf"profile PL: $\alpha$ = {pp['alpha']:.2f} $\pm$ {_pm(pp['alpha_err'])}"
        ax.plot(tt, f_p(tt), '-', color='k', lw=2.2, alpha=0.75, label=lab + ' (main result)', zorder=6)
        uln = set(prof['upper_limit_windows'])
        ulr = lc[[str(nm) in uln for nm in lc['name']]]
        if len(ulr):
            um = np.sqrt((ulr['t0'] - shift) * (ulr['t1'] - shift))
            ax.errorbar(um, ulr['photon_flux_ul'], yerr=0.35 * np.asarray(ulr['photon_flux_ul']), uplims=True,
                        fmt='none', color='0.4', elinewidth=1.0, label='upper limits (in the profile fit)')
    best = curves[res['preferred']]
    model = np.array([_avg(best, a, c, pc) for (a, c), pc in zip(win, good_pieces(win, gti))])
    axr.errorbar(mid, (F - model) / E, xerr=[mid - t0s, t1s - mid], fmt='o', ms=5, color=style.COLORS['agent'], elinewidth=1.0)
    axr.axhline(0, color='0.5', ls='--', lw=0.9)
    for a in (ax, axr):
        a.set_xscale('log')
    ax.set_yscale('log')
    xl = ax.get_xlim()
    axr.set_xlim(xl)                                 # residual axis follows the flux axis (which includes pre-peak points)
    ax.tick_params(labelbottom=False)
    ax.set_ylabel(r'$F_E$ [erg cm$^{-2}$ s$^{-1}$]' if kind == 'energy' else r'$F_{\rm ph}$ [cm$^{-2}$ s$^{-1}$]', fontsize=15)
    axr.set_ylabel(rf"$\chi$ ({res['preferred']})", fontsize=15)
    axr.set_xlabel(rf'$t - T_0$ [s]   ($T_0$ = MET {T0d:.3f}, {src.split(",")[0]})', fontsize=14)
    ax.legend(loc='lower left', fontsize=8.5, framealpha=0.9)
    ax.set_title(ev['name'], loc='left', fontsize=16)
    d = np.array([s['t0_shift_s'] for s in scan])
    axs.plot(d, [s['alpha_PL'] for s in scan], 'o--', color='0.35', ms=4, label=r'PL $\alpha$')
    if scan[0]['alpha1'] is not None:
        axs.plot(d, [s['alpha1'] for s in scan], 's-', color='#c0392b', ms=4, label=r'BPL $\alpha_1$')
        axs.plot(d, [s['alpha2'] for s in scan], '^-', color=style.COLORS['agent'], ms=4, label=r'BPL $\alpha_2$')
    if prof.get('status') == 'ok' and prof.get('t0_scan'):
        ps = prof['t0_scan']
        dp = np.array([x['t0_shift_s'] for x in ps])
        axs.plot(dp, [x['alpha_PL'] for x in ps], 'o', mfc='none', color='0.35', ms=6, label=r'profile PL $\alpha$')
        if ps[0]['alpha1'] is not None:
            axs.plot(dp, [x['alpha1'] for x in ps], 's', mfc='none', color='#c0392b', ms=6, label=r'profile $\alpha_1$')
            axs.plot(dp, [x['alpha2'] for x in ps], '^', mfc='none', color=style.COLORS['agent'], ms=6,
                     label=r'profile $\alpha_2$')
    axs.axvline(0, color='0.5', lw=0.9, ls=':')
    if first_photon is not None and d.min() < first_photon < d.max():
        axs.axvline(first_photon, color='0.5', lw=0.9, ls='-.')
        axs.text(first_photon, 0.98, ' first LAT photon', rotation=90, va='top', ha='right', fontsize=10,
                 transform=axs.get_xaxis_transform())
    axs.set_xlabel(r'Shift of $T_0$ [s]')
    axs.set_ylabel(r'Decay index')
    axs.legend(loc='best', fontsize=9, framealpha=0.9)
    style.save_fig(fig, str(rep / 'figC_decay'))
    msg = f"evolution: {len(win)} windows from {fit_rows['name'][0]}; PL alpha={pl['alpha']:.2f}+-{pl['alpha_err']:.2f}"
    if 'BPL' in res:
        b = res['BPL']
        msg += (f"; BPL a1={b['alpha1']:.2f}+-{b['alpha1_err']:.2f} a2={b['alpha2']:.2f}+-{b['alpha2_err']:.2f} "
                f"tb={b['t_break']:.1f}+-{b['t_break_err']:.1f} s; dAIC(PL-BPL)={res['delta_AIC_PL_minus_BPL']:.1f}")
    print(msg + f"; preferred {res['preferred']} (chi^2); T0_decay = {T0d:.3f} ({src})")
    if prof.get('status') == 'ok':
        pp = prof[prof['preferred']]
        m2 = (f"evolution: profile fit ({len(prof['fitted_windows'])} windows, {len(prof['upper_limit_windows'])} upper "
              f"limits, {prof['weighting']['kind'].split(':')[0]}): PL alpha={prof['PL']['alpha']:.2f}+-{_pm(prof['PL']['alpha_err'])}")
        if 'BPL' in prof:
            b = prof['BPL']
            m2 += (f"; BPL a1={b['alpha1']:.2f}+-{_pm(b['alpha1_err'])} a2={b['alpha2']:.2f}+-{_pm(b['alpha2_err'])} "
                   f"tb={b['t_break']:.1f} s; dAIC(PL-BPL)={prof['delta_AIC_PL_minus_BPL']:.1f}")
        if prof.get('outside_grid'):
            print('evolution: WARNING profile fit: ' + '; '.join(f"{o['model']} {o['window']} {o['side']} its grid"
                                                                for o in prof['outside_grid']))
        print(m2 + f"; preferred {prof['preferred']} (main result)")
        if not prof['converged']:
            print(f"evolution: WARNING the profile fit's preferred model did not converge; do not quote its indices")
    else:
        print(f"evolution: profile fit {prof.get('status')}: {prof.get('reason', '')}")
    if not res['converged']:
        print(f"evolution: WARNING the preferred model ({res['preferred']}) did not converge; do not quote its indices")
    return 0

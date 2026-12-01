"""Evolution: decay of the LAT flux after its peak — power law (PL) and sharply broken power law (BPL).

- Time origin T0_decay is stated explicitly: request "evolution": {"t0_met", "t0_source"}, or the CLI
  --t0-met/--t0-source, or else the event T0. It need not equal the T0 used to define the windows.
- Fitted windows: detections from the peak-flux window onward. Each model is averaged over the GOOD TIME inside each
  window (not evaluated at the window centre, and not over gaps), assuming a constant effective area within the good
  time; the exact observable would weight by A_eff(t), which is not computed here (29 Nov review, answer d).
- Observable: photon flux unless the request says evolution.flux_kind = 'energy'; never inferred from other files.
- Fit statistic: chi^2 on log10 flux with symmetric log errors; model choice by AIC (Delta AIC = PL - BPL).
- The decay index depends on T0_decay, so the fit is repeated over a scan of T0 shifts.
"""
import json
from pathlib import Path

import numpy as np

from .util import utc_now, write_json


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
                  first_LAT_photon_P_gt_0p9_s=first_photon, t0_scan=scan)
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
    ax.legend(loc='lower left', fontsize=10)
    ax.set_title(ev['name'], loc='left', fontsize=16)
    d = np.array([s['t0_shift_s'] for s in scan])
    axs.plot(d, [s['alpha_PL'] for s in scan], 'o--', color='0.35', ms=4, label=r'PL $\alpha$')
    if scan[0]['alpha1'] is not None:
        axs.plot(d, [s['alpha1'] for s in scan], 's-', color='#c0392b', ms=4, label=r'BPL $\alpha_1$')
        axs.plot(d, [s['alpha2'] for s in scan], '^-', color=style.COLORS['agent'], ms=4, label=r'BPL $\alpha_2$')
    axs.axvline(0, color='0.5', lw=0.9, ls=':')
    if first_photon is not None and d.min() < first_photon < d.max():
        axs.axvline(first_photon, color='0.5', lw=0.9, ls='-.')
        axs.text(first_photon, 0.98, ' first LAT photon', rotation=90, va='top', ha='right', fontsize=10,
                 transform=axs.get_xaxis_transform())
    axs.set_xlabel(r'Shift of $T_0$ [s]')
    axs.set_ylabel(r'Decay index')
    axs.legend(loc='best', fontsize=10)
    style.save_fig(fig, str(rep / 'figC_decay'))
    msg = f"evolution: {len(win)} windows from {fit_rows['name'][0]}; PL alpha={pl['alpha']:.2f}+-{pl['alpha_err']:.2f}"
    if 'BPL' in res:
        b = res['BPL']
        msg += (f"; BPL a1={b['alpha1']:.2f}+-{b['alpha1_err']:.2f} a2={b['alpha2']:.2f}+-{b['alpha2_err']:.2f} "
                f"tb={b['t_break']:.1f}+-{b['t_break_err']:.1f} s; dAIC(PL-BPL)={res['delta_AIC_PL_minus_BPL']:.1f}")
    print(msg + f"; preferred {res['preferred']}; T0_decay = {T0d:.3f} ({src})")
    if not res['converged']:
        print(f"evolution: WARNING the preferred model ({res['preferred']}) did not converge; do not quote its indices")
    return 0

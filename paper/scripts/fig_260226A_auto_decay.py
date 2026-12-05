#!/usr/bin/env python3
"""Paper Fig. 4 (v10): decay of the GRB 260226A flux after its peak, with T0 at the GBM trigger.

Reads runs/v8/GRB260226A_auto/report/evolution.json (T0_decay_MET 793795080.95811, GBM trigger; fitted windows
A03-A24; chi^2 fits PL and BPL; profile_fit; both T0 scans; first_LAT_photon_P_gt_0p9_s), report/lightcurve.ecsv
(window times in s from T0_MET 793795080.000) and prepare/prepare_summary.json (good time, for the window averages).

What is plotted reproduces Fig C of the engine, src/agenticlat/evolution.py run() (lines 652-735 at the paper commit):
  * time axis t - T0_decay = t_window - shift, shift = T0_decay - T0_windows = 0.958 s;
  * fitted windows (detections from the peak-flux window on): x = geometric mid, bars to the window edges, photon flux
    with its error; detections before the peak: open grey circles (lower edge floored at 1e-3 s as in the engine);
  * curves on np.geomspace(first fitted t0, last fitted t1, 400): chi^2 PL (log10_F_ref, alpha, t_ref), chi^2 BPL
    and the profile-likelihood BPL (log10_F_break, alpha1, alpha2, t_break), evaluated with the engine's _pl and _bpl;
  * upper-limit windows of the profile fit as downward arrows (none in this run);
  * residuals (F - <model>)/sigma of the chi^2 preferred model (BPL), the model averaged over the good time in each
    window with the engine's _avg and good_pieces;
  * right: alpha_PL, alpha1, alpha2 against the T0 shift for the chi^2 scan and the profile scan; dotted line at zero
    shift, dash-dotted line at the first LAT photon with P > 0.9.
Changed from the engine figure: the profile fit is the solid, heavy curve and the filled markers; the chi^2 comparator
is dashed with open markers and is named in the legend; BPL indices use squares and diamonds (no triangles); no
numbers in the legend (they are in the text and Table 3).
Writes paper/figures/v10/fig_260226A_auto_decay.pdf/.png, then checks the plotted values.
Run: /Users/salim/anaconda3/bin/python3 paper/scripts/fig_260226A_auto_decay.py
"""
import sys

import numpy as np
from matplotlib.lines import Line2D

import latent_figstyle as S
from lightcurve_panels import plain_log_ticks, sci_log_ticks

sys.path.insert(0, str(S.ROOT / 'src'))
from agenticlat.evolution import _avg, _bpl, _pl, good_pieces  # noqa: E402  (engine model functions, read-only use)

plt = S.plt
RUN = S.ROOT / 'runs/v8/GRB260226A_auto'
STEM = 'fig_260226A_auto_decay'
WIDTH = 0.78 * S.TEXT_W                       # \includegraphics[width=0.78\textwidth]


def main():
    from astropy.table import Table
    S.setup()
    evj = S.read_json(RUN / 'report/evolution.json')
    lc = Table.read(RUN / 'report/lightcurve.ecsv')
    assert evj['flux_kind'] == 'photon' and evj['profile_fit']['status'] == 'ok'
    shift = float(evj['T0_decay_MET']) - float(lc.meta['T0_MET'])
    gti_w = S.read_json(RUN / 'prepare/prepare_summary.json')['gtis_relative_s']
    gti = [(float(a) - shift, float(b) - shift) for a, b in gti_w]
    ok = (np.asarray(lc['status']) == 'ok') & ~np.asarray(lc['upper_limit'], bool)
    det = lc[ok & np.isfinite(np.asarray(lc['photon_flux'], float)) & (np.asarray(lc['photon_flux_err'], float) > 0)]
    names = list(det['name'])
    ipk = names.index(evj['fitted_windows'][0])
    fit, pre = det[ipk:], det[:ipk]
    assert list(fit['name']) == evj['fitted_windows']
    win = [(float(a) - shift, float(b) - shift) for a, b in zip(fit['t0'], fit['t1'])]
    t0s, t1s = np.array([a for a, _ in win]), np.array([b for _, b in win])
    mid = np.sqrt(t0s * t1s)
    F, E = np.asarray(fit['photon_flux'], float), np.asarray(fit['photon_flux_err'], float)

    fig = plt.figure(figsize=(S.canvas(WIDTH), 2.75), layout='constrained')
    fig.get_layout_engine().set(w_pad=S.W_PAD, h_pad=S.W_PAD, hspace=0.0, wspace=0.03)
    gs = fig.add_gridspec(2, 2, width_ratios=[1.45, 1], height_ratios=[2.3, 1])
    ax, axr, axs = fig.add_subplot(gs[0, 0]), fig.add_subplot(gs[1, 0]), fig.add_subplot(gs[:, 1])
    ms, mew, elw = S.pt(7), S.pt(1.1), S.pt(1.3)
    H = {}
    if len(pre):
        pm = [(max(float(a) - shift, 1e-3), float(b) - shift) for a, b in zip(pre['t0'], pre['t1'])]
        pmid = np.array([np.sqrt(max(a, 1e-3) * b) for a, b in pm])
        H['pre'] = ax.errorbar(pmid, np.asarray(pre['photon_flux'], float), yerr=np.asarray(pre['photon_flux_err'], float),
                               xerr=[pmid - [a for a, _ in pm], [b for _, b in pm] - pmid], fmt='o', ms=ms, mfc='white',
                               mec=S.C_LIGHT, mew=mew, ecolor=S.C_LIGHT, elinewidth=elw, capsize=0, zorder=4,
                               label='before the peak, not fitted')
    H['fit'] = ax.errorbar(mid, F, yerr=E, xerr=[mid - t0s, t1s - mid], fmt='o', ms=ms, mfc=S.tint(S.C_LATENT),
                           mec=S.C_LATENT, mew=mew, ecolor=S.C_LATENT, elinewidth=elw, capsize=0, zorder=5,
                           label='LATENT, fitted windows')
    tt = np.geomspace(t0s[0], t1s[-1], 400)
    pl, b, pp = evj['PL'], evj['BPL'], evj['profile_fit']
    assert evj['preferred'] == 'BPL' and pp['preferred'] == 'BPL'
    f_pl = _pl([pl['log10_F_ref'], pl['alpha']], evj['t_ref'])
    f_b = _bpl([b['log10_F_break'], b['alpha1'], b['alpha2'], np.log10(b['t_break'])])
    q = pp['BPL']
    f_p = _bpl([q['log10_F_break'], q['alpha1'], q['alpha2'], np.log10(q['t_break'])])
    H['chi2_pl'], = ax.plot(tt, f_pl(tt), color=S.C_GREY, lw=S.pt(1.6), ls=(0, (5, 1.6, 1, 1.6)), zorder=6,
                            label=r'$\chi^2$ PL (comparator)')
    H['chi2_bpl'], = ax.plot(tt, f_b(tt), color=S.C_MODEL, lw=S.pt(1.6), ls=(0, (4, 2)), zorder=6,
                             label=r'$\chi^2$ BPL (comparator)')
    H['prof'], = ax.plot(tt, f_p(tt), color=S.C_MODEL, lw=S.pt(3.2), zorder=7, solid_capstyle='round',
                         label='profile-likelihood BPL (main result)')
    uln = set(pp['upper_limit_windows'])
    ulr = lc[[str(nm) in uln for nm in lc['name']]]
    if len(ulr):
        um = np.sqrt((np.asarray(ulr['t0']) - shift) * (np.asarray(ulr['t1']) - shift))
        y = np.asarray(ulr['photon_flux_ul'], float)
        H['ul'] = ax.errorbar(um, y, yerr=0.35 * y, uplims=True, fmt='none', ecolor=S.C_GREY, elinewidth=elw,
                              label='upper limits (in the profile fit)')
    model = np.array([_avg(f_b, a, c, pc) for (a, c), pc in zip(win, good_pieces(win, gti))])
    H['resid'] = axr.errorbar(mid, (F - model) / E, xerr=[mid - t0s, t1s - mid], fmt='o', ms=ms, mfc=S.tint(S.C_LATENT),
                              mec=S.C_LATENT, mew=mew, ecolor=S.C_LATENT, elinewidth=elw, capsize=0, zorder=5)
    axr.axhline(0, color=S.C_GREY, ls=(0, (4, 2)), lw=S.pt(1.4), zorder=3)
    axr.text(0.02, 0.92, r'residuals of the $\chi^2$ BPL', transform=axr.transAxes, ha='left', va='top',
             fontsize=S.pt(11), style='italic', color='0.35')
    for a in (ax, axr):
        a.set_xscale('log')
        a.set_xlim(12.0, 1500.0)
    ax.set_yscale('log')
    ax.set_ylim(7e-6, 4e-2)
    axr.set_ylim(-3.6, 3.6)
    ax.tick_params(labelbottom=False)
    plain_log_ticks(axr.xaxis, [20, 50, 100, 200, 500, 1000])
    plain_log_ticks(ax.xaxis, [20, 50, 100, 200, 500, 1000])
    ax.tick_params(labelbottom=False)
    sci_log_ticks(ax.yaxis, [1e-5, 1e-4, 1e-3, 1e-2])
    ax.set_ylabel(r'$F_{\rm ph}$, 0.1–100 GeV (cm$^{-2}$ s$^{-1}$)')
    axr.set_ylabel(r'Residual ($\sigma$)')
    axr.set_xlabel('Time since GBM trigger (s)')
    fig.align_ylabels([ax, axr])
    order = ['fit', 'pre', 'prof', 'chi2_bpl', 'chi2_pl'] + (['ul'] if 'ul' in H else [])
    ax.legend([H[k] for k in order if k in H], [H[k].get_label() for k in order if k in H], loc='upper right')

    # right: decay indices against the T0 shift
    scan, ps = evj['t0_scan'], pp['t0_scan']
    d = np.array([s['t0_shift_s'] for s in scan])
    dp = np.array([s['t0_shift_s'] for s in ps])
    series = (('alpha_PL', r'$\alpha$ (PL)', 'o', S.C_GREY), ('alpha1', r'$\alpha_1$', 's', S.C_MODEL),
              ('alpha2', r'$\alpha_2$', 'D', S.C_MODEL2))
    for key, lab, mk, col in series:
        H[f'scan_chi2_{key}'], = axs.plot(d, [s[key] for s in scan], ls=(0, (4, 2)), lw=S.pt(1.3), color=col,
                                          marker=mk, ms=S.pt(6.5) if mk != 'D' else S.pt(5.8), mfc='white', mec=col,
                                          mew=S.pt(1.1), zorder=4)
        H[f'scan_prof_{key}'], = axs.plot(dp, [s[key] for s in ps], ls='-', lw=S.pt(2.2), color=col, marker=mk,
                                          ms=S.pt(7.5) if mk != 'D' else S.pt(6.8), mfc=S.tint(col, 0.55), mec=col,
                                          mew=S.pt(1.1), zorder=5)
    # direct labels at the left end of each profile series
    lpos = {'alpha_PL': (dp[0] + 0.4, ps[0]['alpha_PL'] + 0.75), 'alpha1': (dp[0] + 3.8, ps[0]['alpha1'] + 0.05),
            'alpha2': (dp[0] + 0.4, ps[0]['alpha2'] - 0.55)}
    for key, lab, mk, col in series:
        axs.text(*lpos[key], lab, color=col, fontsize=S.pt(13), ha='left', va='center')
    axs.axvline(0, color=S.C_GREY, lw=S.pt(1.2), ls=':', zorder=2)
    fp = evj['first_LAT_photon_P_gt_0p9_s']
    H['first_photon'] = None
    if fp is not None and d.min() < fp < d.max():
        H['first_photon'] = axs.axvline(fp, color=S.C_GREY, lw=S.pt(1.2), ls='-.', zorder=2)
        axs.text(fp - 0.6, 0.80, 'first LAT photon', rotation=90, va='top', ha='right', fontsize=S.pt(11),
                 style='italic', color='0.35', transform=axs.get_xaxis_transform())
    axs.set_xlim(d.min() - 1.8, d.max() + 1.8)
    axs.set_ylim(0.6, 10.3)
    axs.set_xlabel(r'Shift of $T_0$ (s)')
    axs.set_ylabel('Decay index')
    prox = [Line2D([], [], color='0.25', ls='-', lw=S.pt(2.2), marker='s', ms=S.pt(7.5), mfc=S.tint('0.25', 0.55),
                   mec='0.25', mew=S.pt(1.1)),
            Line2D([], [], color='0.25', ls=(0, (4, 2)), lw=S.pt(1.3), marker='s', ms=S.pt(6.5), mfc='white',
                   mec='0.25', mew=S.pt(1.1))]
    axs.legend(prox, ['profile likelihood', r'$\chi^2$ comparator'], loc='upper right', bbox_to_anchor=(0.80, 1.0))
    pdf = S.savefig(fig, STEM)
    return dict(H=H, ax=ax, axr=axr, axs=axs, tt=tt, shift=shift, gti=gti, evj=evj)


def check(o):
    """Plotted values against lightcurve.ecsv (csv reader), evolution.json and prepare_summary.json (json)."""
    ck = S.Check(STEM)
    H, evj = o['H'], S.read_json(RUN / 'report/evolution.json')
    rows = S.read_ecsv_plain(RUN / 'report/lightcurve.ecsv')
    T0w = S.ecsv_meta(RUN / 'report/lightcurve.ecsv', 'T0_MET')
    shift = evj['T0_decay_MET'] - T0w
    ck.close(f'T0 shift (T0_decay {evj["T0_decay_MET"]} - T0_windows {T0w})', [o['shift']], [shift])
    ck.true('T0_decay source is the GBM trigger', evj['T0_decay_source'].startswith('GBM trigger'))
    by = {r['name']: r for r in rows}
    fitw = [by[n] for n in evj['fitted_windows']]
    det = [r for r in rows if r['status'] == 'ok' and not r['upper_limit']]
    prew = det[:[r['name'] for r in det].index(evj['fitted_windows'][0])]
    ck.true('fitted windows start at the peak-flux detection',
            evj['fitted_windows'][0] == max(det, key=lambda r: r['photon_flux'])['name'])
    f = S.errorbar_arrays(H['fit'])
    ck.count('fitted windows plotted vs evolution.json n_points', len(f['x']), evj['n_points'])
    a0 = np.array([r['t0'] - shift for r in fitw])
    a1 = np.array([r['t1'] - shift for r in fitw])
    ck.close('fitted x = sqrt(t0 t1), decay frame', f['x'], np.sqrt(a0 * a1))
    ck.close('fitted x-bar ends = window edges', np.r_[f['xlo'], f['xhi']], np.r_[a0, a1], rtol=1e-12)
    ck.close('fitted photon_flux', f['y'], [r['photon_flux'] for r in fitw])
    ck.close('fitted photon_flux_err', f['yhi'] - f['y'], [r['photon_flux_err'] for r in fitw], rtol=1e-9)
    p = S.errorbar_arrays(H['pre']) if 'pre' in H else dict(x=np.array([]))
    ck.count('pre-peak detections plotted', len(p['x']), len(prew))
    if prew:
        ck.close('pre-peak photon_flux', p['y'], [r['photon_flux'] for r in prew])
        ck.close('pre-peak x', p['x'], [np.sqrt(max(r['t0'] - shift, 1e-3) * (r['t1'] - shift)) for r in prew])
    ck.count('profile-fit upper limits plotted', 1 if 'ul' in H else 0, 1 if evj['profile_fit']['upper_limit_windows'] else 0)
    # curves: independent formulas, not the engine functions
    tt = np.geomspace(a0[0], a1[-1], 400)
    pl, b, q = evj['PL'], evj['BPL'], evj['profile_fit']['BPL']

    def bpl(t, lf, x1, x2, tb):
        return 10 ** lf * np.where(t < tb, (t / tb) ** (-x1), (t / tb) ** (-x2))
    for key, want in (('chi2_pl', 10 ** pl['log10_F_ref'] * (tt / evj['t_ref']) ** (-pl['alpha'])),
                      ('chi2_bpl', bpl(tt, b['log10_F_break'], b['alpha1'], b['alpha2'], b['t_break'])),
                      ('prof', bpl(tt, q['log10_F_break'], q['alpha1'], q['alpha2'], q['t_break']))):
        ck.close(f'curve {key}: t grid', H[key].get_xdata(), tt)
        ck.close(f'curve {key}: model values from evolution.json parameters', H[key].get_ydata(), want, rtol=1e-11)
    # residuals: chi^2 BPL averaged analytically over the good-time pieces (engine: trapezoid on 257 points)
    gti = [(g0 - shift, g1 - shift) for g0, g1 in S.read_json(RUN / 'prepare/prepare_summary.json')['gtis_relative_s']]

    def int_pl(A, x, t, lo, hi):            # integral of A (t / t)^-x
        return A * t ** x * (np.log(hi / lo) if abs(x - 1) < 1e-12 else (hi ** (1 - x) - lo ** (1 - x)) / (1 - x))

    def avg_bpl(lo_w, hi_w):
        pcs = [(max(g0, lo_w), min(g1, hi_w)) for g0, g1 in gti if min(g1, hi_w) > max(g0, lo_w)] or [(lo_w, hi_w)]
        A, tb = 10 ** b['log10_F_break'], b['t_break']
        num = 0.0
        for lo, hi in pcs:
            if hi <= tb:
                num += int_pl(A, b['alpha1'], tb, lo, hi)
            elif lo >= tb:
                num += int_pl(A, b['alpha2'], tb, lo, hi)
            else:
                num += int_pl(A, b['alpha1'], tb, lo, tb) + int_pl(A, b['alpha2'], tb, tb, hi)
        return num / sum(hi - lo for lo, hi in pcs)
    model = np.array([avg_bpl(x, y) for x, y in zip(a0, a1)])
    r = S.errorbar_arrays(H['resid'])
    F = np.array([w['photon_flux'] for w in fitw])
    E = np.array([w['photon_flux_err'] for w in fitw])
    ck.count('residual points', len(r['y']), evj['n_points'])
    m_plot = F - r['y'] * E                   # the window-averaged model behind each plotted residual
    dev = float(np.max(np.abs(m_plot / model - 1)))
    ck.true(f'model behind the residuals = analytic good-time average of the chi^2 BPL to {dev:.1e} '
            f'(engine: trapezoid on 257 points; limit 1e-4)', dev < 1e-4)
    chi2 = float(np.sum(((np.log10(m_plot) - np.log10(F)) / (E / F / np.log(10))) ** 2))
    ck.close(f'chi^2 in log flux rebuilt from the plotted residuals ({chi2:.4f}) = evolution.json BPL chi2',
             [chi2], [b['chi2']], rtol=1e-8)
    # T0 scans
    for kind, scan in (('chi2', evj['t0_scan']), ('prof', evj['profile_fit']['t0_scan'])):
        for key in ('alpha_PL', 'alpha1', 'alpha2'):
            ln = H[f'scan_{kind}_{key}']
            ck.close(f'T0 scan {kind} {key}: shifts', ln.get_xdata(), [s['t0_shift_s'] for s in scan])
            ck.close(f'T0 scan {kind} {key}: values', ln.get_ydata(), [s[key] for s in scan])
    fp = H['first_photon']
    ck.close('first LAT photon line (evolution.json first_LAT_photon_P_gt_0p9_s)', [fp.get_xdata()[0]],
             [evj['first_LAT_photon_P_gt_0p9_s']])
    ph = S.read_json(RUN / 'report/photons_summary.json')['first_above_100MeV']
    ck.close('first LAT photon = photons_summary first_above_100MeV t - shift', [fp.get_xdata()[0]], [ph['t'] - shift],
             rtol=1e-12)
    yl = o['axs'].get_ylim()
    allv = [s[k] for s in evj['t0_scan'] + evj['profile_fit']['t0_scan'] for k in ('alpha_PL', 'alpha1', 'alpha2')]
    ck.true('every T0-scan value inside the y range', min(allv) > yl[0] and max(allv) < yl[1])
    yl = o['ax'].get_ylim()
    ck.true('every flux bar inside the y range', bool(np.all(f['ylo'] > yl[0]) and np.all(f['yhi'] < yl[1])))
    yl = o['axr'].get_ylim()
    ck.true('every residual inside the y range', bool(np.all(np.abs(r['y']) < yl[1])))
    S.layout_check(ck, o['ax'].figure)
    return ck


if __name__ == '__main__':
    out = main()
    check(out).report()

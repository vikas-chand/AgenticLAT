#!/usr/bin/env python3
"""Paper Fig. 3 (v12): light curve and decay of GRB 260226A from the automatic run, one figure* that merges the v10/v11
Figs. 3 (fig_260226A_auto_lightcurve.py) and 4 (fig_260226A_auto_decay.py).

Layout. Left column, one shared time axis (time since the GBM trigger, log), top to bottom:
  (a) photon flux of the 24 bins: the 22 windows that the decay fit uses (filled) and the two windows before the peak
      (open grey); the profile-likelihood broken power law, the main result (thick solid); the chi^2 comparator fits,
      broken power law (thin dashed) and power law (thin dash-dotted); the nine bins that the soft-spectrum screen
      flagged as a light grey band;
  (b) photon index of the same 24 bins, with the same band;
  (c) residuals of the chi^2 broken power law, (F - <model>)/sigma, the model averaged over the good time of each window.
Right column: (d) alpha_PL, alpha1 and alpha2 against the shift of T0, profile fits (filled, solid) and chi^2 comparator
(open, dashed); dotted line at the GBM trigger, dash-dotted line at the first LAT photon with P > 0.9.

One time axis. The window and photon times of the run count from T0_MET = MET 793795080.000 (summary.json T0_MET, the
rounded trigger time of the event file; = evolution.json T0_windows_MET); the decay counts from T0_decay_MET =
MET 793795080.95811 (evolution.json, the GBM trigger). Every window time and the band edges are plotted as
t - shift, shift = T0_decay_MET - T0_MET = 0.958 s; the decay curves, residuals and T0 scan are in the decay frame
already. The paper text quotes window times from T0_MET (e.g. the band at 23.6-65.5 s), so the figure shows them
0.958 s earlier; the caption states the shift.

What is plotted reproduces the engine's Fig A (src/agenticlat/report.py) for (a)-(b) and Fig C
(src/agenticlat/evolution.py run()) for (a), (c) and (d), with the styling of the two v10 scripts it replaces
(PlotHelper plot_style.py via latent_figstyle.py; NPP-proposal palette and sizes): see their docstrings.

Reads runs/v10/GRB260226A_auto/: summary.json, report/lightcurve.ecsv, report/evolution.json,
report/soft_component.json, report/photons_summary.json, prepare/prepare_summary.json.
Writes paper/figures/v13/fig_260226A_lightcurve_decay.pdf/.png, then checks the plotted values against the run
products (read again with the csv module and json, not astropy) and exits 1 on a failure.
Run: /Users/salim/anaconda3/bin/python3 paper/scripts/fig_260226A_lightcurve_decay.py
v13 (6 Dec 2026): input moved from runs/v8 to the final run runs/v10/GRB260226A_auto (engine 082c1ae), output to figures/v13.
"""
import sys

import numpy as np
from matplotlib.lines import Line2D
from matplotlib.ticker import FixedLocator

import latent_figstyle as S
from lightcurve_panels import plain_log_ticks, sci_log_ticks

sys.path.insert(0, str(S.ROOT / 'src'))
from agenticlat.evolution import _avg, _bpl, _pl, good_pieces  # noqa: E402  (engine model functions, read-only use)

plt = S.plt
RUN = S.ROOT / 'runs/v10/GRB260226A_auto'
STEM = 'fig_260226A_lightcurve_decay'
OUTDIR = '../figures/v13'
WIDTH = S.TEXT_W                              # \includegraphics[width=\textwidth] in a figure*
HEIGHT = 3.75
XLIM = (12.0, 1500.0)
XTICKS = [20, 50, 100, 200, 500, 1000]


def main():
    from astropy.table import Table
    S.setup()
    summ = S.read_json(RUN / 'summary.json')
    evj = S.read_json(RUN / 'report/evolution.json')
    soft = S.read_json(RUN / 'report/soft_component.json')
    lc = Table.read(RUN / 'report/lightcurve.ecsv')
    assert evj['flux_kind'] == 'photon' and evj['profile_fit']['status'] == 'ok'
    assert not (RUN / 'report/comparison.ecsv').exists(), 'this run has a reference table; the figure would omit it'
    assert soft['flagged'] is True
    shift = float(evj['T0_decay_MET']) - float(summ['T0_MET'])
    gti_w = S.read_json(RUN / 'prepare/prepare_summary.json')['gtis_relative_s']
    gti = [(float(a) - shift, float(b) - shift) for a, b in gti_w]
    ok = (np.asarray(lc['status']) == 'ok') & ~np.asarray(lc['upper_limit'], bool)
    assert np.all(ok), 'every bin of this run is a detection (no upper limits to draw)'
    det = lc[ok & np.isfinite(np.asarray(lc['photon_flux'], float)) & (np.asarray(lc['photon_flux_err'], float) > 0)]
    assert np.all(np.asarray(det['index_free'], bool)) and not np.any(np.asarray(det['index_at_bound'], bool))
    names = list(det['name'])
    ipk = names.index(evj['fitted_windows'][0])
    fit, pre = det[ipk:], det[:ipk]
    assert list(fit['name']) == evj['fitted_windows']
    win = [(float(a) - shift, float(b) - shift) for a, b in zip(fit['t0'], fit['t1'])]
    t0s, t1s = np.array([a for a, _ in win]), np.array([b for _, b in win])
    mid = np.sqrt(t0s * t1s)
    F, E = np.asarray(fit['photon_flux'], float), np.asarray(fit['photon_flux_err'], float)
    pw = [(float(a) - shift, float(b) - shift) for a, b in zip(pre['t0'], pre['t1'])]
    assert all(a > 0 for a, _ in pw)
    p0s, p1s = np.array([a for a, _ in pw]), np.array([b for _, b in pw])
    pmid = np.sqrt(p0s * p1s)

    fig = plt.figure(figsize=(S.canvas(WIDTH), HEIGHT), layout='constrained')
    fig.get_layout_engine().set(w_pad=S.W_PAD, h_pad=S.W_PAD, hspace=0.0, wspace=0.035)
    gs = fig.add_gridspec(3, 2, width_ratios=[1.5, 1], height_ratios=[2.0, 1.2, 0.95])
    ax = fig.add_subplot(gs[0, 0])
    axi = fig.add_subplot(gs[1, 0], sharex=ax)
    axr = fig.add_subplot(gs[2, 0], sharex=ax)
    axs = fig.add_subplot(gs[:, 1])
    ms, mew, elw = S.pt(7), S.pt(1.1), S.pt(1.3)
    H = {}

    # soft-spectrum screen: the flagged bins as a light grey band in (a) and (b), in the decay frame
    sr = soft['longest_soft_run']
    band = (float(sr['t_start']) - shift, float(sr['t_stop']) - shift)
    H['band_a'] = ax.axvspan(*band, color=S.SHADE, lw=0, zorder=0)
    H['band_b'] = axi.axvspan(*band, color=S.SHADE, lw=0, zorder=0)
    axi.text(np.sqrt(band[0] * band[1]), 0.13, 'flagged by the\nsoft screen', fontsize=S.pt(11), style='italic',
             color='0.35', ha='center', va='center', transform=axi.get_xaxis_transform())

    # (a) photon flux
    kw_fit = dict(fmt='o', ms=ms, mfc=S.tint(S.C_LATENT), mec=S.C_LATENT, mew=mew, ecolor=S.C_LATENT, elinewidth=elw,
                  capsize=0, zorder=5)
    kw_pre = dict(fmt='o', ms=ms, mfc='white', mec=S.C_LIGHT, mew=mew, ecolor=S.C_LIGHT, elinewidth=elw, capsize=0,
                  zorder=4)
    H['pre'] = ax.errorbar(pmid, np.asarray(pre['photon_flux'], float), yerr=np.asarray(pre['photon_flux_err'], float),
                           xerr=[pmid - p0s, p1s - pmid], label='before the peak, not fitted', **kw_pre)
    H['fit'] = ax.errorbar(mid, F, yerr=E, xerr=[mid - t0s, t1s - mid], label='LATENT, fitted windows', **kw_fit)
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
    assert not pp['upper_limit_windows'], 'no upper-limit window enters the profile fit of this run'

    # (b) photon index, same windows and markers
    H['idx_pre'] = axi.errorbar(pmid, np.asarray(pre['index'], float), yerr=np.asarray(pre['index_err'], float),
                                xerr=[pmid - p0s, p1s - pmid], **kw_pre)
    H['idx_fit'] = axi.errorbar(mid, np.asarray(fit['index'], float), yerr=np.asarray(fit['index_err'], float),
                                xerr=[mid - t0s, t1s - mid], **kw_fit)

    # (c) residuals of the chi^2 BPL, the model averaged over the good time in each window (engine _avg, good_pieces)
    model = np.array([_avg(f_b, a, c, pc) for (a, c), pc in zip(win, good_pieces(win, gti))])
    H['resid'] = axr.errorbar(mid, (F - model) / E, xerr=[mid - t0s, t1s - mid], **kw_fit)
    axr.axhline(0, color=S.C_GREY, ls=(0, (4, 2)), lw=S.pt(1.4), zorder=3)
    axr.text(0.075, 0.90, r'residuals of the $\chi^2$ BPL', transform=axr.transAxes, ha='left', va='top',
             fontsize=S.pt(11), style='italic', color='0.35')

    for a in (ax, axi, axr):
        a.set_xscale('log')
    ax.set_xlim(*XLIM)
    plain_log_ticks(axr.xaxis, XTICKS)
    for a in (ax, axi):
        a.tick_params(labelbottom=False)
    ax.set_yscale('log')
    ax.set_ylim(7e-6, 4e-2)
    sci_log_ticks(ax.yaxis, [1e-5, 1e-4, 1e-3, 1e-2])
    axi.set_ylim(-7.2, -1.4)
    axi.yaxis.set_major_locator(FixedLocator([-6, -4, -2]))
    axr.set_ylim(-3.6, 3.6)
    axr.yaxis.set_major_locator(FixedLocator([-2, 0, 2]))
    ax.set_ylabel('$F_{\\rm ph}$, 0.1–100 GeV\n(cm$^{-2}$ s$^{-1}$)')
    axi.set_ylabel('Photon index')
    axr.set_ylabel(r'Residual ($\sigma$)')
    axr.set_xlabel('Time since GBM trigger (s)')
    fig.align_ylabels([ax, axi, axr])
    order = ['fit', 'pre', 'prof', 'chi2_bpl', 'chi2_pl']
    ax.legend([H[k] for k in order], [H[k].get_label() for k in order], loc='upper right')

    # (d) decay indices against the T0 shift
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
    lpos = {'alpha_PL': (dp[0] + 0.4, ps[0]['alpha_PL'] + 0.75), 'alpha1': (dp[0] + 3.8, ps[0]['alpha1'] + 0.05),
            'alpha2': (dp[0] + 0.4, ps[0]['alpha2'] - 0.55)}
    for key, lab, mk, col in series:
        axs.text(*lpos[key], lab, color=col, fontsize=S.pt(13), ha='left', va='center')
    axs.axvline(0, color=S.C_GREY, lw=S.pt(1.2), ls=':', zorder=2)
    fp = evj['first_LAT_photon_P_gt_0p9_s']
    assert fp is not None and d.min() < fp < d.max()
    H['first_photon'] = axs.axvline(fp, color=S.C_GREY, lw=S.pt(1.2), ls='-.', zorder=2)
    axs.text(fp - 0.6, 0.74, 'first LAT photon', rotation=90, va='top', ha='right', fontsize=S.pt(11),
             style='italic', color='0.35', transform=axs.get_xaxis_transform())
    axs.text(0.6, 0.30, 'GBM trigger', rotation=90, va='bottom', ha='left', fontsize=S.pt(11), style='italic',
             color='0.35', transform=axs.get_xaxis_transform())
    axs.set_xlim(d.min() - 1.8, d.max() + 1.8)
    axs.set_ylim(0.6, 11.2)
    axs.set_xlabel(r'Shift of $T_0$ (s)')
    axs.set_ylabel('Decay index')
    prox = [Line2D([], [], color='0.25', ls='-', lw=S.pt(2.2), marker='s', ms=S.pt(7.5), mfc=S.tint('0.25', 0.55),
                   mec='0.25', mew=S.pt(1.1)),
            Line2D([], [], color='0.25', ls=(0, (4, 2)), lw=S.pt(1.3), marker='s', ms=S.pt(6.5), mfc='white',
                   mec='0.25', mew=S.pt(1.1))]
    axs.legend(prox, ['profile likelihood', r'$\chi^2$ comparator'], loc='upper right', bbox_to_anchor=(0.80, 1.0))

    # panel letters
    for a, lab, x, y in ((ax, '(a)', 0.018, 0.94), (axi, '(b)', 0.018, 0.90), (axr, '(c)', 0.018, 0.90),
                         (axs, '(d)', 0.035, 0.975)):
        a.text(x, y, lab, transform=a.transAxes, ha='left', va='top', fontsize=S.pt(13))
    fig.set_dpi(plt.rcParams['savefig.dpi'])
    S.save(fig, STEM, outdir=OUTDIR)
    return dict(H=H, ax=ax, axi=axi, axr=axr, axs=axs, fig=fig, tt=tt, shift=shift, band=band)


def check(o):
    """Plotted values against the run products: lightcurve.ecsv (csv reader, 24 windows), summary.json,
    evolution.json, soft_component.json, photons_summary.json and prepare_summary.json (json)."""
    ck = S.Check(STEM)
    H = o['H']
    summ = S.read_json(RUN / 'summary.json')
    evj = S.read_json(RUN / 'report/evolution.json')
    soft = S.read_json(RUN / 'report/soft_component.json')
    rows = S.read_ecsv_plain(RUN / 'report/lightcurve.ecsv')
    T0w = S.ecsv_meta(RUN / 'report/lightcurve.ecsv', 'T0_MET')

    # the two time origins and the shift between them
    ck.true(f"window origin: lightcurve.ecsv T0_MET {T0w} = summary.json T0_MET {summ['T0_MET']} = evolution.json "
            f"T0_windows_MET {evj['T0_windows_MET']}",
            abs(T0w - summ['T0_MET']) < 1e-6 and abs(T0w - evj['T0_windows_MET']) < 1e-6)
    ck.true(f"decay origin: evolution.json T0_decay_MET {evj['T0_decay_MET']} is the GBM trigger "
            f"({evj['T0_decay_source'][:40]}...)", evj['T0_decay_source'].startswith('GBM trigger'))
    shift = evj['T0_decay_MET'] - summ['T0_MET']
    ck.close(f'time-axis shift = T0_decay_MET - T0_MET = {shift:.6f} s', [o['shift']], [shift])
    ck.true(f'shift rounds to the 0.958 s of the caption ({shift:.4f} s)', round(shift, 3) == 0.958)

    # 24 windows: flux points
    ck.count('light-curve windows in lightcurve.ecsv vs summary.json n_windows', len(rows), summ['headline']['n_windows'])
    det = [r for r in rows if r['status'] == 'ok' and not r['upper_limit']]
    ck.count('detections in lightcurve.ecsv vs summary.json n_detected', len(det), summ['headline']['n_detected'])
    by = {r['name']: r for r in rows}
    fitw = [by[n] for n in evj['fitted_windows']]
    prew = det[:[r['name'] for r in det].index(evj['fitted_windows'][0])]
    ck.true('fitted windows start at the peak-flux detection',
            evj['fitted_windows'][0] == max(det, key=lambda r: r['photon_flux'])['name'])
    f, p = S.errorbar_arrays(H['fit']), S.errorbar_arrays(H['pre'])
    ck.count('fitted windows plotted vs evolution.json n_points', len(f['x']), evj['n_points'])
    ck.count('pre-peak windows plotted', len(p['x']), len(prew))
    ck.count('flux points in all (fitted + pre-peak) vs lightcurve.ecsv windows', len(f['x']) + len(p['x']), len(rows))
    for tag, arr, ws in (('fitted', f, fitw), ('pre-peak', p, prew)):
        a0 = np.array([r['t0'] - shift for r in ws])
        a1 = np.array([r['t1'] - shift for r in ws])
        ck.close(f'{tag} x = sqrt(t0 t1), GBM-trigger frame', arr['x'], np.sqrt(a0 * a1))
        ck.close(f'{tag} x-bar ends = window edges - shift', np.r_[arr['xlo'], arr['xhi']], np.r_[a0, a1])
        ck.close(f'{tag} photon_flux', arr['y'], [r['photon_flux'] for r in ws])
        ck.close(f'{tag} photon_flux_err (both bar halves)', np.r_[arr['yhi'] - arr['y'], arr['y'] - arr['ylo']],
                 [r['photon_flux_err'] for r in ws] * 2, rtol=1e-9)
    # 24 windows: index points
    fi, pi = S.errorbar_arrays(H['idx_fit']), S.errorbar_arrays(H['idx_pre'])
    ck.count('index points in all vs lightcurve.ecsv windows', len(fi['x']) + len(pi['x']), len(rows))
    ck.true('every index free and away from a limit (lightcurve.ecsv index_free, index_at_bound)',
            all(r['index_free'] and not r['index_at_bound'] for r in rows))
    for tag, arr, ws in (('fitted', fi, fitw), ('pre-peak', pi, prew)):
        ck.close(f'{tag} index x', arr['x'], [np.sqrt((r['t0'] - shift) * (r['t1'] - shift)) for r in ws])
        ck.close(f'{tag} index', arr['y'], [r['index'] for r in ws])
        ck.close(f'{tag} index_err (both bar halves)', np.r_[arr['yhi'] - arr['y'], arr['y'] - arr['ylo']],
                 [r['index_err'] for r in ws] * 2, rtol=1e-9)

    # curves: independent formulas with the evolution.json parameters, not the engine functions
    a0 = np.array([r['t0'] - shift for r in fitw])
    a1 = np.array([r['t1'] - shift for r in fitw])
    tt = np.geomspace(a0[0], a1[-1], 400)
    pl, b, q = evj['PL'], evj['BPL'], evj['profile_fit']['BPL']

    def bpl(t, lf, x1, x2, tb):
        return 10 ** lf * np.where(t < tb, (t / tb) ** (-x1), (t / tb) ** (-x2))
    for key, want in (('chi2_pl', 10 ** pl['log10_F_ref'] * (tt / evj['t_ref']) ** (-pl['alpha'])),
                      ('chi2_bpl', bpl(tt, b['log10_F_break'], b['alpha1'], b['alpha2'], b['t_break'])),
                      ('prof', bpl(tt, q['log10_F_break'], q['alpha1'], q['alpha2'], q['t_break']))):
        ck.close(f'curve {key}: t grid (first fitted t0 to last fitted t1)', H[key].get_xdata(), tt)
        ck.close(f'curve {key}: model values from evolution.json parameters', H[key].get_ydata(), want, rtol=1e-11)
    ck.true(f"profile BPL plotted is the main result (alpha1 {q['alpha1']:.2f}, t_b {q['t_break']:.1f} s, "
            f"alpha2 {q['alpha2']:.3f}) and is the thickest curve",
            H['prof'].get_linewidth() > max(H['chi2_bpl'].get_linewidth(), H['chi2_pl'].get_linewidth()))

    # residuals: chi^2 BPL averaged analytically over the good-time pieces (engine: trapezoid on 257 points)
    gti = [(g0 - shift, g1 - shift) for g0, g1 in S.read_json(RUN / 'prepare/prepare_summary.json')['gtis_relative_s']]

    def int_pl(A, x, t, lo, hi):            # integral of A (t / t_b)^-x dt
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
    Fv = np.array([w['photon_flux'] for w in fitw])
    Ev = np.array([w['photon_flux_err'] for w in fitw])
    ck.count('residual points', len(r['y']), evj['n_points'])
    ck.close('residual x = fitted x', r['x'], np.sqrt(a0 * a1))
    m_plot = Fv - r['y'] * Ev                 # the window-averaged model behind each plotted residual
    dev = float(np.max(np.abs(m_plot / model - 1)))
    ck.true(f'model behind the residuals = analytic good-time average of the chi^2 BPL to {dev:.1e} '
            f'(engine: trapezoid on 257 points; limit 1e-4)', dev < 1e-4)
    chi2 = float(np.sum(((np.log10(m_plot) - np.log10(Fv)) / (Ev / Fv / np.log(10))) ** 2))
    ck.close(f'chi^2 in log flux rebuilt from the plotted residuals ({chi2:.4f}) = evolution.json BPL chi2',
             [chi2], [b['chi2']], rtol=1e-8)

    # soft-screen band: edges against the flags
    sr = soft['longest_soft_run']
    ck.true('soft_component.json flagged', soft['flagged'] is True)
    ck.count('flagged bins (soft_component.json n_bins vs its window list)', len(sr['windows']), sr['n_bins'])
    ck.true(f"flagged windows {sr['windows'][0]}-{sr['windows'][-1]} are consecutive bins of lightcurve.ecsv",
            [r['name'] for r in rows][[r['name'] for r in rows].index(sr['windows'][0]):][:len(sr['windows'])]
            == sr['windows'])
    for key in ('band_a', 'band_b'):
        rect = H[key]                         # matplotlib 3.10: axvspan returns a Rectangle, x in data coordinates
        edges = [rect.get_x(), rect.get_x() + rect.get_width()]
        ck.close(f'band {key[-1]} edges = soft_component.json t_start, t_stop - shift', edges,
                 [sr['t_start'] - shift, sr['t_stop'] - shift])
        ck.close(f'band {key[-1]} edges = t0 of the first and t1 of the last flagged bin (lightcurve.ecsv) - shift',
                 edges, [by[sr['windows'][0]]['t0'] - shift, by[sr['windows'][-1]]['t1'] - shift])
    ck.true(f"band in the window frame {sr['t_start']:.2f}-{sr['t_stop']:.2f} s (the text's 23.6-65.5 s); "
            f"plotted at {o['band'][0]:.2f}-{o['band'][1]:.2f} s since the GBM trigger",
            f"{sr['t_start']:.1f}" == '23.6' and f"{sr['t_stop']:.1f}" == '65.5')

    # T0 scans and the reference lines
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

    # ranges
    ax, axi, axr, axs = o['ax'], o['axi'], o['axr'], o['axs']
    xl = ax.get_xlim()
    ck.true(f'every window inside the x range {xl[0]:g}-{xl[1]:g} s',
            all(xl[0] <= r['t0'] - shift and r['t1'] - shift <= xl[1] for r in rows))
    yl = ax.get_ylim()
    ck.true('every flux bar inside the y range',
            bool(np.all(np.r_[f['ylo'], p['ylo']] > yl[0]) and np.all(np.r_[f['yhi'], p['yhi']] < yl[1])))
    yl = axi.get_ylim()
    ck.true('every index bar inside the y range',
            bool(np.all(np.r_[fi['ylo'], pi['ylo']] > yl[0]) and np.all(np.r_[fi['yhi'], pi['yhi']] < yl[1])))
    yl = axr.get_ylim()
    ck.true('every residual inside the y range', bool(np.all(np.abs(r['y']) < yl[1])))
    yl = axs.get_ylim()
    allv = [s[k] for s in evj['t0_scan'] + evj['profile_fit']['t0_scan'] for k in ('alpha_PL', 'alpha1', 'alpha2')]
    ck.true('every T0-scan value inside the y range', min(allv) > yl[0] and max(allv) < yl[1])
    S.layout_check(ck, o['fig'])
    return ck


if __name__ == '__main__':
    out = main()
    check(out).report()

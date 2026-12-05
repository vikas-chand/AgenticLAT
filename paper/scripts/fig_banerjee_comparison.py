#!/usr/bin/env python3
"""Paper Fig. 6 (v10): GRB 260226A in the 14 bins of Banerjee et al. (2026, Table S1): LATENT against the paper.

Reads runs/v10/Banerjee_bins/report/comparison.ecsv (made by the engine from the run's fits and
examples/Banerjee2026_GRB260226A/reference.ecsv; times in s from T0_MET 793795080.958, the GBM trigger, which is also
Banerjee et al.'s T0) and summary.json (T0, comparison block, index_fixed, index_at_bound).

What is plotted reproduces the engine's comparison figure, src/agenticlat/report.py run() (lines 307-335 at the paper
commit):
  * left: TS_agent against TS_ref on log axes, both limits [max(1, 0.5 min), 2 max] of all TS values, dashed 1:1 line;
  * middle: flux_ratio = flux_agent / flux_ref (0.1-1 GeV energy flux) at x = geometric bin mid (report._xpos), with
    bars flux_ratio * hypot(flux_agent_err / flux_agent, flux_ref_err / flux_ref); dashed line at 1;
  * right: index_diff_sigma at the same x, grey band +-1, dashed line at 0; bins whose index is fixed have no value.
Changed: the bin whose LATENT index sits at the fit limit (index_at_bound, S1_09) is an open marker, because the text
leaves it out of the index statistic; PlotHelper style at print size; no title.
Writes paper/figures/v13/fig_banerjee_comparison.pdf/.png, then checks the plotted values.
Run: /Users/salim/anaconda3/bin/python3 paper/scripts/fig_banerjee_comparison.py
v13 (6 Dec 2026): input moved from runs/v8 to the final run runs/v10/Banerjee_bins (engine 082c1ae), output to figures/v13.
"""
import math

import numpy as np

import latent_figstyle as S
from lightcurve_panels import plain_log_ticks

plt = S.plt
S.OUTDIR = '../figures/v13'                      # v13 (final runs): savefig() reads the module value at call time
RUN = S.ROOT / 'runs/v10/Banerjee_bins'
STEM = 'fig_banerjee_comparison'
WIDTH = 0.9 * S.TEXT_W                        # \includegraphics[width=0.9\textwidth]


def main():
    from astropy.table import Table
    S.setup()
    c = Table.read(RUN / 'report/comparison.ecsv')
    fig, axs = plt.subplots(1, 3, figsize=(S.canvas(WIDTH), 2.05), layout='constrained',
                            gridspec_kw=dict(width_ratios=[1.30, 1.2, 1.2]))
    fig.get_layout_engine().set(w_pad=S.W_PAD, h_pad=S.W_PAD, wspace=0.04)
    ms, mew, elw = S.pt(7), S.pt(1.1), S.pt(1.3)
    pt_kw = dict(ms=ms, mfc=S.tint(S.C_LATENT), mec=S.C_LATENT, mew=mew, ls='none')
    H = {}
    ts_a, ts_r = np.asarray(c['TS_agent'], float), np.asarray(c['TS_ref'], float)
    lim = [max(1, 0.5 * np.nanmin(np.r_[ts_a, ts_r])), 2 * np.nanmax(np.r_[ts_a, ts_r])]
    H['one'], = axs[0].plot(lim, lim, color=S.C_GREY, ls=(0, (4, 2)), lw=S.pt(1.4), zorder=2)
    H['ts'], = axs[0].plot(ts_r, ts_a, marker='o', zorder=5, **pt_kw)
    axs[0].set_xscale('log')
    axs[0].set_yscale('log')
    axs[0].set_xlim(lim)
    axs[0].set_ylim(lim)
    axs[0].set_box_aspect(1)
    axs[0].set_xlabel('TS (Banerjee et al.)')
    axs[0].set_ylabel('TS (LATENT)')
    xs = np.array([S.xpos(float(a), float(b))[0] for a, b in zip(c['t0'], c['t1'])])
    y = np.asarray(c['flux_ratio'], float)
    fa, fae = np.asarray(c['flux_agent'], float), np.asarray(c['flux_agent_err'], float)
    fr, fre = np.asarray(c['flux_ref'], float), np.asarray(c['flux_ref_err'], float)
    rel = np.array([math.hypot(e1 / f1, e2 / f2) if f1 > 0 and f2 > 0 else np.nan
                    for f1, e1, f2, e2 in zip(fa, fae, fr, fre)])
    axs[1].axhline(1.0, color=S.C_GREY, ls=(0, (4, 2)), lw=S.pt(1.4), zorder=2)
    H['ratio'] = axs[1].errorbar(xs, y, yerr=y * rel, fmt='o', ecolor=S.C_LATENT, elinewidth=elw, capsize=0, zorder=5,
                                 **{k: v for k, v in pt_kw.items() if k != 'ls'})
    axs[1].set_ylim(-0.35, 2.6)
    axs[1].set_ylabel(r'$F_E^{\,\rm LATENT}\,/\,F_E^{\,\rm Banerjee}$')
    d = np.asarray(c['index_diff_sigma'], float)
    bound = np.asarray(c['index_at_bound'], bool)
    axs[2].axhspan(-1, 1, color=S.SHADE, lw=0, zorder=0)
    axs[2].axhline(0.0, color=S.C_GREY, ls=(0, (4, 2)), lw=S.pt(1.4), zorder=2)
    fin = np.isfinite(d)                      # a fixed index has no difference (the engine plots a NaN, i.e. nothing)
    H['idx'], = axs[2].plot(xs[~bound & fin], d[~bound & fin], marker='o', zorder=5, **pt_kw)
    H['idx_bound'], = axs[2].plot(xs[bound], d[bound], marker='o', ms=ms, mfc='white', mec=S.C_LATENT, mew=mew,
                                  ls='none', zorder=5)
    axs[2].set_ylim(-1.25, 1.25)
    axs[2].set_ylabel(r'Index difference, $\Delta\Gamma/\sigma$')
    axs[2].legend([H['idx_bound']], ['LATENT index at its fit limit'], loc='lower right')
    for ax in axs[1:]:
        ax.set_xscale('log')
        ax.set_xlim(12, 600)
        plain_log_ticks(ax.xaxis, [20, 50, 100, 200, 500])
        ax.set_xlabel('Time since GBM trigger (s)')
    S.savefig(fig, STEM)
    return H, axs, xs


def check(H, axs, xs_plot):
    ck = S.Check(STEM)
    rows = S.read_ecsv_plain(RUN / 'report/comparison.ecsv')
    summ = S.read_json(RUN / 'summary.json')
    ck.count('bins plotted (TS panel) vs summary.json comparison n_matched', len(H['ts'].get_xdata()),
             summ['comparison']['n_matched'])
    ck.true(f"T0_MET {summ['T0_MET']} is the GBM trigger time (summary.json timing.T0_source)",
            summ['headline']['timing']['T0_source'].startswith('GBM trigger') and abs(summ['T0_MET'] - 793795080.958) < 1e-6)
    ck.close('TS_ref (x, left)', H['ts'].get_xdata(), [r['TS_ref'] for r in rows])
    ck.close('TS_agent (y, left)', H['ts'].get_ydata(), [r['TS_agent'] for r in rows])
    allts = [r['TS_ref'] for r in rows] + [r['TS_agent'] for r in rows]
    ck.close('axis limits [max(1, 0.5 min), 2 max]', list(axs[0].get_xlim()) + list(axs[0].get_ylim()),
             [max(1, 0.5 * min(allts)), 2 * max(allts)] * 2)
    xm = [math.sqrt(r['t0'] * r['t1']) for r in rows]
    e = S.errorbar_arrays(H['ratio'])
    ck.count('flux-ratio points', len(e['x']), len(rows))
    ck.close('x = sqrt(t0 t1)', e['x'], xm)
    ck.close('flux_ratio', e['y'], [r['flux_ratio'] for r in rows])
    ck.close('flux_ratio = flux_agent / flux_ref', e['y'], [r['flux_agent'] / r['flux_ref'] for r in rows], rtol=1e-12)
    want_err = [r['flux_ratio'] * math.hypot(r['flux_agent_err'] / r['flux_agent'], r['flux_ref_err'] / r['flux_ref'])
                for r in rows]
    ck.close('flux-ratio bar half-length', e['yhi'] - e['y'], want_err, rtol=1e-9)
    ck.close(f"median of the plotted flux ratios = summary.json median_flux_ratio "
             f"({summ['comparison']['median_flux_ratio']:.4f})", [np.median(e['y'])],
             [summ['comparison']['median_flux_ratio']])
    free = [r for r in rows if np.isfinite(r['index_diff_sigma'])]
    ib = [r for r in free if r['index_at_bound']]
    ii = [r for r in free if not r['index_at_bound']]
    ck.count('index points, away from a limit (filled) vs summary.json n_index', len(H['idx'].get_xdata()),
             summ['comparison']['n_index'])
    ck.count('index points at the fit limit (open)', len(H['idx_bound'].get_xdata()), len(summ['headline']['index_at_bound']))
    ck.true(f"open marker is {summ['headline']['index_at_bound']}", [r['name'] for r in ib] == summ['headline']['index_at_bound'])
    ck.true(f"bins without an index value = index_fixed {summ['headline']['index_fixed']}",
            [r['name'] for r in rows if not np.isfinite(r['index_diff_sigma'])] == summ['headline']['index_fixed'])
    ck.close('index_diff_sigma (filled)', H['idx'].get_ydata(), [r['index_diff_sigma'] for r in ii])
    ck.close('index_diff_sigma (open)', H['idx_bound'].get_ydata(), [r['index_diff_sigma'] for r in ib])
    ck.close('index x (filled)', H['idx'].get_xdata(), [math.sqrt(r['t0'] * r['t1']) for r in ii])
    ck.close(f"max |index_diff_sigma| of the filled points = summary.json max_abs_index_diff_sigma "
             f"({summ['comparison']['max_abs_index_diff_sigma']:.4f})", [np.max(np.abs(H['idx'].get_ydata()))],
             [summ['comparison']['max_abs_index_diff_sigma']])
    yl = axs[1].get_ylim()
    ck.true('every flux-ratio bar inside the y range', bool(np.all(e['ylo'] > yl[0]) and np.all(e['yhi'] < yl[1])))
    yl = axs[2].get_ylim()
    ck.true('every index point inside the y range', all(yl[0] < r['index_diff_sigma'] < yl[1] for r in free))
    xl = axs[1].get_xlim()
    ck.true('every bin inside the time range', all(xl[0] < r['t0'] and r['t1'] < xl[1] for r in rows))
    S.layout_check(ck, axs[0].figure)
    r_ = axs[0].figure.canvas.get_renderer()
    hts = [a.get_window_extent(r_).height for a in axs]
    ck.true(f'the three axes have the same height (px: {", ".join(f"{h:.0f}" for h in hts)}; within 3%)',
            max(hts) / min(hts) < 1.03)
    return ck


if __name__ == '__main__':
    H, axs, xs = main()
    check(H, axs, xs).report()

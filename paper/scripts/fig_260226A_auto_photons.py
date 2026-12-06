#!/usr/bin/env python3
"""Supplement Fig. S1 (v10): photon energy against time for the automatic GRB 260226A run, coloured by P.

Reads runs/v10/GRB260226A_auto/report/photons.ecsv (t in s from T0_MET 793795080.000, the rounded trigger time of the
event file; energy_MeV; P_GRB from gtsrcprob with each bin's best-fit model) and report/photons_summary.json
(max_energy: the highest-energy photon with P > 0.9).

What is plotted reproduces Fig B of the engine, src/agenticlat/photons.py run() (lines 65-87 at the paper commit):
photons with P < 0.1 in light grey (none in this run, so the legend does not name them); the others coloured by P on viridis from 0 to 1; a star at the highest-energy
photon with P > p_min = 0.9; log axes, energy in GeV; headroom above the photons for the legend.
Changed: PlotHelper style at print size, colour-bar label above the bar (style guide 14l), no title, no numbers in the
legend (they are in the main text, Sect. 6.2).
Writes paper/figures/v13/fig_260226A_auto_photons.pdf/.png, then checks the plotted values.
Run: /Users/salim/anaconda3/bin/python3 paper/scripts/fig_260226A_auto_photons.py
v13 (6 Dec 2026): input moved from runs/v8 to the final run runs/v10/GRB260226A_auto (engine 082c1ae), output to figures/v13.
"""
import numpy as np
from matplotlib.lines import Line2D

import latent_figstyle as S
from lightcurve_panels import plain_log_ticks

plt = S.plt
S.OUTDIR = '../figures/v13'                      # v13 (final runs): savefig() reads the module value at call time
RUN = S.ROOT / 'runs/v10/GRB260226A_auto'
STEM = 'fig_260226A_auto_photons'


def main():
    from astropy.table import Table
    S.setup()
    ph = Table.read(RUN / 'report/photons.ecsv')
    summ = S.read_json(RUN / 'report/photons_summary.json')
    t, e, p = (np.asarray(ph[k], float) for k in ('t', 'energy_MeV', 'P_GRB'))
    lo = p < 0.1
    fig, ax = plt.subplots(figsize=(S.canvas(S.COL_W), 2.55), layout='constrained')
    fig.get_layout_engine().set(w_pad=S.W_PAD, h_pad=S.W_PAD)
    H = {}
    H['lo'] = ax.scatter(t[lo], e[lo] / 1e3, s=S.pt(3.2) ** 2, c='0.72', lw=0, zorder=2)
    H['hi'] = ax.scatter(t[~lo], e[~lo] / 1e3, s=S.pt(4.6) ** 2, c=p[~lo], cmap='viridis', vmin=0, vmax=1,
                         lw=S.pt(0.35), edgecolors='0.15', zorder=3)
    m = summ['max_energy']
    H['star'] = ax.scatter([m['t']], [m['energy_MeV'] / 1e3], s=S.pt(17) ** 2, marker='*', facecolors='none',
                           edgecolors=S.C_REF, lw=S.pt(1.6), zorder=4)
    ax.set_xscale('log')
    ax.set_yscale('log')
    ax.set_xlim(12, 1500)
    ax.set_ylim(0.085, 4.0)
    plain_log_ticks(ax.xaxis, [20, 50, 100, 200, 500, 1000])
    plain_log_ticks(ax.yaxis, [0.1, 0.2, 0.5, 1, 2])
    ax.set_xlabel('Time since the window origin (s)')
    ax.set_ylabel('Photon energy (GeV)')
    cb = fig.colorbar(H['hi'], ax=ax, pad=0.015, aspect=22, fraction=0.06)
    cb.ax.set_title(r'$P$', fontsize=plt.rcParams['axes.labelsize'], pad=S.pt(6))
    cb.set_ticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
    cb.ax.minorticks_off()
    cb.outline.set_linewidth(plt.rcParams['axes.linewidth'])
    hl = [Line2D([], [], ls='none', marker='*', ms=S.pt(17) * 0.75, mfc='none', mec=S.C_REF, mew=S.pt(1.6))]
    lab = [r'highest energy with $P>0.9$']
    if np.any(lo):                            # the grey class is named only when it holds photons (none in this run)
        hl.insert(0, Line2D([], [], ls='none', marker='o', ms=S.pt(3.2) * 1.4, mfc='0.72', mec='none'))
        lab.insert(0, r'$P<0.1$')
    ax.legend(hl, lab, loc='upper right')
    S.savefig(fig, STEM)
    return H, ax


def check(H, ax):
    ck = S.Check(STEM)
    rows = S.read_ecsv_plain(RUN / 'report/photons.ecsv')
    summ = S.read_json(RUN / 'report/photons_summary.json')
    ck.true(f"photons.ecsv T0_MET = summary.json T0_MET ({S.read_json(RUN / 'summary.json')['T0_MET']})",
            S.ecsv_meta(RUN / 'report/photons.ecsv', 'T0_MET') == S.read_json(RUN / 'summary.json')['T0_MET'])
    lo = [r for r in rows if r['P_GRB'] < 0.1]
    hi = [r for r in rows if not r['P_GRB'] < 0.1]
    ck.count('photons in photons.ecsv vs photons_summary n_photons', len(rows), summ['n_photons'])
    olo, ohi = np.asarray(H['lo'].get_offsets(), float), np.asarray(H['hi'].get_offsets(), float)
    ck.count('photons plotted (grey + coloured)', len(olo) + len(ohi), len(rows))
    ck.count('grey photons, P < 0.1', len(olo), len(lo))
    ck.close('grey photons: t', olo[:, 0], [r['t'] for r in lo])
    ck.close('grey photons: energy in GeV', olo[:, 1], [r['energy_MeV'] / 1e3 for r in lo])
    ck.close('coloured photons: t', ohi[:, 0], [r['t'] for r in hi])
    ck.close('coloured photons: energy in GeV', ohi[:, 1], [r['energy_MeV'] / 1e3 for r in hi])
    ck.close('coloured photons: colour value = P_GRB', np.asarray(H['hi'].get_array(), float), [r['P_GRB'] for r in hi])
    ck.true('colour scale 0 to 1', H['hi'].norm.vmin == 0 and H['hi'].norm.vmax == 1)
    ck.count('photons with P > 0.9 vs photons_summary n_P_gt', sum(r['P_GRB'] > 0.9 for r in rows), summ['n_P_gt'])
    top = max((r for r in rows if r['P_GRB'] > 0.9), key=lambda r: r['energy_MeV'])
    st = np.asarray(H['star'].get_offsets(), float)[0]
    ck.close('star = highest-energy photon with P > 0.9 in photons.ecsv (t, GeV)', st, [top['t'], top['energy_MeV'] / 1e3])
    ck.close('star = photons_summary max_energy', st, [summ['max_energy']['t'], summ['max_energy']['energy_MeV'] / 1e3])
    xl, yl = ax.get_xlim(), ax.get_ylim()
    allp = np.r_[olo, ohi]
    ck.true(f'every photon inside the axes (t {allp[:, 0].min():.2f}-{allp[:, 0].max():.1f} s, '
            f'E {allp[:, 1].min():.3f}-{allp[:, 1].max():.2f} GeV)',
            bool(np.all((allp[:, 0] > xl[0]) & (allp[:, 0] < xl[1]) & (allp[:, 1] > yl[0]) & (allp[:, 1] < yl[1]))))
    ck.true('no photon at t <= 0 (a log axis would drop it)', all(r['t'] > 0 for r in rows))
    labels = [t.get_text() for t in ax.get_legend().get_texts()]
    ck.true(f'legend names the grey class only if it holds photons (legend: {labels})',
            (r'$P<0.1$' in labels) == (len(lo) > 0))
    S.layout_check(ck, ax.figure)
    return ck


if __name__ == '__main__':
    H, ax = main()
    check(H, ax).report()

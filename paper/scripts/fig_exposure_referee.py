#!/usr/bin/env python3
"""Paper Fig. 5 (v10): photon flux in the nine Bayesian-block windows of GRB 260226A relative to the reference fit
(direct exposure, 1-s pointing file), against the window duration.

Reads runs/exposure_test/GRB260226A_<variant>/fits/<window>.json for the variants direct_pt_1s (reference),
cube_ft2_30s, direct_ft2_30s and cube_pt_1s (made on 26-27 Nov with examples/GRB260226A/request_exposure_*.json;
`bin/agenticlat verify` on 5 Dec: 6 products bound, 0 drifted, 0 missing in each; run_status not recorded, as for
every run before the run-status record). What is plotted is what the v9 script plotted (git 53a7bc7:
paper/scripts/fig_exposure_referee.py): x = tstop_s - tstart_s, y = photon_flux / photon_flux of the reference in the
same window, windows with status ok only; band below one 30-s spacecraft-file row; dashed line at 1.
Changed: PlotHelper style at print size, open squares under filled circles so that the two 30-s variants stay
distinguishable where they coincide, PAL colours.
Writes paper/figures/v10/fig_exposure_referee.pdf/.png, then checks the plotted values against the fit files and
against review/FermiLATAgent_review_20261129/evidence/exposure_test_GRB260226A.csv (4 decimals).
Run: /Users/salim/anaconda3/bin/python3 paper/scripts/fig_exposure_referee.py
"""
import csv
import glob
import json

import numpy as np

import latent_figstyle as S
from lightcurve_panels import plain_log_ticks

plt = S.plt
STEM = 'fig_exposure_referee'
BASE = S.ROOT / 'runs/exposure_test'
ROW_S = 30.0                                 # one row of the 30-s spacecraft file
# variant: (legend label, marker, face, edge, size at PlotHelper scale, zorder)
V = {'cube_ft2_30s': ('cube, 30-s file', 's', 'white', S.C_REF, 8.5, 4),
     'direct_ft2_30s': ('direct, 30-s file', 'o', S.tint(S.C_LATENT, 0.7), S.C_LATENT, 5.6, 5),
     'cube_pt_1s': ('cube, 1-s file', 'D', 'white', S.C_GREY, 6.0, 3)}


def fits(variant):
    out = {}
    for f in glob.glob(str(BASE / f'GRB260226A_{variant}/fits/*.json')):
        d = json.load(open(f))
        out[d['window']] = d
    return out


def main():
    S.setup()
    ref = fits('direct_pt_1s')
    fig, ax = plt.subplots(figsize=(S.canvas(S.COL_W), 2.35), layout='constrained')
    fig.get_layout_engine().set(w_pad=S.W_PAD, h_pad=S.W_PAD)
    ax.axvspan(0.5, ROW_S, color=S.SHADE, lw=0, zorder=0)
    ax.text(0.92, 1.115, 'shorter than one 30-s row', fontsize=S.pt(11), style='italic', color='0.35', ha='left',
            va='center')
    ax.axhline(1, color=S.C_GREY, ls=(0, (4, 2)), lw=S.pt(1.4), zorder=1)
    H = {}
    for v, (lab, m, fc, ec, ms, z) in V.items():
        pts = []
        for w, d in fits(v).items():
            if d.get('status') != 'ok' or w not in ref:
                continue
            pts.append((d['row']['tstop_s'] - d['row']['tstart_s'], d['photon_flux'] / ref[w]['photon_flux'], w))
        pts.sort()
        H[v], = ax.plot([p[0] for p in pts], [p[1] for p in pts], ls='none', marker=m, ms=S.pt(ms), mfc=fc, mec=ec,
                        mew=S.pt(1.3), zorder=z, label=lab)
        H[v].windows = [p[2] for p in pts]
    ax.set_xscale('log')
    ax.set_xlim(0.8, 700)
    ax.set_ylim(0.65, 1.15)
    plain_log_ticks(ax.xaxis, [1, 10, 100])
    ax.set_xlabel('Window duration (s)')
    ax.set_ylabel('Flux / flux (direct, 1-s file)')
    ax.legend([H[k] for k in V], [V[k][0] for k in V], loc='lower right')
    S.savefig(fig, STEM)
    return H, ax


def check(H, ax):
    ck = S.Check(STEM)
    ref = {}
    for f in sorted((BASE / 'GRB260226A_direct_pt_1s/fits').glob('*.json')):
        d = json.loads(f.read_text())
        ref[d['window']] = d
    ck.count('reference windows (direct, 1-s file) with status ok', sum(d['status'] == 'ok' for d in ref.values()), 9)
    with open(S.ROOT / 'review/FermiLATAgent_review_20261129/evidence/exposure_test_GRB260226A.csv') as fh:
        ev = {r['window']: r for r in csv.DictReader(fh)}
    col = {'cube_ft2_30s': 'flux_ratio_cube_30s', 'direct_ft2_30s': 'flux_ratio_direct_30s',
           'cube_pt_1s': 'flux_ratio_cube_1s'}
    for v in V:
        rows = {}
        for f in sorted((BASE / f'GRB260226A_{v}/fits').glob('*.json')):
            d = json.loads(f.read_text())
            if d['status'] == 'ok' and d['window'] in ref:
                rows[d['window']] = d
        ln = H[v]
        ck.count(f'{v}: points', len(ln.get_xdata()), len(rows))
        ws = ln.windows
        ck.close(f'{v}: duration tstop - tstart', ln.get_xdata(),
                 [rows[w]['row']['tstop_s'] - rows[w]['row']['tstart_s'] for w in ws])
        ck.close(f'{v}: flux ratio', ln.get_ydata(), [rows[w]['photon_flux'] / ref[w]['photon_flux'] for w in ws])
        dev = max(abs(y - float(ev[w][col[v]])) for y, w in zip(ln.get_ydata(), ws))
        ck.true(f'{v}: ratios equal the review evidence CSV to its 4 decimals (max |diff| {dev:.1e} <= 5e-5)',
                dev <= 5e-5 + 1e-12)
        ddev = max(abs(x - float(ev[w]['duration_s'])) for x, w in zip(ln.get_xdata(), ws))
        ck.true(f'{v}: durations equal the CSV to its 2 decimals (max |diff| {ddev:.1e})', ddev <= 5e-3 + 1e-12)
        yl, xl = ax.get_ylim(), ax.get_xlim()
        ck.true(f'{v}: every point inside the axes',
                all(yl[0] < y < yl[1] for y in ln.get_ydata()) and all(xl[0] < x < xl[1] for x in ln.get_xdata()))
    S.layout_check(ck, ax.figure)
    return ck


if __name__ == '__main__':
    H, ax = main()
    check(H, ax).report()

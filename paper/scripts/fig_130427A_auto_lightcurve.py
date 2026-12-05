#!/usr/bin/env python3
"""Paper figure (v13): light curve of GRB 130427A from the automatic run of the catalogue pilot (trigger time and
position from the LAT GRB catalog, no windows in the request). Adapted from the v10 light-curve script of the earlier
automatic example (same lightcurve_panels.py and value checks).

Reads runs/pilot_v10/bn130427324_auto/report/lightcurve.ecsv (T0_MET 388741629.42, the catalogue trigger time:
summary.json timing.T0_source event.t0_met, request event.t0_source FERMILGRB trigger_met), summary.json
(headline.max_energy_photon: the highest-energy photon with P > 0.9) and prepare/prepare_summary.json
(gtis_relative_s: the good-time intervals). Plots what the engine's Fig A plots (see lightcurve_panels.py), shades the
intervals without good time inside the requested span and marks the arrival of the highest-energy photon.
Writes paper/figures/v13/fig_130427A_auto_lightcurve.pdf/.png, then checks the plotted values.
Run: /Users/salim/anaconda3/bin/python3 paper/scripts/fig_130427A_auto_lightcurve.py
v13 (6 Dec 2026): input moved from runs/pilot_v8 to the final run runs/pilot_v10/bn130427324_auto and its request
runs/pilot_requests_v10/bn130427324_auto.json (engine 082c1ae).
"""
import numpy as np

import lightcurve_panels as L
import latent_figstyle as S

S.OUTDIR = '../figures/v13'                      # savefig() reads the module value at call time
RUN = S.ROOT / 'runs/pilot_v10/bn130427324_auto'
STEM = 'fig_130427A_auto_lightcurve'
REQ = S.ROOT / 'runs/pilot_requests_v10/bn130427324_auto.json'

span_end = float(S.read_json(REQ)['analysis']['binning']['span'][1])    # 42239.39 s, the end of the event file
XMIN, XMAX = 0.1, span_end
gti = [(float(a), float(b)) for a, b in S.read_json(RUN / 'prepare/prepare_summary.json')['gtis_relative_s']]
gaps = [(b, a2) for (_, b), (a2, _) in zip(gti[:-1], gti[1:])] + ([(gti[-1][1], span_end)] if gti[-1][1] < span_end
                                                                  else [])
gaps = [(a, b) for a, b in gaps if b - a > 0]
g0 = gaps[0]                                     # the first interval without good time carries the label
assert g0[1] - g0[0] > 1000, g0
span = dict(t0=g0[0], t1=g0[1], label='no good time', label_x=(g0[0] * g0[1]) ** 0.5, label_y=0.73, rotation=90,
            panel='top')
fig, axes, hdl, pdf = L.make(RUN, STEM, 'Time since trigger (s)', xlim=(XMIN, XMAX),
                             xticks=[0.1, 1, 10, 100, 1000, 10000], ylim_flux=(3.0e-7, 1.0e-2),
                             yticks_flux=[1e-6, 1e-5, 1e-4, 1e-3, 1e-2], ylim_index=(-3.8, -0.9), span=span)
ax1, ax2 = axes
bands = [span]
for a, b in gaps:                                # the other intervals without good time, same light grey, no label
    if (a, b) == (g0[0], g0[1]):
        continue
    for ax in (ax1, ax2):
        ax.axvspan(a, b, color=S.SHADE, lw=0, zorder=0)
    bands.append(dict(t0=a, t1=b))

mx = S.read_json(RUN / 'summary.json')['headline']['max_energy_photon']
t_hi, e_hi = float(mx['t']), float(mx['energy_MeV'])
lab = f'{e_hi / 1e3:.1f} GeV'
ax1.annotate(lab, xy=(t_hi, 0.80), xycoords=ax1.get_xaxis_transform(), xytext=(t_hi, 0.93),
             textcoords=ax1.get_xaxis_transform(), ha='center', va='center', fontsize=S.pt(11), color=S.C_MODEL,
             arrowprops=dict(arrowstyle='-|>', color=S.C_MODEL, lw=S.pt(1.3), shrinkA=1.5, shrinkB=0,
                             mutation_scale=S.pt(9)))
pdf = S.savefig(fig, STEM)                       # save again with the extra bands and the photon marker

ck = L.check(STEM, RUN, hdl, axes, span=dict(t0=span['t0'], t1=span['t1']), span_src=[g0[0], g0[1]])
# good-time gaps read again from the json, without the gap construction above
gti2 = S.read_json(RUN / 'prepare/prepare_summary.json')['gtis_relative_s']
exp_gaps = sorted([(gti2[i][1], gti2[i + 1][0]) for i in range(len(gti2) - 1)] + [(gti2[-1][1], span_end)])
drawn = []
for p in ax1.patches:                            # axvspan rectangles of the top panel (x in data, y in axes units)
    if hasattr(p, 'get_width'):                  # Rectangle (matplotlib >= 3.9)
        drawn.append((float(p.get_x()), float(p.get_x() + p.get_width())))
    else:                                        # Polygon (older matplotlib)
        xs = np.asarray(p.get_xy())[:, 0]
        drawn.append((float(xs.min()), float(xs.max())))
drawn.sort()
ck.count('shaded intervals without good time (top panel) vs gaps between gtis_relative_s and the span end',
         len(drawn), len(exp_gaps))
ck.close('shaded interval edges = gtis_relative_s gap edges', np.ravel(drawn), np.ravel(exp_gaps))
ck.true('no light-curve bin lies wholly inside an interval without good time',
        all(not (a <= r['t0'] and r['t1'] <= b) for r in S.read_ecsv_plain(RUN / 'report/lightcurve.ecsv')
            for a, b in exp_gaps))
ck.close('requested span end (request binning.span[1]) = x-axis right edge', [ax1.get_xlim()[1]], [span_end])
ph = S.read_json(RUN / 'report/photons_summary.json')['max_energy']
ck.close('photon marker x = photons_summary.json max_energy t', [ax1.texts[-1].xy[0]], [ph['t']])
ck.true(f'photon marker label "{lab}" = photons_summary.json max_energy energy_MeV {ph["energy_MeV"]:.1f} MeV',
        ax1.texts[-1].get_text() == f"{ph['energy_MeV'] / 1e3:.1f} GeV")
ck.true(f'marked photon has P > 0.9 (P = {ph["P_GRB"]:.7f})', ph['P_GRB'] > 0.9)
rows = {r['name']: r for r in S.read_ecsv_plain(RUN / 'report/lightcurve.ecsv')}
w = rows[ph['window']]
ck.true(f"marked photon inside its window {ph['window']} ({w['t0']:.3f}-{w['t1']:.3f} s)", w['t0'] <= ph['t'] <= w['t1'])
ck.true('marked photon inside a good-time interval', any(a <= ph['t'] <= b for a, b in gti2))
ck.report()

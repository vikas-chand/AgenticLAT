#!/usr/bin/env python3
"""Paper Fig. 2 (v10): light curve of GRB 261029A from the automatic run in default mode.

Reads runs/v8/GRB261029A_auto/report/lightcurve.ecsv (T0_MET 814930028.806162, the GBM trigger time: summary.json
timing.T0_source), summary.json and prepare/prepare_summary.json (gtis_relative_s: the first good-time interval ends at
57.79 s). Plots what the engine's Fig A plots (see lightcurve_panels.py) and shades the time after the end of the good
time. Writes paper/figures/v10/fig_261029A_auto_lightcurve.pdf/.png, then checks the plotted values.
Run: /Users/salim/anaconda3/bin/python3 paper/scripts/fig_261029A_auto_lightcurve.py
"""
import lightcurve_panels as L
import latent_figstyle as S

RUN = S.ROOT / 'runs/v8/GRB261029A_auto'
STEM = 'fig_261029A_auto_lightcurve'
XMAX = 75.0

gti = S.read_json(RUN / 'prepare/prepare_summary.json')['gtis_relative_s']
gti_end = float(gti[0][1])                       # first good-time interval [0, 57.79] s
span = dict(t0=gti_end, t1=XMAX, label='no good time', label_x=(gti_end * XMAX) ** 0.5, label_y=0.5,
            rotation=90, panel='top')
fig, axes, hdl, pdf = L.make(RUN, STEM, 'Time since GBM trigger (s)', xlim=(5.0, XMAX), xticks=[5, 10, 20, 50],
                             ylim_flux=(1.5e-4, 1.0e-2), yticks_flux=[1e-3, 1e-2], ylim_index=(-5.3, -1.2), span=span)
ck = L.check(STEM, RUN, hdl, axes, span=dict(t0=span['t0'], t1=span['t1']), span_src=[gti_end, XMAX])
ck.close('good-time end from prepare_summary.json gtis_relative_s[0][1] (csv-free json read)', [span['t0']],
         [S.read_json(RUN / 'prepare/prepare_summary.json')['gtis_relative_s'][0][1]])
ck.true('no good time between the end of the first interval and the right edge',
        all(not (a < XMAX and b > gti_end) for a, b in gti[1:]))
ck.report()

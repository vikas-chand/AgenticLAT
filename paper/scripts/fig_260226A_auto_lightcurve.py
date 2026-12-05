#!/usr/bin/env python3
"""Paper Fig. 3 (v10): light curve of GRB 260226A from the automatic run (24 bins of >= 10 photons with P > 0.9).

Reads runs/v8/GRB260226A_auto/report/lightcurve.ecsv (T0_MET 793795080.000, the rounded trigger time of the event file,
0.958 s before the GBM trigger 793795080.958; the request's event.t0_met), summary.json and
report/soft_component.json (longest_soft_run: the nine bins A03-A11, 23.60-65.45 s, that the soft-spectrum screen
flagged). Plots what the engine's Fig A plots (see lightcurve_panels.py) and shades the flagged span.
Writes paper/figures/v10/fig_260226A_auto_lightcurve.pdf/.png, then checks the plotted values.
Run: /Users/salim/anaconda3/bin/python3 paper/scripts/fig_260226A_auto_lightcurve.py
"""
import lightcurve_panels as L
import latent_figstyle as S

RUN = S.ROOT / 'runs/v8/GRB260226A_auto'
STEM = 'fig_260226A_auto_lightcurve'

soft = S.read_json(RUN / 'report/soft_component.json')
assert soft['flagged'] is True
run_ = soft['longest_soft_run']
span = dict(t0=float(run_['t_start']), t1=float(run_['t_stop']), label='flagged by the\nsoft screen',
            label_x=(run_['t_start'] * run_['t_stop']) ** 0.5, label_y=0.13, panel='bottom')
fig, axes, hdl, pdf = L.make(RUN, STEM, r'Time since $T_0$ (s)', xlim=(12.0, 1500.0),
                             xticks=[20, 50, 100, 200, 500, 1000], ylim_flux=(7e-6, 3e-2),
                             yticks_flux=[1e-5, 1e-4, 1e-3, 1e-2], ylim_index=(-7.2, -1.4), span=span)
ck = L.check(STEM, RUN, hdl, axes, span=span, span_src=[run_['t_start'], run_['t_stop']])
rows = {r['name']: r for r in S.read_ecsv_plain(RUN / 'report/lightcurve.ecsv')}
ck.close('shaded span = t0 of the first and t1 of the last flagged bin (lightcurve.ecsv)', [span['t0'], span['t1']],
         [rows[run_['windows'][0]]['t0'], rows[run_['windows'][-1]]['t1']])
ck.count('flagged bins (soft_component.json n_bins)', len(run_['windows']), run_['n_bins'])
ck.report()

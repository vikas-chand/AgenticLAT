"""Paper figure: flux relative to the 1-s pointing referee against window duration (GRB 260226A, 9 windows).
Reads runs/exposure_test/GRB260226A_<variant>/fits/*.json (made on 26 Nov with examples/GRB260226A/request_exposure_*.json)."""
import json, glob, sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'src'))
from agenticlat import style
V = {'cube_ft2_30s': ('cube, 30-s file', 's', '#c0392b'), 'direct_ft2_30s': ('direct, 30-s file', 'o', '#1f4e9c'),
     'cube_pt_1s': ('cube, 1-s file', 'D', '0.45')}
ref = {json.load(open(f))['window']: json.load(open(f)) for f in glob.glob(str(ROOT / 'runs/exposure_test/GRB260226A_direct_pt_1s/fits/*.json'))}
style.apply_pub_style()
import matplotlib.pyplot as plt
fig, ax = plt.subplots(figsize=(7, 4.6))
ax.axvspan(0.5, 30, color='0.93', zorder=0)
ax.text(1.0, 1.10, 'shorter than one 30-s row', fontsize=11, color='0.35')
for v, (lab, m, c) in V.items():
    pts = []
    for f in glob.glob(str(ROOT / f'runs/exposure_test/GRB260226A_{v}/fits/*.json')):
        d = json.load(open(f))
        if d.get('status') != 'ok' or d['window'] not in ref:
            continue
        dt = d['row']['tstop_s'] - d['row']['tstart_s']
        pts.append((dt, d['photon_flux'] / ref[d['window']]['photon_flux']))
    pts.sort()
    ax.plot([p[0] for p in pts], [p[1] for p in pts], m, color=c, ms=7, mfc='none' if m == 'D' else c, label=lab, ls='none')
ax.axhline(1, color='0.4', ls='--', lw=0.9)
ax.set_xscale('log')
ax.set_xlim(0.8, 700)
ax.set_ylim(0.65, 1.15)
ax.set_xlabel('Window duration [s]')
ax.set_ylabel('Flux / flux (direct, 1-s file)')
ax.legend(loc='lower right', fontsize=11)
out = style.save_fig(fig, str(ROOT / 'paper/figures/fig_exposure_referee'))
print(out)

"""Light-curve thumbnail for the Products panel of Figure 1 (figures/v13/fig_architecture.tex): a pictogram of a
LATENT light curve (photon flux against time since the trigger, log-log), no labels. PI request, 5 Dec 2026.
Reads the automatic GRB 260226A run (verified) and writes figures/v13/thumb_lightcurve.pdf, 20 mm x 11 mm.
v13 (6 Dec 2026): default run moved from runs/v8 to the final run runs/v10/GRB260226A_auto (engine 082c1ae); the
default path is resolved from the repository root, so the script runs from any folder."""
import sys
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from astropy.table import Table

RUN = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / 'runs/v10/GRB260226A_auto')
OUT = Path(__file__).resolve().parents[1] / 'figures' / 'v13' / 'thumb_lightcurve.pdf'
INDIGO, ROSE, FRAME = '#4338CA', '#9D174D', '#9ca3af'      # cC, cD of the architecture figure; frame grey

lc = Table.read(RUN / 'report' / 'lightcurve.ecsv', format='ascii.ecsv')
ok = (lc['status'] == 'ok') & ~lc['upper_limit'] & np.isfinite(lc['photon_flux'])
t = 0.5 * (lc['t0'] + lc['t1'])
assert ok.sum() >= 10, 'thumbnail needs at least 10 detected bins'
fig = plt.figure(figsize=(20 / 25.4, 11 / 25.4))
ax = fig.add_axes([0.04, 0.06, 0.92, 0.88])
ax.errorbar(t[ok], lc['photon_flux'][ok], xerr=[t[ok] - lc['t0'][ok], lc['t1'][ok] - t[ok]],
            yerr=lc['photon_flux_err'][ok], fmt='o', ms=1.6, color=INDIGO, elinewidth=0.45, capsize=0)
ax.set_xscale('log'); ax.set_yscale('log')
ax.set_xticks([]); ax.set_yticks([]); ax.minorticks_off()
for s in ax.spines.values():
    s.set_linewidth(0.45); s.set_color(FRAME)
fig.savefig(OUT, transparent=True)
print(f'{OUT}: {int(ok.sum())} detected bins of {len(lc)}')

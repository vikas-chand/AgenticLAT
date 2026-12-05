#!/usr/bin/env python3
"""Do Banerjee et al.'s published LAT fluxes (Table S1) imply the same decay as LATENT's fluxes in the same bins?

Read-only. Takes a finished run's report/comparison.ecsv (agent and reference fluxes per bin), fits PL and BPL laws
F(t) to each flux column from the peak bin onward by chi^2 (symmetric errors, geometric bin centres), and prints the
indices. A quick cross-check of the light-curve shape, not the engine's profile-likelihood fit.

  python scripts/banerjee_decay_check.py runs/v8/Banerjee_bins
"""
import sys

import numpy as np
from astropy.table import Table
from scipy.optimize import least_squares


def fit(tm, F, E):
    i0 = int(np.argmax(F))
    x, y, e = tm[i0:], F[i0:], E[i0:]
    pl = least_squares(lambda p: (p[0] * (x / 30) ** -p[1] - y) / e, [y[0], 2])
    cov = np.linalg.inv(pl.jac.T @ pl.jac)

    def bpl(p):
        A, a1, a2, tb = p
        return np.where(x < tb, A * (x / tb) ** -a1, A * (x / tb) ** -a2)
    best = min((least_squares(lambda p: (bpl(p) - y) / e, [y[0], 5, 1.7, tb0],
                              bounds=([0, -5, -5, x[0]], [np.inf, 20, 10, x[-2]])) for tb0 in (26, 30, 35, 45, 60, 90)),
               key=lambda r: r.cost)
    covb = np.linalg.pinv(best.jac.T @ best.jac)
    return dict(peak_bin=i0, n=len(x), PL_alpha=pl.x[1], PL_alpha_err=np.sqrt(cov[1, 1]), chi2_PL=2 * pl.cost,
                alpha1=best.x[1], alpha2=best.x[2], alpha2_err=np.sqrt(covb[2, 2]), t_break=best.x[3],
                chi2_BPL=2 * best.cost, dAIC=2 * pl.cost - 2 * best.cost - 4)


def main(run):
    c = Table.read(f'{run}/report/comparison.ecsv')
    tm = np.sqrt(np.array(c['t0'], float) * np.array(c['t1'], float))
    for label, f, e in (('reference', 'flux_ref', 'flux_ref_err'), ('agent', 'flux_agent', 'flux_agent_err')):
        r = fit(tm, np.array(c[f], float), np.array(c[e], float))
        print(f"{label:9s} from bin {r['peak_bin']} ({r['n']} bins): PL alpha {r['PL_alpha']:.2f} +- {r['PL_alpha_err']:.2f} "
              f"(chi2 {r['chi2_PL']:.1f}); BPL alpha1 {r['alpha1']:.2f}, alpha2 {r['alpha2']:.2f} +- {r['alpha2_err']:.2f}, "
              f"t_b {r['t_break']:.1f} s (chi2 {r['chi2_BPL']:.1f}); dAIC {r['dAIC']:.1f}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main(sys.argv[1] if len(sys.argv) > 1 else 'runs/v8/Banerjee_bins'))

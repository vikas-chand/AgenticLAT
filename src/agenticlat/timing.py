"""timing: LAT onset, delay after the GBM trigger, and LAT duration (T05, T95, T90).

Duration follows the 1st LAT GRB catalogue (2013ApJS..209...11A Sect. 3.3.2): the integral distribution of
background-subtracted events accumulated since the trigger; T05/T95 where it reaches 5%/95% of its total;
uncertainty from Poisson resampling of the detected light curve. Here each photon's background-subtracted
weight is its P(GRB). Two versions: counts (weight P) and effective-area corrected (weight P / A_eff of its
window, A_eff = source response / good time), the latter standing in for the catalogue's correction for
effective-area variations. Times are reported from the decay T0 (the GBM trigger by default).
"""
import json
from pathlib import Path

import numpy as np

from .util import utc_now, write_json


def _t_frac(t, w, frac):
    c = np.cumsum(w)
    c = c / c[-1]
    return float(np.interp(frac, c, t))


def run(req, out, p_onset=0.9, n_boot=1000, seed=1, t0_met=None, t0_source=None):
    from astropy.table import Table
    out = Path(out).resolve()
    rep = out / 'report'
    ev, evo = req['event'], req.get('evolution') or {}
    T0w = float(ev['t0_met'])
    T0d = float(t0_met if t0_met is not None else evo.get('t0_met', T0w))
    src = t0_source or evo.get('t0_source') or ('event T0' if T0d == T0w else 'not stated')
    shift = T0d - T0w
    ph = Table.read(rep / 'photons.ecsv')
    t = np.asarray(ph['t'], float) - shift            # from the decay T0 (GBM trigger)
    p = np.asarray(ph['P_GRB'], float)
    win = np.asarray(ph['window']).astype(str)
    # per-window effective area for the source spectrum (cm^2)
    aeff = {}
    last = (-np.inf, False)                          # (end time, still detected) of the last light-curve window
    from .likelihood import helper_windows
    helpers = helper_windows(out)
    for f in (out / 'fits').glob('*.json'):
        if f.stem.endswith('_spectra'):
            continue
        d = json.loads(f.read_text())
        resp = d.get('source_response_best_cm2_s') or d.get('source_response_cm2_s')   # best fit if recorded
        if d.get('status') == 'ok' and resp and d.get('good_time_s'):
            aeff[d['window']] = resp / d['good_time_s']
            end = d['row']['tstop_s'] - shift
            if d['window'] not in helpers and end > last[0]:
                last = (end, not d.get('is_upper_limit', False))
    keep = t > 0                                     # accumulated since the trigger
    t, p, win = t[keep], p[keep], win[keep]
    order = np.argsort(t)
    t, p, win = t[order], p[order], win[order]
    a = np.array([aeff.get(w, np.nan) for w in win])
    hp = p > p_onset
    res = dict(made_utc=utc_now(), T0_MET=T0d, T0_source=src, p_onset=p_onset, n_photons=int(len(t)),
               onset=dict(first_photon_s=float(t[hp][0]) if hp.any() else None,
                          first_photon_energy_MeV=float(ph['energy_MeV'][keep][order][hp][0]) if hp.any() else None,
                          first_above_1GeV_s=float(t[hp & (np.asarray(ph['energy_MeV'][keep][order]) > 1000)][0])
                          if (hp & (np.asarray(ph['energy_MeV'][keep][order]) > 1000)).any() else None,
                          note='delay after the GBM trigger = these times (T0 is the GBM trigger)'))
    rng = np.random.default_rng(seed)
    for label, w in (('counts', p), ('aeff_corrected', p / a)):
        ok = np.isfinite(w) & (w > 0)
        tt, ww = t[ok], w[ok]
        t05, t95 = _t_frac(tt, ww, 0.05), _t_frac(tt, ww, 0.95)
        boot = []
        for _ in range(n_boot):
            k = rng.integers(0, len(tt), len(tt))
            s = np.argsort(tt[k])
            boot.append((_t_frac(tt[k][s], ww[k][s], 0.05), _t_frac(tt[k][s], ww[k][s], 0.95)))
        boot = np.array(boot)
        lo05, hi05 = np.percentile(boot[:, 0], [16, 84])
        lo95, hi95 = np.percentile(boot[:, 1], [16, 84])
        t90b = boot[:, 1] - boot[:, 0]
        res[label] = dict(T05=t05, T05_err=[t05 - lo05, hi05 - t05], T95=t95, T95_err=[t95 - lo95, hi95 - t95],
                          T90=t95 - t05, T90_err=[float(t95 - t05 - np.percentile(t90b, 16)),
                                                  float(np.percentile(t90b, 84) - (t95 - t05))],
                          T95_is_lower_limit=bool(last[1]),
                          note='T95 is a lower limit when the last analysed window is still a detection')
    write_json(rep / 'timing.json', res)
    c = res['aeff_corrected']
    on = res['onset']
    print(f"timing: onset {on['first_photon_s']:.2f} s after T0 ({on['first_photon_energy_MeV']:.0f} MeV, P>{p_onset}); "
          f"LAT T05 = {c['T05']:.1f}, T95 = {c['T95']:.1f}, T90 = {c['T90']:.1f} s (A_eff corrected)"
          + ('; T95 is a lower limit (last analysed window)' if c['T95_is_lower_limit'] else ''))
    return 0

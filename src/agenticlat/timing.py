"""timing: LAT onset, delay after the trigger, and a probability-weighted LAT duration (T05, T95, T90).

Estimator (named after the 29 Nov review): the cumulative distribution of the photons' P(GRB) since the trigger, from
the analysed windows; T05/T95 where it reaches 5%/95%. It is related in concept to the 1st LAT GRB catalog's method
(2013ApJS..209...11A Sect. 3.3.2: integral distribution of background-subtracted events), but it is not that estimator.
Two versions: counts (weight P) and effective-area corrected (weight P / A_eff of the photon's window). Uncertainties
come from a bootstrap of the observed photons and are CONDITIONAL on the analysed windows, the fitted probabilities and
the response; photons outside the analysed windows cannot be recovered. T95 is flagged as a lower limit while the last
analysed window is still a detection.

Time origin: the timing origin is separate from the decay-fit origin, so changing the decay origin (for example the
T0 scan or `run --t0-met`) never changes which photons enter the duration. Precedence: explicit argument (standalone
`timing --t0-met`), event.trigger_met (the GBM trigger time, TRIGTIME), event.t0_met. The decay origin
(evolution.t0_met) is never used (PI decision 4 Dec 2026 after the 3rd review, finding 15: editing the decay origin
used to move the timing cut when trigger_met was absent).
"""
import json
from pathlib import Path

import numpy as np

from .util import utc_now, write_json


def _t_frac(t, w, frac):
    c = np.cumsum(w)
    c = c / c[-1]
    return float(np.interp(frac, c, t))


def timing_origin(req, t0_met=None, t0_source=None):
    ev = req['event']
    for val, src in ((t0_met, t0_source or 'command line'),
                     (ev.get('trigger_met'), ev.get('trigger_source') or 'event.trigger_met'),
                     (ev.get('t0_met'), 'event.t0_met')):
        if val is not None:
            return float(val), src
    raise ValueError('no time origin in the request')


def _estimate(t, w, rng, n_boot):
    ok = np.isfinite(w) & (w > 0)
    tt, ww = t[ok], w[ok]
    if len(tt) < 2:
        return dict(status='unavailable', reason=f'{len(tt)} photon(s) with a usable weight')
    t05, t95 = _t_frac(tt, ww, 0.05), _t_frac(tt, ww, 0.95)
    boot = []
    for _ in range(n_boot):
        k = np.sort(rng.integers(0, len(tt), len(tt)))      # tt is sorted, so sorted indices keep time order
        boot.append((_t_frac(tt[k], ww[k], 0.05), _t_frac(tt[k], ww[k], 0.95)))
    boot = np.array(boot)
    lo05, hi05 = np.percentile(boot[:, 0], [16, 84])
    lo95, hi95 = np.percentile(boot[:, 1], [16, 84])
    t90b = boot[:, 1] - boot[:, 0]
    return dict(status='ok', n_photons=int(len(tt)), T05=t05, T05_err=[t05 - lo05, hi05 - t05], T95=t95,
                T95_err=[t95 - lo95, hi95 - t95], T90=t95 - t05,
                T90_err=[float(t95 - t05 - np.percentile(t90b, 16)), float(np.percentile(t90b, 84) - (t95 - t05))])


def run(req, out, p_onset=0.9, n_boot=1000, seed=1, t0_met=None, t0_source=None):
    from astropy.table import Table
    out = Path(out).resolve()
    rep = out / 'report'
    T0w = float(req['event']['t0_met'])
    T0d, src = timing_origin(req, t0_met, t0_source)
    shift = T0d - T0w
    ph = Table.read(rep / 'photons.ecsv')
    t = np.asarray(ph['t'], float) - shift
    p = np.asarray(ph['P_GRB'], float)
    e = np.asarray(ph['energy_MeV'], float)
    win = np.asarray(ph['window']).astype(str)
    aeff, last = {}, (-np.inf, False)                 # last: (end, still detected) of the last light-curve window
    from .likelihood import helper_windows
    helpers = helper_windows(out)
    for f in (out / 'fits').glob('*.json'):
        if f.stem.endswith('_spectra'):
            continue
        d = json.loads(f.read_text())
        resp = d.get('source_response_best_cm2_s') or d.get('source_response_cm2_s')
        if d.get('status') == 'ok' and resp and d.get('good_time_s'):
            aeff[d['window']] = resp / d['good_time_s']
        if d.get('status') == 'ok' and d['window'] not in helpers and d['row']['tstop_s'] - shift > last[0]:
            last = (d['row']['tstop_s'] - shift, not d.get('is_upper_limit', False))
    keep = t > 0                                      # since the trigger (timing origin)
    order = np.argsort(t[keep], kind='stable')
    t, p, e, win = t[keep][order], p[keep][order], e[keep][order], win[keep][order]
    a = np.array([aeff.get(w, np.nan) for w in win])
    hp = p > p_onset
    ih = np.flatnonzero(hp)
    onset = dict(first_photon_s=float(t[ih[0]]) if len(ih) else None,
                 # 2nd LAT GRB catalogue (2019ApJ...878...52A Sect. 3.6): delta T_LAT,0 = (t2 - t1) / 2 over the first
                 # two photons with P > 0.9
                 first_photon_err_s=float((t[ih[1]] - t[ih[0]]) / 2) if len(ih) >= 2 else None,
                 first_photon_energy_MeV=float(e[ih[0]]) if len(ih) else None,
                 first_photon_P=float(p[ih[0]]) if len(ih) else None,
                 first_photon_window=str(win[ih[0]]) if len(ih) else None,
                 first_above_1GeV_s=float(t[hp & (e > 1000)][0]) if (hp & (e > 1000)).any() else None,
                 status='ok' if len(ih) else f'unavailable: no photon with P > {p_onset} after T0',
                 note=f'times from the timing origin T0 = MET {T0d:.3f} ({src})',
                 binning_note='the onset photon gets its P from the model fitted in its window (first_photon_window), '
                              'so another binning can move the onset; first_photon_err_s is the catalogue uncertainty '
                              '(t2 - t1)/2 and does not include that dependence')
    rng = np.random.default_rng(seed)
    pw = float(np.sum(p))
    covered = float(np.sum(p[np.isfinite(a)]) / pw) if pw > 0 else 0.0
    counts = _estimate(t, p, rng, n_boot)
    if covered >= 0.5:
        corr = _estimate(t, p / a, rng, n_boot)
    else:
        corr = dict(status='unavailable', reason=f'effective area known for {covered:.0%} of the probability weight')
    for est in (counts, corr):
        if est['status'] == 'ok':
            est['T95_is_lower_limit'] = bool(last[1])
            est['note'] = 'T95 is a lower limit when the last analysed window is still a detection'
    res = dict(made_utc=utc_now(), T0_MET=T0d, T0_source=src, p_onset=p_onset, n_photons=int(len(t)),
               estimator='probability-weighted duration, conditional on the analysed windows, the fitted '
                         'probabilities and the response (related to, not the same as, the 1st-catalog estimator)',
               aeff_coverage_of_weight=covered, onset=onset, counts=counts, aeff_corrected=corr)
    write_json(rep / 'timing.json', res)
    best = corr if corr['status'] == 'ok' else counts
    on = (f"onset {onset['first_photon_s']:.2f}"
          + (f" +- {onset['first_photon_err_s']:.2f}" if onset['first_photon_err_s'] is not None else '')
          + f" s ({onset['first_photon_energy_MeV']:.0f} MeV, P>{p_onset}, P from window {onset['first_photon_window']})"
          if onset['first_photon_s'] is not None else 'onset unavailable')
    if best['status'] == 'ok':
        dur = (f"T05 = {best['T05']:.1f}, T95 = {best['T95']:.1f}, T90 = {best['T90']:.1f} s "
               f"({'A_eff corrected' if best is corr else 'counts'})"
               + ('; T95 is a lower limit' if best['T95_is_lower_limit'] else ''))
    else:
        dur = f"duration unavailable ({best['reason']})"
    print(f'timing: {on}; {dur}; T0 = {src}')
    return 0

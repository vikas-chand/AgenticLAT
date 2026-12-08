"""spectra: per-window spectral model comparison — power law (PL), PL with exponential cutoff (PLEC),
broken power law (BPL) — refitted on the files the `fit` step left in each window's work folder
(filtered events, livetime cube, exposure map, best-fit model). The likelihood engine is not touched.

- PLEC: dN/dE = K (E/E0)^Gamma exp(-E/Ec)  (PLSuperExpCutoff with Index2 = 1 fixed); reports Ec.
- BPL:  BrokenPowerLaw2 with free break inside the band.
- TS_curv = 2 (lnL_alt - lnL_PL) (one extra parameter for PLEC, two for BPL); Delta AIC against PL.
- Delta AIC > 2 makes an alternative the PREFERRED model: a model preference (a screen), not a detection of curvature.
  TS_curv_nominal_sigma converts TS_curv with chi^2(k extra free parameters) as if Wilks held; low-count windows and
  parameters near limits break that, so it is nominal until calibrated by simulation (2nd referee report, 1.9).
- Only windows with TS >= ts_min and N_pred >= n_min (source counts predicted by the window's power-law fit, not the
  selected events, which include background) are refitted: cutoffs need source photons.
"""
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

from .util import utc_now, write_json


def _swap_spectrum(xml_text, new_spectrum):
    """Replace the GRB source's <spectrum ...>...</spectrum> block in a gtlike XML."""
    m = re.search(r'(<source[^>]*name="GRB"[^>]*>)(.*?)(</source>)', xml_text, re.S)
    assert m, 'GRB source not found in model XML'
    body = re.sub(r'<spectrum.*?</spectrum>', new_spectrum, m.group(2), count=1, flags=re.S)
    return xml_text[:m.start(2)] + body + xml_text[m.end(2):]


def _plec_xml(k0, gamma, e0, ec, emin, emax):
    return (f'<spectrum type="PLSuperExpCutoff">\n'
            f'  <parameter free="1" max="1e7" min="1e-7" name="Prefactor" scale="1e-9" value="{k0 / 1e-9:.6g}"/>\n'
            f'  <parameter free="1" max="1" min="-6" name="Index1" scale="1" value="{gamma:.4f}"/>\n'
            f'  <parameter free="0" max="1e6" min="1" name="Scale" scale="1" value="{e0:.6g}"/>\n'
            f'  <parameter free="1" max="{10 * emax:.6g}" min="{0.3 * emin:.6g}" name="Cutoff" scale="1" value="{ec:.6g}"/>\n'
            f'  <parameter free="0" max="2" min="0" name="Index2" scale="1" value="1"/>\n'
            f'</spectrum>')


def _bpl_xml(integral, gamma, eb, emin, emax):
    return (f'<spectrum type="BrokenPowerLaw2">\n'
            f'  <parameter free="1" max="1e6" min="0" name="Integral" scale="1e-3" value="{integral / 1e-3:.6g}"/>\n'
            f'  <parameter free="1" max="1" min="-6" name="Index1" scale="1" value="{gamma + 0.3:.4f}"/>\n'
            f'  <parameter free="1" max="1" min="-8" name="Index2" scale="1" value="{gamma - 0.5:.4f}"/>\n'
            f'  <parameter free="1" max="{0.5 * emax:.6g}" min="{1.2 * emin:.6g}" name="BreakValue" scale="1" value="{eb:.6g}"/>\n'
            f'  <parameter free="0" max="5e5" min="20" name="LowerLimit" scale="1" value="{emin:.6g}"/>\n'
            f'  <parameter free="0" max="5e5" min="20" name="UpperLimit" scale="1" value="{emax:.6g}"/>\n'
            f'</spectrum>')


def apply_priors(like, an):
    """Nuisance priors matching the main fit: isotropic 15% Gaussian prior for diffuse='isotropic_prior'; the gtburst
    15% Galactic prior when the Galactic normalisation is free (diffuse='free')."""
    names = like.sourceNames()
    if an.get('diffuse') == 'isotropic_prior' and 'IsotropicTemplate' in names:
        like[like.par_index('IsotropicTemplate', 'Normalization')].addGaussianPrior(1.0, 0.15)
    if an.get('diffuse') == 'free' and 'GalacticTemplate' in names:
        i = like.par_index('GalacticTemplate', 'Value')
        if like[i].isFree():
            like[i].addGaussianPrior(1.0, 0.15)


def _valid(m):
    import math
    pars = (m.get('parameters') or {}).values()
    return (m.get('status') == 'ok' and m.get('logL') is not None and math.isfinite(m['logL']) and bool(pars)
            and all(p.get('error') is not None and math.isfinite(p['error']) and p['error'] > 0 for p in pars)
            and not any(p.get('at_bound') for p in pars))


def choose_model(models):
    """Validity first, ranking second. Returns (preferred or None, reason) and annotates each model in place."""
    for m in models.values():
        m['any_at_bound'] = any(p.get('at_bound') for p in (m.get('parameters') or {}).values())
        m['valid'] = _valid(m)
    pl = models.get('PL', {})
    if not pl.get('valid'):
        return None, 'PL baseline not valid (failed fit, non-finite errors or a parameter at a limit)'
    cands = []
    for label in ('PLEC', 'BPL'):
        m = models.get(label, {})
        if m.get('status') != 'ok' or m.get('logL') is None:
            continue
        k = int(m.get('n_free_grb', 0)) - int(pl.get('n_free_grb', 0))
        m['n_extra_free'] = k
        m['TS_curv'] = 2 * (m['logL'] - pl['logL'])
        m['delta_AIC_vs_PL'] = m['TS_curv'] - 2 * k          # > 0: the alternative is preferred
        m['TS_curv_nominal_sigma'] = _nominal_sigma(m['TS_curv'], k)
        if m['valid'] and k > 0 and m['delta_AIC_vs_PL'] > 2:
            cands.append((m['delta_AIC_vs_PL'], label))
    if cands:
        return max(cands)[1], 'preference: valid alternative with Delta AIC > 2 (not a detection of curvature)'
    return 'PL', 'no valid alternative improves AIC by more than 2'


def _nominal_sigma(ts, k):
    """Gaussian equivalent of TS with chi^2(k), two-sided (sqrt(TS) for k = 1, the usual LAT convention): nominal
    (Wilks), not calibrated; never negative."""
    import math
    from scipy.stats import chi2, norm
    if k <= 0 or ts is None or not math.isfinite(ts) or ts <= 0:
        return 0.0
    return float(norm.isf(chi2.sf(ts, k) / 2))



N_STARTS = 4    # starts of the curvature energy per curved model (PI, 6 Dec 2026)


def polish_newminuit(like, neg, fitrec):
    """After a converged Minuit fit (code 0), also run NewMinuit from Minuit's result and keep the better likelihood
    (PI, 6 Dec 2026; cluster pilot lesson S1-10: Minuit returned code 0 at a minimum 0.79 lnL shallower than NewMinuit
    found on another platform, flipping a marginal model preference). Applied to every model of the spectral comparison
    (PowerLaw2 too, so TS_curv compares like with like). A fit already finished by NewMinuit (a ladder fallback) is kept.
    If NewMinuit does not improve -lnL (or fails), the saved Minuit state is restored, and Minuit's own converged fit
    (code 0) is the result: the Fermitools LikelihoodState holds the parameter values, their errors and the covariance,
    so the -lnL returned and the parameters, errors and fluxes read afterwards all come from that one fit. There is no
    refit (v1.0.2, 8 Dec 2026). v1.0.0 refitted with Minuit for the covariance and returned the earlier -lnL with the
    refitted parameters (code review of 7 Dec 2026, finding 1.2); v1.0.1 returned the refit and failed the start when
    the refit's code was not 0, but a Minuit refit started at its own minimum often returns code 1 at the same -lnL,
    which failed good starts (round 5 of the curvature simulations: 51 BrokenPowerLaw2 starts in 45 of 200
    simulations; campaign lesson S9-8). A restored state that does not give back Minuit's -lnL (within 1e-3) raises
    RuntimeError, which fails that start (fit_models records it).
    Returns (-lnL, record) with record['polish'] describing what happened."""
    if fitrec.get('optimizer') != 'Minuit':
        return neg, dict(fitrec, polish=dict(tried=False, reason='fit already finished by ' + str(fitrec.get('optimizer'))))
    from LikelihoodState import LikelihoodState
    saved = LikelihoodState(like)
    rec = dict(tried=True)
    neg2, code = None, None
    try:
        neg2 = float(like.fit(verbosity=0, covar=True, optimizer='NewMinuit'))
        code = int(like.optObject.getRetCode())
        rec.update(return_code=code, negloglike_minuit=neg, negloglike_newminuit=neg2)
    except RuntimeError as exc:
        rec.update(error=str(exc)[:200])
    if code == 0 and neg2 is not None and neg2 < neg - 1e-6:
        rec['kept'] = True
        return neg2, dict(fitrec, optimizer='Minuit+NewMinuit', polish=rec)
    import math
    saved.restore()                                        # Minuit's values, errors and covariance (code 0)
    rec['kept'] = False
    neg_r = -float(like.logLike.value())
    rec['restored'] = dict(negloglike=neg_r, change=neg_r - neg)
    if not math.isfinite(neg_r) or abs(neg_r - neg) > 1e-3:
        raise RuntimeError(f'polish: the restored Minuit state does not give back its -lnL ({neg_r} vs {neg})')
    return neg, dict(fitrec, polish=rec)


def fit_models(obs, base_xml, gamma, integral, highest_photon_MeV, an, work):
    """PL, PLEC and BPL for one window: multi-start curved fits (N_STARTS), nuisance priors, the retry ladder, the polish and the record
    of each model. Shared by the spectral step and the curvature simulations (hpc/curvature_sims.py), so simulated
    and real data are fitted by the same code (3rd review, finding 7). Returns {label: record}; choose_model() and
    TS_curv are applied by the caller."""
    import math

    import numpy as np
    from UnbinnedAnalysis import UnbinnedAnalysis

    from .likelihood import robust_fit
    work = Path(work)
    emin, emax = float(an['emin_mev']), float(an['emax_mev'])
    e0 = float(np.sqrt(emin * min(emax, 10 * emin)))
    if abs(gamma + 1) > 1e-6:
        k0 = integral * (gamma + 1) * e0 ** gamma / (emax ** (gamma + 1) - emin ** (gamma + 1))
    else:
        k0 = integral / (e0 * np.log(emax / emin))
    out_models = {}
    hp = float(highest_photon_MeV)
    # Multi-start for the curved models (PI, 6 Dec 2026; cluster lessons S1-10/S1-15): their likelihood can have
    # separate minima in the curvature energy, so each is fitted from N_STARTS log-spaced starts of that energy across
    # the band (inside its bounds) and the best converged -lnL is kept (ties by start order). Every start is recorded.
    cut_starts = [float(x) for x in np.geomspace(2.0 * emin, min(max(3.0 * hp, 4.0 * emin), 9.0 * emax), N_STARTS)]
    # BrokenPowerLaw2 starts must lie inside its break bounds [1.2 E_min, 0.5 E_max] (v1.0.1; code review of 7 Dec 2026,
    # finding 1.3): the start interval below is unchanged for any band with E_max > 3.33 E_min (the default band gives
    # the same starts as v1.0.0); a narrower band has no admissible start interval, and BPL is skipped with the reason.
    b_lo, b_hi = 1.5 * emin, min(max(hp, 3.0 * emin), 0.45 * emax)
    brk_starts = [float(x) for x in np.geomspace(b_lo, b_hi, N_STARTS)] if b_hi > b_lo * (1 + 1e-9) else []
    plan = [('PL', [(None, None)]),
            ('PLEC', [(ec, _plec_xml(k0, max(gamma + 0.5, -5.5), e0, ec, emin, emax)) for ec in cut_starts]),
            ('BPL', [(eb, _bpl_xml(integral, gamma, eb, emin, emax)) for eb in brk_starts])]
    for label, starts in plan:
        if not starts:
            out_models[label] = dict(status='skipped', error=f'no admissible start of the break energy: the band '
                                     f'{emin:g}-{emax:g} MeV is too narrow for BrokenPowerLaw2 (starts need '
                                     f'E_max > 3.33 E_min)', starts=[])
            continue
        tried = []
        best = None
        for i, (e_start, spec) in enumerate(starts):
            xml = work / (f'model_{label}.xml' if e_start is None else f'model_{label}_s{i}.xml')
            xml.write_text(base_xml if spec is None else _swap_spectrum(base_xml, spec))
            entry = dict(start=i, start_energy_MeV=e_start)
            # Everything a start produces is inside one exception boundary, and its -lnL must be finite (v1.0.1; code
            # review of 7 Dec 2026, finding 1.3): a failed or non-finite start is recorded and never fatal, and it can
            # never be chosen over a later valid start.
            try:
                like = UnbinnedAnalysis(obs, str(xml), optimizer='Minuit')
                apply_priors(like, an)                    # the same nuisance priors as the main fit
                neg, fitrec = robust_fit(like)            # the retry ladder of the window fits (PI, 2 Dec 2026)
                neg, fitrec = polish_newminuit(like, neg, fitrec)
                if neg is None or not math.isfinite(float(neg)):
                    raise RuntimeError(f'non-finite -lnL ({neg})')
                spec_f = like['GRB'].funcs['Spectrum']
                pars = {}
                for pn in spec_f.paramNames:
                    par = spec_f.getParam(pn)
                    if par.isFree():
                        lo, hi = par.getBounds()
                        v = par.getValue()
                        # indices: within 2% of their allowed range; energies/normalisations: within 1% of the limit
                        near = (lambda b: abs(v - b) <= 0.02 * (hi - lo)) if pn.startswith('Index') else \
                               (lambda b: abs(v - b) <= 0.01 * max(abs(b), 1e-12))
                        pars[pn] = dict(value=v * par.getScale(), error=par.error() * abs(par.getScale()),
                                        bounds=[lo * par.getScale(), hi * par.getScale()],
                                        at_bound=bool(near(lo) or near(hi)))
                rec = dict(status='ok', logL=-float(neg), optimizer=fitrec['optimizer'],
                           optimizer_attempts=fitrec['attempts'], polish=fitrec.get('polish'), n_free_grb=len(pars),
                           parameters=pars, photon_flux=float(like.flux('GRB', emin, emax)),
                           energy_flux_erg=float(like.energyFlux('GRB', emin, emax)) * 1.602176634e-6)
            except Exception as exc:                      # a failed start is recorded, never fatal
                entry.update(status='failed', error=str(exc)[:300])
                tried.append(entry)
                continue
            entry.update(status='ok', logL=rec['logL'], optimizer=fitrec['optimizer'],
                         polish_kept=bool((fitrec.get('polish') or {}).get('kept')))
            tried.append(entry)
            if best is None or rec['logL'] > best[1]['logL'] + 1e-6:   # strictly better; ties keep the earlier start
                best = (i, rec)
        if best is None:
            out_models[label] = dict(status='failed', error='; '.join(f"start {x['start']}: {x.get('error', '')}"
                                                                      for x in tried)[:400], starts=tried)
        else:
            rec = best[1]
            if starts[0][0] is not None:
                rec.update(starts=tried, chosen_start=best[0], n_starts=len(starts))
            out_models[label] = rec
    return out_models


def refit_window(req, out, name):
    from UnbinnedAnalysis import UnbinnedObs
    out = Path(out).resolve()
    d = json.loads((out / 'fits' / f'{name}.json').read_text())
    res_path = out / 'fits' / f'{name}_spectra.json'
    an = req['analysis']
    work = Path(d['workdir'])
    os.chdir(work)
    summ = json.loads((out / 'prepare' / 'prepare_summary.json').read_text())
    irf = summ['irf']
    ft2 = str(Path(summ['ft2_path']).resolve())
    base_xml = Path(d['best_xml']).read_text()
    # the same exposure as the main fit: direct FT2 integration (expCube=None) or the livetime cube
    obs = UnbinnedObs(d['event_file'], ft2, expMap=d['exposure_map'],
                      expCube=None if an['exposure'] == 'direct' else d['livetime_cube'], irfs=irf)
    out_models = fit_models(obs, base_xml, float(d['index']), float(d['photon_flux']),
                            float(d['highest_photon_energy_MeV']), an, work)
    best, why = choose_model(out_models)
    result = dict(window=name, made_utc=utc_now(), models=out_models, preferred=best, preferred_reason=why,
                  rule='a model is valid if its fit converged with finite errors and no parameter at a fit limit; an '
                       'alternative is preferred if valid and Delta AIC > 2 against a valid PL (penalty = extra free '
                       'parameters actually fitted); preferred is null when the PL baseline is not valid',
                  preference_note='Delta AIC > 2 is a model preference, not a detection of curvature; '
                                  'TS_curv_nominal_sigma assumes Wilks and is not calibrated',
                  cutoff_MeV=out_models.get('PLEC', {}).get('parameters', {}).get('Cutoff'))
    write_json(res_path, result)
    ts_c = out_models.get('PLEC', {}).get('TS_curv')
    print(f"{name}: preferred {best}; TS_curv(PLEC) = {ts_c if ts_c is None else round(ts_c, 1)}")
    return 0


def run(req, out, jobs=4, ts_min=25.0, n_min=15):
    out = Path(out).resolve()
    from .likelihood import helper_windows
    parents = helper_windows(out) - {'INT'}
    names = []
    for f in sorted((out / 'fits').glob('*.json')):
        if f.stem.endswith('_spectra') or f.stem in parents:
            continue
        d = json.loads(f.read_text())
        if (d.get('status') == 'ok' and (d.get('TS') or 0) >= ts_min and (d.get('Npred') or 0) >= n_min
                and d.get('workdir') and not (out / 'fits' / f'{f.stem}_spectra.json').exists()):
            names.append(f.stem)
    print(f'spectra: {len(names)} windows to refit (TS >= {ts_min:g}, N_pred >= {n_min}), {jobs} at a time')
    (out / 'logs').mkdir(exist_ok=True)
    running, queue, failed = [], list(names), []
    while queue or running:
        while queue and len(running) < jobs:
            n = queue.pop(0)
            log = open(out / 'logs' / f'spectra_{n}.log', 'w')
            p = subprocess.Popen([sys.executable, '-B', '-u', '-m', 'agenticlat', 'spectra', '--request', req['_path'],
                                  '--out', str(out), '--window', n], stdout=log, stderr=subprocess.STDOUT)
            running.append((n, p, log))
        time.sleep(1)
        for item in list(running):
            n, p, log = item
            if p.poll() is not None:
                log.close()
                running.remove(item)
                tail = (out / 'logs' / f'spectra_{n}.log').read_text().strip().splitlines()[-1:]
                print(tail[0] if tail else f'{n}: no output')
                if p.returncode:
                    failed.append(n)
    if failed:
        print(f"spectra: failed for {', '.join(failed)}")
    return 1 if failed else 0

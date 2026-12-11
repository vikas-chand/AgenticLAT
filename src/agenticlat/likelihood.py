"""fit: unbinned likelihood in one time window (PowerLaw2 source + diffuse + frozen field).

Provenance: the PI's earlier single-burst analysis (fit_window.py), itself from
an earlier single-burst analysis (fit_lat_bin.py) and LATBright GRB 260226A s01j. Kept unchanged:
- the gtburst LATData chain and its native Minuit optimiser;
- a livetime cube per window from an FT2 subset of +-300 s (gtltcube zmax=180, because the
  zenith cut is already applied to the good time intervals by gtmktime roicut=yes; with roicut off — limb mode —
  the cube takes the photons' zenith cut instead, zmax = analysis.zmax_deg);
- the printer replaced, so TS is not ceil()-ed and fields are not rounded;
- Fermitools 95% upper limits with the index fixed at -2: the profile likelihood of UpperLimits.UpperLimit.compute
  (-2 Delta lnL = 2.71) as the reported value, the Bayesian UpperLimits.bayesianUL (IntegralUpperLimit for zero
  events) beside it (`upper_limits`; PI, 5 Dec 2026);
- direct gtsrcprob with an assert that the GRB column exists and is finite (LATData's own
  computeProbability writes nothing in this env: catalogue lesson, LATBright memory).
Changed: energy band, ROI, class, galactic-template choice, TS threshold and UL level come
from the request; bound warnings and the window identity are recorded; one JSON per window.
"""
import hashlib
import json
import math
import os
import shutil
import subprocess
import time
import traceback
import uuid
from pathlib import Path

from .util import MEV_ERG, clean, code_sha256, fermitools_versions, sha256, utc_now, write_json


def _xml_model(path, ra, dec, emin, emax, gal, iso, irf_name, galactic, diffuse='free'):
    # free: both normalisations fitted; fixed: both frozen at 1; galactic_fixed: Galactic frozen at 1, isotropic
    # fitted (the LAT GRB catalogue convention, 2013ApJS..209...11A Sect. 3.2)
    fg = '1' if diffuse == 'free' else '0'
    fi = '0' if diffuse == 'fixed' else '1'      # 'isotropic_prior': as galactic_fixed, plus a 15% prior on the isotropic
    gal_block = '' if galactic == 'none' else f'''
  <source name="GalacticTemplate" type="DiffuseSource">
    <spectrum type="ConstantValue">
      <parameter free="{fg}" max="1.3" min="0.7" name="Value" scale="1" value="1"/>
    </spectrum>
    <spatialModel file="{gal}" type="MapCubeFunction">
      <parameter free="0" max="1000" min="0.001" name="Normalization" scale="1" value="1"/>
    </spatialModel>
  </source>'''
    path.write_text(f'''<?xml version="1.0" ?>
<source_library title="source library">
  <source name="GRB" type="PointSource">
    <spectrum type="PowerLaw2">
      <parameter name="Integral" free="1" value="0.01" scale="0.001" min="0" max="1000"/>
      <parameter name="Index" free="1" value="-2" scale="1" min="-6" max="0.01"/>
      <parameter name="LowerLimit" free="0" value="{emin}" scale="1" min="20" max="200000"/>
      <parameter name="UpperLimit" free="0" value="{emax}" scale="1" min="20" max="500000"/>
    </spectrum>
    <spatialModel type="SkyDirFunction">
      <parameter free="0" max="360" min="-360" name="RA" scale="1" value="{ra}"/>
      <parameter free="0" max="90" min="-90" name="DEC" scale="1" value="{dec}"/>
    </spatialModel>
  </source>{gal_block}
  <source name="IsotropicTemplate" type="DiffuseSource">
    <spectrum file="{iso}" type="FileFunction">
      <parameter free="{fi}" max="10" min="0.1" name="Normalization" scale="1" value="1"/>
    </spectrum>
    <spatialModel type="ConstantValue">
      <parameter free="0" max="10" min="0" name="Value" scale="1" value="1"/>
    </spatialModel>
  </source>
</source_library>
<!-- OBJECT=GRB -->
<!-- RA={ra} -->
<!-- DEC={dec} -->
<!-- IRF={irf_name} -->
''')


def _append_catalog(model, catalog_xml):
    import xml.etree.ElementTree as ET
    if not catalog_xml:
        return 0
    catalog = ET.parse(catalog_xml).getroot()
    blocks = [ET.tostring(src, encoding='unicode') for src in catalog.findall('source')]
    text = model.read_text()   # keep GtBurst's OBJECT/RA/DEC/IRF comments
    model.write_text(text.replace('</source_library>', '\n'.join(blocks) + '\n</source_library>'))
    return len(blocks)


def _fit(req, row, work, summary):
    import numpy as np
    from astropy.io import fits
    from GtBurst.dataHandling import LATData
    from GtBurst.IRFS import IRFS
    from LikelihoodState import LikelihoodState

    ev, an = req['event'], req['analysis']
    T0, RA, DEC = float(ev['t0_met']), float(ev['ra_deg']), float(ev['dec_deg'])
    EMIN, EMAX = float(an['emin_mev']), float(an['emax_mev'])
    TSMIN, CL, ULIDX = float(an['ts_detect']), float(an['ul_cl']), float(an['ul_index'])
    is_helper = row['name'] in helper_windows(Path(work).resolve().parent.parent)   # INT and probability parents
    for d in ['pfiles', 'mplconfig', 'gtburst_data']:
        (work / d).mkdir()
    os.environ.update(PFILES=f"{work / 'pfiles'};{os.environ['FERMI_DIR']}/syspfiles",
                      MPLCONFIGDIR=str(work / 'mplconfig'), GTBURST_DATA=str(work / 'gtburst_data'),
                      GTBURST_NCPUS='1', MPLBACKEND='Agg')
    # prepare_summary.json may hold paths relative to the launch folder: pin them before chdir
    summary = dict(summary, ft2_path=str(Path(summary['ft2_path']).resolve()),
                   selected=dict(summary['selected'], path=str(Path(summary['selected']['path']).resolve())),
                   catalog=dict(summary['catalog'], path=str(Path(summary['catalog']['path']).resolve())
                                if summary['catalog'].get('path') else None))
    os.chdir(work)
    irf = IRFS[an['irf_key']]
    assert irf.name == summary['irf'] and int(irf.evclass) == int(summary['evclass'])
    sel = summary['selected']
    assert sha256(sel['path']) == sel['sha256'], 'selected event file changed since prepare'
    local = work / 'ft1.fit'
    shutil.copy2(sel['path'], local)
    # LATData reads only trigger metadata from its rspFile here; the unbinned likelihood
    # uses the CALDB IRF and the exposure, not a spectral response.
    with fits.open(local, mode='update') as h:
        for ext in h:
            ext.header['TRIGTIME'] = T0
            ext.header['UREFTIME'] = T0
            ext.header['RA_OBJ'] = RA
            ext.header['DEC_OBJ'] = DEC
        h.flush()

    class RetainingLATData(LATData):
        def makeLivetimeCube(self):
            self.getCuts()
            temp = work / 'ft2_ltcube_subset.fits'
            shutil.copy2(self.ft2File, temp)
            m = float(an['ft2_margin_s'])
            with fits.open(temp, mode='update') as h:
                s = h['SC_DATA'].data
                keep = (s['START'] > self.tmin - m) & (s['STOP'] < self.tmax + m)
                h['SC_DATA'].data = s[keep]
                h['SC_DATA'].header['TSTART'] = self.tmin - m
                h['SC_DATA'].header['TSTOP'] = self.tmax + m
                h.flush()
            params = dict(evfile=self.eventFile, scfile=str(temp), outfile=f'{self.rootName}_ltcube.fit',
                          dcostheta=.025, binsz=1, phibins=1, clobber='no',
                          zmax=180 if an.get('roicut', True) else float(an['zmax_deg']))
            for k, v in params.items():
                self.gtltcube[k] = v
            self.gtltcube.run()
            self.livetimeCube = params['outfile']

        def _doLikelihood(self, xmlmodel, tsmin, emin, emax, clul=.95):
            if an['exposure'] == 'direct':
                # point-source exposure by direct FT2 integration (expCube=None), as in the final fits of the PI's
                # earlier single-burst analysis (refit_direct.py); diffuse sources keep the exposure map
                import UnbinnedAnalysis as UA
                self.obs = UA.UnbinnedObs(self.eventFile, self.ft2File, expMap=self.exposureMap, expCube=None,
                                          irfs=self.irf)
                self.like1 = UA.UnbinnedAnalysis(self.obs, xmlmodel, optimizer='Minuit')
            like, _, _ = self.setup_likelihood_object(self.like1, xmlmodel)
            if an['diffuse'] == 'isotropic_prior':
                # isotropic normalisation fitted with a Gaussian prior (mean 1, sigma 0.15), Galactic fixed at 1. After
                # the 1st LAT GRB catalog (2013ApJS..209...11A Sect. 3.2), which puts this prior on the BKGE background
                # estimate, not on the standard isotropic template (BKGE is not in the public Fermitools)
                ii = like.par_index('IsotropicTemplate', 'Normalization')
                like[ii].addGaussianPrior(*ISO_PRIOR)
            self.like1 = like
            n = int(like.total_nobs())
            flux0 = float(like.flux('GRB', EMIN, EMAX))
            response = float(like.NpredValue('GRB')) / flux0
            self.source_response_cm2_s = response
            if not np.isfinite(response) or response <= 0:
                return dict(status='no_source_exposure', TS=None, reason='nonpositive source response')
            warnings, covariance = [], True
            start = LikelihoodState(like)
            index_par = like['GRB'].funcs['Spectrum'].getParam('Index')
            zero_flux = fitrec = None
            try:
                neglog, fitrec = robust_fit(like, ladder=n != 0)
            except RuntimeError as exc:
                if n != 0 and not (isinstance(exc, FitFailed) and index_par.isFree() and source_at_zero(like)):
                    raise
                zero_flux = exc if n != 0 else None
            if zero_flux is not None:
                first = list(zero_flux.attempts)
                neglog, fitrec = fit_zero_flux(like, start, ULIDX)
                fitrec = dict(fitrec, attempts_index_free=first)
                warnings.append(f'the burst flux is zero in this window: no optimiser converged with a free index, refitted '
                                f'with the index fixed at {ULIDX:g}')
            elif fitrec is None:                               # zero events and no converged fit
                like.optimize(verbosity=0)
                covariance = False
                neglog = float(like())
                fitrec = dict(optimizer='Minuit (optimize only)', return_code=int(like.optObject.getRetCode()),
                              attempts=[])
                if fitrec['return_code'] != 0:                 # unchanged zero-event rule
                    raise RuntimeError(f"optimiser returned {fitrec['return_code']}")
                warnings.append('zero events: optimiser-only fallback; no symmetric errors')
            code = fitrec['return_code']
            if fitrec['optimizer'] != 'Minuit' and covariance:
                warnings.append(f"fit: Minuit did not converge; converged with {fitrec['optimizer']}")
            iso_i = like.par_index('IsotropicTemplate', 'Normalization') if 'IsotropicTemplate' in like.sourceNames() \
                else None
            if iso_i is None:
                ts_background = 'no isotropic template'
            elif an['diffuse'] == 'isotropic_prior':
                ts_background = f'isotropic normalisation with a Gaussian prior {ISO_PRIOR}'
            elif like[iso_i].isFree():
                ts_background = 'isotropic normalisation free within [{:g}, {:g}] (gtburst bounds)'.format(
                    *like[iso_i].getBounds())
            else:
                ts_background = 'isotropic normalisation fixed'
            best_xml = work / 'model_best.xml'
            like.writeXml(str(best_xml))
            best = LikelihoodState(like)
            params = []
            for src in like.sourceNames():
                for par in like.freePars(src):
                    lo, hi = par.getBounds()
                    v = par.getValue()
                    if abs(v - lo) <= 1e-3 * max(abs(lo), 1e-12) or abs(v - hi) <= 1e-3 * max(abs(hi), 1e-12):
                        warnings.append(f'{src}.{par.getName()} at bound: {v:g} in [{lo:g},{hi:g}]')
                    params.append(dict(source=src, name=par.getName(), value=v, scale=par.getScale(),
                                       error=par.error() if covariance else None, bounds=[lo, hi]))
            index = like['GRB'].funcs['Spectrum'].getParam('Index')

            def error(fn):
                if not covariance:
                    return None
                try:
                    return float(fn())
                except RuntimeError as exc:
                    warnings.append(str(exc))
                    return None

            out = dict(status='ok', optimizer=fitrec['optimizer'], optimizer_return_code=code,
                       fit_attempts=fitrec['attempts'], index_fixed_zero_flux=zero_flux is not None,
                       fit_attempts_index_free=fitrec.get('attempts_index_free'),
                       covariance_available=covariance, negative_log_likelihood=neglog,
                       photon_flux=float(like.flux('GRB', EMIN, EMAX)),
                       photon_flux_err=error(lambda: like.fluxError('GRB', EMIN, EMAX)),
                       energy_flux=float(like.energyFlux('GRB', EMIN, EMAX)) * MEV_ERG,
                       energy_flux_err=error(lambda: like.energyFluxError('GRB', EMIN, EMAX) * MEV_ERG),
                       index=float(index.getValue() * index.getScale()),
                       index_err=float(index.error() * abs(index.getScale())) if covariance and index.isFree() else None,
                       Npred=float(like.NpredValue('GRB')), photon_flux_ul=None, energy_flux_ul=None,
                       source_response_best_cm2_s=float(like.NpredValue('GRB')) / float(like.flux('GRB', EMIN, EMAX))
                       if float(like.flux('GRB', EMIN, EMAX)) > 0 else None,
                       point_source_exposure='direct FT2 integration (expCube=None)' if an['exposure'] == 'direct'
                       else 'livetime cube (gtltcube)',
                       parameters=params, warnings=warnings, best_xml=str(best_xml))
            ts, null = explicit_ts(like, 'GRB')
            best.restore()
            out['null_fit'] = null
            if null['status'] != 'ok':
                return dict(status='null_fit_failed', TS=None, TS_raw=float(ts), null_fit=null,
                            reason=f"null-model fit did not converge (return code {null['return_code']}, "
                                   f"{null['attempts']} attempts); TS not published")
            if null['nuisance_at_bound']:
                warnings.append('null fit: ' + ', '.join(null['nuisance_at_bound']) + ' at a bound')
            out['TS_raw'] = ts
            out['TS'] = max(0., ts)
            out['TS_background'] = ts_background
            out['is_upper_limit'] = bool(ts < TSMIN)
            # second TS with the isotropic normalisation constrained (PI decision 30 Nov 2026); reported, not used
            # for the detection decision
            if an['diffuse'] in ('fixed', 'isotropic_prior') or iso_i is None:
                tsc, crec = ts, dict(status=f"same as TS ({ts_background})")
            else:
                tsc, crec = constrained_ts(like, 'GRB')
                best.restore()
                if crec['status'] != 'ok':
                    warnings.append(f"background-constrained TS: {crec['status']} {crec.get('error', '')}".strip())
            out['TS_bkg_constrained'] = None if tsc is None else max(0., tsc)
            out['bkg_constrained'] = crec
            out['detection_depends_on_background'] = None if tsc is None else bool((ts >= TSMIN) != (tsc >= TSMIN))
            if not is_helper:                      # light-curve windows only: the decay fit sums these profiles
                try:
                    out['flux_profile'] = flux_profile(like, out['photon_flux'], out['photon_flux_err'], response,
                                                       ULIDX if ts < TSMIN else None, neglog_best=neglog, ts=ts,
                                                       best_state=best)
                except Exception as exc:
                    out['flux_profile'] = dict(status='failed', reason=repr(exc)[:300])
                finally:
                    best.restore()
                if out['flux_profile']['status'] != 'ok':
                    warnings.append(f"flux profile: {out['flux_profile']['reason']}")
            if ts < TSMIN:
                try:
                    fields, ulwarn = upper_limits(like, n, EMIN, EMAX, CL, ULIDX, response,
                                                  flux_prof=out.get('flux_profile'))
                    out.update(fields)
                    warnings.extend(ulwarn)
                except Exception as exc:
                    out.update(status='upper_limit_failed', UL_error=repr(exc))
                finally:
                    best.restore()
            return out

    ld = RetainingLATData(str(local), str(local), summary['ft2_path'])
    ld.trigTime = T0
    # Quality and ROI-zenith GTIs come from prepare (gtmktime); gtselect intersects them here.
    ld.performStandardCut(ra=RA, dec=DEC, rad=float(an['roi_deg']), irf=an['irf_key'],
                          tstart=float(row['tstart_s']), tstop=float(row['tstop_s']), emin=EMIN, emax=EMAX,
                          zenithCut=float(an['zmax_deg']), gtmktime=False, strategy='time', evtype=int(an['evtype']))
    with fits.open(ld.eventFile, mode='update') as h:
        h[0].header['_ROI_RA'] = repr(RA)
        h[0].header['_ROI_DEC'] = repr(DEC)
        h.flush()
        evd = h['EVENTS'].data.copy()
        gti = [(float(a) - T0, float(b) - T0) for a, b in zip(h['GTI'].data['START'], h['GTI'].data['STOP'])]
        assert len(evd) == int(row['n_events']), ('event count differs from prepare', len(evd), row['n_events'])
        assert abs(sum(b - a for a, b in gti) - float(row['good_time_s'])) < 1e-5, 'good time differs from prepare'
        assert any(h['EVENTS'].header[k] == f"BIT_MASK(EVENT_CLASS,{int(summary['evclass'])},P8R3)"
                   for k in h['EVENTS'].header if k.startswith('DSTYP')), 'event class cut missing'
    from .data import diffuse_templates
    gal, iso = diffuse_templates(irf)
    assert iso.is_file() and (an['galactic'] == 'none' or gal.is_file())
    model = work / 'model_in.xml'
    _xml_model(model, RA, DEC, EMIN, EMAX, gal, iso, irf.name, an['galactic'], an['diffuse'])
    n_field = _append_catalog(model, summary['catalog']['path'])
    result = ld.doUnbinnedLikelihoodAnalysis(str(model), tsmin=TSMIN, emin=EMIN, emax=EMAX, clul=CL)
    result.update(n_events=len(evd), gti_segments_s=gti, good_time_s=sum(b - a for a, b in gti),
                  source_response_cm2_s=getattr(ld, 'source_response_cm2_s', None),
                  highest_photon_energy_MeV=float(evd['ENERGY'].max()) if len(evd) else None,
                  energy_band_MeV=[EMIN, EMAX], TS_UL_threshold=TSMIN, n_field_sources=n_field,
                  galactic_template=None if an['galactic'] == 'none' else dict(path=str(gal), sha256=sha256(gal)),
                  isotropic_template=dict(path=str(iso), sha256=sha256(iso)),
                  index_convention='dN/dE proportional to E**index (negative index)',
                  event_file=str(Path(ld.eventFile).resolve()), livetime_cube=str(Path(ld.livetimeCube).resolve()),
                  exposure_map=str(Path(ld.exposureMap).resolve()))
    if result.get('status') == 'ok':
        prob = work / 'probabilities.fits'
        subprocess.run(['gtsrcprob', f'evfile={ld.eventFile}', f"scfile={summary['ft2_path']}", f'outfile={prob}',
                        f"srcmdl={work / 'model_best.xml'}", f'irfs={irf.name}', f"evtype={int(an['evtype'])}",
                        'clobber=no'], check=True)
        with fits.open(prob) as hh:
            assert 'GRB' in hh['EVENTS'].columns.names, 'gtsrcprob silently omitted probabilities'
            assert np.all(np.isfinite(hh['EVENTS'].data['GRB']))
            result['n_photons_P_gt_0p9'] = int(np.sum(hh['EVENTS'].data['GRB'] > 0.9))
        result['probability_file'] = str(prob)
    return result


ACCEPTED = ('ok', 'no_source_exposure', 'upper_limit_failed', 'no_exposure')


def window_identity(req, row, summary):
    """Everything a window result depends on: the package code, the Fermitools packages (with their IRF and template
    data), the request file, resolved settings, the input files hashed by check-data (FT1, FT2, catalogue, diffuse
    templates), the window and the selected events. Used for fresh and cached results alike, so a changed default,
    module or input file never reuses an old result (2nd referee report, 1.3)."""
    inputs = sorted(map(list, summary.get('inputs_sha256') or []))
    return dict(engine_sha256=sha256(__file__), code_sha256=code_sha256(), fermitools=fermitools_versions(),
                request_sha256=req['_sha256'], row=row,
                analysis_sha256=hashlib.sha256(json.dumps(req['analysis'], sort_keys=True, default=str)
                                               .encode()).hexdigest(),
                inputs_sha256=hashlib.sha256(json.dumps(inputs).encode()).hexdigest(),
                selected_sha256=summary['selected']['sha256'])


def cached_ok(req, out, name, summary):
    """(True, '') if fits/<name>.json exists with this request's identity and an accepted status, else (False, why)."""
    f = Path(out) / 'fits' / f'{name}.json'
    if not f.exists():
        return False, 'missing'
    d = json.loads(f.read_text())
    rows = [r for r in all_windows(out, summary) if r['name'] == name]
    if len(rows) != 1 or d.get('identity') != window_identity(req, rows[0], summary):
        return False, 'identity differs (code, Fermitools, request, settings, input files, window or events changed)'
    if d.get('status') not in ACCEPTED:
        return False, f"status {d.get('status')}"
    return True, ''


def all_windows(out, summary):
    """Prepared windows plus any automatic bins written by the `bin` step."""
    rows = list(summary['windows'])
    for fname in ('parents.json', 'binning.json'):
        b = Path(out) / 'prepare' / fname
        if b.exists():
            rows += json.loads(b.read_text())['windows']
    return rows


def lightcurve_names(out):
    """Windows that are light-curve points (explicit windows or automatic bins), without INT and parents."""
    summary = json.loads((Path(out) / 'prepare' / 'prepare_summary.json').read_text())
    helpers = helper_windows(out)
    names = [r['name'] for r in all_windows(out, summary) if r['name'] not in helpers]
    return names or [r['name'] for r in summary['windows']]


def helper_windows(out):
    """Names of windows that are not light-curve points: INT and the probability parents."""
    names = {'INT'}
    p = Path(out) / 'prepare' / 'parents.json'
    if p.exists():
        names |= {r['name'] for r in json.loads(p.read_text())['windows']}
    return names


# Gaussian prior on the isotropic template normalisation. Modelled on the 1st LAT GRB catalog (2013ApJS..209...11A
# Sect. 3.2), which applies a ~15% prior to its BKGE background estimate (accurate to ~10-15% for a given ROI and time)
# and leaves the standard isotropic template free; BKGE is not in the public Fermitools. Catalog-inspired, not the
# catalog's method.
ISO_PRIOR = (1.0, 0.15)
FALLBACKS = (('NewMinuit', None), ('NewMinuit', 'DRMNFB'))   # (optimizer, pre-optimizer) after Minuit fails


class FitFailed(RuntimeError):
    """No step of the retry ladder converged. .attempts lists each step tried (optimizer, return code or error), for
    the issue report (summary.json issues)."""

    def __init__(self, msg, attempts):
        super().__init__(msg)
        self.attempts = attempts


def robust_fit(like, ladder=True, covar=True, tol=None):
    """Fit with Minuit, as gtburst does. If Minuit raises or returns a nonzero code (PI decision 30 Nov 2026), restart
    from the same initial values with NewMinuit; if that fails too, pre-optimise with DRMNFB and finish with NewMinuit.
    A fit counts as converged only with return code 0 (FSSC Python likelihood tutorial: "If you get anything other
    than '0' here, than NewMinuit didn't converge"). Used by the window fits, the spectral refits and the localisation
    (PI, 2 Dec 2026). Returns (-logL, record); raises RuntimeError if no step converges."""
    from LikelihoodState import LikelihoodState
    if hasattr(like, 'freePars') and not sum(len(like.freePars(s)) for s in like.sourceNames()):
        # nothing to fit (e.g. the localisation's null model with both diffuse templates fixed): evaluate only.
        # Minuit segfaults on a model without free parameters (found by the agent benchmark, case F13).
        return float(like()), dict(optimizer='none (no free parameters)', return_code=0, attempts=[])
    start = LikelihoodState(like)
    tried = []
    kw = {} if tol is None else dict(tol=tol)
    for opt, pre in (('Minuit', None),) + (FALLBACKS if ladder else ()):
        label = opt if pre is None else f'{pre}+{opt}'
        if tried:
            start.restore()
        try:
            if pre:
                like.optimize(verbosity=0, optimizer=pre)
            neglog = float(like.fit(verbosity=0, covar=covar, optimizer=opt, **kw))
            code = int(like.optObject.getRetCode())
        except RuntimeError as exc:
            tried.append(dict(optimizer=label, error=str(exc)[:200]))
            continue
        tried.append(dict(optimizer=label, return_code=code))
        if code == 0:
            return neglog, dict(optimizer=label, return_code=0, attempts=tried)
    raise FitFailed('no optimiser converged: ' + '; '.join(
        f"{t['optimizer']} {'code ' + str(t['return_code']) if 'return_code' in t else t['error']}" for t in tried),
        tried)


def source_at_zero(like, src='GRB', par='Integral'):
    """True when the source normalisation sits at its lower bound: the window holds no flux of the source, and its index
    is unconstrained."""
    p = like[like.par_index(src, par)]
    lo = p.getBounds()[0]
    return bool(p.getValue() - lo <= 1e-5)               # scaled units; the fits start at 0.01


def fit_zero_flux(like, start, ul_index, src='GRB'):
    """After every optimiser failed with the source flux at zero: the photon index has no effect on the likelihood there, so
    the error matrix is singular and no optimiser returns code 0. Refit from the start values with the index fixed at
    ul_index, the convention of the upper limits (campaign: 41 parent windows of 37 bursts, 11 Dec 2026). Same ladder, code
    0 only. Returns (-logL, record)."""
    start.restore()
    i = like.par_index(src, 'Index')
    like[i].setValue(ul_index)
    like[i].setFree(False)
    like.syncSrcParams(src)
    return robust_fit(like)


PROFILE_POINTS = 21


def _ul_delta(cl):
    """-2 Delta lnL of a one-sided upper limit at confidence cl (2.706 for 95%)."""
    from scipy.stats import chi2
    return float(chi2.ppf(2 * cl - 1, 1))


def _ul_delta_loglike(cl):
    """`delta` of UpperLimits.UpperLimit.compute (a rise of -lnL): the one-sided chi2_1 quantile at 2 cl - 1 to two
    decimals, halved. That is 2.71/2 for 95%, the module's own default (-2 Delta lnL = 2.71)."""
    return round(_ul_delta(cl), 2) / 2.0


def _energy_flux_factor(emin, emax, index):
    """<E> of a power law dN/dE ~ E**index in [emin, emax] (MeV): energy flux = photon flux x this."""
    if abs(index + 2) < 1e-9:
        return emin * emax / (emax - emin) * math.log(emax / emin)
    g = index
    return (g + 1) / (g + 2) * (emax ** (g + 2) - emin ** (g + 2)) / (emax ** (g + 1) - emin ** (g + 1))


UL_TOOL = 'pyLikelihood UpperLimits.UpperLimit.compute'


def fermitools_profile_ul(like, src, emin, emax, cl, step_flux):
    """Profile-likelihood upper limit from the Fermitools UpperLimits module:
    UpperLimits.UpperLimits(like)[src].compute(emin, emax, delta). compute fixes the source normalisation at a series of
    values above its best fit, refits every other free parameter at each one (like.optimize), and interpolates the
    photon flux in [emin, emax] where -lnL has risen by delta above the best fit. delta = 2.71/2 for 95%
    (_ul_delta_loglike). compute starts its scan from the normalisation's error. Where that error is zero or not finite
    (a fit without covariance, or a normalisation at zero), the scan never moves, so the error is set to step_flux
    (a photon flux, about one predicted photon) in the parameter's units first. Returns (photon flux UL, record);
    raises if compute fails or returns a value that is not positive."""
    import numpy as np
    import UpperLimits
    delta = _ul_delta_loglike(cl)
    ulobj = UpperLimits.UpperLimits(like)[src]
    par = like[ulobj.indx]
    err = par.error()
    seeded = None
    if not (np.isfinite(err) and err > 0):
        seeded = float(step_flux) / par.getScale()
        par.setError(seeded)
    ul, norm_at_ul = ulobj.compute(emin=emin, emax=emax, delta=delta, verbosity=0)
    ul = float(ul)
    if not np.isfinite(ul) or ul <= 0:
        raise RuntimeError(f'UpperLimits.compute returned {ul}')
    rec = dict(tool=UL_TOOL, call=f'compute(emin={emin:g}, emax={emax:g}, delta={delta:g}, verbosity=0)',
               delta_loglike=delta, minus2_delta_loglike=2 * delta, norm_at_ul=float(norm_at_ul),
               scan_step_seeded=seeded)
    res = (getattr(ulobj, 'results', None) or [None])[-1]
    if res is not None:
        rec.update(profile_flux=[float(x) for x in res.fluxes], profile_dloglike=[float(x) for x in res.dlogLike])
    return ul, rec


def upper_limits(like, n_events, emin, emax, cl, ul_index, response, flux_prof=None, src='GRB'):
    """Upper limits of a window below the TS threshold. The GRB photon index is fixed at ul_index (-2), and every other
    free parameter (the isotropic normalisation) is refitted. Photon flux in the analysis band (PowerLaw2 Integral).
    - Primary, photon_flux_ul: the Fermitools profile likelihood, fermitools_profile_ul (UpperLimits.UpperLimit.compute,
      -2 Delta lnL = 2.71 for 95%). This follows the 2nd LAT GRB catalogue (2019ApJ...878...52A Sect. 3.6: "in case of
      a TS-value <10, we calculate the flux upper limit (95%) by profiling the likelihood function"). PI decisions,
      5 Dec 2026: the profile limit, from the existing tool.
    - Second, photon_flux_ul_bayes: the Fermitools Bayesian limit, UpperLimits.UpperLimit.bayesianUL, or
      IntegralUpperLimit.calc_int for a window with no events (unchanged).
    If compute fails, the Bayesian value becomes the primary, with a warning. If both fail: RuntimeError.
    The engine's own profile grid (flux_profile, kept for the decay fit) gives a cross-check,
    photon_flux_ul_profile_grid. Returns (fields of the window result, warnings); the caller restores the fit state."""
    import numpy as np
    from LikelihoodState import LikelihoodState
    warnings = []
    fields = dict(UL_index=ul_index, UL_confidence=cl)
    p = like[src].funcs['Spectrum'].getParam('Index')
    p.setValue(ul_index)
    p.setFree(False)
    like.syncSrcParams(src)
    bayes, bayes_err = None, None
    if n_events == 0:
        norm = like.normPar(src)
        norm.setScale(1. / response)
        norm.setBounds(0., 1e6)
        norm.setValue(0.)
        norm.setError(0.)
        like.syncSrcParams(src)
        method = 'pyLikelihood IntegralUpperLimit.calc_int (zero events)'
        try:
            import IntegralUpperLimit
            bayes, _ = IntegralUpperLimit.calc_int(like, src, cl=cl, skip_global_opt=True, freeze_all=True,
                                                   emin=emin, emax=emax)
        except Exception as exc:
            bayes_err = repr(exc)
    else:
        _, ulfit = robust_fit(like)
        fields['UL_fit_optimizer'] = ulfit['optimizer']
        method = 'pyLikelihood UpperLimits.bayesianUL'
        try:
            import UpperLimits
            bayes, _ = UpperLimits.UpperLimits(like)[src].bayesianUL(emin=emin, emax=emax, cl=cl)
        except Exception as exc:
            bayes_err = repr(exc)
    if bayes is not None and not (np.isfinite(bayes) and bayes > 0):
        bayes, bayes_err = None, f'invalid UL {bayes}'
    efac = _energy_flux_factor(emin, emax, ul_index)
    if bayes is not None:
        fields.update(photon_flux_ul_bayes=float(bayes), energy_flux_ul_bayes=float(bayes) * efac * MEV_ERG,
                      UL_method_bayes=method)
    else:
        fields.update(photon_flux_ul_bayes=None, energy_flux_ul_bayes=None,
                      UL_method_bayes=f'{method} failed: {bayes_err[:200]}')
        warnings.append(f'upper limit: the Bayesian value failed ({bayes_err[:120]})')
    state = LikelihoodState(like)
    try:
        ul, rec = fermitools_profile_ul(like, src, emin, emax, cl, step_flux=1.0 / response)
        rec['status'] = 'ok'
    except Exception as exc:
        ul, rec = None, dict(status='failed', tool=UL_TOOL, error=repr(exc)[:300])
    finally:
        state.restore()
    fields['UL_profile'] = rec
    if ul is not None:
        fields.update(photon_flux_ul=ul, energy_flux_ul=ul * efac * MEV_ERG, UL_method=UL_TOOL,
                      UL_method_detail=f"Fermitools profile likelihood: -2 Delta lnL = {rec['minus2_delta_loglike']:.2f} "
                                       f"above the best fit, index fixed at {ul_index:g}, other free parameters refitted")
    elif bayes is not None:
        fields.update(photon_flux_ul=float(bayes), energy_flux_ul=float(bayes) * efac * MEV_ERG,
                      UL_method=f"{method} (fallback: {UL_TOOL} failed: {rec['error'][:150]})")
        warnings.append(f'upper limit: Bayesian value used; {UL_TOOL} failed')
    else:
        raise RuntimeError(f"both upper limits failed: {UL_TOOL}: {rec['error'][:150]}; {method}: {bayes_err[:150]}")
    fp = flux_prof or {}
    if fp.get('status') == 'ok':
        fields['photon_flux_ul_profile_grid'] = profile_upper_limit(fp, cl)
    return fields, warnings


def profile_upper_limit(fp, cl=0.95):
    """One-sided profile-likelihood upper limit on the photon flux from a saved profile: the flux above the profile
    minimum where -2 Delta lnL rises by chi2_1(2 cl - 1) (2.71 for 95%), by monotone cubic interpolation in log flux.
    None if the profile does not reach that level inside its grid."""
    import numpy as np
    from scipy.interpolate import PchipInterpolator
    from scipy.optimize import brentq
    f, y = np.asarray(fp.get('flux') or [], float), np.asarray(fp.get('dloglike2') or [], float)
    if len(f) < 3:
        return None
    o = np.argsort(f)
    f, y = f[o], y[o]
    keep = np.r_[True, np.diff(np.log(f)) > 1e-9]
    f, y = f[keep], y[keep]
    x = np.log(f)
    i0 = int(np.argmin(y))
    level = float(y[i0]) + _ul_delta(cl)
    pc = PchipInterpolator(x, y)
    for j in range(i0, len(f) - 1):
        if y[j] <= level < y[j + 1]:
            return float(np.exp(brentq(lambda v: float(pc(v)) - level, x[j], x[j + 1], xtol=1e-10)))
    return None


def _profile_grid(f_best, f_err, response, upper_limit):
    """Flux grid of one window profile (3rd review, finding 1: the decay models must stay inside it). Detections:
    15 points within F -+ 4 sigma (not below F/3), 5 log-spaced points down to F/30 and 3 up to F + 8 sigma.
    Upper-limit windows (index fixed): 1e-3 to 3 times max(F + 3 sigma, 3 photons / source response), log-spaced."""
    import numpy as np
    if not upper_limit and f_err and f_err > 0 and f_best > 0:
        lo_c, hi_c = max(f_best - 4 * f_err, f_best / 3), f_best + 4 * f_err
        core = np.linspace(lo_c, hi_c, 15)
        low = np.geomspace(f_best / 30, lo_c, 6)[:-1]
        high = np.linspace(hi_c, f_best + 8 * f_err, 4)[1:]
        g = np.sort(np.r_[low, core, high])
        g = g[np.abs(g - f_best) > 1e-9 * f_best]       # the best flux exactly once (rounding made near-twins)
        g = np.sort(np.r_[g, f_best])
        return g[np.r_[True, np.diff(np.log(g)) > 1e-9]]
    s = max((f_best or 0) + 3 * (f_err or 0), 3.0 / response)
    return np.geomspace(s * 1e-3, s * 3, PROFILE_POINTS)


def flux_profile(like, f_best, f_err, response, fix_index=None, n=PROFILE_POINTS, neglog_best=None, ts=None,
                 best_state=None):
    """Profile likelihood of the GRB photon flux (PowerLaw2 Integral, the flux in the analysis band): at each grid
    value the flux is fixed and every other free parameter (index, background normalisations) is refitted with the
    retry ladder. The decay fit sums these profiles instead of treating each flux point as Gaussian (PI decision
    2 Dec 2026; 2nd referee report, 1.8), so lopsided errors and upper-limit windows enter correctly.

    Grid: `_profile_grid`. The zero-flux value is the null fit's: -2 Delta lnL(0) = TS + 2 (neglog_best - profile
    minimum), recorded as `d2_at_zero_flux` when TS and the best -lnL are given. The profile is refused (status
    'failed') when more than a quarter of its points fail, when the best-flux point fails, or when its minimum sits on
    a grid edge (for an upper-limit window the low edge is allowed). Returns flux (ph cm^-2 s^-1) and -2 Delta lnL
    relative to the profile minimum; the caller restores the fit state.

    Starts (v5 check, 4 Dec 2026: refits that began where the previous grid point left off fell into worse local
    minima, by up to 14 in -2 lnL at the best flux): every grid point is refitted from the window's best-fit state
    (`best_state`, a LikelihoodState) and from the previous point's solution, and the lower -lnL is kept. A
    free-index profile must reproduce the window fit's -lnL at the best flux within 0.05, else it is refused."""
    import numpy as np
    from LikelihoodState import LikelihoodState
    spec = like['GRB'].funcs['Spectrum']
    par, idx = spec.getParam('Integral'), spec.getParam('Index')
    scale = par.getScale()
    grid = _profile_grid(f_best, f_err, response, fix_index is not None)
    lo_b, hi_b = par.getBounds()
    grid = grid[(grid / scale > lo_b) & (grid / scale < hi_b)]

    def fix(f):
        if fix_index is not None:
            idx.setValue(fix_index)
            idx.setFree(False)
        par.setFree(False)
        par.setValue(float(f) / scale)
        like.syncSrcParams('GRB')

    fix(grid[0])
    n_free = sum(len(like.freePars(s)) for s in like.sourceNames())
    vals, opts, prev, n_prev_better = [], {}, None, 0
    for f in grid:
        cands = []
        for label, state in (('best', best_state), ('previous', prev)):
            if state is None and not (label == 'best' and best_state is None and prev is None):
                continue
            if state is not None:
                state.restore()
            fix(f)
            try:
                if n_free:
                    neg, rec = robust_fit(like, covar=False)
                    opts[rec['optimizer']] = opts.get(rec['optimizer'], 0) + 1
                else:
                    neg = float(like())
                cands.append((float(neg), label, LikelihoodState(like, float(neg))))
            except RuntimeError:
                pass
        if cands:
            neg, label, st = min(cands, key=lambda c: c[0])
            n_prev_better += label == 'previous' and len(cands) > 1
            vals.append(neg)
            prev = st
        else:
            vals.append(float('nan'))
    rec = _profile_record(grid, np.asarray(vals), f_best, fix_index, opts, neglog_best, ts)
    rec['starts'] = ('best fit and previous point, lower kept' if best_state is not None else 'previous point only')
    rec['n_previous_start_lower'] = int(n_prev_better)
    return rec


def _profile_record(grid, vals, f_best, fix_index, opts, neglog_best=None, ts=None):
    """Checks and record of one profile (split from flux_profile so the checks can be tested without the Fermitools)."""
    import numpy as np
    grid, vals = np.asarray(grid, float), np.asarray(vals, float)
    ok = np.isfinite(vals)
    n_bad = int((~ok).sum())
    base = dict(n_points=int(ok.sum()), n_failed=n_bad, grid=[float(x) for x in grid])
    if ok.sum() < 3 or n_bad > len(grid) // 4:
        return dict(status='failed', reason=f'{int(ok.sum())} of {len(grid)} profile points converged', **base)
    if fix_index is None and f_best and f_best > 0:
        k = int(np.argmin(np.abs(grid - f_best)))
        if not ok[k]:
            return dict(status='failed', reason='the fit at the best flux failed in the profile', **base)
    g, v = grid[ok], vals[ok]
    i0 = int(np.argmin(v))
    lo_edge_ok = fix_index is not None                  # an upper-limit profile may fall towards zero flux
    if i0 == len(v) - 1 or (i0 == 0 and not lo_edge_ok):
        return dict(status='failed', reason=f'profile minimum on the grid edge (flux {g[i0]:.4g}); not bracketed',
                    **base)
    m = float(v[i0])
    if fix_index is None and neglog_best is not None and f_best and f_best > 0:
        k = int(np.argmin(np.abs(g - f_best)))
        if v[k] - neglog_best > 0.05:
            return dict(status='failed', reason=f'profile does not reach the window fit at the best flux (-lnL higher '
                                                 f'by {v[k] - neglog_best:.3f}): a refit fell into a worse minimum',
                        **base)
    rec = dict(status='ok', flux=[float(x) for x in g], dloglike2=[float(2 * (x - m)) for x in v], neglog_min=m,
               optimizers=opts, index='free' if fix_index is None else f'fixed at {fix_index:g} (as for the upper limit)',
               quantity='photon flux in the analysis band [ph cm^-2 s^-1]; -2 Delta lnL from the profile minimum',
               **base)
    if neglog_best is not None and ts is not None and np.isfinite(ts):
        rec['d2_at_zero_flux'] = float(max(ts + 2 * (neglog_best - m), 0.0))
        if m < neglog_best - 0.005:
            rec['warning'] = f'profile found a lower minimum than the window fit (by {neglog_best - m:.3f} in -lnL)'
    return rec


def constrained_ts(like, name='GRB'):
    """Second TS with the background constrained: the isotropic normalisation gets the Gaussian prior ISO_PRIOR and both
    models (with and without the source) are refitted under it. Reported beside the primary TS, whose isotropic
    normalisation is free within the gtburst bounds; detections and upper limits still use the primary TS
    (PI decision 30 Nov 2026). The prior is removed and the fit state restored before returning.
    Returns (TS or None, record)."""
    from LikelihoodState import LikelihoodState
    if 'IsotropicTemplate' not in like.sourceNames():
        return None, dict(status='not applicable', reason='no isotropic template in the model')
    ii = like.par_index('IsotropicTemplate', 'Normalization')
    if not like[ii].isFree():
        return None, dict(status='not applicable', reason='isotropic normalisation fixed')
    saved = LikelihoodState(like)
    prior = f'IsotropicTemplate.Normalization ~ Gaussian(mean {ISO_PRIOR[0]:g}, sigma {ISO_PRIOR[1]:g})'
    like.addGaussianPrior('IsotropicTemplate', 'Normalization', *ISO_PRIOR)
    try:
        _, fit = robust_fit(like)
        iso_src = float(like[ii].getValue())
        ts, null = explicit_ts(like, name)
    except RuntimeError as exc:
        return None, dict(status='failed', prior=prior, error=str(exc)[:300])
    finally:
        like.removePrior('IsotropicTemplate', 'Normalization')
        saved.restore()
    rec = dict(status='ok' if null['status'] == 'ok' else 'null_fit_failed', prior=prior, TS_raw=float(ts),
               source_fit=fit, iso_norm_source=iso_src,
               iso_norm_null=null.get('nuisance', {}).get('IsotropicTemplate.Normalization'), null_fit=null)
    return (float(ts) if rec['status'] == 'ok' else None), rec


def explicit_ts(like, name, attempts=3):
    """TS = 2 (logL with the source - logL without it), the null model refitted explicitly with its convergence
    recorded. The same steps as pyLikelihood AnalysisBase.Ts(reoptimize=True), which retries the null fit but never
    reads its optimizer return code (installed Fermitools: AnalysisBase.py lines 222-285; 29 Nov review, #6).
    If those `attempts` fail, the null fit restarts from its initial values with the FALLBACKS (as robust_fit).
    Returns (TS, null_record)."""
    import pyLikelihood as pyLike
    from LikelihoodState import LikelihoodState
    from SrcModel import SourceModel
    saved = LikelihoodState(like)
    attrs = like.getExtraSourceAttributes()
    like.logLike.syncParams()
    free = pyLike.DoubleVector()
    like.logLike.getFreeParamValues(free)
    n_free_src = len(like.freePars(name))
    n_free_base = len(free) - n_free_src
    logl1 = like.logLike.value()
    src = like.logLike.deleteSource(name)
    logl0_start = like.logLike.value()
    rec = dict(attempts=0, return_code=None, errors=[], n_free_nuisance=n_free_base, optimizer=None)
    try:
        if n_free_base > 0:
            start0 = pyLike.DoubleVector()
            like.logLike.getFreeParamValues(start0)
            factory = pyLike.OptimizerFactory_instance()
            opt = factory.create(like.optimizer, like.logLike)
            plan = [(like.optimizer, None, opt)] * attempts + [(o, p, None) for o, p in FALLBACKS]
            for k, (oname, pre, obj) in enumerate(plan, 1):
                rec['attempts'] = k
                label = oname if pre is None else f'{pre}+{oname}'
                try:
                    if obj is None:                        # a fallback: restart from the null's initial values
                        like.logLike.setFreeParamValues(start0)
                        if pre:
                            factory.create(pre, like.logLike).find_min_only(0, like.tol, like.tolType)
                        obj = factory.create(oname, like.logLike)
                    obj.find_min(0, like.tol)
                    rec['return_code'] = int(obj.getRetCode())
                    if rec['return_code'] == 0:
                        rec['optimizer'] = label
                        break
                    rec['errors'].append(f'{label}: return code {rec["return_code"]}')
                except RuntimeError as exc:
                    rec['errors'].append(f'{label}: {str(exc)[:200]}')
        like.logLike.syncParams()
        logl0 = like.logLike.value()
        rec['nuisance'] = {f'{s_}.{p_.getName()}': float(p_.getValue())
                           for s_ in like.sourceNames() if s_ != name for p_ in like.freePars(s_)}
        rec['nuisance_at_bound'] = [k for s_ in like.sourceNames() if s_ != name for p_ in like.freePars(s_)
                                    for k in [f'{s_}.{p_.getName()}']
                                    if min(abs(p_.getValue() - b) for b in p_.getBounds())
                                    <= 1e-3 * max(abs(p_.getValue()), 1e-12)]
    finally:
        like.logLike.addSource(src)
        like.logLike.setFreeParamValues(free)
        saved.restore()
        like.model = SourceModel(like.logLike)
        for s_ in attrs:
            like.model[s_].__dict__.update(attrs[s_])
        like.logLike.value()
    converged = n_free_base == 0 or rec['return_code'] == 0
    rec.update(status='ok' if converged else 'not converged', logL_source=float(logl1),
               logL_null=float(max(logl0, logl0_start)), logL_null_unrefitted=float(logl0_start))
    return 2.0 * (logl1 - max(logl0, logl0_start)), rec


def fit_window(req, out, name):
    """Fit one named window. Reuses a finished result with the same identity; never overwrites."""
    out = Path(out).resolve()  # absolute: _fit chdirs into its work folder
    summary = json.loads((out / 'prepare' / 'prepare_summary.json').read_text())
    rows = [r for r in all_windows(out, summary) if r['name'] == name]
    if len(rows) != 1:
        raise SystemExit(f'unknown window {name!r}')
    row = rows[0]
    fits_dir = out / 'fits'
    fits_dir.mkdir(exist_ok=True)
    final = fits_dir / f'{name}.json'
    identity = window_identity(req, row, summary)
    if final.exists():
        old = json.loads(final.read_text())
        if old.get('identity') != identity:
            raise SystemExit(f'{final} exists with a different identity; use a new --out folder')
        print(f'{name}: already fitted; reused')
        return 0
    base = dict(window=name, row=row, identity=identity, started_utc=utc_now(),
                T0_MET=float(req['event']['t0_met']), position_deg=[req['event']['ra_deg'], req['event']['dec_deg']])
    if row['status'] != 'ready':
        base.update(status='no_exposure', TS=None)
        write_json(final, base, exclusive=True)
        print(f'{name}: no exposure; recorded')
        return 0
    work = fits_dir / f'{name}_{time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())}_{uuid.uuid4().hex[:6]}'
    work.mkdir(parents=True)
    t = time.monotonic()
    cwd = os.getcwd()
    try:
        base.update(_fit(req, row, work, summary))
    except Exception as exc:
        base.update(status='failed', error=repr(exc), traceback=traceback.format_exc(),
                    fit_attempts=getattr(exc, 'attempts', None))
    finally:
        os.chdir(cwd)          # _fit chdirs into its work folder; never leak that to the caller
    base['workdir'] = str(work)
    base['wall_time_s'] = time.monotonic() - t
    write_json(work / 'attempt_result.json', base, exclusive=True)
    if base['status'] not in ('ok', 'no_source_exposure', 'upper_limit_failed'):
        print(f"{name}: FAILED ({base.get('error')}); diagnostics in {work}")
        return 1
    write_json(final, base, exclusive=True)
    ts = base.get('TS')
    print(f"{name}: {base['status']}  TS={ts if ts is None else round(ts, 1)}  N={base.get('n_events')}  "
          f"index={base.get('index') and round(base['index'], 2)}  {base['wall_time_s']:.0f} s")
    return 0


def fit_all(req, out, jobs=4, names=None):
    """Fit every window, `jobs` processes at a time (each window is its own process, its own folders)."""
    import sys
    out = Path(out).resolve()  # absolute: _fit chdirs into its work folder
    summary = json.loads((out / 'prepare' / 'prepare_summary.json').read_text())
    names = names or [r['name'] for r in all_windows(out, summary)]
    stale = {}
    for n in names:
        if (out / 'fits' / f'{n}.json').exists():
            ok, why = cached_ok(req, out, n, summary)
            if not ok:
                stale[n] = why
    if stale:
        # the folder holds results of another request (or of other code or inputs): fit nothing into it, so results
        # of two requests are never mixed in one folder (found by the agent benchmark's tool layer, case F06)
        for n, why in stale.items():
            print(f'fit: cached result {n} is not valid for this request ({why})')
        print(f'fit: REFUSED: {len(stale)} saved result(s) in {out} belong to another request, code or input; '
              'nothing was fitted. Use a new --out folder.')
        return 2
    todo = [n for n in names if not (out / 'fits' / f'{n}.json').exists()]
    print(f'fit: {len(names)} windows, {len(names) - len(todo)} already done, {len(todo)} to run, {jobs} at a time')
    (out / 'logs').mkdir(exist_ok=True)
    running, failed = [], []
    queue = list(todo)
    while queue or running:
        while queue and len(running) < jobs:
            n = queue.pop(0)
            log = open(out / 'logs' / f'fit_{n}.log', 'w')
            p = subprocess.Popen([sys.executable, '-B', '-u', '-m', 'agenticlat', 'fit', '--request', req['_path'],
                                  '--out', str(out), '--window', n], stdout=log, stderr=subprocess.STDOUT)
            running.append((n, p, log))
        time.sleep(1)
        for item in list(running):
            n, p, log = item
            if p.poll() is not None:
                log.close()
                running.remove(item)
                tail = (out / 'logs' / f'fit_{n}.log').read_text().strip().splitlines()
                print(tail[-1] if tail else f'{n}: (no output)')
                if p.returncode != 0:
                    failed.append(n)
    if failed:
        print(f'fit: {len(failed)} windows failed: {", ".join(failed)}')
    return 1 if failed else 0

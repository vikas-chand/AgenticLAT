"""fit: unbinned likelihood in one time window (PowerLaw2 source + diffuse + frozen field).

Provenance: GRB 261029A results/lat/scripts/fit_window.py (2026-10-29), itself from
an earlier single-burst analysis (fit_lat_bin.py) and LATBright GRB 260226A s01j. Kept unchanged:
- the gtburst LATData chain and its native Minuit optimiser;
- a livetime cube per window from an FT2 subset of +-300 s (gtltcube zmax=180, because the
  zenith cut is already applied to the good time intervals by gtmktime roicut=yes; with roicut off — limb mode —
  the cube takes the photons' zenith cut instead, zmax = analysis.zmax_deg);
- the printer replaced, so TS is not ceil()-ed and fields are not rounded;
- native 95% upper limits with the index fixed at -2 (Bayesian UL; IntegralUpperLimit for
  zero events);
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

from .util import MEV_ERG, clean, sha256, utc_now, write_json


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
                # point-source exposure by direct FT2 integration (expCube=None), as in the GRB 261029A record's
                # final fits (results/lat/scripts/refit_direct.py); diffuse sources keep the exposure map
                import UnbinnedAnalysis as UA
                self.obs = UA.UnbinnedObs(self.eventFile, self.ft2File, expMap=self.exposureMap, expCube=None,
                                          irfs=self.irf)
                self.like1 = UA.UnbinnedAnalysis(self.obs, xmlmodel, optimizer='Minuit')
            like, _, _ = self.setup_likelihood_object(self.like1, xmlmodel)
            if an['diffuse'] == 'isotropic_prior':
                # 1st LAT GRB catalog (2013ApJS..209...11A Sect. 3.2): isotropic normalisation fitted with a Gaussian
                # prior (mean 1, sigma 0.15); the Galactic normalisation is fixed at 1
                ii = like.par_index('IsotropicTemplate', 'Normalization')
                like[ii].addGaussianPrior(1.0, 0.15)
            self.like1 = like
            n = int(like.total_nobs())
            flux0 = float(like.flux('GRB', EMIN, EMAX))
            response = float(like.NpredValue('GRB')) / flux0
            self.source_response_cm2_s = response
            if not np.isfinite(response) or response <= 0:
                return dict(status='no_source_exposure', TS=None, reason='nonpositive source response')
            warnings, covariance = [], True
            try:
                neglog = float(like.fit(verbosity=0, covar=True))
            except RuntimeError:
                if n != 0:
                    raise
                like.optimize(verbosity=0)
                covariance = False
                neglog = float(like())
                warnings.append('zero events: optimiser-only fallback; no symmetric errors')
            code = int(like.optObject.getRetCode())
            if code != 0:
                raise RuntimeError(f'optimiser returned {code}')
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

            out = dict(status='ok', optimizer='Minuit', optimizer_return_code=code,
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
            out['is_upper_limit'] = bool(ts < TSMIN)
            if ts < TSMIN:
                try:
                    p = like['GRB'].funcs['Spectrum'].getParam('Index')
                    p.setValue(ULIDX)
                    p.setFree(False)
                    like.syncSrcParams('GRB')
                    if n == 0:
                        import IntegralUpperLimit
                        norm = like.normPar('GRB')
                        norm.setScale(1. / response)
                        norm.setBounds(0., 1e6)
                        norm.setValue(0.)
                        norm.setError(0.)
                        like.syncSrcParams('GRB')
                        ul, detail = IntegralUpperLimit.calc_int(like, 'GRB', cl=CL, skip_global_opt=True,
                                                                 freeze_all=True, emin=EMIN, emax=EMAX)
                        method = 'pyLikelihood IntegralUpperLimit.calc_int (zero events)'
                    else:
                        import UpperLimits
                        like.fit(verbosity=0, covar=True)
                        if int(like.optObject.getRetCode()) != 0:
                            raise RuntimeError('UL fixed-index fit failed')
                        ul, _ = UpperLimits.UpperLimits(like)['GRB'].bayesianUL(emin=EMIN, emax=EMAX, cl=CL)
                        method = 'pyLikelihood UpperLimits.bayesianUL'
                    if not np.isfinite(ul) or ul <= 0:
                        raise RuntimeError(f'invalid UL {ul}')
                    if abs(ULIDX + 2) < 1e-9:
                        efac = EMIN * EMAX / (EMAX - EMIN) * math.log(EMAX / EMIN)
                    else:
                        g = ULIDX
                        efac = (g + 1) / (g + 2) * (EMAX ** (g + 2) - EMIN ** (g + 2)) / (EMAX ** (g + 1) - EMIN ** (g + 1))
                    out.update(photon_flux_ul=float(ul), energy_flux_ul=float(ul) * efac * MEV_ERG,
                               UL_method=method, UL_index=ULIDX, UL_confidence=CL)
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
    gal = Path(os.environ['FERMI_DIR']) / 'refdata/fermi/galdiffuse/gll_iem_v07.fits'
    iso = gal.parent / irf.isotropicTemplate.split(',')[-1].strip()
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
    """Everything a window result depends on: engine code, request file, resolved settings, the window and the
    selected events. Used for fresh and cached results alike, so a changed default never reuses an old result."""
    return dict(engine_sha256=sha256(__file__), request_sha256=req['_sha256'], row=row,
                analysis_sha256=hashlib.sha256(json.dumps(req['analysis'], sort_keys=True, default=str)
                                               .encode()).hexdigest(),
                selected_sha256=summary['selected']['sha256'])


def cached_ok(req, out, name, summary):
    """(True, '') if fits/<name>.json exists with this request's identity and an accepted status, else (False, why)."""
    f = Path(out) / 'fits' / f'{name}.json'
    if not f.exists():
        return False, 'missing'
    d = json.loads(f.read_text())
    rows = [r for r in all_windows(out, summary) if r['name'] == name]
    if len(rows) != 1 or d.get('identity') != window_identity(req, rows[0], summary):
        return False, 'identity differs (engine, request, settings, window or events changed)'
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


def explicit_ts(like, name, attempts=3):
    """TS = 2 (logL with the source - logL without it), the null model refitted explicitly with its convergence
    recorded. The same steps as pyLikelihood AnalysisBase.Ts(reoptimize=True), which retries the null fit but never
    reads its optimizer return code (installed Fermitools: AnalysisBase.py lines 222-285; 29 Nov review, #6).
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
    rec = dict(attempts=0, return_code=None, errors=[], n_free_nuisance=n_free_base)
    try:
        if n_free_base > 0:
            opt = pyLike.OptimizerFactory_instance().create(like.optimizer, like.logLike)
            for k in range(1, attempts + 1):
                rec['attempts'] = k
                try:
                    opt.find_min(0, like.tol)
                    rec['return_code'] = int(opt.getRetCode())
                    if rec['return_code'] == 0:
                        break
                except RuntimeError as exc:
                    rec['errors'].append(str(exc)[:200])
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
        base.update(status='failed', error=repr(exc), traceback=traceback.format_exc())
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
        for n, why in stale.items():
            print(f'fit: cached result {n} is not valid for this request ({why}); use a new --out folder')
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
    return 1 if (failed or stale) else 0

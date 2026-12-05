"""localize: LAT position of the burst from the Fermitools gtfindsrc; the radius is checked, and where needed
replaced, with a Fermitools gttsmap TS map.

PI, 5 Dec 2026: "If an existing tool does this, use it". This replaces the engine's own Nelder-Mead search and Hessian
radius (ported from the GRB 261029A record). Statistical radii only: no systematic is folded in.

Steps and tools. Each gt tool is run as a command line with key=value arguments through subprocess, as prepare.py and
likelihood.py run gtselect, gtmktime, gtexpmap and gtsrcprob.
1. Window: by default the highest-TS window among INT and the probability parents (automatic binning), else among all.
2. gtselect + gtexpmap (unchanged): keep the window's photons above emin_loc (default 200 MeV) and recompute their
   unbinned exposure map, because the LAT on-orbit IRF paper (2012ApJS..203....4A) warns of a localisation bias near
   100 MeV.
3. gtfindsrc moves the GRB point source of the window's best-fit model (model_findsrc.xml) with its own PowerLaw2
   spectrum. At each trial position it refits every free parameter (reopt=yes, MINUIT find_min_only) and evaluates
   -lnL. A simplex (optimizers::Amoeba, initial step 0.3 deg) minimises -lnL over (RA, Dec). The search starts from the
   GRB position in the model file, which the engine sets to the request position. The tool's ra/dec parameters are
   used only when the target is missing from the model. Search arguments: optimizer=MINUIT ftol=1e-10 reopt=yes
   atol=1e-3 toltype=ABS posacc=1e-2, as in the PI's earlier localisation pipeline (localize_validated.run_gtfindsrc,
   used for GRB 261029A). clobber=no, because with clobber=yes the tool rewrites srcmdl. Exposure: expcube=none for
   analysis.exposure 'direct' (point-source exposure by FT2 integration, as UnbinnedObs(expCube=None) in the window
   fits), else the window's livetime cube.
   The error radius is the tool's own (Likelihood/src/gtfindsrc/gtfindsrc.cxx, findSrc::errEst). The tool fits
   -lnL = a + AA r^2 by least squares to the trial points within Delta(-lnL) < 2 of the best one, and reports
   r = 1.51 / sqrt(2 AA). The constant 1.51 ~ sqrt(chi2_2dof(0.68)) = 1.5096, so r is the 68% radius of a circular
   paraboloid. The engine scales it by sqrt(chi2_2dof(CL)) / 1.51 to the 0.9 and 0.95 levels. Where the tool cannot
   estimate a radius (it then writes 0), the radius comes from the TS map (step 6) or is unavailable.
4. pyLikelihood (UnbinnedAnalysis, the window fits' model and priors): TS = 2 (lnL - lnL_null) at the gtfindsrc
   position (peak_TS) and at the request position (TS_at_request_position), with the null model (no GRB) refitted with
   the retry ladder; delta_TS_request = peak_TS - TS_at_request_position.
5. Parabolic-consistency check (scripts/localization_consistency.py). A paraboloid predicts a TS drop of
   4.605 (offset / r90)^2 at the request position. The check fails when the offset exceeds r90 and the prediction
   exceeds CHECK_FACTOR (3) times max(measured drop, 1).
6. gttsmap (statistic=UNBINNED, optimizer=NEWMINUIT, ftol=1e-3, proj=AIT, as the PI's run_gttsmap) puts a test point
   source on each pixel of a square grid centred on the gtfindsrc position. The background is the window model without
   the GRB (model_no_grb.xml), and every free parameter is refitted at each pixel. The pixel value is
   TS = 2 (lnL - lnL_null). The map runs when the check fails or gtfindsrc gave no radius, and otherwise when its
   estimated time (pixels x gtfindsrc time per trial point) is within MAP_BUDGET_S. The grid is 21 x 21 pixels (15 x 15
   when slow), with half-width max(2.5 r90, 1.25 offset max(1, sqrt(4.605/max(drop, 1))), 0.1 deg), at most 5 deg. It
   is enlarged twice at most while the 90% region reaches the edge. Map radii: the largest distance from the gtfindsrc
   position of a pixel with TS >= TS_max - chi2_2dof(CL): 4.605 (0.9), 2.279 (0.68), 5.991 (0.95). Equal-area radii
   are recorded beside them. A map is valid when:
   - it is not capped. The stock test source is a PowerLaw with Prefactor <= 1e-6 ph cm^-2 s^-1 MeV^-1 at 100 MeV and
     index in [-3.5, -1] (Likelihood/src/TsMap/TsMap.cxx, setPointSourceSpectrum). A burst brighter than that cannot be
     represented, which is why the PI's earlier GRB 261029A analysis replaced it (profile_grid.py). The map counts as
     capped when its maximum falls below peak_TS by more than max(1, 1% of peak_TS);
   - its 90% region is closed (does not reach the map edge).
Radius reported in stat_radii_deg: gtfindsrc's when the check passes. The valid map's when the check fails (or gtfindsrc
gave none). Otherwise gtfindsrc's with radius_reliable false and a warning. A map run beside a passed check is a
cross-check (gttsmap.radii_deg).
Output report/localization.json keeps the earlier keys (best_ra_deg, best_dec_deg, peak_TS, TS_at_request_position,
delta_TS_request, offset_from_request_deg, offset_over_r90, stat_radii_deg, covariance_tangent_deg2, ...). New keys:
method, radius_source, radius_reliable, gtfindsrc, parabolic_check, gttsmap, priors_not_applied, warnings.
covariance_tangent_deg2 is now circular, s^2 I with s = r68 / sqrt(chi2_2dof(0.68)), equivalent to the radius.
"""
import json
import math
import os
import re
import subprocess
import time
import uuid
from pathlib import Path

import numpy as np

from .util import angsep_deg, sha256, utc_now, write_json

CL_LEVELS = (0.68, 0.9, 0.95)
FINDSRC_R68 = 1.51            # gtfindsrc.cxx findSrc::errEst: r = 180/pi / sqrt(2 AA) * 1.51
CHECK_FACTOR = 3.0            # scripts/localization_consistency.py default
TSMAP_PREFACTOR_CAP = 1e-6    # TsMap.cxx: Prefactor bounds [1e-10, 1e3] x scale 1e-9, at Scale = 100 MeV
MAP_NPIX, MAP_NPIX_SLOW = 21, 15
MAP_BUDGET_S = 600.0
MAP_MAX_ENLARGE = 2
MAP_MAX_HALF_WIDTH_DEG = 5.0
METHOD = 'Fermitools gtfindsrc (position, error radius), pyLikelihood TS at the best and request positions, ' \
         'Fermitools gttsmap contour radius where the parabolic check fails'


def chi2_2dof(cl):
    """Quantile of chi2 with 2 dof (closed form): 2.279 (0.68), 4.605 (0.9), 5.991 (0.95)."""
    return float(-2.0 * math.log(1.0 - cl))


def findsrc_command(evfile, scfile, outfile, irfs, evtype, expcube, expmap, srcmdl, ra, dec):
    """gtfindsrc command line (module docstring, step 3)."""
    return ['gtfindsrc', f'evfile={evfile}', f'scfile={scfile}', f'outfile={outfile}', f'irfs={irfs}',
            f'evtype={evtype}', f'expcube={expcube}', f'expmap={expmap}', f'srcmdl={srcmdl}', 'target=GRB',
            'coordsys=CEL', f'ra={ra:.6f}', f'dec={dec:.6f}', 'optimizer=MINUIT', 'ftol=1e-10', 'reopt=yes',
            'atol=1e-3', 'toltype=ABS', 'posacc=1e-2', 'chatter=2', 'clobber=no']


def tsmap_command(evfile, scfile, expmap, expcube, srcmdl, irfs, evtype, outfile, npix, binsz, ra, dec):
    """gttsmap command line (module docstring, step 6); cmap and bexpmap are binned-only and unused here."""
    return ['gttsmap', 'statistic=UNBINNED', f'evfile={evfile}', f'scfile={scfile}', f'expmap={expmap}',
            f'expcube={expcube}', f'srcmdl={srcmdl}', f'irfs={irfs}', f'evtype={evtype}', 'optimizer=NEWMINUIT',
            'ftol=1e-3', 'toltype=ABS', f'outfile={outfile}', f'nxpix={int(npix)}', f'nypix={int(npix)}',
            f'binsz={binsz:.6g}', 'coordsys=CEL', f'xref={ra:.6f}', f'yref={dec:.6f}', 'proj=AIT', 'cmap=none',
            'bexpmap=none', 'chatter=2', 'clobber=no']


_NUM = r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?'


def parse_findsrc(text):
    """Parse the gtfindsrc output file (gtfindsrc.cxx, findSrc::fitPosition). It holds one line per trial point,
    'ra dec f r' (f = -lnL - lnL_input + 1; r = the error radius, the same on every line; points sorted from the worst
    to the best), then 'initial starting values: ra dec lnL_input', 'final values: ra dec -lnL' and 'angular
    separation: x degrees'. Returns dict(ra, dec, neglogL, r68_tool (None when the tool wrote 0: no estimate),
    n_trials, start, separation_deg, trials); raises RuntimeError without a final position."""
    trials, final, start, sep = [], None, None, None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith('final values:'):
            final = [float(x) for x in re.findall(_NUM, s)[:3]]
        elif s.startswith('initial starting values:'):
            start = [float(x) for x in re.findall(_NUM, s)[:3]]
        elif s.startswith('angular separation:'):
            v = re.findall(_NUM, s)
            sep = float(v[0]) if v else None
        else:
            v = s.split()
            if len(v) == 4:
                try:
                    trials.append([float(x) for x in v])
                except ValueError:
                    pass
    if not final or len(final) < 2 or not trials:
        raise RuntimeError('gtfindsrc: no final position in its output file')
    r = trials[-1][3]
    return dict(ra=final[0] % 360.0, dec=final[1], neglogL=final[2] if len(final) > 2 else None,
                r68_tool=r if (math.isfinite(r) and r > 0) else None, n_trials=len(trials), start=start,
                separation_deg=sep, trials=trials)


def findsrc_radii(r68_tool):
    """Radii at CL_LEVELS from gtfindsrc's radius (a circular paraboloid, 1-sigma s = r / 1.51)."""
    s = r68_tool / FINDSRC_R68
    return {str(cl): s * math.sqrt(chi2_2dof(cl)) for cl in CL_LEVELS}


def parabolic_check(offset_deg, r90_deg, delta_ts, factor=CHECK_FACTOR):
    """scripts/localization_consistency.py: fails when offset > r90 and 4.605 (offset/r90)^2 > factor max(drop, 1)."""
    pred = chi2_2dof(0.9) * (offset_deg / r90_deg) ** 2
    passed = not (offset_deg > r90_deg and pred > factor * max(delta_ts, 1.0))
    return dict(passed=bool(passed), offset_deg=float(offset_deg), r90_deg=float(r90_deg),
                delta_TS_request=float(delta_ts), delta_TS_if_parabolic=float(pred), factor=factor,
                rule=f'fails when offset > r90 and 4.605 (offset/r90)^2 > {factor:g} max(delta_TS_request, 1)')


def map_half_width(r90_deg, offset_deg, delta_ts):
    """Half-width of the first TS map (module docstring, step 6)."""
    w = max(2.5 * r90_deg if r90_deg else 0.5,
            1.25 * offset_deg * max(1.0, math.sqrt(chi2_2dof(0.9) / max(delta_ts, 1.0))), 0.1)
    return float(min(w, MAP_MAX_HALF_WIDTH_DEG))


def plan_map(check, fs_radii, offset_deg, delta_ts, sec_per_trial):
    """Whether to run gttsmap, and its size: dict(run, reason, npix, half_width_deg, estimated_s)."""
    needed = fs_radii is None or not check['passed']
    est = MAP_NPIX ** 2 * sec_per_trial
    npix = MAP_NPIX if est <= MAP_BUDGET_S else MAP_NPIX_SLOW
    reason = ('gtfindsrc gave no radius' if fs_radii is None else 'parabolic check failed' if needed else
              f'cross-check (estimated {est:.0f} s <= {MAP_BUDGET_S:.0f} s)' if est <= MAP_BUDGET_S else
              f'not run: check passed and estimated {est:.0f} s > {MAP_BUDGET_S:.0f} s')
    return dict(run=bool(needed or est <= MAP_BUDGET_S), reason=reason, npix=npix,
                half_width_deg=map_half_width(fs_radii['0.9'] if fs_radii else None, offset_deg, delta_ts),
                estimated_s=float(npix ** 2 * sec_per_trial))


def tsmap_radii(ts, ra_pix, dec_pix, ra_b, dec_b, binsz):
    """Radii from a TS map (arrays of TS and pixel-centre RA, Dec): per CL the region TS >= TS_max - chi2_2dof(CL);
    radius = the largest distance of a region pixel from (ra_b, dec_b), equal-area radius = sqrt(n binsz^2 / pi);
    open = the region reaches the map edge."""
    ts = np.asarray(ts, float)
    tsmax = float(np.nanmax(ts))
    sep = np.asarray(angsep_deg(np.asarray(ra_pix, float), np.asarray(dec_pix, float), ra_b, dec_b), float)
    edge = np.zeros(ts.shape, bool)
    edge[0, :] = edge[-1, :] = edge[:, 0] = edge[:, -1] = True
    radii, eq, op = {}, {}, {}
    for cl in CL_LEVELS:
        reg = ts >= tsmax - chi2_2dof(cl)
        radii[str(cl)] = float(sep[reg].max())
        eq[str(cl)] = float(math.sqrt(reg.sum() * binsz ** 2 / math.pi))
        op[str(cl)] = bool((reg & edge).any())
    j, i = np.unravel_index(int(np.nanargmax(ts)), ts.shape)
    return dict(TS_max=tsmax, peak_ra_deg=float(np.asarray(ra_pix)[j, i]) % 360.0,
                peak_dec_deg=float(np.asarray(dec_pix)[j, i]), radii_deg=radii, radii_equal_area_deg=eq, open=op,
                n_zero_pixels=int(np.sum(ts == 0)))


def map_capped(tsmap_max, peak_ts):
    """True when the map's maximum is below the pyLikelihood TS at the best position by more than max(1, 1%)."""
    return bool(tsmap_max < peak_ts - max(1.0, 0.01 * peak_ts))


def select_radius(fs_radii, check, map_res):
    """(radii, source, reliable, reason) per the module docstring."""
    valid = bool(map_res and map_res.get('valid'))
    if fs_radii is not None and check['passed']:
        return fs_radii, 'gtfindsrc', True, 'parabolic check passed'
    if valid:
        return map_res['radii_deg'], 'gttsmap contour', True, \
            ('gtfindsrc gave no radius' if fs_radii is None else 'parabolic check failed') + '; TS map valid'
    why = 'no TS map' if not map_res else ('TS map capped by the gttsmap test-source flux limit'
                                           if map_res.get('capped') else 'TS map 90% region open')
    if fs_radii is None:
        return None, None, False, f'gtfindsrc gave no radius and {why}'
    return fs_radii, 'gtfindsrc', False, f'parabolic check failed and {why}'


def write_models(best_xml, ra, dec, model_find, model_nogrb):
    """The window's best-fit model with the GRB moved to (ra, dec) (gtfindsrc start), and the same without the GRB
    (gttsmap background). Returns the free parameters that carry a Gaussian prior in the engine's pyLikelihood fits but
    cannot in gtfindsrc/gttsmap (their XML reader has no prior)."""
    import xml.etree.ElementTree as ET
    tree = ET.parse(best_xml)
    root = tree.getroot()
    grb = [s for s in root.findall('source') if s.get('name') == 'GRB']
    if len(grb) != 1:
        raise RuntimeError(f'{best_xml}: expected one GRB source, found {len(grb)}')
    for p in grb[0].find('spatialModel').findall('parameter'):
        if p.get('name') == 'RA':
            p.set('value', f'{ra:.8f}')
            p.set('scale', '1')
        elif p.get('name') == 'DEC':
            p.set('value', f'{dec:.8f}')
            p.set('scale', '1')
    tree.write(model_find)
    root.remove(grb[0])
    tree.write(model_nogrb)
    lost = []
    for s in root.findall('source'):
        for p in s.iter('parameter'):
            if s.get('name') == 'GalacticTemplate' and p.get('name') == 'Value' and p.get('free') == '1':
                lost.append('GalacticTemplate.Value ~ Gaussian(1, 0.15) (gtburst convention)')
    return lost


def _run_tool(cmd, log):
    t = time.monotonic()
    with open(log, 'w') as f:
        code = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT).returncode
    return code, time.monotonic() - t


def _read_tsmap(path):
    from astropy.io import fits
    from astropy.wcs import WCS
    with fits.open(path) as h:
        ts = np.array(h[0].data, float)
        wcs = WCS(h[0].header)
    yy, xx = np.indices(ts.shape)
    ra, dec = wcs.all_pix2world(xx, yy, 0)
    return ts, ra, dec


def run(req, out, window=None, emin_loc=200.0):
    out = Path(out).resolve()
    fits_dir = out / 'fits'
    cands = {}
    for f in fits_dir.glob('*.json'):
        if f.stem.endswith('_spectra'):
            continue
        d = json.loads(f.read_text())
        if d.get('status') == 'ok' and d.get('workdir'):
            cands[d['window']] = d
    if not cands:
        print('localize: no fitted windows')
        return 1
    from .likelihood import helper_windows
    pool = [k for k in cands if k in helper_windows(out)] or list(cands)   # INT and the parents, if any
    name = window or max(pool, key=lambda k: cands[k].get('TS') or 0)
    d = cands[name]
    summ = json.loads((out / 'prepare' / 'prepare_summary.json').read_text())
    ev = req['event']
    ra0, dec0 = float(ev['ra_deg']), float(ev['dec_deg'])
    work = out / 'localization' / name
    work.mkdir(parents=True, exist_ok=True)
    (work / 'pfiles').mkdir(exist_ok=True)
    os.environ['PFILES'] = f"{work / 'pfiles'};{os.environ['FERMI_DIR']}/syspfiles"
    os.chdir(work)
    ft2 = str(Path(summ['ft2_path']).resolve())
    an = req['analysis']
    evf, expmap = d['event_file'], d['exposure_map']
    if emin_loc and emin_loc > float(an['emin_mev']):
        evf, expmap = str(work / 'ft1_loc.fit'), str(work / 'expmap_loc.fit')
        if not Path(evf).exists():
            subprocess.run(['gtselect', f"infile={d['event_file']}", f'outfile={evf}', 'ra=INDEF', 'dec=INDEF',
                            'rad=INDEF', 'tmin=INDEF', 'tmax=INDEF', f'emin={emin_loc}', f"emax={an['emax_mev']}",
                            'zmin=0', f"zmax={an['zmax_deg']}", f"evclass={summ['evclass']}", f"evtype={an['evtype']}",
                            'clobber=no'], check=True)
        if not Path(expmap).exists():
            subprocess.run(['gtexpmap', f'evfile={evf}', f'scfile={ft2}', f"expcube={d['livetime_cube']}",
                            f'outfile={expmap}', f"irfs={summ['irf']}", f"evtype={an['evtype']}",
                            f"srcrad={float(an['roi_deg']) + 12:g}", 'nlong=48', 'nlat=48', 'nenergies=20',
                            'clobber=no'], check=True)
    from astropy.io import fits
    n_loc = len(fits.getdata(evf, 'EVENTS'))
    # every tool output of this attempt in its own folder: never overwrite, never reuse a half-finished attempt
    att = work / f"attempt_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}_{uuid.uuid4().hex[:6]}"
    att.mkdir()
    expcube = 'none' if an['exposure'] == 'direct' else d['livetime_cube']
    model_find, model_nogrb = att / 'model_findsrc.xml', att / 'model_no_grb.xml'
    priors_lost = write_models(d['best_xml'], ra0, dec0, model_find, model_nogrb)
    if an.get('diffuse') == 'isotropic_prior':
        priors_lost.append('IsotropicTemplate.Normalization ~ Gaussian(1, 0.15) (analysis.diffuse isotropic_prior)')
    warnings = []
    if priors_lost:
        warnings.append('gtfindsrc/gttsmap fit without the Gaussian prior(s) of the pyLikelihood fits: '
                        + '; '.join(priors_lost))

    # gtfindsrc: position and its error radius
    fs_out = att / 'findsrc.txt'
    fcmd = findsrc_command(evf, ft2, fs_out, summ['irf'], an['evtype'], expcube, expmap, model_find, ra0, dec0)
    code, fs_wall = _run_tool(fcmd, att / 'gtfindsrc.log')
    if code != 0 or not fs_out.exists():
        write_json(att / 'localization_failed.json', dict(made_utc=utc_now(), window=name, step='gtfindsrc',
                                                           exit_code=code, command=fcmd))
        print(f'localize: gtfindsrc failed (exit {code}); log in {att / "gtfindsrc.log"}')
        return 1
    fs = parse_findsrc(fs_out.read_text())
    ra, dec = fs['ra'], fs['dec']
    fs_radii = findsrc_radii(fs['r68_tool']) if fs['r68_tool'] else None
    if fs_radii is None:
        warnings.append('gtfindsrc could not estimate an error radius (it wrote 0)')

    # pyLikelihood TS at the gtfindsrc position and at the request position (the window fits' model and priors)
    import pyLikelihood as pl
    from UnbinnedAnalysis import UnbinnedAnalysis, UnbinnedObs
    obs = UnbinnedObs(evf, ft2, expMap=expmap, expCube=None if an['exposure'] == 'direct' else d['livetime_cube'],
                      irfs=summ['irf'])
    from .likelihood import robust_fit
    like = UnbinnedAnalysis(obs, srcModel=d['best_xml'], optimizer='Minuit')
    if an.get('diffuse') == 'isotropic_prior' and 'IsotropicTemplate' in like.sourceNames():
        like[like.par_index('IsotropicTemplate', 'Normalization')].addGaussianPrior(1.0, 0.15)
    src = pl.PointSource_cast(like.deleteSource('GRB'))
    if 'GalacticTemplate' in like.sourceNames():
        idx = like.par_index('GalacticTemplate', 'Value')
        if like[idx].isFree():
            like[idx].addGaussianPrior(1.0, 0.15)
    # the retry ladder of the window fits, code 0 only (PI, 2 Dec 2026); raises if no optimiser converges
    try:
        _, null_rec = robust_fit(like, covar=False, tol=1e-6)
    except RuntimeError as exc:
        raise RuntimeError(f'null fit failed: {exc}') from None
    null = float(like.logLike.value())
    state = {'src': src}
    trace = []
    used = {}

    def ts_at(ra_, dec_):
        s = state['src']
        s.setDir(float(ra_), float(dec_), True, False)
        like.addSource(s)
        try:
            _, rec = robust_fit(like, covar=False, tol=1e-5)
        except RuntimeError as exc:
            raise RuntimeError(f'optimizer failed at {ra_}, {dec_}: {exc}') from None
        used[rec['optimizer']] = used.get(rec['optimizer'], 0) + 1
        v = 2 * (float(like.logLike.value()) - null)
        state['src'] = pl.PointSource_cast(like.deleteSource('GRB'))
        trace.append([float(ra_), float(dec_), v])
        return v

    ts_best = ts_at(ra, dec)
    ts_req = ts_at(ra0, dec0)
    dts = ts_best - ts_req
    off = float(angsep_deg(ra, dec, ra0, dec0))
    if dts < -0.5:
        warnings.append(f'gtfindsrc position has a lower TS than the request position (by {-dts:.2f})')
    check = parabolic_check(off, fs_radii['0.9'], dts) if fs_radii else None

    # gttsmap where the check fails (or cheap enough as a cross-check)
    plan = plan_map(check or dict(passed=False), fs_radii, off, dts, fs_wall / max(fs['n_trials'], 1))
    maps, map_res = [], None
    if plan['run']:
        half, npix = plan['half_width_deg'], plan['npix']
        for k in range(MAP_MAX_ENLARGE + 1):
            binsz = 2 * half / (npix - 1)
            mfile = att / f'tsmap_{k}.fits'
            mcmd = tsmap_command(evf, ft2, expmap, expcube, model_nogrb, summ['irf'], an['evtype'], mfile, npix, binsz,
                                 ra, dec)
            mcode, mwall = _run_tool(mcmd, att / f'gttsmap_{k}.log')
            rec = dict(command=mcmd, exit_code=mcode, wall_s=mwall, npix=npix, binsz_deg=binsz, half_width_deg=half,
                       file=str(mfile))
            if mcode != 0 or not mfile.exists():
                maps.append(rec)
                warnings.append(f'gttsmap failed (exit {mcode}); log {att / f"gttsmap_{k}.log"}')
                break
            ts_map, ra_p, dec_p = _read_tsmap(mfile)
            rec.update(tsmap_radii(ts_map, ra_p, dec_p, ra, dec, binsz), sha256=sha256(mfile))
            rec['capped'] = map_capped(rec['TS_max'], ts_best)
            rec['valid'] = bool(not rec['capped'] and not rec['open']['0.9'] and np.isfinite(rec['TS_max']))
            maps.append(rec)
            map_res = rec
            if rec['capped'] or not rec['open']['0.9'] or half >= MAP_MAX_HALF_WIDTH_DEG:
                break
            half = min(2 * half, MAP_MAX_HALF_WIDTH_DEG)
        if map_res and map_res['capped']:
            warnings.append(f"gttsmap capped: map TS_max {map_res['TS_max']:.1f} < peak_TS {ts_best:.1f} (stock test "
                            f"source limited to {TSMAP_PREFACTOR_CAP:g} ph cm^-2 s^-1 MeV^-1 at 100 MeV); map not used")
        elif map_res and map_res['open']['0.9']:
            warnings.append('gttsmap: the 90% region reaches the map edge at the largest map; map not used')
        if map_res and map_res['TS_max'] > ts_best + max(1.0, 0.01 * ts_best):
            warnings.append(f"gttsmap found a higher TS ({map_res['TS_max']:.1f}) than at the gtfindsrc position "
                            f"({ts_best:.1f}) at RA {map_res['peak_ra_deg']:.3f} Dec {map_res['peak_dec_deg']:.3f}")
    radii, source, reliable, why = select_radius(fs_radii, check or dict(passed=False), map_res)
    if radii is None:
        write_json(att / 'localization_failed.json', dict(made_utc=utc_now(), window=name, step='radius', reason=why,
                                                           gtfindsrc=dict(fs, command=fcmd), gttsmap=maps))
        print(f'localize: no radius ({why}); details in {att}')
        return 1
    if not reliable:
        warnings.append(f'radius unreliable: {why}')
    s2 = radii['0.68'] ** 2 / chi2_2dof(0.68)
    result = dict(made_utc=utc_now(), window=name, window_s=[d['row']['tstart_s'], d['row']['tstop_s']],
                  emin_MeV=emin_loc, n_events=n_loc, best_ra_deg=float(ra), best_dec_deg=float(dec),
                  peak_TS=ts_best, TS_at_request_position=ts_req, delta_TS_request=dts,
                  request_position_deg=[ra0, dec0], offset_from_request_deg=off,
                  offset_over_r90=off / radii['0.9'], stat_radii_deg=radii,
                  covariance_tangent_deg2=[[s2, 0.0], [0.0, s2]],
                  radii_definition=('gtfindsrc: 68% radius of the tool\'s circular paraboloid fit to -lnL '
                                    '(1.51/sqrt(2 AA)), scaled by sqrt(chi2_2dof(CL))/1.51'
                                    if source == 'gtfindsrc' else
                                    'gttsmap: largest distance from the best position of a map pixel with '
                                    'TS >= TS_max - chi2_2dof(CL)'),
                  method=METHOD, radius_source=source, radius_reliable=reliable, radius_reason=why,
                  systematic='not included (statistical radii only)', n_evaluations=fs['n_trials'],
                  n_TS_evaluations_pyLikelihood=len(trace), null_fit_optimizer=null_rec['optimizer'],
                  optimizers_used=used,
                  gtfindsrc=dict(command=fcmd, wall_s=fs_wall, ra_deg=ra, dec_deg=dec, r68_tool_deg=fs['r68_tool'],
                                 radii_deg=fs_radii, n_trials=fs['n_trials'], neglogL=fs['neglogL'],
                                 start=fs['start'], separation_from_start_deg=fs['separation_deg'],
                                 output=str(fs_out), output_sha256=sha256(fs_out), srcmdl=str(model_find),
                                 exposure='direct FT2 integration (expcube=none)' if expcube == 'none'
                                 else 'livetime cube'),
                  parabolic_check=check, gttsmap=dict(plan=plan, maps=maps, used_for_radius=source == 'gttsmap contour',
                                                      radii_deg=map_res['radii_deg'] if map_res else None,
                                                      valid=bool(map_res and map_res['valid'])),
                  priors_not_applied=priors_lost, warnings=warnings, attempt_dir=str(att))
    write_json(att / 'localization.json', result)
    write_json(out / 'report' / 'localization.json', result)
    print(f"localize: {name} (>{emin_loc:g} MeV, {n_loc} events): gtfindsrc RA {ra:.3f} Dec {dec:.3f}, "
          f"r68 {radii['0.68']:.3f} r90 {radii['0.9']:.3f} deg (stat, {source}{'' if reliable else ', UNRELIABLE'}), "
          f"TS {ts_best:.0f}; {off:.3f} deg from the request position ({off / radii['0.9']:.2f} r90)"
          + (f"; check {'passed' if check['passed'] else 'FAILED'} (drop {dts:.2f} vs parabolic "
             f"{check['delta_TS_if_parabolic']:.2f})" if check else '')
          + (f"; gttsmap {plan['reason']}" if plan['run'] else ''))
    for w in warnings:
        print(f'localize: WARNING {w}')
    return 0

"""localize: LAT position of the burst from a native pyLikelihood positional profile.

Ported from the GRB 261029A record (results/lat/scripts/localize.py + native_profile.py, 2026-10-29), itself
from an earlier single-burst analysis (profile_grid.py). Method unchanged: delete the GRB source, fit the null model once;
for each trial position re-add the source there, re-optimise, TS = 2 (lnL - lnL_null); maximise TS over the
position (Nelder-Mead in tangent-plane offsets), take the covariance from the numerical Hessian of -TS/2, and
report equal-area radii at chi2(2 dof) quantiles. Statistical only: no systematic is folded in.

Change: photons below emin_loc (default 200 MeV) are cut first and the exposure map is recomputed, following
the LAT on-orbit IRF paper (2012ApJS..203....4A) warning about a localisation bias near 100 MeV.
Default window: the highest-TS window among INT and the probability parents (automatic binning), else among all.
"""
import json
import os
import subprocess
from pathlib import Path

import numpy as np

from .util import angsep_deg, utc_now, write_json


def run(req, out, window=None, emin_loc=200.0):
    from scipy.optimize import minimize
    from scipy.stats import chi2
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

    def ts_at(ra, dec):
        s = state['src']
        s.setDir(float(ra), float(dec), True, False)
        like.addSource(s)
        try:
            _, rec = robust_fit(like, covar=False, tol=1e-5)
        except RuntimeError as exc:
            raise RuntimeError(f'optimizer failed at {ra}, {dec}: {exc}') from None
        used[rec['optimizer']] = used.get(rec['optimizer'], 0) + 1
        v = 2 * (float(like.logLike.value()) - null)
        state['src'] = pl.PointSource_cast(like.deleteSource('GRB'))
        trace.append([float(ra), float(dec), v])
        return v

    cosd = np.cos(np.radians(dec0))
    to_sky = lambda x: (ra0 + x[0] / cosd, dec0 + x[1])
    f = lambda x: -ts_at(*to_sky(x)) / 2
    res = minimize(f, [0, 0], method='Nelder-Mead',
                   options={'initial_simplex': np.array([[0, 0], [.25, 0], [0, .25]]), 'xatol': 1e-4, 'fatol': 1e-5,
                            'maxiter': 300})
    assert res.success, res.message
    xy, f0, step = res.x, f(res.x), 0.03
    H = np.zeros((2, 2))
    for j in range(2):
        e = np.zeros(2)
        e[j] = step
        H[j, j] = (f(xy + e) - 2 * f0 + f(xy - e)) / step ** 2
    dx, dy = np.array([step, 0]), np.array([0, step])
    H[0, 1] = H[1, 0] = (f(xy + dx + dy) - f(xy + dx - dy) - f(xy - dx + dy) + f(xy - dx - dy)) / (4 * step ** 2)
    cov = np.linalg.inv(H)
    assert np.all(np.linalg.eigvalsh(cov) > 0), 'TS surface not peaked at the best position'
    ra, dec = to_sky(xy)
    radii = {str(cl): float(np.linalg.det(cov) ** .25 * np.sqrt(chi2.ppf(cl, 2))) for cl in (0.68, 0.9, 0.95)}
    ts_req = ts_at(ra0, dec0)
    off = float(angsep_deg(ra, dec, ra0, dec0))
    result = dict(made_utc=utc_now(), window=name, window_s=[d['row']['tstart_s'], d['row']['tstop_s']],
                  emin_MeV=emin_loc, n_events=n_loc, best_ra_deg=float(ra % 360), best_dec_deg=float(dec),
                  peak_TS=-2 * f0, TS_at_request_position=ts_req, delta_TS_request=-2 * f0 - ts_req,
                  request_position_deg=[ra0, dec0], offset_from_request_deg=off,
                  offset_over_r90=off / radii['0.9'], stat_radii_deg=radii, covariance_tangent_deg2=cov.tolist(),
                  radii_definition='equal-area 2D ellipse radius at chi2(2 dof) quantiles from the local Hessian of TS',
                  systematic='not included (statistical radii only)', n_evaluations=len(trace),
                  null_fit_optimizer=null_rec['optimizer'], optimizers_used=used)
    write_json(out / 'report' / 'localization.json', result)
    print(f"localize: {name} (>{emin_loc:g} MeV, {n_loc} events): RA {ra % 360:.3f} Dec {dec:.3f}, "
          f"r68 {radii['0.68']:.3f} r90 {radii['0.9']:.3f} deg (stat), TS {-2 * f0:.0f}; "
          f"{off:.3f} deg from the request position ({off / radii['0.9']:.2f} r90)")
    return 0

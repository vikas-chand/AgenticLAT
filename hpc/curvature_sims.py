"""Simulation calibration of the spectral-curvature test for one window (2nd referee report 1.9; first review
finding 19; PI decision 2 Dec 2026: Npred gate + 'preference' wording + simulations, on the cluster when possible).

Null hypothesis: at every moment the burst has a power-law spectrum. The simulated burst follows the run's own
automatic bins inside the window (each bin a gtobssim SimpleTransient with that bin's fitted photon flux and photon
index), so the null is a time-evolving power law folded through the real pointing history and response (gtobssim,
same IRF, edisp on). Background: inside the window it is small (expected counts = events - Npred of the burst), so it
is drawn with replacement from the real events with P_GRB < 0.5, weighted by 1 - P_GRB, with a Poisson number of
events (an approximation, recorded in each output). Each simulated event list gets the real window's cuts (energy,
ROI, zenith, GTIs) and the real file's header, and is fitted exactly like the spectra step: the same exposure map,
the same point-source exposure (direct or cube), nuisance priors, the retry ladder; PL, PLEC and BPL; TS_curv.
The calibrated p-value is the fraction of simulations with TS_curv >= the observed one.

Variants (PI 4 Dec 2026, after job 1354908 showed the time-evolving null curves upward):
  --null steady   every bin keeps its fitted flux but takes ONE index, the window's power-law index (the textbook null:
                  a steady power law with the observed light curve); counts matched to the window fit's Npred.
  --edisp off     gtobssim without energy dispersion; the incident spectrum then starts at the band's lower edge.
Each output folder holds one configuration: count_scale.json records it, and simulate refuses a mismatch.

  python hpc/curvature_sims.py calibrate --run RUN --request REQ --window INT --out DIR   (count scale, no fits)
  python hpc/curvature_sims.py observed  --run RUN --request REQ --window INT --out DIR   (real window refitted)
  python hpc/curvature_sims.py simulate --run RUN --request REQ --window INT --seeds 0-9 --out DIR
  python hpc/curvature_sims.py collect  --run RUN --window INT --out DIR
  python hpc/curvature_sims.py bundle   --run RUN --request REQ --window INT --out BUNDLE   (for the cluster;
         then simulate/collect with --run BUNDLE --request BUNDLE/request.json)

Run in the Fermitools environment (bin/agenticlat's activation, or hpc/env.sh on the cluster).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'src'))

from agenticlat.request import load  # noqa: E402


def _seeds(s):
    a, _, b = s.partition('-')
    return list(range(int(a), int(b or a) + 1))


E_INC_MIN = 30.0     # MeV: incident spectrum starts below the band, so energy dispersion can move photons in and out


def _band_integral(g, a, b):
    return (b ** (g + 1) - a ** (g + 1)) / (g + 1) if abs(g + 1) > 1e-9 else np.log(b / a)


BKG_KINDS = ('all_weighted', 'pool_p_lt_0.5')


def _cfg(null='evolving', edisp=True, bkg='all_weighted', index_shift=0.0):
    """A simulation configuration. bkg: 'all_weighted' draws the background from all events with weights 1 - P (PI,
    4 Dec 2026, after bkgcheck showed the P < 0.5 pool held 3 events and missed 85% of the background weight);
    'pool_p_lt_0.5' is the rounds 1-2 generator. index_shift is added to every generating index (PI: +0.15, so the
    simulated data measure the observed index despite energy dispersion)."""
    if null not in ('evolving', 'steady'):
        raise SystemExit(f'unknown null {null!r}')
    if bkg not in BKG_KINDS:
        raise SystemExit(f'unknown background {bkg!r}')
    return dict(null=null, edisp=bool(edisp), bkg=bkg, index_shift=round(float(index_shift), 6))


def _cfg_of(rec, null_key='null'):
    """The configuration a count_scale.json (null_key 'null') or sim record (null_key 'null_kind') was made with;
    records older than these keys are the rounds 1-2 generator."""
    return dict(null=rec.get(null_key, 'evolving'), edisp=bool(rec.get('edisp', True)),
                bkg=rec.get('bkg', 'pool_p_lt_0.5'), index_shift=round(float(rec.get('index_shift', 0.0)), 6))


def _e_inc_min(req, cfg):
    """Lower edge of the incident spectrum: below the band when dispersion can move photons into it, else the band."""
    return E_INC_MIN if cfg['edisp'] else float(req['analysis']['emin_mev'])


def _steady_index(run, window):
    return float(json.loads((run / 'fits' / f'{window}_spectra.json').read_text())['models']['PL']['parameters']
                 ['Index']['value'])


def _null_text(req, cfg, run, window):
    e0 = _e_inc_min(req, cfg)
    sh = cfg.get('index_shift', 0.0)
    shape = ('time-evolving power law (run bins as SimpleTransients with their own indices' if cfg['null'] == 'evolving'
             else f'steady power law (run bins as SimpleTransients, one index {_steady_index(run, window) + sh:.4f}')
    bk = ('resampled from all events with weights 1 - P_GRB' if cfg.get('bkg') == 'all_weighted'
          else 'resampled from real P_GRB < 0.5 events')
    return (f"{shape}{f', indices shifted by {sh:+g}' if sh else ''}, incident from {e0:g} MeV, energy dispersion "
            f"{'on' if cfg['edisp'] else 'off'}, counts matched by count_scale); background {bk}")


def transients(run, window, req, scale=1.0, cfg=None):
    """SimpleTransient definitions (MET start/stop, flux m^-2 s^-1 over E_INC_MIN-emax, positive photon index) for the
    run's automatic bins inside the window. Each bin's fitted flux in the analysis band is extended to E_INC_MIN with
    its index and multiplied by `scale` (count_scale.json: makes the simulated in-band counts, with energy dispersion,
    match the fit's predicted counts). Upper-limit bins use their best-fit flux (>= 0) and the upper-limit index.
    cfg['null'] == 'steady': every bin takes the window's power-law index; cfg['edisp'] False: incident from emin."""
    cfg = cfg or _cfg()
    e_inc = _e_inc_min(req, cfg)
    steady = _steady_index(run, window) if cfg['null'] == 'steady' else None
    from astropy.table import Table
    T0 = float(req['event']['t0_met'])
    w = json.loads((run / 'fits' / f'{window}.json').read_text())['row']
    lc = Table.read(run / 'report' / 'lightcurve.ecsv')
    out = []
    for r in lc:
        if r['t1'] <= w['tstart_s'] or r['t0'] >= w['tstop_s'] or r['status'] != 'ok':
            continue
        measured = (not r['upper_limit']) and bool(r['index_free']) and not bool(r['index_at_bound']) \
            and np.isfinite(r['index'])
        idx = float(r['index']) if measured else float(req['analysis']['ul_index'])
        if steady is not None:
            idx = steady
        idx += float(cfg.get('index_shift', 0.0))
        f = float(r['photon_flux']) if np.isfinite(r['photon_flux']) else 0.0
        if f <= 0:
            continue
        emin, emax = float(req['analysis']['emin_mev']), float(req['analysis']['emax_mev'])
        ext = _band_integral(idx, e_inc, emax) / _band_integral(idx, emin, emax)
        out.append(dict(name=f"GRB_{r['name']}", t0=T0 + max(r['t0'], w['tstart_s']), t1=T0 + min(r['t1'], w['tstop_s']),
                        flux_m2=f * 1e4 * ext * scale, gamma=-idx))
    return out


def obssim_xml(path, trs, ra, dec, emin, emax, e_inc=E_INC_MIN):
    body = ''.join(f'''
  <source name="{t['name']}">
    <spectrum escale="MeV">
      <SpectrumClass name="SimpleTransient" params="{t['flux_m2']:.6g}, {t['gamma']:.4f}, {t['t0']:.6f}, {t['t1']:.6f}, {e_inc:g}, {emax:g}"/>
      <celestial_dir ra="{ra}" dec="{dec}"/>
    </spectrum>
  </source>''' for t in trs)
    path.write_text(f'<source_library title="curvature null">{body}\n</source_library>\n')


def obssim_pointing(ft2, t0, t1, path, margin=600.0, target_km=550.0):
    """A copy of the pointing file for gtobssim only. gtobssim's astro::EarthCoordinate refuses altitudes far from
    550 km, and Fermi's orbit has decayed (494 km in Feb 2026). Each position vector is stretched radially by the
    altitude deficit (mean over the rows used): its direction, and so every zenith angle and the pointing, is
    unchanged; only the Earth-limb angle moves by about a degree, far from the 100-deg zenith cut. The likelihood fits
    use the real file."""
    from astropy.io import fits
    with fits.open(ft2) as h:
        s = h['SC_DATA'].data
        k = (s['STOP'] > t0 - margin) & (s['START'] < t1 + margin)
        hdus = [x.copy() for x in h]
    sc = hdus[1].data[k]
    r = np.asarray(sc['SC_POSITION'], float)                  # metres
    rn = np.linalg.norm(r, axis=1)
    alt_km = rn / 1e3 - 6371.0
    sc['SC_POSITION'] = r * ((rn + (target_km - alt_km.mean()) * 1e3) / rn)[:, None]
    hdus[1] = fits.BinTableHDU(data=sc, header=hdus[1].header)
    fits.HDUList(hdus).writeto(path, overwrite=True)
    return str(path)


def _context(run, req, window):
    d = json.loads((run / 'fits' / f'{window}.json').read_text())
    summ = json.loads((run / 'prepare' / 'prepare_summary.json').read_text())
    d, summ = _in_bundle(run, d, summ)
    return d, summ, str(Path(summ['ft2_path']).resolve())


def _workdir(path):
    if path.exists():
        shutil.rmtree(path)
    (path / 'pfiles').mkdir(parents=True)
    return dict(os.environ, PFILES=f"{path / 'pfiles'};{os.environ['FERMI_DIR']}/syspfiles")


def _simulate_burst(run, req, window, d, summ, ft2, seed, work, env, scale, cfg=None):
    """gtobssim burst photons of the null with the real window's cuts. Returns (table, keep, n_transients)."""
    from astropy.io import fits
    from astropy.table import Table, vstack

    from agenticlat.util import angsep_deg
    an, ev = req['analysis'], req['event']
    if int(an.get('evtype', 3)) != 3:                 # 3rd review, finding 17: no EVENT_TYPE subselection is simulated
        raise SystemExit(f"evtype {an['evtype']}: the simulations are set up for FRONT+BACK (3) only")
    ra, dec, roi = float(ev['ra_deg']), float(ev['dec_deg']), float(an['roi_deg'])
    emin, emax, zmax = float(an['emin_mev']), float(an['emax_mev']), float(an['zmax_deg'])
    cfg = cfg or _cfg()
    e_inc = _e_inc_min(req, cfg)
    trs = transients(run, window, req, scale, cfg)
    obssim_xml(work / 'null.xml', trs, ra, dec, emin, emax, e_inc)
    (work / 'names.txt').write_text('\n'.join(t['name'] for t in trs) + '\n')
    T0 = float(ev['t0_met'])
    w0, w1 = T0 + d['row']['tstart_s'], T0 + d['row']['tstop_s']
    ft2_sim = obssim_pointing(ft2, w0, w1, work / 'ft2_obssim.fits')
    for f in work.glob('sim_events_*.fits'):
        f.unlink()
    p = subprocess.run(['gtobssim', f"infile={work / 'null.xml'}", f"srclist={work / 'names.txt'}", f'scfile={ft2_sim}',
                        f"evroot={work / 'sim'}", f'simtime={w1 - w0:.6f}', f'tstart={w0:.6f}', 'use_ac=yes',
                        f'ra={ra}', f'dec={dec}', f'radius={roi + 5:g}', f'emin={0.5 * e_inc:g}', f'emax={2 * emax:g}',
                        f"edisp={'yes' if cfg['edisp'] else 'no'}", f"irfs={summ['irf']}", f'seed={seed + 1}', 'maxrows=10000000'],
                       env=env, capture_output=True, text=True)
    if p.returncode:
        raise RuntimeError('gtobssim: ' + (p.stderr or p.stdout)[-400:])
    sims = sorted(work.glob('sim_events_*.fits'))
    simev = vstack([Table.read(f, hdu='EVENTS') for f in sims]) if sims else None   # keeps 32X bit columns as bools
    with fits.open(d['event_file']) as h:
        gti = np.c_[h['GTI'].data['START'], h['GTI'].data['STOP']]
    if simev is None or not len(simev):
        return simev, np.zeros(0, bool), len(trs)
    t = np.asarray(simev['TIME'], float)
    ingti = np.zeros(len(t), bool)
    for a, b in gti:
        ingti |= (t >= a) & (t < b)
    keep = (ingti & (simev['ENERGY'] >= emin) & (simev['ENERGY'] <= emax) & (simev['ZENITH_ANGLE'] < zmax)
            & (angsep_deg(ra, dec, np.asarray(simev['RA'], float), np.asarray(simev['DEC'], float)) <= roi))
    return simev, np.asarray(keep), len(trs)


def _fit_models(ft1, d, summ, ft2, an, work):
    """PL, PLEC and BPL fitted by the spectral step's own function (agenticlat.spectral.fit_models: same starts,
    PLEC second start, priors, retry ladder; 3rd review, finding 7), with the same exposure. The highest photon
    energy of the simulated events plays the role of the window's highest photon energy. Returns (models, preferred,
    reason)."""
    from UnbinnedAnalysis import UnbinnedObs

    from agenticlat.spectral import choose_model, fit_models
    from astropy.io import fits
    emin = float(an['emin_mev'])
    cwd = os.getcwd()
    os.chdir(work)
    try:
        obs = UnbinnedObs(str(ft1), ft2, expMap=d['exposure_map'],
                          expCube=None if an['exposure'] == 'direct' else d['livetime_cube'], irfs=summ['irf'])
        en = np.asarray(fits.getdata(ft1, 'EVENTS')['ENERGY'], float)
        hi_e = float(en.max()) if len(en) else 3 * emin
        models = fit_models(obs, Path(d['best_xml']).read_text(), float(d['index']), float(d['photon_flux']), hi_e,
                            an, work)
        best, why = choose_model(models)
    finally:
        os.chdir(cwd)
    return models, best, why


def _summary(models, best, why):
    return dict(preferred=best, preferred_reason=why, TS_curv_PLEC=models.get('PLEC', {}).get('TS_curv'),
                TS_curv_BPL=models.get('BPL', {}).get('TS_curv'),
                delta_AIC_PLEC=models.get('PLEC', {}).get('delta_AIC_vs_PL'),
                delta_AIC_BPL=models.get('BPL', {}).get('delta_AIC_vs_PL'), models=models)


def calibrate(run, req, window, outdir, n=8, cfg=None):
    """Count scale: with energy dispersion on and the incident spectrum extended to E_INC_MIN, the in-band counts differ
    from the fit's predicted counts (the fit ignores dispersion). scale = (target Npred) / (mean simulated in-band burst
    counts at scale 1), from n gtobssim runs (no fits). Target: the sum of the bins' Npred (evolving null) or the window
    fit's Npred (steady null, whose single index is the window's). Writes count_scale.json with the configuration."""
    import glob
    cfg = cfg or _cfg()
    d, summ, ft2 = _context(run, req, window)
    w = d['row']
    npred = 0.0
    for f in glob.glob(str(run / 'fits' / 'A*.json')):
        if f.endswith('_spectra.json'):
            continue
        b = json.loads(Path(f).read_text())
        if b.get('status') == 'ok' and b['row']['tstop_s'] > w['tstart_s'] and b['row']['tstart_s'] < w['tstop_s']:
            if b['row']['tstart_s'] < w['tstart_s'] - 1e-6 or b['row']['tstop_s'] > w['tstop_s'] + 1e-6:
                raise SystemExit(f"calibrate: bin {b['row']['name']} cuts through the window edge; the count target "
                                 'would be inconsistent (3rd review, finding 18)')
            npred += float(b.get('Npred') or 0)
    if npred <= 0:
        raise SystemExit('calibrate: no automatic-bin fit records (fits/A*.json) overlap the window; cannot scale')
    target, target_name = (npred, 'bins_Npred') if cfg['null'] == 'evolving' else (float(d['Npred']), 'window_Npred')
    work = outdir / 'work_calibrate'
    env = _workdir(work)
    counts = []
    for k in range(n):
        simev, keep, _ = _simulate_burst(run, req, window, d, summ, ft2, 100000 + k, work, env, 1.0, cfg)
        counts.append(int(keep.sum()))
    shutil.rmtree(work, ignore_errors=True)
    res = dict(scale=target / float(np.mean(counts)), target=target_name, target_Npred=target, bins_Npred=npred,
               window_Npred=float(d['Npred']), counts_at_scale_1=counts, incident_min_MeV=_e_inc_min(req, cfg), **cfg,
               steady_index=_steady_index(run, window) + cfg['index_shift'] if cfg['null'] == 'steady' else None,
               note='in-band simulated counts matched to the fit\'s predicted counts (the fit ignores dispersion)')
    (outdir / 'count_scale.json').write_text(json.dumps(res, indent=1))
    print(f"calibrate: {cfg}: scale {res['scale']:.4f} ({target_name} {target:.1f}; counts at scale 1 {counts})")
    return res


def observed(run, req, window, outdir):
    """The real window refitted with this code and this Fermitools (the cluster check: must reproduce the local
    TS_curv before any batch). Writes observed.json."""
    import platform
    d, summ, ft2 = _context(run, req, window)
    work = outdir / 'work_observed'
    _workdir(work)
    models, best, why = _fit_models(Path(d['event_file']), d, summ, ft2, req['analysis'], work)
    res = dict(window=window, host=platform.node(), fermi_dir=os.environ.get('FERMI_DIR'), **_summary(models, best, why))
    (outdir / 'observed.json').write_text(json.dumps(res, indent=1))
    shutil.rmtree(work, ignore_errors=True)
    print(f"observed: preferred {best}; TS_curv PLEC {res['TS_curv_PLEC']}, BPL {res['TS_curv_BPL']}")
    return res


def simulate_one(run, req, window, seed, outdir, cfg=None):
    from astropy.io import fits
    t_start = time.monotonic()
    cfg = cfg or _cfg()
    an = req['analysis']
    sc = outdir / 'count_scale.json'
    if not sc.exists():
        raise SystemExit(f'{sc} missing: run the calibrate step first')
    cs = json.loads(sc.read_text())
    made = _cfg_of(cs)
    if made != cfg:
        raise SystemExit(f'{sc} was made for {made}, not {cfg}: use the matching --null/--edisp or another --out')
    scale = cs['scale']
    d, summ, ft2 = _context(run, req, window)
    work = outdir / f'work_{seed:04d}'
    env = _workdir(work)
    rng = np.random.default_rng(seed)
    simev, keep, n_tr = _simulate_burst(run, req, window, d, summ, ft2, seed, work, env, scale, cfg)
    n_grb = int(keep.sum())
    # background: resample the real low-probability events
    with fits.open(d['probability_file']) as hp:
        P = np.asarray(hp['EVENTS'].data['GRB'], float)
    n_exp_bkg = max(float(d['n_events']) - float(d['Npred']), 0.0)
    pool = np.flatnonzero(P < 0.5) if cfg['bkg'] == 'pool_p_lt_0.5' else np.flatnonzero(P < 1.0)
    n_bkg = int(rng.poisson(n_exp_bkg)) if len(pool) else 0
    pick = rng.choice(pool, size=n_bkg, replace=True, p=(1 - P[pool]) / np.sum(1 - P[pool])) if n_bkg else []
    tmpl = Path(d['event_file'])
    with fits.open(tmpl) as h:
        real = h['EVENTS'].data
        cols = []
        for c in h['EVENTS'].columns:
            ref = np.asarray(real[c.name])
            if simev is not None and c.name in simev.colnames:
                a_sim = np.asarray(simev[c.name][keep])        # EVENT_CLASS/EVENT_TYPE bits as gtobssim sets them
            else:
                a_sim = np.zeros((n_grb,) + ref.shape[1:], dtype=ref.dtype)
            a_bkg = ref[pick] if n_bkg else np.zeros((0,) + ref.shape[1:], dtype=ref.dtype)
            cols.append(fits.Column(name=c.name, format=c.format, unit=c.unit,
                                    array=np.concatenate([a_sim.astype(ref.dtype), a_bkg])))
        evh = fits.BinTableHDU.from_columns(cols, header=h['EVENTS'].header)
        hdus = [fits.PrimaryHDU(header=h[0].header), evh] + [x.copy() for x in h[2:]]
    simft1 = work / 'sim_ft1.fits'
    fits.HDUList(hdus).writeto(simft1, overwrite=True)
    # diffuse responses for every event, as the real pipeline computes them (gtobssim leaves them empty)
    p = subprocess.run(['gtdiffrsp', f'evfile={simft1}', f'scfile={ft2}', f"srcmdl={d['best_xml']}",
                        f"irfs={summ['irf']}", f"evtype={int(an['evtype'])}", 'convert=yes', 'clobber=yes'],
                       env=env, capture_output=True, text=True, cwd=work)
    if p.returncode:
        raise RuntimeError('gtdiffrsp: ' + (p.stderr or p.stdout)[-400:])
    models, best, why = _fit_models(simft1, d, summ, ft2, an, work)
    res = dict(seed=seed, window=window, n_events=n_grb + n_bkg, n_burst_sim=n_grb, n_background=n_bkg,
               n_background_expected=n_exp_bkg, Npred_real=float(d['Npred']), n_transients=n_tr, count_scale=scale,
               **_summary(models, best, why), wall_s=round(time.monotonic() - t_start, 1),
               null=_null_text(req, cfg, run, window), null_kind=cfg['null'], edisp=cfg['edisp'], bkg=cfg['bkg'],
               index_shift=cfg['index_shift'], background_pool_size=int(len(pool)), irf=summ['irf'], exposure=an['exposure'])
    (outdir / f'sim_{seed:04d}.json').write_text(json.dumps(res, indent=1))
    shutil.rmtree(work, ignore_errors=True)
    return res


def bundle(run, request, window, dest):
    """A self-contained copy of what the simulations read (for the cluster): the window's fit record and work files,
    the light curve, the prepare summary, the pointing file and the request, with every path made relative to the
    bundle. The model XML's diffuse templates are pointed at $FERMI_DIR when the bundle is used."""
    from astropy.table import Table
    run, dest = Path(run).resolve(), Path(dest).resolve()
    if dest.exists():
        raise SystemExit(f'{dest} exists')
    (dest / 'fits' / 'work').mkdir(parents=True)
    (dest / 'report').mkdir()
    (dest / 'prepare').mkdir()
    d = json.loads((run / 'fits' / f'{window}.json').read_text())
    for k in ('event_file', 'exposure_map', 'best_xml', 'probability_file', 'livetime_cube'):
        if d.get(k) and Path(d[k]).is_file():
            shutil.copy2(d[k], dest / 'fits' / 'work' / Path(d[k]).name)
            d[k] = f'fits/work/{Path(d[k]).name}'
    (dest / 'fits' / f'{window}.json').write_text(json.dumps(d, indent=1))
    shutil.copy2(run / 'fits' / f'{window}_spectra.json', dest / 'fits')
    for f in sorted((run / 'fits').glob('A*.json')):             # the bins' fit records: Npred for the count scale
        if not f.stem.endswith('_spectra'):
            shutil.copy2(f, dest / 'fits' / f.name)
    Table.read(run / 'report' / 'lightcurve.ecsv').write(dest / 'report' / 'lightcurve.ecsv')
    summ = json.loads((run / 'prepare' / 'prepare_summary.json').read_text())
    shutil.copy2(summ['ft2_path'], dest / 'prepare' / 'ft2.fits')
    summ['ft2_path'] = 'prepare/ft2.fits'
    (dest / 'prepare' / 'prepare_summary.json').write_text(json.dumps(summ, indent=1))
    r = json.loads(Path(request).read_text())
    r['data'] = dict(ft1='prepare/ft2.fits', ft2='prepare/ft2.fits')      # not read by the simulations; keeps load() happy
    r.get('analysis', {}).pop('catalog_xml', None)
    (dest / 'request.json').write_text(json.dumps(r, indent=1))
    (dest / 'BUNDLE.json').write_text(json.dumps(dict(run=str(run), window=window, made=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                                                      fermi_dir=os.environ.get('FERMI_DIR')), indent=1))
    print(f'bundle: {dest} ({sum(f.stat().st_size for f in dest.rglob("*") if f.is_file()) / 1e6:.1f} MB)')


def _in_bundle(run, d, summ):
    """Resolve bundle-relative paths and point the model XML's templates at this machine's $FERMI_DIR."""
    if not (run / 'BUNDLE.json').exists():
        return d, summ
    b = json.loads((run / 'BUNDLE.json').read_text())
    for k in ('event_file', 'exposure_map', 'best_xml', 'probability_file', 'livetime_cube'):
        if d.get(k) and not Path(d[k]).is_absolute():
            d[k] = str(run / d[k])
    summ = dict(summ, ft2_path=str(run / summ['ft2_path']))
    if b.get('fermi_dir') and os.environ.get('FERMI_DIR') and b['fermi_dir'] != os.environ['FERMI_DIR']:
        x = Path(d['best_xml'])
        local = run / 'fits' / 'work' / 'model_best_here.xml'
        local.write_text(x.read_text().replace(b['fermi_dir'], os.environ['FERMI_DIR']))
        d['best_xml'] = str(local)
    return d, summ


def _tail_upper95(k, n):
    """One-sided 95% binomial upper limit on a tail probability with k of n exceedances (Clopper-Pearson)."""
    from scipy.stats import beta
    return float(beta.ppf(0.95, k + 1, n - k)) if n > k else 1.0


def collect(run, window, outdir):
    """Calibration from the sim_*.json of ONE configuration (3rd review, findings 6 and 8): refuses mixed
    configurations, windows or duplicate seeds; a statistic counts only if finite and its fits converged; failures are
    counted, never silently dropped, and a conservative p-value counts them as exceedances."""
    obs = json.loads((run / 'fits' / f'{window}_spectra.json').read_text())['models']
    ts_obs = obs['PLEC']['TS_curv']
    files = sorted(outdir.glob('sim_*.json'))
    sims = [json.loads(f.read_text()) for f in files]
    if not sims:
        raise SystemExit(f'collect: no sim_*.json in {outdir}')
    cfgs = {tuple(_cfg_of(s, 'null_kind').values()) + (s.get('window'), s.get('count_scale'), s.get('irf'),
                                                         s.get('exposure')) for s in sims}
    if len(cfgs) > 1:
        raise SystemExit(f'collect: {outdir} mixes configurations: {sorted(map(str, cfgs))}')
    seeds = [s['seed'] for s in sims]
    if len(set(seeds)) != len(seeds):
        raise SystemExit('collect: duplicate seeds')
    cs_file = outdir / 'count_scale.json'
    if cs_file.exists():
        cs = json.loads(cs_file.read_text())
        made = tuple(_cfg_of(cs).values())
        if made != next(iter(cfgs))[:4]:
            raise SystemExit(f'collect: count_scale.json made for {made}, sims for {next(iter(cfgs))[:4]}')

    def stat(s, model):
        m = s['models'].get(model, {})
        v = s.get(f'TS_curv_{model}')
        good = (m.get('status') == 'ok' and s['models'].get('PL', {}).get('status') == 'ok' and v is not None
                and np.isfinite(v))
        return float(v) if good else None
    out = dict(window=window, configuration=dict(zip(('null', 'edisp', 'bkg', 'index_shift', 'window', 'count_scale',
                                                      'irf', 'exposure'), next(iter(cfgs)))),
               n_sims=len(sims), seeds=[min(seeds), max(seeds)],
               missing_seeds=sorted(set(range(min(seeds), max(seeds) + 1)) - set(seeds)))
    for model, observed in (('PLEC', ts_obs), ('BPL', obs['BPL'].get('TS_curv'))):
        vals = [stat(s, model) for s in sims]
        ts = np.array([v for v in vals if v is not None], float)
        n_fail = sum(v is None for v in vals)
        k = int(np.sum(ts >= observed)) if observed is not None else None
        out[model] = dict(TS_curv_observed=observed, n_valid=int(len(ts)), n_failed=n_fail,
                          # multi-start records (engine 9b93263 on): how often a start other than the first won
                          n_chosen_start_not_first=sum((s['models'].get(model, {}).get('chosen_start') or 0) != 0
                                                       for s in sims),
                          n_exceed=k,
                          p_value=(k + 1) / (len(ts) + 1) if k is not None and len(ts) else None,
                          p_value_failures_as_exceedances=(k + n_fail + 1) / (len(sims) + 1) if k is not None else None,
                          tail_upper95=_tail_upper95(k, len(ts)) if k is not None and len(ts) else None,
                          quantiles={q: float(np.quantile(ts, q)) for q in (0.5, 0.9, 0.95, 0.99)} if len(ts) else None)
    pref = [str(s['preferred']) for s in sims]
    bpl = [s['models']['BPL']['parameters'] for s in sims if s['models'].get('BPL', {}).get('status') == 'ok']
    pl_idx = np.array([s['models']['PL']['parameters']['Index']['value'] for s in sims
                       if s['models'].get('PL', {}).get('status') == 'ok'], float)
    ob = obs['BPL']['parameters']
    out.update(preferred_counts={m: pref.count(m) for m in sorted(set(pref))},
               fraction_preferring_curvature=float(np.mean([p not in ('PL', 'None') for p in pref])),
               BPL_fraction_harder_above_break=float(np.mean([b['Index2']['value'] > b['Index1']['value'] for b in bpl]))
               if bpl else None,
               BPL_observed_harder_above_break=bool(ob['Index2']['value'] > ob['Index1']['value']),
               PL_index_sims_mean=float(pl_idx.mean()) if len(pl_idx) else None,
               PL_index_sims_sd=float(pl_idx.std(ddof=1)) if len(pl_idx) > 1 else None,
               PL_index_observed=obs['PL']['parameters']['Index']['value'],
               mean_burst_counts=float(np.mean([s['n_burst_sim'] for s in sims])), Npred_real=sims[0]['Npred_real'],
               null=sims[0]['null'],
               statistic='TS_curv = 2 (logL_alt - logL_PL) of the fixed alternative, every converged fit counted '
                         '(a cutoff at its bound included); the preferred-model rule (valid + Delta AIC > 2) is '
                         'reported separately as preferred_counts')
    # keep the old top-level keys for the PLEC statistic
    out.update(TS_curv_observed=ts_obs, n_valid=out['PLEC']['n_valid'], n_exceed=out['PLEC']['n_exceed'],
               p_value=out['PLEC']['p_value'])
    (outdir / 'calibration.json').write_text(json.dumps(out, indent=1))
    print(json.dumps(out, indent=1))
    return out


def bkgcheck(run, req, window, outdir, n=20000, seed=1):
    """3rd review, finding 9: the simulations draw background from events with P_GRB < 0.5 weighted by 1 - P. Compare
    that pool with all events weighted by 1 - P (energy, angular distance, time): KS-type distances of the weighted
    distributions. No gtobssim, no fits. Writes bkgcheck.json."""
    from astropy.io import fits

    from agenticlat.util import angsep_deg
    d, summ, ft2 = _context(run, req, window)
    with fits.open(d['probability_file']) as h:
        ev = h['EVENTS'].data
        P = np.asarray(ev['GRB'], float)
        E_ = np.asarray(ev['ENERGY'], float)
        T = np.asarray(ev['TIME'], float)
        R = angsep_deg(float(req['event']['ra_deg']), float(req['event']['dec_deg']),
                       np.asarray(ev['RA'], float), np.asarray(ev['DEC'], float))
    w_all = 1 - P
    pool = P < 0.5
    res = dict(window=window, n_events=int(len(P)), expected_background=float(w_all.sum()),
               pool_size=int(pool.sum()), pool_weight=float(w_all[pool].sum()),
               weight_outside_pool=float(w_all[~pool].sum()))
    for name, x in (('log10_energy_MeV', np.log10(E_)), ('angular_distance_deg', R), ('time_s', T - T.min())):
        grid = np.sort(np.unique(x))
        cdf = lambda m: np.array([w_all[m & (x <= g)].sum() for g in grid]) / w_all[m].sum()
        dist = float(np.max(np.abs(cdf(pool) - cdf(np.ones_like(pool)))))
        res[name] = dict(max_cdf_difference=dist,
                         weighted_mean_pool=float(np.average(x[pool], weights=w_all[pool])),
                         weighted_mean_all=float(np.average(x, weights=w_all)))
    (outdir / 'bkgcheck.json').write_text(json.dumps(res, indent=1))
    print(json.dumps(res, indent=1))
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['simulate', 'collect', 'bundle', 'calibrate', 'observed', 'bkgcheck'])
    ap.add_argument('--run', required=True)
    ap.add_argument('--request')
    ap.add_argument('--window', default='INT')
    ap.add_argument('--seeds', default='0')
    ap.add_argument('--out', required=True)
    ap.add_argument('--null', choices=['evolving', 'steady'], default='evolving')
    ap.add_argument('--edisp', choices=['on', 'off'], default='on')
    ap.add_argument('--bkg', choices=list(BKG_KINDS), default='all_weighted')
    ap.add_argument('--index-shift', type=float, default=0.0)
    a = ap.parse_args(argv)
    cfg = _cfg(a.null, a.edisp == 'on', a.bkg, a.index_shift)
    run, outdir = Path(a.run).resolve(), Path(a.out).resolve()
    if a.cmd == 'bundle':
        bundle(run, a.request, a.window, outdir)
        return 0
    outdir.mkdir(parents=True, exist_ok=True)
    if a.cmd == 'collect':
        collect(run, a.window, outdir)
        return 0
    req = load(a.request)
    if a.cmd == 'calibrate':
        calibrate(run, req, a.window, outdir, cfg=cfg)
        return 0
    if a.cmd == 'observed':
        observed(run, req, a.window, outdir)
        return 0
    if a.cmd == 'bkgcheck':
        bkgcheck(run, req, a.window, outdir)
        return 0
    sc = outdir / 'count_scale.json'
    if sc.exists():                                     # the folder's configuration is checked before any skip
        made = _cfg_of(json.loads(sc.read_text()))
        if made != cfg:
            raise SystemExit(f'{sc} was made for {made}, not {cfg}: use matching options or another --out')
    for s in _seeds(a.seeds):
        f = outdir / f'sim_{s:04d}.json'
        if f.exists():                                  # restartable: only a record of this configuration counts
            old = json.loads(f.read_text())
            if _cfg_of(old, 'null_kind') != cfg:
                raise SystemExit(f'{f} belongs to another configuration')
            continue
        r = simulate_one(run, req, a.window, s, outdir, cfg)
        print(f"seed {s}: {r['n_events']} events ({r['n_burst_sim']} burst, {r['n_background']} background), "
              f"TS_curv PLEC {r['TS_curv_PLEC']}, preferred {r['preferred']}, {r['wall_s']} s", flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

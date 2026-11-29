"""The request contract: one event per run.

A request is a JSON file:
  {"event":    {"name", "t0_met", "ra_deg", "dec_deg", "err_deg"?},
   "data":     {"ft1": path or [paths], "ft2": path},
   "analysis": {... see DEFAULTS ..., "windows": [{"name", "t0", "t1"}, ...] or "auto"},
   "reference": {"table": path, "label": str}?   (optional comparison table)
   "gate":     "human" | "auto"}
Relative paths resolve against the request file's folder. Times in windows are
seconds from t0_met.
"""
import json
from pathlib import Path

from .util import sha256

DEFAULTS = dict(
    irf_key='p8_transient020e',       # GtBurst IRFS key -> P8R3_TRANSIENT020E_V3, evclass 8
    roi_deg=12.0,
    zmax_deg=100.0,
    emin_mev=100.0,
    emax_mev=100000.0,
    evtype=3,
    ts_detect=10.0,                   # below this TS: 95% upper limit (2nd LAT GRB catalogue, 2019ApJ...878...52A)
    ts_merge=9.0,                     # light-curve rule: a TS<9 bin merges with its lower-TS neighbour
    ul_cl=0.95,
    ul_index=-2.0,
    galactic='free',                  # 'free' (norm 0.7-1.3) or 'none'
    diffuse='galactic_fixed',         # LAT GRB catalogues: galactic at 1, isotropic fitted; also 'free' or 'fixed' (both at 1)
    exposure='direct',                # point-source exposure: 'direct' (FT2 integration, expCube=None) or 'cube' (gtltcube)
                                      # PI decision 26 Nov, from the 1-s pointing referee test on GRB 260226A
    windows='auto',                   # 'auto' (see binning) or a list of {name, t0, t1} in s from t0_met
    binning=None,                     # auto: {span: [t0, t1], scheme: log_merge|photons, min_photons: 3|5|10|'auto',
                                      #        p_min: 0.9, per_decade: 20}; defaults in BINNING
    catalog_xml=None,                 # a 4FGL XML; sources inside catalog_radius_deg are frozen
    catalog_radius_deg=None,          # default roi_deg + 5
    gti_filter='(DATA_QUAL>0)&&(LAT_CONFIG==1)&&(IN_SAA!=T)&&(LIVETIME>0)',
    roicut=True,
    ft2_margin_s=300.0,
)


# 2nd LAT GRB catalogue (2019ApJ...878...52A): log bins merged until >= Ndof (3) photons with P > 0.9.
BINNING = dict(span=None, scheme='log_merge', min_photons='auto', p_min=0.9, per_decade=20)


def effective_sha256(req):
    """Hash of the resolved request (event, data paths, analysis after defaults, evolution): a changed default or
    setting changes it even when the request file is unchanged."""
    import hashlib
    keep = {k: req.get(k) for k in ('event', 'data', 'analysis', 'evolution')}
    return hashlib.sha256(json.dumps(keep, sort_keys=True, default=str).encode()).hexdigest()


class RequestError(ValueError):
    pass


def _resolve(base, p):
    q = Path(str(p)).expanduser()
    return str(q if q.is_absolute() else (base / q).resolve())


def load(path):
    path = Path(path).expanduser().resolve()
    req = json.loads(path.read_text())
    base = path.parent
    ev = req.get('event') or {}
    for k in ('name', 't0_met', 'ra_deg', 'dec_deg'):
        if k not in ev:
            raise RequestError(f'event.{k} missing')
    data = req.get('data') or {}
    if 'ft1' not in data or 'ft2' not in data:
        raise RequestError('data.ft1 and data.ft2 are required')
    ft1 = data['ft1'] if isinstance(data['ft1'], list) else [data['ft1']]
    data['ft1'] = [_resolve(base, p) for p in ft1]
    data['ft2'] = _resolve(base, data['ft2'])
    if data.get('ft2_fine'):
        # a 1-s pointing file (FT2 format) replaces the 30-s file everywhere: windows shorter than one 30-s row
        # get their exposure wrong by up to 27% otherwise (GRB 260226A referee test, 26 Nov)
        data['ft2_coarse'] = data['ft2']
        data['ft2'] = _resolve(base, data['ft2_fine'])
        data['ft2_fine'] = data['ft2']
    an = dict(DEFAULTS)
    an.update(req.get('analysis') or {})
    if an['catalog_xml']:
        an['catalog_xml'] = _resolve(base, an['catalog_xml'])
    if an['catalog_radius_deg'] is None:
        an['catalog_radius_deg'] = float(an['roi_deg']) + 5.0
    if an['galactic'] not in ('free', 'none'):
        raise RequestError("analysis.galactic must be 'free' or 'none'")
    if an['exposure'] not in ('cube', 'direct'):
        raise RequestError("analysis.exposure must be 'cube' or 'direct'")
    if not an.get('roicut', True) and an['exposure'] != 'cube':
        # limb mode: photons are cut at zmax one by one, so the exposure must carry the same zenith cut, which only
        # the livetime cube can (gtltcube zmax); direct FT2 integration cannot apply it
        raise RequestError("analysis.roicut false (limb mode) needs analysis.exposure 'cube'")
    if an['diffuse'] not in ('free', 'fixed', 'galactic_fixed', 'isotropic_prior'):
        raise RequestError("analysis.diffuse must be 'free', 'fixed', 'galactic_fixed' or 'isotropic_prior'")
    wins = []
    if an.get('windows') in (None, 'auto'):
        b = dict(BINNING)
        b.update(an.get('binning') or {})
        if b['scheme'] not in ('log_merge', 'photons'):
            raise RequestError("binning.scheme must be 'log_merge' or 'photons'")
        if b['min_photons'] != 'auto' and int(b['min_photons']) < 1:
            raise RequestError('binning.min_photons must be a positive integer or "auto"')
        if not b['span'] or len(b['span']) != 2 or not float(b['span'][1]) > float(b['span'][0]):
            raise RequestError('auto binning needs binning.span = [t0, t1] in s from t0_met')
        an['binning'] = b
        an['auto_binning'] = True
        an['windows'] = [dict(name='INT', t0=float(b['span'][0]), t1=float(b['span'][1]))]
    else:
        an['auto_binning'] = False
    for i, w in enumerate(an.get('windows') or [], 1):
        if isinstance(w, (list, tuple)):
            w = dict(name=f'w{i:02d}', t0=w[0], t1=w[1])
        w = dict(w)
        w.setdefault('name', f'w{i:02d}')
        w['t0'], w['t1'] = float(w['t0']), float(w['t1'])
        if not w['t1'] > w['t0']:
            raise RequestError(f"window {w['name']}: t1 must exceed t0")
        wins.append(w)
    if not wins:
        raise RequestError('analysis.windows is empty')
    if len({w['name'] for w in wins}) != len(wins):
        raise RequestError('window names must be unique')
    an['windows'] = wins
    req['analysis'] = an
    if req.get('reference', {}).get('table'):
        req['reference']['table'] = _resolve(base, req['reference']['table'])
    req.setdefault('gate', 'human')
    req['_path'] = str(path)
    req['_sha256'] = sha256(path)
    return req

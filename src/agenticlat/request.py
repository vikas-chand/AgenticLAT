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
import re
import math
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
    binning=None,                     # auto: {span: [t0, t1], scheme: log_merge|photons|bblocks, min_photons: 3|5|10|'auto',
                                      #        p_min: 0.9, per_decade: 20, p0: 1e-3, bb_input: event_file};
                                      #        defaults in BINNING
    catalog_xml=None,                 # a 4FGL XML; sources inside catalog_radius_deg are frozen
    catalog_radius_deg=None,          # default roi_deg + 5
    gti_filter='(DATA_QUAL>0)&&(LAT_CONFIG==1)&&(IN_SAA!=T)&&(LIVETIME>0)',
    roicut=True,
    ft2_margin_s=300.0,
    detection_window=None,            # window for the 'LAT detection' claim (TS >= 25, >= 3 photons P > 0.9); default INT
)


# 2nd LAT GRB catalogue (2019ApJ...878...52A): log bins merged until >= Ndof (3) photons with P > 0.9.
# bblocks: astropy.stats.bayesian_blocks(fitness='events', p0) on all events of the request's event file (all event
# classes, within the analysis ROI), as the PI's GRB 260226A s01h_lat_bb_parents.py (p0 = 1e-3), which made the Bayesian-block windows
# of examples/GRB260226A/request.json (PI decision, 5 Dec 2026). 'analysis_class' (formerly 'all_events') keeps the
# analysis-class events after gtselect and gtmktime; 'p_min_photons' the photons with P > p_min.
BINNING = dict(span=None, scheme='log_merge', min_photons='auto', p_min=0.9, per_decade=20, p0=1e-3,
               bb_input='event_file')
BB_INPUTS = ('event_file', 'analysis_class', 'p_min_photons')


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


def _number(x, what):
    """A finite real number (bool and non-numeric strings refused), as float."""
    try:
        v = float(x)
    except (TypeError, ValueError):
        raise RequestError(f'{what} must be a number, not {x!r}') from None
    if isinstance(x, bool) or not math.isfinite(v):
        raise RequestError(f'{what} must be a finite number, not {x!r}')
    return v


SCHEMA = Path(__file__).resolve().parents[2] / 'schemas' / 'request.schema.json'


def _schema_check(req):
    """The JSON schema, enforced at run time when jsonschema is installed (it is in the Fermitools environment);
    the checks in load() run either way (2nd referee report, 1.12)."""
    try:
        import jsonschema
    except ImportError:
        return
    if not SCHEMA.is_file():
        return
    schema = json.loads(SCHEMA.read_text())
    errors = sorted(jsonschema.validators.validator_for(schema)(schema).iter_errors(req),
                    key=lambda e: [str(x) for x in e.path])
    if errors:
        raise RequestError('request does not match schemas/request.schema.json: ' + '; '.join(
            f"{'/'.join(map(str, e.path)) or '(top)'}: {e.message}" for e in errors[:5]))


def load(path):
    path = Path(path).expanduser().resolve()
    req = json.loads(path.read_text())
    raw = json.loads(path.read_text())          # untouched copy for the schema check at the end
    base = path.parent
    ev = req.get('event') or {}
    for k in ('name', 't0_met', 'ra_deg', 'dec_deg'):
        if k not in ev:
            raise RequestError(f'event.{k} missing')
    data = req.get('data') or {}
    if 'ft1' not in data or 'ft2' not in data:
        raise RequestError('data.ft1 and data.ft2 are required')
    for k in ('t0_met', 'ra_deg', 'dec_deg'):
        _number(ev[k], f'event.{k}')
    if not 0.0 <= float(ev['ra_deg']) < 360.0 or not -90.0 <= float(ev['dec_deg']) <= 90.0:
        raise RequestError('event.ra_deg must be in [0, 360) and event.dec_deg in [-90, 90] (degrees, J2000)')
    ft1 = data['ft1'] if isinstance(data['ft1'], list) else [data['ft1']]
    data['ft1'] = [_resolve(base, p) for p in ft1]
    if len(set(data['ft1'])) != len(data['ft1']):
        raise RequestError('data.ft1 lists the same file more than once')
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
    # Numbers and their physical ranges (2nd referee report, 1.12): a bad value is refused here, not deep in a fit.
    if not 0 < _number(an['roi_deg'], 'analysis.roi_deg') <= 180:
        raise RequestError('analysis.roi_deg must be in (0, 180]')
    if not 0 < _number(an['zmax_deg'], 'analysis.zmax_deg') <= 180:
        raise RequestError('analysis.zmax_deg must be in (0, 180]')
    if not 0 < _number(an['emin_mev'], 'analysis.emin_mev') < _number(an['emax_mev'], 'analysis.emax_mev'):
        raise RequestError('analysis needs 0 < emin_mev < emax_mev')
    if _number(an['ts_detect'], 'analysis.ts_detect') < 0:
        raise RequestError('analysis.ts_detect must be >= 0')
    if not 0 < _number(an['ul_cl'], 'analysis.ul_cl') < 1:
        raise RequestError('analysis.ul_cl must be in (0, 1)')
    if _number(an['catalog_radius_deg'], 'analysis.catalog_radius_deg') <= 0:
        raise RequestError('analysis.catalog_radius_deg must be positive')
    wins = []
    if an.get('windows') in (None, 'auto'):
        b = dict(BINNING)
        b.update(an.get('binning') or {})
        if b['scheme'] not in ('log_merge', 'photons', 'bblocks'):
            raise RequestError("binning.scheme must be 'log_merge', 'photons' or 'bblocks'")
        if not 0 < _number(b['p0'], 'binning.p0') < 1:
            raise RequestError('binning.p0 (Bayesian-block false-alarm probability) must be in (0, 1)')
        if b['bb_input'] == 'all_events':             # the previous name of 'analysis_class'
            b['bb_input'] = 'analysis_class'
        if b['bb_input'] not in BB_INPUTS:
            raise RequestError("binning.bb_input must be 'event_file', 'analysis_class' or 'p_min_photons'")
        if b['min_photons'] != 'auto' and int(b['min_photons']) < 1:
            raise RequestError('binning.min_photons must be a positive integer or "auto"')
        if not b['span'] or len(b['span']) != 2 or not float(b['span'][1]) > float(b['span'][0]):
            raise RequestError('auto binning needs binning.span = [t0, t1] in s from t0_met')
        for x in b['span']:
            _number(x, 'binning.span')
        if _number(b['per_decade'], 'binning.per_decade') <= 0:
            raise RequestError('binning.per_decade must be positive')
        if not 0 < _number(b['p_min'], 'binning.p_min') < 1:
            raise RequestError('binning.p_min must be in (0, 1)')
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
        # a window name becomes a file name (fits/<name>.json, report rows): plain names only (v1.0.1; code review of
        # 7 Dec 2026, R01: '../x' wrote outside --out)
        if not isinstance(w['name'], str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.+-]{0,63}', w['name']) \
                or '..' in w['name']:
            raise RequestError(f"window name {w['name']!r}: use letters, digits, '_', '.', '+' or '-' (no path parts)")
        w['t0'], w['t1'] = _number(w['t0'], f"window {w['name']} t0"), _number(w['t1'], f"window {w['name']} t1")
        if not w['t1'] > w['t0']:
            raise RequestError(f"window {w['name']}: t1 must exceed t0")
        wins.append(w)
    if not wins:
        raise RequestError('analysis.windows is empty')
    if len({w['name'] for w in wins}) != len(wins):
        raise RequestError('window names must be unique')
    dw = an.get('detection_window')
    if dw is not None and dw not in {w['name'] for w in wins}:
        raise RequestError(f"analysis.detection_window {dw!r} is not one of the windows "
                           f"({', '.join(w['name'] for w in wins)})")
    an['windows'] = wins
    req['analysis'] = an
    if req.get('reference', {}).get('table'):
        req['reference']['table'] = _resolve(base, req['reference']['table'])
    req.setdefault('gate', 'human')
    _schema_check(raw)                          # after the specific checks above, which give clearer messages
    req['_path'] = str(path)
    req['_sha256'] = sha256(path)
    return req

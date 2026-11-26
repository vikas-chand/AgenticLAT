"""The request contract: one event per run.

A request is a JSON file:
  {"event":    {"name", "t0_met", "ra_deg", "dec_deg", "err_deg"?},
   "data":     {"ft1": path or [paths], "ft2": path},
   "analysis": {... see DEFAULTS ..., "windows": [{"name", "t0", "t1"}, ...]},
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
    ts_detect=25.0,                   # below this TS the window reports a 95% upper limit
    ts_merge=9.0,                     # light-curve rule: a TS<9 bin merges with its lower-TS neighbour
    ul_cl=0.95,
    ul_index=-2.0,
    galactic='free',                  # 'free' (norm 0.7-1.3) or 'none'
    diffuse='free',                   # 'free': fit galactic + isotropic norms; 'fixed': both at 1; 'galactic_fixed': galactic at 1, isotropic fitted
    catalog_xml=None,                 # a 4FGL XML; sources inside catalog_radius_deg are frozen
    catalog_radius_deg=None,          # default roi_deg + 5
    gti_filter='(DATA_QUAL>0)&&(LAT_CONFIG==1)&&(IN_SAA!=T)&&(LIVETIME>0)',
    roicut=True,
    ft2_margin_s=300.0,
)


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
    an = dict(DEFAULTS)
    an.update(req.get('analysis') or {})
    if an['catalog_xml']:
        an['catalog_xml'] = _resolve(base, an['catalog_xml'])
    if an['catalog_radius_deg'] is None:
        an['catalog_radius_deg'] = float(an['roi_deg']) + 5.0
    if an['galactic'] not in ('free', 'none'):
        raise RequestError("analysis.galactic must be 'free' or 'none'")
    if an['diffuse'] not in ('free', 'fixed', 'galactic_fixed'):
        raise RequestError("analysis.diffuse must be 'free', 'fixed' or 'galactic_fixed'")
    wins = []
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

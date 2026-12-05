"""bin: automatic time bins from the photons' source probabilities.

1. Probabilities: log-spaced parent windows (parents_per_decade, default 2) over the span are fitted, each with
   its own time-local model, and gtsrcprob gives P(GRB) per photon from its parent. (A single model over a long
   span averages the burst over hours of background and leaves almost no photon with P > 0.9: GRB 261029A over
   0-30 ks gave 5. The by-hand analyses likewise took probabilities from parent windows.)
2. Bins are built from the photons with P > p_min:
   - log_merge (default, 2nd LAT GRB catalogue, 2019ApJ...878...52A): a log-spaced grid (per_decade bins per
     decade) between the first and last such photon, merged forward until every bin holds >= N of them;
     a short remainder at the end joins the previous bin.
   - photons: a new bin every N such photons, edges midway between consecutive photons.
   N = min_photons (3, 5, 10, ...) or 'auto': 3 below 100 such photons, 5 below 300, else 10.
   - bblocks: Bayesian blocks (Scargle et al. 2013, 2013ApJ...764..167S) from astropy.stats.bayesian_blocks(t,
     fitness='events', p0=p0) on photon arrival times, the call of the PI's GRB 260226A scripts. The bins are the
     blocks, with no merging and no N. The input (binning.bb_input) is 'all_events' (default): every selected event in
     the span after gtmktime, source and background together, as in s01h_lat_bb_parents.py, which made the nine
     Bayesian-block windows of examples/GRB260226A/request.json. The alternative 'p_min_photons' uses the photons with
     P > p_min, as in that analysis's light-curve scripts (s01d_lat_analysis_5phot.py, s03d_adaptive_spectral.py,
     which used p0 = 0.01). p0 (binning.p0) defaults to 1e-3, the s01h value. bayesian_blocks puts the outer edges on
     the first and last photon. They are moved 1 ms outwards (within the span), so that the (start, stop] count and
     gtselect keep those photons. The inner edges lie midway between photons.
3. Each bin gets the same row as a prepared window (events, good time, status) and is fitted by `fit`.
"""
import json
import math
from pathlib import Path

import numpy as np

from .util import overlap, sha256, utc_now, write_json


def choose_n(n_hp, min_photons):
    if min_photons != 'auto':
        return int(min_photons)
    return 3 if n_hp < 100 else (5 if n_hp < 300 else 10)


BB_FITNESS = 'events'      # astropy.stats.bayesian_blocks fitness for photon arrival times (the PI's scripts)


def bayesian_block_edges(t, p0):
    """Block edges of astropy.stats.bayesian_blocks(t, fitness='events', p0=p0); the first and last edge are the first
    and last arrival time."""
    from astropy.stats import bayesian_blocks
    return np.asarray(bayesian_blocks(np.asarray(t, float), fitness=BB_FITNESS, p0=float(p0)), float)


def make_bins(t_hp, n_min, scheme='log_merge', per_decade=20, span=None, p0=1e-3):
    t = np.sort(np.asarray(t_hp, float))
    if scheme == 'bblocks' and span:
        t = t[(t > span[0]) & (t <= span[1])]
    if len(t) < max(n_min, 1):
        return []
    eps = 1e-3
    lo_span, hi_span = (span if span else (-np.inf, np.inf))
    first, last = max(t[0] - eps, lo_span), min(t[-1] + eps, hi_span)
    if scheme == 'bblocks':
        edges = bayesian_block_edges(t, p0)
        edges[0], edges[-1] = first, last
        return list(zip(edges[:-1].tolist(), edges[1:].tolist()))
    if scheme == 'photons':
        cuts = [first]
        k = n_min
        while k <= len(t) - n_min:
            # Equal-time photons cannot be separated by a time boundary.
            k = int(np.searchsorted(t, t[k - 1], side='right'))
            if k > len(t) - n_min:
                break
            cuts.append(0.5 * (t[k - 1] + t[k]))
            k += n_min
        cuts.append(last)
        return list(zip(cuts[:-1], cuts[1:]))
    # log_merge
    if first <= 0:
        raise ValueError('log_merge needs the first photon after T0; use scheme "photons" or a later span start')
    n_grid = max(1, int(math.ceil(per_decade * math.log10(last / first))))
    edges = np.geomspace(first, last, n_grid + 1)
    # Match the (start, stop] convention used to count fitted windows.
    counts = np.diff(np.searchsorted(t, edges, side='right'))
    bins, start, acc = [], edges[0], 0
    for i, c in enumerate(counts):
        acc += c
        if acc >= n_min:
            bins.append([start, edges[i + 1]])
            start, acc = edges[i + 1], 0
    if acc > 0:                       # remainder with fewer than n_min photons joins the previous bin
        if bins:
            bins[-1][1] = edges[-1]
        else:
            bins.append([start, edges[-1]])
    return [tuple(b) for b in bins]


def collect_parent_probabilities(prow, out, T0):
    """Photon times and P(GRB) from every parent that was fitted successfully, plus an explicit list of the parents
    that should have been fitted (status 'ready') but have no usable result. Returns (t, p, used, failed); t and p are
    None when no parent gave probabilities."""
    from astropy.io import fits
    t_parts, p_parts, used, failed = [], [], [], []
    for r in prow:
        if r['status'] != 'ready':
            continue
        fj = Path(out) / 'fits' / f"{r['name']}.json"
        d = json.loads(fj.read_text()) if fj.exists() else {}
        pf = d.get('probability_file')
        if d.get('status') != 'ok' or not pf or not Path(pf).is_file():
            failed.append(dict(name=r['name'], tstart_s=r['tstart_s'], tstop_s=r['tstop_s'], n_events=r['n_events'],
                               reason=d.get('status') or 'no result', error=(d.get('error') or '')[:200]))
            continue
        with fits.open(pf) as h:
            ev = h['EVENTS'].data
            t_parts.append(np.asarray(ev['TIME'], float) - T0)
            p_parts.append(np.asarray(ev['GRB'], float))
        used.append(dict(name=r['name'], TS=d.get('TS'), sha256=sha256(pf)))
    if not t_parts:
        return None, None, used, failed
    return np.concatenate(t_parts), np.concatenate(p_parts), used, failed


def run(req, out, jobs=4):
    from astropy.io import fits
    out = Path(out).resolve()
    an, T0 = req['analysis'], float(req['event']['t0_met'])
    if not an.get('auto_binning'):
        print('bin: request has explicit windows; nothing to do')
        return 0
    b = an['binning']
    target = out / 'prepare' / 'binning.json'
    if target.exists():
        old = json.loads(target.read_text())
        from .request import effective_sha256
        if old.get('request_sha256') == req['_sha256'] and old.get('effective_sha256') == effective_sha256(req):
            print(f'bin: already done ({target}); reused')
            return 0
        print(f'bin: {target} exists for a different request; use a new --out folder')
        return 2
    from .likelihood import fit_all
    summ = json.loads((out / 'prepare' / 'prepare_summary.json').read_text())
    gtis = summ['gtis_relative_s']
    with fits.open(summ['selected']['path']) as h:
        tt = np.array(h['EVENTS'].data['TIME'], float) - T0
    span = tuple(map(float, b['span']))
    # parent windows: [span0, 10^(k/ppd)) ... up to span1, starting at 1 s
    ppd = float(b.get('parents_per_decade', 2))
    edges = [span[0]] + [10 ** (k / ppd) for k in range(0, 60) if span[0] < 10 ** (k / ppd) < span[1]] + [span[1]]
    parents_path = out / 'prepare' / 'parents.json'
    prow = []
    for i, (a, c) in enumerate(zip(edges[:-1], edges[1:]), 1):
        g = overlap(gtis, a, c)
        n = int(np.sum((tt > a) & (tt <= c)))
        prow.append(dict(bin=900 + i, name=f'P{i:02d}', tstart_s=float(a), tstop_s=float(c), n_events=n,
                         good_time_s=float(sum(y - x for x, y in g)),
                         status='ready' if (g and n > 0) else ('empty' if g else 'no_exposure')))
    if not parents_path.exists():
        write_json(parents_path, dict(step='bin-parents', utc=utc_now(), request_sha256=req['_sha256'],
                                      parents_per_decade=ppd, windows=prow))
    fit_code = fit_all(req, out, jobs=jobs, names=[r['name'] for r in prow if r['status'] == 'ready'])
    if fit_code == 2:                         # saved parent results of another request: refused, nothing binned
        print('bin: refused (saved parent fits belong to another request); use a new --out folder')
        return 2
    t_all, p, used, failed = collect_parent_probabilities(prow, out, T0)
    if failed:
        print(f"bin: {len(failed)} parent window(s) failed (fit exit {fit_code}); their photons are NOT in the bins: "
              + ', '.join(f"{f['name']} {f['tstart_s']:.0f}-{f['tstop_s']:.0f} s ({f['n_events']} events)" for f in failed))
    if t_all is None:
        print('bin: no parent window gave probabilities')
        return 1
    t_hp = np.sort(t_all[p > float(b['p_min'])])
    n_min = choose_n(len(t_hp), b['min_photons'])
    bb = None
    if b['scheme'] == 'bblocks':
        import astropy
        t_bb = np.sort(tt[(tt > span[0]) & (tt <= span[1])]) if b['bb_input'] == 'all_events' else t_hp
        bins = make_bins(t_bb, 1, 'bblocks', span=span, p0=float(b['p0']))
        bb = dict(tool=f"astropy.stats.bayesian_blocks(t, fitness='{BB_FITNESS}', p0={float(b['p0']):g})",
                  astropy_version=astropy.__version__, input=b['bb_input'], n_input=int(len(t_bb)),
                  input_definition=('every selected event in the span (prepare/selected_gti.fits, after gtmktime)'
                                    if b['bb_input'] == 'all_events' else f"photons with P > {b['p_min']}"),
                  outer_edges='first and last photon moved 1 ms outwards (within the span)')
    else:
        bins = make_bins(t_hp, n_min, b['scheme'], int(b['per_decade']), span=span)
    rows = []
    for i, (a, c) in enumerate(bins, 1):
        g = overlap(gtis, a, c)
        rows.append(dict(bin=i + 1, name=f'A{i:02d}', tstart_s=float(a), tstop_s=float(c),
                         n_events=int(np.sum((tt > a) & (tt <= c))),
                         n_P_gt_pmin_INT=int(np.sum((t_hp > a) & (t_hp <= c))),
                         good_time_s=float(sum(y - x for x, y in g)), status='ready' if g else 'no_exposure'))
    from .request import effective_sha256
    write_json(target, dict(step='bin', utc=utc_now(), request_sha256=req['_sha256'], effective_sha256=effective_sha256(req),
                            params=b, n_min_used=None if bb else n_min, n_photons_P_gt_pmin=int(len(t_hp)),
                            bayesian_blocks=bb, probabilities_from_parents=used, failed_parents=failed,
                            status='partial' if failed else 'complete', windows=rows))
    print(f"bin: {len(t_hp)} photons with P>{b['p_min']} from {len(used)} parent windows -> {len(rows)} bins "
          + (f"(scheme bblocks, {bb['tool']} on {bb['n_input']} {bb['input']})" if bb else
             f"(scheme {b['scheme']}, >= {n_min} per bin)"))
    for r in rows:
        print(f"  {r['name']:>5} {r['tstart_s']:10.3f}-{r['tstop_s']:10.3f} s  N={r['n_events']:4d}  "
              f"N(P>{b['p_min']})={r['n_P_gt_pmin_INT']:4d}  good={r['good_time_s']:8.2f} s  {r['status']}")
    return 0

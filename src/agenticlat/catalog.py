"""catalog: benchmark against the Fermi-LAT GRB catalog (HEASARC table FERMILGRB, csv export).

Two requests per burst:
  <bn>_catalog.json  the catalog's own windows (GBM, LAT, BEST: like_{gbm,lat,best}_t0/t1) with the catalog's TS,
                     photon flux and index as the reference table -> window-by-window comparison;
  <bn>_auto.json     automatic analysis over the span of the per-trigger FT1 file -> light curve, onset (first photon
                     with P > 0.9, catalog tl0), last such photon (tl1), decay, timing, position.
Column meanings (HEASARC FERMILGRB documentation): tl0/tl1 = first/last photon with P > 0.9 in 100 MeV-100 GeV;
like_*_flux in ph cm^-2 s^-1; T0 = trigger_met.

`compare` collects every burst's results into one table and a figure, and writes NARRATIVE.md per burst.
"""
import csv
import glob
import json
import math
import re
from pathlib import Path

import numpy as np

from .util import utc_now, write_json


def _f(x):
    try:
        v = float(x)
        return v if math.isfinite(v) else None
    except (TypeError, ValueError):
        return None


def load_catalog(path):
    rows = {}
    for r in csv.DictReader(open(path)):
        bn = 'bn' + r['name'].replace('GRB', '').strip()
        rows[bn] = r
    return rows


def _find(data_root, bn, pattern):
    hits = sorted(glob.glob(str(Path(data_root) / bn / pattern.format(bn=bn))))
    return hits[-1] if hits else None          # highest version


def stitch_ft2(coarse, fine, out):
    """One spacecraft file: the 1-s rows of `fine` where it covers, the rows of `coarse` (30-s) outside. The join is
    put on a coarse-row boundary inside the fine coverage, so the gap there is at most one fine row. Only the columns
    both files share are kept (the 1-s pointing files lack LAMBDA and SC_VELOCITY; the Fermitools do not need them).
    Writes `out` and out + '.json' (inputs, sha256, rows used); returns the record."""
    from astropy.io import fits
    from astropy.table import Table, vstack
    from .util import sha256
    c, f = Table.read(coarse, hdu='SC_DATA'), Table.read(fine, hdu='SC_DATA')
    common = [n for n in f.colnames if n in c.colnames]
    c, f = c[common], f[common]
    f0, f1 = float(f['START'].min()), float(f['STOP'].max())
    starts = np.asarray(c['START'], float)
    inside = starts[(starts > f0) & (starts < f1)]
    hi_cut = float(inside.max()) if len(inside) else f1       # coarse rows from here on
    lo_cut = float(inside.min()) if len(inside) else f0       # coarse rows end here (before the fine file)
    before = c[np.asarray(c['STOP'], float) <= lo_cut + 1e-6] if c['START'].min() < f0 else c[:0]
    after = c[starts >= hi_cut - 1e-6]
    mid = f[(np.asarray(f['START'], float) >= (lo_cut if len(before) else f0) - 1e-6)
            & (np.asarray(f['STOP'], float) <= hi_cut + 1e-6)]
    tab = vstack([before, mid, after])
    tab.sort('START')
    with fits.open(fine) as h:
        prim = h[0].copy()
        hdr = h['SC_DATA'].header
    hdu = fits.BinTableHDU(tab, name='SC_DATA')
    for k in ('TELESCOP', 'INSTRUME', 'OBSERVER', 'MJDREFI', 'MJDREFF', 'TIMEUNIT', 'TIMESYS', 'TIMEREF', 'TIMEZERO'):
        if k in hdr:
            hdu.header[k] = hdr[k]
    hdu.header['TSTART'], hdu.header['TSTOP'] = float(tab['START'].min()), float(tab['STOP'].max())
    fits.HDUList([prim, hdu]).writeto(out, overwrite=True)
    rec = dict(coarse=str(coarse), coarse_sha256=sha256(Path(coarse)), fine=str(fine), fine_sha256=sha256(Path(fine)),
               rows_coarse_before=len(before), rows_fine=len(mid), rows_coarse_after=len(after),
               join_MET=[lo_cut, hi_cut], columns=common, out_sha256=sha256(Path(out)))
    Path(str(out) + '.json').write_text(json.dumps(rec, indent=1))
    return rec


def make_requests(catalog_csv, data_root, out_dir, bns=None, catalog_xml=None):
    from astropy.io import fits
    cat = load_catalog(catalog_csv)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    if catalog_xml:            # requests resolve relative paths against their own folder: write it absolute
        catalog_xml = str(Path(catalog_xml).resolve())
    made, skipped = [], []
    for bn in (bns or sorted(cat)):
        r = cat.get(bn)
        if r is None:
            skipped.append((bn, 'not in catalog'))
            continue
        # per-trigger products, else the LAT data server's files (scripts/fetch_lat_data.py: Extended events + 30-s
        # spacecraft file of one query)
        ev = sorted(glob.glob(str(Path(data_root) / bn / 'L*_EV*.fits'))) or \
            sorted(glob.glob(str(Path(data_root) / bn / 'L*_PH*.fits')))      # a long query comes in several files
        ft1 = _find(data_root, bn, 'gll_ft1_tr_{bn}_v*.fit*') or (ev if len(ev) > 1 else (ev[0] if ev else None))
        ft2 = _find(data_root, bn, 'gll_ft2_tr_{bn}_v*.fit*') or _find(data_root, bn, 'L*_SC*.fits')
        pt = _find(data_root, bn, 'gll_pt_{bn}_v*.fit*')      # 1-s pointing (FT2 format), e.g. from an LLE package
        stitched = None
        weekly = _find(data_root, bn, 'gll_1s_weekly_{bn}.fits')   # 1-s rows cut from the HEASARC weekly files
        if weekly:                                           # (PI 5 Dec 2026): the only spacecraft file then
            ft2, pt = weekly, None
        expo = 'cube' if weekly else None   # 1-s rows over long spans make direct FT2 integration far too slow; the
        # livetime cube agrees with direct integration within 1% for 1-s pointing (exposure test; PI 5 Dec 2026)
        if pt and ft2 and Path(ft2).name.startswith('L'):    # data-server 30-s file + 1-s file: stitch them
            with fits.open(ft2) as hc, fits.open(pt) as hf:
                c_end, f_end = float(hc['SC_DATA'].data['STOP'].max()), float(hf['SC_DATA'].data['STOP'].max())
                c_beg, f_beg = float(hc['SC_DATA'].data['START'].min()), float(hf['SC_DATA'].data['START'].min())
            if c_end > f_end + 1 or c_beg < f_beg - 1:
                stitched = str(Path(data_root) / bn / f'ft2_stitched_{bn}.fits')
                if not Path(stitched).exists():
                    stitch_ft2(ft2, pt, stitched)
        ft2 = ft2 or pt
        if not (ft1 and ft2):
            skipped.append((bn, 'no FT1 or no spacecraft file on disk'))
            continue
        t0 = _f(r['trigger_met'])
        span_end = -1e30
        for f1 in (ft1 if isinstance(ft1, list) else [ft1]):
            with fits.open(f1) as h:
                span_end = max(span_end, float(h['EVENTS'].header['TSTOP']) - t0)
        with fits.open(stitched or ft2) as h:              # the span must also lie inside the spacecraft file
            span_end = min(span_end, float(h['SC_DATA'].data['STOP'].max()) - t0)
        irf_key = (r.get('irfs') or 'P8_TRANSIENT020E').strip().lower()   # the catalog's event class per burst
        zen = _f(r.get('zenith'))
        limb = zen is not None and zen > 100.0 - 12.0                     # zmax - roi with the default cuts
        gname = (r.get('gcn_name') or '').strip()
        if not re.fullmatch(r'GRB ?\d{6}[A-Z]{0,2}', gname):   # the table holds malformed names, e.g. 'GRB90510.0'
            gname = r['name'].strip()
        event = dict(name=gname, trigger_id=bn, t0_met=t0, t0_source='FERMILGRB trigger_met',
                     ra_deg=_f(r['ra']), dec_deg=_f(r['dec']), pos_err_deg=_f(r.get('error_radius')),
                     position_source='FERMILGRB ra/dec')
        data = dict(ft1=[str(Path(f).resolve()) for f in ft1] if isinstance(ft1, list) else str(Path(ft1).resolve()),
                    ft2=str(Path(stitched or ft2).resolve()))
        if pt and not stitched:
            data['ft2_fine'] = str(Path(pt).resolve())
        an_common = dict(irf_key=irf_key, **(dict(catalog_xml=catalog_xml) if catalog_xml else {}))
        if expo:
            an_common['exposure'] = expo
        if limb:   # burst near the Earth's limb at trigger: photon zenith cut with the same cut in the livetime cube
            an_common.update(roicut=False, exposure='cube')
        # catalog windows
        wins, ref = [], []
        for tag in ('gbm', 'lat', 'best'):
            a, b = _f(r.get(f'like_{tag}_t0')), _f(r.get(f'like_{tag}_t1'))
            if a is None or b is None or not b > a:
                continue
            wins.append(dict(name=tag.upper(), t0=a, t1=b))
            ref.append(dict(name=tag.upper(), t0=a, t1=b, TS=_f(r.get(f'like_{tag}_ts')),
                            index=_f(r.get(f'like_{tag}_grbindex')), index_err=_f(r.get(f'like_{tag}_grbindex_error')),
                            flux=_f(r.get(f'like_{tag}_flux')), flux_err=_f(r.get(f'like_{tag}_flux_error'))))
        if wins:
            from astropy.table import Table
            t = Table(rows=[{k: (np.nan if v is None else v) for k, v in x.items()} for x in ref])
            t.meta.update(label='Fermi-LAT GRB catalog (FERMILGRB)', flux_kind='photon flux 0.1-100 GeV [ph cm^-2 s^-1]',
                          tl0=_f(r.get('tl0')), tl1=_f(r.get('tl1')))
            t.write(out / f'{bn}_catalog_reference.ecsv', overwrite=True)
            write_json(out / f'{bn}_catalog.json', dict(
                event=event, data=data, analysis=dict(an_common, windows=wins, ts_detect=10),
                reference=dict(table=f'{bn}_catalog_reference.ecsv', label='LAT GRB catalog'),
                note='Benchmark: the catalog windows (GBM, LAT, BEST).'))
        write_json(out / f'{bn}_auto.json', dict(
            event=event, data=data, analysis=dict(an_common, windows='auto', binning=dict(span=[0.0, span_end])),
            evolution=dict(t0_met=t0, t0_source='FERMILGRB trigger_met'),
            note='Benchmark: automatic analysis over the span of the per-trigger FT1 file.'))
        made.append(bn)
    print(f'catalog: requests for {len(made)} bursts in {out}; skipped {len(skipped)}')
    for bn, why in skipped[:20]:
        print(f'  skipped {bn}: {why}')
    return made, skipped


def narrative(out):
    """Plain account of what the agent did and found in one run (written from the run's own files)."""
    out = Path(out)
    s = json.loads((out / 'summary.json').read_text())
    h = s['headline']
    cd = json.loads((out / 'check_data.json').read_text()) if (out / 'check_data.json').exists() else {}
    lines = [f"# {s['event']}: what the agent did", '', f"Run made {s['made_utc']}; status **{s['status']}**; "
             f"steps: {', '.join(s['steps_done'])}.", '']
    warn = [f for f in cd.get('findings', []) if f.get('level') != 'ok']
    lines += ['## Data check', f"{len(cd.get('findings', []))} checks, {len(warn)} not ok."] + \
             [f"- {f['level']}: {f['check']}: {f['detail']}" for f in warn] + ['']
    b = h.get('binning')
    lines += ['## Time windows', (f"Automatic: {b['n_bins']} Bayesian blocks (p0 {b.get('p0')}, input "
                                  f"{b.get('bb_input')}, {b.get('n_bb_input')} events)." if b.get('scheme') == 'bblocks'
                                  else f"Automatic: {b['n_photons_P_gt_pmin']} photons with P > 0.9 from the parent "
                                  f"windows, {b['n_bins']} bins of >= {b['n_min']} ({b['scheme']}).") if b else
              f"{h['n_windows']} windows given in the request.", f"{h['n_detected']} of {h['n_windows']} detected "
              f"(TS >= threshold); failed: {h['failed'] or 'none'}.", '']
    c = s.get('comparison') or {}
    if c.get('n_matched'):
        f3 = lambda v: 'n/a' if v is None else f'{v:.3f}'
        lines += ['## Comparison with the reference', f"{c['reference']}: {c['n_matched']} windows; median TS ratio "
                  f"{f3(c.get('median_TS_ratio'))}, median flux ratio {f3(c.get('median_flux_ratio'))} "
                  f"(over {c.get('n_flux', 'all')} windows detected in both), largest index difference "
                  f"{c.get('max_abs_index_diff_sigma')} sigma.", '']
    t, d, L = h.get('timing'), h.get('decay'), h.get('localization')
    if t:
        lines += ['## Onset and duration', f"Onset {t['onset_s']:.2f} s after T0; T05 {t['T05']:.1f} s, T95 {t['T95']:.1f} s"
                  f"{' (lower limit)' if t['T95_is_lower_limit'] else ''}.", '']
    if d and d.get('PL_alpha') is not None:
        lines += ['## Decay', f"Preferred {d['preferred']}; PL alpha {d['PL_alpha']:.2f}" +
                  (f"; BPL alpha1 {d['BPL']['alpha1']:.2f}, alpha2 {d['BPL']['alpha2']:.2f}, t_b {d['BPL']['t_break']:.1f} s"
                   if d.get('BPL') else '') + f"; T0 = {d['T0_decay_source']}.", '']
    if L:
        lines += ['## Position', f"RA {L['best_ra_deg']:.3f}, Dec {L['best_dec_deg']:.3f}, r90 {L['stat_radii_deg']['0.9']:.3f} deg "
                  f"(stat), {L['offset_from_request_deg']:.3f} deg from the input position.", '']
    if s.get('warnings'):
        lines += ['## Warnings'] + [f'- {w}' for w in s['warnings'][:15]] + ['']
    (out / 'NARRATIVE.md').write_text('\n'.join(lines))
    return out / 'NARRATIVE.md'


def compare(runs_root, catalog_csv, out_dir):
    """Population comparison: agent vs catalog, window by window, and onset / last photon vs tl0 / tl1."""
    from astropy.table import Table
    cat = load_catalog(catalog_csv)
    root, out = Path(runs_root), Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for d in sorted(root.glob('bn*_catalog')):
        bn = d.name.split('_')[0]
        cmp = d / 'report' / 'comparison.ecsv'
        if (d / 'summary.json').exists():
            narrative(d)
        if not cmp.exists():
            rows.append(dict(bn=bn, window='-', status='no comparison'))
            continue
        for r in Table.read(cmp):
            ul_either = (bool(r['agent_upper_limit']) or bool(r['ref_upper_limit'])) if 'agent_upper_limit' in r.colnames \
                else bool(float(r['TS_agent']) < 10 or float(r['TS_ref']) < 10)
            rows.append(dict(bn=bn, window=str(r['name']), status='ok', TS_agent=float(r['TS_agent']),
                             TS_cat=float(r['TS_ref']), flux_ratio=float(r['flux_ratio']), upper_limit_either=ul_either,
                             index_agent=float(r['index_agent']), index_cat=float(r['index_ref']),
                             index_diff_sigma=float(r['index_diff_sigma'])))
    onset = []
    for d in sorted(root.glob('bn*_auto')):
        bn = d.name.split('_')[0]
        if (d / 'summary.json').exists():
            narrative(d)
        ph = d / 'report' / 'photons.ecsv'
        if not ph.exists() or bn not in cat:
            continue
        p = Table.read(ph)
        hp = p[p['P_GRB'] > 0.9]
        hp = hp[hp['t'] > 0]
        if len(hp):
            onset.append(dict(bn=bn, tl0_agent=float(hp['t'].min()), tl0_cat=_f(cat[bn].get('tl0')),
                              tl1_agent=float(hp['t'].max()), tl1_cat=_f(cat[bn].get('tl1')), n_hp=len(hp)))
    if rows:
        Table(rows=[{k: r.get(k, np.nan) for k in ('bn', 'window', 'status', 'TS_agent', 'TS_cat', 'flux_ratio',
                                                    'index_agent', 'index_cat', 'index_diff_sigma')} for r in rows]
              ).write(out / 'catalog_windows.ecsv', overwrite=True)
    if onset:
        Table(rows=[{k: (np.nan if v is None else v) for k, v in o.items()} for o in onset]).write(
            out / 'catalog_tl0_tl1.ecsv', overwrite=True)
    ok = [r for r in rows if r['status'] == 'ok']
    summ = dict(made_utc=utc_now(), n_bursts=len({r['bn'] for r in rows}), n_windows=len(ok),
                median_flux_ratio=float(np.nanmedian([r['flux_ratio'] for r in ok if not r.get('upper_limit_either')]))
                if [r for r in ok if not r.get('upper_limit_either')] else None,
                n_flux=sum(not r.get('upper_limit_either') for r in ok),
                n_flux_excluded_upper_limit=sum(bool(r.get('upper_limit_either')) for r in ok),
                median_TS_ratio=float(np.nanmedian([r['TS_agent'] / r['TS_cat'] for r in ok if r['TS_cat']])) if ok else None,
                n_onset=len(onset))
    write_json(out / 'catalog_summary.json', summ)
    print(f"compare: {summ['n_bursts']} bursts, {summ['n_windows']} windows; median flux ratio "
          f"{summ['median_flux_ratio']}, median TS ratio {summ['median_TS_ratio']}; onset for {len(onset)} bursts")
    return 0

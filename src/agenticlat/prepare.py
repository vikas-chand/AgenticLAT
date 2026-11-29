"""prepare: event selection, good time intervals, frozen field-source catalogue, window table.

Provenance: GRB 261029A results/lat/scripts/setup_analysis.py (2026-10-29), itself adapted from
an earlier single-burst analysis (setup_3d.py). Changes: parameters come from the request (ROI, energy band,
class, zenith cut, catalogue radius, windows) instead of module constants; one event class per run;
the observability plot is left out. Selection sequence unchanged: gtselect -> gtmktime with the
quality filter and roicut=yes -> 4FGL point sources inside the catalogue radius, all parameters frozen.
"""
import copy
import json
import os
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

from .util import angsep_deg, overlap, sha256, utc_now, write_json


def runtime_env(out):
    """Private PFILES / matplotlib / gtburst folders per run, so parallel runs never share state."""
    rt = Path(out) / 'runtime'
    for d in ('pfiles', 'mpl', 'tmp', 'gtburst'):
        (rt / d).mkdir(parents=True, exist_ok=True)
    os.environ.update(PFILES=f"{rt / 'pfiles'};{os.environ['FERMI_DIR']}/syspfiles",
                      MPLCONFIGDIR=str(rt / 'mpl'), TMPDIR=str(rt / 'tmp'),
                      GTBURST_DATA=str(rt / 'gtburst'))


def designation_position(name):
    """Approximate (RA, Dec) in deg from a 4FGL designation 'J hhmm.m+ddmm' (good to about 0.1 deg), or None."""
    import re
    m = re.search(r'J(\d{2})(\d{2}\.\d)([+-])(\d{2})(\d{2})', name or '')
    if not m:
        return None
    ra = 15.0 * (int(m.group(1)) + float(m.group(2)) / 60.0)
    dec = (int(m.group(4)) + int(m.group(5)) / 60.0) * (1 if m.group(3) == '+' else -1)
    return ra, dec


def frozen_catalog(xml_in, ra, dec, radius, xml_out):
    """Copy the catalog sources within `radius` deg with every parameter frozen. Sources with a spatial template
    (SpatialMap, no RA/DEC parameters) are NOT modelled; each is returned with its approximate centre from its
    designation, so a field near one can be flagged. Returns (rows, skipped)."""
    root = ET.parse(xml_in).getroot()
    lib = ET.Element('source_library', title='4FGL field sources, all parameters frozen')
    rows, skipped = [], []
    for src in root.findall('source'):
        spatial = src.find('spatialModel')
        pars = {v.get('name'): float(v.get('value')) * float(v.get('scale', '1'))
                for v in spatial.findall('parameter')}
        if 'RA' not in pars or 'DEC' not in pars:
            # extended sources with a spatial template carry no RA/DEC parameters; not modelled
            pos = designation_position(src.get('name'))
            skipped.append(dict(name=src.get('name'), template=spatial.get('file'),
                                approx_ra_deg=pos[0] if pos else None, approx_dec_deg=pos[1] if pos else None,
                                separation_deg=float(angsep_deg(pos[0], pos[1], ra, dec)) if pos else None))
            continue
        sep = float(angsep_deg(pars['RA'], pars['DEC'], ra, dec))
        if sep > radius:
            continue
        node = copy.deepcopy(src)
        for p in node.findall('.//parameter'):
            p.set('free', '0')
            for k in ('priormean', 'priorsigma'):
                p.attrib.pop(k, None)
        lib.append(node)
        rows.append(dict(name=src.get('name'), ra_deg=pars['RA'], dec_deg=pars['DEC'],
                         separation_deg=sep, spectrum=src.find('spectrum').get('type')))
    ET.ElementTree(lib).write(xml_out, encoding='unicode', xml_declaration=True)
    return rows, skipped


def run(req, out):
    import numpy as np
    from astropy.io import fits
    from astropy.table import Table
    from GtBurst.IRFS import IRFS

    out = Path(out)
    work = out / 'prepare'
    summary_path = work / 'prepare_summary.json'
    from .request import effective_sha256
    cd_now = json.loads((out / 'check_data.json').read_text()) if (out / 'check_data.json').exists() else {}
    inputs_now = sorted((f['role'], f['sha256']) for f in cd_now.get('files', []))
    if summary_path.exists():
        old = json.loads(summary_path.read_text())
        same = (old.get('request_sha256') == req['_sha256'] and old.get('effective_sha256') == effective_sha256(req)
                and sorted(map(tuple, old.get('inputs_sha256', []))) == inputs_now)
        if same:
            print(f'prepare: already done for this request and these inputs ({summary_path}); reused')
            return 0
        print(f'prepare: {summary_path} exists for a different request, settings or input files; use a new --out folder')
        return 2
    # Gate: prepare only after check-data passed for this exact request.
    cd_path = out / 'check_data.json'
    cd = json.loads(cd_path.read_text()) if cd_path.exists() else {}
    if cd.get('status') == 'refused' or cd.get('request_sha256', req['_sha256']) != req['_sha256'] or not cd:
        print(f'prepare: refused; run check-data for this request first and resolve any REFUSE ({cd_path})')
        return 2
    work.mkdir(parents=True, exist_ok=True)
    runtime_env(out)
    ev, an = req['event'], req['analysis']
    t0, ra, dec = float(ev['t0_met']), float(ev['ra_deg']), float(ev['dec_deg'])
    irf = IRFS[an['irf_key']]
    evclass = int(irf.evclass)
    wins = an['windows']
    tmin = t0 + min(w['t0'] for w in wins)
    tmax = t0 + max(w['t1'] for w in wins)

    commands = []
    lst = work / 'events.txt'
    lst.write_text('\n'.join(req['data']['ft1']) + '\n')
    sel, mkt = work / 'selected.fits', work / 'selected_gti.fits'
    infile = f'@{lst}' if len(req['data']['ft1']) > 1 else req['data']['ft1'][0]
    cmd = ['gtselect', f'infile={infile}', f'outfile={sel}', f'ra={ra}', f'dec={dec}',
           f"rad={an['roi_deg']}", f'tmin={tmin}', f'tmax={tmax}', f"emin={an['emin_mev']}",
           f"emax={an['emax_mev']}", 'zmin=0', f"zmax={an['zmax_deg']}", f'evclass={evclass}',
           f"evtype={an['evtype']}", 'convtype=-1', 'clobber=no']
    subprocess.run(cmd, check=True)
    commands.append(cmd)
    cmd = ['gtmktime', f"scfile={req['data']['ft2']}", f'evfile={sel}', f'outfile={mkt}',
           f"filter={an['gti_filter']}", f"roicut={'yes' if an['roicut'] else 'no'}",
           'apply_filter=yes', 'overwrite=no', 'header_obstimes=yes', 'tstart=0', 'tstop=0', 'clobber=no']
    subprocess.run(cmd, check=True)
    commands.append(cmd)
    with fits.open(mkt) as h:
        evd = h['EVENTS'].data.copy()
        gtis = [(float(a) - t0, float(b) - t0) for a, b in zip(h['GTI'].data['START'], h['GTI'].data['STOP'])]
    tt = np.array(evd['TIME'], float) - t0

    cat_rows, skipped, cat_xml = [], [], None
    if an.get('catalog_xml'):
        cat_xml = work / 'catalog_roi.xml'
        cat_rows, skipped = frozen_catalog(an['catalog_xml'], ra, dec, float(an['catalog_radius_deg']), cat_xml)
        if cat_rows:
            Table(rows=cat_rows).write(work / 'catalog_sources.ecsv', overwrite=True)

    rows = []
    for i, w in enumerate(wins, 1):
        g = overlap(gtis, w['t0'], w['t1'])
        rows.append(dict(bin=i, name=w['name'], tstart_s=w['t0'], tstop_s=w['t1'],
                         n_events=int(np.sum((tt > w['t0']) & (tt <= w['t1']))),
                         good_time_s=float(sum(b - a for a, b in g)),
                         status='ready' if g else 'no_exposure'))
    Table(rows=rows).write(work / 'windows.ecsv', overwrite=True)
    summary = dict(step='prepare', utc=utc_now(), request=req['_path'], request_sha256=req['_sha256'],
                   effective_sha256=effective_sha256(req), inputs_sha256=inputs_now,
                   t0_met=t0, position_deg=[ra, dec], irf_key=an['irf_key'], irf=irf.name, evclass=evclass,
                   selected=dict(path=str(mkt), sha256=sha256(mkt), n_events=len(evd)),
                   ft2_path=req['data']['ft2'], gtis_relative_s=gtis,
                   catalog=dict(path=str(cat_xml) if cat_xml else None,
                                sha256=sha256(cat_xml) if cat_xml else None,
                                n_point_sources=len(cat_rows), n_extended_skipped=len(skipped),
                                extended_templates_not_modelled_in_field=[
                                    s for s in skipped if s['separation_deg'] is None
                                    or s['separation_deg'] <= float(an['catalog_radius_deg'])]),
                   windows=rows, commands=commands)
    write_json(summary_path, summary)
    ready = sum(r['status'] == 'ready' for r in rows)
    near = summary['catalog']['extended_templates_not_modelled_in_field']
    if near:
        print('prepare: WARNING extended template source(s) within the field are NOT in the sky model: '
              + ', '.join(f"{x['name']} (centre ~{x['separation_deg']:.1f} deg away)" if x['separation_deg'] is not None
                          else x['name'] for x in near))
    print(f"prepare  {ev['name']}: {len(evd)} events after cuts; {len(gtis)} good-time intervals; "
          f"{len(cat_rows)} frozen field sources; {ready} of {len(rows)} windows have exposure")
    for r in rows:
        print(f"  {r['name']:>14}  {r['tstart_s']:9.2f}-{r['tstop_s']:9.2f} s  N={r['n_events']:4d}  "
              f"good={r['good_time_s']:8.2f} s  {r['status']}")
    return 0

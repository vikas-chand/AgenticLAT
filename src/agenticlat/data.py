"""check-data: validate the request against the files before any analysis.

Every finding is ok / warn / refuse. A single refuse stops the run (exit 2).
Read-only: nothing is written except the report in the run folder.
"""
import os
import re
from pathlib import Path

from .util import angsep_deg, fermitools_versions, sha256, utc_now, write_json


def diffuse_templates(irf):
    """(galactic, isotropic) template paths the fits use, for a GtBurst IRF entry. Needs FERMI_DIR."""
    gal = Path(os.environ['FERMI_DIR']) / 'refdata/fermi/galdiffuse/gll_iem_v07.fits'
    return gal, gal.parent / irf.isotropicTemplate.split(',')[-1].strip()


def _class_bits(header):
    for k in header:
        if k.startswith('DSTYP'):
            m = re.match(r'BIT_MASK\(EVENT_CLASS,(\d+),', str(header[k]))
            if m:
                return int(m.group(1))
    return None


def _dss(header, prefix):
    for k in header:
        if k.startswith('DSTYP') and str(header[k]).startswith(prefix):
            return str(header['DSVAL' + k[5:]])
    return None


def heavy_env_status():
    """Is the fermitools environment active? (The bin/agenticlat launcher sets it.)"""
    fd = os.environ.get('FERMI_DIR')
    ok = bool(fd) and Path(fd).is_dir() and bool(os.environ.get('CALDB'))
    return ok, fd


def ft1_coverage(spans, all_times, wlo, whi):
    """Findings (level, check, detail) for FT1 time coverage over the UNION of the files (time-partitioned files are
    valid input) and for events shared between files. spans: [(tstart, tstop, name)] relative to T0."""
    import numpy as np
    out = []
    if not spans:
        return out
    gaps, cur = [], wlo
    for a, b, _ in sorted(spans):
        if a > cur + 1e-6 and cur < whi:
            gaps.append((cur, min(a, whi)))
        cur = max(cur, b)
    if cur < whi - 1e-6:
        gaps.append((cur, whi))
    if gaps:
        out.append(('refuse', 'ft1 coverage', f'windows span {wlo:g}-{whi:g} s; the FT1 file(s) leave gaps: '
                    + ', '.join(f'{a:.1f}-{b:.1f} s' for a, b in gaps)))
    else:
        out.append(('ok', 'ft1 coverage', f'{len(spans)} file(s) cover the windows {wlo:g}-{whi:g} s'))
    if len(spans) > 1:
        tt_all = np.concatenate(all_times) if all_times else np.array([])
        ndup = int(len(tt_all) - len(np.unique(tt_all)))
        ss = sorted(spans)
        over = [(x[2], y[2]) for x, y in zip(ss[:-1], ss[1:]) if y[0] < x[1] - 1e-6]
        if ndup:
            out.append(('refuse', 'ft1 duplicates', f'{ndup} events appear in more than one FT1 file (same TIME); '
                        'they would be counted twice'))
        elif over:
            out.append(('warn', 'ft1 overlap', 'FT1 files overlap in time without shared events: '
                        + ', '.join(f'{a}/{b}' for a, b in over)))
    return out


def check(req):
    import numpy as np
    from astropy.io import fits
    from GtBurst.IRFS import IRFS  # noqa: F401  (imported only to fail early if the env is wrong)

    F = []

    def add(level, name, detail):
        F.append(dict(level=level, check=name, detail=detail))

    ev, an = req['event'], req['analysis']
    t0 = float(ev['t0_met'])
    ok, fd = heavy_env_status()
    add('ok' if ok else 'refuse', 'environment',
        f'FERMI_DIR={fd}' if ok else 'fermitools variables not set: run through bin/agenticlat')

    irf_key = an['irf_key']
    if irf_key not in IRFS:
        add('refuse', 'irf', f'unknown GtBurst IRF key {irf_key!r}')
        evclass = None
    else:
        irf = IRFS[irf_key]
        evclass = int(irf.evclass)
        add('ok', 'irf', f'{irf_key} -> {irf.name}, evclass {evclass}')

    wins = an['windows']
    wlo = min(w['t0'] for w in wins)
    whi = max(w['t1'] for w in wins)

    files = []
    all_times = []
    spans = []
    for p in req['data']['ft1']:
        if not Path(p).is_file():
            add('refuse', 'ft1', f'missing: {p}')
            continue
        files.append(dict(role='ft1', path=p, bytes=Path(p).stat().st_size, sha256=sha256(p)))
        with fits.open(p) as h:
            H = h['EVENTS'].header
            n = len(h['EVENTS'].data)
            tt = np.array(h['EVENTS'].data['TIME'], float) - t0
            all_times.append(tt)
            tstart, tstop = float(H['TSTART']) - t0, float(H['TSTOP']) - t0
            trig = h[0].header.get('TRIGTIME', H.get('TRIGTIME'))
            ra_obj = h[0].header.get('RA_OBJ', H.get('RA_OBJ'))
            dec_obj = h[0].header.get('DEC_OBJ', H.get('DEC_OBJ'))
            mask = _class_bits(H)
            pos = _dss(H, 'POS(RA,DEC)')
            ene = _dss(H, 'ENERGY')
        add('ok', 'ft1 events', f'{Path(p).name}: {n} events, covers {tstart:.1f} to {tstop:.1f} s')
        spans.append((tstart, tstop, Path(p).name))
        if mask is not None and evclass is not None:
            # P8R3 standard classes (bits 1-1024) are nested: a file cut on a looser class
            # still holds every stricter one. gtselect re-checks this when it runs.
            std = mask & 0x7FF
            loosest = std & -std if std else None
            if mask & evclass or (loosest and evclass >= loosest and evclass <= 0x7FF):
                add('ok', 'event class', f'file mask {mask} holds requested evclass {evclass}')
            else:
                add('refuse', 'event class', f'file mask {mask} does not hold requested evclass {evclass}')
        if pos:
            m = re.match(r'circle\(([-\d.]+),([-\d.]+),([-\d.]+)\)', pos)
            if m:
                cra, cdec, crad = map(float, m.groups())
                sep = float(angsep_deg(cra, cdec, ev['ra_deg'], ev['dec_deg']))
                short = float(an['roi_deg']) + sep - crad
                if short > 1e-6:
                    # Even a sliver is fatal: two partly overlapping acceptance cones make gtexpmap
                    # abort with "RoiCuts::sortCuts" (found 26 Nov: a 0.0003 deg offset between 12 deg cones).
                    add('refuse', 'roi', f'file ROI {crad} deg centred {sep:.4f} deg away: a {short:.4f} deg sliver of the '
                        f'{an["roi_deg"]} deg ROI lies outside the file, and gtexpmap cannot handle partly overlapping '
                        + (f'cones; use the file ROI centre as the position, or a ROI of at most {crad - sep:.4f} deg'
                           if crad - sep > 0 else 'cones; the request position lies outside the file ROI: check the '
                           'position (sign of the declination, units) or use the file ROI centre'))
                else:
                    add('ok', 'roi', f'file ROI {crad} deg, centre {sep:.3f} deg from the request position')
        if ene:
            lo, hi = map(float, ene.split(':'))
            if lo > float(an['emin_mev']) + 1e-6 or hi < float(an['emax_mev']) - 1e-6:
                add('refuse', 'energy', f'file holds {lo:g}-{hi:g} MeV; request asks {an["emin_mev"]:g}-{an["emax_mev"]:g} MeV')
            else:
                add('ok', 'energy', f'file holds {lo:g}-{hi:g} MeV')
        if trig is not None and abs(float(trig) - t0) > 1e-3:
            add('warn', 't0', f'request t0 {t0:.3f} differs from the file TRIGTIME {float(trig):.3f} by {t0 - float(trig):+.3f} s; the request value is used')
        if ra_obj is not None:
            sep = float(angsep_deg(float(ra_obj), float(dec_obj), ev['ra_deg'], ev['dec_deg']))
            add('ok' if sep < 0.05 else 'warn', 'position', f'request position is {sep:.4f} deg from the file RA_OBJ/DEC_OBJ')

    for f in ft1_coverage(spans, all_times, wlo, whi):
        add(*f)

    p = req['data']['ft2']
    if not Path(p).is_file():
        add('refuse', 'ft2', f'missing: {p}')
    else:
        files.append(dict(role='ft2', path=p, bytes=Path(p).stat().st_size, sha256=sha256(p)))
        with fits.open(p) as h:
            s = h['SC_DATA'].data
            a = np.array(s['START'], float) - t0
            b = np.array(s['STOP'], float) - t0
            zra = np.array(s['RA_ZENITH'], float) if 'RA_ZENITH' in s.columns.names else None
            zdec = np.array(s['DEC_ZENITH'], float) if 'DEC_ZENITH' in s.columns.names else None
        cad = float(np.median(b - a))
        add('ok', 'ft2 rows', f'{len(a)} rows, cadence {cad:g} s, covers {a.min():.1f} to {b.max():.1f} s')
        if wlo < a.min() - 1e-6 or whi > b.max() + 1e-6:
            add('refuse', 'ft2 coverage', f'windows span {wlo:g}-{whi:g} s; FT2 covers {a.min():.1f}-{b.max():.1f} s')
        gaps = np.where(a[1:] - b[:-1] > 1e-3)[0]
        inside = [(float(b[i]), float(a[i + 1])) for i in gaps if b[i] < whi and a[i + 1] > wlo]
        if inside:
            add('warn', 'ft2 gaps', f'{len(inside)} gaps inside the windows, first {inside[0][0]:.1f}-{inside[0][1]:.1f} s')
        # limb: with roicut, a window keeps good time only while the whole ROI is above the zenith limit, i.e. while
        # the source zenith angle < zmax - roi (GRB 190114C, zenith 91 deg at trigger, lost every window)
        if zra is not None and an.get('roicut', True):
            zlim = float(an['zmax_deg']) - float(an['roi_deg'])
            zen = angsep_deg(zra, zdec, ev['ra_deg'], ev['dec_deg'])
            dead = []
            for w in wins:
                m = (b > w['t0']) & (a < w['t1'])
                if m.any() and np.all(zen[m] > zlim):
                    dead.append(w['name'])
            zt0 = float(zen[np.argmin(np.abs(a))])
            if dead and len(dead) == len(wins):
                add('refuse', 'limb', f'source zenith > {zlim:g} deg (zmax - roi) in every window (zenith at T0 '
                    f'{zt0:.1f} deg): the ROI cut leaves no good time. Use limb mode: analysis.roicut false with analysis.exposure '
                    f'"cube" (photon zenith cut, the same cut in the livetime cube)')
            elif dead:
                add('warn', 'limb', f'{len(dead)} of {len(wins)} windows lose all good time to the ROI zenith cut '
                    f'(source zenith > {zlim:g} deg): {", ".join(dead[:6])}')
            else:
                add('ok', 'limb', f'source zenith at T0 {zt0:.1f} deg (ROI cut limit {zlim:g} deg)')
        short = [w['name'] for w in wins if (w['t1'] - w['t0']) < cad]
        if short:
            add('warn', 'short windows', f'{len(short)} of {len(wins)} windows are shorter than one {cad:g}-s FT2 row; '
                'their exposure comes from a fraction of one row')

    cat = an.get('catalog_xml')
    if cat:
        if Path(cat).is_file():
            files.append(dict(role='catalog', path=cat, bytes=Path(cat).stat().st_size, sha256=sha256(cat)))
            add('ok', 'catalog', Path(cat).name)
        else:
            add('refuse', 'catalog', f'missing: {cat}')
    else:
        add('warn', 'catalog', 'no catalogue XML: field sources are not modelled')

    # The comparison table is read only by the report, after the fits: check it here so a wrong path is refused before
    # any fitting. It is not a fit input, so it stays out of `files` (and out of the fit identity).
    ref = (req.get('reference') or {}).get('table')
    if ref:
        if Path(ref).is_file():
            add('ok', 'reference', f'{Path(ref).name} (comparison table; sha256 {sha256(ref)[:12]})')
        else:
            add('refuse', 'reference', f'comparison table missing: {ref}')

    # The diffuse templates and the Fermitools packages are inputs too: hash them so a changed file at the same path
    # is never mixed with old results (2nd referee report, 1.3).
    software = fermitools_versions()
    if ok and evclass is not None:
        gal, iso = diffuse_templates(irf)
        for role, p in (('galactic_template', None if an['galactic'] == 'none' else gal), ('isotropic_template', iso)):
            if p is None:
                continue
            if p.is_file():
                files.append(dict(role=role, path=str(p), bytes=p.stat().st_size, sha256=sha256(p)))
            else:
                add('refuse', 'templates', f'missing {role}: {p}')
        add('ok', 'software', ', '.join(software or ['fermitools version not found']))

    if all_times:
        tt = np.concatenate(all_times)
        counts = [int(np.sum((tt > w['t0']) & (tt <= w['t1']))) for w in wins]
        empty = [w['name'] for w, c in zip(wins, counts) if c == 0]
        add('ok', 'windows', f'{len(wins)} windows, {wlo:g} to {whi:g} s; raw events per window '
            f'min {min(counts)}, median {int(np.median(counts))}, max {max(counts)}')
        if empty:
            add('warn', 'empty windows', f'{len(empty)} windows hold no raw events: {", ".join(empty[:6])}')

    status = 'refused' if any(f['level'] == 'refuse' for f in F) else 'ok'
    report = dict(step='check-data', status=status, utc=utc_now(), event=ev,
                  request=req['_path'], request_sha256=req['_sha256'], files=files, software=software, findings=F)
    return report


def run(req, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rep = check(req)
    write_json(out / 'check_data.json', rep)
    mark = {'ok': '  ok  ', 'warn': ' WARN ', 'refuse': 'REFUSE'}
    print(f"check-data  {req['event']['name']}  ->  {rep['status'].upper()}")
    for f in rep['findings']:
        print(f"  [{mark[f['level']]}] {f['check']}: {f['detail']}")
    return 2 if rep['status'] == 'refused' else 0

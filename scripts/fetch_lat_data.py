#!/usr/bin/env python3
"""Fetch LAT data for catalogue bursts (PI OK 5 Dec 2026: pilot of 10, then the rest).

Per burst, into data/sample/<bn>/:
- events: FSSC LAT data server, "Extended" files (all event classes, so the catalogue's TRANSIENT010E/020E classes are
  present), 15 deg around the catalogue position, 100 MeV-100 GeV, from T0 - 100 s to T0 + max(10 ks, 1.2 tl1 + 1 ks);
  the 30-s spacecraft file of the same query.
- 1-s pointing: gll_pt_<bn>_v*.fit from HEASARC fermi/data/lat/triggers/<year>/<bn>/current/ when it exists.
- 1-s pointing for the whole analysis span (PI 5 Dec 2026, 3rd-round review of the paper): the HEASARC weekly
  1-s spacecraft file(s) covering T0 - 200 s to the end of the event query + 200 s, cached in data/weekly_1s/, cut to
  data/sample/<bn>/gll_1s_weekly_<bn>.fits (FT2 format, all columns) with a .json record (`--weekly-1s`).
Pattern of the FSSC query from Projects/FBOTs_LAT/data/download_ft1_windows.py (ported, not imported).
Writes data/sample/<bn>/FETCH.json (query, files, sizes, sha256). Already fetched bursts are skipped.

  python scripts/fetch_lat_data.py --catalog data/catalog/fermilgrb.csv bn090902462 bn130427324 ...
"""
import argparse
import csv
import hashlib
import json
import re
import sys
import time
from pathlib import Path

import requests

FSSC = 'https://fermi.gsfc.nasa.gov/cgi-bin/ssc/LAT/LATDataQuery.cgi'
HEASARC = 'https://heasarc.gsfc.nasa.gov/FTP/fermi/data/lat/triggers/{year}/{bn}/current/'
REPO = Path(__file__).resolve().parents[1]


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def get(url, dest):
    with requests.get(url, stream=True, timeout=600) as r:
        r.raise_for_status()
        with open(dest, 'wb') as fh:
            for chunk in r.iter_content(1 << 16):
                fh.write(chunk)
    return dest


WEEKLY_1S = 'https://heasarc.gsfc.nasa.gov/FTP/fermi/data/lat/weekly/1s_spacecraft/'
W961_START_MET = 814924805.0          # 2026-10-29 00:00:00 UTC (week 961 per the FSSC timeline)


def _week(met):
    return int((met - W961_START_MET) // 604800.0) + 961


def _range(url, a, b):
    r = requests.get(url, headers={'Range': f'bytes={a}-{b}'}, timeout=120)
    r.raise_for_status()
    if r.status_code != 206:
        raise RuntimeError(f'{url}: server ignored the byte range')
    return r.content


def _remote_header(url):
    """(primary header, SC_DATA header, data offset) of a remote FITS file, from range requests."""
    from astropy.io import fits
    buf, n = b'', 0
    end = b'END' + b' ' * 77
    while buf.count(end) < 2:
        buf += _range(url, n, n + 28799)
        n += 28800
    i = buf.find(end)
    n1 = (i // 2880 + 1) * 2880
    j = buf.find(end, n1)
    n2 = (j // 2880 + 1) * 2880
    return fits.Header.fromstring(buf[:n1].decode('ascii')), fits.Header.fromstring(buf[n1:n2].decode('ascii')), n2


def _remote_rows(url, t0, t1):
    """Rows of a remote weekly 1-s spacecraft file whose time range touches [t0, t1], fetched by byte range: a
    binary search on the START column (8-byte big-endian, first column) and one request for the rows."""
    import io
    import struct
    from astropy.io import fits
    from astropy.table import Table
    h0, h1, off = _remote_header(url)
    if h1['TTYPE1'] != 'START' or h1['TFORM1'] != 'D':
        raise RuntimeError(f'{url}: START is not the first column')
    rb, n = int(h1['NAXIS1']), int(h1['NAXIS2'])
    if float(h1['TSTOP']) < t0 or float(h1['TSTART']) > t1:
        return None
    start = lambda i: struct.unpack('>d', _range(url, off + i * rb, off + i * rb + 7))[0]

    def first_ge(t):                                    # first row with START >= t
        lo, hi = 0, n
        while lo < hi:
            mid = (lo + hi) // 2
            if start(mid) < t:
                lo = mid + 1
            else:
                hi = mid
        return lo
    i0 = max(0, first_ge(t0) - 2)
    i1 = min(n - 1, first_ge(t1) + 1)
    block = _range(url, off + i0 * rb, off + (i1 + 1) * rb - 1)
    h = h1.copy()
    h['NAXIS2'] = i1 - i0 + 1
    hdr = h.tostring().encode('ascii')
    pad = (-len(block)) % 2880
    buf = io.BytesIO(fits.PrimaryHDU().header.tostring().encode('ascii') + hdr + block + b'\0' * pad)
    with fits.open(buf) as hl:
        return Table(hl[1].data), h0, h1


def weekly_1s(bn, t0, t1, root, cache=None, listing=None):
    """Cut the 1-s spacecraft rows covering [t0, t1] (MET) from the HEASARC weekly 1-s files into
    root/<bn>/gll_1s_weekly_<bn>.fits, reading only the needed rows by HTTP byte range (the weekly files are ~81 MB
    and HEASARC serves ~170 kB/s per connection). Candidate weeks: the weeks of t0 and t1 and their neighbours, kept
    only if their header shows overlap."""
    from astropy.io import fits
    from astropy.table import vstack
    d = Path(root) / bn
    d.mkdir(parents=True, exist_ok=True)
    out = d / f'gll_1s_weekly_{bn}.fits'
    if out.exists():
        return json.loads(Path(str(out) + '.json').read_text())
    listing = listing or requests.get(WEEKLY_1S, timeout=120).text
    parts, used, hdrs = [], [], None
    for w in sorted({_week(t0) - 1, _week(t0), _week(t1), _week(t1) + 1}):
        names = sorted(set(re.findall(rf'href="(lat_1sec_spacecraft_weekly_w{w:03d}_p\d+_v\d+\.fits)"', listing)))
        if not names:
            continue
        got = _remote_rows(WEEKLY_1S + names[-1], t0, t1)
        if got is None:
            continue
        tab, h0, h1 = got
        hdrs = hdrs or (h0, h1)
        parts.append(tab)
        used.append(dict(name=names[-1], rows=len(tab)))
    if not parts:
        raise RuntimeError(f'{bn}: no weekly 1-s file covers {t0:.0f}-{t1:.0f}')
    tab = vstack(parts)
    tab.sort('START')
    keep = [0] + [i for i in range(1, len(tab)) if tab['START'][i] >= tab['STOP'][i - 1] - 1e-6]   # drop overlaps
    tab = tab[keep]
    hdu = fits.BinTableHDU(tab, name='SC_DATA')
    for k in ('TELESCOP', 'INSTRUME', 'OBSERVER', 'MJDREFI', 'MJDREFF', 'TIMEUNIT', 'TIMESYS', 'TIMEREF', 'TIMEZERO'):
        if k in hdrs[1]:
            hdu.header[k] = hdrs[1][k]
    hdu.header['TSTART'], hdu.header['TSTOP'] = float(tab['START'].min()), float(tab['STOP'].max())
    fits.HDUList([fits.PrimaryHDU(), hdu]).writeto(out)
    gaps = [(float(a), float(b)) for a, b in zip(tab['STOP'][:-1], tab['START'][1:]) if b - a > 1.5]
    rec = dict(bn=bn, source='HEASARC weekly 1-s spacecraft files, rows read by HTTP byte range', weekly_files=used,
               url=WEEKLY_1S, span_MET=[t0, t1], rows=len(tab),
               covered_MET=[float(tab['START'].min()), float(tab['STOP'].max())], n_gaps_over_1p5s=len(gaps),
               sha256=sha256(out))
    Path(str(out) + '.json').write_text(json.dumps(rec, indent=1))
    print(f"{bn}: 1-s pointing {len(tab)} rows from {', '.join(u['name'] for u in used)}; {len(gaps)} gaps > 1.5 s")
    return rec


def catalogue(path):
    rows = {}
    for r in csv.DictReader(open(path)):
        rows['bn' + r['name'].replace('GRB', '').strip()] = r
    return rows


def fetch(bn, r, root, span_end=None):
    d = root / bn
    if (d / 'FETCH.json').exists():
        print(f'{bn}: already fetched')
        return json.loads((d / 'FETCH.json').read_text())
    d.mkdir(parents=True, exist_ok=True)
    t0 = float(r['trigger_met'])
    tl1 = float(r['tl1']) if r.get('tl1') not in (None, '', 'nan') else 0.0
    tmin, tmax = t0 - 100.0, t0 + max(10000.0, 1.2 * max(tl1, 0.0) + 1000.0)
    if span_end is not None:          # --span-end: the query ends span_end s after T0 instead (one burst, PI OK)
        tmax = t0 + float(span_end)
    q = dict(destination='query', coordfield=f"{float(r['ra']):.5f}, {float(r['dec']):.5f}", coordsystem='J2000',
             shapefield='15', timefield=f'{tmin:.3f}, {tmax:.3f}', timetype='MET', energyfield='100, 100000',
             photonOrExtendedOrNone='Extended', spacecraft='on')
    rec = dict(bn=bn, query=q, files=[], made_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    if span_end is not None:
        rec['span_end_override_s'] = float(span_end)
    resp = requests.post(FSSC, data=q, timeout=120)
    resp.raise_for_status()
    link = re.search(r'The results of your query may be found at <a href="(.*?)">', resp.text)
    est = re.search(r'The estimated time for your query to complete is ([0-9]+) seconds', resp.text)
    if not link:
        raise RuntimeError(f'{bn}: no results link from the LAT data server')
    poll = max((int(est.group(1)) if est else 60) / 4, 10)
    for _ in range(40):
        time.sleep(poll)
        page = requests.get(link.group(1), timeout=60).text
        if 'Query complete' in page:
            break
    else:
        raise RuntimeError(f'{bn}: data server query did not complete')
    for url in re.findall(r'wget (https\S*?\.fits)', page):
        f = get(url, d / url.split('/')[-1])
        rec['files'].append(dict(name=f.name, source='FSSC LAT data server', bytes=f.stat().st_size, sha256=sha256(f)))
    year = '20' + bn[2:4]
    try:
        listing = requests.get(HEASARC.format(year=year, bn=bn), timeout=60)
        pts = sorted(set(re.findall(rf'href="(gll_pt_{bn}_v\d+\.fit)"', listing.text))) if listing.ok else []
        if pts:
            f = get(HEASARC.format(year=year, bn=bn) + pts[-1], d / pts[-1])
            rec['files'].append(dict(name=f.name, source='HEASARC lat/triggers', bytes=f.stat().st_size,
                                     sha256=sha256(f)))
    except requests.RequestException as exc:
        rec['pt_error'] = repr(exc)[:200]
    (d / 'FETCH.json').write_text(json.dumps(rec, indent=1))
    mb = sum(x['bytes'] for x in rec['files']) / 1e6
    print(f"{bn}: {len(rec['files'])} files, {mb:.1f} MB: " + ', '.join(x['name'] for x in rec['files']))
    return rec


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--catalog', required=True)
    ap.add_argument('--root', default=str(REPO / 'data' / 'sample'))
    ap.add_argument('--weekly-1s', action='store_true', help='also cut 1-s pointing from the weekly files')
    ap.add_argument('--cache', default=str(REPO / 'data' / 'weekly_1s'))
    ap.add_argument('--span-end', type=float, default=None,
                    help='end the query this many seconds after T0 (overrides max(10 ks, 1.2 tl1 + 1 ks)); one burst')
    ap.add_argument('bns', nargs='+')
    a = ap.parse_args(argv)
    if a.span_end is not None and len(a.bns) != 1:
        ap.error('--span-end applies to one burst at a time')
    cat = catalogue(a.catalog)
    total = 0
    listing = requests.get(WEEKLY_1S, timeout=120).text if a.weekly_1s else None
    for bn in a.bns:
        if bn not in cat:
            print(f'{bn}: not in the catalogue table')
            continue
        try:
            rec = fetch(bn, cat[bn], Path(a.root), a.span_end)
            total += sum(x['bytes'] for x in rec['files'])
            if a.weekly_1s:
                q = [float(x) for x in rec['query']['timefield'].split(',')]
                weekly_1s(bn, q[0] - 200.0, q[1] + 200.0, a.root, a.cache, listing)
        except Exception as exc:
            print(f'{bn}: FAILED {exc}')
    print(f'total {total / 1e6:.1f} MB')
    return 0


if __name__ == '__main__':
    sys.exit(main())

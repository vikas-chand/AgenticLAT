#!/usr/bin/env python3
"""Fetch LAT data for catalogue bursts (PI OK 5 Dec 2026: pilot of 10, then the rest).

Per burst, into data/sample/<bn>/:
- events: FSSC LAT data server, "Extended" files (all event classes, so the catalogue's TRANSIENT010E/020E classes are
  present), 15 deg around the catalogue position, 100 MeV-100 GeV, from T0 - 100 s to T0 + max(10 ks, 1.2 tl1 + 1 ks);
  the 30-s spacecraft file of the same query.
- 1-s pointing: gll_pt_<bn>_v*.fit from HEASARC fermi/data/lat/triggers/<year>/<bn>/current/ when it exists.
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


def catalogue(path):
    rows = {}
    for r in csv.DictReader(open(path)):
        rows['bn' + r['name'].replace('GRB', '').strip()] = r
    return rows


def fetch(bn, r, root):
    d = root / bn
    if (d / 'FETCH.json').exists():
        print(f'{bn}: already fetched')
        return json.loads((d / 'FETCH.json').read_text())
    d.mkdir(parents=True, exist_ok=True)
    t0 = float(r['trigger_met'])
    tl1 = float(r['tl1']) if r.get('tl1') not in (None, '', 'nan') else 0.0
    tmin, tmax = t0 - 100.0, t0 + max(10000.0, 1.2 * max(tl1, 0.0) + 1000.0)
    q = dict(destination='query', coordfield=f"{float(r['ra']):.5f}, {float(r['dec']):.5f}", coordsystem='J2000',
             shapefield='15', timefield=f'{tmin:.3f}, {tmax:.3f}', timetype='MET', energyfield='100, 100000',
             photonOrExtendedOrNone='Extended', spacecraft='on')
    rec = dict(bn=bn, query=q, files=[], made_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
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
    ap.add_argument('bns', nargs='+')
    a = ap.parse_args(argv)
    cat = catalogue(a.catalog)
    total = 0
    for bn in a.bns:
        if bn not in cat:
            print(f'{bn}: not in the catalogue table')
            continue
        try:
            rec = fetch(bn, cat[bn], Path(a.root))
            total += sum(x['bytes'] for x in rec['files'])
        except Exception as exc:
            print(f'{bn}: FAILED {exc}')
    print(f'total {total / 1e6:.1f} MB')
    return 0


if __name__ == '__main__':
    sys.exit(main())

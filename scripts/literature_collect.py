#!/usr/bin/env python3
"""COLLECT of the literature step (skills/latent-literature/SKILL.md, Phase 2): list the sources, extract nothing.

A thin driver over the PI's existing tools of the Two_Breaks harness, imported from their byte copies in
scripts/vendor/two_breaks/ (source and MD5 in each header; --tools points at another copy, e.g. the live dev/):
  ads_sweep.py     the ADS token lookup, the known-bibcode probe and the full-text query of each identity form
  gcn_identity.py  the GCN archive search with its known-positive recipe check (G3, G5)
plus the local row of the LAT GRB catalog (FERMILGRB: the HEASARC table, the 2FLGC analysis supplemented with later
bursts; data/catalog/fermilgrb.csv) and the HEASARC description of its columns. It writes:
  <run>/literature/collect/collect_log.json  every query with its hit count and first hit (LiteratureHarvest rule 5)
  <run>/literature/evidence/                 ADS abstracts, LAT circular bodies, the FERMILGRB row, verbatim
  <run>/literature/sources.draft.json        sources.json with the channels filled in and every candidate listed
                                             with use "context"; the agent curates it into sources.json
Identity forms (rule 2): the GRB name, the GBM trigger name, the bare fraction of day, the trigger number and the
dotted form. Standard library only. The ADS token (ADS_DEV_KEY in the environment
or the repository's .env) is never printed.

  python3 -I scripts/literature_collect.py --out runs/<run> [--tools <dir with the two modules>] [--cap 10]
"""
import argparse
import csv
import datetime as dt
import hashlib
import html
import json
import os
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ADS_API = 'https://api.adsabs.harvard.edu/v1/search/query'
GCN_ONE = 'https://gcn.nasa.gov/circulars/{cid}.json'


def gcn_text(v):
    """A GCN field as one string: the circular search API returns subject as a list of strings since Dec 2026."""
    if v is None:
        return ''
    if isinstance(v, (list, tuple)):
        return ' '.join(str(y) for y in v if y is not None)        # audit A04
    return str(v)


FIELDS_URL = 'https://heasarc.gsfc.nasa.gov/W3Browse/fermi/fermilgrb.html'
UA = {'User-Agent': 'LATENT-literature-step/1 (research)'}
CATALOG = REPO / 'data' / 'catalog' / 'fermilgrb.csv'
LAT_RE = re.compile(r'\bLAT\b|Large Area Telescope|Fermi-LAT', re.I)


def utc():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace('+00:00', 'Z')


def sha256(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def get(url, headers=None, raw=False):
    req = urllib.request.Request(url, headers={**UA, **(headers or {})})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read()
    return data.decode('utf-8', 'replace') if raw else json.loads(data.decode('utf-8', 'replace'), strict=False)


def request_file(run):
    """The request the run recorded, on this machine. For a run made in another checkout (e.g. a cluster) and copied
    here, the same relative path under this checkout (as latent_report.reader.Run.checkout_path); its SHA-256 must
    equal the one summary.json recorded."""
    cd = json.loads((run / 'check_data.json').read_text())
    summ = json.loads((run / 'summary.json').read_text())
    p = Path(cd['request'])
    if not p.exists() and summ.get('out_dir'):
        rec, here = Path(summ['out_dir']).parts, Path(run).resolve().parts
        n = 0
        while n < min(len(rec), len(here)) and rec[-1 - n] == here[-1 - n]:
            n += 1
        if 0 < n < len(rec):
            try:
                p = Path(*here[:len(here) - n]) / p.relative_to(Path(*rec[:len(rec) - n]))
            except ValueError:
                pass
    if summ.get('request_sha256') and p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest() != summ['request_sha256']:
        raise SystemExit(f'collect: the request {p} differs from the one the run recorded (sha256)')
    return p


def identity(run):
    """(grb name, trigger name or None, trigger MET) from the request the run recorded."""
    req_text = request_file(run).read_text()
    ev = json.loads(req_text)['event']
    m = re.fullmatch(r'GRB\s*(\d{6}[A-Z]?)', ev['name'].strip())
    name = f'GRB {m.group(1)}' if m else ev['name']
    trig = ev.get('trigger_id') or next(iter(re.findall(r'bn\d{9}', req_text)), None)
    met = ev.get('trigger_met') or ev['t0_met']
    return name, trig, float(met)


def forms_of(name, trig, met):
    f = [name]
    if trig:
        f += [trig, trig[2:], f'{trig[2:8]}.{trig[8:]}']
    f.append(str(int(met)))
    return f


def save(evdir, fname, text):
    p = evdir / fname
    p.write_text(text)
    return {'file': f'literature/evidence/{fname}', 'sha256': sha256(p)}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--out', required=True, help='the frozen run folder')
    ap.add_argument('--tools', default=str(REPO / 'scripts' / 'vendor' / 'two_breaks'),
                    help='folder holding ads_sweep.py and gcn_identity.py (default: the vendored byte copies)')
    ap.add_argument('--cap', type=float, default=10.0, help='minutes; the driver stops starting channels after it')
    ap.add_argument('--rows', type=int, default=50)
    a = ap.parse_args(argv)
    t_start, started = time.time(), utc()
    run = Path(a.out).resolve()
    if not (run / 'literature' / 'P0_frozen.json').is_file():
        sys.exit('collect: REFUSED: freeze the run first (bin/agenticlat assemble-report --stage freeze)')
    lit, evdir = run / 'literature', run / 'literature' / 'evidence'
    (lit / 'collect').mkdir(parents=True, exist_ok=True)
    evdir.mkdir(exist_ok=True)
    name, trig, met = identity(run)
    short = name.split()[-1]
    forms = forms_of(name, trig, met)
    print(f'collect: {name} ({trig or "no GBM trigger name"}, MET {met:.3f}); forms {forms}')
    sys.path.insert(0, str(Path(a.tools)))
    tools = {n: hashlib.md5((Path(a.tools) / n).read_bytes()).hexdigest()[:12] for n in ('ads_sweep.py', 'gcn_identity.py')
             if (Path(a.tools) / n).is_file()}
    log, channels, sources = {'forms': forms, 'queries': []}, [], []

    def over_cap():
        return (time.time() - t_start) / 60 > a.cap

    def add_source(**kw):
        kw.setdefault('arxiv', None)
        kw.setdefault('authors', None)
        kw.setdefault('year', None)
        sources.append({'id': f'S{len(sources) + 1:02d}', **kw})

    # ---- channel: the LAT GRB catalog row (FERMILGRB, local), with the HEASARC description of its columns
    row = None
    if CATALOG.is_file() and trig:
        with open(CATALOG) as f:
            rows = list(csv.DictReader(f))
        row = next((r for r in rows if r['name'] == 'GRB' + trig[2:]), None)
        mjd = [float(r['time']) for r in rows]
        q = {'query': f'fermilgrb.csv name == GRB{trig[2:]}', 'hits': int(row is not None),
             'first_hit': row['gcn_name'] if row else None}
        note = (f'{len(rows)} rows, MJD {min(mjd):.1f} to {max(mjd):.1f}'
                + ('' if row else f'; the burst (MET {met:.0f}) is not a member: compare its date with the range'))
        ev = []
        if row:
            ev.append(dict(save(evdir, 'FERMILGRB_row.json', json.dumps(row, indent=1) + '\n'),
                           what='the LAT GRB catalog row (HEASARC FERMILGRB, local copy data/catalog/fermilgrb.csv)'))
            try:
                page = get(FIELDS_URL, raw=True)
                text = html.unescape(re.sub(r'<[^>]+>', ' ', page))
                text = re.sub(r'[ \t]+', ' ', text)
                text = '\n'.join(l.strip() for l in text.splitlines() if l.strip())
                ev.append(dict(save(evdir, 'FERMILGRB_fields.txt', f'SOURCE: {FIELDS_URL}\nFETCHED: {utc()}\n\n{text}\n'),
                               what='HEASARC description of the fermilgrb columns (units, definitions)'))
            except Exception as exc:                       # the row stays usable; its column meanings are PENDING
                note += f'; column description not fetched ({type(exc).__name__})'
            add_source(label='LAT GRB catalog (FERMILGRB)', kind='catalog', bibcode='2019ApJ...878...52A', gcn=None,
                       title='LAT GRB catalog, HEASARC FERMILGRB row (the 2FLGC analysis, supplemented with later bursts)',
                       authors='Ajello, M. et al.', year=2019,
                       match=f'row name GRB{trig[2:]}, gcn_name {row["gcn_name"]}, trigger_met {row["trigger_met"]}',
                       measures=['LAT windows, TS, photon index, fluxes, onset and duration, highest-energy photon, '
                                 'temporal decay (PL, BPL)'], use='context', evidence=ev)
        channels.append({'channel': 'catalog', 'status': 'RUN', 'probe': {'query': 'row count', 'hits': len(rows)},
                         'queries': [q], 'note': note})
    else:
        channels.append({'channel': 'catalog', 'status': 'INOPERATIVE', 'probe': None, 'queries': [],
                         'note': 'no local catalog file or no trigger name'})

    # ---- channel: ADS (refereed papers, e-prints, and the GCN circulars ADS indexes)
    try:
        import ads_sweep
        # Only this repository's token (ADS_DEV_KEY in the environment or AgenticLAT/.env): the vendored tool's fallback
        # list names another project's .env, which LATENT must never read (PI rule: no credentials from other projects).
        ads_sweep.ENVS = []
        if not os.environ.get('ADS_DEV_KEY') and (REPO / '.env').is_file():
            for line in (REPO / '.env').read_text().splitlines():
                if line.strip().startswith('ADS_DEV_KEY'):
                    os.environ['ADS_DEV_KEY'] = line.split('=', 1)[1].strip().strip('\'"')
        tok = ads_sweep.token()
        n_probe, _ = ads_sweep.query(tok, 'identifier:2019ApJ...886...20Y', rows=1)
        probe = {'query': 'identifier:2019ApJ...886...20Y', 'hits': n_probe, 'expected': 1}
        if n_probe != 1:
            raise RuntimeError(f'the known-bibcode probe returned {n_probe}, not 1: zeros would mean nothing')
        qs, seen = [], {}
        for form in forms:
            n, docs = ads_sweep.query(tok, f'full:"{form}"', rows=a.rows)
            qs.append({'query': f'full:"{form}"', 'hits': n,
                       'first_hit': f'{docs[0]["bibcode"]} {(docs[0].get("title") or [""])[0][:70]}' if docs else None})
        fl = 'bibcode,title,year,doctype,property,author,abstract,pub,identifier'
        for q in (f'title:"{short}" property:refereed', f'abs:"{name}" abs:("LAT" OR "Large Area Telescope") '
                  'property:refereed', f'title:"{short}" doctype:eprint', f'bibstem:GCN title:"{name}"'):
            if over_cap():
                qs.append({'query': q, 'hits': None, 'first_hit': 'not run: the cap was reached'})
                continue
            url = f'{ADS_API}?q={urllib.parse.quote(q)}&fl={fl}&rows=200&sort={urllib.parse.quote("date desc")}'
            d = get(url, {'Authorization': f'Bearer {tok}'})
            docs = d['response']['docs']
            qs.append({'query': q, 'hits': d['response']['numFound'],
                       'first_hit': f'{docs[0]["bibcode"]} {(docs[0].get("title") or [""])[0][:70]}' if docs else None})
            for doc in docs:
                seen.setdefault(doc['bibcode'], doc)
        n_gcn_ads = 0
        for bib, doc in sorted(seen.items(), key=lambda kv: kv[0]):
            title = (doc.get('title') or [''])[0]
            if 'GCN' in bib[4:8]:
                n_gcn_ads += 1
                continue                                   # circulars come from the GCN archive channel below
            text = title + ' ' + (doc.get('abstract') or '')
            if not (re.search(re.escape(short), text) and LAT_RE.search(text)):
                continue                                   # list LAT-relevant papers that name the burst
            arx = next((i[6:] for i in doc.get('identifier', []) if i.startswith('arXiv:')), None)
            auth = doc.get('author') or []
            ev = save(evdir, 'ads_' + re.sub(r'[^A-Za-z0-9]', '_', bib) + '.txt',
                      f'BIBCODE: {bib}\nTITLE: {title}\nAUTHORS: {"; ".join(auth[:8])}{" et al." if len(auth) > 8 else ""}'
                      f'\nYEAR: {doc.get("year")}\nPUB: {doc.get("pub")}\nARXIV: {arx}\nSOURCE: ADS API '
                      f'({utc()})\n\nABSTRACT:\n{doc.get("abstract") or "(none)"}\n')
            first = auth[0].split(',')[0] if auth else '?'
            add_source(label=f'{first}{" et al." if len(auth) > 1 else ""} {doc.get("year")}',
                       kind='refereed' if 'REFEREED' in (doc.get('property') or []) else 'eprint', bibcode=bib,
                       gcn=None, arxiv=arx, title=title, authors=f'{auth[0]}{" et al." if len(auth) > 1 else ""}'
                       if auth else None, year=int(doc['year']) if str(doc.get('year', '')).isdigit() else None,
                       match=f'title or abstract names {name} and the LAT (ADS abstract)', measures=[],
                       use='context', evidence=[dict(ev, what='ADS abstract')])
        channels.append({'channel': 'ads', 'status': 'RUN', 'probe': probe, 'queries': qs,
                         'note': f'tools {tools}; {len(seen)} distinct works from the targeted queries ({n_gcn_ads} GCN circulars '
                                 'indexed by ADS); listed: refereed papers and e-prints whose title or abstract names '
                                 'the burst and the LAT'})
        log['queries'] += qs
    except Exception as exc:
        channels.append({'channel': 'ads', 'status': 'BLOCKED' if 'urlopen' in repr(exc) else 'INOPERATIVE',
                         'probe': None, 'queries': [], 'note': f'{type(exc).__name__}: {exc}'})

    # ---- channel: the GCN circular archive (the LAT team's circulars)
    try:
        if over_cap():
            raise TimeoutError('the cap was reached before this channel')
        import gcn_identity
        gcn_identity.validate_recipe()
        qs, items = [], {}
        for form in [short, str(int(met))] + ([trig[2:]] if trig else []):
            n, its = gcn_identity.search(form)
            its = [dict(it, subject=gcn_text(it['subject'])) for it in its]   # the search API returns a list (Dec 2026)
            qs.append({'query': f'GCN archive: {form}', 'hits': n,
                       'first_hit': f'{its[0]["circularId"]} {its[0]["subject"][:70]}' if its else None})
            for it in its:
                items[int(it['circularId'])] = it['subject']
        mine = {c: s for c, s in items.items() if re.search(rf'\b{re.escape(short)}\b', s)}
        lat = {c: s for c, s in mine.items() if LAT_RE.search(s)}
        for cid in sorted(lat):
            if over_cap():
                break
            d = get(GCN_ONE.format(cid=cid))
            d = dict(d, subject=gcn_text(d.get('subject', '')), body=gcn_text(d.get('body', '')))
            ev = save(evdir, f'gcn_{cid}.txt',
                      f'GCN {cid}\nSUBJECT: {d.get("subject", "")}\nCREATED_ON_MS: {d.get("createdOn", "")}\nFROM: '
                      f'{d.get("submitter", "")}\nSOURCE: {GCN_ONE.format(cid=cid)} ({utc()})\n{"-" * 70}\n'
                      f'{d.get("body", "")}\n')
            body = d.get('body', '')
            hit = [f for f in forms if f in body or f in d.get('subject', '')]
            add_source(label=f'GCN {cid}', kind='gcn', bibcode=None, gcn=cid, title=d.get('subject', ''),
                       authors=d.get('submitter'), match=f'subject names {name}; the body quotes {hit or "no other form"}',
                       measures=[], use='context', evidence=[dict(ev, what='GCN circular body')])
        channels.append({'channel': 'gcn', 'status': 'RUN', 'probe': {'query': 'gcn_identity.validate_recipe '
                         f'(known positive {gcn_identity.KNOWN_POSITIVE[0]})', 'hits': 1}, 'queries': qs,
                         'note': f'{len(mine)} circulars name {short}; {len(lat)} name the LAT in the subject and were '
                                 'fetched'})
        log['queries'] += qs
    except Exception as exc:
        channels.append({'channel': 'gcn', 'status': 'BLOCKED' if isinstance(exc, TimeoutError) or 'urlopen' in
                         repr(exc) else 'INOPERATIVE', 'probe': None, 'queries': [], 'note': f'{type(exc).__name__}: {exc}'})

    minutes = round((time.time() - t_start) / 60, 2)
    draft = {'schema': 'latent-literature-sources.v1', 'event': json.loads((run / 'summary.json').read_text())['event'],
             'grb_name': name, 'trigger': {'name': trig, 'met': met, 'forms': forms},
             'collector': 'scripts/literature_collect.py (driver) + the coding agent (curation)',
             'collect': {'started_utc': started, 'finished_utc': utc(), 'minutes_spent': minutes,
                         'cap_minutes': a.cap, 'cap_hit': over_cap()},
             'channels': channels, 'sources': sources}
    (lit / 'sources.draft.json').write_text(json.dumps(draft, indent=1) + '\n')
    log.update(channels=channels, minutes=minutes)
    (lit / 'collect' / 'collect_log.json').write_text(json.dumps(log, indent=1) + '\n')
    for c in channels:
        print(f'collect: {c["channel"]:8s} {c["status"]:11s} {c["note"]}')
        for q in c['queries']:
            print(f'           {q["hits"]!s:>6} {q["query"][:60]:60s} {str(q["first_hit"])[:60]}')
    for s in sources:
        print(f'collect: {s["id"]} {s["kind"]:8s} {s["label"][:28]:28s} {s["title"][:80]}')
    print(f'collect: {minutes:.2f} min (cap {a.cap:g}); draft {lit / "sources.draft.json"}: curate it into '
          'sources.json (use compare|context|skip, measures), then COMPARE')
    return 0


if __name__ == '__main__':
    sys.exit(main())

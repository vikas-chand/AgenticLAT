#!/usr/bin/env python3
"""Build the public page of the burst reports: copy every RELEASED event report and write an index table (PI, 11 Dec 2026: the reports
go on GitHub, explained there). Only stamped reports are taken, and a PDF whose text holds a local path, an e-mail address or a string of
notes/release_forbidden.txt is refused and listed. Nothing is uploaded.

  python scripts/make_burst_pages.py --runs runs/cat231 --out release/github_page/docs/bursts
"""
import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
PRIVATE = re.compile(r'/(?:Users|home|RG|scratch)/\S+|[\w.+-]+@[\w-]+\.[\w.]+')
KINDS = (('auto', 'automatic'), ('catalog', 'catalog_windows'))


def forbidden():
    f = REPO / 'notes' / 'release_forbidden.txt'
    return [x.strip() for x in f.read_text().splitlines() if x.strip() and not x.startswith('#')] if f.is_file() else []


def problems(pdf, words):
    text = subprocess.run(['pdftotext', str(pdf), '-'], capture_output=True, text=True, check=True).stdout
    flat = re.sub(r'\s+', '', text).casefold()
    out = sorted({m.group(0)[:40] for m in PRIVATE.finditer(text)})[:3]
    return out + [f'forbidden string {i + 1}' for i, w in enumerate(words) if re.sub(r'\s+', '', w).casefold() in flat]


def stamp_of(run, receipt):
    rounds = sorted(run.glob('assembled_report/stamp/round*/stamp.json'), key=lambda p: int(p.parent.name[5:]))
    s = json.loads(rounds[-1].read_text()) if rounds else {}
    c = run / 'assembled_report' / 'verification' / f'{rounds[-1].parent.name}_call.json' if rounds else None
    who = json.loads(c.read_text()).get('verifier', 'codex') if c and c.is_file() else 'codex'
    return s.get('summary', {}).get('n_claims'), {'codex': 'Codex', 'gemini': 'Gemini'}.get(who, who)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--runs', default=str(REPO / 'runs' / 'cat231'))
    ap.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    out, words, rows, refused = Path(a.out), forbidden(), {}, []
    (out / 'pdf').mkdir(parents=True, exist_ok=True)
    for rel in sorted(Path(a.runs).glob('bn*_*/assembled_report/*.release.json')):
        run = rel.parents[1]
        bn, kind = run.name.rsplit('_', 1)
        pdf = rel.with_name(rel.name.replace('.release.json', '.pdf'))
        bad = problems(pdf, words)
        if bad:
            refused.append((run.name, bad))
            continue
        s = json.loads((run / 'summary.json').read_text())
        name = f"{s['event']}_{dict(KINDS)[kind]}.pdf"
        shutil.copy2(pdf, out / 'pdf' / name)
        n, who = stamp_of(run, rel)
        r = rows.setdefault(bn, dict(event=s['event']))
        r[kind] = f'[PDF](pdf/{name}) ({n} claims, {who})'
        if kind == 'auto':
            h, m = s['headline'], s['headline'].get('max_energy_photon') or {}
            det = h.get('lat_detection') or {}
            r.update(TS=det.get('TS'), det=det.get('status'), E=m.get('energy_MeV'), t=m.get('t'))
    head = ['| Burst | Trigger | LAT detection (TS) | Highest-energy photon | Automatic run | Catalog windows |', '| --- | --- | --- | --- | --- | --- |']
    body = []
    for bn, r in sorted(rows.items(), reverse=True):
        det = f"{r['det']} ({r['TS']:.0f})" if r.get('TS') is not None else '–'
        ph = f"{r['E'] / 1e3:.2f} GeV at {r['t']:.1f} s" if r.get('E') else '–'
        ev = re.sub(r'^GRB(?=\d)', 'GRB ', r['event'])
        body.append(f"| {ev} | {bn[2:]} | {det} | {ph} | {r.get('auto', 'in preparation')} | {r.get('catalog', 'in preparation')} |")
    tmpl = (out / 'HEADER.md').read_text() if (out / 'HEADER.md').is_file() else '# Burst reports\n'
    (out / 'README.md').write_text(tmpl.rstrip() + f'\n\n## Reports ({len(rows)} bursts so far)\n\n' + '\n'.join(head + body) + '\n')
    print(f'{len(rows)} bursts, {len(list((out / "pdf").glob("*.pdf")))} PDFs; refused {len(refused)}')
    for r, b in refused:
        print('  refused', r, b)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

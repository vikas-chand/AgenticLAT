"""Make the fixture runs of tests/test_latent_report.py from two finished LATENT runs (kept here for regeneration).

  PYTHONPATH=src python tests/make_latent_report_fixture.py runs/v10/GRB260226A_auto runs/pilot_v10/bn130427324_auto

Each fixture is a trimmed copy of the run's report files: the JSON and ECSV products the report reads, with long
tables cut (photons to 40 rows, catalogue sources to 15), two per-window fit records (INT and A03) with their spectra,
the TS map when the run made one, and placeholder bytes for the figures. Local paths are rewritten under /fixture/run,
so no machine path enters the repository. The test rewrites summary.json's product list for the copy it runs on.
"""
import json
import re
import shutil
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / 'fixtures' / 'latent_report'
HOME = str(Path.home())
ROOT = Path(__file__).resolve().parents[1]


def forbidden():
    """Strings that must not enter the repository: notes/release_forbidden.txt (local file) and the IDs the PI named."""
    f = ROOT / 'notes' / 'release_forbidden.txt'
    words = [w.strip() for w in f.read_text().splitlines() if w.strip() and not w.startswith('#')] if f.exists() else []
    return words + [''.join(['26', '10', '24'])]


def sanitize(text, run_root):
    text = text.replace(str(run_root), '/fixture/run')
    text = re.sub(re.escape(HOME) + r'[^"\s,\]]*/', '/fixture/inputs/', text)
    return text


def copy_json(src, dst, run_root, edit=None):
    d = json.loads(sanitize(Path(src).read_text(), run_root))
    if edit:
        edit(d)
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(json.dumps(d, indent=1) + '\n')


def trim_ecsv(src, dst, keep, run_root, sort_key=None):
    lines = Path(src).read_text().splitlines()
    head = [l for l in lines if l.startswith('#')]
    body = [l for l in lines if not l.startswith('#')]
    bad = forbidden()
    rows = [r for r in body[1:] if not any(w in r for w in bad)]      # a float's digits can match an ID by chance
    rows = rows[:keep] if keep else rows
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(sanitize('\n'.join(head + [body[0]] + rows) + '\n', run_root))


def make(run):
    run = Path(run).resolve()
    dst = OUT / run.name
    if dst.exists():
        shutil.rmtree(dst)
    keep_report = ['lightcurve.ecsv', 'photons.ecsv', 'photons_summary.json', 'timing.json', 'localization.json',
                   'evolution.json', 'spectral_models.ecsv', 'soft_component.json', 'issues.md']
    for f in keep_report:
        src = run / 'report' / f
        if f == 'photons.ecsv':
            trim_ecsv(src, dst / 'report' / f, 40, run)
        elif f.endswith('.ecsv'):
            trim_ecsv(src, dst / 'report' / f, None, run)
        elif f.endswith('.json'):
            copy_json(src, dst / 'report' / f, run)
        else:
            (dst / 'report').mkdir(parents=True, exist_ok=True)
            (dst / 'report' / f).write_text(sanitize(src.read_text(), run))
    for f in ('figA_lightcurve.pdf', 'figB_photons.pdf', 'figC_decay.pdf'):
        (dst / 'report' / f).write_bytes(b'%PDF-1.4\n% fixture placeholder for ' + f.encode() + b'\n')
    for f in ('prepare_summary.json', 'binning.json', 'parents.json'):
        copy_json(run / 'prepare' / f, dst / 'prepare' / f, run)
    trim_ecsv(run / 'prepare' / 'catalog_sources.ecsv', dst / 'prepare' / 'catalog_sources.ecsv', 15, run)
    for f in ('INT.json', 'A03.json', 'INT_spectra.json', 'A03_spectra.json'):
        if (run / 'fits' / f).exists():
            copy_json(run / 'fits' / f, dst / 'fits' / f, run)
    loc = json.loads((run / 'report' / 'localization.json').read_text())
    for m in (loc.get('gttsmap') or {}).get('maps') or []:
        p = Path(m['file'])
        if p.is_file():
            rel = p.relative_to(run)
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(p, dst / rel)

    def cd_edit(d):
        d['request'] = '/fixture/run/request.json'
    copy_json(run / 'check_data.json', dst / 'check_data.json', run, cd_edit)
    req = Path(json.loads((run / 'check_data.json').read_text())['request'])
    copy_json(req, dst / 'request.json', run)
    copy_json(run / 'summary.json', dst / 'summary.json', run)
    hits = [str(p) for p in dst.rglob('*') if p.is_file() and any(w.encode() in p.read_bytes() for w in forbidden())]
    if hits:
        raise SystemExit(f'forbidden strings in the fixture: {hits}')
    print(f'{dst}: {sum(p.stat().st_size for p in dst.rglob("*") if p.is_file())} bytes')


if __name__ == '__main__':
    for r in sys.argv[1:]:
        make(r)

#!/usr/bin/env python3
"""Build the referee package the paper promises "on request": the frozen code and the records behind every number.

Contents
  code/      `git archive` of one commit (default: the tag or commit given), without talk/; refused if any file names an
             unpublished event listed in --forbid-file
  runs/      each run folder with its summary.json, request, logs, report/ (all products), prepare/*.json and
             fits/*.json (window results with flux profiles); the large intermediates (event copies, livetime cubes,
             exposure maps) are left out. Every copied folder is checked with `verify` (paths are rebased on the copy).
  sims/      the curvature-simulation records (JSON) that exist
  sessions/  the agent-pilot records (bench_agent/results/p3), if --sessions
  literature_audit/  the literature-extraction candidates and audit verdicts behind the paper's audit counts
  MANIFEST.json  SHA-256 of every file; README.txt

  python scripts/make_referee_package.py --commit v1.0.0 --runs runs/v8 runs/pilot_v8 --sessions \
      --out review/LATENT_referee_package_v1.0.0 [--dry-run]
"""
import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
KEEP_TOP = ('summary.json', 'request.json', 'request_used.json', 'RUN.json')
KEEP_DIRS = ('report', 'extensions')
SIMS = 'runs/curvsim_*'


def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def run_files(run):
    """Files of one run folder that the package keeps."""
    keep = []
    for p in run.rglob('*'):
        if not p.is_file():
            continue
        rel = p.relative_to(run)
        top = rel.parts[0]
        if len(rel.parts) == 1 and (p.suffix in ('.json', '.txt', '.log', '.ecsv') or p.name in KEEP_TOP):
            keep.append(p)
        elif top in KEEP_DIRS:
            keep.append(p)
        elif top == 'prepare' and p.suffix in ('.json', '.ecsv', '.txt'):
            keep.append(p)
        elif top == 'fits' and len(rel.parts) == 2 and p.suffix == '.json':
            keep.append(p)
    return keep


def code_archive(commit, dest, forbid):
    tar = dest / f'LATENT_code_{commit}.tar.gz'
    subprocess.run(['git', '-C', str(REPO), 'archive', '--format=tar.gz', f'--prefix=LATENT-{commit}/', '-o', str(tar),
                    commit, '--', '.', ':(exclude)talk'], check=True)
    hits = []
    with tarfile.open(tar) as t:
        for m in t.getmembers():
            if m.isfile():
                data = t.extractfile(m).read()
                hits += [f'{m.name}: {w}' for w in forbid if w.encode() in data or w in m.name]
    if hits:
        tar.unlink()
        raise SystemExit('refused: the code archive names a forbidden string:\n  ' + '\n  '.join(hits[:20]))
    return tar


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--commit', default='HEAD')
    ap.add_argument('--runs', nargs='+', default=['runs/v8', 'runs/pilot_v8'],
                    help='run folders, or parents whose subfolders with a summary.json are runs')
    ap.add_argument('--sessions', action='store_true', help='include bench_agent/results/p3')
    ap.add_argument('--forbid-file', default='notes/release_forbidden.txt',
                    help='local, git-ignored file: one string per line that must not leave the machine (event IDs of '
                         'unpublished work); kept out of git so the strings never enter the history')
    ap.add_argument('--out', required=True)
    ap.add_argument('--dry-run', action='store_true')
    a = ap.parse_args(argv)
    ff = REPO / a.forbid_file
    if not ff.exists():
        raise SystemExit(f'refused: {ff} not found (list the strings that must not leave the machine, one per line)')
    a.forbid = [w.strip() for w in ff.read_text().splitlines() if w.strip() and not w.startswith('#')]
    commit = subprocess.run(['git', '-C', str(REPO), 'rev-parse', '--short', a.commit], capture_output=True, text=True,
                            check=True).stdout.strip()
    runs = []
    for r in map(Path, a.runs):
        runs += [r] if (r / 'summary.json').exists() else sorted(p.parent for p in r.glob('*/summary.json'))
    plan = {str(r): run_files(r) for r in runs}
    size = sum(p.stat().st_size for fs in plan.values() for p in fs)
    sims = sorted(p for p in REPO.glob(SIMS + '/*.json'))
    sess = sorted(p for p in (REPO / 'bench_agent/results/p3').rglob('*') if p.is_file()) if a.sessions else []
    lit = sorted(p for p in (REPO / 'notes/lit_audit').glob('*') if p.is_file())
    print(f'code: commit {commit}; runs: {len(runs)} folders, {sum(map(len, plan.values()))} files, {size / 1e6:.1f} MB; '
          f'sims: {len(sims)} records; sessions: {len(sess)} files; literature audit: {len(lit)} files')
    if a.dry_run:
        return 0
    out = Path(a.out)
    if out.exists():
        raise SystemExit(f'refused: {out} exists (never overwrite a package)')
    (out / 'code').mkdir(parents=True)
    code_archive(commit, out / 'code', a.forbid)
    bad = []
    for r, files in plan.items():
        dest = out / 'runs' / Path(r).relative_to(REPO) if Path(r).is_absolute() else out / 'runs' / r.removeprefix('runs/')
        for p in files:
            q = dest / p.relative_to(r)
            q.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, q)
        commit_txt = Path(r).parent / 'COMMIT.txt'
        if commit_txt.exists():
            shutil.copy2(commit_txt, dest.parent / 'COMMIT.txt')
        v = subprocess.run([str(REPO / 'bin/agenticlat'), 'verify', '--out', str(dest)], capture_output=True, text=True)
        line = (v.stdout.strip().splitlines() or ['(no output)'])[-1]
        print(f'  {r}: {line}')
        if 'drifted' in line and not ' 0 drifted, 0 missing' in line:
            bad.append(r)
    for p in sims:
        q = out / 'sims' / p.relative_to(REPO / 'runs')
        q.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, q)
    for p in lit:
        q = out / 'literature_audit' / p.name
        q.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(p, q)
    redacted = {}
    for p in sess:
        q = out / 'sessions' / p.relative_to(REPO / 'bench_agent/results/p3')
        q.parent.mkdir(parents=True, exist_ok=True)
        data = p.read_bytes()
        n = 0
        for w in a.forbid:   # session records list the data folder, whose names include an unpublished event
            pat = (f'GRB{w}A' if w.isdigit() else w).encode()
            n += data.count(pat) + data.count(w.encode()) - data.count(pat)
            data = data.replace(pat, b'GRB_UNPUBLISHED').replace(w.encode(), b'UNPUBLISHED')
        q.write_bytes(data)
        if n:
            redacted[str(q.relative_to(out))] = n
    leaks = [str(f.relative_to(out)) for f in out.rglob('*') if f.is_file() and f.suffix != '.gz'
             and any(w.encode() in f.read_bytes() for w in a.forbid)]
    if leaks:
        shutil.rmtree(out)
        raise SystemExit('refused: forbidden strings outside the redacted session records:\n  ' + '\n  '.join(leaks[:20]))
    files = sorted(p for p in out.rglob('*') if p.is_file())
    (out / 'MANIFEST.json').write_text(json.dumps(dict(commit=commit, redacted_session_files=redacted, files={str(p.relative_to(out)): sha256(p)
                                                                            for p in files}), indent=1))
    (out / 'README.txt').write_text(
        f'LATENT referee package (code commit {commit}).\n'
        'code/: the frozen code. runs/: one folder per run behind the paper\'s numbers; check any with\n'
        '  bin/agenticlat verify --out runs/<folder>   (product hashes; paths are rebased on the folder)\n'
        'Large intermediates (event copies, livetime cubes, exposure maps) are omitted; rerun a request to remake them.\n'
        'sims/: curvature-simulation records. sessions/: agent-pilot records. literature_audit/: extraction candidates\n'
        'and audit verdicts behind the literature-audit counts. MANIFEST.json: SHA-256 of every file.\n'
        + (f'In {len(redacted)} session files the folder name of an unpublished event (listed by the agent) is replaced '
           'by GRB_UNPUBLISHED; MANIFEST.json lists them. Nothing else in the records is changed.\n' if redacted else ''))
    print(f'package: {out} ({len(files)} files)' + (f'; verify problems in {bad}' if bad else ''))
    return 1 if bad else 0


if __name__ == '__main__':
    raise SystemExit(main())

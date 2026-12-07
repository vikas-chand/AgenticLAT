"""The external-verifier path: an upload package for a verifier the code cannot call (ChatGPT on the web), and the
import of the stamp it returns.

  prepare(paths)            -> stamp/round<N>/LATENT_stamp_package_<event>_round<N>.zip
  import_stamp(paths, n, z) -> stamp.json, STAMP.md, claim_coverage.json and the verifier's scripts in round<N>/

Inside the package every file has a PACKAGE PATH: run-relative for the files of the run folder (report/..., fits/...,
assembled_report/...), inputs/<role>/<file> for inputs outside the run folder, code/<package>/<file> for code that
the provenance table hashes. package_manifest.json (in the zip) lists them with sha256 and size and no local path;
package_local_map.json (in the round folder only) maps each package path to the local file, so that validation and
release bind the verifier's keys to the bytes on disk. The run's own files are packed byte for byte (their hashes are
what the verifier checks), so the PI should know that run files such as check_data.json record local paths.
"""
import json
import re
import stat
import zipfile
from pathlib import Path

from .stamp import PRODUCER, content_lines, latest_round, snapshot, stamped_files
from .util import PKG_DIR, REPO, sha256, utc_now, write_json

TEMPLATE = REPO / 'skills' / 'latent-report' / 'BRIEF_STAMP_external.md'
VERIFIER = 'external (ChatGPT, OpenAI)'
MAX_FILE = 100 * 1024 ** 2          # a single input above this is left out (and listed)
MAX_TOTAL = 300 * 1024 ** 2
REQUIRED = ('stamp.json', 'STAMP.md', 'claim_coverage.json')
ALLOWED_EXT = {'.py', '.json', '.md', '.txt', '.log', '.csv'}
ROUND_OWN = {'part_lines.json', 'content_lines.json', 'input_manifest.json', 'package_manifest.json',
             'package_local_map.json', 'BRIEF_STAMP_external.md'}


def event_of(stem):
    return stem.replace('LATENT_report_', '')


def package_entries(paths, rec, run):
    """[(package path, local path, role)] and [left-out records] for the files a verifier needs."""
    entries, seen, left = [], set(), []

    def add(pkg, local, role):
        local = Path(local)
        if pkg in seen or not local.is_file():
            return
        if local.stat().st_size > MAX_FILE:
            left.append({'package_path': pkg, 'role': role, 'bytes': local.stat().st_size,
                         'reason': f'larger than {MAX_FILE // 1024 ** 2} MB'})
            return
        seen.add(pkg)
        entries.append((pkg, local, role))

    def run_rel(local):
        return str(Path(local).resolve().relative_to(paths.run))

    for f in stamped_files(paths, rec):
        add(run_rel(f), f, 'stamped')
        png = Path(f).with_suffix('.png')
        if Path(f).suffix == '.pdf' and png.is_file():
            add(run_rel(png), png, 'figure (PNG twin)')
    for rel in ['summary.json', 'check_data.json'] + rec.get('cited_run_files', []):
        add(rel, run.path(rel), 'run file')
    for p in run.summary.get('products', []):
        local = run.local(p['path'])
        if local.is_relative_to(paths.run):
            add(run_rel(local), local, 'run product')
    for rel in ('prepare/selected_gti.fits', 'prepare/catalog_roi.xml'):
        add(rel, run.path(rel), 'run file')
    for f in run.json('check_data.json').get('files', []):
        p = run.checkout_path(f['path'])
        pkg = f'inputs/{f["role"]}/{p.name}'
        if p.is_file() and p.stat().st_size > MAX_FILE:
            left.append({'package_path': pkg, 'role': f['role'], 'bytes': p.stat().st_size,
                         'reason': f'larger than {MAX_FILE // 1024 ** 2} MB',
                         'claims_affected': 'its row in the provenance table: the SHA-256 can only be compared with '
                                            'the value check_data.json records (and its size with check_data.json)'})
            continue
        if not p.is_file():
            left.append({'package_path': pkg, 'role': f['role'], 'bytes': None, 'reason': 'not on disk',
                         'claims_affected': 'its row in the provenance table'})
            continue
        add(pkg, p, f'input ({f["role"]})')
    req, rpath, _, _ = run.request()
    if rpath is not None:
        add(f'inputs/request/{rpath.name}', rpath, 'input (request)')
    commit, cpath = run.commit_record()
    if cpath:
        add('inputs/batch/COMMIT.txt', cpath, 'input (batch commit record)')
    for p in sorted(PKG_DIR.glob('*.py')):
        add(f'code/latent_report/{p.name}', p, 'code (hash only)')
    for p in sorted((PKG_DIR.parent / 'agenticlat').glob('*.py')):
        add(f'code/agenticlat/{p.name}', p, 'code (hash only)')
    return entries, left


def fill_brief(rec, stem, n, package_name, entries, left, producer=PRODUCER):
    stamped = [f'  - `{pkg}`' for pkg, _, role in entries if role == 'stamped']
    lo = ''
    if left:
        lo = ('- Left out of the package (too large or not on disk); the claims these files support can only be checked '
              'against the hashes the run recorded:\n' + '\n'.join(
                  f'  - `{x["package_path"]}` ({x.get("bytes") or "?"} bytes): {x["reason"]}; affects '
                  f'{x.get("claims_affected", "its provenance row")}' for x in left))
    prev = ''
    if n > 1:
        prev = (f'\n## Previous round\nThis is round {n}. Re-derive everything from the primitives (do not copy verdicts '
                f'from an earlier round).\n')
    fields = {'PRODUCER': producer, 'PACKAGE': package_name, 'STAMPED': '\n'.join(stamped), 'LEFT_OUT': lo,
              'UNSTAMPED_NAME': f'{stem}.unstamped.tex', 'ROUND': str(n), 'PREVIOUS_ROUND': prev}
    text = re.sub(r'\nTemplate\..*?\n\n', '\n', TEMPLATE.read_text(), count=1, flags=re.S)
    for k, v in fields.items():
        text = text.replace('{{' + k + '}}', v)
    left_fields = re.findall(r'\{\{[A-Z_]+\}\}', text)
    if left_fields:
        raise RuntimeError(f'external brief fields not filled: {left_fields}')
    return text


def prepare(paths):
    """Make the next round and its upload package; record the preparation in verification/round<N>_call.json."""
    from .cli import stem_of
    from .reader import Run
    rec = json.loads((paths.out / 'record_data.json').read_text())
    stem = stem_of(rec['event'])
    rec = json.loads((paths.out / f'{stem}.json').read_text())
    run = Run(paths.run)
    n = (latest_round(paths)[0] or 0) + 1
    rd = paths.out / 'stamp' / f'round{n}'
    rd.mkdir(parents=True, exist_ok=False)
    tex_text = (paths.out / f'{stem}.unstamped.tex').read_text()
    (rd / 'part_lines.json').write_text((paths.out / 'part_lines.json').read_text())
    write_json(rd / 'content_lines.json', content_lines(tex_text))
    entries, left = package_entries(paths, rec, run)
    write_json(rd / 'input_manifest.json', {pkg: sha256(local) for pkg, local, role in entries if role == 'stamped'})
    name = f'LATENT_stamp_package_{event_of(stem)}_round{n}.zip'
    brief = fill_brief(rec, stem, n, name, entries, left)
    (rd / 'BRIEF_STAMP_external.md').write_text(brief)
    manifest = {'package': name, 'event': rec['event'], 'run': rec['run'], 'round': n,
                'files': {pkg: {'sha256': sha256(local), 'bytes': Path(local).stat().st_size, 'role': role}
                          for pkg, local, role in entries},
                'left_out': left}
    write_json(rd / 'package_manifest.json', manifest)
    write_json(rd / 'package_local_map.json', {pkg: str(local) for pkg, local, role in entries})
    total = sum(v['bytes'] for v in manifest['files'].values())
    if total > MAX_TOTAL:
        raise RuntimeError(f'package would hold {total} bytes (> {MAX_TOTAL}); refusing')
    zpath = rd / name
    with zipfile.ZipFile(zpath, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in ('BRIEF_STAMP_external.md', 'package_manifest.json', 'part_lines.json', 'content_lines.json',
                  'input_manifest.json'):
            z.write(rd / f, f)
        for pkg, local, role in entries:
            z.write(local, pkg)
    vdir = paths.out / 'verification'
    vdir.mkdir(exist_ok=True)
    (vdir / f'round{n}_prompt.md').write_text(brief)
    meta = {'round': n, 'verifier': VERIFIER, 'prepared_utc': utc_now().isoformat(), 'package': name,
            'package_sha256': sha256(zpath), 'package_bytes': zpath.stat().st_size, 'files_in_package': len(entries),
            'uncompressed_bytes': total, 'left_out': left, 'prompt': f'round{n}_prompt.md',
            'instruction': instruction(name, n)}
    write_json(vdir / f'round{n}_call.json', meta)
    return n, zpath, meta


def instruction(name, n):
    return (f'Unzip {name}, read BRIEF_STAMP_external.md inside it and follow it exactly: re-derive every claim of the '
            f'report with your own Python code, then return one file, stamp_round{n}.zip, holding stamp.json, STAMP.md, '
            f'claim_coverage.json and all your .py scripts.')


# ------------------------------------------------------------------------------------------------ import
class ImportRefused(Exception):
    pass


def _members(z):
    """(info, relative name) of the zip's files, with one common top folder removed; refuses unsafe entries."""
    infos = [i for i in z.infolist() if not i.is_dir()]
    names = [i.filename for i in infos]
    tops = {n.split('/', 1)[0] for n in names}
    strip = len(tops) == 1 and all('/' in n for n in names)
    out = []
    for i in infos:
        name = i.filename.split('/', 1)[1] if strip else i.filename
        p = Path(name)
        if '\\' in i.filename or p.is_absolute() or '..' in p.parts or name.startswith('/'):
            raise ImportRefused(f'{i.filename}: a path outside the round folder')
        if p.parts and p.parts[0] == '__MACOSX' or p.name.startswith('._') or p.name == '.DS_Store':
            continue
        mode = i.external_attr >> 16
        if stat.S_ISLNK(mode):
            raise ImportRefused(f'{i.filename}: a symbolic link')
        if mode & 0o111:
            raise ImportRefused(f'{i.filename}: an executable')
        if p.suffix.lower() not in ALLOWED_EXT:
            raise ImportRefused(f'{i.filename}: not an expected file type ({", ".join(sorted(ALLOWED_EXT))})')
        if i.file_size > 200 * 1024 ** 2:
            raise ImportRefused(f'{i.filename}: larger than 200 MB')
        out.append((i, name))
    return out


def import_stamp(paths, n, zip_path):
    """Unpack the returned stamp into round<N>/ (only the expected files), record it, and return the call record."""
    rd = paths.out / 'stamp' / f'round{n}'
    call_p = paths.out / 'verification' / f'round{n}_call.json'
    if not (rd / 'package_local_map.json').is_file() or not call_p.is_file():
        raise ImportRefused(f'round {n} is not an external round prepared by --stage stamp --verifier external')
    if (rd / 'stamp.json').exists():
        raise ImportRefused(f'round {n} already holds a stamp; prepare a new round')
    zip_path = Path(zip_path)
    with zipfile.ZipFile(zip_path) as z:
        mem = _members(z)
        names = {name for _, name in mem}
        missing = [r for r in REQUIRED if r not in names]
        if missing:
            raise ImportRefused(f'the returned zip lacks {missing}')
        plan = []                                    # every member is checked before anything is written
        for info, name in mem:
            data = z.read(info)
            target = rd / name
            if Path(name).name in ROUND_OWN and len(Path(name).parts) == 1:
                if target.exists() and target.read_bytes() == data:
                    continue
                raise ImportRefused(f'{name}: would overwrite a file of the round that the package defined')
            if target.exists():
                raise ImportRefused(f'{name}: already exists in the round folder')
            plan.append((name, target, data))
        before = snapshot(paths.run, rd)
        written = []
        for name, target, data in plan:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o644)
            written.append(name)
    after = snapshot(paths.run, rd)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    s = json.loads((rd / 'stamp.json').read_text())
    meta = json.loads(call_p.read_text())
    meta.update({'imported_utc': utc_now().isoformat(), 'returned_zip': zip_path.name,
                 'returned_zip_sha256': sha256(zip_path), 'stamper': s.get('stamper'), 'files_imported': written,
                 'files_changed_outside_round': changed})
    write_json(call_p, meta)
    return meta

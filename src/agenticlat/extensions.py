"""extensions: unreviewed, agent- or user-written analyses on top of a verified run (PI decision 5 Dec 2026).

The core engine (src/agenticlat) is never edited to serve a request it does not support, and its checks are never
worked around. A request outside the core can instead become an EXTENSION:

  extensions/<name>/extension.json   name, description, author, status ("unreviewed" until merged), inputs it reads
  extensions/<name>/run.py           def main(run, out, args) -> dict  (reads the run, writes only into `out`)
  extensions/<name>/README.md        what it computes, assumptions, how it was checked
  extensions/<name>/test_<name>.py   at least one test

`bin/agenticlat ext <name> --out <run> [-- args]` runs it: the run must verify first (products bound, run complete);
the extension writes only into <run>/extensions/<name>/; afterwards every core product is re-hashed and a change
fails the extension; the framework (not the extension) writes manifest.json with the hashes of the extension's code,
the inputs it read, and its outputs, and labels everything "unreviewed extension". `bin/agenticlat verify` reports
extensions separately. An extension becomes part of the core only through a reviewed pull request (CONTRIBUTING.md).
"""
import importlib.util
import json
import re
import sys
import time
from pathlib import Path

from .util import sha256, utc_now, write_json

REPO = Path(__file__).resolve().parents[2]
EXT_ROOT = REPO / 'extensions'
NAME = re.compile(r'^[a-z][a-z0-9_]{1,40}$')
LABEL = 'unreviewed extension: not part of the validated engine; results are not validated products'


class Run:
    """What an extension may read: the run folder, its summary and request, and a helper that records each input."""

    def __init__(self, folder):
        self.folder = Path(folder).resolve()
        self.summary = json.loads((self.folder / 'summary.json').read_text())
        self._read = {}

    def path(self, rel):
        """A file of the run (relative to the run folder); recorded as an input of the extension."""
        p = (self.folder / rel).resolve()
        if self.folder not in p.parents:
            raise ValueError(f'{rel}: outside the run folder')
        if not p.is_file():
            raise FileNotFoundError(p)
        self._read[str(p.relative_to(self.folder))] = sha256(p)
        return p

    def json(self, rel):
        return json.loads(self.path(rel).read_text())


def _code_hash(folder):
    files = sorted(p for p in Path(folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts)
    return {str(p.relative_to(folder)): sha256(p) for p in files}


def _core_hashes(run):
    from .verify import product_states
    ps = product_states(run)
    if ps is None:
        return None, 'no summary.json'
    states, bad, s = ps
    if not s.get('products'):
        return None, 'summary lists no products'
    if bad:
        return None, f'{len(bad)} product(s) not bound: run `verify` first'
    if s.get('run_status') != 'complete':
        return None, f"run_status {s.get('run_status')!r}, not complete"
    return {p['path']: p['sha256'] for p in s['products']}, None


def load_spec(name, root=None):
    root = Path(root or EXT_ROOT)
    if not NAME.match(name):
        raise SystemExit(f'extension name {name!r}: lower case letters, digits and _ only')
    folder = root / name
    spec_f, run_f = folder / 'extension.json', folder / 'run.py'
    if not spec_f.is_file() or not run_f.is_file():
        raise SystemExit(f'{folder}: needs extension.json and run.py (copy extensions/_template)')
    spec = json.loads(spec_f.read_text())
    if spec.get('name') != name:
        raise SystemExit(f'{spec_f}: name {spec.get("name")!r} differs from the folder name {name!r}')
    return folder, spec


def run_extension(name, out, args=(), root=None):
    """Run one extension on a finished run. Returns 0 (done), 1 (failed) or 2 (refused)."""
    out = Path(out).resolve()
    folder, spec = load_spec(name, root)
    core, why = _core_hashes(out)
    if core is None:
        print(f'ext {name}: REFUSED: {why}')
        return 2
    dest = out / 'extensions' / name
    if dest.exists() and any(dest.iterdir()):
        print(f'ext {name}: REFUSED: {dest} already holds results; never overwrite: copy the run or remove that '
              'folder deliberately')
        return 2
    dest.mkdir(parents=True, exist_ok=True)
    code_before = _code_hash(folder)
    mod_spec = importlib.util.spec_from_file_location(f'agenticlat_ext_{name}', folder / 'run.py')
    mod = importlib.util.module_from_spec(mod_spec)
    run = Run(out)
    t0 = time.monotonic()
    status, error, result = 'done', None, None
    try:
        sys.path.insert(0, str(folder))
        mod_spec.loader.exec_module(mod)
        result = mod.main(run, dest, list(args))
    except Exception as exc:                          # an extension failure never touches the core run
        status, error = 'failed', repr(exc)[:500]
    finally:
        if sys.path and sys.path[0] == str(folder):
            sys.path.pop(0)
    core_after, _ = _core_hashes(out)
    if core_after != core:
        status, error = 'failed', 'the extension changed core products of the run; they no longer verify'
    if _code_hash(folder) != code_before:
        status, error = 'failed', 'the extension code changed while it ran'
    if result is not None:
        write_json(dest / 'result.json', dict(label=LABEL, extension=name, result=result))
    outputs = {str(p.relative_to(dest)): sha256(p) for p in sorted(dest.rglob('*'))
               if p.is_file() and p.name != 'manifest.json'}
    manifest = dict(label=LABEL, extension=name, status=status, error=error, made_utc=utc_now(),
                    wall_s=round(time.monotonic() - t0, 2), args=list(args),
                    extension_status=spec.get('status', 'unreviewed'), description=spec.get('description'),
                    code_sha256=code_before, inputs_sha256=run._read, outputs_sha256=outputs,
                    run_event=run.summary.get('event'), run_summary_sha256=sha256(out / 'summary.json'))
    write_json(dest / 'manifest.json', manifest)
    print(f'ext {name}: {status}' + (f' ({error})' if error else '') + f'; {len(outputs)} output file(s) in {dest}; '
          f'{LABEL}')
    return 0 if status == 'done' else 1


def verify_extensions(out, root=None):
    """[(name, state, detail)] for every extension result in a run: BOUND (outputs, inputs and code unchanged),
    DRIFTED (an output or input changed), CODE_CHANGED (the extension's code differs from the code that ran),
    FAILED (the extension failed when it ran)."""
    out = Path(out).resolve()
    rows = []
    for mf in sorted((out / 'extensions').glob('*/manifest.json')):
        m = json.loads(mf.read_text())
        dest, name = mf.parent, m.get('extension', mf.parent.name)
        if m.get('status') != 'done':
            rows.append((name, 'FAILED', m.get('error') or ''))
            continue
        bad = [f for f, h in m.get('outputs_sha256', {}).items() if not (dest / f).is_file() or sha256(dest / f) != h]
        bad += [f for f, h in m.get('inputs_sha256', {}).items() if not (out / f).is_file() or sha256(out / f) != h]
        if bad:
            rows.append((name, 'DRIFTED', ', '.join(bad[:5])))
            continue
        folder = Path(root or EXT_ROOT) / name
        if not folder.is_dir() or _code_hash(folder) != m.get('code_sha256'):
            rows.append((name, 'CODE_CHANGED', 'the extension code now differs from the code that made these results'))
            continue
        rows.append((name, 'BOUND', m.get('extension_status', 'unreviewed')))
    return rows

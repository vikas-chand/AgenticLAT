"""Read a finished LATENT run folder. Nothing here writes into the run.

Every value handed to the record is wrapped as {"value": v, "source": "<run-relative path>#<key path>"}, so the report
can name the file behind each number. Paths that the run recorded as absolute are rebased on the folder given (a
copied run is read from its own files, as `agenticlat verify` does).
"""
import json
from pathlib import Path

from .util import read_ecsv, sha256


class RunError(Exception):
    pass


def S(value, source):
    """A sourced value: the only form in which a number enters the report record."""
    return {'value': value, 'source': source}


class Run:
    def __init__(self, root):
        self.root = Path(root).resolve()
        self._cache = {}
        if not (self.root / 'summary.json').is_file():
            raise RunError(f'no summary.json in {self.root}')
        self.summary = self.json('summary.json')
        self.made_in = self.summary.get('out_dir') or str(self.root)

    # ---------------------------------------------------------------- paths
    @property
    def name(self):
        return self.root.name

    def path(self, rel):
        return self.root / rel

    def exists(self, rel):
        return (self.root / rel).is_file()

    def rel(self, recorded):
        """Run-relative path of a path the run recorded (absolute paths under the folder the run was made in)."""
        p = Path(str(recorded))
        for base in (Path(self.made_in), self.root):
            try:
                return str(p.relative_to(base))
            except ValueError:
                continue
        return None

    def local(self, recorded):
        """The file a recorded path points to, inside this run folder when it lies under the run."""
        r = self.rel(recorded)
        return self.root / r if r is not None else Path(str(recorded))

    def checkout_path(self, recorded):
        """A recorded path outside the run folder (request, input data), on this machine. The path itself when it
        exists; else, for a run made in another checkout of the repository (e.g. on a cluster) and copied here, the
        same relative path under this checkout: the run's recorded folder and this folder share their trailing parts
        (runs/<batch>/<run>), and the recorded prefix before them is replaced by this checkout's. Callers that need
        the identical file still compare its SHA-256 with the value the run recorded (request, check_data files)."""
        p = Path(str(recorded))
        if p.exists() or not self.made_in:
            return p
        rec, here = Path(self.made_in).parts, self.root.parts
        n = 0
        while n < min(len(rec), len(here)) and rec[-1 - n] == here[-1 - n]:
            n += 1
        if n == 0 or n >= len(rec):
            return p
        try:
            rel = p.relative_to(Path(*rec[:len(rec) - n]))
        except ValueError:
            return p
        return Path(*here[:len(here) - n]) / rel

    # ---------------------------------------------------------------- loaders
    def json(self, rel):
        key = ('json', rel)
        if key not in self._cache:
            try:
                self._cache[key] = json.loads((self.root / rel).read_text())
            except (OSError, ValueError) as exc:
                raise RunError(f'{rel}: {exc}')
        return self._cache[key]

    def ecsv(self, rel):
        key = ('ecsv', rel)
        if key not in self._cache:
            self._cache[key] = read_ecsv(self.root / rel)
        return self._cache[key]

    def get(self, rel, *keys, default=KeyError):
        """The value at keys inside a JSON file of the run."""
        node = self.json(rel)
        for k in keys:
            try:
                node = node[k]
            except (KeyError, IndexError, TypeError):
                if default is KeyError:
                    raise RunError(f'{rel}: no {"/".join(map(str, keys))}')
                return default
        return node

    def val(self, rel, *keys, default=KeyError):
        """S(value, 'rel#k1/k2') for a value inside a JSON file of the run."""
        v = self.get(rel, *keys, default=default)
        return S(v, f'{rel}#' + '/'.join(map(str, keys)))

    def sha(self, rel):
        return sha256(self.root / rel)

    # ---------------------------------------------------------------- run structure
    def windows_fitted(self):
        """Names of the per-window fit records fits/<name>.json (not the *_spectra.json ones), sorted."""
        return sorted(p.stem for p in (self.root / 'fits').glob('*.json') if not p.stem.endswith('_spectra'))

    def spectra_files(self):
        return sorted(p.name for p in (self.root / 'fits').glob('*_spectra.json'))

    def request_path(self):
        cd = self.json('check_data.json')
        return self.checkout_path(cd['request']) if cd.get('request') else None

    def request(self):
        """(request dict or None, path, sha256 now, sha256 the run recorded)."""
        p = self.request_path()
        rec = self.summary.get('request_sha256')
        if p is None or not p.is_file():
            return None, p, None, rec
        return json.loads(p.read_text()), p, sha256(p), rec

    def commit_record(self):
        """The engine commit the batch recorded in COMMIT.txt beside the run folder, if any: (text, path)."""
        p = self.root.parent / 'COMMIT.txt'
        if p.is_file():
            return p.read_text().strip(), p
        return None, None

    def ft2_path(self):
        cd = self.json('check_data.json')
        for f in cd.get('files', []):
            if f.get('role') == 'ft2':
                return self.checkout_path(f['path']), f.get('sha256')
        return None, None

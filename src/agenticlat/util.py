"""Shared helpers: hashing, strict JSON, UTC stamps, angular separation."""
import hashlib
import json
import math
import os
import time
from pathlib import Path

MEV_ERG = 1.602176634e-6
PKG_DIR = Path(__file__).resolve().parent


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def code_sha256():
    """One hash over every module of the package: a result depends on the whole engine, not on one file."""
    h = hashlib.sha256()
    for p in sorted(PKG_DIR.glob('*.py')):
        h.update(p.name.encode())
        h.update(sha256(p).encode())
    return h.hexdigest()


def fermitools_versions():
    """The fermitools conda packages (code, and data with the IRF calibration files and diffuse templates) of the
    environment that holds FERMI_DIR; None when FERMI_DIR is not set (unit tests)."""
    fd = os.environ.get('FERMI_DIR')
    if not fd:
        return None
    meta = Path(fd).resolve().parents[1] / 'conda-meta'
    return sorted(p.stem for p in meta.glob('fermitools*.json')) or None


def clean(x):
    """JSON-safe copy: numpy -> python, non-finite floats -> None."""
    if isinstance(x, dict):
        return {str(k): clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(v) for v in x]
    if hasattr(x, 'tolist'):
        return clean(x.tolist())
    if isinstance(x, float) and not math.isfinite(x):
        return None
    return x


def write_json(path, obj, exclusive=False):
    path = Path(path)
    with path.open('x' if exclusive else 'w') as f:
        json.dump(clean(obj), f, indent=2, allow_nan=False)
        f.write('\n')


def read_json(path):
    return json.loads(Path(path).read_text())


def utc_now():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def stamp():
    return time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())


def angsep_deg(ra1, dec1, ra2, dec2):
    """Great-circle separation (Vincenty form). Symmetric in its two points, so
    swapping the arguments cannot change the answer (the argument-order trap of
    catalogue entry B-67 cannot occur here)."""
    import numpy as np
    r1, d1, r2, d2 = map(np.radians, (ra1, dec1, ra2, dec2))
    dra = r2 - r1
    num = np.hypot(np.cos(d2) * np.sin(dra),
                   np.cos(d1) * np.sin(d2) - np.sin(d1) * np.cos(d2) * np.cos(dra))
    den = np.sin(d1) * np.sin(d2) + np.cos(d1) * np.cos(d2) * np.cos(dra)
    return np.degrees(np.arctan2(num, den))


def overlap(gtis, lo, hi):
    """Intersect a list of (start, stop) intervals with [lo, hi]."""
    return [(max(a, lo), min(b, hi)) for a, b in gtis if min(b, hi) > max(a, lo)]

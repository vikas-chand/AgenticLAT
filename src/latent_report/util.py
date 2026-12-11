"""Small helpers: hashing, ECSV reading, LaTeX escaping and number formatting.

Formatting rule (the PI's): a number already in a file may be formatted (rounded for display); a new number may not be
derived. Every formatter here only rounds.
"""
import csv
import datetime as dt
import hashlib
import io
import json
import math
import re
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent
REPO = PKG_DIR.parents[1]


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode()).hexdigest()


def code_sha256(pkg_dir=PKG_DIR):
    """One hash over every module of a package (file name + file sha256, sorted), as the engine hashes its own code."""
    h = hashlib.sha256()
    for p in sorted(Path(pkg_dir).glob('*.py')):
        h.update(p.name.encode())
        h.update(sha256(p).encode())
    return h.hexdigest()


def utc_now():
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def write_json(path, obj):
    Path(path).write_text(json.dumps(obj, indent=1, sort_keys=False, allow_nan=True) + '\n')


# ---------------------------------------------------------------------------------------------------------- ECSV
def _ecsv_value(text, dtype):
    if dtype.startswith('int'):
        return int(text)
    if dtype.startswith('float'):
        return float(text)
    if dtype == 'bool':
        return text == 'True'
    return text


def read_ecsv(path):
    """(columns, rows, meta) of an ECSV table written by astropy: rows are dicts keyed by column name.

    The header is YAML after '# '; the body is space-separated with double-quoted strings."""
    import yaml
    header, body = [], []
    for line in Path(path).read_text().splitlines():
        (header if line.startswith('#') else body).append(line)
    head = yaml.safe_load('\n'.join(h[2:] if h.startswith('# ') else h[1:] for h in header[1:]))
    dtypes = {c['name']: c['datatype'] for c in head['datatype']}
    meta = {}
    raw = head.get('meta') or []
    if isinstance(raw, dict):
        meta.update(raw)
    else:
        for item in raw:                     # !!omap: a list of (key, value) pairs (or one-key dicts)
            if isinstance(item, dict):
                meta.update(item)
            elif isinstance(item, (list, tuple)) and len(item) == 2:
                meta[item[0]] = item[1]
    reader = csv.reader(io.StringIO('\n'.join(body)), delimiter=' ', quotechar='"')
    names = next(reader)
    rows = [{n: _ecsv_value(v, dtypes.get(n, 'string')) for n, v in zip(names, r)} for r in reader if r]
    return names, rows, meta


# ---------------------------------------------------------------------------------------------------------- LaTeX
_TEX = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#', '_': r'\_', '{': r'\{',
        '}': r'\}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}'}


HOME = str(Path.home())


def display(s):
    """The form in which a path or tool text is printed: repository-relative inside the repository, the home folder
    written as ~ elsewhere. No local absolute path reaches a report."""
    s = str(s).replace(str(REPO) + '/', '').replace(HOME, '~')
    s = re.sub(r'/\S*?/envs/[^/\s]+', '<conda env>', s)                        # no cluster or user folders in a public report
    s = re.sub(r'/(?:RG|scratch|home|Users)/\S*?/(?:agenticlat|AgenticLAT)(?:/|(?=\s|$))', '', s)
    return re.sub(r'/(?:Users|home)/[^/\s]+', '~', s)


def tex(s):
    """Escape an identifier or free text for LaTeX (file names, warnings, tool output), in its display form."""
    return ''.join(_TEX.get(c, c) for c in display(s))


def tex_break(s):
    r"""Escape, then allow a line break after / _ & ) , = (long tool strings and paths)."""
    t = tex(s)
    for a in ('/', r'\_', r'\&', ')', ',', '='):
        t = t.replace(a, a + r'\allowbreak{}')
    return t


def tex_path(s):
    r"""A path or tool string in typewriter type that can break across lines."""
    return r'{\sloppy\texttt{' + tex_break(s) + '}}'


# ---------------------------------------------------------------------------------------------------------- numbers
def finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def fnum(x, nd=2):
    """Fixed-point display of a number from a file; '--' for a missing or non-finite value."""
    if not finite(x):
        return '--'
    return f'{x:.{nd}f}'


def fsig(x, sig=3):
    """Significant-figure display without exponent for moderate magnitudes."""
    if not finite(x):
        return '--'
    if x == 0:
        return '0'
    nd = max(0, sig - 1 - int(math.floor(math.log10(abs(x)))))
    return f'{x:.{nd}f}'


def mant_exp(x):
    e = int(math.floor(math.log10(abs(x)))) if x else 0
    return x / 10 ** e, e


def fsci(x, err=None, sig=3, math_mode=True):
    r"""$(m \pm e)\times10^{k}$ with the mantissa at `sig` significant figures and the error on the same exponent."""
    if not finite(x):
        return '--'
    m, e = mant_exp(x)
    nd = sig - 1
    if err is not None and finite(err):
        body = rf'({m:.{nd}f}\pm{err / 10 ** e:.{nd}f})\times10^{{{e}}}'
    else:
        body = rf'{m:.{nd}f}\times10^{{{e}}}'
    return f'${body}$' if math_mode else body


def fpm(x, err=None, nd=2, minus=None, plus=None):
    r"""$x \pm e$ or $x^{+p}_{-m}$ with nd decimals (math mode)."""
    if not finite(x):
        return '--'
    if finite(minus) and finite(plus):     # an error as recorded keeps its sign: a negative upper error prints as -e, not +-e
        up = f'+{plus:.{nd}f}' if plus >= 0 else f'{plus:.{nd}f}'
        lo = f'-{minus:.{nd}f}' if minus >= 0 else f'+{-minus:.{nd}f}'
        return rf'${x:.{nd}f}^{{{up}}}_{{{lo}}}$'
    if finite(err):
        return rf'${x:.{nd}f}\pm{err:.{nd}f}$'
    return f'${x:.{nd}f}$'


def numbers_in(text):
    """Every decimal number written in a text (LaTeX allowed): '7.61', '1.6e-4', '10^{-4}' gives -4, '$-3.25$' gives
    -3.25. Used by the prose lint, which demands that each one is in the part's data."""
    t = re.sub(r'\\(ref|label|cite\w*|includegraphics|section|subsection)\{[^}]*\}', ' ', text)
    t = t.replace('{,}', '').replace('\\,', ' ').replace('$', ' ').replace('~', ' ')
    t = re.sub(r'(?<=\d),(?=\d{3}\b)', '', t)
    out = []
    for m in re.finditer(r'(?<![A-Za-z_\\])[-+−]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', t):
        s = m.group(0).replace('−', '-')
        prev = t[max(0, m.start() - 1):m.start()]
        if prev and (prev.isalpha() or prev == '_'):
            continue
        try:
            out.append((s, float(s)))
        except ValueError:
            pass
    return out

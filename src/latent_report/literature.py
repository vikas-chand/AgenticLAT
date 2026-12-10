"""The literature step (step 9 of the Two_Breaks harness: QC, literature verdict, assembly), adapted to LATENT.

  freeze(run, notes, label)  -> <run>/literature/P0_frozen.json, written once: the verified run's summary.json SHA-256,
                                engine commit and request, the cross-step sanity checks (QC), and the blindness label
                                with the Codex-audit D1 rule verbatim. A11: what must be blind is the fit, not the
                                reading; a LATENT run is finished and verified before the freeze, so reading earlier is
                                allowed and disclosed
  check(run)                 -> (problems, notes) for sources.json and comparison.json: their schemas, the bindings to
                                the freeze, and what code can recompute (our values at the run files they name, every
                                quote inside its evidence text, every published number inside its quote, every P3
                                metric and verdict, the diagnostic reruns' single request change and their gaps, the
                                P1-P6 consistency rules)
  part(run)                  -> (values, tables, prose slots, files read, figure data) of the report part, or None
  draw(fig_data, stem)       -> the P3 "by eye" figure (L10): each difference in units of its tolerance
  append_lessons(run, path)  -> the P6 lessons appended to the campaign catalogue, deduplicated

Collecting and comparing are agent work (skills/latent-literature/SKILL.md). This code never reads a paper and never
judges a reconciliation; it checks that each verdict follows from the stated numbers and tolerance. Rules: the
Two_Breaks harness's LiteratureHarvest.md and SpectralFitting.md section G (P0-P6, L1, L2, L7, L10, L22, L23).
"""
import json
import math
import re
import unicodedata
from pathlib import Path

from .reader import Run, RunError, S
from .util import REPO, code_sha256, display, read_ecsv, sha256, utc_now, write_json

LIT = 'literature'
P0F, SF, CF = 'literature/P0_frozen.json', 'literature/sources.json', 'literature/comparison.json'
SCHEMAS = {'p0': 'literature_p0_frozen.schema.json', 'sources': 'literature_sources.schema.json',
           'comparison': 'literature_comparison.schema.json'}
D1 = ("blind-prediction scoring MUST accept only BLIND_FROZEN. ARCHIVAL_POSTFIT = predictions rest on a PREVIOUS "
      "production run (allowed as prior, disclosed). NONBLIND_CONTAMINATED = this burst's own new fit values were "
      "visible at freeze time")
RULE = (D1 + ". LATENT: the frozen result is a finished, verified run. BLIND_FROZEN = its request let the engine "
        "choose the windows and thresholds (windows auto). CATALOG_WINDOWS = the run used the windows and thresholds "
        "of the LAT GRB catalog (FERMILGRB), so it is not blind with respect to the catalog: its comparison holds the "
        "catalog's window quantities only and is scored as a REPRODUCTION check, kept apart from blind comparisons. A "
        "mislabelled frozen file is never edited: a dated sidecar literature/P0_status_<UTC>.json carries the corrected "
        "label.")
MEANING = {
    'BLIND_FROZEN': 'the engine chose the windows and thresholds itself; the request gave the trigger time and '
                    'position, whose sources the request section names (audit A009)',
    'ARCHIVAL_POSTFIT': 'the frozen run is a previous production run; it counts as a prior, not as a blind result',
    'NONBLIND_CONTAMINATED': 'published choices for this burst entered the request, so agreement with their source is '
                             'not independent evidence',
    'CATALOG_WINDOWS': 'the run used the windows and thresholds of the LAT GRB catalog (FERMILGRB), so agreement '
                       'with the catalog in those windows tests the reproduction of the catalog analysis (scored as '
                       'REPRODUCTION, apart from blind comparisons), not an independent measurement',
}
LOWER = ('ARCHIVAL_POSTFIT', 'NONBLIND_CONTAMINATED')     # labels --label may set (it never raises a label)
CATALOGUE = REPO / 'notes' / 'CAT231_LESSONS.md'
CAP_MINUTES = 10
MAX_RERUNS = 3
RERUN_KEYS = {'band': ('analysis/emin_mev', 'analysis/emax_mev'),
              'windows': ('analysis/windows', 'analysis/binning'),
              'event_class': ('analysis/irf_key', 'analysis/evclass', 'analysis/evtype'),
              'T0': ('event/t0_met', 'event/t0_source', 'evolution/t0_met', 'evolution/t0_source')}
# Scoring class of an item (PI, 6 Dec 2026), from the frozen label and the kind of the source compared.
SCORING = {'BLIND_FROZEN': 'BLIND', 'CATALOG_WINDOWS': 'REPRODUCTION', 'NONBLIND_CONTAMINATED': 'NOT-BLIND',
           'ARCHIVAL_POSTFIT': 'PRIOR'}
# A window quantity of the LAT GRB catalog: a likelihood column of the FERMILGRB row (GBM, LAT, BEST, extended window).
WINDOW_COLUMN = re.compile(r'"like_(gbm|lat|best|ext)_')
CARD = ('episode', 'intervals', 'instrument', 'energy_range', 'binning', 'statistic', 'cl_convention', 'model_menu',
        'best_model')


class Refused(Exception):
    pass


# ------------------------------------------------------------------------------------------------ helpers
def load_json(path):
    return json.loads(Path(path).read_text())


def schema_problems(obj, name):
    try:
        import jsonschema
    except ImportError:
        return [f'{SCHEMAS[name]}: the python package jsonschema is not installed, so nothing can be validated']
    schema = load_json(REPO / 'schemas' / SCHEMAS[name])
    errs = sorted(jsonschema.Draft7Validator(schema).iter_errors(obj), key=lambda e: [str(x) for x in e.absolute_path])
    return [f'{name}: {"/".join(map(str, e.absolute_path)) or "(top)"}: {e.message}' for e in errs]


def forbidden_words():
    """Strings that must not leave this machine: notes/release_forbidden.txt (local, git-ignored) and the ID the PI
    named, built so that its digits do not appear in this file."""
    f = REPO / 'notes' / 'release_forbidden.txt'
    words = [w.strip() for w in f.read_text().splitlines() if w.strip() and not w.startswith('#')] if f.exists() else []
    return words + [''.join(['26', '10', '24'])]


def decimals(x):
    """Decimals of a number as JSON wrote it (its shortest repr): 1.95 -> 2, 1.05e-05 -> 7, 33 -> 1."""
    m = re.fullmatch(r'-?\d+(?:\.(\d+))?(?:e([-+]?\d+))?', repr(float(x)))
    d = len(m.group(1) or '') if m else 6
    return d - int(m.group(2)) if m and m.group(2) else d


def is_num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def same_number(written, exact):
    """Is `written` the value `exact` rounded as written?"""
    if isinstance(written, bool) or isinstance(exact, bool):
        return written is exact
    return abs(float(exact) - float(written)) <= 0.5 * 10 ** (-decimals(written)) + 1e-9 * max(1.0, abs(exact))


def run_value(root, source):
    """The value at a run-file source: file.json#key/path (list indices as numbers), file.ecsv#<row name>/<column> or
    file.ecsv#row=<index>/<column>."""
    rel, _, key = source.partition('#')
    path = Path(root) / rel
    if not path.is_file():
        raise LookupError(f'{rel}: no such run file')
    if rel.endswith('.json'):
        node = load_json(path)
        for k in [k for k in key.split('/') if k]:
            try:
                node = node[int(k)] if isinstance(node, list) else node[k]
            except (KeyError, IndexError, ValueError, TypeError):
                raise LookupError(f'{source}: no such key')
        return node
    if rel.endswith('.ecsv'):
        row, _, col = key.partition('/')
        _, rows, _ = read_ecsv(path)
        if row.startswith('row='):           # a row by its index, for tables without unique names, e.g. photons.ecsv
            try:                             # (campaign lesson S9-11, 8 Dec 2026)
                return rows[int(row[4:])][col]
            except (ValueError, IndexError, KeyError):
                raise LookupError(f'{source}: no row {row!r} with column {col!r}')
        for r in rows:
            if str(r.get('name', r.get('window'))) == row and col in r:
                return r[col]
        raise LookupError(f'{source}: no row {row!r} with column {col!r}')
    raise LookupError(f'{source}: only .json and .ecsv run files can be sources')


def value_problems(root, value, source, where):
    """Problems with a value (number or [RA, Dec]) against its run-file source (string or pair)."""
    if value is None:
        return []
    if isinstance(value, list) != isinstance(source, list):
        return [f'{where}: a position needs a value pair and a source pair']
    bad = []
    for v, src in (zip(value, source) if isinstance(value, list) else [(value, source)]):
        try:
            got = run_value(root, src)
        except LookupError as exc:
            bad.append(f'{where}: {exc}')
            continue
        if not is_num(got) or not same_number(v, got):
            bad.append(f'{where}: {v!r} is not the value at {src} ({got!r}) rounded as written')
    return bad


def norm_text(s):
    """Text for quote matching: NFKC (ligatures), one dash form, no soft hyphens, plain quotes, single spaces."""
    s = unicodedata.normalize('NFKC', s).replace('­', '')
    s = re.sub('[‐‑‒–—−]', '-', s)
    s = s.replace('‘', "'").replace('’', "'").replace('“', '"').replace('”', '"')
    return re.sub(r'\s+', ' ', s).strip()


def quote_numbers(quote):
    """(value, decimals) of every number written in a quote: plain text or LaTeX, '1.2 x 10^-5' and '1.2e-5' forms."""
    t = norm_text(quote).replace('×', ' x ')
    t = re.sub(r'\\times', ' x ', t)
    t = re.sub(r'(\d+(?:\.\d+)?)\s*x\s*10\s*\^?\s*\{?\s*([-+]?\d+)\s*\}?', lambda m: f' {m.group(1)}e{m.group(2)} ', t)
    out = []
    for m in re.finditer(r'(?<![A-Za-z0-9.])[-+]?\d+(?:\.(\d+))?(?:[eE]([-+]?\d+))?', t):
        dec = len(m.group(1) or '') - (int(m.group(2)) if m.group(2) else 0)
        out.append((float(m.group(0)), dec))
    return out


QUOTE_SCALES = (1.0, -1.0, 1e3, 1e-3, 60.0, 1 / 60.0, 3600.0, 100.0, 0.01)


def number_in_quote(value, quote):
    nums = quote_numbers(quote)
    for v in (value if isinstance(value, list) else [value]):
        if not any(abs(x * s - v) <= 0.5 * 10 ** (-dec) * abs(s) + 1e-9 * max(1.0, abs(v))
                   for x, dec in nums for s in QUOTE_SCALES):
            return False
    return True


def quote_problems(root, quote, evidence_file, listed, where):
    """A quote must lie in its evidence file (when one is given) and that file must be listed under its source."""
    if not evidence_file:
        return []
    bad = []
    if listed is not None and evidence_file not in listed:
        bad.append(f'{where}: evidence file {evidence_file} is not listed under its source in sources.json')
    f = Path(root) / evidence_file
    if not f.is_file():
        bad.append(f'{where}: evidence file {evidence_file} is missing')
    elif norm_text(quote) not in norm_text(f.read_text(errors='replace')):
        bad.append(f'{where}: the quote is not in {evidence_file} (whitespace, dash and ligature forms aside)')
    return bad


def haversine_deg(a, b):
    ra1, de1, ra2, de2 = map(math.radians, (a[0], a[1], b[0], b[1]))
    h = math.sin((de2 - de1) / 2) ** 2 + math.cos(de1) * math.cos(de2) * math.sin((ra2 - ra1) / 2) ** 2
    return math.degrees(2 * math.asin(min(1.0, math.sqrt(h))))


def _side_err(x, up):
    """The error of one side on the side facing the other value (up: the other value is above)."""
    e = x.get('err_plus') if up else x.get('err_minus')
    return e if e is not None else x.get('err')


def p3_metric(ours, lit, tol):
    """(metric, verdict, error) of one comparison; lit is the published side after alignment. delta = lit - ours."""
    k, ov, lv = tol['kind'], ours.get('value'), lit.get('value')
    if ov is None or lv is None:
        return None, None, 'a side has no value'
    if k == 'position':
        if not (isinstance(ov, list) and isinstance(lv, list)):
            return None, None, 'tolerance kind position needs [RA, Dec] on both sides'
        if ours.get('err') is None or lit.get('err') is None:
            return None, None, 'tolerance kind position needs a radius (err) on both sides'
        sep, rc = haversine_deg(ov, lv), math.hypot(ours['err'], lit['err'])
        ratio = sep / rc if rc else math.inf
        return ({'separation_deg': sep, 'radius_combined_deg': rc, 'ratio': ratio},
                'AGREE' if ratio <= tol.get('n', 1.0) else 'TENSION', None)
    if isinstance(ov, list) or isinstance(lv, list):
        return None, None, 'a position needs tolerance kind position'
    d = lv - ov
    if k == 'combined_sigma':
        so, sl = _side_err(ours, d > 0), _side_err(lit, d < 0)
        if so is None or sl is None or math.hypot(so, sl) == 0:
            return None, None, 'tolerance kind combined_sigma needs an error on both sides'
        sc = math.hypot(so, sl)
        ns = abs(d) / sc
        return {'delta': d, 'sigma_combined': sc, 'n_sigma': ns}, 'AGREE' if ns <= tol['n'] else 'TENSION', None
    if k == 'absolute':
        return {'delta': d}, 'AGREE' if abs(d) <= tol['value'] else 'TENSION', None
    if k == 'relative':
        if lv == 0:
            return None, None, 'tolerance kind relative needs a non-zero published value'
        r = abs(d) / abs(lv)
        return {'delta': d, 'relative': r}, 'AGREE' if r <= tol['fraction'] else 'TENSION', None
    if k == 'limit':
        lims = {('ours', ours.get('limit')), ('lit', lit.get('limit'))} - {('ours', None), ('lit', None)}
        if len(lims) != 1:
            return None, None, 'tolerance kind limit needs a limit on exactly one side'
        side, lim = lims.pop()
        ok = {('ours', 'lower'): lv >= ov, ('ours', 'upper'): lv <= ov,
              ('lit', 'lower'): ov >= lv, ('lit', 'upper'): ov <= lv}[(side, lim)]
        return {'satisfied': ok}, 'AGREE' if ok else 'TENSION', None
    return None, None, f'unknown tolerance kind {k!r}'


def gap(metric, tol):
    """|difference| in units of the tolerance threshold (1 = at the threshold); None for a limit."""
    k = tol['kind']
    if k == 'combined_sigma':
        return metric['n_sigma'] / tol['n']
    if k == 'absolute':
        return abs(metric['delta']) / tol['value'] if tol['value'] else math.inf
    if k == 'relative':
        return metric['relative'] / tol['fraction']
    if k == 'position':
        return metric['ratio'] / tol.get('n', 1.0)
    return None


def published_side(it):
    """The published side of an item after alignment (NORMALISED: the aligned value and errors)."""
    side, a = dict(it['literature']), it['alignment']
    if a['status'] == 'NORMALISED' and a.get('literature_aligned'):
        side.update({k: a['literature_aligned'].get(k) for k in ('value', 'err', 'err_minus', 'err_plus')})
    return side


def effective_label(root, p0):
    """(label, source): the frozen label, or the latest dated sidecar literature/P0_status_<UTC>.json bound to it."""
    label, src = p0.get('P0_STATUS'), f'{P0F}#P0_STATUS'
    sha = sha256(Path(root) / P0F)
    for f in sorted((Path(root) / LIT).glob('P0_status_*.json')):
        side = load_json(f)
        if side.get('frozen_file_sha256') == sha and side.get('P0_STATUS') in MEANING:
            label, src = side['P0_STATUS'], f'{LIT}/{f.name}#P0_STATUS'
    return label, src


def is_window_quantity(it, sources):
    """Is the published side a window quantity of the LAT GRB catalog (a like_* column of the FERMILGRB row)?"""
    s = sources.get(it['literature']['source_id']) or {}
    return s.get('kind') == 'catalog' and bool(WINDOW_COLUMN.search(it['literature'].get('quote') or ''))


def scoring(label, it, sources):
    """BLIND, REPRODUCTION, NOT-BLIND or PRIOR (PI, 6 Dec 2026): a CATALOG_WINDOWS run reproduces the catalog."""
    return SCORING.get(label, 'NOT-BLIND')


def flatten(d, prefix=''):
    out = {}
    if isinstance(d, dict):
        for k, v in d.items():
            out.update(flatten(v, f'{prefix}/{k}' if prefix else str(k)))
    elif isinstance(d, list):
        for i, v in enumerate(d):
            out.update(flatten(v, f'{prefix}/{i}'))
        if not d:
            out[prefix] = []
    else:
        out[prefix] = d
    return out


def request_change(frozen_req, req):
    """(kinds, keys) of the request keys that differ (notes aside), mapped to the rerun kinds."""
    a, b = flatten(frozen_req), flatten(req)
    keys = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k) and not k.split('/')[-1].startswith('note')
                  and k != 'note')
    kinds = set()
    for k in keys:
        hit = [kind for kind, pre in RERUN_KEYS.items() if any(k == p or k.startswith(p + '/') for p in pre)]
        kinds.add(hit[0] if hit else 'other')
    return kinds, keys


# ------------------------------------------------------------------------------------------------ freeze and QC
def blindness(req):
    """(label, evidence, windows mode, number of windows, disclosures) from the request the run recorded."""
    an = req.get('analysis') or {}
    w = an.get('windows', 'auto')
    ref = req.get('reference') if isinstance(req.get('reference'), dict) else {}
    label = ref.get('label')
    if w in ('auto', None):
        disc = []
        if ref.get('table'):
            disc.append(f"the request names a reference table ({label or ref['table']}); the engine compares with it "
                        "after the fit, so neither the windows nor the fitted values depend on it")
        return 'BLIND_FROZEN', "request analysis.windows is 'auto': the engine chose the windows itself", 'auto', None, disc
    n = len(w) if isinstance(w, list) else None
    if label and re.search(r'catalog', label, re.I):
        return ('CATALOG_WINDOWS', f'request analysis.windows lists {n} window(s) and its reference is labelled '
                f'{label!r}', 'explicit', n, [])
    return ('NONBLIND_CONTAMINATED', f'request analysis.windows lists {n} window(s) chosen outside the engine'
            + (f' (reference {label!r})' if label else ', with no catalog reference'), 'explicit', n, [])


def qc_checks(run, req):
    """Cross-step sanity of the frozen run (step 9 QC): do the stages' headline numbers agree with one another?"""
    h = run.summary.get('headline') or {}
    out = []

    def add(name, fn):
        try:
            status, detail = fn()
        except (KeyError, TypeError, ValueError, ZeroDivisionError) as exc:
            status, detail = 'NOTE', f'cannot check: {type(exc).__name__} {exc}'
        out.append({'check': name, 'status': status, 'detail': detail})

    def detection():
        ld, ti = h['lat_detection'], h['time_integrated']
        if ld.get('window') != 'INT':
            return 'NOTE', f'detection window {ld.get("window")}, not INT'
        ok = same_number(round(ld['TS'], 6), ti['TS'])
        return ('PASS' if ok else 'FLAG'), f'detection TS {ld["TS"]:.2f} (INT) vs time-integrated TS {ti["TS"]:.2f}'

    def windows():
        bad = h['n_windows'] != h.get('n_expected', h['n_windows']) or h['n_detected'] > h['n_windows'] or h['failed']
        return ('FLAG' if bad else 'PASS'), (f'{h["n_windows"]} windows of {h.get("n_expected")} expected, '
                                             f'{h["n_detected"]} detected, failed {h["failed"] or "none"}')

    def photons():
        mx, f100, f1g = h['max_energy_photon'], h['first_photon_above_100MeV'], h.get('first_photon_above_1GeV')
        emax = (req.get('analysis') or {}).get('emax_mev', 100000)
        _, rows, _ = run.ecsv('report/photons.ecsv')
        top = max(rows, key=lambda r: r['energy_MeV'])
        bad = mx['energy_MeV'] > emax or abs(top['energy_MeV'] - h['max_photon_MeV']) > 1e-6 or \
            (f1g and f1g['t'] < f100['t'])
        two = abs(mx['energy_MeV'] - h['max_photon_MeV']) > 1e-6
        detail = (f'highest energy with P > p_min {mx["energy_MeV"]:.1f} MeV at {mx["t"]:.2f} s (band top {emax:g} '
                  f'MeV); first >100 MeV at {f100["t"]:.3f} s' + (f', first >1 GeV at {f1g["t"]:.3f} s' if f1g else ''))
        if two:
            detail += (f'. Two definitions: headline max_photon_MeV {h["max_photon_MeV"]:.1f} MeV is the highest-energy '
                       f'photon of any probability (P_GRB {top["P_GRB"]:.3f} at {top["t"]:.2f} s), max_energy_photon '
                       'requires P > p_min; say which one a comparison uses')
        return ('FLAG' if bad else 'NOTE' if two else 'PASS'), detail

    def timing():
        t = h['timing']
        bad = not (t['T05'] < t['T95']) or abs(t['T90'] - (t['T95'] - t['T05'])) > 1e-6 * max(1, t['T90']) \
            or t['onset_s'] > t['T05'] + 1e-6
        return ('FLAG' if bad else 'PASS'), (f'onset {t["onset_s"]:.3f} s, T05 {t["T05"]:.2f} s, T95 {t["T95"]:.2f} s'
                                             + (' (lower limit)' if t.get('T95_is_lower_limit') else '')
                                             + f', T90 {t["T90"]:.2f} s')

    def position():
        lo = h['localization']
        r95 = lo['stat_radii_deg']['0.95']
        st = 'PASS' if lo.get('radius_reliable') and lo['offset_from_request_deg'] <= 3 * r95 else \
            ('FLAG' if not lo.get('radius_reliable') else 'NOTE')
        return st, (f'offset from the request position {lo["offset_from_request_deg"]:.4f} deg; r95 {r95:.4f} deg; '
                    f'radius reliable {lo.get("radius_reliable")}')

    def decay():
        dc = h['decay']
        st = 'PASS' if dc.get('converged') and not dc.get('outside_grid') else 'FLAG'
        dt = dc['T0_decay_MET'] - run.summary['T0_MET']
        return st, (f'preferred {dc["preferred"]}, converged {dc.get("converged")}, outside grid '
                    f'{dc.get("outside_grid") or "none"}; decay T0 is the window T0 + {dt:.3f} s '
                    f'({dc["T0_decay_source"]})')

    def spectra():
        sm = h['spectral_models']
        n = sum(sm['preferred_counts'].values())
        return ('PASS' if n == sm['n_windows'] else 'FLAG'), (f'{n} preferences for {sm["n_windows"]} windows: '
                                                              f'{sm["preferred_counts"]}')

    def railing():
        at, fx = h.get('index_at_bound') or [], h.get('index_fixed') or []
        return ('NOTE' if at or fx else 'PASS'), (f'index at a bound in {at or "no detected window"}; index fixed in '
                                                  f'{fx or "no detected window"} (upper limits use a fixed index; L7)')

    def issues():
        c = run.summary.get('issues_counts') or {}
        return ('FLAG' if c.get('n_needs_PI_action') else 'PASS'), (f'{c.get("n_issues")} issue(s), '
                                                                    f'{c.get("n_needs_PI_action")} need the PI')

    for name, fn in (('detection', detection), ('windows', windows), ('photons', photons), ('timing', timing),
                     ('position', position), ('decay', decay), ('spectra', spectra), ('railing', railing),
                     ('issues', issues)):
        add(name, fn)
    return out


def freeze(root, notes=(), label=None):
    """Write literature/P0_frozen.json for a verified run; return (path, record)."""
    from .record import verify_now
    run = Run(root)
    d = run.root / LIT
    p0f = run.root / P0F
    if p0f.exists():
        raise Refused(f'{display(p0f)} exists: the freeze is immutable. A wrong label gets a dated sidecar '
                      'literature/P0_status_<UTC>.json; the frozen file is never edited')
    ver = verify_now(run.root)
    if ver['exit_code'] != 0:
        raise Refused('agenticlat verify does not pass on this run: ' + '; '.join(ver['output']))
    req, rpath, rsha_now, rsha_rec = run.request()
    if req is None:
        raise Refused(f'the request file the run names ({rpath}) is not on disk, so the blindness cannot be derived')
    if rsha_rec and rsha_now != rsha_rec:
        raise Refused(f'the request file {display(rpath)} changed since the run (sha256 {rsha_now[:16]}... now, '
                      f'{rsha_rec[:16]}... recorded)')
    derived, evidence, wmode, nwin, disc = blindness(req)
    override = None
    if label and label != derived:
        if label not in LOWER or not [n for n in notes if str(n).strip()]:
            raise Refused(f'--label may only lower the derived label {derived} to {" or ".join(LOWER)}, with a --note '
                          'that says why')
        override = {'derived': derived, 'reason': ' '.join(str(n) for n in notes)}
    early = sorted(str(f.relative_to(run.root)) for f in d.rglob('*') if f.is_file()) if d.is_dir() else []
    if early:
        disc.append('A11: literature files existed at the freeze (' + ', '.join(early) + '); the reading may come '
                    'first because the fit is blind: the run finished and verified before the freeze')
    fits = run.windows_fitted()
    code = run.get(f'fits/{fits[0]}.json', 'identity', 'code_sha256', default=None) if fits else None
    code_now = code_sha256(Path(__file__).resolve().parents[1] / 'agenticlat')
    commit, _ = run.commit_record()
    rec = {'schema': 'latent-literature-p0.v1', 'event': run.summary.get('event'), 'run': run.name,
           'frozen_utc': utc_now().isoformat().replace('+00:00', 'Z'),
           'summary_sha256': sha256(run.root / 'summary.json'), 'summary_made_utc': run.summary.get('made_utc'),
           'run_status': run.summary.get('run_status'),
           'verify': {'exit_code': ver['exit_code'], 'output': [display(x) for x in ver['output']]},
           'engine': {'commit_record': commit, 'code_sha256': code, 'code_sha256_now': code_now,
                      'unchanged_since_run': code == code_now},
           'request': {'file': rpath.name, 'sha256': rsha_now, 'windows': wmode, 'n_windows': nwin,
                       'reference_label': (req.get('reference') or {}).get('label')
                       if isinstance(req.get('reference'), dict) else None},
           'P0_STATUS': label or derived, 'P0_STATUS_RULE': RULE, 'P0_STATUS_EVIDENCE': evidence,
           'label_override': override,
           'disclosures': disc + [str(n) for n in notes if str(n).strip()],
           'qc': qc_checks(run, req), 'literature_files_at_freeze': early}
    bad = schema_problems(rec, 'p0')
    if bad:
        raise Refused('the frozen record does not validate (a defect of this code):\n  ' + '\n  '.join(bad))
    d.mkdir(exist_ok=True)
    write_json(p0f, rec)
    p0f.chmod(0o444)
    return p0f, rec


# ------------------------------------------------------------------------------------------------ check
def check_item(root, it, sources, lessons, intervals, camps, label='BLIND_FROZEN'):
    q, bad, notes = it['id'], [], []
    o, lit, a, p3, p4, p5, p6 = (it[k] for k in ('ours', 'literature', 'alignment', 'P3', 'P4', 'P5', 'P6'))
    bad += value_problems(root, o['value'], o['source'], f'{q}: ours')
    if o.get('err_source'):
        bad += value_problems(root, o.get('err'), o['err_source'], f'{q}: ours err')
    s = sources.get(lit['source_id'])
    if s is None:
        bad.append(f'{q}: literature: no source {lit["source_id"]} in sources.json')
    # P1: the published number with its quote
    if lit['P1'] == 'VERIFIED':
        if not (lit.get('quote') and lit.get('locator')):
            bad.append(f'{q}: P1 VERIFIED needs a quote and a locator (else PENDING)')
        else:
            if lit['value'] is not None and not number_in_quote(lit['value'], lit['quote']):
                bad.append(f'{q}: the published value {lit["value"]!r} is not written in its quote')
            bad += quote_problems(root, lit['quote'], lit.get('evidence_file'),
                                  [e['file'] for e in s['evidence']] if s else None, f'{q}')
    if (lit['P1'] == 'PENDING') != (p3['verdict'] == 'PENDING'):
        bad.append(f'{q}: P3 is PENDING exactly when the published value is P1 PENDING (an unverified number is '
                   'not diffed)')
    # P2: alignment, intervals (L1), camps (L2)
    if a['status'] == 'NOT-ALIGNABLE' and p3['verdict'] not in ('INCOMPARABLE', 'PENDING'):
        bad.append(f'{q}: alignment NOT-ALIGNABLE must give P3 INCOMPARABLE')
    if a['status'] == 'NORMALISED' and not (a.get('transform') and a.get('literature_aligned')):
        bad.append(f'{q}: alignment NORMALISED needs the transform and the aligned published value')
    if a['status'] != 'ALIGNED' and not a['differences']:
        bad.append(f'{q}: alignment {a["status"]} needs the convention differences listed')
    if p3['verdict'] == 'INCOMPARABLE' and a['status'] != 'NOT-ALIGNABLE' and None not in (o['value'], lit['value']):
        bad.append(f'{q}: P3 INCOMPARABLE needs alignment NOT-ALIGNABLE or a side without a value')
    io, il = o.get('interval'), lit.get('interval')
    for iv, side in ((io, 'ours'), (il, lit['source_id'])):
        if iv and (iv not in intervals or intervals[iv]['side'] != side):
            bad.append(f'{q}: interval {iv} is not a P2 interval of side {side}')
    if io in intervals and il in intervals and a['status'] == 'ALIGNED':
        ov = overlap(intervals[io], intervals[il])
        if not (ov['fraction_ours'] > 0.999 and ov['fraction_theirs'] > 0.999):
            bad.append(f'{q}: intervals {io} and {il} differ, so the alignment cannot be ALIGNED (L1: a trigger is '
                       'not an episode; normalise or call it INCOMPARABLE)')
    if camps and lit.get('camp') not in camps:
        bad.append(f'{q}: literature camp {lit.get("camp")!r} is not one of the P2 camps (L2)')
    # scoring (PI, 6 Dec 2026): catalog window quantities belong to the catalog-window run, all else to the auto run
    win = is_window_quantity(it, sources)
    if label == 'CATALOG_WINDOWS' and not win:
        bad.append(f'{q}: a CATALOG_WINDOWS run compares only window quantities of the LAT GRB catalog (FERMILGRB '
                   'like_* columns, scored as REPRODUCTION); compare this one in the burst\'s auto run')
    if label != 'CATALOG_WINDOWS' and win and p3['verdict'] in ('AGREE', 'TENSION'):
        bad.append(f'{q}: a window quantity of the LAT GRB catalog is compared in the burst\'s catalog-window run '
                   '(REPRODUCTION); here it can only be INCOMPARABLE, pointing there')
    if a.get('interval_only') and not (a['status'] == 'NOT-ALIGNABLE' and p3['verdict'] == 'INCOMPARABLE'
                                       and io in intervals and il in intervals):
        bad.append(f'{q}: interval_only needs alignment NOT-ALIGNABLE, P3 INCOMPARABLE and both P2 intervals')
    # P3: the metric and the verdict follow from the numbers and the tolerance
    if p3['verdict'] in ('AGREE', 'TENSION'):
        if not (p3.get('tolerance') and p3.get('metric')):
            bad.append(f'{q}: P3 {p3["verdict"]} needs a tolerance and a metric')
        else:
            m, verdict, err = p3_metric(o, published_side(it), p3['tolerance'])
            if err:
                bad.append(f'{q}: P3: {err}')
            else:
                shown = ', '.join(f'{k}={v:.4g}' if isinstance(v, float) else f'{k}={v}' for k, v in m.items())
                notes.append(f'{q}: P3 recomputed: {shown} -> {verdict}')
                for k, v in m.items():
                    w = p3['metric'].get(k)
                    if w is None:
                        bad.append(f'{q}: P3 metric lacks {k} (recomputed {v!r})')
                        continue
                    ok = (w is v) if isinstance(v, bool) else (is_num(w) and same_number(w, v))
                    if not ok:
                        bad.append(f'{q}: P3 metric {k}={w!r} is not the recomputed {v!r} rounded as written')
                if verdict != p3['verdict']:
                    bad.append(f'{q}: P3 says {p3["verdict"]} but the numbers and the tolerance give {verdict}')
    # P4
    if p3['verdict'] in ('TENSION', 'INCOMPARABLE') and not (p4.get('explanation') or '').strip():
        bad.append(f'{q}: P3 {p3["verdict"]} needs a P4 explanation')
    if p3['verdict'] == 'TENSION' and not (p4.get('L7_railing') or '').strip():
        bad.append(f'{q}: a TENSION needs the L7 check: our own railing (index at a bound or fixed) ruled out first')
    # P5
    v5 = p5['verdict']
    if p3['verdict'] in ('TENSION', 'INCOMPARABLE') and v5 == 'NOT-NEEDED':
        bad.append(f'{q}: P3 {p3["verdict"]} needs a P5 verdict')
    if v5 != 'NOT-NEEDED':
        for field, cond in (('why', True), ('domain', True), ('choice', v5 == 'EXPLAINED'),
                            ('evidence', v5 == 'GENUINE-DISAGREEMENT'),
                            ('discriminating_data', v5 in ('GENUINE-DISAGREEMENT', 'UNRESOLVED'))):
            if cond and not (p5.get(field) or '').strip():
                bad.append(f'{q}: P5 {v5} needs {field}')
    if v5 in ('GENUINE-DISAGREEMENT', 'UNRESOLVED') and p5['better_supported'] == 'n/a':
        bad.append(f'{q}: P5 {v5} must say which result is better supported (or neither)')
    # P6
    if (p3['verdict'] == 'TENSION' or v5 in ('GENUINE-DISAGREEMENT', 'UNRESOLVED')) and p6['attribution'] == 'none':
        bad.append(f'{q}: a tension or an open disagreement needs an attributed P6 lesson (an unattributed '
                   'difference teaches nothing)')
    if p6['attribution'] != 'none':
        les = lessons.get(p6.get('lesson_id'))
        if les is None:
            bad.append(f'{q}: P6 {p6["attribution"]} names no lesson in comparison.json lessons')
        elif les['attribution'] != p6['attribution'] or q not in les['items']:
            bad.append(f'{q}: P6 and lesson {les["id"]} disagree on the attribution or the lesson does not list {q}')
    return bad, notes


def check_rerun(root, rr, items, frozen_req):
    """A capped diagnostic rerun: a new verified run folder with exactly one request change, and its gaps."""
    from .record import verify_now
    bad, notes, r = [], [], rr['id']
    folder = (Path(root).parent / rr['folder']).resolve()
    if folder == Path(root).resolve() or Path(root).resolve() in folder.parents:
        return [f'{r}: the diagnostic run must be a NEW folder beside the frozen run, not the frozen run'], notes
    try:
        run = Run(folder)
    except RunError as exc:
        return [f'{r}: {exc}'], notes
    ver = verify_now(folder)
    if ver['exit_code'] != 0:
        bad.append(f'{r}: agenticlat verify does not pass on {rr["folder"]}')
    req = run.request()[0]
    if req is None:
        bad.append(f'{r}: the request of {rr["folder"]} is not on disk')
    elif frozen_req is not None:
        kinds, keys = request_change(frozen_req, req)
        if kinds != {rr['kind']}:
            bad.append(f'{r}: the request must differ from the frozen one by exactly ONE change of kind {rr["kind"]}; '
                       f'it differs in {keys or "nothing"}')
        else:
            notes.append(f'{r}: request change ({rr["kind"]}): {", ".join(keys)}')
    for res in rr['results']:
        it = items.get(res['item'])
        if it is None or res['item'] not in rr['items']:
            bad.append(f'{r}: result for {res["item"]}, which is not an item of this rerun')
            continue
        bad += value_problems(folder, res['value'], res['source'], f'{r}/{res["item"]}: value')
        tol = it['P3'].get('tolerance')
        interval = it['P3']['verdict'] == 'INCOMPARABLE' and it['alignment'].get('interval_only')
        if not tol or not (it['P3']['verdict'] == 'TENSION' or interval):
            bad.append(f'{r}/{res["item"]}: a rerun tests a TENSION, or an item INCOMPARABLE only by its interval '
                       '(interval_only), and needs the item\'s tolerance')
            continue
        if interval and rr['kind'] != 'windows':
            bad.append(f'{r}/{res["item"]}: an interval rerun changes the windows to the paper\'s interval, not the '
                       f'{rr["kind"]}')
        lit = published_side(it)
        after = dict(it['ours'], value=res['value'], err=res.get('err'), err_minus=res.get('err_minus'),
                     err_plus=res.get('err_plus'))
        m1, v1, e1 = p3_metric(after, lit, tol)
        m0, v0, e0 = (None, None, None) if interval else p3_metric(it['ours'], lit, tol)
        if e0 or e1 or gap(m1, tol) is None or (m0 is not None and gap(m0, tol) is None):
            bad.append(f'{r}/{res["item"]}: the gap cannot be computed ({e0 or e1 or "a limit has no gap"})')
            continue
        g0 = None if interval else gap(m0, tol)
        want = {'delta_before': None if interval else m0.get('delta'), 'delta_after': m1.get('delta'),
                'gap_before': g0, 'gap_after': gap(m1, tol),
                'moved_toward_theirs': None if interval else gap(m1, tol) < g0,
                'closes_gap': v1 == 'AGREE' and (interval or v0 == 'TENSION'), 'verdict_after': v1}
        notes.append(f'{r}/{res["item"]}: recomputed ' + ', '.join(
            f'{k}={v:.4g}' if isinstance(v, float) else f'{k}={v}' for k, v in want.items()))
        for k, v in want.items():
            w = res.get(k)
            ok = (w is v) if isinstance(v, bool) or v is None else (w == v) if isinstance(v, str) else (
                is_num(w) and same_number(w, v))
            if not ok:
                bad.append(f'{r}/{res["item"]}: {k}={w!r} is not the recomputed {v!r} rounded as written')
    return bad, notes


def overlap(a, b):
    """Overlap of two P2 intervals in MET: the span and the fraction of each interval it covers."""
    a0, a1 = a['T0_MET'] + a['start_s'], a['T0_MET'] + a['stop_s']
    b0, b1 = b['T0_MET'] + b['start_s'], b['T0_MET'] + b['stop_s']
    lo, hi = max(a0, b0), min(a1, b1)
    ov = max(0.0, hi - lo)
    return {'overlap_s': ov, 'fraction_ours': ov / (a1 - a0) if a1 > a0 else 0.0,
            'fraction_theirs': ov / (b1 - b0) if b1 > b0 else 0.0,
            'start_offset_s': b0 - a0, 'stop_offset_s': b1 - a1}


def check(root):
    """(problems, notes) for the literature files of a run folder; problems [] means valid."""
    root = Path(root).resolve()
    bad, notes = [], []
    if not (root / P0F).is_file():
        return [f'no {P0F}: freeze the run first (--stage freeze)'], notes
    p0 = load_json(root / P0F)
    bad += schema_problems(p0, 'p0')
    if D1 not in p0.get('P0_STATUS_RULE', ''):
        bad.append('P0: the Codex-audit D1 rule is not carried verbatim')
    if p0.get('summary_sha256') != sha256(root / 'summary.json'):
        bad.append('summary.json changed since the freeze: the comparison would not be about the frozen run')
    label, _ = effective_label(root, p0)
    if not (root / SF).is_file():
        return bad + [f'no {SF}: COLLECT comes next'], notes
    src = load_json(root / SF)
    sp = schema_problems(src, 'sources')
    bad += sp
    if sp:
        return bad, notes
    sources = {}
    for s in src['sources']:
        if s['id'] in sources:
            bad.append(f'sources: duplicate id {s["id"]}')
        sources[s['id']] = s
        for e in s['evidence']:
            f = root / e['file']
            if not f.is_file():
                bad.append(f'sources: {s["id"]}: evidence file {e["file"]} is missing')
            elif sha256(f) != e['sha256']:
                bad.append(f'sources: {s["id"]}: {e["file"]} has sha256 {sha256(f)}, not the one listed')
    c = src['collect']
    notes.append(f'collect: {c["minutes_spent"]:g} min against a cap of {c["cap_minutes"]:g}'
                 + (' (stopped by the cap)' if c['cap_hit'] else '') + f'; {len(src["sources"])} source(s); channels '
                 + ', '.join(f'{ch["channel"]} {ch["status"]}' for ch in src['channels']))
    if c['minutes_spent'] > c['cap_minutes']:
        notes.append(f'collect: over the cap by {c["minutes_spent"] - c["cap_minutes"]:g} min')
    for ch in src['channels']:
        if ch['status'] == 'RUN' and ch['channel'] == 'ads' and not ch.get('probe'):
            bad.append('sources: the ADS channel ran without a known-paper probe, so its zeros mean nothing')
    if not (root / CF).is_file():
        notes.append(f'no {CF}: COMPARE comes next')
        return bad, notes
    cmp_ = load_json(root / CF)
    cp = schema_problems(cmp_, 'comparison')
    bad += cp
    if cp:
        return bad, notes
    if cmp_['P0']['sha256'] != sha256(root / P0F):
        bad.append(f'comparison: P0 sha256 is not that of {P0F} ({sha256(root / P0F)})')
    if cmp_['P0']['P0_STATUS'] != label:
        bad.append(f'comparison: P0_STATUS {cmp_["P0"]["P0_STATUS"]} is not the frozen label {label}')
    if cmp_['sources']['sha256'] != sha256(root / SF):
        bad.append(f'comparison: sources sha256 is not that of {SF} ({sha256(root / SF)})')
    for k in ('event', 'run'):
        if cmp_[k] != p0.get(k):
            bad.append(f'comparison: {k} {cmp_[k]!r} is not the frozen {p0.get(k)!r}')
    # P1 cards: one per compared source, each entry quoted or PENDING
    cards = {}
    for rec in cmp_['P1_records']:
        sid = rec['source_id']
        if sid not in sources:
            bad.append(f'P1: card for unknown source {sid}')
            continue
        cards[sid] = rec
        listed = [e['file'] for e in sources[sid]['evidence']]
        for k in CARD:
            fld = rec[k]
            if fld['status'] == 'VERIFIED':
                if not (fld.get('value') and fld.get('quote') and fld.get('locator')):
                    bad.append(f'P1 {sid}/{k}: VERIFIED needs a value, a quote and a locator (else PENDING)')
                else:
                    bad += quote_problems(root, fld['quote'], fld.get('evidence_file'), listed, f'P1 {sid}/{k}')
    used = {it['literature']['source_id'] for it in cmp_['items']}
    for sid in sorted(used - set(cards)):
        bad.append(f'P1: source {sid} is compared but has no P1 card')
    # P2
    intervals = {}
    for iv in cmp_['P2']['intervals']:
        if iv['id'] in intervals:
            bad.append(f'P2: duplicate interval {iv["id"]}')
        if iv['side'] != 'ours' and iv['side'] not in sources:
            bad.append(f'P2: interval {iv["id"]} names unknown source {iv["side"]}')
        if iv['stop_s'] <= iv['start_s']:
            bad.append(f'P2: interval {iv["id"]} has stop <= start')
        intervals[iv['id']] = iv
    camps = {cp_['name'] for cp_ in cmp_['P2']['camps']}
    for cp_ in cmp_['P2']['camps']:
        for sid in cp_['sources']:
            if sid not in sources:
                bad.append(f'P2: camp {cp_["name"]!r} names unknown source {sid}')
    # lessons and items
    lessons = {}
    for les in cmp_['lessons']:
        if les['id'] in lessons:
            bad.append(f'lessons: duplicate id {les["id"]}')
        lessons[les['id']] = les
        need = {'our-bug': ('issue', 'test'), 'their-issue': ('separating_test',),
                'convention': ('normalisation_rule',)}[les['attribution']]
        for n in need:
            if not (les.get(n) or '').strip():
                bad.append(f'lessons: {les["id"]} ({les["attribution"]}) needs {n}')
    ids = [it['id'] for it in cmp_['items']]
    for q in sorted({q for q in ids if ids.count(q) > 1}):
        bad.append(f'items: duplicate id {q}')
    for les in cmp_['lessons']:
        for q in les['items']:
            if q not in ids:
                bad.append(f'lessons: {les["id"]} lists {q}, which is not an item')
    for rp in cmp_['refit_proposals']:
        for q in rp['items']:
            if q not in ids:
                bad.append(f'refit_proposals: {q} is not an item')
    items = {it['id']: it for it in cmp_['items']}
    for it in cmp_['items']:
        b, n = check_item(root, it, sources, lessons, intervals, camps, label)
        bad += b
        notes += n
        for r in it['P4']['reruns']:
            if r not in {rr['id'] for rr in cmp_['reruns']}:
                bad.append(f'{it["id"]}: P4 names rerun {r}, which is not in reruns')
    # P4 capped diagnostic reruns
    if len(cmp_['reruns']) > MAX_RERUNS:
        bad.append(f'reruns: {len(cmp_["reruns"])} diagnostic reruns, more than the cap of {MAX_RERUNS}')
    run = Run(root)
    frozen_req = run.request()[0]
    rids = [rr['id'] for rr in cmp_['reruns']]
    for r in sorted({r for r in rids if rids.count(r) > 1}):
        bad.append(f'reruns: duplicate id {r}')
    for it in cmp_['items']:
        if it['alignment'].get('interval_only') and len(it['P4']['reruns']) > 1:
            bad.append(f'{it["id"]}: an item INCOMPARABLE by its interval gets ONE diagnostic rerun at most')
    cls = {}
    for it in cmp_['items']:
        k = scoring(label, it, sources)
        cls[k] = cls.get(k, 0) + 1
    notes.append('scoring: ' + ', '.join(f'{v} {k}' for k, v in sorted(cls.items())))
    for rr in cmp_['reruns']:
        for q in rr['items']:
            if q not in items or rr['id'] not in items[q]['P4']['reruns']:
                bad.append(f'{rr["id"]}: item {q} does not list this rerun in its P4')
        b, n = check_rerun(root, rr, items, frozen_req)
        bad += b
        notes += n
    h = run.summary.get('headline') or {}
    notes.append(f'L7: summary.json headline index_at_bound {h.get("index_at_bound")}, index_fixed '
                 f'{h.get("index_fixed")}')
    words = forbidden_words()
    for f in [root / SF, root / CF] + [root / e['file'] for s in src['sources'] for e in s['evidence']]:
        if f.is_file() and any(w in f.read_text(errors='replace') for w in words):
            notes.append(f'WARNING: {display(f)} holds a string of notes/release_forbidden.txt: scrub it before '
                         'anything leaves this machine')
    return bad, notes


# ------------------------------------------------------------------------------------------------ report part
INTENT_OPENING = (
    'Say how the run was compared with published results: that the verified run is the frozen result and what its '
    'label means for this burst (with the disclosures and the cross-step QC), which channels were searched and how '
    'long the collection took against the cap, which sources were used and what each analysed (the P1 cards), which '
    'conventions were aligned (band, interval and its T0, event class, index sign, photon or energy flux, confidence '
    'level, radius definition) and the default tolerance; and that differences are reconciled by explanation and, at '
    "most, capped diagnostic reruns that never replace the frozen run. Every number must be in this part's data.")
INTENT_READING = (
    'Read the comparison table and figure: how many quantities agree within their tolerance, which are in tension, '
    'which are incomparable or pending and why (interval overlap, camps), and what agreement does and does not show '
    "(results that share photons, response functions or tools are one look, not two). Every number must be in this "
    "part's data.")


def item_intent(it):
    return (f'Item {it["id"]} ({it["quantity"]}): P3 {it["P3"]["verdict"]}, P5 {it["P5"]["verdict"]}. Say what '
            'differs between the two results and why (conventions, interval and T0, data, method), what the L7 check '
            'and any diagnostic rerun showed (did ours move toward theirs, by how much, which single change closes the '
            'gap), which result is better supported and in which domain each holds, what data would discriminate, and '
            f'the lesson (P6: {it["P6"]["attribution"]}). Hedge as the evidence allows. Every number must be in this '
            "part's data.")


def needs_paragraph(it):
    return it['P3']['verdict'] == 'TENSION' or it['P5']['verdict'] in ('GENUINE-DISAGREEMENT', 'UNRESOLVED')


def pulls(cmp_):
    """Figure data (L10): each AGREE or TENSION item's difference in units of its tolerance threshold, with each
    side's error in the same units where the tolerance has them."""
    out = []
    for it in cmp_['items']:
        p3 = it['P3']
        tol, m = p3.get('tolerance'), p3.get('metric') or {}
        if p3['verdict'] not in ('AGREE', 'TENSION') or not tol or tol['kind'] == 'limit':
            continue
        lit = published_side(it)
        o = it['ours']
        x = gap(p3_metric(o, lit, tol)[0], tol)
        k = tol['kind']
        if k == 'combined_sigma':
            d = m['delta']
            x = math.copysign(x, d)
            unit = tol['n'] * m['sigma_combined']
            eo, el = _side_err(o, d > 0) / unit, _side_err(lit, d < 0) / unit
        elif k == 'position':
            unit = tol.get('n', 1.0) * m['radius_combined_deg']
            eo, el = o['err'] / unit, lit['err'] / unit
        else:
            x = math.copysign(x, m['delta'])
            eo = el = None
        out.append({'id': it['id'], 'quantity': it['quantity'], 'x': x, 'err_ours': eo, 'err_lit': el,
                    'verdict': p3['verdict'], 'kind': k})
    return out


def part(root):
    """(values, tables, slots, files read, figure data) of the report part from literature/, or None without a
    comparison.json. Raises Refused when the literature files do not pass check()."""
    root = Path(root).resolve()
    if not (root / CF).is_file():
        return None
    bad, _ = check(root)
    if bad:
        raise Refused('the literature files do not pass --stage literature:\n  ' + '\n  '.join(bad))
    p0, src, cmp_ = load_json(root / P0F), load_json(root / SF), load_json(root / CF)
    label, label_src = effective_label(root, p0)
    counts = {}
    for it in cmp_['items']:
        counts[it['P3']['verdict']] = counts.get(it['P3']['verdict'], 0) + 1
    intervals = {iv['id']: iv for iv in cmp_['P2']['intervals']}
    ovl = []
    for a in [iv for iv in cmp_['P2']['intervals'] if iv['side'] == 'ours']:
        for b in [iv for iv in cmp_['P2']['intervals'] if iv['side'] != 'ours']:
            ovl.append({'ours': a['id'], 'theirs': b['id'], **overlap(a, b)})
    comparable = [it['id'] for it in cmp_['items'] if it['alignment']['status'] in ('ALIGNED', 'NORMALISED')
                  and it['P3']['verdict'] in ('AGREE', 'TENSION')]
    normmap = [{'item': it['id'], 'transform': it['alignment']['transform']} for it in cmp_['items']
               if it['alignment']['status'] == 'NORMALISED']
    values = {
        'P0_STATUS': S(label, label_src),
        'P0_meaning': S(MEANING[label], 'schemas/literature_p0_frozen.schema.json#definitions/P0_STATUS'),
        'P0_rule_D1': S(D1, f'{P0F}#P0_STATUS_RULE'),
        'frozen_utc': S(p0['frozen_utc'], f'{P0F}#frozen_utc'),
        'summary_sha256': S(p0['summary_sha256'], f'{P0F}#summary_sha256'),
        'engine': S(p0['engine'], f'{P0F}#engine'),
        'request': S(p0['request'], f'{P0F}#request'),
        'disclosures': S(p0['disclosures'], f'{P0F}#disclosures'),
        'qc': S(p0['qc'], f'{P0F}#qc'),
        'collector': S(src['collector'], f'{SF}#collector'),
        'collect': S(src['collect'], f'{SF}#collect'),
        'channels': S([{'channel': c['channel'], 'status': c['status'], 'n_queries': len(c['queries']),
                        'note': c['note']} for c in src['channels']], f'{SF}#channels'),
        'comparer': S(cmp_['comparer'], f'{CF}#comparer'),
        'compared_utc': S(cmp_['compared_utc'], f'{CF}#compared_utc'),
        'tolerance_default': S(cmp_['tolerance_default'], f'{CF}#tolerance_default'),
        'counts': S(counts, f'{CF}#items (count by P3 verdict)'),
        'n_items': S(len(cmp_['items']), f'{CF}#items (count)'),
        'comparable': S(comparable, f'{CF}#items (alignment ALIGNED or NORMALISED, P3 AGREE or TENSION)'),
        'normalisation_map': S(normmap, f'{CF}#items/*/alignment/transform'),
        'camps': S(cmp_['P2']['camps'], f'{CF}#P2/camps'),
        'reruns': S(cmp_['reruns'], f'{CF}#reruns'),
        'lessons': S(cmp_['lessons'], f'{CF}#lessons'),
        'refit_proposals': S(cmp_['refit_proposals'], f'{CF}#refit_proposals'),
    }
    labels = {s['id']: s['label'] for s in src['sources']}
    srows = [{'id': s['id'], 'label': s['label'], 'kind': s['kind'], 'bibcode': s['bibcode'], 'gcn': s['gcn'],
              'arxiv': s.get('arxiv'), 'title': s['title'], 'use': s['use'], 'measures': s['measures'],
              'match': s['match']} for s in src['sources']]
    irows = []
    srcmap = {s['id']: s for s in src['sources']}
    for it in cmp_['items']:
        row = {k: it[k] for k in ('id', 'quantity', 'ours', 'literature', 'alignment', 'P3', 'P4', 'P5', 'P6')}
        row['source_label'] = labels.get(it['literature']['source_id'], it['literature']['source_id'])
        row['scoring'] = scoring(label, it, srcmap)
        irows.append(row)
    sc = {}
    for r_ in irows:
        sc.setdefault(r_['scoring'], {}).setdefault(r_['P3']['verdict'], 0)
        sc[r_['scoring']][r_['P3']['verdict']] += 1
    values['scoring'] = S(sc, f'{CF}#items (scoring class from {label_src} and the source kind; PI, 6 Dec 2026)')
    crows = [dict(rec, label=labels.get(rec['source_id'], rec['source_id'])) for rec in cmp_['P1_records']]
    tables = [
        {'id': 'litsources', 'caption': 'Sources listed at the collection', 'source': f'{SF}#sources',
         'columns': [{'key': k, 'label': k} for k in ('id', 'label', 'kind', 'bibcode', 'gcn', 'title', 'use',
                                                       'measures')], 'rows': srows},
        {'id': 'litcards', 'caption': 'P1 cards of the compared sources', 'source': f'{CF}#P1_records',
         'columns': [{'key': k, 'label': k} for k in ('source_id',) + CARD], 'rows': crows},
        {'id': 'litintervals', 'caption': 'P2 intervals', 'source': f'{CF}#P2/intervals',
         'columns': [{'key': k, 'label': k} for k in ('id', 'side', 'label', 'start_s', 'stop_s', 'T0_MET',
                                                       'band_MeV', 'event_class')],
         'rows': list(intervals.values())},
        {'id': 'litoverlap', 'caption': 'P2 interval overlap (computed by latent_report from the P2 intervals)',
         'source': f'{CF}#P2/intervals (overlaps computed at report time)',
         'columns': [{'key': k, 'label': k} for k in ('ours', 'theirs', 'overlap_s', 'fraction_ours',
                                                       'fraction_theirs', 'start_offset_s', 'stop_offset_s')],
         'rows': ovl},
        {'id': 'litcompare', 'caption': 'Quantities compared', 'source': f'{CF}#items',
         'columns': [{'key': k, 'label': k} for k in ('id', 'quantity', 'ours', 'literature', 'alignment', 'P3',
                                                       'P4', 'P5', 'P6')], 'rows': irows},
    ]
    slots = {'opening': INTENT_OPENING, 'reading': INTENT_READING}
    for it in cmp_['items']:
        if needs_paragraph(it):
            slots[f'item_{it["id"]}'] = item_intent(it)
    files = [P0F, SF, CF] + sorted({e['file'] for s in src['sources'] for e in s['evidence']})
    files += sorted(f'{LIT}/{f.name}' for f in (root / LIT).glob('P0_status_*.json'))
    return values, tables, slots, files, pulls(cmp_)


def draw(fig_data, event, stem):
    """The P3 figure, by eye (L10): per compared item, ours at 0 and the published value at its difference, both in
    units of the item's tolerance threshold; the shaded band is the tolerance."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from latent_plot import COLORS, save_to as save_fig  # the PI's PlotHelper style (PI, 6 Dec 2026)
    from latent_plot import apply_style as apply_pub_style
    apply_pub_style()
    n = max(1, len(fig_data))
    fig, ax = plt.subplots(figsize=(9.0, 1.4 + 0.6 * n))
    ax.axvspan(-1, 1, color='0.88', lw=0, label='within the tolerance')
    ax.axvline(0, color='0.5', lw=0.8)
    for i, d in enumerate(fig_data):
        y = n - 1 - i
        ax.errorbar([0], [y + 0.12], xerr=[[d['err_ours']], [d['err_ours']]] if d['err_ours'] is not None else None,
                    fmt='s', color=COLORS['agent'], ms=6, capsize=3, label='LATENT (this run)' if i == 0 else None)
        col = COLORS['reference'] if d['verdict'] == 'TENSION' else '#2e8b57'
        ax.errorbar([d['x']], [y - 0.12], xerr=[[d['err_lit']], [d['err_lit']]] if d['err_lit'] is not None else None,
                    fmt='o', color=col, ms=6, capsize=3, label='published (aligned)' if i == 0 else None)
    import textwrap
    ax.set_yticks(range(n))
    ax.set_yticklabels(['\n'.join(textwrap.wrap(f'{d["id"]} {d["quantity"]}', 30, max_lines=2, placeholder=' ...'))
                        for d in reversed(fig_data)] or [''], fontsize=10)
    lim = max([1.5] + [abs(d['x']) + (d['err_lit'] or 0) + 0.3 for d in fig_data])
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-0.7, n - 0.3)
    ax.set_xlabel('(published $-$ LATENT) / tolerance threshold')
    ax.legend(loc='lower center', bbox_to_anchor=(0.5, 1.0), ncol=3, fontsize=10, frameon=False)
    return save_fig(fig, stem)


# ------------------------------------------------------------------------------------------------ lessons
SECTION = "## Literature comparisons (skills/latent-literature)"
HEADER = """# cat231: lessons

""" + SECTION + """

Campaign catalogue of paper 2 (LATENT end to end on the 231 bursts of the second LAT GRB catalog). Each entry below is
a P6 lesson of one burst's literature comparison (skills/latent-literature/SKILL.md, step 9 of the Two_Breaks harness),
appended by `bin/agenticlat assemble-report --out <run> --stage lessons` from the run's literature/comparison.json, in
the pattern of the FXT catalogue (~/Desktop/Projects/FBOTs_LAT/notes/FXT_LESSONS_BUG_CATALOGUE.md): what happened /
why it survived / detection / fix, with attribution (our-bug: fix, test and commit; their-issue: the discriminating
test; convention: a normalisation rule), trigger condition and verification hook ("when X, check Y before claiming Z").

Skill changes proposed here wait for the PI's approval as the LAT expert; they are never applied automatically.
A lesson that repeats an entry names it (`dedup_of`) and is recorded as a recurrence line under that entry.

---
"""


def _norm(s):
    return re.sub(r'[^a-z0-9]+', ' ', (s or '').lower()).strip()


def lesson_entry(n, les, cmp_, run_rel, label, csha):
    extra = {'our-bug': [('Issue to open', les.get('issue')), ('Test', les.get('test')),
                         ('Commit', les.get('commit') or 'none yet (issue open)')],
             'their-issue': [('Discriminating test', les.get('separating_test'))],
             'convention': [('Normalisation rule', les.get('normalisation_rule'))]}[les['attribution']]
    psc = les.get('proposed_skill_change')
    lines = [f'### CAT-{n:03d} {les["title"]}',
             f'<!-- key: {cmp_["event"]}/{les["id"]}; trigger: {_norm(les["trigger"])}; comparison sha256 '
             f'{csha[:16]} -->',
             f'- **Burst.** {cmp_["event"]} (run `{run_rel}`, P0 {label}; items {", ".join(les["items"])}). '
             f'**Attribution:** {les["attribution"]}.',
             f'- **What happened.** {les["what_happened"]}',
             f'- **Why it survived.** {les["why_it_survived"]}',
             f'- **Detection.** {les["detection"]}',
             f'- **Fix.** {les["fix"]}',
             f'- **Trigger and hook.** {les["trigger"]} {les["verification_hook"]}']
    lines += [f'- **{k}.** {v}' for k, v in extra]
    lines += ['- **Proposed skill change (awaits the PI).** '
              + (f'`{psc["file"]}`: {psc["change"]}' if psc else 'none'),
              f'- **Source.** `{run_rel}/{CF}` (appended {utc_now().isoformat().replace("+00:00", "Z")}).', '']
    return '\n'.join(lines)


def append_lessons(root, catalogue=None):
    """Append the burst's lessons to the catalogue; return (appended keys, skipped keys, catalogue path).
    A lesson with dedup_of becomes a recurrence line under that entry; a new lesson whose trigger equals an
    existing entry's trigger is refused until it names that entry."""
    root = Path(root).resolve()
    cat = Path(catalogue) if catalogue else CATALOGUE
    bad, _ = check(root)
    if bad:
        raise Refused('the literature files do not pass --stage literature:\n  ' + '\n  '.join(bad))
    cmp_ = load_json(root / CF)
    label, _ = effective_label(root, load_json(root / P0F))
    text = cat.read_text() if cat.exists() else HEADER
    if SECTION not in text:          # a catalogue other stages also write: the literature lessons get their own section
        text = text.rstrip('\n') + '\n\n' + SECTION + HEADER.split(SECTION, 1)[1]
    n = len(re.findall(r'^### CAT-\d{3}', text, flags=re.M))
    csha = sha256(root / CF)
    run_rel = display(root)
    words = forbidden_words()
    added, skipped = [], []
    for les in cmp_['lessons']:
        key = f'{cmp_["event"]}/{les["id"]}'
        if f'<!-- key: {key};' in text or f'(recurrence key {key})' in text:
            skipped.append(key)
            continue
        if les.get('dedup_of'):
            m = re.search(rf'^### {les["dedup_of"]} .*$', text, flags=re.M)
            if not m:
                raise Refused(f'lesson {key}: dedup_of {les["dedup_of"]} is not in {display(cat)}')
            nxt = re.search(r'^### ', text[m.end():], flags=re.M)   # stop at any next entry, CAT or S9 (audit B05)
            at = m.end() + nxt.start() if nxt else len(text)
            line = (f'- **Recurrence.** {cmp_["event"]} (run `{run_rel}`, items {", ".join(les["items"])}): '
                    f'{les["what_happened"]} (recurrence key {key})\n')
            if any(w in line for w in words):
                raise Refused(f'lesson {key} holds a string of notes/release_forbidden.txt; scrub it first')
            text = text[:at].rstrip('\n') + '\n' + line + ('\n' if nxt else '') + text[at:]
            added.append(f'{key} (recurrence of {les["dedup_of"]})')
            continue
        same = re.search(rf'^<!-- key: [^;]+; trigger: {re.escape(_norm(les["trigger"]))};', text, flags=re.M)
        if same:
            prev = text[:same.start()].rstrip().splitlines()[-1]
            raise Refused(f'lesson {key} has the trigger of {prev[4:12]}: set dedup_of, or make the trigger '
                          'specific to what is new')
        entry = lesson_entry(n + 1, les, cmp_, run_rel, label, csha)
        if any(w in entry for w in words):
            raise Refused(f'lesson {key} holds a string of notes/release_forbidden.txt; scrub it first')
        text = text.rstrip('\n') + '\n\n' + entry
        n += 1
        added.append(key)
    if added:
        cat.parent.mkdir(parents=True, exist_ok=True)
        cat.write_text(text)
    return added, skipped, cat

"""Build the report record: one part per pipeline stage, every value with its source.

Value form:  {"value": v, "source": "<run-relative file>#<key path>"}  (reader.S)
Table form:  {"id", "caption", "source": "<file>[#key path]", "columns": [{"key", "label"}], "rows": [{key: value}]}
             -- each cell's source is the table source, the row index and the column key.
Figure form: {"id", "file" (run-relative or assembled_report-relative), "sha256", "made_by", "data_sources"}

Nothing in this module fits, scans or recomputes an analysis quantity. The navigation part carries presentation values
computed from the run's FT2 (navigation.py); they sit under "presentation" and are labelled so in the report.
"""
import contextlib
import io
import re
from pathlib import Path

from . import navigation as NAV
from .reader import S, RunError
from .util import code_sha256, sha256, utc_now

SCHEMA = 'latent-report-record.v1'
PARTS = [  # (key, title): the fixed order of the report, the order of the pipeline
    ('request', 'Request and data check'),
    ('navigation', 'Navigation and good time'),
    ('selection', 'Event selection and the field'),
    ('windows', 'Windows and binning'),
    ('lightcurve', 'Light curve'),
    ('photons', 'Photons, onset and duration'),
    ('localization', 'Position'),
    ('decay', 'Flux decay'),
    ('spectra', 'Spectral models'),
    ('soft', 'Soft-spectrum screen'),
    ('issues', 'Issues and verification'),
]
# Parts that follow the fixed ones only when their inputs exist: the comparison with the literature is built from
# <run>/literature/ (literature.py) after the literature step of skills/latent-literature/SKILL.md.
OPTIONAL_PARTS = [('literature', 'Comparison with the literature')]

# Prose slots: name -> intent. The coding agent writes the text; the renderer owns everything else.
SLOTS = {
    'summary': {'findings': 'Five to eight numbered findings, one or two sentences each, that state what LATENT found '
                            'for this burst (detection, light curve, highest-energy photon, onset and duration, '
                            'position, decay, spectra, soft screen, issues). Every number must be in the summary data.'},
    'request': {'opening': 'Say what was asked (event, T0, position, data files, IRF and band) and that the data check '
                           'passed or what it flagged, and why the check comes first.'},
    'navigation': {'opening': 'Explain how the pointing and the Earth limb set the good time of this burst: the '
                              'boresight and zenith angles, the zenith limit with the ROI cut, SAA passages; and that '
                              'the curves are drawn from the run\'s FT2 for presentation only.',
                   'reading': 'Read the figure and the GTI table: when the source was observable, what ended or '
                              'interrupted the good time, and whether the presentation intervals reproduce the run\'s '
                              'GTIs.'},
    'selection': {'opening': 'Say which photons entered (class, ROI, band, zenith cut, span), how many survived, and '
                             'how the field was modelled from the catalogue.'},
    'windows': {'opening': 'Explain how the light-curve windows were made (parent windows, photon probabilities, the '
                           'merging rule and its minimum photon count) and how many windows resulted.'},
    'lightcurve': {'opening': 'Say how each window was fitted (unbinned likelihood, PowerLaw2, background treatment, '
                              'detection threshold) and what the detection rule is.',
                   'reading': 'Read the light curve: the detection, the peak window, the range of TS, flux and index, '
                              'and the background caveat on TS in short windows.'},
    'photons': {'opening': 'Say how photon probabilities, the onset and the durations were obtained and what they are '
                           'conditional on.',
                'reading': 'Read the photon products: the first photon, the highest-energy photons, T05, T95 and T90 '
                           'with their errors, and whether T95 is a lower limit.'},
    'localization': {'opening': 'Say how the position was found (tool, window, energy cut) and how the radii are '
                                'defined, and what cross-checks the run made.',
                     'reading': 'Read the position: best coordinates, radii, offset from the request position and '
                                'the outcome of the cross-checks.'},
    'decay': {'opening': 'Say how the decay was fitted (profile likelihood over windows, exposure weighting, the time '
                         'origin, models PL and BPL, the chi-square comparison, the T0 scan).',
              'reading': 'Read the decay: preferred model, alpha, alpha1, alpha2 and T_b with errors, Delta AIC, the '
                         'adequacy figures and the range of the T0 scan.'},
    'spectra': {'opening': 'Say which spectral models were compared in each window (PowerLaw2, a power law with an '
                           'exponential cutoff, a broken power law) and the preference rule.',
                'reading': 'Read the comparison: which model each window prefers, the largest TS_curv, and what a '
                           'preference does and does not mean.'},
    'soft': {'opening': 'Say what the soft-spectrum screen tests and its criteria, and that a flag is a retrieval '
                        'flag, not a second component.',
             'reading': 'Read the screen: flagged or not, the longest soft run, its mean index and the '
                        'trials-corrected p-value with the false-flag rate.'},
    'issues': {'opening': 'Say what issues the run recorded, how each was handled, whether any needs the PI, and what '
                          'verify reported at report time.'},
}


def _flat(d, prefix=''):
    """Key paths and leaf values of a nested dict (lists of scalars kept as one value)."""
    out = []
    for k, v in d.items():
        key = f'{prefix}/{k}' if prefix else str(k)
        if isinstance(v, dict):
            out += _flat(v, key)
        else:
            out.append((key, v))
    return out


def _cmd_args(cmd):
    """{'ra': '41.93', ...} from a Fermitools command list ['gtselect', 'ra=41.93', ...]."""
    return {a.split('=', 1)[0]: a.split('=', 1)[1] for a in cmd[1:] if '=' in a}


def _num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return s


def group_warnings(warnings):
    """Per-window warnings with the same text (numbers masked) become one row naming the windows. Text unchanged."""
    groups, order = {}, []
    for w in warnings:
        m = re.match(r'^([A-Z][A-Za-z0-9_]{1,8}): (.*)$', w)
        key = re.sub(r'[-+]?\d+(\.\d+)?(e[-+]?\d+)?', '#', m.group(2)) if m else w
        if key not in groups:
            groups[key] = {'example': m.group(2) if m else w, 'windows': []}
            order.append(key)
        if m:
            groups[key]['windows'].append(m.group(1))
    return [groups[k] for k in order]


class Builder:
    def __init__(self, run, out_dir, figures=True):
        self.run, self.out = run, Path(out_dir)
        self.figures_on = figures
        self.cited = set()

    # ---------------------------------------------------------------- helpers
    def v(self, rel, *keys, default=KeyError):
        self.cited.add(rel)
        return self.run.val(rel, *keys, default=default)

    def g(self, rel, *keys, default=KeyError):
        self.cited.add(rel)
        return self.run.get(rel, *keys, default=default)

    def ecsv(self, rel):
        self.cited.add(rel)
        return self.run.ecsv(rel)

    def figure_run(self, fid, rel, caption_key):
        self.cited.add(rel)
        pdf = rel if rel.endswith('.pdf') else rel
        return {'id': fid, 'file': pdf, 'sha256': self.run.sha(pdf), 'made_by': 'run (engine)',
                'data_sources': [caption_key]}

    def figure_derived(self, fid, stem, data_sources):
        pdf = Path(stem + '.pdf')
        return {'id': fid, 'file': str(pdf.relative_to(self.out)), 'sha256': sha256(pdf),
                'made_by': 'latent_report (presentation)', 'data_sources': data_sources}

    @staticmethod
    def part(key, title, values=None, tables=None, figures=None, presentation=None):
        return {'key': key, 'title': title, 'values': values or {}, 'tables': tables or [],
                'figures': figures or [], 'presentation': presentation or {},
                'prose': {k: {'intent': v, 'text': ''} for k, v in SLOTS.get(key, {}).items()}}

    # ---------------------------------------------------------------- P0 request and data check
    def p_request(self):
        r = self.run
        cd = 'check_data.json'
        req, rpath, rsha_now, rsha_rec = r.request()
        vals = {
            'event': self.v('summary.json', 'event'),
            'run_status': self.v('summary.json', 'run_status'),
            'status': self.v('summary.json', 'status'),
            'made_utc': self.v('summary.json', 'made_utc'),
            't0_met': self.v(cd, 'event', 't0_met'),
            'trigger_met': self.v(cd, 'event', 'trigger_met', default=None),
            'trigger_source': self.v(cd, 'event', 'trigger_source', default=None),
            'ra_deg': self.v(cd, 'event', 'ra_deg'),
            'dec_deg': self.v(cd, 'event', 'dec_deg'),
            'check_status': self.v(cd, 'status'),
            'check_utc': self.v(cd, 'utc'),
            'software': self.v(cd, 'software'),
            'request_path': S(str(rpath) if rpath else None, f'{cd}#request'),
            'request_sha256_recorded': self.v('summary.json', 'request_sha256'),
            'request_sha256_now': S(rsha_now, f'{rpath}#sha256 computed at report time' if rpath else 'n/a (missing)'),
            'effective_sha256': self.v('summary.json', 'effective_sha256'),
            'irf': self.v('prepare/prepare_summary.json', 'irf'),
            'irf_key': self.v('prepare/prepare_summary.json', 'irf_key'),
            'evclass': self.v('prepare/prepare_summary.json', 'evclass'),
        }
        fits0 = r.windows_fitted()[0]
        ident = self.g(f'fits/{fits0}.json', 'identity')
        vals['code_sha256'] = S(ident.get('code_sha256'), f'fits/{fits0}.json#identity/code_sha256')
        vals['engine_sha256'] = S(ident.get('engine_sha256'), f'fits/{fits0}.json#identity/engine_sha256')
        vals['fermitools'] = S(ident.get('fermitools'), f'fits/{fits0}.json#identity/fermitools')
        codes = {self.g(f'fits/{w}.json', 'identity', 'code_sha256', default=None) for w in r.windows_fitted()}
        vals['n_fit_records'] = S(len(r.windows_fitted()), 'fits/*.json (count of per-window fit records)')
        vals['code_sha256_all_fits_equal'] = S(len(codes) == 1, 'fits/*.json#identity/code_sha256 (all records)')
        engine_now = code_sha256(Path(__file__).resolve().parents[1] / 'agenticlat')
        vals['engine_code_sha256_now'] = S(engine_now, 'src/agenticlat/*.py (hashed at report time)')
        commit, cpath = r.commit_record()
        vals['commit_record'] = S(commit, str(cpath) if cpath else 'no COMMIT.txt beside the run')
        tables = [
            {'id': 'request', 'caption': 'The request as written', 'source': str(rpath),
             'columns': [{'key': 'key', 'label': 'Field'}, {'key': 'value', 'label': 'Value'}],
             'rows': [{'key': k, 'value': v} for k, v in _flat(req or {})]},
            {'id': 'findings', 'caption': 'Findings of the data check', 'source': f'{cd}#findings',
             'columns': [{'key': 'level', 'label': 'Level'}, {'key': 'check', 'label': 'Check'},
                         {'key': 'detail', 'label': 'Detail'}],
             'rows': self.g(cd, 'findings')},
            {'id': 'files', 'caption': 'Input files', 'source': f'{cd}#files',
             'columns': [{'key': 'role', 'label': 'Role'}, {'key': 'path', 'label': 'File'},
                         {'key': 'bytes', 'label': 'Bytes'}, {'key': 'sha256', 'label': 'SHA-256'}],
             'rows': self.g(cd, 'files')},
            {'id': 'stages', 'caption': 'Exit code of each stage', 'source': 'summary.json#stages',
             'columns': [{'key': 'stage', 'label': 'Stage'}, {'key': 'exit', 'label': 'Exit code'}],
             'rows': [{'stage': k, 'exit': v} for k, v in self.g('summary.json', 'stages').items()]},
        ]
        return self.part('request', 'Request and data check', vals, tables)

    # ---------------------------------------------------------------- P1 navigation and good time
    def p_navigation(self):
        r, ps = self.run, 'prepare/prepare_summary.json'
        cmds = self.g(ps, 'commands')
        sel = _cmd_args(next(c for c in cmds if c[0] == 'gtselect'))
        mkt = _cmd_args(next(c for c in cmds if c[0] == 'gtmktime'))
        t0 = self.g(ps, 't0_met')
        span = [float(sel['tmin']) - t0, float(sel['tmax']) - t0]
        ra, dec = self.g(ps, 'position_deg')
        vals = {
            'gtis_run': self.v(ps, 'gtis_relative_s'),
            'gtmktime_filter': S(mkt.get('filter'), f'{ps}#commands/gtmktime/filter'),
            'gtmktime_roicut': S(mkt.get('roicut'), f'{ps}#commands/gtmktime/roicut'),
            'roi_deg': S(float(sel['rad']), f'{ps}#commands/gtselect/rad'),
            'zmax_deg': S(float(sel['zmax']), f'{ps}#commands/gtselect/zmax'),
            't0_met': self.v(ps, 't0_met'),
            'span_s': S(span, f'{ps}#commands/gtselect/tmin,tmax minus t0_met'),
            'ft2_path': self.v(ps, 'ft2_path'),
            'window_good_time': S([{'name': w['name'], 'tstart_s': w['tstart_s'], 'tstop_s': w['tstop_s'],
                                    'good_time_s': w['good_time_s']} for w in self.g(ps, 'windows')],
                                  f'{ps}#windows'),
        }
        ft2, ft2_sha_rec = r.ft2_path()
        pres, figs = {}, []
        if ft2 is not None and Path(ft2).is_file():
            nav = NAV.compute(ft2, t0, span, ra, dec, float(sel['rad']), float(sel['zmax']),
                              roicut=str(mkt.get('roicut', 'yes')).lower() in ('yes', 'true'))
            agree = NAV.gti_agreement(vals['gtis_run']['value'], nav['good_intervals_s'])
            src = f'FT2 {ft2} (sha256 {nav["ft2_sha256"][:16]}...; computed at report time, presentation only)'
            pres = {k: S(v, src) for k, v in nav.items() if k != 'arrays'}
            pres['ft2_sha256_recorded'] = S(ft2_sha_rec, 'check_data.json#files/ft2/sha256')
            pres['ft2_sha256_matches'] = S(nav['ft2_sha256'] == ft2_sha_rec, src)
            pres['gti_max_edge_difference_s'] = S(agree, src + '; compared with prepare_summary.json gtis_relative_s')
            if self.figures_on:
                fd = self.out / 'figures'
                fd.mkdir(parents=True, exist_ok=True)
                from . import figures as F
                F.navigation(nav, vals['gtis_run']['value'], self.g('summary.json', 'event'),
                             str(fd / 'fig_navigation'))
                F.ground_track(nav, self.g('summary.json', 'event'), str(fd / 'fig_groundtrack'))
                figs = [self.figure_derived('navigation', str(fd / 'fig_navigation'), [src, f'{ps}#gtis_relative_s']),
                        self.figure_derived('groundtrack', str(fd / 'fig_groundtrack'), [src])]
        else:
            pres = {'unavailable': S(f'the FT2 file {ft2} is not on disk', 'check_data.json#files/ft2/path')}
        tables = [{'id': 'gtis', 'caption': 'Good-time intervals', 'source': f'{ps}#gtis_relative_s',
                   'columns': [{'key': 'i', 'label': '#'}, {'key': 'start', 'label': 'Start [s]'},
                               {'key': 'stop', 'label': 'Stop [s]'}],
                   'rows': [{'i': i + 1, 'start': a, 'stop': b} for i, (a, b) in enumerate(vals['gtis_run']['value'])]}]
        return self.part('navigation', 'Navigation and good time', vals, tables, figs, pres)

    # ---------------------------------------------------------------- P2 selection and the field
    def _spatial_types(self):
        """Number of catalogue sources of each spatial model in the run's catalogue XML; None when it is not in this copy."""
        rel = 'prepare/catalog_roi.xml'
        if not self.run.exists(rel):
            return None
        import xml.etree.ElementTree as ET
        from collections import Counter
        self.cited.add(rel)
        return dict(Counter(s.find('spatialModel').get('type') for s in ET.parse(self.run.path(rel)).getroot().iter('source')))

    def p_selection(self):
        ps = 'prepare/prepare_summary.json'
        cmds = self.g(ps, 'commands')
        sel = next(c for c in cmds if c[0] == 'gtselect')
        args = _cmd_args(sel)
        vals = {
            'n_events_selected': self.v(ps, 'selected', 'n_events'),
            'selected_sha256': self.v(ps, 'selected', 'sha256'),
            'catalog_n_sources': self.v(ps, 'catalog', 'n_point_sources'),   # the engine's key counts every modelled source
            'catalog_n_extended_skipped': self.v(ps, 'catalog', 'n_extended_skipped'),
            'catalog_extended_in_field': self.v(ps, 'catalog', 'extended_templates_not_modelled_in_field'),
            'catalog_roi_sha256': self.v(ps, 'catalog', 'sha256'),
            'catalog_n_point_sources': S((self._spatial_types() or {}).get('SkyDirFunction'),
                                         'prepare/catalog_roi.xml (spatialModel of type SkyDirFunction)'),
            'catalog_spatial_types': S(self._spatial_types(), 'prepare/catalog_roi.xml (type of each spatialModel)'),
            'gtselect': S({k: _num(v) for k, v in args.items() if k not in ('infile', 'outfile')},
                          f'{ps}#commands/gtselect'),
            'ft1_finding': S(next((f['detail'] for f in self.g('check_data.json', 'findings')
                                   if f['check'] == 'ft1 events'), None), 'check_data.json#findings/ft1 events'),
        }
        names, rows, meta = self.ecsv('prepare/catalog_sources.ecsv')
        rows = sorted(rows, key=lambda x: x['separation_deg'])
        vals['n_field_sources'] = S(len(rows), 'prepare/catalog_sources.ecsv (rows)')
        tables = [
            {'id': 'gtselect', 'caption': 'gtselect parameters', 'source': f'{ps}#commands/gtselect',
             'columns': [{'key': 'k', 'label': 'Parameter'}, {'key': 'v', 'label': 'Value'}],
             'rows': [{'k': k, 'v': v} for k, v in args.items() if k not in ('infile', 'outfile')]},
            {'id': 'field', 'caption': 'Catalogue sources in the sky model, by separation from the burst',
             'source': 'prepare/catalog_sources.ecsv (sorted by separation_deg)',
             'columns': [{'key': 'name', 'label': 'Source'}, {'key': 'ra_deg', 'label': 'RA [deg]'},
                         {'key': 'dec_deg', 'label': 'Dec [deg]'}, {'key': 'separation_deg', 'label': 'Sep. [deg]'},
                         {'key': 'spectrum', 'label': 'Spectrum'}],
             'rows': rows},
        ]
        return self.part('selection', 'Event selection and the field', vals, tables)

    # ---------------------------------------------------------------- P3 windows and binning
    def p_windows(self):
        b, pa = 'prepare/binning.json', 'prepare/parents.json'
        if not self.run.path(b).is_file() and self.run.path('prepare/windows.ecsv').is_file():
            # requested windows (e.g. the catalog windows): no binning, no parents (campaign lesson S9-4, 7 Dec 2026)
            w = 'prepare/windows.ecsv'
            names, rows, meta = self.ecsv(w)
            vals = {'mode': S('requested windows (no automatic binning)', f'{w} (no {b})'),
                    'n_windows': S(len(rows), f'{w} (count)')}
            tables = [{'id': 'windows', 'caption': 'Requested windows', 'source': w,
                       'columns': [{'key': 'name', 'label': 'Window'}, {'key': 'tstart_s', 'label': 'Start [s]'},
                                   {'key': 'tstop_s', 'label': 'Stop [s]'}, {'key': 'n_events', 'label': 'Events'},
                                   {'key': 'good_time_s', 'label': 'Good time [s]'},
                                   {'key': 'status', 'label': 'Status'}],
                       'rows': rows}]
            return self.part('windows', 'Windows', vals, tables)
        vals = {k: self.v(b, k, default=None) for k in ('n_min_used', 'n_photons_P_gt_pmin', 'status',
                                                        'failed_parents', 'bayesian_blocks')}
        vals['params'] = self.v(b, 'params')
        vals['parents_per_decade'] = self.v(pa, 'parents_per_decade', default=None)
        vals['n_windows'] = S(len(self.g(b, 'windows')), f'{b}#windows (count)')
        ts = {p['name']: p['TS'] for p in self.g(b, 'probabilities_from_parents')}
        parents = [dict(w, TS=ts.get(w['name'])) for w in self.g(pa, 'windows')]
        tables = [
            {'id': 'parents', 'caption': 'Parent windows (photon probabilities come from their fits)',
             'source': f'{pa}#windows; TS from {b}#probabilities_from_parents',
             'columns': [{'key': 'name', 'label': 'Parent'}, {'key': 'tstart_s', 'label': 'Start [s]'},
                         {'key': 'tstop_s', 'label': 'Stop [s]'}, {'key': 'n_events', 'label': 'Events'},
                         {'key': 'good_time_s', 'label': 'Good time [s]'}, {'key': 'status', 'label': 'Status'},
                         {'key': 'TS', 'label': 'TS'}],
             'rows': parents},
            {'id': 'windows', 'caption': 'Light-curve windows', 'source': f'{b}#windows',
             'columns': [{'key': 'name', 'label': 'Window'}, {'key': 'tstart_s', 'label': 'Start [s]'},
                         {'key': 'tstop_s', 'label': 'Stop [s]'}, {'key': 'n_events', 'label': 'Events'},
                         {'key': 'n_P_gt_pmin_INT', 'label': r'$P>p_\mathrm{min}$'},
                         {'key': 'good_time_s', 'label': 'Good time [s]'}],
             'rows': self.g(b, 'windows')},
        ]
        return self.part('windows', 'Windows and binning', vals, tables)

    # ---------------------------------------------------------------- P4 light curve
    def p_lightcurve(self):
        lc = 'report/lightcurve.ecsv'
        names, rows, meta = self.ecsv(lc)
        # the fit record that carries the run-wide fit settings: INT, else (requested windows, campaign lesson S9-4)
        # the first light-curve window
        fw = 'fits/INT.json' if self.run.path('fits/INT.json').is_file() or not rows else f"fits/{rows[0]['name']}.json"
        h = 'summary.json'
        vals = {
            'meta': S(meta, f'{lc}#meta'),
            'n_windows': self.v(h, 'headline', 'n_windows'), 'n_expected': self.v(h, 'headline', 'n_expected'),
            'n_detected': self.v(h, 'headline', 'n_detected'), 'failed': self.v(h, 'headline', 'failed'),
            'no_exposure': self.v(h, 'headline', 'no_exposure'),
            'TS_max': self.v(h, 'headline', 'TS_max'),
            'first_window_detected': self.v(h, 'headline', 'first_window_detected', default=None),
            'n_detected_bkg_constrained': self.v(h, 'headline', 'n_detected_bkg_constrained', default=None),
            'detection_depends_on_background': self.v(h, 'headline', 'detection_depends_on_background', default=None),
            'index_fixed': self.v(h, 'headline', 'index_fixed', default=None),
            'index_at_bound': self.v(h, 'headline', 'index_at_bound', default=None),
            'ts_note': self.v(h, 'headline', 'ts_note', default=None),
            'lat_detection': self.v(h, 'headline', 'lat_detection'),
            'time_integrated': self.v(h, 'headline', 'time_integrated'),
            'TS_background': self.v(fw, 'TS_background', default=None),
            'exposure_method': self.v(fw, 'point_source_exposure', default=None),
            'n_rows': S(len(rows), f'{lc} (rows)'),
        }
        warn = group_warnings(self.g(h, 'warnings'))
        tables = [
            {'id': 'lc', 'caption': 'Light curve', 'source': lc, 'columns': [{'key': n, 'label': n} for n in names],
             'rows': rows},
            {'id': 'warnings', 'caption': 'Warnings of the run, grouped', 'source': f'{h}#warnings',
             'columns': [{'key': 'example', 'label': 'Warning'}, {'key': 'windows', 'label': 'Windows'}],
             'rows': warn},
        ]
        figs = [self.figure_run('figA', 'report/figA_lightcurve.pdf', lc)]
        return self.part('lightcurve', 'Light curve', vals, tables, figs)

    # ---------------------------------------------------------------- P5 photons, onset and duration
    def p_photons(self):
        p, t = 'report/photons_summary.json', 'report/timing.json'
        vals = {k: self.v(p, k) for k in ('n_photons', 'n_P_gt', 'p_min', 'sum_P', 'max_energy', 'first_above_100MeV',
                                          'first_above_1GeV')}
        for k in ('T0_MET', 'T0_source', 'p_onset', 'estimator', 'aeff_coverage_of_weight', 'onset', 'counts',
                  'aeff_corrected'):
            vals['timing_' + k] = self.v(t, k, default=None)
        vals['duration_estimate'] = self.v('summary.json', 'headline', 'timing', 'duration_estimate', default=None)
        names, rows, meta = self.ecsv('report/photons.ecsv')
        vals['photons_meta'] = S(meta, 'report/photons.ecsv#meta')
        vals['n_photon_rows'] = S(len(rows), 'report/photons.ecsv (rows)')
        tables = [
            {'id': 'top10', 'caption': 'The photons above the probability threshold, in decreasing energy, up to ten', 'source': f'{p}#top10',
             'columns': [{'key': 't', 'label': 't [s]'}, {'key': 'energy_MeV', 'label': 'Energy [MeV]'},
                         {'key': 'P_GRB', 'label': r'$P_\mathrm{GRB}$'}],
             'rows': self.g(p, 'top10')},
            {'id': 'photons', 'caption': 'Every photon of the analysis with its probability',
             'source': 'report/photons.ecsv', 'columns': [{'key': n, 'label': n} for n in names], 'rows': rows},
        ]
        figs = [self.figure_run('figB', 'report/figB_photons.pdf', 'report/photons.ecsv')]
        return self.part('photons', 'Photons, onset and duration', vals, tables, figs)

    # ---------------------------------------------------------------- P6 position
    def p_localization(self):
        lo = 'report/localization.json'
        d = self.g(lo)
        keys = ('window', 'window_s', 'emin_MeV', 'n_events', 'best_ra_deg', 'best_dec_deg', 'peak_TS',
                'TS_at_request_position', 'delta_TS_request', 'request_position_deg', 'offset_from_request_deg',
                'offset_over_r90', 'stat_radii_deg', 'radii_definition', 'method', 'radius_source', 'radius_reliable',
                'radius_reason', 'systematic', 'n_evaluations', 'n_TS_evaluations_pyLikelihood', 'null_fit_optimizer',
                'parabolic_check', 'priors_not_applied', 'warnings', 'profile_grid')
        vals = {k: self.v(lo, k, default=None) for k in keys}
        for k in ('wall_s', 'r68_tool_deg', 'n_trials', 'neglogL', 'separation_from_start_deg', 'exposure',
                  'output_sha256'):
            vals['gtfindsrc_' + k] = self.v(lo, 'gtfindsrc', k, default=None)
        tm = d.get('gttsmap') or {}
        vals['gttsmap_plan'] = self.v(lo, 'gttsmap', 'plan', default=None)
        vals['gttsmap_valid'] = self.v(lo, 'gttsmap', 'valid', default=None)
        vals['gttsmap_used_for_radius'] = self.v(lo, 'gttsmap', 'used_for_radius', default=None)
        maps = []
        tsmap_file = None
        for i, m in enumerate(tm.get('maps') or []):
            rec = {k: m.get(k) for k in ('tool', 'npix', 'binsz_deg', 'half_width_deg', 'TS_max', 'peak_ra_deg',
                                         'peak_dec_deg', 'radii_deg', 'radii_equal_area_deg', 'open', 'n_zero_pixels',
                                         'sha256', 'capped', 'valid', 'exit_code', 'wall_s')}
            rel = self.run.rel(m.get('file')) if m.get('file') else None
            rec['file'] = rel
            if rel and self.run.exists(rel):
                self.cited.add(rel)
                rec['sha256_now'] = self.run.sha(rel)
                if tsmap_file is None and m.get('valid'):
                    tsmap_file = self.run.path(rel)
            maps.append(rec)
        vals['gttsmap_maps'] = S(maps, f'{lo}#gttsmap/maps')
        figs = []
        if self.figures_on:
            from . import figures as F
            fd = self.out / 'figures'
            fd.mkdir(parents=True, exist_ok=True)
            F.sky(d, self.g('summary.json', 'event'), str(fd / 'fig_sky'), tsmap_file=tsmap_file)
            srcs = [lo] + ([str(Path(tsmap_file).relative_to(self.run.root))] if tsmap_file else [])
            figs.append(self.figure_derived('sky', str(fd / 'fig_sky'), srcs))
        return self.part('localization', 'Position', vals, [], figs)

    # ---------------------------------------------------------------- P7 decay
    def p_decay(self):
        ev = 'report/evolution.json'
        d = self.g(ev)
        top = ('T0_decay_MET', 'T0_decay_source', 'T0_windows_MET', 'flux_kind', 'flux_kind_source', 'window_average',
               'fitted_windows', 'fit_statistic', 'n_points', 't_ref', 'PL', 'BPL', 'delta_AIC_PL_minus_BPL',
               'preferred', 'adequacy', 'converged', 'first_LAT_photon_P_gt_0p9_s', 'main_result', 'note')
        vals = {'chi2_' + k: self.v(ev, k, default=None) for k in top}
        pf = d.get('profile_fit') or {}
        for k in ('status', 'method', 'reason', 'fitted_windows', 'upper_limit_windows', 'windows_without_profile',
                  'windows_without_exposure', 'n_windows', 'n_detected', 'n_upper_limits', 't_ref', 'PL', 'BPL',
                  'delta_AIC_PL_minus_BPL', 'preferred', 'converged', 'outside_grid', 'deviance_note', 'note'):
            # 'note' says why a model was not fitted (e.g. 'BPL not fitted: 5 windows ...'; campaign lesson S9-10)
            vals['profile_' + k] = self.v(ev, 'profile_fit', k, default=None)
        w = pf.get('weighting') or {}
        vals['profile_weighting'] = S({k: v for k, v in w.items() if k != 'indices'}, f'{ev}#profile_fit/weighting')
        vals['decay_headline'] = self.v('summary.json', 'headline', 'decay')
        tables = [
            {'id': 't0scan_profile', 'caption': 'T0 scan of the profile-likelihood fit', 'source':
             f'{ev}#profile_fit/t0_scan', 'columns': [{'key': k, 'label': k} for k in
                                                      ('t0_shift_s', 'alpha_PL', 'alpha1', 'alpha2', 't_break',
                                                       'preferred', 'converged_PL', 'converged_BPL',
                                                       'n_outside_grid')],
             'rows': pf.get('t0_scan') or []},
            {'id': 't0scan_chi2', 'caption': 'T0 scan of the chi-square fit', 'source': f'{ev}#t0_scan',
             'columns': [{'key': k, 'label': k} for k in ('t0_shift_s', 'alpha_PL', 'chi2_PL', 'alpha1', 'alpha2',
                                                          't_break', 'chi2_BPL')],
             'rows': d.get('t0_scan') or []},
            {'id': 'lower_tails', 'caption': 'Per-window profile: weighting index and lower tail',
             'source': f'{ev}#profile_fit/weighting_index, lower_tails',
             'columns': [{'key': 'window', 'label': 'Window'}, {'key': 'index', 'label': 'Weighting index'},
                         {'key': 'tail', 'label': 'Lower tail'}],
             'rows': [{'window': k, 'index': v, 'tail': (pf.get('lower_tails') or {}).get(k)}
                      for k, v in (pf.get('weighting_index') or {}).items()]},
        ]
        # requested overlapping windows have no decay fit and no decay figure (evolution.json status 'not a light
        # curve'; campaign lesson S9-4)
        figs = [self.figure_run('figC', 'report/figC_decay.pdf', ev)] if self.run.path('report/figC_decay.pdf').is_file() else []
        if not figs:
            vals['decay_status'] = self.v(ev, 'status', default=None)
            vals['decay_reason'] = self.v(ev, 'reason', default=None)
        return self.part('decay', 'Flux decay', vals, tables, figs)

    # ---------------------------------------------------------------- P8 spectral models
    def p_spectra(self):
        sm = 'report/spectral_models.ecsv'
        if not self.run.path(sm).is_file() and not self.run.spectra_files():
            # the spectra step ran and refitted no window: it refits only windows with TS >= 25 and N_pred >= 15
            # (agenticlat.spectral.run), so a faint burst has no table (campaign lesson S9-7, 8 Dec 2026)
            pa = 'prepare/parents.json'
            parents = {w['name'] for w in self.g(pa, 'windows')} if self.run.path(pa).is_file() else set()
            considered = []
            for w in self.run.windows_fitted():
                if w in parents:
                    continue
                rel = f'fits/{w}.json'
                considered.append({'window': w, 'status': self.g(rel, 'status', default=None),
                                   'TS': self.g(rel, 'TS', default=None), 'Npred': self.g(rel, 'Npred', default=None),
                                   'source': rel})
            vals = {'headline': self.v('summary.json', 'headline', 'spectral_models', default=None),
                    'table_status': S('not written', f'{sm} (absent)'),
                    'stage_exit': self.v('summary.json', 'stages', 'spectra', default=None),
                    'selection': S({'TS_min': 25.0, 'Npred_min': 15},
                                   'agenticlat/spectral.py#run (defaults ts_min, n_min) of the engine named in '
                                   'provenance'),
                    'n_rows': S(0, f'{sm} (absent)')}
            tables = [{'id': 'spectra_considered', 'caption': 'Windows the spectral-model step considered',
                       'source': 'fits/<window>.json', 'columns': [{'key': k, 'label': k} for k in
                                                                    ('window', 'status', 'TS', 'Npred')],
                       'rows': considered}]
            return self.part('spectra', 'Spectral models', vals, tables)
        cols = ['window', 'preferred', 'TS_curv_PLEC', 'TS_curv_PLEC_nominal_sigma', 'TS_curv_BPL', 'cutoff_MeV',
                'cutoff_err_MeV', 'cutoff_at_bound']
        names, rows, meta = self.ecsv(sm) if self.run.path(sm).is_file() else (cols, [], {})
        # The engine's table leaves out the integrated window (and parents) when the light curve has more than one
        # window (agenticlat/report.py), although the spectra step fitted it; those fits are read here from their own
        # files, with the same columns, so every fitted window is shown and its file is bound (campaign lesson S9-9,
        # 8 Dec 2026)
        shown = {r_['window'] for r_ in rows}
        from_files = []
        for f in self.run.spectra_files():
            d = self.g(f'fits/{f}')
            if d.get('window') in shown:
                continue
            m = d.get('models') or {}
            c = (m.get('PLEC') or {}).get('parameters', {}).get('Cutoff') or {}
            nan = float('nan')
            rows.append(dict(window=d.get('window'), preferred=d.get('preferred') or 'none',
                             TS_curv_PLEC=(m.get('PLEC') or {}).get('TS_curv', nan),
                             TS_curv_PLEC_nominal_sigma=(m.get('PLEC') or {}).get('TS_curv_nominal_sigma', nan),
                             TS_curv_BPL=(m.get('BPL') or {}).get('TS_curv', nan),
                             cutoff_MeV=c.get('value', nan), cutoff_err_MeV=c.get('error', nan),
                             cutoff_at_bound=bool(c.get('at_bound', False))))
            from_files.append(d.get('window'))
        seen, dup = set(), []
        for r_ in rows:
            if r_['window'] in seen:
                dup.append(r_['window'])
            seen.add(r_['window'])
        smh = sm if self.run.path(sm).is_file() else f'{sm} (not written)'   # the table may be absent (stamp C121)
        smr = f'{sm} (rows) and ' if self.run.path(sm).is_file() else ''
        vals = {'headline': self.v('summary.json', 'headline', 'spectral_models', default=None),
                'n_rows': S(len(rows), f'{smr}fits/<window>_spectra.json'),
                'repeated_windows': S(dup, f'{smh} (windows listed more than once)'),
                'windows_from_fit_files': S(from_files, 'fits/<window>_spectra.json (fitted windows the run table omits)'),
                'table_written': S(self.run.path(sm).is_file(), smh),
                'shown': S(dict(n_windows=len(rows),
                                preferred_counts={k: sum(r_['preferred'] == k for r_ in rows) for k in ('PL', 'PLEC', 'BPL')},
                                windows_preferring_curvature=[r_['window'] for r_ in rows
                                                              if r_['preferred'] not in ('PL', 'none')],
                                windows_without_valid_baseline=[r_['window'] for r_ in rows if r_['preferred'] == 'none']),
                           f'{smr}fits/<window>_spectra.json (counts over the rows shown)')}
        models = []
        for f in self.run.spectra_files():
            rel = f'fits/{f}'
            d = self.g(rel)
            row = {'window': d.get('window'), 'preferred': d.get('preferred'), 'source': rel}
            for mname, m in (d.get('models') or {}).items():
                for pname, p in (m.get('parameters') or {}).items():
                    row[f'{mname}.{pname}'] = p.get('value')
                    row[f'{mname}.{pname}.err'] = p.get('error')
                    row[f'{mname}.{pname}.at_bound'] = p.get('at_bound')
                for k in ('logL', 'TS_curv', 'delta_AIC_vs_PL', 'valid', 'status', 'photon_flux', 'energy_flux_erg'):
                    row[f'{mname}.{k}'] = m.get(k)
            models.append(row)
        if models:
            vals['rule'] = self.v(f'fits/{self.run.spectra_files()[0]}', 'rule', default=None)
            vals['preference_note'] = self.v(f'fits/{self.run.spectra_files()[0]}', 'preference_note', default=None)
        tables = [
            {'id': 'spectral_models', 'caption': 'Spectral model comparison', 'source': ((f'{sm} and fits/<window>_spectra.json' if from_files else sm) if self.run.path(sm).is_file() else 'fits/<window>_spectra.json'),   # audit A013
             'columns': [{'key': n, 'label': n} for n in names], 'rows': rows},
            {'id': 'model_parameters', 'caption': 'Parameters of every spectral model in every window',
             'source': 'fits/<window>_spectra.json#models', 'columns': [], 'rows': models},
        ]
        return self.part('spectra', 'Spectral models', vals, tables)

    # ---------------------------------------------------------------- P9 soft screen
    def p_soft(self):
        so = 'report/soft_component.json'
        d = self.g(so)
        vals = {k: self.v(so, k, default=None) for k in d if k != 'made_utc'}
        figs = []
        if self.figures_on and d.get('status') == 'tested':
            from . import figures as F
            names, rows, meta = self.ecsv('report/lightcurve.ecsv')
            meas = [r_ for r_ in rows if r_.get('index_free') and not r_.get('index_at_bound')
                    and r_.get('status') == 'ok' and not r_.get('upper_limit')]
            fd = self.out / 'figures'
            fd.mkdir(parents=True, exist_ok=True)
            F.soft_screen(meas, d, self.g('summary.json', 'event'),
                          f"$T_0$ = MET {self.g('summary.json', 'T0_MET'):.3f}", str(fd / 'fig_soft'))
            figs.append(self.figure_derived('soft', str(fd / 'fig_soft'), [so, 'report/lightcurve.ecsv']))
        return self.part('soft', 'Soft-spectrum screen', vals, [], figs)

    # ---------------------------------------------------------------- P10 issues and verification
    def p_issues(self):
        vals = {'issues': self.v('summary.json', 'issues'), 'issues_counts': self.v('summary.json', 'issues_counts'),
                'warnings_n': S(len(self.g('summary.json', 'warnings')), 'summary.json#warnings (count)')}
        self.cited.add('report/issues.md')
        vals['issues_md'] = S(self.run.path('report/issues.md').read_text(), 'report/issues.md')
        vals['verify'] = S(verify_now(self.run.root), 'agenticlat verify at report time (engine function)')
        return self.part('issues', 'Issues and verification', vals)

    # ---------------------------------------------------------------- P11 comparison with the literature (optional)
    def p_literature(self):
        from . import literature as LT
        data = LT.part(self.run.root)
        if data is None:
            return None
        values, tables, slots, files, pulls = data
        self.cited.update(files)
        figs = []
        if self.figures_on and pulls:
            fd = self.out / 'figures'
            fd.mkdir(parents=True, exist_ok=True)
            LT.draw(pulls, self.g('summary.json', 'event'), str(fd / 'fig_literature'))
            figs.append(self.figure_derived('literature', str(fd / 'fig_literature'), [LT.CF]))
        p = self.part('literature', 'Comparison with the literature', values, tables, figs,
                      presentation={'pulls': S(pulls, f'{LT.CF}#items (differences in units of the tolerance, '
                                                      'computed at report time for the figure)')})
        p['prose'] = {k: {'intent': v, 'text': ''} for k, v in slots.items()}
        return p

    # ---------------------------------------------------------------- summary data
    def summary_values(self):
        h = 'summary.json'
        out = {k: self.v(h, 'headline', k, default=None) for k in
               ('n_windows', 'n_detected', 'TS_max', 'max_photon_MeV', 'lat_detection', 'first_window_detected',
                'time_integrated', 'max_energy_photon', 'first_photon_above_100MeV', 'first_photon_above_1GeV',
                'spectral_models', 'soft_component', 'timing', 'localization', 'decay', 'binning')}
        out['event'] = self.v(h, 'event')
        out['run_status'] = self.v(h, 'run_status')
        out['issues_counts'] = self.v(h, 'issues_counts')
        return out

    def build(self):
        builders = [self.p_request, self.p_navigation, self.p_selection, self.p_windows, self.p_lightcurve,
                    self.p_photons, self.p_localization, self.p_decay, self.p_spectra, self.p_soft, self.p_issues]
        parts = []
        for i, (fn, (key, title)) in enumerate(zip(builders, PARTS)):
            p = fn()
            p['id'] = f'P{i}'
            parts.append(p)
        lit = self.p_literature()
        if lit is not None:
            lit['id'] = f'P{len(parts)}'
            parts.append(lit)
        rec = {'schema': SCHEMA, 'event': self.g('summary.json', 'event'), 'run': self.run.name,
               'run_folder': str(self.run.root), 'made_utc': utc_now().isoformat().replace('+00:00', 'Z'),
               'report_code_sha256': code_sha256(),
               'summary': {'values': self.summary_values(),
                           'prose': {k: {'intent': v, 'text': ''} for k, v in SLOTS['summary'].items()}},
               'parts': parts}
        rec['cited_run_files'] = sorted(self.cited)
        return rec


def verify_now(run_root):
    """The engine's own verify, run on the folder at report time: its printed lines and exit code."""
    from agenticlat import verify
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = verify.run(str(run_root))
    return {'exit_code': code, 'output': buf.getvalue().strip().splitlines()}


def validate(rec):
    """Problems with a record: a value without a source, a placeholder source, a missing part. [] = valid."""
    bad = []
    placeholders = {'', '?', '-', '--', 'n/a', 'na', 'tbd', 'unknown', 'none'}
    if rec.get('schema') != SCHEMA:
        bad.append(f'schema is {rec.get("schema")!r}, not {SCHEMA}')
    keys = [p.get('key') for p in rec.get('parts', [])]
    fixed = [k for k, _ in PARTS]
    if keys[:len(fixed)] != fixed or keys[len(fixed):] not in ([], [k for k, _ in OPTIONAL_PARTS]):
        bad.append(f'parts are {keys}, not the fixed order {fixed} (optionally followed by '
                   f'{[k for k, _ in OPTIONAL_PARTS]})')

    def check_values(where, vals):
        for name, sv in (vals or {}).items():
            if not (isinstance(sv, dict) and set(sv) == {'value', 'source'}):
                bad.append(f'{where}/{name}: not a sourced value {{value, source}}')
            elif not isinstance(sv['source'], str) or sv['source'].strip().casefold() in placeholders \
                    or len(sv['source'].strip()) < 3:
                bad.append(f'{where}/{name}: source {sv["source"]!r} is a placeholder')
    check_values('summary', rec.get('summary', {}).get('values'))
    for p in rec.get('parts', []):
        check_values(p.get('key'), p.get('values'))
        check_values(p.get('key') + '/presentation', p.get('presentation'))
        for t in p.get('tables', []):
            if not t.get('source') or str(t['source']).strip().casefold() in placeholders:
                bad.append(f"{p.get('key')}/table {t.get('id')}: no source")
        for f in p.get('figures', []):
            if not (f.get('file') and f.get('sha256') and f.get('made_by')):
                bad.append(f"{p.get('key')}/figure {f.get('id')}: file, sha256 and made_by are required")
        for slot, s in (p.get('prose') or {}).items():
            if len(s.get('intent', '')) < 10:
                bad.append(f"{p.get('key')}/prose {slot}: no intent")
    return bad


def build(run, out_dir, figures=True):
    rec = Builder(run, out_dir, figures=figures).build()
    bad = validate(rec)
    if bad:
        raise RunError('the record does not validate:\n  ' + '\n  '.join(bad))
    return rec

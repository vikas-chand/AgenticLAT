"""latent_report.literature: the freeze, the schemas, the checks of sources.json and comparison.json, the diagnostic
reruns, the report part and the lessons catalogue. No network and no Fermitools: the fixture runs of
tests/fixtures/latent_report/ stand in for finished runs, and the literature files are written here.
"""
import copy
import hashlib
import importlib.util
import json
import os
import stat
import unittest
from pathlib import Path

from latent_report import literature as LT
from latent_report import prose as PR
from latent_report import record as RC
from latent_report import render as RD
from latent_report.reader import Run
from latent_report.util import sha256
from test_latent_report import Base, fixture_run, fill_prose

try:
    import jsonschema
except ImportError:
    jsonschema = None

ROOT = Path(__file__).resolve().parents[1]


def sh(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def consistent(run):
    """Make the copied fixture's summary record the sha256 of its own request, as a finished run does."""
    s = json.loads((run / 'summary.json').read_text())
    s['request_sha256'] = sha256(run / 'request.json')
    (run / 'summary.json').write_text(json.dumps(s))
    return run


def rnd(x):
    return x if isinstance(x, bool) else float(f'{x:.4g}')


def finish(it):
    side = LT.published_side(it)
    m, v, err = LT.p3_metric(it['ours'], side, it['P3']['tolerance'])
    assert err is None, err
    it['P3']['metric'] = {k: rnd(x) for k, x in m.items()}
    it['P3']['verdict'] = v
    return it


def card(value=None, quote=None, locator=None, ev=None):
    return {'value': value, 'quote': quote, 'locator': locator, 'evidence_file': ev,
            'status': 'VERIFIED' if value and quote and locator else 'PENDING'}


def make_literature(run, freeze=True):
    """Freeze a fixture run and write a valid sources.json and comparison.json for it: two sources, one AGREE on an
    energy, one NORMALISED AGREE on a decay index, one INCOMPARABLE index, one TENSION on an arrival time."""
    consistent(run)
    if freeze:
        LT.freeze(run, ['test disclosure'])
    h = json.loads((run / 'summary.json').read_text())['headline']
    ev = run / 'literature' / 'evidence'
    ev.mkdir(parents=True, exist_ok=True)
    e_ours = round(h['max_energy_photon']['energy_MeV'], 2)
    e_lit = float(f'{e_ours:.2g}')
    t_ours = round(h['max_energy_photon']['t'], 4)
    t_lit = round(t_ours + 20, 1)
    a1 = round(h['decay']['BPL']['alpha1'], 4)
    a1_lit = round(a1, 2)
    idx_lit = round(h['time_integrated']['index'], 3)
    (ev / 'row.json').write_text(json.dumps({'ext_emission_max_ene': str(e_lit), 'tl0': '0.14',
                                             'like_lat_grbindex': str(idx_lit), 'like_lat_grbindex_error': '0.04'},
                                            indent=1) + '\n')
    (ev / 'gcn_1.txt').write_text(f'GCN 1\nThe extended emission light curve can be fit by a broken power-law that has '
                                  f'a power-law index = -{a1_lit} +/- 0.04 at early times.\nThe highest energy photon '
                                  f'occurs at {t_lit} s after the trigger.\nThe photon index is -2.0 +/- 0.1 '
                                  'between 10 and 50 s.\n')
    E = 'literature/evidence/'
    src = {'schema': 'latent-literature-sources.v1', 'event': json.loads((run / 'summary.json').read_text())['event'],
           'grb_name': 'GRB 130427A', 'trigger': {'name': 'bn130427324', 'met': 388741629.42, 'forms': ['GRB 130427A']},
           'collector': 'test', 'collect': {'started_utc': 'x', 'finished_utc': 'y', 'minutes_spent': 0.5,
                                            'cap_minutes': 10, 'cap_hit': False},
           'channels': [{'channel': 'ads', 'status': 'RUN', 'probe': {'query': 'identifier:x', 'hits': 1},
                         'queries': [{'query': 'full:"GRB 130427A"', 'hits': 3, 'first_hit': 'x'}], 'note': ''},
                        {'channel': 'gcn', 'status': 'BLOCKED', 'probe': None, 'queries': [], 'note': 'offline test'}],
           'sources': [
               {'id': 'S01', 'label': 'LAT GRB catalog (FERMILGRB)', 'kind': 'catalog', 'bibcode': '2019ApJ...878...52A', 'gcn': None,
                'title': 'catalog row', 'match': 'row name and trigger_met', 'measures': ['max energy'],
                'use': 'compare', 'evidence': [{'file': E + 'row.json', 'sha256': sh(ev / 'row.json'), 'what': 'row'}]},
               {'id': 'S02', 'label': 'GCN 1', 'kind': 'gcn', 'bibcode': None, 'gcn': 1, 'title': 'LAT refined',
                'match': 'subject names the burst', 'measures': ['decay'], 'use': 'compare',
                'evidence': [{'file': E + 'gcn_1.txt', 'sha256': sh(ev / 'gcn_1.txt'), 'what': 'circular'}]}]}
    (run / 'literature' / 'sources.json').write_text(json.dumps(src, indent=1))
    H = 'summary.json#headline/'
    blank4 = {'explanation': None, 'L7_railing': None, 'reruns': [], 'refit_proposal': None}
    blank5 = {'verdict': 'NOT-NEEDED', 'better_supported': 'n/a', 'why': '', 'choice': None, 'evidence': None,
              'domain': None, 'discriminating_data': None}
    none6 = {'attribution': 'none', 'lesson_id': None}

    def ours(v, src_, **kw):
        d = {'value': v, 'err': None, 'err_minus': None, 'err_plus': None, 'cl': None, 'source': src_,
             'err_source': None, 'limit': None, 'interval': None, 'convention': {}}
        d.update(kw)
        return d

    def lit(sid, v, quote, evf, **kw):
        d = {'source_id': sid, 'locator': 'test', 'value': v, 'err': None, 'err_minus': None, 'err_plus': None,
             'cl': None, 'quote': quote, 'evidence_file': evf, 'P1': 'VERIFIED', 'limit': None, 'interval': None,
             'camp': None, 'convention': {}}
        d.update(kw)
        return d

    def p3(tol=None, verdict=None):
        return {'verdict': verdict, 'tolerance': tol, 'metric': None, 'shared_primitive': None, 'note': ''}
    bpl = h['decay']['BPL']
    items = [
        finish({'id': 'Q01', 'quantity': 'highest-energy photon energy',
                'ours': ours(e_ours, H + 'max_energy_photon/energy_MeV'),
                'literature': lit('S01', e_lit, f'"ext_emission_max_ene": "{e_lit}"', E + 'row.json'),
                'alignment': {'status': 'ALIGNED', 'differences': [], 'transform': None, 'literature_aligned': None},
                'P3': p3({'kind': 'relative', 'fraction': 0.05}), 'P4': dict(blank4), 'P5': dict(blank5),
                'P6': dict(none6)}),
        finish({'id': 'Q02', 'quantity': 'decay alpha1',
                'ours': ours(a1, H + 'decay/BPL/alpha1', err_minus=round(bpl['alpha1_err_minus'], 4),
                             err_plus=round(bpl['alpha1_err_plus'], 4)),
                'literature': lit('S02', -a1_lit, f'power-law index = -{a1_lit} +/- 0.04 at early times', E + 'gcn_1.txt',
                                  err=0.04),
                'alignment': {'status': 'NORMALISED', 'differences': ['index sign'], 'transform': 'alpha = -index',
                              'literature_aligned': {'value': a1_lit, 'err': 0.04}},
                'P3': p3({'kind': 'combined_sigma', 'n': 2}), 'P4': dict(blank4), 'P5': dict(blank5),
                'P6': dict(none6)}),
        {'id': 'Q03', 'quantity': 'photon index', 'ours': ours(round(h['time_integrated']['index'], 4),
                                                               H + 'time_integrated/index', interval='I01'),
         'literature': lit('S02', -2.0, None, None, P1='PENDING', locator=None, interval='I02'),
         'alignment': {'status': 'NOT-ALIGNABLE', 'differences': ['interval'], 'transform': None,
                       'literature_aligned': None},
         'P3': p3(verdict='PENDING'), 'P4': dict(blank4, explanation='intervals differ'),
         'P5': dict(blank5), 'P6': dict(none6)},
        finish({'id': 'Q04', 'quantity': 'highest-energy photon time', 'ours': ours(t_ours, H + 'max_energy_photon/t'),
                'literature': lit('S02', t_lit, f'The highest energy photon occurs at {t_lit} s', E + 'gcn_1.txt'),
                'alignment': {'status': 'ALIGNED', 'differences': [], 'transform': None, 'literature_aligned': None},
                'P3': p3({'kind': 'absolute', 'value': 1.0}),
                'P4': dict(blank4, explanation='a quick-look time', L7_railing='not a fitted value'),
                'P5': dict(blank5, verdict='GENUINE-DISAGREEMENT', better_supported='ours', why='the event file',
                           evidence='photons.ecsv', domain='the same event', discriminating_data='FT1 TIME'),
                'P6': {'attribution': 'their-issue', 'lesson_id': 'L01'}}),
    ]
    lessons = [{'id': 'L01', 'attribution': 'their-issue', 'title': 'Quick-look photon time', 'items': ['Q04'],
                'what_happened': 'the circular time differs', 'why_it_survived': 'circulars are not revised',
                'detection': 'P3 photon-level tolerance', 'fix': 'cite the event file', 'trigger': 'When a circular gives a time,',
                'verification_hook': 'check the FT1 TIME first.', 'issue': None, 'test': None, 'commit': None,
                'separating_test': 'FT1 TIME minus the trigger', 'normalisation_rule': None,
                'proposed_skill_change': None, 'dedup_of': None}]
    p0 = run / LT.P0F
    cmp_ = {'schema': 'latent-literature-comparison.v1', 'event': src['event'], 'run': run.name,
            'P0': {'file': LT.P0F, 'sha256': sha256(p0) if p0.exists() else '0' * 64,
                   'P0_STATUS': json.loads(p0.read_text())['P0_STATUS'] if p0.exists() else 'BLIND_FROZEN'},
            'sources': {'file': LT.SF, 'sha256': sha256(run / LT.SF)}, 'comparer': 'test', 'compared_utc': 'z',
            'tolerance_default': {'kind': 'combined_sigma', 'n': 2, 'why': 'two combined standard deviations'},
            'P1_records': [{'source_id': 'S01', **{k: card() for k in LT.CARD}},
                           {'source_id': 'S02', **{k: card() for k in LT.CARD},
                            'model_menu': card('broken power law', 'can be fit by a broken power-law', 'para 1',
                                               E + 'gcn_1.txt')}],
            'P2': {'intervals': [{'id': 'I01', 'side': 'ours', 'label': 'INT', 'start_s': 0.0, 'stop_s': 100.0,
                                  'T0_MET': 1000.0},
                                 {'id': 'I02', 'side': 'S02', 'label': 'theirs', 'start_s': 10.0, 'stop_s': 50.0,
                                  'T0_MET': 1001.0}], 'camps': []},
            'items': items, 'reruns': [], 'lessons': lessons, 'refit_proposals': []}
    (run / LT.CF).write_text(json.dumps(cmp_, indent=1))
    return cmp_


def write(run, cmp_):
    (run / LT.CF).write_text(json.dumps(cmp_, indent=1))


@unittest.skipIf(jsonschema is None, 'optional jsonschema is not installed')
class TestSchemas(unittest.TestCase):
    def test_schemas_are_valid_draft7(self):
        for name in LT.SCHEMAS.values():
            with self.subTest(schema=name):
                jsonschema.Draft7Validator.check_schema(json.loads((ROOT / 'schemas' / name).read_text()))

    def test_labels_are_defined_with_the_D1_rule(self):
        s = json.loads((ROOT / 'schemas' / LT.SCHEMAS['p0']).read_text())
        labels = {x['const']: x['description'] for x in s['definitions']['P0_STATUS']['oneOf']}
        self.assertEqual(set(labels), {'BLIND_FROZEN', 'ARCHIVAL_POSTFIT', 'NONBLIND_CONTAMINATED', 'CATALOG_WINDOWS'})
        self.assertIn('FERMILGRB', labels['CATALOG_WINDOWS'])
        self.assertIn('REPRODUCTION', labels['CATALOG_WINDOWS'])
        self.assertIn(LT.D1, LT.RULE)
        self.assertIn('CATALOG_WINDOWS', LT.RULE)


class TestHelpers(unittest.TestCase):
    def test_blindness_from_the_request(self):
        self.assertEqual(LT.blindness({'analysis': {'windows': 'auto'}})[0], 'BLIND_FROZEN')
        lab, _, _, _, disc = LT.blindness({'analysis': {}, 'reference': {'table': 'r.ecsv', 'label': 'X'}})
        self.assertEqual(lab, 'BLIND_FROZEN')
        self.assertTrue(disc)
        cat = {'analysis': {'windows': [{'name': 'GBM', 't0': 1, 't1': 2}]},
               'reference': {'table': 'r.ecsv', 'label': 'LAT GRB catalog'}}
        self.assertEqual(LT.blindness(cat)[0], 'CATALOG_WINDOWS')
        cat['reference']['label'] = 'Banerjee et al. 2026'
        self.assertEqual(LT.blindness(cat)[0], 'NONBLIND_CONTAMINATED')

    def test_combined_sigma_uses_the_facing_errors(self):
        o = {'value': 1.0, 'err_minus': 0.1, 'err_plus': 0.3}
        m, v, _ = LT.p3_metric(o, {'value': 1.4, 'err': 0.4}, {'kind': 'combined_sigma', 'n': 2})
        self.assertAlmostEqual(m['sigma_combined'], 0.5)
        self.assertAlmostEqual(m['n_sigma'], 0.8)
        self.assertEqual(v, 'AGREE')
        m, v, _ = LT.p3_metric(o, {'value': 0.5, 'err': 0.1}, {'kind': 'combined_sigma', 'n': 2})
        self.assertAlmostEqual(m['sigma_combined'], 0.1 * 2 ** 0.5)
        self.assertEqual(v, 'TENSION')

    def test_position_relative_absolute_limit(self):
        m, v, _ = LT.p3_metric({'value': [10.0, 0.0], 'err': 0.3}, {'value': [10.0, 0.5], 'err': 0.4},
                               {'kind': 'position', 'n': 1.0})
        self.assertAlmostEqual(m['separation_deg'], 0.5, places=6)
        self.assertAlmostEqual(m['ratio'], 1.0, places=6)
        self.assertEqual(v, 'AGREE')
        self.assertEqual(LT.p3_metric({'value': 100.0}, {'value': 104.0}, {'kind': 'relative', 'fraction': 0.03})[1],
                         'TENSION')
        self.assertEqual(LT.p3_metric({'value': 1.0}, {'value': 1.004}, {'kind': 'absolute', 'value': 0.005})[1], 'AGREE')
        m, v, _ = LT.p3_metric({'value': 100.0, 'limit': 'lower'}, {'value': 300.0}, {'kind': 'limit'})
        self.assertEqual((m['satisfied'], v), (True, 'AGREE'))
        self.assertIsNotNone(LT.p3_metric({'value': 1.0}, {'value': 2.0}, {'kind': 'combined_sigma', 'n': 2})[2])

    def test_numbers_in_quotes_and_quote_matching(self):
        self.assertTrue(LT.number_in_quote(-0.85, 'from −0.85 ± 0.08 to −1.35'))
        self.assertTrue(LT.number_in_quote(95000.0, 'the record breaking 95 GeV photon'))
        self.assertTrue(LT.number_in_quote(1.5e-4, '1.50 x 10^-4'))
        self.assertTrue(LT.number_in_quote(1.5e-4, 'a flux of 1.50 × 10^-4 ph'))
        self.assertTrue(LT.number_in_quote([173.148, 27.709], 'RA = 173.148, Dec = +27.709'))
        self.assertFalse(LT.number_in_quote(2.7, 'a break at 2.68785'))
        self.assertIn(LT.norm_text('the ﬁrst  occultation\n(T0 + 710 s)'), 'before the first occultation (T0 + 710 s), we')
        self.assertEqual(LT.same_number(1.95, -(-1.9517)), True)
        self.assertEqual(LT.same_number(1.9, 1.9517), False)

    def test_vendored_tools_are_byte_copies_of_their_source(self):
        import re
        for name in ('ads_sweep.py', 'gcn_identity.py'):
            with self.subTest(tool=name):
                raw = (ROOT / 'scripts' / 'vendor' / 'two_breaks' / name).read_bytes()
                head, body = raw.split(b'\n', 6)[:6], raw.split(b'\n', 6)[6]
                md5 = re.search(rb'SOURCE MD5: ([0-9a-f]{32})', b'\n'.join(head)).group(1).decode()
                self.assertEqual(hashlib.md5(body).hexdigest(), md5)
                self.assertFalse(any(w.encode() in raw for w in LT.forbidden_words()))

    def test_collect_driver_identity_forms(self):
        spec = importlib.util.spec_from_file_location('literature_collect', ROOT / 'scripts' / 'literature_collect.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.forms_of('GRB 130427A', 'bn130427324', 388741629.42),
                         ['GRB 130427A', 'bn130427324', '130427324', '130427.324', '388741629'])
        self.assertEqual(mod.forms_of('GRB 260226A', None, 793795080.958), ['GRB 260226A', '793795080'])

    def test_collect_gcn_fields_as_strings(self):
        spec = importlib.util.spec_from_file_location('literature_collect', ROOT / 'scripts' / 'literature_collect.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assertEqual(mod.gcn_text(['GRB 110123A: Fermi GBM detection']), 'GRB 110123A: Fermi GBM detection')
        self.assertEqual(mod.gcn_text('GRB 110123A: Fermi GBM detection'), 'GRB 110123A: Fermi GBM detection')
        self.assertEqual(mod.gcn_text(None), '')


@unittest.skipIf(jsonschema is None, 'optional jsonschema is not installed')
class TestFreeze(Base):
    def run_(self, name='bn130427324_auto'):
        return consistent(fixture_run(name, self.base))

    def test_freeze_writes_a_valid_read_only_record(self):
        run = self.run_()
        path, rec = LT.freeze(run, ['a disclosure'])
        self.assertEqual(LT.schema_problems(json.loads(path.read_text()), 'p0'), [])
        self.assertEqual(rec['P0_STATUS'], 'BLIND_FROZEN')
        self.assertEqual(rec['summary_sha256'], sha256(run / 'summary.json'))
        self.assertIn(LT.D1, rec['P0_STATUS_RULE'])
        self.assertIn('a disclosure', rec['disclosures'])
        self.assertEqual({q['check'] for q in rec['qc']} >= {'detection', 'timing', 'position', 'railing'}, True)
        self.assertFalse(os.stat(path).st_mode & stat.S_IWUSR)
        with self.assertRaises(LT.Refused):
            LT.freeze(run)

    def test_freeze_refuses_a_run_that_does_not_verify_or_a_changed_request(self):
        run = self.run_()
        (run / 'report' / 'timing.json').write_text('{}')
        with self.assertRaises(LT.Refused):
            LT.freeze(run)
        run2 = consistent(fixture_run('GRB260226A_auto', self.base))
        (run2 / 'request.json').write_text((run2 / 'request.json').read_text() + ' ')
        with self.assertRaises(LT.Refused):
            LT.freeze(run2)

    def test_label_can_only_be_lowered_with_a_reason(self):
        run = self.run_()
        with self.assertRaises(LT.Refused):
            LT.freeze(run, [], label='ARCHIVAL_POSTFIT')
        with self.assertRaises(LT.Refused):
            LT.freeze(run, ['why'], label='CATALOG_WINDOWS')
        _, rec = LT.freeze(run, ['made by an earlier engine'], label='ARCHIVAL_POSTFIT')
        self.assertEqual(rec['P0_STATUS'], 'ARCHIVAL_POSTFIT')
        self.assertEqual(rec['label_override']['derived'], 'BLIND_FROZEN')

    def test_reading_before_the_freeze_is_disclosed(self):
        run = self.run_()
        (run / 'literature').mkdir()
        (run / 'literature' / 'sources.json').write_text('{}')
        _, rec = LT.freeze(run)
        self.assertEqual(rec['literature_files_at_freeze'], ['literature/sources.json'])
        self.assertTrue(any(d.startswith('A11') for d in rec['disclosures']))


@unittest.skipIf(jsonschema is None, 'optional jsonschema is not installed')
class TestCheck(Base):
    def setUp(self):
        super().setUp()
        self.run = fixture_run('bn130427324_auto', self.base)
        self.cmp = make_literature(self.run)

    def problems(self, mutate):
        c = copy.deepcopy(self.cmp)
        mutate(c)
        write(self.run, c)
        return LT.check(self.run)[0]

    def test_valid_files_pass_and_metrics_are_printed(self):
        bad, notes = LT.check(self.run)
        self.assertEqual(bad, [])
        self.assertTrue(any('Q04: P3 recomputed' in n and 'TENSION' in n for n in notes))
        self.assertTrue(any(n.startswith('L7:') for n in notes))

    def test_a_verdict_that_does_not_follow_is_refused(self):
        def m(c):
            c['items'][3]['P3']['verdict'] = 'AGREE'
        self.assertTrue(any('give TENSION' in b for b in self.problems(m)))

    def test_a_metric_not_matching_the_numbers_is_refused(self):
        def m(c):
            c['items'][0]['P3']['metric']['relative'] = 0.5
        self.assertTrue(any('metric relative' in b for b in self.problems(m)))

    def test_our_value_must_be_the_run_file_value(self):
        def m(c):
            c['items'][0]['ours']['value'] = 90000.0
        self.assertTrue(any('Q01: ours' in b for b in self.problems(m)))

    def test_quote_must_be_in_the_evidence_and_hold_the_number(self):
        def m(c):
            c['items'][1]['literature']['quote'] = 'power-law index = -9.99 +/- 0.04 at early times'
        bad = self.problems(m)
        self.assertTrue(any('not written in its quote' in b for b in bad))
        self.assertTrue(any('quote is not in' in b for b in bad))

    def test_pending_is_not_diffed(self):
        def m(c):
            c['items'][2]['P3']['verdict'] = 'INCOMPARABLE'
        self.assertTrue(any('PENDING exactly when' in b for b in self.problems(m)))

    def test_L1_interval_mismatch_cannot_be_aligned(self):
        def m(c):
            it = c['items'][2]
            it['literature'].update(P1='VERIFIED', quote='photon index -2.0', locator='x', evidence_file=None)
            it['alignment']['status'] = 'ALIGNED'
            it['P3'].update(verdict='AGREE', tolerance={'kind': 'absolute', 'value': 0.1},
                            metric={'delta': rnd(-2.0 - it['ours']['value'])})
        self.assertTrue(any('L1' in b for b in self.problems(m)))

    def test_a_tension_needs_L7_and_an_attributed_lesson(self):
        def m(c):
            c['items'][3]['P4']['L7_railing'] = None
            c['items'][3]['P6'] = {'attribution': 'none', 'lesson_id': None}
        bad = self.problems(m)
        self.assertTrue(any('L7' in b for b in bad))
        self.assertTrue(any('attributed P6' in b for b in bad))

    def test_P5_needs_its_fields(self):
        def m(c):
            c['items'][3]['P5']['discriminating_data'] = None
        self.assertTrue(any('discriminating_data' in b for b in self.problems(m)))

    def test_bindings_to_the_freeze_and_the_sources(self):
        def m(c):
            c['sources']['sha256'] = 'a' * 64
            c['P0']['P0_STATUS'] = 'CATALOG_WINDOWS'
        bad = self.problems(m)
        self.assertTrue(any('sources sha256' in b for b in bad))
        self.assertTrue(any('not the frozen label' in b for b in bad))
        write(self.run, self.cmp)
        s = json.loads((self.run / 'summary.json').read_text())
        s['note'] = 'edited'
        (self.run / 'summary.json').write_text(json.dumps(s))
        self.assertTrue(any('changed since the freeze' in b for b in LT.check(self.run)[0]))

    def test_schema_errors_are_reported(self):
        def m(c):
            del c['P2']
        self.assertTrue(any(b.startswith('comparison:') for b in self.problems(m)))

    def window_item(self, c, verdict_ok=True):
        h = json.loads((self.run / 'summary.json').read_text())['headline']['time_integrated']
        idx = round(h['index'], 4)
        idx_lit = round(h['index'], 3)
        it = {'id': 'Q05', 'quantity': 'photon index, LAT window',
              'ours': {'value': idx, 'err': round(h['index_err'], 4), 'err_minus': None, 'err_plus': None, 'cl': None,
                       'source': 'summary.json#headline/time_integrated/index', 'err_source': None, 'limit': None,
                       'interval': None, 'convention': {}},
              'literature': {'source_id': 'S01', 'locator': 'row', 'value': idx_lit, 'err': 0.04, 'err_minus': None,
                             'err_plus': None, 'cl': None, 'quote': f'"like_lat_grbindex": "{idx_lit}"',
                             'evidence_file': 'literature/evidence/row.json', 'P1': 'VERIFIED', 'limit': None,
                             'interval': None, 'camp': None, 'convention': {}},
              'alignment': {'status': 'ALIGNED', 'differences': [], 'transform': None, 'literature_aligned': None},
              'P3': {'verdict': None, 'tolerance': {'kind': 'combined_sigma', 'n': 2}, 'metric': None,
                     'shared_primitive': None, 'note': ''},
              'P4': {'explanation': None, 'L7_railing': None, 'reruns': [], 'refit_proposal': None},
              'P5': {'verdict': 'NOT-NEEDED', 'better_supported': 'n/a', 'why': '', 'choice': None, 'evidence': None,
                     'domain': None, 'discriminating_data': None},
              'P6': {'attribution': 'none', 'lesson_id': None}}
        return finish(it)

    def test_a_window_quantity_is_not_scored_in_the_auto_run(self):
        def m(c):
            c['items'].append(self.window_item(c))
        self.assertTrue(any('catalog-window run' in b for b in self.problems(m)))

    def test_the_catalog_window_run_is_a_reproduction_check(self):
        (self.base / 'cat').mkdir()
        run = fixture_run('GRB260226A_auto', self.base / 'cat')
        req = json.loads((run / 'request.json').read_text())
        req['analysis']['windows'] = [{'name': 'LAT', 't0': 0.0, 't1': 100.0}]
        req['reference'] = {'table': 'ref.ecsv', 'label': 'LAT GRB catalog'}
        (run / 'request.json').write_text(json.dumps(req))
        c = make_literature(run)
        self.assertEqual(json.loads((run / LT.P0F).read_text())['P0_STATUS'], 'CATALOG_WINDOWS')
        self.run = run
        bad = LT.check(run)[0]
        self.assertTrue(any('compares only window quantities' in b for b in bad))
        c['items'] = [self.window_item(c)]
        c['lessons'] = []
        write(run, c)
        bad, notes = LT.check(run)
        self.assertEqual(bad, [])
        self.assertIn('scoring: 1 REPRODUCTION', notes)
        (run / 'assembled_report').mkdir()
        rec = RC.build(Run(run), run / 'assembled_report', figures=False)
        lit = rec['parts'][-1]
        self.assertEqual(lit['values']['scoring']['value'], {'REPRODUCTION': {'AGREE': 1}})
        self.assertEqual(lit['tables'][-1]['rows'][0]['scoring'], 'REPRODUCTION')

    def test_a_P1_card_is_required_for_each_compared_source(self):
        def m(c):
            c['P1_records'] = c['P1_records'][:1]
        self.assertTrue(any('no P1 card' in b for b in self.problems(m)))


@unittest.skipIf(jsonschema is None, 'optional jsonschema is not installed')
class TestReruns(Base):
    def setUp(self):
        super().setUp()
        self.run = fixture_run('bn130427324_auto', self.base)
        self.cmp = make_literature(self.run)
        (self.base / 'diag').mkdir()
        self.rr = fixture_run('bn130427324_auto', self.base / 'diag')

    def rerun(self, req_edit, kind='band'):
        req = json.loads((self.rr / 'request.json').read_text())
        req_edit(req)
        (self.rr / 'request.json').write_text(json.dumps(req))
        c = copy.deepcopy(self.cmp)
        it = c['items'][3]
        it['P4']['reruns'] = ['R1']
        t = it['ours']['value']
        lit = it['literature']['value']
        c['reruns'] = [{'id': 'R1', 'folder': 'diag/bn130427324_auto', 'kind': kind, 'change': 'one change',
                        'label': 'DIAGNOSTIC', 'items': ['Q04'],
                        'results': [{'item': 'Q04', 'value': t, 'err': None, 'source': 'summary.json#headline/max_energy_photon/t',
                                     'delta_before': rnd(lit - t), 'delta_after': rnd(lit - t),
                                     'gap_before': rnd(abs(lit - t)), 'gap_after': rnd(abs(lit - t)),
                                     'moved_toward_theirs': False, 'closes_gap': False, 'verdict_after': 'TENSION'}]}]
        write(self.run, c)
        return LT.check(self.run)

    def test_one_change_rerun_passes(self):
        bad, notes = self.rerun(lambda r: r['analysis'].update(emin_mev=300))
        self.assertEqual(bad, [])
        self.assertTrue(any('R1: request change (band)' in n for n in notes))

    def test_two_changes_are_refused(self):
        def two(r):
            r['analysis'].update(emin_mev=300, irf_key='p8_source')
        bad, _ = self.rerun(two)
        self.assertTrue(any('exactly ONE change' in b for b in bad))

    def interval_rerun(self, kind='windows', interval_only=True):
        h = json.loads((self.rr / 'summary.json').read_text())['headline']['time_integrated']
        req = json.loads((self.rr / 'request.json').read_text())
        req['analysis']['windows'] = [{'name': 'P', 't0': 10.0, 't1': 50.0}] if kind == 'windows' else req['analysis'].get('windows')
        if kind == 'band':
            req['analysis']['emin_mev'] = 300
        (self.rr / 'request.json').write_text(json.dumps(req))
        c = copy.deepcopy(self.cmp)
        it = c['items'][2]
        it['ours'].update(err=round(h['index_err'], 4), err_source='summary.json#headline/time_integrated/index_err')
        it['literature'].update(P1='VERIFIED', locator='para 3', quote='The photon index is -2.0 +/- 0.1 between 10 and 50 s.',
                                evidence_file='literature/evidence/gcn_1.txt', err=0.1)
        it['alignment']['interval_only'] = interval_only
        it['P3'].update(verdict='INCOMPARABLE', tolerance={'kind': 'combined_sigma', 'n': 2})
        it['P5'].update(verdict='EXPLAINED', why='interval', choice='the interval', domain='each its own interval')
        it['P4']['reruns'] = ['R1']
        v, e = round(h['index'], 4), round(h['index_err'], 4)
        m, verdict, _ = LT.p3_metric({'value': v, 'err': e}, {'value': -2.0, 'err': 0.1}, {'kind': 'combined_sigma', 'n': 2})
        c['reruns'] = [{'id': 'R1', 'folder': 'diag/bn130427324_auto', 'kind': kind, 'change': "the paper's interval",
                        'label': 'DIAGNOSTIC', 'items': ['Q03'],
                        'results': [{'item': 'Q03', 'value': v, 'err': e, 'source': 'summary.json#headline/time_integrated/index',
                                     'delta_before': None, 'delta_after': rnd(m['delta']), 'gap_before': None,
                                     'gap_after': rnd(m['n_sigma'] / 2), 'moved_toward_theirs': None,
                                     'closes_gap': verdict == 'AGREE', 'verdict_after': verdict}]}]
        write(self.run, c)
        return LT.check(self.run)

    def test_an_interval_only_item_gets_one_windows_rerun(self):
        bad, notes = self.interval_rerun()
        self.assertEqual(bad, [])
        self.assertTrue(any('R1/Q03: recomputed' in n and 'verdict_after=' in n for n in notes))

    def test_an_interval_rerun_must_change_the_windows(self):
        bad, _ = self.interval_rerun(kind='band')
        self.assertTrue(any('changes the windows' in b for b in bad))

    def test_an_incomparable_item_needs_interval_only_for_a_rerun(self):
        bad, _ = self.interval_rerun(interval_only=False)
        self.assertTrue(any('a rerun tests a TENSION' in b for b in bad))

    def test_the_cap_of_three(self):
        c = copy.deepcopy(self.cmp)
        rr = {'id': 'R1', 'folder': 'x', 'kind': 'band', 'change': 'c', 'label': 'DIAGNOSTIC', 'items': ['Q04'],
              'results': [{'item': 'Q04', 'value': 1.0, 'err': None, 'source': 's#k', 'delta_before': 1.0,
                           'delta_after': 1.0, 'gap_before': 1.0, 'gap_after': 1.0, 'moved_toward_theirs': False,
                           'closes_gap': False, 'verdict_after': 'TENSION'}]}
        c['reruns'] = [dict(rr, id=f'R{i}') for i in range(1, 5)]
        self.assertTrue(LT.schema_problems(c, 'comparison'))


@unittest.skipIf(jsonschema is None, 'optional jsonschema is not installed')
class TestReportPart(Base):
    def test_record_render_and_lint_with_the_literature_part(self):
        run = fixture_run('bn130427324_auto', self.base)
        make_literature(run)
        out = run / 'assembled_report'
        out.mkdir()
        rec = RC.build(Run(run), out, figures=False)
        keys = [p['key'] for p in rec['parts']]
        self.assertEqual(keys[-1], 'literature')
        self.assertEqual(len(keys), len(RC.PARTS) + 1)
        self.assertEqual(RC.validate(rec), [])
        lit = rec['parts'][-1]
        self.assertEqual(set(lit['prose']), {'opening', 'reading', 'item_Q04'})
        self.assertIn(LT.SF, rec['cited_run_files'])
        self.assertIn('literature/evidence/gcn_1.txt', rec['cited_run_files'])
        fill_prose(rec)
        self.assertEqual(PR.lint(rec), [])
        lit['prose']['opening']['text'] = 'The collection took 12345.6 minutes.'
        self.assertTrue(any(p.startswith('literature/opening: the number 12345.6') for p in PR.lint(rec)))
        lit['prose']['opening']['text'] = 'The collection took 0.5 minutes against a cap of 10.'
        self.assertEqual(PR.lint(rec), [])
        from latent_report import provenance
        rec['_out_dir'] = str(out)
        rec['provenance'] = provenance.build(Run(run), rec)
        rec.pop('_out_dir')
        text = RD.render(rec, '2026-12-06 00:00 UTC', 'LATENT_report_X.json', '0' * 64)
        self.assertIn('% ===== PART P11 literature =====', text)
        self.assertIn(r'\label{sec:literature}', text)
        self.assertIn(r'\label{tab:litoverlap}', text)
        self.assertIn('literature', RD.part_lines(text))
        for ph in RD.PLACEHOLDERS:
            self.assertEqual(text.split('\n').count(ph), 1, ph)

    def test_a_report_without_literature_is_unchanged(self):
        run = fixture_run('GRB260226A_auto', self.base)
        out = run / 'assembled_report'
        out.mkdir()
        rec = RC.build(Run(run), out, figures=False)
        self.assertEqual([p['key'] for p in rec['parts']], [k for k, _ in RC.PARTS])

    def test_an_invalid_comparison_refuses_the_build(self):
        run = fixture_run('bn130427324_auto', self.base)
        c = make_literature(run)
        c['items'][0]['P3']['verdict'] = 'TENSION'
        write(run, c)
        (run / 'assembled_report').mkdir()
        with self.assertRaises(LT.Refused):
            RC.build(Run(run), run / 'assembled_report', figures=False)

    def test_existing_prose_gains_the_literature_slots(self):
        run = fixture_run('bn130427324_auto', self.base)
        out = run / 'assembled_report'
        out.mkdir()
        old = PR.scaffold(RC.build(Run(consistent(run)), out, figures=False))
        make_literature(run)
        rec = RC.build(Run(run), out, figures=False)
        added = PR.add_missing(old, rec)
        self.assertEqual(sorted(added), ['literature/item_Q04', 'literature/opening', 'literature/reading'])
        self.assertEqual(PR.merge(rec, old), [])


@unittest.skipIf(jsonschema is None, 'optional jsonschema is not installed')
class TestLessons(Base):
    def test_append_dedupe_and_recurrence(self):
        run = fixture_run('bn130427324_auto', self.base)
        make_literature(run)
        cat = self.base / 'CAT.md'
        cat.write_text('# cat231: lessons\n\n### S1-1. another stage\n- **What happened:** x\n')
        added, skipped, _ = LT.append_lessons(run, cat)
        text = cat.read_text()
        self.assertEqual(added, ['GRB130427A/L01'])
        self.assertIn('### S1-1. another stage', text)
        self.assertIn(LT.SECTION, text)
        self.assertIn('### CAT-001 Quick-look photon time', text)
        self.assertIn('**Discriminating test.** FT1 TIME minus the trigger', text)
        self.assertEqual(LT.append_lessons(run, cat)[:2], ([], ['GRB130427A/L01']))
        run2 = fixture_run('GRB260226A_auto', self.base)
        c2 = make_literature(run2)
        with self.assertRaises(LT.Refused):              # same trigger as CAT-001, no dedup_of
            LT.append_lessons(run2, cat)
        c2['lessons'][0]['dedup_of'] = 'CAT-001'
        write(run2, c2)
        added, _, _ = LT.append_lessons(run2, cat)
        self.assertEqual(added, ['GRB 260226A/L01 (recurrence of CAT-001)'])
        text = cat.read_text()
        self.assertEqual(text.count('### CAT-'), 1)
        self.assertIn('- **Recurrence.** GRB 260226A', text)

    def test_a_forbidden_string_is_refused(self):
        run = fixture_run('bn130427324_auto', self.base)
        c = make_literature(run)
        c['lessons'][0]['fix'] = 'cite the event file of burst ' + LT.forbidden_words()[-1]
        write(run, c)
        with self.assertRaises(LT.Refused):
            LT.append_lessons(run, self.base / 'CAT.md')


if __name__ == '__main__':
    unittest.main()


class TestRowIndexSource(unittest.TestCase):
    """Campaign lesson S9-11 (8 Dec 2026): a photon of report/photons.ecsv is cited by its row index, because the table
    has no unique row name; the lookup reads, it does not compute."""
    def test_row_index_reads_exactly_that_row(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'report').mkdir()
            (Path(d) / 'report' / 'photons.ecsv').write_text(
                '# %ECSV 1.0\n# ---\n# datatype:\n# - {name: t, datatype: float64}\n# - {name: window, datatype: string}\n'
                '# schema: astropy-2.0\nt window\n1.5 A01\n7.25 A01\n')
            self.assertEqual(LT.run_value(d, 'report/photons.ecsv#row=1/t'), 7.25)
            self.assertEqual(LT.run_value(d, 'report/photons.ecsv#A01/t'), 1.5)        # by name: the first match
            for bad in ('row=2/t', 'row=x/t', 'row=0/energy'):
                with self.assertRaises(LookupError):
                    LT.run_value(d, f'report/photons.ecsv#{bad}')

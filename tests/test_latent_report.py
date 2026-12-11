"""latent_report: record, prose lint, renderer, navigation, stamp validation and signature. No Fermitools needed.

The fixture runs (tests/fixtures/latent_report/) are trimmed copies of two finished runs' report files, made by
tests/make_latent_report_fixture.py. Each test works on a copy in a temporary folder.
"""
import json
import shutil
import tempfile
import unittest
from pathlib import Path

from latent_report import GENAI_STATEMENT, PDF_CREATOR
from latent_report import cli as CLI
from latent_report import external as EX
from latent_report import navigation as NAV
from latent_report import prose as PR
from latent_report import record as RC
from latent_report import render as RD
from latent_report import sign as SG
from latent_report import stamp as ST
from latent_report.reader import Run
from latent_report.util import display, fpm, fsci, read_ecsv, sha256, tex

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / 'tests' / 'fixtures' / 'latent_report'


def fixture_run(name, base):
    """Copy a fixture run into base and point its summary and data check at the copy, as a finished run would."""
    dst = Path(base) / name
    shutil.copytree(FIX / name, dst)
    for f in dst.rglob('*.json'):                     # the fixture's run paths point at this copy
        f.write_text(f.read_text().replace('/fixture/run', str(dst)))
    s = json.loads((dst / 'summary.json').read_text())
    prods = []
    for rel in ('report/lightcurve.ecsv', 'report/photons.ecsv', 'report/photons_summary.json', 'report/evolution.json',
                'report/figA_lightcurve.pdf', 'report/figB_photons.pdf', 'report/figC_decay.pdf',
                'report/spectral_models.ecsv', 'report/soft_component.json', 'report/timing.json',
                'report/localization.json', 'report/issues.md'):
        prods.append({'path': str(dst / rel), 'sha256': sha256(dst / rel)})
    s['out_dir'], s['products'] = str(dst), prods
    (dst / 'summary.json').write_text(json.dumps(s))
    cd = json.loads((dst / 'check_data.json').read_text())
    cd['request'] = str(dst / 'request.json')
    (dst / 'check_data.json').write_text(json.dumps(cd))
    return dst


def fill_prose(rec, text='LATENT presents this product as the run made it.'):
    for p in rec['parts']:
        for s in p['prose'].values():
            s['text'] = text
    rec['summary']['prose']['findings']['text'] = 'LATENT detected the burst.\nThe run is complete.'
    return rec


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='latent_report_', dir=ROOT / 'tests')
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)

    def build(self, name='GRB260226A_auto'):
        run = fixture_run(name, self.base)
        out = run / 'assembled_report'
        out.mkdir()
        return Run(run), out, RC.build(Run(run), out, figures=False)


class TestUtil(unittest.TestCase):
    def test_ecsv_reads_omap_meta_and_types(self):
        names, rows, meta = read_ecsv(FIX / 'GRB260226A_auto' / 'report' / 'lightcurve.ecsv')
        self.assertEqual(meta['T0_MET'], 793795080.0)
        self.assertEqual(meta['energy_band_MeV'], [100.0, 100000.0])
        self.assertIsInstance(rows[0]['TS'], float)
        self.assertIsInstance(rows[0]['upper_limit'], bool)
        self.assertEqual(rows[0]['name'], 'A01')

    def test_display_rule_hides_local_paths(self):
        self.assertEqual(display(str(Path.home() / 'x' / 'y.fits')), '~/x/y.fits')
        self.assertEqual(display(str(ROOT / 'data' / 'z.fits')), 'data/z.fits')
        self.assertNotIn(str(Path.home()), tex(str(Path.home() / 'a_b.txt')))
        self.assertEqual(tex('a_b&c%'), r'a\_b\&c\%')

    def test_formatters_only_round(self):
        self.assertEqual(fsci(0.014791321780937929, 0.0011637505360796783), r'$(1.48\pm0.12)\times10^{-2}$')
        self.assertEqual(fpm(7.6094, None, 2, 1.1862, 0.9182), r'$7.61^{+0.92}_{-1.19}$')
        self.assertEqual(fpm(float('nan'), 1.0), '--')


class TestRecord(Base):
    def test_every_part_in_pipeline_order_and_every_value_sourced(self):
        run, out, rec = self.build()
        self.assertEqual([p['key'] for p in rec['parts']], [k for k, _ in RC.PARTS])
        self.assertEqual(RC.validate(rec), [])
        for p in rec['parts']:
            for name, sv in p['values'].items():
                self.assertEqual(set(sv), {'value', 'source'}, f'{p["key"]}/{name}')
                self.assertGreaterEqual(len(sv['source']), 3)

    def test_values_are_read_not_recomputed(self):
        run, out, rec = self.build()
        parts = {p['key']: p for p in rec['parts']}
        ev = json.loads((run.root / 'report' / 'evolution.json').read_text())
        self.assertEqual(parts['decay']['values']['profile_BPL']['value'], ev['profile_fit']['BPL'])
        self.assertEqual(parts['decay']['values']['profile_BPL']['source'], 'report/evolution.json#profile_fit/BPL')
        loc = json.loads((run.root / 'report' / 'localization.json').read_text())
        self.assertEqual(parts['localization']['values']['stat_radii_deg']['value'], loc['stat_radii_deg'])

    def test_missing_ft2_gives_no_navigation_numbers(self):
        run, out, rec = self.build()
        nav = next(p for p in rec['parts'] if p['key'] == 'navigation')
        self.assertIn('unavailable', nav['presentation'])
        self.assertEqual(nav['figures'], [])

    def test_validate_refuses_unsourced_and_placeholder_values(self):
        run, out, rec = self.build()
        rec['parts'][0]['values']['bad'] = {'value': 1.0, 'source': 'n/a'}
        rec['parts'][1]['values']['worse'] = 3.0
        bad = RC.validate(rec)
        self.assertTrue(any('placeholder' in b for b in bad))
        self.assertTrue(any('not a sourced value' in b for b in bad))

    def test_tsmap_of_the_run_is_bound_by_sha(self):
        run, out, rec = self.build('bn130427324_auto')
        loc = next(p for p in rec['parts'] if p['key'] == 'localization')
        maps = loc['values']['gttsmap_maps']['value']
        self.assertEqual(len(maps), 1)
        self.assertEqual(maps[0]['sha256_now'], maps[0]['sha256'])

    def test_build_refuses_a_run_that_does_not_verify(self):
        run = fixture_run('GRB260226A_auto', self.base)
        (run / 'report' / 'timing.json').write_text('{}')
        code = CLI.stage_build(CLI.Paths(run))
        self.assertEqual(code, 2)
        self.assertFalse((run / 'assembled_report').exists())


class TestProse(Base):
    def test_scaffold_has_an_intent_for_every_slot(self):
        run, out, rec = self.build()
        sc = PR.scaffold(rec)
        self.assertIn('findings', sc['summary'])
        for k, slots in sc.items():
            for s, v in slots.items():
                self.assertGreater(len(v['intent']), 10)
                self.assertEqual(v['text'], '')

    def test_lint_demands_filled_latex_ready_slots_with_numbers_from_the_data(self):
        run, out, rec = self.build()
        self.assertTrue(any('empty' in x for x in PR.lint(rec)))
        fill_prose(rec)
        self.assertEqual(PR.lint(rec), [])
        lc = next(p for p in rec['parts'] if p['key'] == 'lightcurve')
        lc['prose']['reading']['text'] = r'The peak TS is 2304.5 in A03 and the flux $(1.48\pm0.12)\times10^{-2}$.'
        self.assertEqual(PR.lint(rec), [])
        lc['prose']['reading']['text'] = 'The peak TS is 2999.9.'
        self.assertTrue(any('2999.9' in x for x in PR.lint(rec)))
        lc['prose']['reading']['text'] = 'A bare under_score and 50% are not LaTeX.'
        self.assertTrue(any('bare' in x for x in PR.lint(rec)))

    def test_number_reader(self):
        got = [(s, d) for s, _, d in PR.prose_numbers(r'$T_{90} = 596^{+35}_{-61}$\,s, SHA-256, $p\approx1.0\times10^{-4}$')]
        self.assertEqual(got, [('596', 0), ('+35', 0), ('-61', 0), ('1.0e-4', 5)])
        self.assertTrue(PR.in_pool(0.0852, 4, [0.08524535]))
        self.assertTrue(PR.in_pool(1.10, 2, [1098.9]))          # MeV -> GeV
        self.assertFalse(PR.in_pool(0.0853, 4, [0.08524535]))

    def test_merge_refuses_an_edited_intent(self):
        run, out, rec = self.build()
        sc = PR.scaffold(rec)
        sc['decay']['reading']['intent'] = 'something else entirely'
        self.assertTrue(any('intent was edited' in b for b in PR.merge(rec, sc)))


class TestRender(Base):
    def render(self, name='GRB260226A_auto'):
        run, out, rec = self.build(name)
        fill_prose(rec)
        from latent_report import provenance
        rec['_out_dir'] = str(out)
        rec['provenance'] = provenance.build(run, rec)
        rec.pop('_out_dir')
        return RD.render(rec, '2026-12-05 00:00 UTC', 'LATENT_report_X.json', '0' * 64), rec

    def test_document_shape(self):
        text, rec = self.render()
        for ph in RD.PLACEHOLDERS:
            self.assertEqual(text.split('\n').count(ph), 1, ph)
        self.assertIn(GENAI_STATEMENT, text)
        self.assertIn('pdfcreator={' + PDF_CREATOR + '}', text)
        self.assertIn('pdfauthor={Vikas Chand}', text)
        self.assertIn(r'\tableofcontents', text)
        self.assertNotIn('Collaboration result', text)                 # PI 7 Dec 2026: no such disclaimer
        self.assertIn('Unofficial report.', text)
        for key, title in RC.PARTS:
            self.assertIn(r'\section{' + title + '}', text)
        self.assertIn(r'\section*{Closing summary}', text)
        self.assertNotIn(str(Path.home()), text)

    def test_every_light_curve_window_is_typeset(self):
        text, rec = self.render()
        lc = next(p for p in rec['parts'] if p['key'] == 'lightcurve')
        rows = next(t for t in lc['tables'] if t['id'] == 'lc')['rows']
        for r in rows:
            self.assertGreaterEqual(text.count(tex(r['name']) + ' & '), 2, r['name'])

    def test_draft_and_part_lines(self):
        text, rec = self.render()
        draft = CLI.draft_text(text)
        for ph in RD.PLACEHOLDERS:
            self.assertNotIn(ph, draft)
        self.assertIn('UNSTAMPED DRAFT', draft)
        pl = RD.part_lines(text)
        for key, _ in RC.PARTS:
            self.assertIn(key, pl)
        self.assertEqual(pl['front'][0], 1)

    def test_rules_and_notes_are_written_in_words_and_sources_close_each_section(self):
        text, rec = self.render()
        body = text.split(r'\begin{document}', 1)[1]
        self.assertNotIn(' >= ', body)
        self.assertNotIn('TS\\_bkg\\_constrained', body)
        self.assertNotIn(r'\src{', body)
        self.assertIn(r'which asks for TS\,$\ge$\,25 and at least 3 photons with $P>0.9$', body)
        self.assertEqual(body.count('Sources of this section:'), len(RC.PARTS))
        self.assertIn(r'TS$_\mathrm{bkg}$ refits both models', body)

    def test_tsmap_table_appears_when_the_run_made_one(self):
        text, rec = self.render('bn130427324_auto')
        self.assertIn(r'\label{tab:tsmaps}', text)


class TestGeminiVerifier(unittest.TestCase):
    """Gemini through AGy may stamp; a Claude model served by AGy may not (the producer's platform)."""

    def test_claude_through_agy_is_refused(self):
        from latent_report.stamp import verifier_call
        cmd, why, _ = verifier_call('gemini', Path('.'), 'x', 'claude-opus-5-5-high')
        self.assertIsNone(cmd)
        self.assertIn('not a Gemini model', why)

    def test_label_names_another_platform(self):
        from latent_report.sign import refuse_same_party, verifier_labels
        label, short = verifier_labels({'verifier': 'gemini', 'model': 'gemini-4-hydrogen-high'}, 'anything the stamp says')
        self.assertEqual((label, short), ('Gemini (gemini-4-hydrogen-high, through AGy)', 'gemini'))
        self.assertIsNone(refuse_same_party(f'report-part-verifier ({label})', 'report-part-generator (Claude Opus 5.5)'))

    def test_quota_messages_are_recognised(self):
        from latent_report.stamp import LIMIT
        for s in ("You've hit your usage limit. Try later", 'error: Individual quota reached. Resets in 4h'):
            self.assertTrue(LIMIT.search(s))


class TestDisplayPaths(unittest.TestCase):
    """A public report shows no user or cluster folder (11 Dec 2026)."""

    def test_private_folders_are_not_printed(self):
        from latent_report.util import display
        self.assertEqual(display('/RG/group/someone/agenticlat/data/sample/bn1/a.fits'), 'data/sample/bn1/a.fits')
        self.assertEqual(display('FERMI_DIR=/RG/group/someone/envs/x1/share/fermitools'), 'FERMI_DIR=<conda env>/share/fermitools')
        self.assertEqual(display('/home/someone/other/file.txt'), '~/other/file.txt')
        self.assertEqual(display('fits/A01.json'), 'fits/A01.json')


class TestNavigation(Base):
    def ft2(self, path, n=200):
        import numpy as np
        from astropy.io import fits
        t0 = 1000.0
        start = t0 + np.arange(n, dtype=float)
        cols = [fits.Column(name='START', format='D', array=start), fits.Column(name='STOP', format='D', array=start + 1),
                fits.Column(name='RA_SCZ', format='D', array=np.full(n, 10.0)),
                fits.Column(name='DEC_SCZ', format='D', array=np.full(n, 20.0)),
                fits.Column(name='RA_ZENITH', format='D', array=np.full(n, 10.0)),
                fits.Column(name='DEC_ZENITH', format='D', array=20.0 - 0.5 * np.arange(n)),
                fits.Column(name='LAT_GEO', format='D', array=np.zeros(n)),
                fits.Column(name='LON_GEO', format='D', array=np.linspace(0, 100, n)),
                fits.Column(name='IN_SAA', format='L', array=(np.arange(n) >= 150) & (np.arange(n) < 160)),
                fits.Column(name='DATA_QUAL', format='I', array=np.ones(n, int)),
                fits.Column(name='LAT_CONFIG', format='I', array=np.ones(n, int)),
                fits.Column(name='LIVETIME', format='D', array=np.full(n, 0.9))]
        hdu = fits.BinTableHDU.from_columns(cols, name='SC_DATA')
        fits.HDUList([fits.PrimaryHDU(), hdu]).writeto(path)
        return t0

    def test_t0_angles_when_the_span_starts_later(self):
        """The angles at T0 come from the row that holds T0, not from the first analysed row (stamp, GRB 130518A)."""
        p = self.base / 'ft2_late.fits'
        t0 = self.ft2(p)
        nav = NAV.compute(p, t0, (40, 200), 10.0, 20.0, roi_deg=12, zmax_deg=100)
        self.assertAlmostEqual(nav['zenith_at_T0_deg'], 0.0, places=6)
        self.assertGreater(nav['zenith_range_deg'][0], 10.0)

    def test_source_words_name_the_analytic_extended_sources(self):
        from latent_report.render import _plan_note, _spatial_words
        self.assertEqual(_spatial_words({'RadialGaussian': 1, 'SkyDirFunction': 142, 'RadialDisk': 1}),
                         ' (142 point sources, 1 RadialDisk and 1 RadialGaussian)')
        self.assertEqual(_spatial_words(None), '')
        note = _plan_note({'reason': 'not run: check passed and estimated 940 s > 600 s', 'estimated_s': 479.5, 'npix': 15})
        self.assertIn('(15/21)$^2$ = 480', note)

    def test_angles_intervals_and_saa(self):
        p = self.base / 'ft2.fits'
        t0 = self.ft2(p)
        nav = NAV.compute(p, t0, (0, 200), 10.0, 20.0, roi_deg=12, zmax_deg=100)
        self.assertAlmostEqual(nav['theta_at_T0_deg'], 0.0, places=6)
        self.assertAlmostEqual(nav['zenith_at_T0_deg'], 0.0, places=6)
        # zeta = 0.5 deg per row; the ROI edge passes 100 deg when zeta > 88, i.e. after row 176
        self.assertEqual(nav['good_intervals_s'], [[0.0, 150.0], [160.0, 177.0]])
        self.assertEqual(nav['saa_intervals_s'], [[150.0, 160.0]])
        self.assertTrue(nav['presentation_only'])
        self.assertEqual(NAV.gti_agreement([[0.0, 150.0], [160.0, 177.0]], nav['good_intervals_s']), 0.0)
        self.assertIsNone(NAV.gti_agreement([[0.0, 177.0]], nav['good_intervals_s']))


class StampCase(Base):
    """A rendered report folder with a stamp round written by a stand-in verifier."""

    def make_report(self):
        run, out, rec = self.build()
        fill_prose(rec)
        paths = CLI.Paths(run.root)
        (out / 'record_data.json').write_text(json.dumps(rec))
        from latent_report import provenance
        rec['_out_dir'] = str(out)
        rec['provenance'] = provenance.build(run, rec)
        rec.pop('_out_dir')
        stem = CLI.stem_of(rec['event'])
        (out / f'{stem}.json').write_text(json.dumps(rec))
        text = RD.render(rec, '2026-12-05 00:00 UTC', f'{stem}.json', sha256(out / f'{stem}.json'))
        (out / f'{stem}.unstamped.tex').write_text(text)
        (out / 'part_lines.json').write_text(json.dumps(RD.part_lines(text)))
        (out / f'{stem}_DRAFT.pdf').write_bytes(b'%PDF-1.4 draft')
        return paths, rec, stem, text

    def write_stamp(self, paths, rec, stem, text, fail=False, n=1):
        rd = paths.out / 'stamp' / f'round{n}'
        rd.mkdir(parents=True)
        lines = text.split('\n')
        name = f'{stem}.unstamped.tex'
        claims = []
        for ln in ST.content_lines(text):
            claims.append({'id': f'C{len(claims) + 1:03d}', 'location': f'{name}:{ln}', 'part': 'x',
                           'text': 'line', 'value_in_report': lines[ln - 1], 'kind': 'NUMBER',
                           'independent_method': 'stand-in', 'recomputed': lines[ln - 1], 'verdict': 'PASS',
                           'note': '', 'source_excerpt': lines[ln - 1]})
        if fail:
            claims[0]['verdict'] = 'FAIL'
        counts = {'n_claims': len(claims), 'n_pass': sum(c['verdict'] == 'PASS' for c in claims),
                  'n_pass_with_note': 0, 'n_fail': sum(c['verdict'] == 'FAIL' for c in claims)}
        verdict = 'REFUSED' if fail else 'STAMPED'
        s = {'stamp_version': 1, 'stamper': {'model': 'gpt-test', 'reasoning_effort': 'high', 'sandbox': 'test'},
             'started_utc': 'a', 'finished_utc': 'b',
             'verified_files': {str(f): sha256(f) for f in ST.stamped_files(paths, rec)},
             'inputs_used': {}, 'claims': claims, 'summary': counts, 'verdict': verdict}
        (rd / 'stamp.json').write_text(json.dumps(s))
        (rd / 'STAMP.md').write_text(f'STAMP: {verdict}; {counts["n_claims"]} claims, {counts["n_pass"]} pass, '
                                     f'0 pass-with-note, {counts["n_fail"]} fail\n')
        return rd, s


class TestStampValidation(StampCase):
    def test_a_complete_bound_stamp_validates(self):
        paths, rec, stem, text = self.make_report()
        self.write_stamp(paths, rec, stem, text)
        bad, counts, rd = ST.validate_round(paths)
        self.assertEqual(bad, [])
        self.assertEqual(counts['n_fail'], 0)

    def test_validation_refuses_each_broken_binding(self):
        paths, rec, stem, text = self.make_report()
        rd, s = self.write_stamp(paths, rec, stem, text)

        def bad_after(mutate):
            s2 = json.loads(json.dumps(s))
            mutate(s2)
            (rd / 'stamp.json').write_text(json.dumps(s2))
            return ST.validate_round(paths)[0]
        self.assertTrue(bad_after(lambda x: x['summary'].update(n_pass=1)))
        self.assertTrue(bad_after(lambda x: x['claims'][0].update(verdict='FAIL')))       # FAIL under STAMPED
        self.assertTrue(bad_after(lambda x: x['claims'].pop()))                            # a line left uncovered
        self.assertTrue(bad_after(lambda x: x['claims'][0].update(source_excerpt='not the line')))
        self.assertTrue(bad_after(lambda x: x['claims'][0].update(kind='GUESS')))
        (rd / 'stamp.json').write_text(json.dumps(s))
        self.assertEqual(ST.validate_round(paths)[0], [])
        (rd / 'STAMP.md').write_text('STAMP: STAMPED; 1 claims\n')
        self.assertTrue(any('first line' in b for b in ST.validate_round(paths)[0]))

    def test_an_edit_after_the_stamp_or_the_producers_code_breaks_it(self):
        paths, rec, stem, text = self.make_report()
        rd, s = self.write_stamp(paths, rec, stem, text)
        (rd / 'check.py').write_text('import latent_report.record\n')
        self.assertTrue(any('imports latent_report' in b for b in ST.validate_round(paths)[0]))
        (rd / 'check.py').unlink()
        (paths.out / f'{stem}.unstamped.tex').write_text(text + '% edited\n')
        self.assertTrue(any('changed since the stamp' in b for b in ST.validate_round(paths)[0]))

    def test_content_lines_skip_markup(self):
        text = '\n'.join(['x', r'\begin{document}', r'\toprule', 'A & 1.0 \\\\', '', r'\end{longtable}', '}',
                          '% comment', 'Prose 12.'])
        self.assertEqual(ST.content_lines(text), [4, 9])

    def test_brief_is_filled_from_the_template(self):
        paths, rec, stem, text = self.make_report()
        brief = ST.fill_brief(paths, rec, paths.out / 'stamp' / 'round1', 1, ST.PRODUCER)
        self.assertNotIn('{{', brief)
        self.assertIn('Claude', brief)
        self.assertIn('different primitive', brief)
        self.assertNotIn('Template.', brief)


class TestExternal(StampCase):
    def returned_zip(self, paths, rec, stem, text, n, extra=None, mutate=None):
        """A stand-in for the zip ChatGPT returns: a stamp keyed by package paths and one script."""
        rd = paths.out / 'stamp' / f'round{n}'
        man = json.loads((rd / 'package_manifest.json').read_text())
        lines = text.split('\n')
        name = f'{stem}.unstamped.tex'
        claims = [{'id': f'C{i + 1:03d}', 'location': f'{name}:{ln}', 'part': 'x', 'text': 'line',
                   'value_in_report': lines[ln - 1], 'kind': 'NUMBER', 'independent_method': 'own code',
                   'recomputed': lines[ln - 1], 'verdict': 'PASS', 'note': '', 'source_excerpt': lines[ln - 1]}
                  for i, ln in enumerate(ST.content_lines(text))]
        counts = {'n_claims': len(claims), 'n_pass': len(claims), 'n_pass_with_note': 0, 'n_fail': 0}
        stamped = {k: v['sha256'] for k, v in man['files'].items() if v['role'] == 'stamped'}
        s = {'stamp_version': 1, 'stamper': {'model': 'GPT-test Thinking', 'reasoning_effort': 'high',
                                             'sandbox': 'ChatGPT Python tool'},
             'started_utc': 'a', 'finished_utc': 'b', 'verified_files': stamped,
             'inputs_used': {'report/lightcurve.ecsv': man['files']['report/lightcurve.ecsv']['sha256']},
             'claims': claims, 'summary': counts, 'verdict': 'STAMPED'}
        if mutate:
            mutate(s)
        z = self.base / f'stamp_round{n}.zip'
        import zipfile
        with zipfile.ZipFile(z, 'w') as zf:
            zf.writestr('stamp_round/stamp.json', json.dumps(s))
            zf.writestr('stamp_round/STAMP.md', f'STAMP: STAMPED; {len(claims)} claims, {len(claims)} pass, '
                                                f'0 pass-with-note, 0 fail\n')
            zf.writestr('stamp_round/claim_coverage.json', '{}')
            zf.writestr('stamp_round/recompute.py', 'import json\nprint(1)\n')
            for k, v in (extra or {}).items():
                if isinstance(v, zipfile.ZipInfo):
                    zf.writestr(v, 'x')
                else:
                    zf.writestr(k, v)
        return z

    def test_package_holds_the_stamped_files_and_inputs_by_package_path(self):
        paths, rec, stem, text = self.make_report()
        n, zpath, meta = EX.prepare(paths)
        import zipfile
        with zipfile.ZipFile(zpath) as z:
            names = set(z.namelist())
            brief = z.read('BRIEF_STAMP_external.md').decode()
            man = json.loads(z.read('package_manifest.json'))
        for f in ('assembled_report/' + stem + '.unstamped.tex', 'assembled_report/' + stem + '.json',
                  'report/lightcurve.ecsv', 'summary.json', 'check_data.json', 'part_lines.json',
                  'content_lines.json', 'input_manifest.json', 'code/latent_report/render.py'):
            self.assertIn(f, names)
        self.assertEqual(set(man['files']) | {'BRIEF_STAMP_external.md', 'package_manifest.json', 'part_lines.json',
                                              'content_lines.json', 'input_manifest.json'}, names)
        self.assertNotIn(str(Path.home()), brief)
        self.assertNotIn(str(paths.run), brief)
        self.assertIn(f'stamp_round{n}.zip', brief)
        self.assertIn('package paths', brief)
        self.assertTrue(meta['left_out'])                 # the fixture's FT1/FT2 are not on disk: listed, not hidden
        call = json.loads((paths.out / 'verification' / f'round{n}_call.json').read_text())
        self.assertEqual(call['verifier'], EX.VERIFIER)
        self.assertEqual(call['package_sha256'], sha256(zpath))

    def test_import_validate_and_release_accept_the_external_platform(self):
        paths, rec, stem, text = self.make_report()
        n, zpath, meta = EX.prepare(paths)
        z = self.returned_zip(paths, rec, stem, text, n)
        m = EX.import_stamp(paths, n, z)
        self.assertEqual(m['files_changed_outside_round'], [])
        self.assertEqual(m['returned_zip_sha256'], sha256(z))
        self.assertIn('recompute.py', m['files_imported'])
        bad, counts, rd = ST.validate_round(paths, n)
        self.assertEqual(bad, [])
        label, short = SG.verifier_labels(json.loads((paths.out / 'verification' / f'round{n}_call.json').read_text()),
                                          'GPT-test Thinking')
        self.assertEqual(short, 'ChatGPT (OpenAI)')
        self.assertIsNone(SG.refuse_same_party(f'report-part-verifier ({label})', ST.PRODUCER))
        receipt = SG.sign(paths, stem, rd, f'report-part-verifier ({label})', ST.PRODUCER, counts, {})
        self.assertTrue(SG.signature_state(paths, stem).startswith('SIGNED by report-part-verifier (ChatGPT'))
        lines = SG.stamp_lines(json.loads((rd / 'stamp.json').read_text()), counts, {}, rd, stem, paths, receipt,
                               label, short)
        self.assertIn('ChatGPT (OpenAI) re-derived all', lines['%%STAMP-STATUS%%'])

    def test_import_refuses_unsafe_or_incomplete_zips(self):
        import zipfile
        paths, rec, stem, text = self.make_report()
        n, zpath, meta = EX.prepare(paths)
        exe = zipfile.ZipInfo('stamp_round/run.py')
        exe.external_attr = 0o755 << 16
        for extra in ({'../evil.py': 'x'}, {'stamp_round/tool.sh': 'x'}, {'stamp_round/x.exe': 'x'},
                      {'exe': exe}, {'stamp_round/part_lines.json': '{"other": 1}'}):
            z = self.returned_zip(paths, rec, stem, text, n, extra=extra)
            with self.assertRaises(EX.ImportRefused, msg=str(extra)):
                EX.import_stamp(paths, n, z)
            self.assertFalse((paths.out / 'stamp' / f'round{n}' / 'stamp.json').exists())
        z2 = self.base / 'incomplete.zip'
        with zipfile.ZipFile(z2, 'w') as zf:
            zf.writestr('stamp.json', '{}')
        with self.assertRaises(EX.ImportRefused):
            EX.import_stamp(paths, n, z2)

    def test_the_returned_scripts_are_held_to_independence(self):
        paths, rec, stem, text = self.make_report()
        n, zpath, meta = EX.prepare(paths)
        z = self.returned_zip(paths, rec, stem, text, n, extra={'stamp_round/check.py': 'from latent_report import record\n'})
        EX.import_stamp(paths, n, z)
        self.assertTrue(any('imports latent_report' in b for b in ST.validate_round(paths, n)[0]))


class TestSignature(StampCase):
    def test_producer_and_verifier_must_differ_in_party_and_platform(self):
        self.assertIsNone(SG.refuse_same_party('report-part-verifier (Codex gpt-6-astra)', ST.PRODUCER))
        self.assertIn('same platform', SG.refuse_same_party('Claude Sonnet reviewer', ST.PRODUCER))
        self.assertIn('names no AI platform', SG.refuse_same_party('a colleague', ST.PRODUCER))
        self.assertIn('share', SG.refuse_same_party(ST.PRODUCER, ST.PRODUCER))

    def test_sign_binds_bytes_and_an_edit_breaks_it(self):
        paths, rec, stem, text = self.make_report()
        rd, s = self.write_stamp(paths, rec, stem, text)
        self.assertEqual(SG.signature_state(paths, stem), 'UNSIGNED')
        SG.sign(paths, stem, rd, 'report-part-verifier (Codex gpt-test)', ST.PRODUCER, s['summary'], {})
        self.assertTrue(SG.signature_state(paths, stem).startswith('SIGNED'))
        (paths.out / f'{stem}.unstamped.tex').write_text(text.replace('Closing summary', 'Closing words'))
        self.assertTrue(SG.signature_state(paths, stem).startswith('BROKEN'))

    def test_a_fail_or_the_same_platform_is_never_signed(self):
        paths, rec, stem, text = self.make_report()
        rd, s = self.write_stamp(paths, rec, stem, text, fail=True)
        with self.assertRaises(PermissionError):
            SG.sign(paths, stem, rd, 'report-part-verifier (Codex gpt-test)', ST.PRODUCER, s['summary'], {})
        rd2, s2 = self.write_stamp(paths, rec, stem, text, n=2)
        with self.assertRaises(PermissionError):
            SG.sign(paths, stem, rd2, 'Claude reviewer', ST.PRODUCER, s2['summary'], {})
        self.assertEqual(SG.signature_state(paths, stem), 'UNSIGNED')

    def test_release_text_differs_only_at_the_stamp_lines(self):
        paths, rec, stem, text = self.make_report()
        rd, s = self.write_stamp(paths, rec, stem, text)
        receipt = SG.sign(paths, stem, rd, 'report-part-verifier (Codex gpt-test)', ST.PRODUCER, s['summary'], {})
        counts = ST.per_part(s, json.loads((paths.out / 'part_lines.json').read_text()), f'{stem}.unstamped.tex')
        lines = SG.stamp_lines(s, s['summary'], counts, rd, stem, paths, receipt, 'Codex (gpt-test)')
        rel = SG.fill(text, lines)
        self.assertTrue(SG.differs_only_at_placeholders(text, rel, lines))
        self.assertIn('codex re-derived all', rel)
        self.assertFalse(SG.differs_only_at_placeholders(text, rel.replace('Closing summary', 'Closing'), lines))
        self.assertEqual(sum(v['n_claims'] for v in counts.values()), s['summary']['n_claims'])

    def test_release_refuses_without_a_valid_stamp(self):
        paths, rec, stem, text = self.make_report()
        self.assertEqual(SG.stage_release(paths), 2)


if __name__ == '__main__':
    unittest.main()


class TestCheckoutPath(unittest.TestCase):
    """A run made in another checkout (e.g. a cluster) and copied here: recorded paths outside the run folder map to
    the same relative path under this checkout (7 Dec 2026, campaign lesson: cluster runs could not be frozen)."""

    def test_maps_cluster_paths_to_this_checkout(self):
        import json as _json
        import tempfile as _tf
        from latent_report.reader import Run
        with _tf.TemporaryDirectory() as tmp:
            tmp = str(Path(tmp).resolve())                       # macOS: /var is /private/var
            here = Path(tmp) / 'repo' / 'runs' / 'batch' / 'bnX_auto'
            here.mkdir(parents=True)
            (here / 'summary.json').write_text(_json.dumps({'out_dir': '/cluster/u/repo/runs/batch/bnX_auto'}))
            req = Path(tmp) / 'repo' / 'runs' / 'batch' / 'requests' / 'bnX_auto.json'
            req.parent.mkdir(parents=True)
            req.write_text('{}')
            run = Run(here)
            self.assertEqual(run.checkout_path('/cluster/u/repo/runs/batch/requests/bnX_auto.json'), req)
            self.assertEqual(run.checkout_path('/cluster/u/repo/data/x.fits'), Path(tmp) / 'repo' / 'data' / 'x.fits')
            self.assertEqual(run.checkout_path(str(req)), req)                        # an existing path is kept
            self.assertEqual(run.checkout_path('/elsewhere/file.fits'), Path('/elsewhere/file.fits'))   # not mapped

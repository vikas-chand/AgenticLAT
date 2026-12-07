import json
from pathlib import Path
from unittest.mock import patch

from agenticlat import request
from support import FileCase, PUBLIC_CASES, ROOT, minimal_request


class RequestTests(FileCase):
    def test_defaults_and_auto_window(self):
        self.assertEqual(request.DEFAULTS['windows'], 'auto')
        an = request.load(self.write_request(minimal_request()))['analysis']
        self.assertEqual(an['ts_detect'], 10)
        self.assertEqual(an['diffuse'], 'galactic_fixed')
        self.assertTrue(an['auto_binning'])
        self.assertEqual(an['windows'], [{'name': 'INT', 't0': 1.0, 't1': 100.0}])
        self.assertEqual(an['catalog_radius_deg'], an['roi_deg'] + 5)
        self.assertEqual(an['binning']['scheme'], 'log_merge')

    def test_missing_event_keys_refused(self):
        for key in ('name', 't0_met', 'ra_deg', 'dec_deg'):
            with self.subTest(key=key):
                req = minimal_request()
                del req['event'][key]
                with self.assertRaisesRegex(request.RequestError, 'event.' + key + ' missing'):
                    request.load(self.write_request(req))

    def test_missing_event_refused(self):
        req = minimal_request()
        del req['event']
        with self.assertRaises(request.RequestError):
            request.load(self.write_request(req))

    def test_bad_diffuse_refused(self):
        req = minimal_request()
        req['analysis']['diffuse'] = 'unsupported'
        with self.assertRaisesRegex(request.RequestError, 'analysis.diffuse'):
            request.load(self.write_request(req))

    def test_exposure_default_and_bad_value(self):
        req = minimal_request()
        self.assertEqual(request.load(self.write_request(req))['analysis']['exposure'], 'direct')
        req['analysis']['exposure'] = 'unsupported'
        with self.assertRaisesRegex(request.RequestError, 'analysis.exposure'):
            request.load(self.write_request(req))

    def test_limb_mode_needs_cube_exposure(self):
        req = minimal_request()
        req['analysis']['roicut'] = False
        with self.assertRaisesRegex(request.RequestError, 'limb mode'):
            request.load(self.write_request(req))
        req['analysis']['exposure'] = 'cube'
        self.assertFalse(request.load(self.write_request(req))['analysis']['roicut'])

    def test_bad_binning_scheme_refused(self):
        req = minimal_request()
        req['analysis']['binning']['scheme'] = 'unsupported'
        with self.assertRaisesRegex(request.RequestError, 'binning.scheme'):
            request.load(self.write_request(req))

    def test_auto_without_span_refused(self):
        for windows in ('auto', None):
            with self.subTest(windows=windows):
                req = minimal_request()
                req['analysis'] = {'windows': windows}
                with self.assertRaisesRegex(request.RequestError, 'binning.span'):
                    request.load(self.write_request(req))

    def test_duplicate_window_names_refused(self):
        req = minimal_request()
        req['analysis']['windows'] = [dict(name='same', t0=1, t1=2), dict(name='same', t0=2, t1=3)]
        with self.assertRaisesRegex(request.RequestError, 'names must be unique'):
            request.load(self.write_request(req))

    def test_empty_or_reversed_windows_refused(self):
        for windows in ([], [[2, 1]], [[1, 1]]):
            with self.subTest(windows=windows):
                req = minimal_request()
                req['analysis']['windows'] = windows
                with self.assertRaises(request.RequestError):
                    request.load(self.write_request(req))

    def test_window_shorthand_and_names(self):
        req = minimal_request()
        req['analysis']['windows'] = [[1, 2], {'t0': 2, 't1': 3}]
        an = request.load(self.write_request(req))['analysis']
        self.assertFalse(an['auto_binning'])
        self.assertEqual([w['name'] for w in an['windows']], ['w01', 'w02'])

    def test_paths_resolve_from_request_directory(self):
        req = minimal_request()
        req['data']['ft1'] = ['events.fits', '../other.fits']
        req['analysis']['catalog_xml'] = 'catalog/model.xml'
        req['reference'] = {'table': 'reference.ecsv'}
        loaded = request.load(self.write_request(req))
        self.assertEqual(loaded['data']['ft1'], [str(self.base / 'events.fits'), str(self.base.parent / 'other.fits')])
        self.assertEqual(loaded['data']['ft2'], str(self.base / 'spacecraft.fits'))
        self.assertEqual(loaded['analysis']['catalog_xml'], str(self.base / 'catalog/model.xml'))
        self.assertEqual(loaded['reference']['table'], str(self.base / 'reference.ecsv'))

    def test_scalar_and_absolute_paths(self):
        req = minimal_request()
        req['data']['ft1'] = str(self.base / 'absolute.fits')
        loaded = request.load(self.write_request(req))
        self.assertEqual(loaded['data']['ft1'], [req['data']['ft1']])

    def test_public_requests_load_and_use_relative_paths(self):
        for case in PUBLIC_CASES:
            paths = sorted((ROOT / 'examples' / case).glob('request*.json'))
            self.assertTrue(paths)
            for path in paths:
                with self.subTest(request=str(path.relative_to(ROOT))):
                    raw = json.loads(path.read_text())
                    ft1 = raw['data']['ft1']
                    inputs = (ft1 if isinstance(ft1, list) else [ft1]) + [raw['data']['ft2'], raw['analysis']['catalog_xml']]
                    self.assertTrue(all(not Path(p).is_absolute() for p in inputs))
                    loaded = request.load(path)
                    self.assertTrue(all(Path(p).is_absolute() for p in loaded['data']['ft1']))


class CliTests(FileCase):
    def test_fit_all_accepts_default_and_explicit_jobs(self):
        from agenticlat.cli import main
        req_path = self.write_request(minimal_request())
        for options, expected in (([], 4), (['--jobs', '2'], 2)):
            with self.subTest(options=options), patch('agenticlat.likelihood.fit_all', return_value=0) as fit:
                self.assertEqual(main(['fit', '--request', str(req_path), '--out', str(self.base)] + options), 0)
                self.assertEqual(fit.call_args.kwargs['jobs'], expected)


class WindowNameTests(FileCase):
    """v1.0.1 (code review of 7 Dec 2026, R01): a window name becomes a file name, so path parts are refused."""

    def test_path_like_window_names_refused(self):
        for bad in ('../escaped', 'a/b', '..', '.hidden', ''):
            with self.subTest(name=bad):
                req = minimal_request()
                req['analysis'] = dict(windows=[dict(name=bad, t0=1.0, t1=10.0)])
                with self.assertRaisesRegex(request.RequestError, 'window name'):
                    request.load(self.write_request(req))

    def test_catalog_names_accepted(self):
        req = minimal_request()
        req['analysis'] = dict(windows=[dict(name=n, t0=1.0 + i, t1=10.0 + i)
                                        for i, n in enumerate(('GBM', 'LAT', 'BEST', 'S1_03', 'A01', 'w01'))])
        self.assertEqual(len(request.load(self.write_request(req))['analysis']['windows']), 6)

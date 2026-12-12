"""Faint windows: the zero-flux refit, parents without exposure, and the localization window (campaign issues pass, 11 Dec 2026)."""
import sys
import tempfile
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))
from agenticlat import binning, likelihood as LK  # noqa: E402
from agenticlat.localize import choose_window, findsrc_radii, not_localized  # noqa: E402
from agenticlat.util import write_json  # noqa: E402


class Par:
    def __init__(self, v, lo, hi):
        self.v, self.b, self.free = v, (lo, hi), True

    getValue = lambda self: self.v
    getBounds = lambda self: self.b

    def setValue(self, v):
        self.v = v

    def setFree(self, f):
        assert isinstance(f, bool)
        self.free = f


class Like:
    def __init__(self, flux):
        self.p = {0: Par(flux, 0.0, 1000.0), 1: Par(-2.9, -6.0, 0.01)}

    par_index = lambda self, src, par: {'Integral': 0, 'Index': 1}[par]
    __getitem__ = lambda self, i: self.p[i]
    syncSrcParams = lambda self, src: None


class TestZeroFlux(unittest.TestCase):
    def test_zero_flux_is_recognised(self):
        self.assertTrue(LK.source_at_zero(Like(0.0)))
        self.assertTrue(LK.source_at_zero(Like(2e-8)))
        self.assertFalse(LK.source_at_zero(Like(0.01)))

    def test_refit_restores_the_start_and_fixes_the_index(self):
        like, seen = Like(0.0), []
        start = types.SimpleNamespace(restore=lambda: seen.append('restored'))
        old = LK.robust_fit
        LK.robust_fit = lambda x: (seen.append((x[1].v, x[1].free)), (1.0, dict(optimizer='Minuit', return_code=0, attempts=[])))[1]
        try:
            LK.fit_zero_flux(like, start, -2.0)
        finally:
            LK.robust_fit = old
        self.assertEqual(seen, ['restored', (-2.0, False)])


class TestParentsWithoutExposure(unittest.TestCase):
    def test_unseen_parent_is_not_a_failure(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / 'fits').mkdir()
            write_json(out / 'fits' / 'P04.json', dict(status='no_source_exposure'))
            rows = [dict(name=n, status='ready', tstart_s=1.0, tstop_s=2.0, n_events=2) for n in ('P04', 'P05')]
            t, p, used, failed = binning.collect_parent_probabilities(rows, out, 0.0)
            self.assertEqual([f['name'] for f in failed], ['P05'])       # no result at all: still a failure
            self.assertEqual(used, [])


class TestLocalizationWindow(unittest.TestCase):
    def test_most_expected_burst_photons_wins_over_ts(self):
        self.assertEqual(choose_window({'P03': (30.6, 1.0), 'INT': (25.0, 6.2), 'P04': (28.0, 4.0)}, 10.0), 'INT')

    def test_background_window_below_threshold_is_not_taken(self):
        self.assertEqual(choose_window({'P09': (2.0, 9.0), 'P02': (40.0, 3.0)}, 10.0), 'P02')

    def test_falls_back_to_ts(self):
        self.assertEqual(choose_window({'P01': (5.0, None), 'P02': (8.0, None)}, 10.0), 'P02')


class TestNoPosition(unittest.TestCase):
    def test_absurd_radius_is_no_radius(self):
        for r in (0, 4.9e7, 5.1, float('nan'), float('inf'), None):
            self.assertIsNone(findsrc_radii(r))
        self.assertAlmostEqual(findsrc_radii(0.3)['0.68'], 0.3, places=3)

    def test_no_position_is_recorded_not_failed(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(not_localized(d, 'no signal', window='P01'), 0)
            self.assertIn('no signal', (Path(d) / 'localization' / 'not_localized.json').read_text())


class TestPhotonFigure(unittest.TestCase):
    def test_no_photon_after_t0_does_not_stop_the_step(self):
        try:
            from astropy.io import fits
            import numpy as np
            from agenticlat import photons
        except ImportError as exc:
            self.skipTest(str(exc))
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / 'fits').mkdir()
            (out / 'report').mkdir()
            cols = [fits.Column(name=n, format='D', array=np.array([])) for n in ('TIME', 'ENERGY', 'GRB')]
            fits.HDUList([fits.PrimaryHDU(), fits.BinTableHDU.from_columns(cols, name='EVENTS')]).writeto(out / 'p.fits')
            write_json(out / 'fits' / 'GBM.json', dict(window='GBM', status='ok', TS=0.0, probability_file=str(out / 'p.fits')))
            req = dict(event=dict(name='GRB000000A', t0_met=0.0), analysis=dict(), _sha256='x')
            self.assertEqual(photons.run(req, out), 0)
            self.assertTrue((out / 'report' / 'photons.ecsv').is_file())


if __name__ == '__main__':
    unittest.main()

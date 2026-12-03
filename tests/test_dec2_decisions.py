"""Regression tests for the PI decisions of 2 Dec 2026 on the second referee report: onset uncertainty and window,
the separate 'LAT detection' claim, the retry ladder outside the window fits, curvature labels and gate, and the
trials Monte Carlo of the soft search. No Fermitools needed."""
import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from astropy.io import fits
from astropy.table import Table

from agenticlat import report, soft, spectral, timing
from agenticlat.request import RequestError, load
from test_referee2_fixes import request_file
from test_review_fixes import fake_modules, timing_fixture


class OnsetTests(unittest.TestCase):
    def test_onset_carries_the_catalogue_uncertainty_and_its_window(self):
        with tempfile.TemporaryDirectory() as d:
            out = timing_fixture(d, [0.95] * 5)               # photons at 2, 24, 46, 68, 90 s
            timing.run(dict(event=dict(t0_met=1000.0)), out, n_boot=20)
            on = json.loads((out / 'report' / 'timing.json').read_text())['onset']
        self.assertAlmostEqual(on['first_photon_s'], 2.0)
        self.assertAlmostEqual(on['first_photon_err_s'], 11.0)   # (24 - 2) / 2
        self.assertEqual(on['first_photon_window'], 'W1')
        self.assertAlmostEqual(on['first_photon_P'], 0.95)

    def test_one_photon_has_no_uncertainty(self):
        with tempfile.TemporaryDirectory() as d:
            out = timing_fixture(d, [0.95] + [0.2] * 4)
            timing.run(dict(event=dict(t0_met=1000.0)), out, n_boot=20)
            on = json.loads((out / 'report' / 'timing.json').read_text())['onset']
        self.assertIsNone(on['first_photon_err_s'])


def detection_fixture(folder, ts, probs, tsb=None, name='INT'):
    out = Path(folder)
    (out / 'fits').mkdir(parents=True, exist_ok=True)
    pf = out / f'{name}_prob.fits'
    cols = fits.ColDefs([fits.Column(name='GRB', format='E', array=np.asarray(probs, np.float32))])
    hdu = fits.BinTableHDU.from_columns(cols)
    hdu.name = 'EVENTS'
    fits.HDUList([fits.PrimaryHDU(), hdu]).writeto(pf)
    (out / 'fits' / f'{name}.json').write_text(json.dumps(dict(
        window=name, status='ok', TS=ts, TS_bkg_constrained=tsb, probability_file=str(pf),
        row=dict(tstart_s=0.0, tstop_s=100.0))))
    return out


class DetectionClaimTests(unittest.TestCase):
    def claim(self, ts, probs, tsb=None, an=None):
        with tempfile.TemporaryDirectory() as d:
            return report.detection_claim(detection_fixture(d, ts, probs, tsb), an or {})

    def test_established(self):
        c = self.claim(30.0, [0.95, 0.99, 0.92, 0.5])
        self.assertEqual(c['status'], 'established')
        self.assertEqual(c['n_P_gt_0p9'], 3)
        self.assertEqual(c['window'], 'INT')

    def test_ts_below_25_or_too_few_photons(self):
        self.assertEqual(self.claim(20.0, [0.95] * 5)['status'], 'not established')
        self.assertEqual(self.claim(40.0, [0.95, 0.95, 0.5])['status'], 'not established')

    def test_background_dependence_is_marked(self):
        self.assertTrue(self.claim(30.0, [0.95] * 4, tsb=20.0)['depends_on_background'])

    def test_no_window_is_not_evaluated(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'fits').mkdir()
            self.assertEqual(report.detection_claim(Path(d), {})['status'], 'not evaluated')

    def test_named_window(self):
        with tempfile.TemporaryDirectory() as d:
            out = detection_fixture(d, 50.0, [0.95] * 3, name='GBM')
            c = report.detection_claim(out, dict(detection_window='GBM'))
        self.assertEqual((c['status'], c['window']), ('established', 'GBM'))

    def test_request_refuses_an_unknown_detection_window(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RequestError):
                load(request_file(d, **{'analysis.detection_window': 'NOPE'}))
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(load(request_file(d, **{'analysis.detection_window': 'W1'}))['analysis']['detection_window'], 'W1')


class LadderOptionsTests(unittest.TestCase):
    def test_covar_and_tol_reach_the_fit(self):
        seen = []

        class Like:
            calls = []

            def fit(self, verbosity=0, covar=False, optimizer=None, tol=None):
                seen.append((optimizer, covar, tol))
                self.optObject = types.SimpleNamespace(getRetCode=lambda: 0)
                return 1.0
        with mock.patch.dict(sys.modules, fake_modules()):
            from agenticlat.likelihood import robust_fit
            _, rec = robust_fit(Like(), covar=False, tol=1e-5)
        self.assertEqual(seen, [('Minuit', False, 1e-5)])
        self.assertEqual(rec['optimizer'], 'Minuit')


def par(v, e, bound=False):
    return dict(value=v, error=e, at_bound=bound)


class CurvatureLabelTests(unittest.TestCase):
    def test_preference_wording_and_nominal_sigma(self):
        models = dict(PL=dict(status='ok', logL=-100.0, n_free_grb=2, parameters=dict(Index=par(-2.0, 0.1), N=par(1, 0.1))),
                      PLEC=dict(status='ok', logL=-98.0, n_free_grb=3,
                                parameters=dict(Index=par(-1.5, 0.1), N=par(1, 0.1), Cutoff=par(500, 50))))
        best, why = spectral.choose_model(models)
        self.assertEqual(best, 'PL')                         # TS_curv 4 with one extra parameter: Delta AIC 2, not > 2
        self.assertIn('no valid alternative', why)
        self.assertAlmostEqual(models['PLEC']['TS_curv_nominal_sigma'], 2.0, places=6)    # sqrt(TS) for one extra parameter

    def test_preferred_reason_says_preference(self):
        models = dict(PL=dict(status='ok', logL=-100.0, n_free_grb=2, parameters=dict(Index=par(-2.0, 0.1), N=par(1, 0.1))),
                      PLEC=dict(status='ok', logL=-90.0, n_free_grb=3,
                                parameters=dict(Index=par(-1.5, 0.1), N=par(1, 0.1), Cutoff=par(500, 50))))
        best, why = spectral.choose_model(models)
        self.assertEqual(best, 'PLEC')
        self.assertIn('preference', why)
        self.assertIn('not a detection', why)

    def test_nominal_sigma_edges(self):
        self.assertEqual(spectral._nominal_sigma(-1.0, 1), 0.0)
        self.assertEqual(spectral._nominal_sigma(9.0, 0), 0.0)
        self.assertAlmostEqual(spectral._nominal_sigma(25.0, 1), 5.0, places=6)
        self.assertGreaterEqual(spectral._nominal_sigma(0.1, 2), 0.0)   # small TS never gives a negative sigma

    def test_refit_gate_counts_predicted_source_photons(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / 'fits').mkdir()
            common = dict(status='ok', TS=100.0, workdir=str(out))
            (out / 'fits' / 'A01.json').write_text(json.dumps(dict(common, n_events=40, Npred=8.0)))
            (out / 'fits' / 'A02.json').write_text(json.dumps(dict(common, n_events=16, Npred=15.5)))
            launched = []

            class P:
                def __init__(self, args, **k):
                    launched.append(args[args.index('--window') + 1])
                    (out / 'logs' / f'spectra_{launched[-1]}.log').write_text('done\n')

                def poll(self):
                    return 0
                returncode = 0
            with mock.patch.object(spectral.subprocess, 'Popen', P), mock.patch.object(spectral.time, 'sleep'):
                spectral.run(dict(_path='req.json'), out, jobs=1)
        self.assertEqual(launched, ['A02'])


def lc_rows(indices, errs, t_step=20.0):
    rows = [dict(name='PK', t0=0.0, t1=t_step, status='ok', upper_limit=False, photon_flux=10.0, index=-2.0,
                 index_err=0.1, index_free=True, index_at_bound=False)]
    for k, (x, e) in enumerate(zip(indices, errs), 1):
        rows.append(dict(name=f'B{k}', t0=k * t_step, t1=(k + 1) * t_step, status='ok', upper_limit=False,
                         photon_flux=1.0, index=x, index_err=e, index_free=True, index_at_bound=False))
    return rows


class SoftTrialsTests(unittest.TestCase):
    def test_strong_soft_emission_survives_the_trials(self):
        res = soft.evaluate(lc_rows([-3.6] * 6, [0.15] * 6), n_mc=2000)
        self.assertTrue(res['flagged'])
        self.assertLess(res['trials']['p_value'], 0.01)
        self.assertNotIn('_meas', res['longest_soft_run'])

    def test_marginal_flag_gets_a_large_p_value(self):
        # noisy bins whose best span just passes the local 2-sigma rule
        rng = np.random.default_rng(3)
        idx = list(-2.5 + 0.8 * rng.standard_normal(12))
        res = soft.evaluate(lc_rows(idx, [0.8] * 12), n_mc=2000)
        tr = res['trials']
        self.assertGreater(tr['false_flag_rate_at_null'], 0.0)
        if tr['p_value'] is not None:
            self.assertGreater(tr['p_value'], 0.01)

    def test_mc_can_be_switched_off(self):
        self.assertIsNone(soft.evaluate(lc_rows([-3.6] * 6, [0.15] * 6), n_mc=0)['trials'])


if __name__ == '__main__':
    unittest.main()


from agenticlat import evolution as evo


def gaussian_profile(f_obs, sigma, n=21):
    grid = np.geomspace(max(f_obs - 4 * sigma, f_obs / 30), f_obs + 6 * sigma, n)
    return grid, ((grid - f_obs) / sigma) ** 2


def upper_limit_profile(ul, n=21):
    """Flat at low flux, -2 Delta lnL = 2.71 at the 95% limit, rising above (one-sided Gaussian at zero)."""
    grid = np.geomspace(ul * 1e-3, ul * 3, n)
    s = ul / 1.645
    return grid, (grid / s) ** 2


class ProfileDecayTests(unittest.TestCase):
    def setUp(self):
        self.edges = np.geomspace(10, 2000, 11)
        self.win = list(zip(self.edges[:-1], self.edges[1:]))

    def kernels(self, win):
        rows = (np.array([a for a, _ in win]), np.array([b for _, b in win]), np.ones(len(win)))
        return evo.exposure_kernels(win, [None] * len(win), rows)

    def truth(self, alpha, win=None):
        win = win or self.win
        f = lambda t: 1e-2 * (t / 10.0) ** -alpha
        return np.array([np.mean(f(np.geomspace(a, b, 400))) for a, b in win]), f

    def test_exposure_weighting_reproduces_the_review_example(self):
        # F = t^-2 on [1, 10] observed only during [9, 10]: the observed mean is 1/90, the uniform mean 1/10
        rows = (np.array([1.0, 9.0]), np.array([9.0, 10.0]), np.array([0.0, 1.0]))
        (T, Q, D), = evo.exposure_kernels([(1.0, 10.0)], [None], rows)
        self.assertAlmostEqual(np.sum(Q * T ** -2.0) / D, 1 / 90, places=4)

    def test_recovers_a_power_law(self):
        fobs, _ = self.truth(1.4)
        profs = [evo.Profile(*gaussian_profile(f, 0.1 * f)) for f in fobs]
        res = evo.fit_decay_profile(self.win, self.kernels(self.win), profs, len(fobs))
        self.assertTrue(res['PL']['converged'])
        self.assertAlmostEqual(res['PL']['alpha'], 1.4, delta=0.03)
        self.assertGreater(res['PL']['alpha_err'], 0)
        self.assertEqual(res['preferred'], 'PL')

    def test_an_upper_limit_below_the_extrapolation_steepens_the_decay(self):
        fobs, _ = self.truth(1.2)
        det = [evo.Profile(*gaussian_profile(f, 0.15 * f)) for f in fobs[:7]]
        win = self.win[:7]
        free = evo.fit_decay_profile(win, self.kernels(win), det, 7)
        late = (3000.0, 6000.0)
        f_ext = 1e-2 * (np.sqrt(late[0] * late[1]) / 10.0) ** -1.2
        win2 = win + [late]
        res = evo.fit_decay_profile(win2, self.kernels(win2), det + [evo.Profile(*upper_limit_profile(0.1 * f_ext))], 7)
        self.assertEqual(res['n_upper_limits'], 1)
        self.assertGreater(res['PL']['alpha'], free['PL']['alpha'] + 0.05)

    def test_prefers_a_clear_break(self):
        tb = 150.0
        f = lambda t: 1e-2 * np.where(t < tb, (t / tb) ** -3.0, (t / tb) ** -1.2)
        fobs = np.array([np.mean(f(np.geomspace(a, b, 400))) for a, b in self.win])
        profs = [evo.Profile(*gaussian_profile(x, 0.05 * x)) for x in fobs]
        res = evo.fit_decay_profile(self.win, self.kernels(self.win), profs, len(fobs))
        self.assertEqual(res['preferred'], 'BPL')
        self.assertAlmostEqual(res['BPL']['alpha2'], 1.2, delta=0.1)
        self.assertGreater(res['delta_AIC_PL_minus_BPL'], 10)

    def test_profile_extrapolation(self):
        p = evo.Profile(*upper_limit_profile(1e-3))
        self.assertLess(abs(p(1e-9) - p(1e-6)), 1e-6)     # flat below the grid for a limit
        self.assertGreater(p(1e-1), p(3e-3))               # rising above it
        g = evo.Profile(*gaussian_profile(1e-3, 1e-4))
        self.assertGreater(g(1e-6), g(2e-4))               # a detection rises towards low flux


class VerifyCopyTests(unittest.TestCase):
    def test_a_copied_run_is_verified_on_its_own_files(self):
        import shutil
        from agenticlat import verify
        from agenticlat.util import sha256
        with tempfile.TemporaryDirectory() as d:
            a = Path(d) / 'orig'
            (a / 'report').mkdir(parents=True)
            f = a / 'report' / 'lightcurve.ecsv'
            f.write_text('flux 1.0\n')
            (a / 'summary.json').write_text(json.dumps(dict(run_status='complete', event='X', out_dir=str(a),
                                                            products=[dict(path=str(f), sha256=sha256(f))])))
            b = Path(d) / 'copy'
            shutil.copytree(a, b)
            self.assertEqual(verify.run(b), 0)
            (b / 'report' / 'lightcurve.ecsv').write_text('flux 1.5\n')     # tamper with the copy only
            self.assertEqual(verify.run(b), 1)
            self.assertEqual(verify.run(a), 0)

    def test_old_summaries_without_out_dir(self):
        from agenticlat import verify
        self.assertEqual(verify._original_out([dict(path='/x/runs/A/report/f.ecsv')]), '/x/runs/A')
        self.assertEqual(verify._original_out([dict(path='/x/runs/A/fits/W1.json')]), '/x/runs/A')


class NoFreeParameterTests(unittest.TestCase):
    def test_a_model_without_free_parameters_is_evaluated_not_fitted(self):
        class Like:
            def sourceNames(self):
                return ['GalacticTemplate', 'IsotropicTemplate']

            def freePars(self, name):
                return []

            def __call__(self):
                return 123.5

            def fit(self, **k):
                raise AssertionError('Minuit must not be called without free parameters (it segfaults)')
        with mock.patch.dict(sys.modules, fake_modules()):
            from agenticlat.likelihood import robust_fit
            neg, rec = robust_fit(Like(), covar=False)
        self.assertEqual(neg, 123.5)
        self.assertEqual(rec['optimizer'], 'none (no free parameters)')

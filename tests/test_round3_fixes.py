"""Fixes from the third-round review (4 Dec 2026; notes/REVIEW3_round3_adjudication.md). No Fermitools needed."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from agenticlat import evolution as E                                       # noqa: E402
from agenticlat.likelihood import _profile_grid, _profile_record            # noqa: E402
from agenticlat.timing import timing_origin                                 # noqa: E402

N, A, B = 120, 1.0e4, 5.0                       # a Poisson window: counts, exposure, fixed background counts
FH, SIG = (N - B) / A, np.sqrt(N) / A


def poisson_d2(F):
    mu = F * A + B
    return 2 * (mu - N - N * np.log(mu / N))


def poisson_profile():
    g = _profile_grid(FH, SIG, 1.0, False)
    y = np.array([poisson_d2(F) for F in g])
    m = y.min()
    return g, y - m, poisson_d2(0.0) - m


class ProfileGridTests(unittest.TestCase):
    def test_detection_grid_spans_f_over_30_to_8_sigma_and_holds_the_best_flux(self):
        g = _profile_grid(FH, SIG, 1.0, False)
        self.assertAlmostEqual(g.min(), FH / 30)
        self.assertAlmostEqual(g.max(), FH + 8 * SIG)
        self.assertIn(FH, g)
        self.assertGreaterEqual(len(g), 22)

    def test_upper_limit_grid_unchanged_in_form(self):
        g = _profile_grid(1e-6, 5e-7, 1e5, True)
        self.assertAlmostEqual(g.max() / g.min(), 3e3)


class ProfileRecordTests(unittest.TestCase):
    def setUp(self):
        self.g = np.linspace(0.5, 1.5, 21)
        self.v = 100 + 0.5 * ((self.g - 1.0) / 0.1) ** 2              # -lnL, minimum at 1.0

    def test_good_profile_records_zero_flux_value(self):
        r = _profile_record(self.g, self.v, 1.0, None, {}, neglog_best=100.0, ts=400.0)
        self.assertEqual(r['status'], 'ok')
        self.assertAlmostEqual(r['d2_at_zero_flux'], 400.0)
        self.assertNotIn('warning', r)

    def test_lower_minimum_than_the_fit_is_flagged(self):
        r = _profile_record(self.g, self.v, 1.0, None, {}, neglog_best=100.5, ts=400.0)
        self.assertIn('lower minimum', r['warning'])
        self.assertAlmostEqual(r['d2_at_zero_flux'], 401.0)

    def test_too_many_failed_points_refused(self):
        v = self.v.copy()
        v[:6] = np.nan
        self.assertEqual(_profile_record(self.g, v, 1.0, None, {})['status'], 'failed')

    def test_review_mock_18_of_21_failed_is_refused(self):
        v = self.v.copy()
        v[:18] = np.nan
        self.assertEqual(_profile_record(self.g, v, 1.0, None, {})['status'], 'failed')

    def test_failed_best_flux_point_refused(self):
        v = self.v.copy()
        v[10] = np.nan
        r = _profile_record(self.g, v, 1.0, None, {})
        self.assertEqual(r['status'], 'failed')
        self.assertIn('best flux', r['reason'])

    def test_minimum_on_the_edge_refused_for_a_detection_but_allowed_low_for_an_upper_limit(self):
        v = 100 + 0.5 * ((self.g - 0.4) / 0.1) ** 2                   # minimum below the grid
        self.assertEqual(_profile_record(self.g, v, 1.0, None, {})['status'], 'failed')
        self.assertEqual(_profile_record(self.g, v, 1.0, -2.0, {})['status'], 'ok')
        v = 100 + 0.5 * ((self.g - 1.7) / 0.1) ** 2                   # minimum above the grid
        self.assertEqual(_profile_record(self.g, v, 1.0, -2.0, {})['status'], 'failed')


class ProfileTailTests(unittest.TestCase):
    def test_inside_the_grid_unchanged(self):
        g, y, z = poisson_profile()
        pr = E.Profile(g, y, z)
        for F, yy in zip(g, y):
            self.assertAlmostEqual(pr(F), yy, places=9)
        self.assertEqual(pr.outside, 0)

    def test_lower_tail_reaches_the_zero_flux_value_and_follows_poisson(self):
        g, y, z = poisson_profile()
        pr = E.Profile(g, y, z)
        self.assertTrue(pr.lo_kind.startswith('parabola'))
        self.assertAlmostEqual(pr(0.0), z, places=6)
        m = min(poisson_d2(F) for F in g)
        for F in (FH / 40, FH / 60):
            true = poisson_d2(F) - m
            self.assertLess(abs(pr(F) - true) / true, 0.02)
        xs = np.linspace(0, g.min(), 50)
        vals = [pr(F) for F in xs]
        self.assertTrue(np.all(np.diff(vals) <= 1e-9))                 # falls monotonically towards the grid
        self.assertGreater(pr.outside, 0)

    def test_upper_tail_is_a_rising_parabola_close_to_poisson_near_the_grid(self):
        g, y, z = poisson_profile()
        pr = E.Profile(g, y, z)
        m = min(poisson_d2(F) for F in g)
        F = FH + 10 * SIG
        self.assertLess(abs(pr(F) - (poisson_d2(F) - m)) / (poisson_d2(F) - m), 0.05)
        self.assertGreater(pr(FH + 12 * SIG), pr(FH + 10 * SIG))

    def test_without_a_zero_flux_value_the_old_line_is_used_and_named(self):
        g, y, _ = poisson_profile()
        pr = E.Profile(g, y)
        self.assertIn('no zero-flux value', pr.lo_kind)


class IntervalSearchTests(unittest.TestCase):
    def test_lower_minimum_raised_with_its_position(self):
        S = lambda p: (p[0] - 1) ** 2 + (p[1] - 2) ** 2 - (5.0 if p[0] > 1.5 else 0.0)
        with self.assertRaises(E.LowerMinimum) as cm:
            E._lr_bound(S, np.array([1.0, 2.0]), 0, 0.0, +1, 0.3)
        self.assertGreater(cm.exception.z[0], 1.5)

    def test_failed_inner_fit_gives_an_open_bound_with_a_note(self):
        S = lambda p: (p[0] - 1) ** 2 + (np.nan if p[0] > 1.2 else (p[1] - 2) ** 2)
        notes = []
        self.assertIsNone(E._lr_bound(S, np.array([1.0, 2.0]), 0, 0.0, +1, 0.3, notes=notes))
        self.assertTrue(any('inner fit failed' in n for n in notes))

    def test_clean_bound(self):
        S = lambda p: ((p[0] - 1) / 0.5) ** 2 + (p[1] - 2) ** 2
        b = E._lr_bound(S, np.array([1.0, 2.0]), 0, 0.0, +1, 0.1)
        self.assertAlmostEqual(b, 1.5, places=3)

    def test_formatting_of_an_open_interval(self):
        self.assertEqual(E._pm(None), 'open')
        self.assertEqual(E._pm(float('nan')), 'open')
        self.assertEqual(E._pm(0.123), '0.12')


class DecayFitDiagnosticsTests(unittest.TestCase):
    def _setup(self, alpha=1.5, grid_scale=1.0):
        win = [(10.0 * 1.5 ** k, 10.0 * 1.5 ** (k + 1)) for k in range(8)]
        kern = E.exposure_kernels(win, [None] * len(win),
                                  (np.array([w[0] for w in win]), np.array([w[1] for w in win]), np.ones(len(win))))
        tref = np.sqrt(win[0][0] * win[-1][1])
        profs = []
        for (T, q, D) in kern:
            F = float(np.sum(q * 1e-3 * (T / tref) ** -alpha) / D)
            g = np.linspace(F * (1 - 0.3 * grid_scale), F * (1 + 0.3 * grid_scale), 21)
            profs.append(E.Profile(g, ((g - F) / (0.05 * F)) ** 2, (F / (0.05 * F)) ** 2))
        return win, kern, profs

    def test_true_model_stays_inside_the_grids(self):
        win, kern, profs = self._setup()
        r = E.fit_decay_profile(win, kern, profs, n_detected=8, errors=True)
        self.assertAlmostEqual(r['PL']['alpha'], 1.5, places=2)
        self.assertEqual([o for o in r['outside_grid'] if o['model'] == 'PL'], [])
        self.assertIn('interval_notes', r['PL'])

    def test_a_model_outside_a_grid_is_reported(self):
        win, kern, profs = self._setup(grid_scale=0.05)               # very narrow grids
        r = E.fit_decay_profile(win, kern, profs, n_detected=8, errors=False)
        self.assertIsInstance(r['outside_grid'], list)
        for o in r['outside_grid']:
            self.assertIn(o['side'], ('below', 'above'))


class WeightingIndexTests(unittest.TestCase):
    def test_free_profile_at_a_bound_keeps_its_fitted_index(self):
        self.assertEqual(E.weighting_index({'index': 'free'}, -5.9985, -2.0), -5.9985)   # Banerjee S1_09 case

    def test_fixed_profile_uses_the_upper_limit_index(self):
        self.assertEqual(E.weighting_index({'index': 'fixed at -2 (as for the upper limit)'}, -3.1, -2.0), -2.0)


class TimingOriginTests(unittest.TestCase):
    def test_decay_origin_never_moves_the_timing_origin(self):
        req = dict(event=dict(t0_met=100.0), evolution=dict(t0_met=102.0, t0_source='decay'))
        self.assertEqual(timing_origin(req), (100.0, 'event.t0_met'))

    def test_review_mock_changing_only_the_decay_origin(self):
        a = dict(event=dict(t0_met=0.0), evolution=dict(t0_met=0.0))
        b = dict(event=dict(t0_met=0.0), evolution=dict(t0_met=2.0))
        self.assertEqual(timing_origin(a), timing_origin(b))

    def test_trigger_time_wins_over_t0(self):
        req = dict(event=dict(t0_met=100.0, trigger_met=100.958, trigger_source='GBM TRIGTIME'),
                   evolution=dict(t0_met=100.958))
        self.assertEqual(timing_origin(req), (100.958, 'GBM TRIGTIME'))


class DetectionCitationTests(unittest.TestCase):
    def test_rule_cites_2flgc_sect_3_3(self):
        from agenticlat.report import detection_claim
        with tempfile.TemporaryDirectory() as d:
            r = detection_claim(Path(d), {})
        self.assertIn('Sect. 3.3', r['rule'])
        self.assertNotIn('Sect. 3.2', r['rule'])


if __name__ == '__main__':
    unittest.main()


def _curvsims():
    import importlib.util
    spec = importlib.util.spec_from_file_location('curvature_sims', Path(__file__).resolve().parents[1] / 'hpc' /
                                                  'curvature_sims.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class SimulationCollectorTests(unittest.TestCase):
    """3rd review, findings 6 and 8 (the review's mocks): mixed configurations, NaN, failures, duplicate seeds."""

    def _run(self, d):
        run = Path(d) / 'run'
        (run / 'fits').mkdir(parents=True)
        par = lambda v: dict(value=v)
        (run / 'fits' / 'INT_spectra.json').write_text(json.dumps(dict(models=dict(
            PL=dict(parameters=dict(Index=par(-3.25))), PLEC=dict(TS_curv=4.1),
            BPL=dict(TS_curv=4.4, parameters=dict(Index1=par(-3.1), Index2=par(-3.8)))))))
        return run

    def _sim(self, out, seed, ts, null='steady', edisp=True, status='ok', bkg='all_weighted', shift=0.15):
        par = lambda v: dict(value=v)
        rec = dict(seed=seed, window='INT', count_scale=0.95, irf='X', exposure='direct', null_kind=null, edisp=edisp,
                   bkg=bkg, index_shift=shift, TS_curv_PLEC=ts, TS_curv_BPL=1.0, preferred='PL', n_burst_sim=700,
                   Npred_real=707, null='mock',
                   models=dict(PL=dict(status='ok', parameters=dict(Index=par(-3.3))), PLEC=dict(status=status),
                               BPL=dict(status='ok', parameters=dict(Index1=par(-3.5), Index2=par(-3.0)))))
        (out / f'sim_{seed:04d}.json').write_text(json.dumps(rec))

    def test_mixed_configurations_refused(self):
        cs = _curvsims()
        with tempfile.TemporaryDirectory() as d:
            run, out = self._run(d), Path(d) / 'sims'
            out.mkdir()
            self._sim(out, 0, 0.1)
            self._sim(out, 1, 0.2, null='evolving', edisp=False)
            with self.assertRaises(SystemExit):
                cs.collect(run, 'INT', out)

    def test_old_and_new_background_refused_together(self):
        cs = _curvsims()
        with tempfile.TemporaryDirectory() as d:
            run, out = self._run(d), Path(d) / 'sims'
            out.mkdir()
            self._sim(out, 0, 0.1)
            self._sim(out, 1, 0.2, bkg='pool_p_lt_0.5')
            with self.assertRaises(SystemExit):
                cs.collect(run, 'INT', out)

    def test_nan_and_failed_fits_counted_not_valid(self):
        cs = _curvsims()
        with tempfile.TemporaryDirectory() as d:
            run, out = self._run(d), Path(d) / 'sims'
            out.mkdir()
            self._sim(out, 0, 0.1)
            self._sim(out, 1, float('nan'))
            self._sim(out, 2, None, status='failed')
            self._sim(out, 3, 5.0)
            r = cs.collect(run, 'INT', out)
            self.assertEqual(r['PLEC']['n_valid'], 2)
            self.assertEqual(r['PLEC']['n_failed'], 2)
            self.assertEqual(r['PLEC']['n_exceed'], 1)
            self.assertAlmostEqual(r['PLEC']['p_value_failures_as_exceedances'], (1 + 2 + 1) / 5)
            self.assertTrue(all(np.isfinite(v) for v in r['PLEC']['quantiles'].values()))

    def test_duplicate_seeds_refused(self):
        cs = _curvsims()
        with tempfile.TemporaryDirectory() as d:
            run, out = self._run(d), Path(d) / 'sims'
            out.mkdir()
            self._sim(out, 0, 0.1)
            rec = json.loads((out / 'sim_0000.json').read_text())
            (out / 'sim_0099.json').write_text(json.dumps(rec))
            with self.assertRaises(SystemExit):
                cs.collect(run, 'INT', out)

    def test_zero_exceedances_upper_limit(self):
        cs = _curvsims()
        self.assertAlmostEqual(cs._tail_upper95(0, 100), 0.0295, places=4)


class V5ProfileFixTests(unittest.TestCase):
    """Found in the v5 reruns (4 Dec 2026): a grid holding the best flux twice crashed the decay fit; profiles that
    did not return to the window fit's -lnL at the best flux distorted it."""

    def test_symmetric_grid_has_the_best_flux_once_and_strictly_increasing(self):
        F, s = 0.0148, 0.0011                       # F - 4 sigma > F/3: core symmetric, midpoint = F up to rounding
        g = _profile_grid(F, s, 1.0, False)
        self.assertTrue(np.all(np.diff(np.log(g)) > 0))
        self.assertEqual(int(np.sum(np.isclose(g, F, rtol=1e-12, atol=0))), 1)

    def test_profile_accepts_near_identical_fluxes(self):
        f = np.array([1.0, 2.0, 2.0 * (1 + 1e-15), 3.0, 4.0])
        y = (f - 2.0) ** 2
        pr = E.Profile(f, y, 9.0)
        self.assertAlmostEqual(pr(2.0), 0.0)

    def test_profile_not_reaching_the_fit_at_the_best_flux_is_refused(self):
        g = np.linspace(0.5, 1.5, 21)
        v = 100 + 0.5 * ((g - 1.0) / 0.1) ** 2
        v[10] += 0.2                                 # refit at the best flux stuck 0.2 above the fit
        r = _profile_record(g, v, 1.0, None, {}, neglog_best=100.0, ts=400.0)
        self.assertEqual(r['status'], 'failed')
        self.assertIn('does not reach', r['reason'])
        r = _profile_record(g, v, 1.0, -2.0, {}, neglog_best=100.0, ts=400.0)   # upper-limit profile: not checked
        self.assertEqual(r['status'], 'ok')


class V3ReviewFixTests(unittest.TestCase):
    """Fixes after the v3 paper review (5 Dec 2026): profile-likelihood upper limits (2FLGC Sect. 3.6), comparison
    medians without upper-limit windows."""

    def test_profile_upper_limit_gaussian_and_boundary(self):
        from agenticlat.likelihood import profile_upper_limit
        g = np.geomspace(1e-7, 1e-4, 41)
        F0, s = 2e-5, 1e-5
        y = ((g - F0) / s) ** 2
        self.assertAlmostEqual(profile_upper_limit(dict(flux=list(g), dloglike2=list(y - y.min()))) / (F0 + 1.6449 * s),
                               1.0, delta=0.005)
        y2 = (g / s) ** 2
        self.assertAlmostEqual(profile_upper_limit(dict(flux=list(g), dloglike2=list(y2 - y2.min()))) / (1.6449 * s),
                               1.0, delta=0.005)
        self.assertIsNone(profile_upper_limit(dict(flux=list(g[:5]), dloglike2=list((g[:5] / 1e-3) ** 2))))

    def test_comparison_medians_exclude_upper_limits_and_give_denominators(self):
        from agenticlat.report import _comparison_block
        rows = [dict(TS_ratio=1.0, flux_ratio=r, index_free=True, index_diff_sigma=0.1, agent_upper_limit=False,
                     ref_upper_limit=False) for r in (0.9999664704910427, 1.0060228316222133, 1.0010695193598584,
                                                      1.0022235610337549, 0.9969153735666932)]
        rows.append(dict(TS_ratio=1.37, flux_ratio=2.061895827617578, index_free=False, index_diff_sigma=float('nan'),
                         agent_upper_limit=False, ref_upper_limit=True))    # a real case: upper limit in the reference
        c = _comparison_block({'label': 'ref'}, rows)
        self.assertEqual((c['n_matched'], c['n_TS'], c['n_flux'], c['n_flux_excluded_upper_limit']), (6, 6, 5, 1))
        self.assertAlmostEqual(c['median_flux_ratio'], 1.00107, places=5)
        self.assertEqual(c['n_index'], 5)

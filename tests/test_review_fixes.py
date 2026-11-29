"""Regressions for the major findings of the 29 Nov external review (model validity, timing, soft continuity,
good-time averaging, multi-file FT1 coverage, extended templates). None needs the Fermitools."""
import json
import math
import tempfile
import unittest
from pathlib import Path

import numpy as np
from astropy.table import Table

from agenticlat import soft, timing
from agenticlat.data import ft1_coverage
from agenticlat.evolution import _avg, fit_decay, good_pieces
from agenticlat.prepare import designation_position
from agenticlat.spectral import choose_model


def par(v, e, bound=False):
    return dict(value=v, error=e, at_bound=bound)


class ModelChoiceTests(unittest.TestCase):
    def test_all_models_failed_gives_no_preference(self):
        models = {k: dict(status='failed', error='x') for k in ('PL', 'PLEC', 'BPL')}
        best, why = choose_model(models)
        self.assertIsNone(best)

    def test_alternative_with_nan_errors_is_not_preferred(self):
        models = dict(PL=dict(status='ok', logL=-100.0, n_free_grb=2, parameters=dict(Index=par(-2.0, 0.1), N=par(1, 0.1))),
                      PLEC=dict(status='ok', logL=-80.0, n_free_grb=3,
                                parameters=dict(Index=par(-1.5, float('nan')), N=par(1, 0.1), Cutoff=par(500, 50))))
        best, _ = choose_model(models)
        self.assertEqual(best, 'PL')
        self.assertFalse(models['PLEC']['valid'])

    def test_valid_better_alternative_is_preferred(self):
        models = dict(PL=dict(status='ok', logL=-100.0, n_free_grb=2, parameters=dict(Index=par(-2.0, 0.1), N=par(1, 0.1))),
                      PLEC=dict(status='ok', logL=-90.0, n_free_grb=3,
                                parameters=dict(Index=par(-1.5, 0.1), N=par(1, 0.1), Cutoff=par(500, 50))))
        best, _ = choose_model(models)
        self.assertEqual(best, 'PLEC')
        self.assertAlmostEqual(models['PLEC']['delta_AIC_vs_PL'], 18.0)

    def test_invalid_pl_baseline_gives_no_preference(self):
        models = dict(PL=dict(status='ok', logL=-100.0, n_free_grb=2, parameters=dict(Index=par(-5.0, 0.1, bound=True), N=par(1, 0.1))))
        self.assertIsNone(choose_model(models)[0])


def timing_fixture(folder, probs, t0w=1000.0):
    out = Path(folder)
    (out / 'report').mkdir()
    (out / 'fits').mkdir()
    n = len(probs)
    t = np.linspace(2.0, 90.0, n)
    Table(dict(t=t, P_GRB=np.asarray(probs, float), energy_MeV=np.full(n, 300.0), window=['W1'] * n)).write(
        out / 'report' / 'photons.ecsv')
    (out / 'fits' / 'W1.json').write_text(json.dumps(dict(window='W1', status='ok', source_response_cm2_s=8000.0,
                                                          good_time_s=100.0, row=dict(tstop_s=100.0))))
    return out


class TimingTests(unittest.TestCase):
    def test_no_high_probability_photon_does_not_crash(self):
        with tempfile.TemporaryDirectory() as d:
            out = timing_fixture(d, [0.3] * 20)
            req = dict(event=dict(t0_met=1000.0))
            self.assertEqual(timing.run(req, out, n_boot=20), 0)
            res = json.loads((out / 'report' / 'timing.json').read_text())
            self.assertIsNone(res['onset']['first_photon_s'])
            self.assertTrue(res['onset']['status'].startswith('unavailable'))

    def test_decay_origin_does_not_change_the_duration(self):
        with tempfile.TemporaryDirectory() as d:
            out = timing_fixture(d, [0.95] * 40)
            base = dict(event=dict(t0_met=1000.0, trigger_met=1000.0))
            timing.run(dict(base, evolution=dict(t0_met=1000.0)), out, n_boot=20)
            a = json.loads((out / 'report' / 'timing.json').read_text())
            timing.run(dict(base, evolution=dict(t0_met=1010.0)), out, n_boot=20)
            b = json.loads((out / 'report' / 'timing.json').read_text())
            self.assertEqual(a['counts']['T90'], b['counts']['T90'])
            self.assertEqual(a['T0_source'], 'event.trigger_met')


class SoftContinuityTests(unittest.TestCase):
    @staticmethod
    def mk(t0, t1, index, ul=False, flux=1e-5):
        return dict(name=f'b{t0}', t0=t0, t1=t1, status='ok', upper_limit=ul, photon_flux=flux, index=index,
                    index_err=0.2, index_free=True, index_at_bound=False)

    def test_separated_short_soft_bins_are_not_long_soft_emission(self):
        rows = [self.mk(0, 1, -2.0, flux=1e-3), self.mk(1, 2, -3.5), self.mk(2, 1000, -2.0, ul=True),
                self.mk(1000, 1001, -3.5), self.mk(1001, 2000, -2.0, ul=True), self.mk(2000, 2001, -3.5)]
        r = soft.evaluate(rows)
        self.assertIsNone(r['flagged'])
        self.assertEqual(r['status'], 'not tested')

    def test_trailing_upper_limit_does_not_extend_a_span(self):
        rows = [self.mk(0, 10, -2.6, flux=1e-3), self.mk(10, 20, -3.4), self.mk(20, 30, -3.4),
                self.mk(30, 100, -3.0, ul=True)]
        self.assertEqual(soft.evaluate(rows)['status'], 'not tested')

    def test_continuous_soft_tail_is_flagged(self):
        rows = [self.mk(0, 10, -2.6, flux=1e-3)] + [self.mk(10 + 10 * i, 20 + 10 * i, -3.4) for i in range(6)]
        r = soft.evaluate(rows)
        self.assertTrue(r['flagged'])
        self.assertAlmostEqual(r['longest_soft_run']['measured_coverage'], 1.0)


class GoodTimeAverageTests(unittest.TestCase):
    def test_average_excludes_gaps(self):
        f = lambda t: 1.0 / t
        whole = _avg(f, 1.0, 100.0)
        gti_only = _avg(f, 1.0, 100.0, good_pieces([(1.0, 100.0)], [(1.0, 10.0)])[0])
        self.assertAlmostEqual(whole, math.log(100.0) / 99.0, places=4)
        self.assertAlmostEqual(gti_only, math.log(10.0) / 9.0, places=4)

    def test_window_outside_gti_falls_back_to_whole_window(self):
        self.assertEqual(good_pieces([(50.0, 60.0)], [(1.0, 10.0)]), [None])

    def test_fit_recovers_slope_with_gaps(self):
        win = [(10 * 1.5 ** i, 10 * 1.5 ** (i + 1)) for i in range(8)]
        gti = [(5.0, 30.0), (40.0, 200.0)]
        pcs = good_pieces(win, gti)
        model = lambda t: 1e-3 * (t / 10.0) ** -1.3
        flux = np.array([_avg(model, a, b, pc) for (a, b), pc in zip(win, pcs)])
        r = fit_decay(win, flux, 0.05 * flux, gti=gti)
        self.assertAlmostEqual(r['PL']['alpha'], 1.3, places=3)


class AdequacyTests(unittest.TestCase):
    def test_adequacy_is_reported_separately_from_preference(self):
        win = [(10 * 1.5 ** i, 10 * 1.5 ** (i + 1)) for i in range(5)]
        model = lambda t: 1e-3 * (t / 10.0) ** -1.3
        flux = np.array([_avg(model, a, b) for a, b in win]) * np.array([1.3, 0.75, 1.25, 0.8, 1.2])
        r = fit_decay(win, flux, 0.05 * flux)
        a = r['adequacy']
        self.assertEqual(r['preferred'], 'PL')
        self.assertEqual(a['dof'], 3)
        self.assertTrue(a['poor_fit'])           # 20-30% scatter on 5% errors
        self.assertIn('not adequacy', a['note'])


class Ft1CoverageTests(unittest.TestCase):
    def test_adjacent_files_cover_together(self):
        f = ft1_coverage([(0.0, 50.0, 'a'), (50.0, 120.0, 'b')], [np.array([1.0, 2.0]), np.array([60.0])], 0.0, 100.0)
        self.assertEqual(f[0][0], 'ok')
        self.assertFalse(any(x[0] == 'refuse' for x in f))

    def test_gap_between_files_is_refused(self):
        f = ft1_coverage([(0.0, 40.0, 'a'), (50.0, 120.0, 'b')], [np.array([1.0]), np.array([60.0])], 0.0, 100.0)
        self.assertTrue(any(x[0] == 'refuse' and '40.0-50.0' in x[2] for x in f))

    def test_shared_events_are_refused(self):
        f = ft1_coverage([(0.0, 60.0, 'a'), (50.0, 120.0, 'b')], [np.array([1.0, 55.0]), np.array([55.0, 70.0])],
                         0.0, 100.0)
        self.assertTrue(any(x[1] == 'ft1 duplicates' for x in f))


class ExtendedTemplateTests(unittest.TestCase):
    def test_designation_position(self):
        ra, dec = designation_position('4FGL J0531.8-6639e')
        self.assertAlmostEqual(ra, 82.95, places=2)
        self.assertAlmostEqual(dec, -66.65, places=2)
        self.assertIsNone(designation_position('Vela X'))


class NullFitTests(unittest.TestCase):
    """explicit_ts with mocked pyLikelihood objects: a null fit whose optimizer always fails is reported as not
    converged (pyLikelihood's own Ts would still return a TS)."""

    def run_ts(self, fail):
        import sys
        import types
        from unittest import mock

        class Par:
            def __init__(self, n, v):
                self.n, self.v = n, v
            def getName(self): return self.n
            def getValue(self): return self.v
            def getBounds(self): return (0.1, 10.0)

        class LogLike:
            def __init__(self): self.deleted = False
            def syncParams(self): pass
            def getFreeParamValues(self, v): v.extend([1.0, 1.0, 1.0])
            def setFreeParamValues(self, v): pass
            def value(self): return -110.0 if self.deleted else -100.0
            def deleteSource(self, n): self.deleted = True; return 'src'
            def addSource(self, s): self.deleted = False

        class Opt:
            def find_min(self, verb, tol):
                if fail:
                    raise RuntimeError('Minuit abnormal termination')
            def getRetCode(self): return 0

        class Like:
            optimizer, tol = 'Minuit', 1e-3
            def __init__(self): self.logLike = LogLike()
            def getExtraSourceAttributes(self): return {}
            def freePars(self, n): return [Par('Integral', 1.0)] if n == 'GRB' else [Par('Normalization', 10.0)]
            def sourceNames(self): return ['GRB', 'IsotropicTemplate'] if not self.logLike.deleted else ['IsotropicTemplate']

        fake = types.SimpleNamespace(DoubleVector=list,
                                     OptimizerFactory_instance=lambda: types.SimpleNamespace(create=lambda o, l: Opt()))
        mods = {'pyLikelihood': fake,
                'LikelihoodState': types.SimpleNamespace(LikelihoodState=lambda like: types.SimpleNamespace(restore=lambda: None)),
                'SrcModel': types.SimpleNamespace(SourceModel=lambda ll: {})}
        with mock.patch.dict(sys.modules, mods):
            from agenticlat.likelihood import explicit_ts
            return explicit_ts(Like(), 'GRB')

    def test_failed_null_fit_is_not_converged(self):
        ts, rec = self.run_ts(fail=True)
        self.assertEqual(rec['status'], 'not converged')
        self.assertEqual(rec['attempts'], 3)
        self.assertEqual(len(rec['errors']), 3)

    def test_converged_null_fit_gives_ts_and_bound_diagnostic(self):
        ts, rec = self.run_ts(fail=False)
        self.assertEqual(rec['status'], 'ok')
        self.assertAlmostEqual(ts, 20.0)
        self.assertEqual(rec['nuisance_at_bound'], ['IsotropicTemplate.Normalization'])


if __name__ == '__main__':
    unittest.main()

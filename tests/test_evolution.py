"""Analytic injections, independent of the fitter's numerical integration."""
import unittest

import numpy as np

from agenticlat.evolution import fit_decay


def integral(a, b, alpha, reference):
    return reference ** alpha * (b ** (1 - alpha) - a ** (1 - alpha)) / (1 - alpha)


class DecayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        edges = np.geomspace(8., 400., 11)
        cls.windows = list(zip(edges[:-1], edges[1:]))
        cls.truth_pl = np.array([1e-5 * integral(a, b, 1.5, 40) / (b - a) for a, b in cls.windows])
        broken = []
        for a, b in cls.windows:
            value = 0.
            if a < 40:
                value += integral(a, min(b, 40), 4., 40)
            if b > 40:
                value += integral(max(a, 40), b, 1.5, 40)
            broken.append(1e-5 * value / (b - a))
        cls.truth_bpl = np.array(broken)

    def assert_recovered(self, result, key, truth):
        error = result[key + '_err']
        self.assertTrue(np.isfinite(error) and error > 0, (key, error))
        self.assertLess(abs(result[key] - truth), 3 * error, (key, result[key], truth, error))

    def test_power_law_inject_recover(self):
        errors = 0.1 * self.truth_pl
        flux = self.truth_pl + np.random.default_rng(42).normal(size=10) * errors
        result = fit_decay(self.windows, flux, errors)
        self.assert_recovered(result['PL'], 'alpha', 1.5)
        if result['preferred'] == 'BPL':
            self.assert_recovered(result['BPL'], 'alpha1', 1.5)
            self.assert_recovered(result['BPL'], 'alpha2', 1.5)
        else:
            self.assertLessEqual(result['delta_AIC_PL_minus_BPL'], 2)

    def test_broken_power_law_inject_recover(self):
        errors = 0.1 * self.truth_bpl
        flux = self.truth_bpl + np.random.default_rng(42).normal(size=10) * errors
        result = fit_decay(self.windows, flux, errors)
        for key, truth in (('alpha1', 4.), ('alpha2', 1.5), ('t_break', 40.)):
            self.assert_recovered(result['BPL'], key, truth)
        self.assertEqual(result['preferred'], 'BPL')
        self.assertGreater(result['delta_AIC_PL_minus_BPL'], 2)

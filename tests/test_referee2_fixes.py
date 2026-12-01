"""Regression tests for the second referee report (pasted 1 Dec 2026): items 1.3 (fit identity), 1.8 (decay-fit
convergence) and 1.12 (runtime request validation). No Fermitools needed."""
import argparse
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

from agenticlat import cli, evolution, likelihood, util
from agenticlat.data import diffuse_templates
from agenticlat.request import RequestError, load


def request_file(folder, **changes):
    """A minimal valid request; `changes` maps 'block.key' to a new value."""
    folder = Path(folder)
    (folder / 'ft1.fits').write_text('x')
    (folder / 'ft2.fits').write_text('x')
    r = dict(event=dict(name='GRB TEST', t0_met=1.0e8, ra_deg=10.0, dec_deg=20.0),
             data=dict(ft1='ft1.fits', ft2='ft2.fits'),
             analysis=dict(windows=[dict(name='W1', t0=0.0, t1=10.0)]))
    for k, v in changes.items():
        block, key = k.split('.', 1)
        r.setdefault(block, {})[key] = v
    p = folder / 'req.json'
    p.write_text(json.dumps(r))
    return p


class IdentityTests(unittest.TestCase):
    def setUp(self):
        self.row = dict(bin=1, name='W1', tstart_s=0.0, tstop_s=10.0, n_events=5, good_time_s=10.0, status='ready')
        self.req = dict(_sha256='req', _path='x.json', analysis=dict(irf_key='p8_transient020e'))

    def summary(self, inputs):
        return dict(windows=[self.row], selected=dict(sha256='abc'), inputs_sha256=inputs)

    def test_a_changed_input_file_changes_the_identity(self):
        a = likelihood.window_identity(self.req, self.row, self.summary([['ft2', '1'], ['isotropic_template', '2']]))
        b = likelihood.window_identity(self.req, self.row, self.summary([['ft2', '1'], ['isotropic_template', '3']]))
        self.assertNotEqual(a, b)

    def test_input_order_does_not_matter(self):
        a = likelihood.window_identity(self.req, self.row, self.summary([['ft1', '1'], ['ft2', '2']]))
        b = likelihood.window_identity(self.req, self.row, self.summary([['ft2', '2'], ['ft1', '1']]))
        self.assertEqual(a, b)

    def test_a_change_in_any_module_changes_the_identity(self):
        s = self.summary([])
        a = likelihood.window_identity(self.req, self.row, s)
        with mock.patch.object(likelihood, 'code_sha256', return_value='other'):
            b = likelihood.window_identity(self.req, self.row, s)
        self.assertNotEqual(a, b)
        self.assertEqual(a['code_sha256'], util.code_sha256())

    def test_fermitools_versions_come_from_the_environment(self):
        with tempfile.TemporaryDirectory() as d:
            env = Path(d) / 'env'
            (env / 'share' / 'fermitools').mkdir(parents=True)
            (env / 'conda-meta').mkdir()
            for n in ('fermitools-2.2.0-py39_0.json', 'fermitools-data-0.18-0.json', 'numpy-1.0.json'):
                (env / 'conda-meta' / n).write_text('{}')
            with mock.patch.dict(os.environ, {'FERMI_DIR': str(env / 'share' / 'fermitools')}):
                self.assertEqual(util.fermitools_versions(), ['fermitools-2.2.0-py39_0', 'fermitools-data-0.18-0'])
                gal, iso = diffuse_templates(SimpleNamespace(isotropicTemplate='a.txt, iso_P8R3_TEST_v1.txt'))
            self.assertEqual(gal.name, 'gll_iem_v07.fits')
            self.assertEqual(iso, gal.parent / 'iso_P8R3_TEST_v1.txt')
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertIsNone(util.fermitools_versions())


class DecayConvergenceTests(unittest.TestCase):
    def data(self):
        edges = np.geomspace(10, 1000, 9)
        win = list(zip(edges[:-1], edges[1:]))
        mid = np.sqrt(edges[:-1] * edges[1:])
        flux = 1e-3 * (mid / 10) ** -1.5
        return win, flux, 0.1 * flux

    def test_a_clean_decay_converges(self):
        res = evolution.fit_decay(*self.data())
        self.assertTrue(res['PL']['converged'])
        self.assertTrue(res['converged'])
        self.assertAlmostEqual(res['PL']['alpha'], 1.5, delta=0.05)

    def test_a_failed_optimiser_is_recorded_and_never_preferred(self):
        from scipy.optimize import least_squares as real

        def failing(*a, **k):
            r = real(*a, **k)
            r.success = False
            return r
        with mock.patch('scipy.optimize.least_squares', failing):
            res = evolution.fit_decay(*self.data())
        self.assertFalse(res['PL']['converged'])
        self.assertFalse(res['BPL']['converged'])
        self.assertEqual(res['preferred'], 'PL')
        self.assertFalse(res['converged'])


class RequestValidationTests(unittest.TestCase):
    def refused(self, **changes):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RequestError) as cm:
                load(request_file(d, **changes))
            return str(cm.exception)

    def test_the_minimal_request_loads(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(load(request_file(d))['event']['name'], 'GRB TEST')

    def test_position_out_of_range(self):
        self.assertIn('dec_deg', self.refused(**{'event.dec_deg': 95.0}))
        self.assertIn('ra_deg', self.refused(**{'event.ra_deg': 360.0}))

    def test_non_numeric_position_fails_the_schema(self):
        # the schema refuses it when jsonschema is installed; the finiteness check otherwise
        self.assertRegex(self.refused(**{'event.ra_deg': 'NaN'}), 'schema|finite')

    def test_energy_band(self):
        self.assertIn('emin_mev', self.refused(**{'analysis.emin_mev': 1e5, 'analysis.emax_mev': 100.0}))

    def test_ranges(self):
        self.assertIn('roi_deg', self.refused(**{'analysis.roi_deg': 0}))
        self.assertIn('ul_cl', self.refused(**{'analysis.ul_cl': 95}))
        self.assertIn('ts_detect', self.refused(**{'analysis.ts_detect': -1}))

    def test_binning_numbers(self):
        auto = {'analysis.windows': 'auto'}
        self.assertIn('per_decade', self.refused(**auto, **{'analysis.binning': dict(span=[0, 100], per_decade=0)}))
        self.assertIn('p_min', self.refused(**auto, **{'analysis.binning': dict(span=[0, 100], p_min=1.0)}))

    def test_duplicate_ft1(self):
        self.assertIn('more than once', self.refused(**{'data.ft1': ['ft1.fits', 'ft1.fits']}))

    def test_non_finite_window_edge(self):
        with tempfile.TemporaryDirectory() as d:
            p = request_file(d)
            p.write_text(p.read_text().replace('"t1": 10.0', '"t1": Infinity'))
            with self.assertRaises(RequestError) as cm:
                load(p)
        self.assertIn('finite', str(cm.exception))

    def test_jobs_must_be_positive(self):
        self.assertEqual(cli._positive_int('3'), 3)
        with self.assertRaises(argparse.ArgumentTypeError):
            cli._positive_int('0')


if __name__ == '__main__':
    unittest.main()

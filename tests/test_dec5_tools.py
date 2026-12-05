"""PI, 5 Dec 2026: existing tools instead of the engine's own methods. Fermitools UpperLimits for the reported upper
limit, gtfindsrc (+ gttsmap) for the localisation, astropy bayesian_blocks as a binning scheme. No Fermitools needed:
the Fermitools modules are replaced by fakes, and the gt tools are only built as command lines and their outputs parsed.
"""
import math
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

from support import FileCase, minimal_request

from agenticlat import likelihood as lk
from agenticlat import localize as loc
from agenticlat import request
from agenticlat.binning import make_bins, bayesian_block_edges
from agenticlat.util import MEV_ERG


# ---------------------------------------------------------------- upper limits
class FakePar:
    def __init__(self, value=1.0, error=0.5, scale=1e-3, free=True):
        self.value, self._error, self.scale, self.free = value, error, scale, free
        self.calls = []

    def setValue(self, v):
        self.value = v

    def setFree(self, f):
        self.free = f

    def error(self):
        return self._error

    def setError(self, e):
        self._error = e
        self.calls.append(('setError', e))

    def getScale(self):
        return self.scale

    def setScale(self, s):
        self.scale = s

    def setBounds(self, lo, hi):
        self.bounds = (lo, hi)


class FakeLike:
    def __init__(self, norm_error=0.5):
        self.index = FakePar(value=-2.5)
        self.norm = FakePar(error=norm_error)
        spec = types.SimpleNamespace(getParam=lambda name: self.index)
        self.src = types.SimpleNamespace(funcs={'Spectrum': spec})

    def __getitem__(self, key):
        return self.norm if isinstance(key, int) else self.src

    def syncSrcParams(self, *a):
        pass

    def normPar(self, src):
        return self.norm


def fake_modules(compute=None, bayes=1e-5, calc_int=2e-5):
    """sys.modules entries for UpperLimits, IntegralUpperLimit and LikelihoodState; returns (modules, recorder)."""
    rec = types.SimpleNamespace(compute_kw=None, bayes_kw=None, calc_kw=None, restored=0)

    class UL:
        indx = 0

        def __init__(self):
            self.results = []

        def compute(self, **kw):
            rec.compute_kw = kw
            if isinstance(compute, Exception):
                raise compute
            self.results.append(types.SimpleNamespace(fluxes=[1e-6, 2e-6, 3e-6], dlogLike=[0, 0.5, 1.4]))
            return compute, 2.9

        def bayesianUL(self, **kw):
            rec.bayes_kw = kw
            if isinstance(bayes, Exception):
                raise bayes
            return bayes, 3.1

    upper = types.ModuleType('UpperLimits')
    upper.UpperLimits = lambda like: {'GRB': UL()}
    integral = types.ModuleType('IntegralUpperLimit')

    def calc(like, src, **kw):
        rec.calc_kw = kw
        return calc_int, {}
    integral.calc_int = calc
    state = types.ModuleType('LikelihoodState')

    class LS:
        def __init__(self, like, *a):
            pass

        def restore(self):
            rec.restored += 1
    state.LikelihoodState = LS
    return {'UpperLimits': upper, 'IntegralUpperLimit': integral, 'LikelihoodState': state}, rec


FIT = (10.0, dict(optimizer='Minuit', return_code=0, attempts=[]))


class UpperLimitTests(unittest.TestCase):
    EMIN, EMAX = 100.0, 1e5

    def call(self, like, n=5, **mods):
        modules, rec = fake_modules(**mods)
        with mock.patch.dict(sys.modules, modules), mock.patch.object(lk, 'robust_fit', return_value=FIT) as rf:
            fields, warns = lk.upper_limits(like, n, self.EMIN, self.EMAX, 0.95, -2.0, response=1e7)
        return fields, warns, rec, rf

    def test_delta_is_fermitools_default(self):
        self.assertAlmostEqual(lk._ul_delta_loglike(0.95), 2.71 / 2, places=12)
        self.assertAlmostEqual(lk._ul_delta_loglike(0.90), 1.64 / 2, places=12)

    def test_primary_is_upperlimits_compute(self):
        like = FakeLike()
        fields, warns, rec, rf = self.call(like, compute=4e-6)
        self.assertEqual(rec.compute_kw, dict(emin=self.EMIN, emax=self.EMAX, delta=2.71 / 2, verbosity=0))
        self.assertEqual(fields['photon_flux_ul'], 4e-6)
        self.assertEqual(fields['UL_method'], 'pyLikelihood UpperLimits.UpperLimit.compute')
        self.assertEqual(fields['photon_flux_ul_bayes'], 1e-5)
        self.assertEqual(fields['UL_method_bayes'], 'pyLikelihood UpperLimits.bayesianUL')
        self.assertEqual(rec.bayes_kw, dict(emin=self.EMIN, emax=self.EMAX, cl=0.95))
        efac = self.EMIN * self.EMAX / (self.EMAX - self.EMIN) * math.log(self.EMAX / self.EMIN)
        self.assertAlmostEqual(fields['energy_flux_ul'], 4e-6 * efac * MEV_ERG)
        self.assertEqual((like.index.value, like.index.free), (-2.0, False))     # index fixed at -2
        rf.assert_called_once()                                                  # refit with the index fixed
        self.assertEqual(fields['UL_profile']['status'], 'ok')
        self.assertEqual(fields['UL_profile']['profile_dloglike'], [0, 0.5, 1.4])
        self.assertIsNone(fields['UL_profile']['scan_step_seeded'])
        self.assertEqual(warns, [])
        self.assertGreaterEqual(rec.restored, 1)

    def test_zero_norm_error_seeds_the_scan_step(self):
        like = FakeLike(norm_error=0.0)
        fields, _, _, _ = self.call(like, compute=4e-6)
        # one predicted photon (1/response) in the parameter's units (scale 1e-3)
        self.assertAlmostEqual(fields['UL_profile']['scan_step_seeded'], 1e-7 / 1e-3)
        self.assertEqual(like.norm.calls, [('setError', 1e-7 / 1e-3)])

    def test_compute_failure_falls_back_to_bayesian_with_warning(self):
        fields, warns, _, _ = self.call(FakeLike(), compute=RuntimeError('Attempt to set parameter value outside bounds.'))
        self.assertEqual(fields['photon_flux_ul'], 1e-5)
        self.assertIn('fallback', fields['UL_method'])
        self.assertTrue(fields['UL_method'].startswith('pyLikelihood UpperLimits.bayesianUL'))
        self.assertEqual(fields['UL_profile']['status'], 'failed')
        self.assertTrue(any('Bayesian value used' in w for w in warns))

    def test_nonpositive_compute_value_falls_back(self):
        fields, warns, _, _ = self.call(FakeLike(), compute=0.0)
        self.assertEqual(fields['photon_flux_ul'], 1e-5)
        self.assertTrue(warns)

    def test_both_failing_raises(self):
        with self.assertRaisesRegex(RuntimeError, 'both upper limits failed'):
            self.call(FakeLike(), compute=RuntimeError('x'), bayes=RuntimeError('y'))

    def test_bayesian_failure_keeps_profile_primary(self):
        fields, warns, _, _ = self.call(FakeLike(), compute=4e-6, bayes=RuntimeError('y'))
        self.assertEqual(fields['photon_flux_ul'], 4e-6)
        self.assertIsNone(fields['photon_flux_ul_bayes'])
        self.assertTrue(any('Bayesian value failed' in w for w in warns))

    def test_zero_events_use_integral_upper_limit_and_no_refit(self):
        like = FakeLike()
        fields, _, rec, rf = self.call(like, n=0, compute=3e-6)
        rf.assert_not_called()
        self.assertEqual(rec.calc_kw, dict(cl=0.95, skip_global_opt=True, freeze_all=True, emin=self.EMIN,
                                           emax=self.EMAX))
        self.assertEqual(fields['photon_flux_ul_bayes'], 2e-5)
        self.assertIn('IntegralUpperLimit', fields['UL_method_bayes'])
        self.assertEqual(fields['photon_flux_ul'], 3e-6)
        self.assertAlmostEqual(like.norm.scale, 1e-7)            # norm in units of one predicted photon, as before

    def test_profile_grid_cross_check(self):
        g = np.geomspace(1e-7, 1e-4, 21)
        y = (g / 1e-5) ** 2
        modules, _ = fake_modules(compute=4e-6)
        with mock.patch.dict(sys.modules, modules), mock.patch.object(lk, 'robust_fit', return_value=FIT):
            fields, _ = lk.upper_limits(FakeLike(), 5, self.EMIN, self.EMAX, 0.95, -2.0, 1e7,
                                        flux_prof=dict(status='ok', flux=list(g), dloglike2=list(y)))
        self.assertAlmostEqual(fields['photon_flux_ul_profile_grid'] / (1e-5 * math.sqrt(lk._ul_delta(0.95))), 1, 2)
        self.assertEqual(fields['photon_flux_ul'], 4e-6)          # the reported value is the Fermitools one


# ---------------------------------------------------------------- localisation
FINDSRC_TXT = """9.60117405  34.48370214  0.8722117288  0.3768834581
9.541856697  34.51135107  0.858803683  0.3768834581
9.556683663  34.50149084  0.8524617241  0.3768834581
9.553667  34.527208  0.8153155659  0.3768834581
initial starting values: 8.817988  34.500138  96.35956608
final values: 9.553667  34.527208  96.17488165
angular separation: 0.6067957 degrees
"""

MODEL_XML = """<?xml version="1.0" ?>
<source_library title="source library">
  <source name="GRB" type="PointSource">
    <spectrum type="PowerLaw2">
      <parameter name="Integral" free="1" value="2" scale="0.001" min="0" max="1000"/>
      <parameter name="Index" free="1" value="-2.7" scale="1" min="-6" max="0.01"/>
      <parameter name="LowerLimit" free="0" value="100" scale="1" min="20" max="200000"/>
      <parameter name="UpperLimit" free="0" value="100000" scale="1" min="20" max="500000"/>
    </spectrum>
    <spatialModel type="SkyDirFunction">
      <parameter free="0" max="360" min="-360" name="RA" scale="1" value="1.0"/>
      <parameter free="0" max="90" min="-90" name="DEC" scale="1" value="2.0"/>
    </spatialModel>
  </source>
  <source name="GalacticTemplate" type="DiffuseSource">
    <spectrum type="ConstantValue">
      <parameter free="{gal}" max="1.3" min="0.7" name="Value" scale="1" value="1"/>
    </spectrum>
    <spatialModel file="gal.fits" type="MapCubeFunction">
      <parameter free="0" max="1000" min="0.001" name="Normalization" scale="1" value="1"/>
    </spatialModel>
  </source>
</source_library>
"""


class LocalizationTests(FileCase):
    def test_gtfindsrc_command(self):
        cmd = loc.findsrc_command('ev.fit', 'ft2.fit', 'out.txt', 'P8R3_TRANSIENT020E_V3', 3, 'none', 'emap.fit',
                                  'model.xml', 8.817988, 34.500138)
        self.assertEqual(cmd[0], 'gtfindsrc')
        for a in ('evfile=ev.fit', 'scfile=ft2.fit', 'outfile=out.txt', 'irfs=P8R3_TRANSIENT020E_V3', 'evtype=3',
                  'expcube=none', 'expmap=emap.fit', 'srcmdl=model.xml', 'target=GRB', 'coordsys=CEL',
                  'ra=8.817988', 'dec=34.500138', 'optimizer=MINUIT', 'ftol=1e-10', 'reopt=yes', 'atol=1e-3',
                  'toltype=ABS', 'posacc=1e-2', 'clobber=no'):
            self.assertIn(a, cmd)

    def test_gttsmap_command(self):
        cmd = loc.tsmap_command('ev.fit', 'ft2.fit', 'emap.fit', 'cube.fit', 'nogrb.xml', 'IRF', 3, 'ts.fits', 21,
                                0.05, 9.5, 34.5)
        self.assertEqual(cmd[0], 'gttsmap')
        for a in ('statistic=UNBINNED', 'srcmdl=nogrb.xml', 'expcube=cube.fit', 'optimizer=NEWMINUIT', 'nxpix=21',
                  'nypix=21', 'binsz=0.05', 'xref=9.500000', 'yref=34.500000', 'proj=AIT', 'clobber=no'):
            self.assertIn(a, cmd)

    def test_parse_findsrc(self):
        fs = loc.parse_findsrc(FINDSRC_TXT)
        self.assertAlmostEqual(fs['ra'], 9.553667)
        self.assertAlmostEqual(fs['dec'], 34.527208)
        self.assertAlmostEqual(fs['r68_tool'], 0.3768834581)
        self.assertEqual(fs['n_trials'], 4)
        self.assertAlmostEqual(fs['separation_deg'], 0.6067957)
        self.assertEqual(fs['start'][:2], [8.817988, 34.500138])
        zero = FINDSRC_TXT.replace('0.3768834581', '0')
        self.assertIsNone(loc.parse_findsrc(zero)['r68_tool'])     # the tool could not estimate a radius
        with self.assertRaises(RuntimeError):
            loc.parse_findsrc('initial starting values: 1 2 3\n')

    def test_findsrc_radius_is_68_percent_and_scales(self):
        r = loc.findsrc_radii(0.3768834581)
        self.assertAlmostEqual(r['0.68'] / 0.3768834581, math.sqrt(-2 * math.log(0.32)) / 1.51, places=12)
        self.assertAlmostEqual(r['0.9'], 0.3768834581 / 1.51 * math.sqrt(-2 * math.log(0.1)), places=12)
        self.assertAlmostEqual(loc.chi2_2dof(0.9), 4.60517, places=5)

    def test_parabolic_check(self):
        # a window of the PI's earlier single-burst analysis, v8 (Hessian r90 0.0626): fails; with the gtfindsrc r90
        # of the same window: passes
        self.assertFalse(loc.parabolic_check(0.6068, 0.0626, 8.01)['passed'])
        self.assertTrue(loc.parabolic_check(0.6068, loc.findsrc_radii(0.3769)['0.9'], 8.01)['passed'])
        self.assertTrue(loc.parabolic_check(0.087, 0.128, 2.16)['passed'])         # GRB 260226A v8
        self.assertTrue(loc.parabolic_check(0.2, 0.1, 18.0)['passed'])             # drop as predicted

    def synthetic_map(self, r90=0.3, half=0.9, n=21, peak=100.0, center=(30.0, 10.0)):
        x = np.linspace(-half, half, n)
        dx, dy = np.meshgrid(x, x)
        ra = center[0] + dx / math.cos(math.radians(center[1]))
        dec = center[1] + dy
        r = np.hypot(dx, dy)
        return peak - 4.605 * (r / r90) ** 2, ra, dec, 2 * half / (n - 1)

    def test_tsmap_radii_of_a_paraboloid(self):
        ts, ra, dec, binsz = self.synthetic_map()
        res = loc.tsmap_radii(ts, ra, dec, 30.0, 10.0, binsz)
        self.assertAlmostEqual(res['TS_max'], 100.0)
        self.assertLessEqual(abs(res['radii_deg']['0.9'] - 0.3), binsz)
        self.assertLessEqual(abs(res['radii_equal_area_deg']['0.9'] - 0.3), binsz)
        self.assertLess(res['radii_deg']['0.68'], res['radii_deg']['0.9'])
        self.assertFalse(res['open']['0.9'])
        ts, ra, dec, binsz = self.synthetic_map(half=0.2)                        # too small a map: open
        self.assertTrue(loc.tsmap_radii(ts, ra, dec, 30.0, 10.0, binsz)['open']['0.9'])

    def test_map_capped(self):
        self.assertTrue(loc.map_capped(181.0, 220.7))          # a real capped case: stock gttsmap vs pyLikelihood
        self.assertFalse(loc.map_capped(220.2, 220.7))
        self.assertFalse(loc.map_capped(1158.0, 1163.0))       # within 1%

    def test_select_radius_paths(self):
        fs = loc.findsrc_radii(0.1)
        good = dict(passed=True)
        bad = dict(passed=False)
        valid = dict(valid=True, capped=False, radii_deg={'0.68': .2, '0.9': .3, '0.95': .35})
        capped = dict(valid=False, capped=True, radii_deg={})
        self.assertEqual(loc.select_radius(fs, good, valid)[:3], (fs, 'gtfindsrc', True))
        self.assertEqual(loc.select_radius(fs, bad, valid)[1:3], ('gttsmap contour', True))
        r, src, ok, why = loc.select_radius(fs, bad, capped)
        self.assertEqual((r, src, ok), (fs, 'gtfindsrc', False))
        self.assertIn('capped', why)
        self.assertEqual(loc.select_radius(None, bad, valid)[1], 'gttsmap contour')
        self.assertIsNone(loc.select_radius(None, bad, None)[0])

    def test_plan_map(self):
        fs = loc.findsrc_radii(0.1)
        p = loc.plan_map(dict(passed=True), fs, 0.05, 1.0, sec_per_trial=5.0)       # expensive, check passed
        self.assertFalse(p['run'])
        p = loc.plan_map(dict(passed=True), fs, 0.05, 1.0, sec_per_trial=0.2)       # cheap: cross-check
        self.assertTrue(p['run'])
        self.assertEqual(p['npix'], 21)
        p = loc.plan_map(dict(passed=False), fs, 0.6, 2.0, sec_per_trial=5.0)       # failed and slow: smaller grid
        self.assertTrue(p['run'])
        self.assertEqual(p['npix'], 15)
        self.assertAlmostEqual(p['half_width_deg'], 1.25 * 0.6 * math.sqrt(4.60517 / 2.0), places=4)
        self.assertTrue(loc.plan_map(dict(passed=False), None, 0.1, 1.0, 5.0)['run'])

    def test_write_models(self):
        best = self.base / 'best.xml'
        for gal, n_lost in (('0', 0), ('1', 1)):
            best.write_text(MODEL_XML.replace('{gal}', gal))
            f, g = self.base / f'find{gal}.xml', self.base / f'nogrb{gal}.xml'
            lost = loc.write_models(best, 8.817988, 34.500138, f, g)
            self.assertEqual(len(lost), n_lost)
            import xml.etree.ElementTree as ET
            src = {s.get('name'): s for s in ET.parse(f).getroot().findall('source')}
            pos = {p.get('name'): float(p.get('value')) for p in src['GRB'].find('spatialModel').findall('parameter')}
            self.assertEqual((pos['RA'], pos['DEC']), (8.817988, 34.500138))
            names = [s.get('name') for s in ET.parse(g).getroot().findall('source')]
            self.assertEqual(names, ['GalacticTemplate'])


# ---------------------------------------------------------------- Bayesian blocks
class BayesianBlockTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(20261205)
        # a bright 10-s pulse on a faint 1000-s tail: piecewise-constant rate
        self.t = np.sort(np.r_[rng.uniform(5, 15, 300), rng.uniform(0, 1000, 60)])

    def test_bblocks_follow_astropy_and_partition_every_photon(self):
        from astropy.stats import bayesian_blocks
        bins = make_bins(self.t, 1, 'bblocks', span=[0, 1000], p0=1e-3)
        edges = bayesian_blocks(self.t, fitness='events', p0=1e-3)
        np.testing.assert_allclose([a for a, _ in bins][1:], edges[1:-1])            # inner edges unchanged
        self.assertAlmostEqual(bins[0][0], self.t[0] - 1e-3)                         # outer edges 1 ms outwards
        self.assertAlmostEqual(bins[-1][1], self.t[-1] + 1e-3)
        member = np.array([(self.t > a) & (self.t <= b) for a, b in bins])
        np.testing.assert_array_equal(member.sum(axis=0), 1)                         # (start, stop] keeps all
        for (a, b), (c, _) in zip(bins, bins[1:]):
            self.assertEqual(b, c)
        # the pulse is found: it starts the first block (no tail photon before 5 s in this draw) and an edge lies
        # within 1 s of its end
        self.assertLess(abs(bins[0][0] - 5), 1.0)
        inner = np.array([a for a, _ in bins][1:])
        self.assertLess(np.min(np.abs(inner - 15)), 1.0)

    def test_p0_controls_the_number_of_blocks(self):
        n = [len(make_bins(self.t, 1, 'bblocks', span=[0, 1000], p0=p)) for p in (1e-4, 1e-2, 0.5)]
        self.assertLessEqual(n[0], n[1])
        self.assertLessEqual(n[1], n[2])

    def test_span_clips_input_and_edges(self):
        bins = make_bins(self.t, 1, 'bblocks', span=[10, 500], p0=1e-3)
        self.assertGreaterEqual(bins[0][0], 10)
        self.assertLessEqual(bins[-1][1], 500)
        inside = self.t[(self.t > 10) & (self.t <= 500)]
        member = np.array([(inside > a) & (inside <= b) for a, b in bins])
        np.testing.assert_array_equal(member.sum(axis=0), 1)

    def test_edges_helper_is_the_events_fitness(self):
        e = bayesian_block_edges(self.t, 1e-3)
        self.assertEqual(e[0], self.t[0])
        self.assertEqual(e[-1], self.t[-1])


class BinningRequestTests(FileCase):
    def test_bblocks_defaults_and_validation(self):
        req = minimal_request()
        req['analysis']['binning']['scheme'] = 'bblocks'
        an = request.load(self.write_request(req))['analysis']
        self.assertEqual(an['binning']['scheme'], 'bblocks')
        self.assertEqual(an['binning']['p0'], 1e-3)                   # the PI's s01h value
        # PI, 5 Dec 2026 (second round): all events of the request's event file, as s01h_lat_bb_parents.py
        self.assertEqual(an['binning']['bb_input'], 'event_file')
        for patch, msg in (({'p0': 0}, 'binning.p0'), ({'p0': 1.5}, 'binning.p0'), ({'p0': 'x'}, 'binning.p0'),
                           ({'bb_input': 'some'}, 'binning.bb_input')):
            with self.subTest(patch=patch):
                bad = minimal_request()
                bad['analysis']['binning'].update(dict(scheme='bblocks', **patch))
                with self.assertRaisesRegex(request.RequestError, msg):
                    request.load(self.write_request(bad))

    def test_log_merge_stays_default(self):
        an = request.load(self.write_request(minimal_request()))['analysis']
        self.assertEqual(an['binning']['scheme'], 'log_merge')


if __name__ == '__main__':
    unittest.main()

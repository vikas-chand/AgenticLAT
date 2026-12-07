"""v1.0.1 fixes of the spectral comparison (code review of 7 Dec 2026, findings 1.2 and 1.3), tested with fake
likelihoods (no Fermitools):
- a rejected NewMinuit polish returns the -lnL of the Minuit refit, the same fit whose parameters are read afterwards;
  a refit that raises, does not converge or is non-finite fails the start;
- a start with a non-finite -lnL is never chosen over a later valid start;
- an exception while reading a start's parameters or fluxes fails that start only;
- BrokenPowerLaw2 starts lie inside the break bounds, and a band too narrow for them skips BPL with the reason."""
import math
import sys
import tempfile
import types
import unittest
from pathlib import Path

BASE_XML = """<?xml version="1.0" ?>
<source_library title="source library">
  <source name="GRB" type="PointSource">
    <spectrum type="PowerLaw2">
      <parameter name="Integral" free="1" value="2" scale="0.001" min="0" max="1000"/>
      <parameter name="Index" free="1" value="-2.2" scale="1" min="-6" max="0.01"/>
      <parameter name="LowerLimit" free="0" value="100" scale="1" min="20" max="200000"/>
      <parameter name="UpperLimit" free="0" value="100000" scale="1" min="20" max="500000"/>
    </spectrum>
    <spatialModel type="SkyDirFunction">
      <parameter free="0" max="360" min="-360" name="RA" scale="1" value="1.0"/>
      <parameter free="0" max="90" min="-90" name="DEC" scale="1" value="2.0"/>
    </spatialModel>
  </source>
</source_library>
"""


class Par:
    def __init__(self, value):
        self.v = value

    def isFree(self):
        return True

    def getBounds(self):
        return (-1e9, 1e9)

    def getValue(self):
        return self.v

    def getScale(self):
        return 1.0

    def error(self):
        return 0.1


class Spec:
    def __init__(self, value):
        self.paramNames = ['Index']
        self.p = Par(value)

    def getParam(self, name):
        return self.p


class FakeLike:
    """One start: `neg` is what the fit returns; `flux_fails` makes the read-out raise."""
    def __init__(self, neg, flux_fails=False, xml=None):
        self.neg, self.flux_fails, self.xml = neg, flux_fails, xml
        self.state = neg
        self.optObject = types.SimpleNamespace(getRetCode=lambda: 0)

    def sourceNames(self):
        return ['GRB']

    def __getitem__(self, name):
        return types.SimpleNamespace(funcs={'Spectrum': Spec(self.state)})

    def flux(self, *a):
        if self.flux_fails:
            raise RuntimeError('flux failed')
        return 1e-5

    def energyFlux(self, *a):
        return 1e-8


class RefitLike:
    """For polish_newminuit: NewMinuit returns nm_neg (code nm_code); the Minuit refit returns refit_neg (code
    refit_code) and moves the state to it, or raises."""
    def __init__(self, nm_neg, refit_neg, nm_code=0, refit_code=0, refit_raises=False):
        self.nm_neg, self.refit_neg, self.nm_code = nm_neg, refit_neg, nm_code
        self.refit_code, self.refit_raises = refit_code, refit_raises
        self.state = 'minuit'
        self.optObject = types.SimpleNamespace(getRetCode=lambda: 0)

    def fit(self, verbosity=0, covar=True, optimizer='Minuit'):
        if optimizer == 'NewMinuit':
            self.state = 'newminuit'
            code = self.nm_code
            self.optObject = types.SimpleNamespace(getRetCode=lambda: code)
            return self.nm_neg
        if self.refit_raises:
            self.state = 'mutated'
            raise RuntimeError('refit raised')
        self.state = ('minuit refit', self.refit_neg)
        code = self.refit_code
        self.optObject = types.SimpleNamespace(getRetCode=lambda: code)
        return self.refit_neg


class FakeState:
    def __init__(self, like):
        self.like, self.saved = like, like.state

    def restore(self):
        self.like.state = self.saved


def _install_state_stub():
    sys.modules['LikelihoodState'] = types.SimpleNamespace(LikelihoodState=FakeState)


class PolishRefit(unittest.TestCase):
    def setUp(self):
        _install_state_stub()
        from agenticlat import spectral
        self.polish = spectral.polish_newminuit
        self.rec = dict(optimizer='Minuit', attempts=[])

    def test_moving_refit_returns_its_own_objective(self):
        like = RefitLike(nm_neg=100.5, refit_neg=99.9)
        neg, rec = self.polish(like, 100.0, self.rec)
        self.assertEqual(neg, 99.9)                                   # the objective of the state now in `like`
        self.assertEqual(like.state, ('minuit refit', 99.9))
        self.assertFalse(rec['polish']['kept'])
        self.assertAlmostEqual(rec['polish']['refit']['change'], -0.1)
        self.assertEqual(rec['polish']['refit']['return_code'], 0)

    def test_failed_refit_fails_the_start(self):
        for kw in (dict(refit_code=4), dict(refit_raises=True), dict(refit_neg=float('nan'))):
            args = dict(nm_neg=100.5, refit_neg=100.0)
            args.update(kw)
            with self.assertRaises(RuntimeError):
                self.polish(RefitLike(**args), 100.0, self.rec)

    def test_kept_newminuit_is_unchanged(self):
        neg, rec = self.polish(RefitLike(nm_neg=99.0, refit_neg=0.0), 100.0, self.rec)
        self.assertEqual(neg, 99.0)
        self.assertTrue(rec['polish']['kept'])


class MultiStart(unittest.TestCase):
    """fit_models with fake starts: each UnbinnedAnalysis call takes the next FakeLike of the queue."""

    def run_models(self, queue, emin=100.0, emax=100000.0):
        from agenticlat import likelihood, spectral
        q = list(queue)
        made = []

        def fake_unbinned(obs, xml, optimizer='Minuit'):
            like = q.pop(0) if q else FakeLike(200.0)
            like.xml = Path(xml).read_text()
            made.append(like)
            return like
        sys.modules['UnbinnedAnalysis'] = types.SimpleNamespace(UnbinnedAnalysis=fake_unbinned)
        saved_fit, saved_polish = likelihood.robust_fit, spectral.polish_newminuit
        likelihood.robust_fit = lambda like: (like.neg, dict(optimizer='NewMinuit', attempts=[]))
        try:
            with tempfile.TemporaryDirectory() as tmp:
                out = spectral.fit_models(None, BASE_XML, -2.2, 1e-5, 1000.0,
                                          dict(emin_mev=emin, emax_mev=emax), tmp)
        finally:
            likelihood.robust_fit, spectral.polish_newminuit = saved_fit, saved_polish
        return out, made

    def test_nan_start_never_wins(self):
        # PL, then PLEC starts: NaN first, then 94, 96, 99 (-lnL); BPL starts all 100
        queue = [FakeLike(100.0), FakeLike(float('nan')), FakeLike(94.0), FakeLike(96.0), FakeLike(99.0)] + \
                [FakeLike(100.0) for _ in range(4)]
        out, _ = self.run_models(queue)
        plec = out['PLEC']
        self.assertEqual(plec['status'], 'ok')
        self.assertEqual(plec['chosen_start'], 1)                    # the 94 start, not the NaN one
        self.assertEqual(plec['logL'], -94.0)
        self.assertEqual(plec['starts'][0]['status'], 'failed')
        self.assertIn('non-finite', plec['starts'][0]['error'])

    def test_read_out_failure_fails_only_that_start(self):
        queue = [FakeLike(100.0), FakeLike(95.0, flux_fails=True), FakeLike(97.0), FakeLike(98.0), FakeLike(99.0)] + \
                [FakeLike(100.0) for _ in range(4)]
        out, _ = self.run_models(queue)
        self.assertEqual(out['PLEC']['status'], 'ok')
        self.assertEqual(out['PLEC']['chosen_start'], 1)
        self.assertEqual(out['PLEC']['starts'][0]['status'], 'failed')
        self.assertIn('flux failed', out['PLEC']['starts'][0]['error'])

    def test_bpl_starts_inside_the_break_bounds(self):
        import re
        out, made = self.run_models([FakeLike(100.0) for _ in range(9)])
        bpl_xml = [m.xml for m in made if 'BrokenPowerLaw2' in m.xml]
        self.assertEqual(len(bpl_xml), 4)
        for x in bpl_xml:
            b = re.search(r'max="([^"]+)" min="([^"]+)" name="BreakValue" scale="1" value="([^"]+)"', x)
            hi, lo, v = map(float, b.groups())
            self.assertTrue(lo < v < hi, (lo, v, hi))

    def test_narrow_band_skips_bpl(self):
        out, made = self.run_models([FakeLike(100.0) for _ in range(5)], emin=100.0, emax=250.0)
        self.assertEqual(out['BPL']['status'], 'skipped')
        self.assertIn('too narrow', out['BPL']['error'])
        self.assertFalse(any('BrokenPowerLaw2' in m.xml for m in made))
        self.assertEqual(out['PLEC']['status'], 'ok')


if __name__ == '__main__':
    unittest.main()

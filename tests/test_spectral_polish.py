"""polish_newminuit: after a converged Minuit fit of a spectral model, NewMinuit from Minuit's result is kept only if
it lowers -lnL; otherwise the Minuit state is restored (PI, 6 Dec 2026; cluster pilot lesson S1-10)."""
import sys
import types
import unittest


class FakeLike:
    def __init__(self, newminuit_neg, newminuit_code=0):
        self.value, self.nm_neg, self.nm_code = 'minuit', newminuit_neg, newminuit_code
        self.optObject = types.SimpleNamespace(getRetCode=lambda: 0)
        like = self                                       # -lnL of the current state (Minuit's is 100.0)
        self.logLike = types.SimpleNamespace(value=lambda: -(100.0 if like.value == 'minuit' else like.nm_neg))

    def fit(self, verbosity=0, covar=True, optimizer='Minuit'):
        if optimizer == 'NewMinuit':
            self.value = 'newminuit'
            code = self.nm_code
            self.optObject = types.SimpleNamespace(getRetCode=lambda: code)
            return self.nm_neg
        self.optObject = types.SimpleNamespace(getRetCode=lambda: 0)
        return 100.0


class FakeState:
    def __init__(self, like):
        self.like, self.saved = like, like.value

    def restore(self):
        self.like.value = self.saved


class Polish(unittest.TestCase):
    def setUp(self):
        sys.modules['LikelihoodState'] = types.SimpleNamespace(LikelihoodState=FakeState)
        from agenticlat import spectral
        self.polish = spectral.polish_newminuit

    def test_deeper_newminuit_minimum_is_kept(self):
        like = FakeLike(99.2)
        neg, rec = self.polish(like, 100.0, dict(optimizer='Minuit', attempts=[]))
        self.assertEqual(neg, 99.2)
        self.assertTrue(rec['polish']['kept'])
        self.assertEqual(rec['optimizer'], 'Minuit+NewMinuit')
        self.assertEqual(like.value, 'newminuit')

    def test_shallower_or_failed_newminuit_restores_minuit(self):
        for nm_neg, code in ((100.5, 0), (98.0, 3)):
            like = FakeLike(nm_neg, code)
            neg, rec = self.polish(like, 100.0, dict(optimizer='Minuit', attempts=[]))
            self.assertEqual(neg, 100.0)
            self.assertFalse(rec['polish']['kept'])
            self.assertEqual(like.value, 'minuit')

    def test_ladder_fallback_is_left_alone(self):
        neg, rec = self.polish(FakeLike(50.0), 100.0, dict(optimizer='NewMinuit', attempts=[]))
        self.assertEqual(neg, 100.0)
        self.assertFalse(rec['polish']['tried'])


if __name__ == '__main__':
    unittest.main()

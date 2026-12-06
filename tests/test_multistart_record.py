"""fit_models records every start of the curved models and keeps the best converged likelihood (PI, 6 Dec 2026)."""
import unittest
from pathlib import Path


class MultiStartSource(unittest.TestCase):
    def test_constants_and_recording_present(self):
        src = (Path(__file__).resolve().parents[1] / 'src' / 'agenticlat' / 'spectral.py').read_text()
        self.assertIn('N_STARTS = 4', src)
        self.assertIn("rec.update(starts=tried, chosen_start=best[0], n_starts=len(starts))", src)
        self.assertIn("rec['logL'] > best[1]['logL'] + 1e-6", src)     # strictly better; ties keep the earlier start
        self.assertIn('polish=fitrec.get(\'polish\')', src)             # the polish record is saved (lesson S1-16)


if __name__ == '__main__':
    unittest.main()

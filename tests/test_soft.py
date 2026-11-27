import json
import tempfile
import unittest
from pathlib import Path

from astropy.table import Table

from agenticlat import soft


def lc(rows, folder):
    rep = Path(folder) / 'report'
    rep.mkdir(parents=True)
    Table(rows=rows).write(rep / 'lightcurve.ecsv')


def row(t0, t1, flux, index, err, name):
    return dict(name=name, t0=t0, t1=t1, status='ok', upper_limit=False, photon_flux=flux, index=index, index_err=err,
                index_free=True, index_at_bound=False)


class SoftTests(unittest.TestCase):
    def run_case(self, indices, err=0.15):
        with tempfile.TemporaryDirectory() as d:
            rows = [row(10 + 10 * i, 20 + 10 * i, 10.0 / (i + 1), g, err, f'A{i:02d}') for i, g in enumerate(indices)]
            lc(rows, d)
            soft.run({}, d)
            return json.loads((Path(d) / 'report' / 'soft_component.json').read_text())

    def test_soft_tail_flagged_despite_one_noisy_bin(self):
        r = self.run_case([-2.8, -3.3, -3.2, -2.3, -3.4, -3.1, -3.3, -2.9])
        self.assertTrue(r['flagged'])

    def test_normal_extended_emission_not_flagged(self):
        r = self.run_case([-2.1, -2.0, -2.2, -1.9, -2.1, -2.0, -2.2])
        self.assertFalse(r['flagged'])

    def test_too_short_not_tested(self):
        r = self.run_case([-3.5, -3.6])
        self.assertFalse(r['flagged'])


if __name__ == '__main__':
    unittest.main()

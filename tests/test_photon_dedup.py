"""The photon list keeps one copy of a photon held by overlapping windows, deterministically: the copy from the window
with the highest TS, ties by window name, whatever the input order (cluster pilot lesson S1-8; PI, 6 Dec 2026)."""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from astropy.io import fits

from agenticlat import photons


def _window(out, name, ts, t, e, p):
    pf = out / f'{name}_prob.fits'
    cols = [fits.Column(name='TIME', format='D', array=np.asarray(t) + 1000.0),
            fits.Column(name='ENERGY', format='E', array=np.asarray(e, dtype=np.float32)),
            fits.Column(name='GRB', format='E', array=np.asarray(p, dtype=np.float32))]
    hdu = fits.BinTableHDU.from_columns(cols, name='EVENTS')
    fits.HDUList([fits.PrimaryHDU(), hdu]).writeto(pf)
    (out / 'fits' / f'{name}.json').write_text(json.dumps(dict(window=name, status='ok', TS=ts, probability_file=str(pf))))


class PhotonDedup(unittest.TestCase):
    def _run(self, order):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp); (out / 'fits').mkdir()
            spec = dict(GBM=(50.0, [1, 2, 3], [100, 200, 300], [0.5, 0.6, 0.7]),
                        LAT=(80.0, [2, 3, 4], [200, 300, 400], [0.91, 0.92, 0.93]),
                        BEST=(80.0, [3], [300], [0.99]))
            for name in order:
                _window(out, name, *spec[name])
            req = dict(event=dict(t0_met=1000.0, name='TEST'))
            try:
                photons.run(req, out)
            except Exception:
                pass                      # later report steps may need more products; the photon list is written first
            from astropy.table import Table
            ph = Table.read(out / 'report' / 'photons.ecsv')
            return [(float(r['t']), str(r['window']), round(float(r['P_GRB']), 4)) for r in ph]

    def test_highest_ts_copy_kept_and_order_independent(self):
        a = self._run(['GBM', 'LAT', 'BEST'])
        b = self._run(['BEST', 'LAT', 'GBM'])
        self.assertEqual(a, b)
        self.assertEqual(a, [(1.0, 'GBM', 0.5), (2.0, 'LAT', 0.91), (3.0, 'BEST', 0.99), (4.0, 'LAT', 0.93)])


if __name__ == '__main__':
    unittest.main()

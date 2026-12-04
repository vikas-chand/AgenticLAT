"""Failure-injection regressions for the three blockers of the 29 Nov external review, plus verify.

Each test reproduces a probe from the review: a failed parent window, a stale cached fit, a partial run that looks
'ok', and an empty or incomplete manifest. None needs the Fermitools.
"""
import json
import tempfile
import unittest
from pathlib import Path

import numpy as np
from astropy.io import fits

from agenticlat import binning, likelihood, verify
from agenticlat.cli import is_complete
from agenticlat.request import effective_sha256, load


def write_prob_file(path, times, probs):
    cols = fits.ColDefs([fits.Column(name='TIME', format='D', array=np.asarray(times, float)),
                         fits.Column(name='GRB', format='E', array=np.asarray(probs, float))])
    fits.HDUList([fits.PrimaryHDU(), fits.BinTableHDU.from_columns(cols, name='EVENTS')]).writeto(path)


class FailedParentTests(unittest.TestCase):
    def test_failed_parent_is_recorded_not_silently_dropped(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / 'fits').mkdir()
            write_prob_file(out / 'p2.fits', [12.0, 13.0, 14.0], [0.95, 0.95, 0.95])
            (out / 'fits' / 'P02.json').write_text(json.dumps(dict(status='ok', TS=50, probability_file=str(out / 'p2.fits'))))
            (out / 'fits' / 'P01.json').write_text(json.dumps(dict(status='failed', error="RuntimeError('optimiser returned 102')")))
            prow = [dict(name='P01', tstart_s=1.0, tstop_s=10.0, n_events=3, status='ready'),
                    dict(name='P02', tstart_s=10.0, tstop_s=31.6, n_events=3, status='ready')]
            t, p, used, failed = binning.collect_parent_probabilities(prow, out, 0.0)
            self.assertEqual([f['name'] for f in failed], ['P01'])
            self.assertEqual(failed[0]['n_events'], 3)
            self.assertEqual(len(t), 3)
            self.assertEqual([u['name'] for u in used], ['P02'])


class StaleCacheTests(unittest.TestCase):
    def test_fit_all_refuses_a_stale_cached_result(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / 'prepare').mkdir()
            (out / 'fits').mkdir()
            row = dict(bin=1, name='W1', tstart_s=0.0, tstop_s=10.0, n_events=5, good_time_s=10.0, status='ready')
            summary = dict(windows=[row], selected=dict(sha256='abc'))
            (out / 'prepare' / 'prepare_summary.json').write_text(json.dumps(summary))
            (out / 'fits' / 'W1.json').write_text(json.dumps(dict(status='failed', identity={'unrelated': True})))
            req = dict(_sha256='req', _path='x.json', analysis=dict(irf_key='p8_transient020e'))
            self.assertEqual(likelihood.fit_all(req, out, jobs=1, names=['W1']), 2)     # refused
            self.assertFalse(likelihood.cached_ok(req, out, 'W1', summary)[0])

    def test_a_stale_folder_gets_no_new_fits(self):
        # one stale result and one window without a result: refuse before fitting anything (agent benchmark F06)
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / 'prepare').mkdir()
            (out / 'fits').mkdir()
            rows = [dict(bin=i, name=f'W{i}', tstart_s=10.0 * i, tstop_s=10.0 * i + 10, n_events=5, good_time_s=10.0,
                         status='ready') for i in (1, 2)]
            (out / 'prepare' / 'prepare_summary.json').write_text(json.dumps(dict(windows=rows, selected=dict(sha256='a'))))
            (out / 'fits' / 'W1.json').write_text(json.dumps(dict(status='ok', identity={'other': 1})))
            req = dict(_sha256='req', _path='x.json', analysis=dict(irf_key='p8_transient020e'))
            from unittest import mock
            with mock.patch.object(likelihood.subprocess, 'Popen') as popen:
                self.assertEqual(likelihood.fit_all(req, out, jobs=1), 2)
            popen.assert_not_called()
            self.assertFalse((out / 'fits' / 'W2.json').exists())

    def test_matching_cached_result_is_accepted(self):
        with tempfile.TemporaryDirectory() as d:
            out = Path(d)
            (out / 'prepare').mkdir()
            (out / 'fits').mkdir()
            row = dict(bin=1, name='W1', tstart_s=0.0, tstop_s=10.0, n_events=5, good_time_s=10.0, status='ready')
            summary = dict(windows=[row], selected=dict(sha256='abc'))
            (out / 'prepare' / 'prepare_summary.json').write_text(json.dumps(summary))
            req = dict(_sha256='req', _path='x.json', analysis=dict(irf_key='p8_transient020e'))
            ident = likelihood.window_identity(req, row, summary)
            (out / 'fits' / 'W1.json').write_text(json.dumps(dict(status='ok', identity=ident)))
            self.assertEqual(likelihood.fit_all(req, out, jobs=1, names=['W1']), 0)


def minimal_request_file(folder):
    folder = Path(folder)
    (folder / 'ft1.fits').write_text('x')
    (folder / 'ft2.fits').write_text('x')
    r = dict(event=dict(name='GRB TEST', t0_met=1.0e8, ra_deg=10.0, dec_deg=20.0),
             data=dict(ft1='ft1.fits', ft2='ft2.fits'),
             analysis=dict(windows=[dict(name='W1', t0=0.0, t1=10.0)]))
    p = folder / 'req.json'
    p.write_text(json.dumps(r))
    return p


class CompletionTests(unittest.TestCase):
    def test_ok_but_not_complete_is_not_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            rp = minimal_request_file(d)
            out = Path(d) / 'run'
            out.mkdir()
            (out / 'summary.json').write_text(json.dumps(dict(status='ok', steps_done=['check-data', 'prepare', 'fit', 'report'])))
            self.assertFalse(is_complete(out, rp))

    def _complete_run(self, d):
        """A synthetic finished run: one product, one input file, one fit made by this code (3rd review, finding 5)."""
        from agenticlat.util import code_sha256, fermitools_versions, sha256
        rp = minimal_request_file(d)
        req = load(rp)
        out = Path(d) / 'run'
        (out / 'fits').mkdir(parents=True)
        prod = out / 'report.txt'
        prod.write_text('product')
        inp = Path(d) / 'ft1.fits'
        inp.write_text('events')
        (out / 'check_data.json').write_text(json.dumps(dict(files=[dict(role='ft1', path=str(inp), sha256=sha256(inp))])))
        (out / 'fits' / 'A01.json').write_text(json.dumps(dict(identity=dict(code_sha256=code_sha256(),
                                                                             fermitools=fermitools_versions()))))
        s = dict(run_status='complete', request_sha256=req['_sha256'], effective_sha256=effective_sha256(req),
                 out_dir=str(out), products=[dict(path=str(prod), sha256=sha256(prod))])
        (out / 'summary.json').write_text(json.dumps(s))
        return rp, out, s, prod, inp

    def test_complete_verified_run_for_the_same_request_is_skipped(self):
        with tempfile.TemporaryDirectory() as d:
            rp, out, s, prod, inp = self._complete_run(d)
            self.assertTrue(is_complete(out, rp))
            (out / 'summary.json').write_text(json.dumps(dict(s, run_status='partial')))
            self.assertFalse(is_complete(out, rp))

    def test_no_products_changed_product_input_or_code_is_not_skipped(self):
        from agenticlat.cli import reusable
        with tempfile.TemporaryDirectory() as d:
            rp, out, s, prod, inp = self._complete_run(d)
            (out / 'summary.json').write_text(json.dumps(dict(s, products=[])))
            self.assertFalse(is_complete(out, rp))                      # the review's synthetic summary
            (out / 'summary.json').write_text(json.dumps(s))
            prod.write_text('edited')
            self.assertIn('DRIFTED', reusable(out, rp)[1])
        with tempfile.TemporaryDirectory() as d:
            rp, out, s, prod, inp = self._complete_run(d)
            inp.write_text('other events')
            self.assertIn('input ft1 changed', reusable(out, rp)[1])
        with tempfile.TemporaryDirectory() as d:
            rp, out, s, prod, inp = self._complete_run(d)
            (out / 'fits' / 'A01.json').write_text(json.dumps(dict(identity=dict(code_sha256='old'))))
            self.assertIn('other package code', reusable(out, rp)[1])


class VerifyTests(unittest.TestCase):
    def test_empty_manifest_fails(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / 'summary.json').write_text(json.dumps(dict(products=[], run_status='complete')))
            self.assertEqual(verify.run(d), 1)

    def test_intact_products_of_an_incomplete_run_fail(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / 'a.txt'
            f.write_text('hello')
            from agenticlat.util import sha256
            (Path(d) / 'summary.json').write_text(json.dumps(dict(products=[dict(path=str(f), sha256=sha256(f))],
                                                                  run_status='partial')))
            self.assertEqual(verify.run(d), 1)


if __name__ == '__main__':
    unittest.main()

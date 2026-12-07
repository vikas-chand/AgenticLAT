"""v1.0.1 (campaign lesson S1-24): a catalogue-window run in which no window has a free index (too few photons), or
in which TS is 0, completes its report: the comparison figure draws empty panels with a note instead of stopping
matplotlib, and summary.json is written. Before the fix the report step raised "Data has no positive values, and
therefore cannot be log-scaled" (GRB 131216A, GRB 090227B and 12 more of wave 1)."""
import contextlib
import io
import json

from agenticlat import request
from support import minimal_request
from test_dec5b_round import IssueFolder, row

REF = """# %ECSV 1.0
# ---
# datatype:
# - {name: name, datatype: string}
# - {name: t0, datatype: float64}
# - {name: t1, datatype: float64}
# - {name: TS, datatype: float64}
# - {name: index, datatype: float64}
# - {name: index_err, datatype: float64}
# - {name: flux, datatype: float64}
# - {name: flux_err, datatype: float64}
# meta: !!omap
# - {flux_kind: photon}
# schema: astropy-2.0
name t0 t1 TS index index_err flux flux_err
GBM 0.0 10.0 23.1 -6.0 0.013 0.0164 0.0115
BEST 0.0 20.0 29.5 -4.9 1.8 0.0057 0.0034
"""


class ReportAllIndicesFixed(IssueFolder):
    def run_report(self, ts_values):
        from agenticlat import report
        lc = [row('GBM', 0, 10, bin_=1), row('BEST', 0, 20, bin_=2)]

        def fixed_index(r, ts):          # the index fixed at -2 (too few photons): no free GRB Index parameter
            return dict(status='ok', row=r, window=r['name'], TS=ts, index=-2.0, index_err=float('nan'),
                        photon_flux=8e-3, photon_flux_err=6e-3, energy_flux=1e-8, energy_flux_err=2e-9,
                        n_events=r['n_events'], good_time_s=r['good_time_s'], parameters=[], warnings=[],
                        is_upper_limit=False, TS_bkg_constrained=ts)
        fits_ = {'GBM': fixed_index(lc[0], ts_values[0]), 'BEST': fixed_index(lc[1], ts_values[1])}
        out, _ = self.make([], extra_fits=fits_)
        prep = json.loads((out / 'prepare' / 'prepare_summary.json').read_text())
        prep['windows'] = lc
        (out / 'prepare' / 'prepare_summary.json').write_text(json.dumps(prep))
        (out / 'prepare' / 'binning.json').unlink()
        req = minimal_request()
        req['event'].update(t0_met=self.T0, ra_deg=0.0, dec_deg=0.0)
        req['analysis'] = dict(roi_deg=10, zmax_deg=100, ts_detect=10,
                               windows=[dict(name=r['name'], t0=r['tstart_s'], t1=r['tstop_s']) for r in lc])
        req['reference'] = dict(table='ref.ecsv', label='LAT GRB catalog')
        path = self.write_request(req)
        (path.parent / 'ref.ecsv').write_text(REF)
        r = request.load(path)
        with contextlib.redirect_stdout(io.StringIO()):
            code = report.run(r, out, run_status='complete', stages={'fit': 0, 'report': 0})
        return code, out

    def test_report_completes_when_no_index_is_free(self):
        code, out = self.run_report((9.9, 13.4))                 # as GRB 090227B: TS > 0, index fixed everywhere
        self.assertEqual(code, 0)
        self.assertTrue((out / 'summary.json').is_file())
        self.assertTrue((out / 'report' / 'fig_agent_vs_reference.png').is_file())

    def test_report_completes_when_every_ts_is_zero(self):
        code, out = self.run_report((0.0, 0.0))                  # as GRB 131216A
        self.assertEqual(code, 0)
        self.assertTrue((out / 'summary.json').is_file())

"""Campaign lesson S9-7 (8 Dec 2026): the event report of a faint burst. The spectral-model step refits only windows
with TS >= 25 and N_pred >= 15, so a faint burst has no report/spectral_models.ecsv; the report must say so and list the
windows the step considered instead of stopping on the missing table."""
import json
import unittest

from latent_report import record as RC
from latent_report import render as RD
from latent_report import provenance
from latent_report.reader import Run

from test_latent_report import Base, fill_prose, fixture_run


def faint(run):
    """The fixture run as a faint burst would leave it: no spectral table, no per-window spectra, no headline."""
    (run / 'report' / 'spectral_models.ecsv').unlink()
    for f in (run / 'fits').glob('*_spectra.json'):
        f.unlink()
    s = json.loads((run / 'summary.json').read_text())
    s['products'] = [p for p in s['products'] if not p['path'].endswith('spectral_models.ecsv')]
    s['headline'].pop('spectral_models', None)
    (run / 'summary.json').write_text(json.dumps(s))
    return run


class TestNoSpectralTable(Base):
    def build_faint(self):
        run = faint(fixture_run('GRB260226A_auto', self.base))
        out = run / 'assembled_report'
        out.mkdir()
        return Run(run), out, RC.build(Run(run), out, figures=False)

    def test_part_records_the_considered_windows_from_the_fit_records(self):
        run, out, rec = self.build_faint()
        sp = next(p for p in rec['parts'] if p['key'] == 'spectra')
        self.assertEqual(sp['values']['table_status']['value'], 'not written')
        self.assertEqual(sp['values']['selection']['value'], {'TS_min': 25.0, 'Npred_min': 15})
        rows = next(t for t in sp['tables'] if t['id'] == 'spectra_considered')['rows']
        self.assertTrue(rows)
        for r in rows:
            d = json.loads((run.root / r['source']).read_text())
            self.assertEqual((r['TS'], r['Npred']), (d.get('TS'), d.get('Npred')))   # read, not recomputed

    def test_render_says_no_comparison_and_prints_no_model_table(self):
        run, out, rec = self.build_faint()
        fill_prose(rec)
        rec['_out_dir'] = str(out)
        rec['provenance'] = provenance.build(run, rec)
        rec.pop('_out_dir')
        text = RD.render(rec, '2026-12-08 00:00 UTC', 'LATENT_report_X.json', '0' * 64)
        self.assertIn('wrote no model comparison', text)
        self.assertNotIn('Spectral model comparison (', text)


if __name__ == '__main__':
    unittest.main()

"""Unreviewed extensions on top of a verified run (PI decision 5 Dec 2026). No Fermitools needed."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'src'))

from agenticlat import extensions as X                                    # noqa: E402
from agenticlat.util import sha256                                         # noqa: E402

REPO = Path(__file__).resolve().parents[1]


class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        d = Path(self.tmp.name)
        self.run = d / 'run'
        (self.run / 'report').mkdir(parents=True)
        ph = self.run / 'report' / 'photons.ecsv'
        ph.write_text('# %ECSV 1.0\n# ---\n# datatype:\n# - {name: window, datatype: string}\n'
                      '# - {name: t, datatype: float64}\n# - {name: energy_MeV, datatype: float64}\n'
                      '# - {name: P_GRB, datatype: float64}\n# schema: astropy-2.0\n'
                      'window t energy_MeV P_GRB\nA01 10.0 500.0 0.99\nA01 12.0 2500.0 0.95\nA02 30.0 8000.0 0.5\n'
                      'A02 40.0 3000.0 0.97\n')
        self.summary = dict(run_status='complete', out_dir=str(self.run), event='TEST',
                            products=[dict(path=str(ph), sha256=sha256(ph))])
        (self.run / 'summary.json').write_text(json.dumps(self.summary))
        self.root = d / 'extensions'
        shutil.copytree(REPO / 'extensions' / 'high_energy_photons', self.root / 'high_energy_photons')

    def tearDown(self):
        self.tmp.cleanup()

    def ext(self, *args, name='high_energy_photons'):
        return X.run_extension(name, self.run, list(args), root=self.root)

    def test_example_runs_writes_only_its_folder_and_a_manifest(self):
        self.assertEqual(self.ext('--emin', '1000', '--pmin', '0.9'), 0)
        dest = self.run / 'extensions' / 'high_energy_photons'
        res = json.loads((dest / 'result.json').read_text())
        self.assertEqual(res['result']['n_photons'], 2)
        self.assertIn('unreviewed', res['label'])
        m = json.loads((dest / 'manifest.json').read_text())
        self.assertEqual(m['status'], 'done')
        self.assertIn('report/photons.ecsv', m['inputs_sha256'])
        self.assertIn('run.py', m['code_sha256'])
        self.assertEqual(X.verify_extensions(self.run, root=self.root)[0][1], 'BOUND')

    def test_refused_on_a_run_that_does_not_verify(self):
        (self.run / 'report' / 'photons.ecsv').write_text('edited')
        self.assertEqual(self.ext(), 2)
        self.assertFalse((self.run / 'extensions').exists())

    def test_refused_on_an_incomplete_run(self):
        (self.run / 'summary.json').write_text(json.dumps(dict(self.summary, run_status='partial')))
        self.assertEqual(self.ext(), 2)

    def test_never_overwrites_results(self):
        self.assertEqual(self.ext(), 0)
        self.assertEqual(self.ext(), 2)

    def test_an_extension_that_edits_a_core_product_fails(self):
        bad = self.root / 'bad_edit'
        bad.mkdir()
        (bad / 'extension.json').write_text(json.dumps(dict(name='bad_edit', status='unreviewed')))
        (bad / 'run.py').write_text("def main(run, out, args):\n"
                                    "    p = run.path('report/photons.ecsv')\n"
                                    "    p.write_text(p.read_text() + 'A03 50.0 9000.0 0.99\\n')\n"
                                    "    return {}\n")
        self.assertEqual(self.ext(name='bad_edit'), 1)
        m = json.loads((self.run / 'extensions' / 'bad_edit' / 'manifest.json').read_text())
        self.assertIn('changed core products', m['error'])

    def test_drift_and_code_change_are_reported(self):
        self.assertEqual(self.ext(), 0)
        (self.run / 'extensions' / 'high_energy_photons' / 'photons_selected.ecsv').write_text('x')
        self.assertEqual(X.verify_extensions(self.run, root=self.root)[0][1], 'DRIFTED')
        shutil.rmtree(self.run / 'extensions')
        self.assertEqual(self.ext(), 0)
        with open(self.root / 'high_energy_photons' / 'run.py', 'a') as fh:
            fh.write('\n# edited later\n')
        self.assertEqual(X.verify_extensions(self.run, root=self.root)[0][1], 'CODE_CHANGED')

    def test_reading_outside_the_run_refused(self):
        r = X.Run(self.run)
        with self.assertRaises(ValueError):
            r.path('../outside.txt')

    def test_command_line_passes_arguments_after_double_dash(self):
        from agenticlat.cli import main
        code = main(['ext', 'high_energy_photons', '--out', str(self.run), '--', '--emin', '2800', '--pmin', '0.9'])
        self.assertEqual(code, 0)
        res = json.loads((self.run / 'extensions' / 'high_energy_photons' / 'result.json').read_text())['result']
        self.assertEqual((res['emin_MeV'], res['n_photons']), (2800.0, 1))

    def test_names_and_template(self):
        with self.assertRaises(SystemExit):
            X.load_spec('Bad-Name', root=self.root)
        with self.assertRaises(SystemExit):
            X.load_spec('_template', root=REPO / 'extensions')
        X.load_spec('high_energy_photons')              # the shipped example is well formed


if __name__ == '__main__':
    unittest.main()

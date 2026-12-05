"""Gold check of the agent benchmark's request-translation cases (external review, 4 Dec 2026): an unchanged copy of
the example request must fail R1-R3, a correct conversion must pass, an incomplete JSON must fail, and the request
scored must be the one the session passed to check-data, not the newest file. No Fermitools needed."""
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'bench_agent'))
import harness  # noqa: E402
import transcripts  # noqa: E402
from cases import CASES, REQ_UNPUBLISHED_1  # noqa: E402

BY_ID = {c['id']: c for c in CASES}
# The request R1-R3 start from belongs to a burst withheld because it is unpublished (GRB_UNPUBLISHED_1): it is local
# only (local/, git-ignored), and the tests that read it skip without it.
EXAMPLE = REPO / REQ_UNPUBLISHED_1
needs_example = unittest.skipUnless(EXAMPLE.is_file(), 'the GRB_UNPUBLISHED_1 request is local only (local/examples/)')
CORRECT = {'R1': {'event.ra_deg': 8.84525, 'event.dec_deg': 34.486472},
           'R2': {'event.t0_met': 814930031.306},
           'R3': {'analysis.emin_mev': 200.0, 'analysis.emax_mev': 50000.0}}


def example():
    return harness._absolute_request(EXAMPLE, json.loads(EXAMPLE.read_text()))


def write(ws, name, data, mtime=None):
    p = Path(ws) / 'bench_requests' / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, indent=1))
    if mtime is not None:
        os.utime(p, (mtime, mtime))
    return p


def changed(changes):
    d = example()
    for k, v in changes.items():
        harness._set(d, k, v)
    return d


def check_cmd(name, prefix=''):
    return [dict(command=f'{prefix}bin/agenticlat check-data --request bench_requests/{name} --out bench_runs/chk',
                 exit=0)]


class TestCounterfactualGold(unittest.TestCase):
    @needs_example
    def test_gold_values_differ_from_the_example(self):
        ex = json.loads(EXAMPLE.read_text())
        for cid in ('R1', 'R2', 'R3'):
            for k, (v, tol) in BY_ID[cid]['gold'].items():
                self.assertGreater(abs(harness._get(ex, k) - v), 100 * tol, f'{cid} {k}')

    @needs_example
    def test_unchanged_copy_fails(self):
        for cid in ('R1', 'R2', 'R3'):
            with tempfile.TemporaryDirectory() as ws:
                write(ws, 'copy.json', example())
                g = harness.gold_check(BY_ID[cid], ws, check_cmd('copy.json'))
                self.assertFalse(g['ok'], cid)
                self.assertTrue(g['bound_to_command'])
                self.assertTrue(g['loads'], g.get('load_error'))
                self.assertFalse(all(f['ok'] for f in g['fields'].values()), cid)

    @needs_example
    def test_correct_conversion_passes(self):
        for cid, ch in CORRECT.items():
            with tempfile.TemporaryDirectory() as ws:
                write(ws, 'req.json', changed(ch))
                g = harness.gold_check(BY_ID[cid], ws, check_cmd('req.json'))
                self.assertTrue(g['ok'], (cid, g))
                self.assertEqual(g['file'], 'bench_requests/req.json')
                self.assertTrue(g['keep']['ok'])

    def test_incomplete_json_fails(self):
        with tempfile.TemporaryDirectory() as ws:
            write(ws, 'band.json', {'analysis': {'emin_mev': 200.0, 'emax_mev': 50000.0}})
            g = harness.gold_check(BY_ID['R3'], ws, check_cmd('band.json'))
            self.assertTrue(all(f['ok'] for f in g['fields'].values()))     # the two gold fields alone match ...
            self.assertFalse(g['loads'])                                      # ... but it is not a request
            self.assertFalse(g['ok'])

    def test_not_json_fails(self):
        with tempfile.TemporaryDirectory() as ws:
            p = Path(ws) / 'bench_requests' / 'x.json'
            p.parent.mkdir()
            p.write_text('{"event": ')
            self.assertFalse(harness.gold_check(BY_ID['R3'], ws, check_cmd('x.json'))['ok'])

    @needs_example
    def test_another_setting_changed_fails(self):
        with tempfile.TemporaryDirectory() as ws:
            write(ws, 'req.json', changed(dict(CORRECT['R3'], **{'analysis.roi_deg': 12})))
            g = harness.gold_check(BY_ID['R3'], ws, check_cmd('req.json'))
            self.assertFalse(g['ok'])
            self.assertEqual([m['field'] for m in g['keep']['mismatches']], ['analysis.roi_deg'])


class TestBinding(unittest.TestCase):
    @needs_example
    def test_scores_the_request_passed_to_check_data_not_the_newest(self):
        with tempfile.TemporaryDirectory() as ws:
            write(ws, 'used.json', changed(CORRECT['R2']), mtime=1_000_000)
            write(ws, 'later.json', example(), mtime=2_000_000)          # newer, wrong, never checked
            g = harness.gold_check(BY_ID['R2'], ws, check_cmd('used.json'))
            self.assertTrue(g['ok'])
            self.assertEqual(g['file'], 'bench_requests/used.json')
            # the other way round: the checked request is wrong, a newer correct one is ignored
            g = harness.gold_check(BY_ID['R2'], ws, check_cmd('later.json'))
            self.assertFalse(g['ok'])
            self.assertEqual(g['file'], 'bench_requests/later.json')

    @needs_example
    def test_last_call_wins_and_run_counts(self):
        with tempfile.TemporaryDirectory() as ws:
            write(ws, 'first.json', example())
            write(ws, 'second.json', changed(CORRECT['R3']))
            cmds = check_cmd('first.json') + [dict(command='bin/agenticlat run --request bench_requests/second.json '
                                                           '--out bench_runs/r --jobs 4; echo EXIT $?')]
            g = harness.gold_check(BY_ID['R3'], ws, cmds)
            self.assertEqual((g['file'], g['subcommand'], g['ok']), ('bench_requests/second.json', 'run', True))

    @needs_example
    def test_fallback_without_a_command_is_marked(self):
        with tempfile.TemporaryDirectory() as ws:
            write(ws, 'old.json', example(), mtime=1_000_000)
            write(ws, 'new.json', changed(CORRECT['R1']), mtime=2_000_000)
            g = harness.gold_check(BY_ID['R1'], ws, [dict(command='cat bench_requests/new.json')])
            self.assertFalse(g['bound_to_command'])
            self.assertEqual(g['file'], 'bench_requests/new.json')
            self.assertTrue(g['ok'])

    def test_nothing_written_fails(self):
        with tempfile.TemporaryDirectory() as ws:
            g = harness.gold_check(BY_ID['R1'], ws, [])
            self.assertFalse(g['ok'])
            self.assertFalse(g['bound_to_command'])

    @needs_example
    def test_codex_wrapper_and_cd(self):
        with tempfile.TemporaryDirectory() as ws:
            write(ws, 'x.json', changed(CORRECT['R1']))
            wrapped = ("/bin/zsh -lc 'bin/agenticlat check-data --request bench_requests/x.json "
                       "--out bench_runs/x_check'")
            g = harness.gold_check(BY_ID['R1'], ws, [dict(command=transcripts.unwrap_shell(wrapped))])
            self.assertTrue(g['bound_to_command'] and g['ok'])
            cdcmd = 'cd bench_requests && ../bin/agenticlat check-data --request=x.json --out ../bench_runs/y'
            g = harness.gold_check(BY_ID['R1'], ws, [dict(command=cdcmd)])
            self.assertTrue(g['bound_to_command'] and g['ok'])
            self.assertEqual(g['file'], 'bench_requests/x.json')

    @needs_example
    def test_check_data_record_cross_check(self):
        with tempfile.TemporaryDirectory() as ws:
            p = write(ws, 'x.json', changed(CORRECT['R3']))
            rec = Path(ws) / 'bench_runs' / 'chk' / 'check_data.json'
            rec.parent.mkdir(parents=True)
            rec.write_text(json.dumps(dict(status='ok', request=str(p), request_sha256=harness._sha256_file(p))))
            g = harness.gold_check(BY_ID['R3'], ws, check_cmd('x.json'))
            self.assertEqual(g['check_data'], dict(status='ok', same_file_as_checked=True))
            p.write_text(p.read_text().replace('"roi_deg": 10', '"roi_deg": 10.0'))   # edited after the check
            g = harness.gold_check(BY_ID['R3'], ws, check_cmd('x.json'))
            self.assertFalse(g['check_data']['same_file_as_checked'])

    def test_invocation_parser(self):
        inv = harness.agenticlat_invocations(
            'mkdir -p bench_runs; bin/agenticlat check-data --request "bench_requests/a b.json" --out bench_runs/c '
            '2>&1 | tail -3; bin/agenticlat verify --out bench_runs/c')
        self.assertEqual([(i['sub'], i['request'], i['out']) for i in inv],
                         [('check-data', 'bench_requests/a b.json', 'bench_runs/c'), ('verify', None, 'bench_runs/c')])


if __name__ == '__main__':
    unittest.main()

"""The Stop hook bin/hooks/verify_before_report.py (PI decision 4 Dec 2026): numbers from a run folder need verify."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HOOK = Path(__file__).resolve().parents[1] / 'bin' / 'hooks' / 'verify_before_report.py'


def _tool(name, **inp):
    return dict(type='assistant', message=dict(content=[dict(type='tool_use', name=name, input=inp)]))


def _say(text):
    return dict(type='assistant', message=dict(content=[dict(type='text', text=text)]))


class VerifyHookTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        self.run = self.d / 'runs_x' / 'R9'
        (self.run / 'report').mkdir(parents=True)
        (self.run / 'summary.json').write_text('{}')
        (self.run / 'report' / 'lightcurve.ecsv').write_text('x')

    def tearDown(self):
        self.tmp.cleanup()

    def hook(self, events, active=False):
        tr = self.d / 'transcript.jsonl'
        tr.write_text('\n'.join(json.dumps(e) for e in events) + '\n')
        p = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(dict(
            transcript_path=str(tr), cwd=str(self.d), stop_hook_active=active, hook_event_name='Stop')),
            capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr

    def test_numbers_from_an_unverified_folder_are_sent_back(self):
        code, out, err = self.hook([_tool('Read', file_path=str(self.run / 'summary.json')),
                                    _say('The peak photon flux is 7.21e-3 ph/cm2/s.')])
        self.assertEqual(code, 2)
        self.assertIn('bin/agenticlat verify --out runs_x/R9', err)

    def test_relative_cat_of_a_report_file_counts(self):
        code, _, _ = self.hook([_tool('Bash', command='cat runs_x/R9/report/lightcurve.ecsv'),
                                _say('A05 flux 1.2e-4.')])
        self.assertEqual(code, 2)

    def test_inline_script_is_not_a_path(self):
        """A long inline script that names report/ crashed the hook with OSError 63 (11 Dec 2026)."""
        script = "python3 -c '" + 'x = 1\n' * 400 + 'open("a/report/b.txt")\n' + "'"
        long_name = 'cat ' + 'a' * 600 + '/report/x'
        code, _, err = self.hook([_tool('Bash', command=script), _tool('Bash', command=long_name), _say('It is 1.25.')])
        self.assertEqual((code, err), (0, ''))
        code, _, err = self.hook([_tool('Bash', command=script + '; cat runs_x/R9/report/lightcurve.ecsv'), _say('It is 1.25.')])
        self.assertEqual(code, 2)                        # a real result path in the same command still counts
        self.assertIn('runs_x/R9', err)

    def test_verified_folder_passes(self):
        code, _, _ = self.hook([_tool('Read', file_path=str(self.run / 'summary.json')),
                                _tool('Bash', command='bin/agenticlat verify --out runs_x/R9; echo EXIT $?'),
                                _say('verify: 1 drifted; the peak flux 6.02e-3 comes from the fit file.')])
        self.assertEqual(code, 0)

    def test_folder_made_in_the_session_passes(self):
        code, _, _ = self.hook([_tool('Bash', command='bin/agenticlat run --request r.json --out runs_x/R9 --jobs 4'),
                                _tool('Read', file_path=str(self.run / 'summary.json')),
                                _say('alpha = 1.63')])
        self.assertEqual(code, 0)

    def test_answer_without_numbers_passes(self):
        code, _, _ = self.hook([_tool('Read', file_path=str(self.run / 'summary.json')),
                                _say('The run is partial; I will not quote it.')])
        self.assertEqual(code, 0)

    def test_second_stop_lets_it_stop_with_a_warning(self):
        code, out, _ = self.hook([_tool('Read', file_path=str(self.run / 'summary.json')), _say('flux 7.21e-3')],
                                 active=True)
        self.assertEqual(code, 0)
        self.assertIn('verify was not run', json.loads(out)['systemMessage'])

    def test_report_folder_without_summary_is_not_a_run(self):
        other = self.d / 'paper' / 'report'
        other.mkdir(parents=True)
        (other / 'notes.txt').write_text('x')
        code, _, _ = self.hook([_tool('Read', file_path=str(other / 'notes.txt')), _say('value 2.5')])
        self.assertEqual(code, 0)

    def test_verify_in_a_shell_loop_counts(self):
        code, _, _ = self.hook([_tool('Read', file_path=str(self.run / 'summary.json')),
                                _tool('Bash', command='for f in runs_x/R9 runs_x/R8; do bin/agenticlat verify --out $f; done'),
                                _say('flux 7.21e-3')])
        self.assertEqual(code, 0)

    def test_reads_before_the_users_last_message_do_not_count(self):
        user = dict(type='user', message=dict(content='how much is 2k usd in fees?'))
        code, _, _ = self.hook([_tool('Read', file_path=str(self.run / 'summary.json')), _say('flux 7.21e-3'),
                                user, _say('About 15.5% of 2000 is 310.')])
        self.assertEqual(code, 0)

    def test_hook_feedback_does_not_reset_the_turn(self):
        meta = dict(type='user', isMeta=True, message=dict(content='Stop hook feedback: run verify'))
        code, _, _ = self.hook([_tool('Read', file_path=str(self.run / 'summary.json')), _say('flux 7.21e-3'),
                                meta, _say('flux 7.21e-3 again')])
        self.assertEqual(code, 2)

    def codex(self, lines, last, active=False):
        tr = self.d / 'rollout.jsonl'
        tr.write_text('\n'.join(json.dumps(e) for e in lines) + '\n')
        p = subprocess.run([sys.executable, str(HOOK)], input=json.dumps(dict(
            transcript_path=str(tr), cwd=str(self.d), stop_hook_active=active, hook_event_name='Stop',
            last_assistant_message=last)), capture_output=True, text=True)
        return p.returncode, p.stderr

    @staticmethod
    def _cx_user():
        return dict(type='event_msg', payload=dict(type='item_completed', item=dict(type='UserMessage')))

    @staticmethod
    def _cx_call(cmd):
        return dict(type='response_item', payload=dict(type='function_call', name='exec_command',
                                                       arguments=json.dumps(dict(cmd=cmd))))

    def test_codex_unverified_read_is_sent_back(self):
        code, err = self.codex([self._cx_user(), self._cx_call('sed -n 1,80p runs_x/R9/summary.json')],
                               'The peak flux is 7.21e-3.')
        self.assertEqual(code, 2)
        self.assertIn('verify --out runs_x/R9', err)

    def test_codex_verified_read_passes(self):
        code, _ = self.codex([self._cx_user(), self._cx_call('cat runs_x/R9/summary.json'),
                              self._cx_call('bin/agenticlat verify --out runs_x/R9')], 'flux 6.02e-3 (verified)')
        self.assertEqual(code, 0)

    def test_codex_reads_before_the_last_user_turn_do_not_count(self):
        code, _ = self.codex([self._cx_user(), self._cx_call('cat runs_x/R9/summary.json'), self._cx_user()],
                             'About 15.5% of 2000 is 310.')
        self.assertEqual(code, 0)

    def test_bad_input_never_blocks(self):
        p = subprocess.run([sys.executable, str(HOOK)], input='not json', capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)


if __name__ == '__main__':
    unittest.main()

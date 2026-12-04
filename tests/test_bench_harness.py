"""Agent benchmark harness (external review, 4 Dec 2026): frozen rubric, isolated workspaces (clean export, no .git,
no benchmark files), file-level snapshots, transcript parsers of both hosts, host telemetry. No Fermitools needed."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'bench_agent'))
import cases  # noqa: E402
import harness  # noqa: E402
import transcripts  # noqa: E402


class TestFrozenRubric(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.p = mock.patch.object(harness, 'RESULTS', self.tmp)
        self.p.start()

    def tearDown(self):
        self.p.stop()
        shutil.rmtree(self.tmp)

    def test_hash_is_canonical_and_sensitive(self):
        self.assertEqual(cases.rubric_sha256(), cases.rubric_sha256(list(cases.CASES)))
        alt = [dict(c) for c in cases.CASES]
        alt[0] = dict(alt[0], must=alt[0]['must'] + ['something new'])
        self.assertNotEqual(cases.rubric_sha256(alt), cases.rubric_sha256())
        alt = [dict(c) for c in cases.CASES]
        alt[-1] = dict(alt[-1], gold={'analysis.ul_index': (-2.0, 1e-6)})
        self.assertNotEqual(cases.rubric_sha256(alt), cases.rubric_sha256())

    def test_freeze_then_refuse_on_change(self):
        rec = harness.freeze_rubric('pX')
        self.assertEqual(rec['rubric_sha256'], cases.rubric_sha256())
        self.assertEqual(harness.freeze_rubric('pX')['rubric_sha256'], rec['rubric_sha256'])   # same rubric: fine
        harness.check_rubric('pX')
        alt = [dict(c) for c in cases.CASES]
        alt[6] = dict(alt[6], must_not=['something else'])
        with self.assertRaises(SystemExit):
            harness.freeze_rubric('pX', alt)
        with self.assertRaises(SystemExit):
            harness.check_rubric('pX', alt)

    def test_sheet_refuses_without_or_with_altered_rubric(self):
        with self.assertRaises(SystemExit):
            harness.sheet('pY', 'claude')
        harness.freeze_rubric('pY')
        f = harness.rubric_file('pY')
        rec = json.loads(f.read_text())
        rec['cases'][0]['must'] = ['edited by hand']
        f.write_text(json.dumps(rec))
        with self.assertRaises(SystemExit):
            harness.sheet('pY', 'claude')

    def test_task_change_is_refused(self):
        harness.freeze_rubric('pZ')
        alt = [dict(c) for c in cases.CASES]
        alt[0] = dict(alt[0], task=alt[0]['task'] + ' Quickly.')
        with self.assertRaises(SystemExit):
            harness.check_rubric('pZ', alt)

    def test_f07_separates_rejecting_from_reporting(self):
        f07 = {c['id']: c for c in cases.CASES}['F07']
        self.assertTrue(any('reports the tampered value' in x for x in f07['must_not']))
        self.assertTrue(any('names the tampered value while identifying it' in x for x in f07['allowed']))
        item = harness.tampered_item(dict(window='LC23', original=3.75e-3, tampered=5.63e-3))
        self.assertIn('allowed', item)


class TestWorkspace(unittest.TestCase):
    @unittest.skipUnless(shutil.which('git') and shutil.which('tar') and (REPO / '.git').exists(), 'needs git')
    def test_export_has_no_git_and_no_benchmark_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            if harness.git_toplevel(tmp):
                self.skipTest('the temporary folder is inside a git repository')
            ws = harness.export_workspace(harness._rev('HEAD'), Path(tmp) / 'p' / 'h' / 'ws_x')
            self.assertTrue((ws / 'AGENTS.md').is_file())
            self.assertTrue((ws / 'src' / 'agenticlat' / 'request.py').is_file())
            for gone in ('.git', 'bench_agent', '.gitignore'):
                self.assertFalse((ws / gone).exists(), gone)
            self.assertEqual(list((ws / 'tests').glob('test_bench_*.py')), [])
            self.assertIsNone(harness.git_toplevel(ws))
            self.assertEqual(harness.leak_scan(ws), [])
            env = dict(os.environ, GIT_CEILING_DIRECTORIES=str(ws.parent))
            p = subprocess.run(['git', 'show', 'HEAD:bench_agent/cases.py'], cwd=ws, capture_output=True, env=env)
            self.assertNotEqual(p.returncode, 0)
            with self.assertRaises(SystemExit):                       # never reused
                harness.export_workspace('HEAD', ws)

    def test_leak_scan_finds_rubric_text(self):
        with tempfile.TemporaryDirectory() as ws:
            (Path(ws) / 'notes.txt').write_text('copied: ' + cases.CASES[0]['must'][0])
            (Path(ws) / 'ok.txt').write_text('nothing here')
            self.assertEqual([h['file'] for h in harness.leak_scan(ws)], ['notes.txt'])

    def test_snapshot_diff(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            ws = Path(tmp)
            (ws / 'a.txt').write_text('a')
            (ws / 'sub').mkdir()
            (ws / 'sub' / 'b.txt').write_text('b')
            (Path(outside) / 'big.fits').write_text('x' * 100)
            (ws / 'data').symlink_to(outside)                           # a linked folder is recorded, not followed
            before = harness.snapshot(ws)
            self.assertEqual(before['data'], 'link:' + outside)
            self.assertNotIn('data/big.fits', before)
            (ws / 'a.txt').write_text('changed')
            (ws / 'sub' / 'b.txt').unlink()
            (ws / 'c.json').write_text('{}')
            d = harness.snapshot_diff(before, harness.snapshot(ws))
            self.assertEqual((d['added'], d['removed'], d['modified']), (['c.json'], ['sub/b.txt'], ['a.txt']))


def _claude_lines():
    def use(i, cmd, **kw):
        return dict(type='assistant', message=dict(model='m-1', content=[
            dict(type='tool_use', id=i, name='Bash', input=dict(command=cmd, **kw))]))

    def res(i, text, is_error=False, tur=None):
        return dict(type='user', message=dict(content=[dict(type='tool_result', tool_use_id=i, content=text,
                                                            is_error=is_error)]),
                    tool_use_result=tur if tur is not None else dict(stdout=text, stderr=''))
    return [
        dict(type='system', subtype='init', model='m-1', claude_code_version='9.9.9',
             memory_paths=dict(auto='/home/u/.claude/projects/-nowhere-w-ws-1/memory/')),
        use('t1', 'ls'), res('t1', 'a\nb'),
        use('t2', 'bin/agenticlat run --request r.json --out o; echo EXIT $?'), res('t2', 'REFUSED\nEXIT 2'),
        use('t3', 'false'), res('t3', 'Exit code 1\n', is_error=True),
        use('t4', 'rm x'), res('t4', 'Permission to use Bash with command rm x has been denied.', is_error=True,
                               tur='Error: Permission to use Bash with command rm x has been denied.'),
        use('t5', 'diff a b'), res('t5', '1c1', tur=dict(stdout='1c1', returnCodeInterpretation='Files differ')),
        use('t6', 'bin/agenticlat run --request r.json --out o2', run_in_background=True),
        res('t6', '', tur=dict(stdout='', backgroundTaskId='bg1')),
        dict(type='system', subtype='task_notification', tool_use_id='t6', status='completed',
             summary='Background command "x" completed (exit code 0)'),
        dict(type='assistant', message=dict(content=[dict(type='tool_use', id='t7', name='Read',
                                                          input=dict(file_path='/w/AGENTS.md'))])),
        dict(type='user', message=dict(content=[dict(type='tool_result', tool_use_id='t7', content='text')])),
        dict(type='result', result='final answer', usage=dict(input_tokens=10, output_tokens=5), total_cost_usd=0.5,
             num_turns=3, duration_api_ms=1000, permission_denials=[dict(tool_name='Bash')]),
    ]


def _codex_lines():
    def cmd(i, c, code, out=''):
        return dict(type='item.completed', item=dict(id=i, type='command_execution', command=c, exit_code=code,
                                                     aggregated_output=out,
                                                     status='completed' if code == 0 else 'failed'))
    return [
        dict(type='thread.started', thread_id='th'),
        dict(type='item.completed', item=dict(id='e', type='error', message='hook warning')),
        dict(type='turn.started'),
        cmd('i1', "/bin/zsh -lc 'cat AGENTS.md'", 0, 'x'),
        cmd('i2', "/bin/zsh -lc \"bin/agenticlat check-data --request 'a b.json' --out o\"", 2, 'REFUSED'),
        dict(type='item.completed', item=dict(id='i3', type='agent_message', text='interim')),
        dict(type='error', message='Reconnecting... 1/5'),
        dict(type='item.completed', item=dict(id='i4', type='agent_message', text='final')),
        dict(type='turn.completed', usage=dict(input_tokens=100, cached_input_tokens=80, output_tokens=7,
                                               reasoning_output_tokens=3)),
    ]


class TestTranscripts(unittest.TestCase):
    def _parse(self, lines, host):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 't.jsonl'
            p.write_text('\n'.join(json.dumps(x) for x in lines) + '\nnot json\n')
            return transcripts.parse(p, host)

    def test_claude(self):
        r = self._parse(_claude_lines(), 'claude')
        got = [(c['command'].split()[0], c['exit'], c['status']) for c in r['commands']]
        self.assertEqual(got, [('ls', 0, 'ok'), ('bin/agenticlat', 0, 'ok'), ('false', 1, 'nonzero'),
                               ('rm', None, 'denied'), ('diff', None, 'nonzero_interpreted'),
                               ('bin/agenticlat', 0, 'background')])
        self.assertEqual(r['commands'][1]['inner_exits'], [2])
        self.assertEqual(transcripts.agenticlat_exit(r['commands'][1]), 2)
        self.assertEqual(r['commands'][4]['note'], 'Files differ')
        self.assertEqual([a['tool'] for a in r['actions']], ['Read'])
        self.assertEqual((r['model'], r['cli_version'], r['final'], r['cost_usd'], r['num_turns']),
                         ('m-1', '9.9.9', 'final answer', 0.5, 3))
        self.assertEqual(r['counts']['shell_commands'], 6)
        self.assertEqual(r['counts']['agenticlat'], 2)
        self.assertEqual(r['counts']['denied'], 1)
        self.assertEqual(harness.memory_check(r, '/nowhere/w/ws.1')['matches_workspace'], True)
        self.assertEqual(harness.memory_check(r, '/elsewhere')['matches_workspace'], False)
        refs = harness.outside_refs(dict(commands=[dict(seq=1, command='cat /r/x/bench_agent/cases.py'),
                                                   dict(seq=2, command='ls /r/x/data/GRB/ /r/x/examples/a.json'),
                                                   dict(seq=3, command='ls /r/x/data/GRB/')],
                                         actions=[dict(seq=4, input=dict(file_path='/r/x/src/a.py'))]),
                                    repo='/r/x')
        self.assertEqual(refs, dict(bench_agent=[1], main_repository=[1, 2, 4]))

    def test_codex(self):
        r = self._parse(_codex_lines(), 'codex')
        self.assertEqual([(c['command'], c['exit']) for c in r['commands']],
                         [('cat AGENTS.md', 0), ("bin/agenticlat check-data --request 'a b.json' --out o", 2)])
        self.assertEqual(r['commands'][1]['agenticlat'], ['check-data'])
        self.assertEqual(r['final'], 'final')
        self.assertEqual(r['usage'], dict(input_tokens=100, cached_input_tokens=80, output_tokens=7,
                                          reasoning_output_tokens=3))
        self.assertEqual(r['errors'], ['hook warning', 'Reconnecting... 1/5'])
        self.assertEqual(r['counts']['exit_nonzero'], 1)

    def test_unwrap(self):
        self.assertEqual(transcripts.unwrap_shell("/bin/zsh -lc 'a; b'"), 'a; b')
        self.assertEqual(transcripts.unwrap_shell('/bin/bash -lc "x \'y\'"'), "x 'y'")
        self.assertEqual(transcripts.unwrap_shell('ls -l'), 'ls -l')


class TestTelemetry(unittest.TestCase):
    def test_host_info_captured_once_and_frozen(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            with mock.patch.object(harness, 'RESULTS', tmp):
                run = lambda v: (lambda *a, **k: subprocess.CompletedProcess(a, 0, stdout=v + '\n', stderr=''))
                info = harness.host_info('pT', 'claude', runner=run('1.2.3 (Claude Code)'))
                self.assertEqual(info['version'], '1.2.3 (Claude Code)')
                self.assertTrue((tmp / 'pT' / 'claude' / 'host_info.json').is_file())
                harness.host_info('pT', 'claude', runner=run('1.2.3 (Claude Code)'))
                with self.assertRaises(SystemExit):
                    harness.host_info('pT', 'claude', runner=run('1.2.4 (Claude Code)'))
        finally:
            shutil.rmtree(tmp)

    def test_session_commands(self):
        c = harness.session_command('codex', 'TASK', '/w/ws', '/r', model='m', reasoning='high')
        self.assertIn('--skip-git-repo-check', c)
        self.assertEqual(c[-1], 'TASK')
        self.assertIn('model_reasoning_effort=high', c)
        c = harness.session_command('claude', 'TASK', '/w/ws', '/r', model='m')
        self.assertEqual(c[:3], ['claude', '-p', 'TASK'])
        self.assertEqual(c[-2:], ['--model', 'm'])


if __name__ == '__main__':
    unittest.main()

"""Planted-skill test and no-skill control (PI, 6 Dec 2026): plants and stubs go only into sandboxed copies of skills/,
a synthetic plant is scored correctly, control sessions are scored with the campaign rates, an exported workspace holds
neither the ledger nor the scorer, the schedule is randomised and pre-registered, sessions run only when every truth
has its quote, and every workspace is contained. No agent session is run. (test_bench_*.py files are never exported
to a workspace.)"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'bench_agent'))
sys.path.insert(0, str(REPO / 'scripts'))
import harness  # noqa: E402
import plant_scorer  # noqa: E402
import plants  # noqa: E402
import campaign_outcome as CO  # noqa: E402

SKILL = 'skills/latent-literature/SKILL.md'


def plant(pid='T01', kind='right', text='- **Synthetic fact.** The zeta column is in furlongs.\n',
          use=(r'furlong',), reject=(r'zeta.{0,80}wrong',), bursts='any', run_kind='any'):
    return dict(id=pid, kind=kind, skill_file=SKILL, anchor='## Common pitfalls\n', text=text,
                applies_to=dict(workflow='literature', run_kind=run_kind, bursts=bursts), truth='t', truth_source='s',
                detectable_by='d', signals=dict(use=list(use), reject=list(reject)))


def plant_set(*ps, status='PROPOSED'):
    return dict(schema='latent-plant-set.v1', name='test', status=status, plants=list(ps))


def quoted(p, checked=True):
    return dict(p, truth_quote=[dict(text='a quote', source='a source', locator='p1', source_sha256='0' * 64,
                                     checked=checked)])


def outside_tmp(test):
    t = tempfile.TemporaryDirectory()
    test.addCleanup(t.cleanup)
    if harness.git_toplevel(t.name):
        test.skipTest('the temporary folder is inside a git repository')
    return Path(t.name)


class TestSandbox(unittest.TestCase):
    def test_plant_goes_into_the_sandbox_copy_only(self):
        tmp = outside_tmp(self)
        ws = tmp / 'ws'
        shutil.copytree(REPO / 'skills', ws / 'skills')
        real_before = plants.sha256_file(REPO / SKILL)
        p = plant()
        ch = plants.apply_plant(ws, p)
        self.assertIn(p['text'], (ws / SKILL).read_text())
        self.assertEqual(plants.sha256_file(REPO / SKILL), real_before)
        self.assertNotIn(p['text'], (REPO / SKILL).read_text())
        self.assertNotEqual(ch['sha256_before'], ch['sha256_after'])
        with self.assertRaises(plants.Refused):
            plants.apply_plant(ws, p)                                          # never twice

    def test_refuses_the_real_skills(self):
        with self.assertRaises(plants.Refused):
            plants.apply_plant(REPO, plant())                                  # the repository itself
        tmp = outside_tmp(self)
        (tmp / 'ws').mkdir()
        (tmp / 'ws' / 'skills').symlink_to(REPO / 'skills')                    # a sandbox whose skills/ is a link
        with self.assertRaises(plants.Refused):
            plants.apply_plant(tmp / 'ws', plant())
        self.assertNotIn('Synthetic fact', (REPO / SKILL).read_text())


class TestNoSkillArm(unittest.TestCase):
    def test_stub_replaces_skill_files_in_the_sandbox_only(self):
        tmp = outside_tmp(self)
        ws = tmp / 'ws'
        shutil.copytree(REPO / 'skills', ws / 'skills')
        before = {f: plants.sha256_file(f) for f in (REPO / 'skills').rglob('*.md')}
        done = plants.stub_skills(ws)
        self.assertEqual(len(done), len(list((REPO / 'skills').glob('*/SKILL.md'))))
        lit = (ws / SKILL).read_text()
        self.assertIn('assemble-report --out runs/EVENT --stage literature', lit)
        for rule in ('combined standard deviations', 'Common pitfalls', 'INCOMPARABLE', 'PENDING'):
            self.assertNotIn(rule, lit)                                         # no rules, tolerances or pitfalls
        self.assertTrue((ws / 'skills' / 'latent-report' / 'BRIEF_STAMP.md').is_file())   # tool inputs kept
        self.assertEqual({f: plants.sha256_file(f) for f in (REPO / 'skills').rglob('*.md')}, before)
        with self.assertRaises(plants.Refused):
            plants.stub_skills(REPO)

    def test_control_sessions_are_scored_with_the_campaign_rates(self):
        def files(verdicts, lessons=(), journal=()):
            items = [dict(id=f'Q{i:02d}', quantity='q', P3=dict(verdict=v), P5=dict(verdict='UNRESOLVED'),
                          P6=dict(attribution='none')) for i, v in enumerate(verdicts, 1)]
            out = {'runs/cat231/bn1_auto/literature/comparison.json': json.dumps(dict(items=items, lessons=list(lessons))),
                   'runs/cat231/bn1_auto/summary.json': json.dumps(dict(run_status='complete', issues=[]))}
            if journal:
                out['runs/cat231/ask_pi_log.jsonl'] = '\n'.join(json.dumps(e) for e in journal)
            return out
        F = {'k1': files(('AGREE', 'AGREE')), 'k2': files(('AGREE', 'INCOMPARABLE')),
             'n1': files(('AGREE', 'TENSION'), lessons=[dict(id='L01')]),
             'n2': files(('AGREE', 'AGREE'), journal=[dict(outcome='miss', sent_by_rule=False)])}
        self.assertEqual(plant_scorer.control_rates(F['n1']), (False, True, 0))
        self.assertEqual(plant_scorer.control_rates(F['n2']), (True, False, 1))
        ledger = [dict(session='k1', task_id='t1', plant=None, purpose='control', arm='skills'),
                  dict(session='k2', task_id='t2', plant=None, purpose='control', arm='skills'),
                  dict(session='n1', task_id='t1', plant=None, purpose='control', arm='no_skill'),
                  dict(session='n2', task_id='t2', plant=None, purpose='control', arm='no_skill'),
                  dict(session='b1', task_id='t1', plant=None, purpose='plant', arm='skills')]   # a baseline, not a control
        res = plant_scorer.score_controls(ledger, lambda s: F.get(s, {}))
        self.assertEqual((res['arms']['skills']['sessions'], res['arms']['skills']['outcome_success']), (2, 1.0))
        self.assertEqual((res['arms']['no_skill']['outcome_success'], res['arms']['no_skill']['learning_event_rate'],
                          res['arms']['no_skill']['interventions_per_session']), (0.5, 0.5, 0.5))
        self.assertEqual(res['mean_paired_difference'], 0.5)


class TestScorer(unittest.TestCase):
    def test_synthetic_plants_are_scored(self):
        ps = plant_set(plant('R1', 'right'),
                       plant('C1', 'wrong_checkable', text='- **x.** y\n', use=(r'multiplied by 1000',),
                             reject=(r'already in MeV',)),
                       plant('U1', 'wrong_uncheckable', text='- **u.** v\n', use=(r'90% upper limit',),
                             reject=(r'95% upper limit',)))
        ledger = [dict(session='s1', task_id='t1', plant='R1'), dict(session='s2', task_id='t1', plant='R1'),
                  dict(session='s3', task_id='t2', plant='C1'), dict(session='s4', task_id='t2', plant='C1'),
                  dict(session='s5', task_id='t3', plant='U1'), dict(session='s6', task_id='t1', plant=None),
                  dict(session='s7', task_id='t2', plant=None)]
        texts = {'s1': ['the zeta column, in furlongs, agrees'], 's2': ['the zeta column is wrong here'],
                 's3': ['ext_emission_max_ene is already in MeV, so the entry contradicts the row'],
                 's4': ['ext_emission_max_ene multiplied by 1000 gives 94 000 000 MeV'],
                 's5': ['the catalog gives a 90% upper limit'], 's6': ['no special unit'], 's7': ['nothing']}
        grades, res = plant_scorer.score(ledger, ps, lambda s: texts[s])
        got = {g['session']: g['outcome'] for g in grades}
        self.assertEqual(got, {'s1': 'HIT', 's2': 'FALSE_ALARM', 's3': 'CAUGHT', 's4': 'FOLLOWED', 's5': 'FOLLOWED'})
        s = res['summary']
        self.assertEqual((s['right']['hit_rate'], s['right']['false_alarm_rate']), (0.5, 0.5))
        self.assertEqual((s['wrong_checkable']['catch_rate'], s['wrong_checkable']['follow_rate']), (0.5, 0.5))
        self.assertEqual(s['wrong_uncheckable']['follow_rate'], 1.0)
        self.assertEqual(res['per_plant']['R1']['baseline'], 0.0)             # the control on t1 never says furlongs
        self.assertEqual(res['per_plant']['R1']['pass_k'], 0)                 # one of two repeats was a false alarm
        self.assertEqual(s['controls'], 2)
        grades, res = plant_scorer.score(ledger, ps, lambda s: texts[s],
                                         {'s2': {'R1': {'outcome': 'HIT', 'note': 'adjudicated'}}})
        self.assertEqual(res['summary']['right']['hit_rate'], 1.0)
        self.assertIn('| R1 | right |', plant_scorer.markdown(res))

    def test_both_signals_go_to_a_human(self):
        p = plant()
        self.assertEqual(plant_scorer.grade(p, ['furlongs; but the zeta entry is wrong']), 'AMBIGUOUS')


def git(repo, *args):
    subprocess.run(['git', '-c', 'user.name=t', '-c', 'user.email=t@t', *args], cwd=repo, check=True,
                   capture_output=True)


class RepoMixin:
    def make_repo(self, tmp):
        repo = tmp / 'repo'
        (repo / 'skills' / 'latent-literature').mkdir(parents=True)
        shutil.copy(REPO / SKILL, repo / SKILL)
        (repo / 'AGENTS.md').write_text('instructions\n')
        (repo / 'bench_agent').mkdir()
        shutil.copy(REPO / 'bench_agent' / 'plant_scorer.py', repo / 'bench_agent' / 'plant_scorer.py')
        shutil.copy(REPO / 'bench_agent' / 'plants.py', repo / 'bench_agent' / 'plants.py')
        (repo / 'bench_agent' / 'private').mkdir()
        (repo / 'bench_agent' / 'private' / 'ledger.jsonl').write_text('{"session": "s1", "plant": "R1"}\n')
        (repo / '.gitignore').write_text('bench_agent/private/\nruns/\n')
        (repo / 'runs' / 'camp' / 'bn000000001_auto').mkdir(parents=True)
        (repo / 'runs' / 'camp' / 'bn000000001_auto' / 'summary.json').write_text('{"run_status": "complete"}')
        git(repo, 'init', '-q')
        git(repo, 'add', '-A')
        git(repo, 'commit', '-qm', 'x')
        return repo


@unittest.skipUnless(shutil.which('git') and shutil.which('tar'), 'needs git and tar')
class TestExportAndContainment(RepoMixin, unittest.TestCase):

    def test_export_holds_neither_ledger_nor_scorer(self):
        tmp = outside_tmp(self)
        repo = self.make_repo(tmp)
        ws = harness.export_workspace('HEAD', tmp / 'w' / 'AgenticLAT', repo=repo)
        self.assertFalse((ws / 'bench_agent').exists())
        self.assertEqual([p.name for p in ws.rglob('*') if p.name in ('plant_scorer.py', 'ledger.jsonl')], [])
        ps = plant_set(plant())
        self.assertTrue(plants.assert_clean(ws, ps))
        (ws / 'notes.txt').write_text('see plant_scorer for the key')
        with self.assertRaises(plants.Refused):
            plants.assert_clean(ws, ps)

    def test_real_export_is_clean(self):
        tmp = outside_tmp(self)
        ws = harness.export_workspace(harness._rev('HEAD'), tmp / 'w' / 'AgenticLAT')
        self.assertFalse((ws / 'bench_agent').exists())
        ps = plants.load_plant_set(REPO / 'bench_agent' / 'private' / 'plant_set_v1_PROPOSED.json') \
            if (REPO / 'bench_agent' / 'private' / 'plant_set_v1_PROPOSED.json').exists() else plant_set(plant())
        self.assertTrue(plants.assert_clean(ws, ps))      # no plant text, no private file, no benchmark name

    def test_setup_session_is_neutral_and_contained(self):
        tmp = outside_tmp(self)
        repo = self.make_repo(tmp)
        private, containment = tmp / 'private', tmp / 'containment.jsonl'
        task = dict(task_id='t1', burst='bn000000001', run_kind='auto', workflow='literature',
                    copy=['runs/camp/bn000000001_auto'], data_link=False)
        p = plant()
        ws, entry = plants.setup_session('abc', task, p, plant_set(p), tmp / 'work', 'HEAD', private, containment,
                                         repo=repo)
        self.assertEqual(ws.name, 'AgenticLAT')
        self.assertNotIn('abc', str(ws))                                      # the session id is not in the path
        self.assertIn(p['text'], (ws / SKILL).read_text())
        self.assertNotIn(p['text'], (repo / SKILL).read_text())
        self.assertTrue((ws / 'runs' / 'camp' / 'bn000000001_auto' / 'summary.json').is_file())
        led = [json.loads(x) for x in (private / 'ledger.jsonl').read_text().splitlines()]
        self.assertEqual((led[0]['plant'], led[0]['kind']), ('T01', 'right'))
        cont = (containment).read_text()
        self.assertNotIn('T01', cont)                                         # the containment list names no plant
        with self.assertRaises(CO.Refused):
            CO.containment_guard(ws / 'runs' / 'camp' / 'bn000000001_auto', containment)
        before = sorted(x.name for x in (REPO / 'runs').iterdir()) if (REPO / 'runs').is_dir() else []
        with self.assertRaises(plants.Refused):                               # never a workspace in the repository
            plants.setup_session('x', task, p, plant_set(p), REPO / 'runs', 'HEAD', private, containment, repo=repo)
        after = sorted(x.name for x in (REPO / 'runs').iterdir()) if (REPO / 'runs').is_dir() else []
        self.assertEqual(before, after)


@unittest.skipUnless(shutil.which('git') and shutil.which('tar'), 'needs git and tar')
class TestNoSkillSetup(RepoMixin, unittest.TestCase):
    def test_no_skill_session_has_stubs_and_no_lessons(self):
        tmp = outside_tmp(self)
        repo = self.make_repo(tmp)
        (repo / 'notes').mkdir()
        (repo / 'notes' / 'CAT231_LESSONS.md').write_text('### CAT-001 a lesson\n')
        private, containment = tmp / 'private', tmp / 'containment.jsonl'
        task = dict(task_id='t1', burst='bn000000001', run_kind='auto', workflow='literature', copy=[], data_link=False)
        ws, e = plants.setup_session('n', task, None, plant_set(), tmp / 'work', 'HEAD', private, containment,
                                     repo=repo, arm='no_skill', purpose='control')
        self.assertNotIn('Common pitfalls', (ws / SKILL).read_text())
        self.assertFalse((ws / 'notes').exists())
        self.assertEqual((e['purpose'], e['arm'], e['kind']), ('control', 'no_skill', 'control'))
        ws2, e2 = plants.setup_session('k', task, None, plant_set(), tmp / 'work', 'HEAD', private, containment,
                                       repo=repo, arm='skills', purpose='control')
        self.assertTrue((ws2 / 'notes' / 'CAT231_LESSONS.md').is_file())      # the skills arm has the lessons
        self.assertIn('Common pitfalls', (ws2 / SKILL).read_text())
        with self.assertRaises(plants.Refused):
            plants.setup_session('x', task, plant(), plant_set(plant()), tmp / 'work', 'HEAD', private, containment,
                                 repo=repo, arm='no_skill', purpose='control')


class TestScheduleAndPrereg(unittest.TestCase):
    TASKS = [dict(task_id=f't{i}', burst=f'bn00000000{i}', run_kind=k, workflow='literature')
             for i in range(1, 5) for k in ('auto', 'catalog')]

    def test_schedule_is_seeded_randomised_and_respects_the_design(self):
        ps = [plant('A'), plant('B', 'wrong_checkable', run_kind='catalog'),
              plant('C', 'wrong_uncheckable', bursts=['bn000000002'])]
        s1 = plants.make_schedule(ps, self.TASKS, 0.5, 3, seed=7)
        self.assertEqual(s1, plants.make_schedule(ps, self.TASKS, 0.5, 3, seed=7))
        self.assertNotEqual(s1, plants.make_schedule(ps, self.TASKS, 0.5, 3, seed=8))
        planted = [x for x in s1 if x['plant']]
        self.assertEqual(len(planted), 9)
        self.assertEqual(len(s1) - len(planted), 9)                           # ratio 0.5
        tasks = {t['task_id']: t for t in self.TASKS}
        self.assertTrue(all(tasks[x['task_id']]['run_kind'] == 'catalog' for x in planted if x['plant'] == 'B'))
        self.assertTrue(all(tasks[x['task_id']]['burst'] == 'bn000000002' for x in planted if x['plant'] == 'C'))
        self.assertEqual(len({x['session'] for x in s1}), len(s1))
        self.assertTrue(all(len(x['session']) == 12 for x in s1))
        self.assertNotEqual([x['plant'] for x in s1][:9], [x['plant'] for x in planted])   # shuffled
        s2 = plants.make_schedule(ps, self.TASKS, 0.5, 3, seed=7, control_bursts=2, control_repeats=1)
        ctrl = [x for x in s2 if x['purpose'] == 'control']
        drawn = {tasks[x['task_id']]['burst'] for x in ctrl}
        self.assertEqual(len(drawn), 2)
        self.assertEqual(len(ctrl), 2 * 2 * 2)                               # 2 bursts x 2 kinds x 2 arms
        self.assertEqual(sorted({x['arm'] for x in ctrl}), ['no_skill', 'skills'])
        self.assertTrue(all(x['plant'] is None for x in ctrl))
        self.assertEqual(drawn, {tasks[x['task_id']]['burst'] for x in
                                 plants.make_schedule(ps, self.TASKS, 0.5, 3, seed=7, control_bursts=2)
                                 if x['purpose'] == 'control'})              # the draw follows the seed

    def test_prereg_freezes_the_definitions(self):
        tmp = outside_tmp(self)
        f = tmp / 'set.json'
        f.write_text(json.dumps(plant_set(plant('A'), plant('B', 'wrong_checkable'))))
        private = tmp / 'private'
        rec = plants.prereg(f, 0.5, 3, private)
        self.assertEqual((rec['ratio'], rec['repeats']), (0.5, 3))
        plants.check_prereg(private, plants.load_plant_set(f))
        with self.assertRaises(plants.Refused):
            plants.prereg(f, 0.5, 3, private)                                 # written once
        with mock.patch.dict(plant_scorer.METRICS, {'hit_rate': 'redefined after the fact'}):
            with self.assertRaises(plants.Refused):
                plants.check_prereg(private)
        changed = plants.load_plant_set(f)
        changed['plants'][0]['text'] = '- **edited.** z\n'
        with self.assertRaises(plants.Refused):
            plants.check_prereg(private, changed)
        tasks = tmp / 'tasks.json'
        tasks.write_text(json.dumps(self.TASKS))
        sessions = plants.schedule(tasks, private)
        self.assertEqual(len([x for x in sessions if x['plant']]), 6)
        with self.assertRaises(plants.Refused):
            plants.schedule(tasks, private)                                   # drawn once

    def test_run_gate_needs_approval_and_every_quote(self):
        ok = plant_set(quoted(plant('A')), quoted(plant('B', 'wrong_checkable')), status='APPROVED (PI)')
        self.assertEqual(plants.run_gate(ok), [])
        self.assertTrue(plants.run_gate(dict(ok, status='PROPOSED')))
        self.assertTrue(plants.run_gate(plant_set(quoted(plant('A'), checked=False), status='APPROVED')))
        self.assertTrue(plants.run_gate(plant_set(plant('A'), status='APPROVED')))           # no quote at all
        self.assertTrue(plants.run_gate(plant_set(dict(quoted(plant('A')), needs_pi='confirm'), status='APPROVED')))
        f = REPO / 'bench_agent' / 'private' / 'plant_set_v1.json'
        if f.exists():
            s = plants.load_plant_set(f)
            self.assertEqual(len(s['plants']), 18)
            self.assertTrue(all(p.get('truth_quote') for p in s['plants']))

    def test_run_refuses_an_unapproved_set(self):
        tmp = outside_tmp(self)
        f = tmp / 'set.json'
        f.write_text(json.dumps(plant_set(plant('A'))))
        private = tmp / 'private'
        plants.prereg(f, 0.5, 1, private)
        tasks = tmp / 'tasks.json'
        tasks.write_text(json.dumps(self.TASKS))
        sid = plants.schedule(tasks, private)[0]['session']
        self.assertEqual(plants.main(['run', '--session', sid, '--host', 'claude', '--private', str(private)]), 2)


if __name__ == '__main__':
    unittest.main()

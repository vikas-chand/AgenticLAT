"""Campaign metrics of paper 2 (PI, 6 Dec 2026): the outcome-record schema, the three rates (outcome success, learning
event, intervention), the record builder, the skill-bloat check, the Ask-PI log
and the metrics script, on small synthetic runs and logs. No Fermitools and no network."""
import copy
import hashlib
import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

from support import ROOT, FileCase

try:
    import jsonschema
except ImportError:
    jsonschema = None

sys.path.insert(0, str(ROOT / 'scripts'))
import campaign_outcome as CO  # noqa: E402
import campaign_metrics as CM  # noqa: E402
import ask_pi_log as AP  # noqa: E402


def item(i, verdict, quantity='q'):
    return {'id': f'Q{i:02d}', 'quantity': quantity, 'P3': {'verdict': verdict}}


def write_run(base, name='bn000000001_auto', label='BLIND_FROZEN', verdicts=('AGREE', 'AGREE', 'INCOMPARABLE'),
              lessons=(), reruns=(), status='complete', issues=()):
    run = Path(base) / 'camp' / name
    (run / 'literature').mkdir(parents=True)
    (run / 'summary.json').write_text(json.dumps({'run_status': status, 'event': 'GRB000000A', 'made_utc':
                                                  '2026-12-06T10:30:00Z', 'issues': list(issues)}))
    (run / 'check_data.json').write_text(json.dumps({'utc': '2026-12-06T10:00:00Z'}))
    (run / 'literature' / 'P0_frozen.json').write_text(json.dumps({
        'P0_STATUS': label, 'frozen_utc': '2026-12-06T11:00:00Z',
        'engine': {'commit_record': 'engine 082c1ae; HEAD 96d91a9', 'code_sha256': 'a' * 64, 'unchanged_since_run': True}}))
    (run / 'literature' / 'comparison.json').write_text(json.dumps({
        'event': 'GRB000000A', 'compared_utc': '2026-12-06T11:30:00Z',
        'items': [item(i + 1, v) for i, v in enumerate(verdicts)], 'reruns': list(reruns), 'lessons': list(lessons)}))
    return run


CATALOGUE = """# lessons
### CAT-001 first
<!-- key: GRB000000A/L01; trigger: x; comparison sha256 0 -->
- **Fix.** y
### CAT-002 second
<!-- key: GRB999999A/L01; trigger: z; comparison sha256 0 -->
- **Recurrence.** GRB000000A (run `r`, items Q01): w (recurrence key GRB000000A/L02)
"""
LESSONS = [{'id': 'L01', 'proposed_skill_change': {'file': 'skills/latent-literature/SKILL.md', 'change': 'c',
                                                  'status': 'PROPOSED: awaits the PI'}},
           {'id': 'L02', 'dedup_of': 'CAT-002', 'proposed_skill_change': {'file': 'skills/x', 'change': 'd',
                                                                         'status': 'PROPOSED'}}]
VERIFY_OK = CO.parse_verify('verify: 12 bound, 0 drifted, 0 missing (GRB000000A, summary made x)', 0)


def build(run, **kw):
    kw.setdefault('wave', 1)
    kw.setdefault('order', 1)
    kw.setdefault('verify', VERIFY_OK)
    kw.setdefault('literature_valid', True)
    kw.setdefault('catalogue_text', CATALOGUE)
    kw.setdefault('skills', ('b' * 64, 5))
    return CO.build_record(run, **kw)


class TestSchemaAndRule(unittest.TestCase):
    @unittest.skipIf(jsonschema is None, 'optional jsonschema is not installed')
    def test_schema_is_valid_and_synthetic_records_pass(self):
        schema = json.loads(CO.SCHEMA.read_text())
        jsonschema.Draft7Validator.check_schema(schema)
        for r in CM.synthetic_log(12):
            self.assertEqual(CO.schema_problems(r), [], r['record_id'])

    @unittest.skipIf(jsonschema is None, 'optional jsonschema is not installed')
    def test_schema_refuses_bad_records_and_events(self):
        r = CM.synthetic_log(3)[0]
        bad = copy.deepcopy(r)
        del bad['skills']
        self.assertTrue(CO.schema_problems(bad))
        bad = copy.deepcopy(r)
        bad['purpose'] = 'unknown_purpose'
        self.assertTrue(CO.schema_problems(bad))
        ev = AP.make_event(campaign='c', burst='bn1', kind='auto', step='literature', question='a question here',
                           outcome='hit', rung='step_skill', citations=[], action='applied')
        self.assertTrue(any('citations' in p for p in AP.event_problems(ev)))       # a hit cites something
        ev = dict(ev, outcome='miss', rung='none', asked_pi=False)
        self.assertTrue(any('asked_pi' in p for p in AP.event_problems(ev)))       # a miss reached the PI

    def test_three_rates(self):
        base = CM.synthetic_log(1)[0]
        base.update(run_status='complete', lessons=[], skill_changes=[], ask_pi=[], interventions=[])
        blk = base['reproduction'] or base['literature']
        blk.update(valid=True, counts=dict(AGREE=3, TENSION=0, INCOMPARABLE=1, PENDING=1), tension_items=[])
        rate = lambda r: CO.rates(r)
        s, out, learn, iv, n_iv, suff = rate(base)
        self.assertEqual((s, out['all_agree'], learn, iv, suff), (True, True, False, False, True))
        tension = dict(id='Q02', quantity='q', P5='UNRESOLVED', attribution='none', excused=False)
        r = copy.deepcopy(base)
        b = r['reproduction'] or r['literature']
        b['counts']['TENSION'], b['tension_items'] = 1, [tension]
        self.assertEqual(rate(r)[0], False)                                       # unresolved TENSION
        b['tension_items'] = [dict(tension, P5='EXPLAINED', attribution='our-bug', excused=False)]
        self.assertEqual(rate(r)[0], False)                                       # resolved, but ours
        b['tension_items'] = [dict(tension, P5='EXPLAINED', attribution='convention', excused=True)]
        s, out, *_ = rate(r)
        self.assertEqual((s, out['all_agree'], out['tension_excused']), (True, False, ['Q02']))   # resolved, not ours
        r = copy.deepcopy(base)
        (r['reproduction'] or r['literature'])['counts'].update(AGREE=0, TENSION=0)
        self.assertIsNone(rate(r)[0])                                             # nothing comparable (PENDING out)
        r = copy.deepcopy(base)
        r['lessons'] = [dict(id='CAT-009', status='new', key=None, source='t')]
        s, _, learn, _, _, suff = rate(r)
        self.assertEqual((s, learn, suff), (True, True, False))                   # a learning event, outcome kept
        r['lessons'] = [dict(id='CAT-001', status='recurrence', key=None, source='t')]
        self.assertFalse(rate(r)[2])                                              # a recurrence is not one
        r['interventions'] = [dict(kind='correction', ref=None, note='PI corrected the tolerance')]
        s, _, _, iv, n_iv, _ = rate(r)
        self.assertEqual((s, iv, n_iv), (True, True, 1))                          # reported apart from the outcome
        r['run_status'] = 'partial'
        self.assertEqual(rate(r)[0], False)
        r = copy.deepcopy(base)
        r['reproduction'] = r['literature'] = None
        self.assertIsNone(rate(r)[0])
        self.assertEqual(set(CO.RATES), {'outcome_success', 'learning_event', 'intervention', 'sufficient'})

    def test_skills_version_is_content_addressed(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / 'a').mkdir()
            (Path(t) / 'a' / 'SKILL.md').write_text('x')
            v1 = CO.skills_version(t)
            (Path(t) / 'a' / 'SKILL.md').write_text('y')
            v2 = CO.skills_version(t)
            self.assertNotEqual(v1[0], v2[0])
            self.assertEqual(v1[1], 1)


class TestRecordBuilder(FileCase):
    def test_auto_run_record(self):
        run = write_run(self.base, lessons=LESSONS)
        rec = build(run, ask_pi=[AP.make_event(campaign='camp', burst='bn000000001', kind='auto', step='literature',
                                               question='which tolerance for an arrival time', outcome='miss',
                                               rung='none', citations=[], action='asked: printed precision?')])
        self.assertEqual(CO.schema_problems(rec), [])
        self.assertEqual((rec['burst'], rec['run_kind'], rec['campaign']), ('bn000000001', 'auto', 'camp'))
        self.assertIsNone(rec['reproduction'])
        self.assertEqual(rec['literature']['scoring'], 'BLIND')
        self.assertEqual(rec['literature']['counts'], dict(AGREE=2, TENSION=0, INCOMPARABLE=1, PENDING=0))
        self.assertEqual([(x['id'], x['status']) for x in rec['lessons']], [('CAT-001', 'new'), ('CAT-002', 'recurrence')])
        self.assertEqual([x['id'] for x in rec['skill_changes']], ['SC-CAT-001'])   # a recurrence proposes no new change
        self.assertEqual(rec['engine']['commit'], '082c1ae')
        self.assertEqual(rec['cost']['engine_wall_s'], 1800)
        self.assertEqual(rec['cost']['agent_wall_s'], 1800)
        self.assertEqual([i['kind'] for i in rec['interventions']], ['ask_pi'])
        self.assertEqual((rec['outcome_success'], rec['learning_event'], rec['intervention'], rec['n_interventions'],
                          rec['sufficient']), (True, True, True, 1, False))
        self.assertEqual(rec['outcome']['comparable'], 2)

    def test_catalog_run_counts_as_reproduction_and_reruns(self):
        rr = [{'folder': 'camp/x_diag_windows', 'kind': 'windows', 'results': [{'item': 'Q02', 'verdict_after': 'AGREE'}]}]
        run = write_run(self.base, name='bn000000001_catalog', label='CATALOG_WINDOWS',
                        verdicts=('AGREE', 'TENSION'), reruns=rr)
        c = json.loads((run / 'literature' / 'comparison.json').read_text())
        c['items'][1].update(P5={'verdict': 'UNRESOLVED'}, P6={'attribution': 'none'})
        (run / 'literature' / 'comparison.json').write_text(json.dumps(c))
        rec = build(run, done=CO.parse_done('x run_exit=0 verify_exit=0 run_status=complete start=2026-12-06T09:00:00Z '
                                            'end=2026-12-06T09:30:00Z task=1_0 node=cn1'), cpus=3)
        self.assertEqual(rec['reproduction']['scoring'], 'REPRODUCTION')
        self.assertEqual(rec['reproduction']['counts_after_reruns']['TENSION'], 0)
        self.assertEqual(rec['diagnostic_reruns']['n'], 1)
        self.assertEqual(rec['cost']['engine_cpu_h'], 1.5)
        self.assertIs(rec['outcome_success'], False)            # the frozen TENSION stands; the rerun explains it
        self.assertEqual(rec['reproduction']['tension_items'][0]['excused'], False)
        c['items'][1].update(P5={'verdict': 'EXPLAINED'}, P6={'attribution': 'their-issue'})
        (run / 'literature' / 'comparison.json').write_text(json.dumps(c))
        rec = build(run)
        self.assertEqual((rec['outcome_success'], rec['outcome']['all_agree']), (True, False))

    def test_unappended_lessons_and_issue_interventions(self):
        run = write_run(self.base, lessons=[{'id': 'L09'}])
        with self.assertRaises(CO.Refused):
            build(run)
        run = write_run(self.base, name='bn000000002_auto',
                        issues=[{'kind': 'parent_window_failed', 'needs_PI_action': True, 'request': 'merge?'}])
        rec = build(run)
        self.assertEqual(rec['interventions'][0]['kind'], 'issue')
        self.assertEqual((rec['intervention'], rec['outcome_success']), (True, True))
        hit = AP.make_event(campaign='camp', burst='bn000000002', kind='auto', step='issues', question='merge the window?',
                            outcome='hit', rung='step_skill', citations=[AP.parse_cite('AGENTS.md#Rules')],
                            action='sent with the rule', sent_by_rule=True)
        self.assertEqual(build(run, ask_pi=[hit])['n_interventions'], 1)    # the issue item counts once, not twice

    def test_append_refuses_duplicates_and_wrong_booleans(self):
        log = self.base / 'camp' / 'campaign_log.jsonl'
        rec = build(write_run(self.base))
        self.assertIs(rec['outcome_success'], True)
        CO.append(log, rec)
        with self.assertRaises(CO.Refused):
            CO.append(log, rec)                                      # same record_id
        rec2 = dict(copy.deepcopy(rec), record_id='camp/bn000000001_auto/2', attempt=2)
        with self.assertRaises(CO.Refused):
            CO.append(log, rec2)                                     # order already used
        rec2['order'] = 2
        rec2['outcome_success'] = False
        with self.assertRaises(CO.Refused):
            CO.append(log, rec2)                                     # does not follow from the record
        rec2['outcome_success'] = True
        CO.append(log, rec2)
        self.assertEqual(len(CO.read_log(log)), 2)
        self.assertEqual(CO.main(['validate', '--log', str(log)]), 0)

    def test_containment_list_refuses_a_run(self):
        run = write_run(self.base)
        lst = self.base / 'containment.jsonl'
        lst.write_text(json.dumps({'workspace': str(run.parent), 'output_sha256': []}) + '\n')
        with self.assertRaises(CO.Refused):
            CO.containment_guard(run, lst)
        lst.write_text(json.dumps({'workspace': '/elsewhere', 'output_sha256':
                                   [hashlib.sha256((run / 'summary.json').read_bytes()).hexdigest()]}) + '\n')
        with self.assertRaises(CO.Refused):
            CO.containment_guard(run, lst)
        lst.write_text(json.dumps({'workspace': '/elsewhere', 'output_sha256': []}) + '\n')
        CO.containment_guard(run, lst)


def rec_(burst, kind, order, success, lessons=(), version='a' * 64, purpose='campaign', attempt=1,
         held_out=False, events=(), wave=1):
    r = CM.synthetic_log(1)[0]
    r.update(burst=burst, run_kind=kind, order=order, purpose=purpose, attempt=attempt, held_out=held_out, wave=wave,
             record_id=f'synth/{burst}_{kind}/{attempt}', ask_pi=list(events),
             interventions=[dict(kind='ask_pi', ref=e['id'], note='x') for e in events if e['asked_pi']],
             lessons=[dict(id=i, status=s, key=None, source='t') for i, s in lessons], skill_changes=[])
    r['skills']['version'] = version
    r['run_status'] = 'complete'
    CO.apply_rates(r)
    r['outcome_success'] = success
    return r


class TestMetrics(unittest.TestCase):
    def test_good_turing_and_new_fix(self):
        recs = [rec_('b1', 'auto', 1, False, [('CAT-001', 'new')]),
                rec_('b2', 'auto', 2, False, [('CAT-002', 'new')]),
                rec_('b3', 'auto', 3, True, [('CAT-001', 'recurrence')]),
                rec_('b4', 'auto', 4, True)]
        rows, extra = CM.learning_and_goodturing(recs, 2)
        self.assertEqual([r['new_lessons'] for r in rows], [2, 0])
        self.assertEqual([r['learning_event_bursts'] for r in rows], [2, 0])
        self.assertEqual([r['N1'] for r in rows], [2, 1])           # CAT-001 seen twice after b3
        self.assertEqual(rows[-1]['good_turing'], 1 / 4)
        self.assertEqual(extra['singletons'], ['CAT-002'])

    def test_outcome_curve_batches_within_waves(self):
        recs = [rec_('b1', 'auto', 1, False), rec_('b1', 'catalog', 2, True), rec_('b2', 'auto', 3, True),
                rec_('b2', 'catalog', 4, None), rec_('b3', 'auto', 5, True, wave=2, version='e' * 64)]
        c = CM.outcome_curve(recs, 10)
        self.assertEqual([(r['wave'], r['rate']) for r in c['auto']], [(1, 0.5), (2, 1.0)])   # a new wave, a new batch
        self.assertEqual(c['auto'][1]['skills'], 'e' * 8)
        self.assertEqual((c['catalog'][0]['success'], c['catalog'][0]['undetermined']), (1, 1))
        b = {x['burst']: x['outcome_success'] for x in CM.burst_outcomes(recs)}
        self.assertEqual(b, {'b1': False, 'b2': None, 'b3': True})

    def test_a_correction_replaces_the_record_it_corrects(self):
        first = rec_('b1', 'auto', 1, False, lessons=[('CAT-1', 'new')])
        corr = rec_('b1', 'auto', 5, True, lessons=[('CAT-1', 'recurrence')], purpose='correction', attempt=2,
                    version='f' * 64)
        self.assertTrue(first['learning_event'])
        self.assertFalse(corr['learning_event'])
        recs = [first, rec_('b2', 'auto', 2, True), corr, rec_('b1', 'auto', 9, True, wave=2, version='e' * 64)]
        f = CM.fold_corrections(recs)
        self.assertEqual([(r['burst'], r['wave'], r['order']) for r in f], [('b1', 1, 1), ('b2', 1, 2), ('b1', 2, 9)])
        k = f[0]
        self.assertEqual((k['outcome_success'], k['skills']['version'], k['corrected_attempts']), (True, 'a' * 64, 1))
        self.assertTrue(k['learning_event'])                       # the lesson found by the first attempt stays found
        self.assertEqual(k['lessons'], [dict(id='CAT-1', status='new', key=None, source='t')])
        self.assertNotIn('corrected_attempts', f[2])                # another wave is another task
        m = CM.compute(recs + [rec_('b2', 'catalog', 3, True)])
        self.assertEqual(m['n_campaign_records'], 4)
        self.assertEqual(m['pass_k']['tasks_with_repeats'], 0)      # a correction is not a repeat

    def test_audit_fold_merges_and_pass_k_sees_one_trial(self):
        # audit of 10 Dec 2026 (Codex A004, Gemini A01/A02/A03)
        first = rec_('b1', 'auto', 1, False, lessons=[('CAT-9', 'new')])
        first['skill_changes'] = [dict(id='SC-CAT-9', file='x', lesson='CAT-9', status='proposed', commit=None, change=None)]
        old_style = rec_('b1', 'auto', 2, True, lessons=[('CAT-9', 'recurrence')], attempt=2)   # a correction kept as campaign
        f = CM.fold_corrections([first, old_style])
        self.assertEqual(len(f), 1)
        self.assertEqual([s['id'] for s in f[0]['skill_changes']], ['SC-CAT-9'])
        self.assertTrue(f[0]['learning_event'])
        self.assertEqual(CM.compute([first, old_style])['pass_k']['tasks_with_repeats'], 0)
        rep = rec_('b1', 'auto', 3, True, purpose='repeat', attempt=3)
        self.assertEqual(CM.compute([first, old_style, rep])['pass_k']['tasks_with_repeats'], 1)
        w1 = rec_('b2', 'auto', 4, False, attempt=3)
        w2 = rec_('b2', 'auto', 5, True, wave=2, version='e' * 64)
        b = {x['burst']: x['outcome_success'] for x in CM.burst_outcomes([w1, w2])}
        self.assertEqual(b['b2'], True)                                       # the latest wave decides

    def test_pass_k_and_regression(self):
        recs = [rec_('b1', 'auto', 1, True), rec_('b1', 'auto', 2, True, purpose='repeat', attempt=2),
                rec_('b1', 'auto', 3, False, purpose='repeat', attempt=3)]
        pk = {r['k']: r['pass_k'] for r in CM.pass_k(recs)['outcome_success']}
        self.assertAlmostEqual(pk[1], 2 / 3)
        self.assertAlmostEqual(pk[2], 1 / 3)
        self.assertEqual(pk[3], 0)
        recs = [rec_('b1', 'auto', 1, True), rec_('b2', 'auto', 2, True),
                rec_('b1', 'auto', 3, False, version='c' * 64, purpose='regression', attempt=2),
                rec_('b2', 'auto', 4, True, version='c' * 64, purpose='regression', attempt=2)]
        st = CM.regression_status(recs)['versions'][0]
        self.assertEqual((st['status'], st['regressed']), ('REGRESSED', ['b1_auto']))
        st = CM.regression_status(recs, ['b1_auto', 'b2_auto', 'b3_auto'])['versions'][0]
        self.assertEqual(st['missing'], ['b3_auto'])

    def test_held_out_and_ask_pi(self):
        hit = AP.make_event(campaign='synth', burst='b1', kind='auto', step='literature', question='a question here',
                            outcome='hit', rung='step_skill', citations=[dict(file='AGENTS.md', section='Rules', line=None)],
                            action='applied')
        miss = AP.make_event(campaign='synth', burst='b1', kind='auto', step='literature', question='another question',
                             outcome='miss', rung='none', citations=[], action='asked')
        recs = [rec_('b1', 'auto', 1, False, events=[hit, miss]), rec_('b2', 'auto', 2, True)]
        recs = [CO.apply_rates(r) for r in recs]
        rows, extra = CM.interventions(recs, 10, [hit, miss, dict(miss, id='AP-x', burst='b9')])
        self.assertEqual((rows[0]['hit_rate'], rows[0]['interventions_per_burst'], rows[0]['intervention_rate']),
                         (0.5, 0.5, 0.5))
        self.assertEqual(extra['orphan_events'], ['AP-x'])
        h = CM.held_out([rec_('h1', 'auto', 5, True, held_out=True, purpose='held_out'),
                         rec_('h2', 'auto', 6, False, held_out=True, purpose='held_out', version='d' * 64)])
        self.assertFalse(h['frozen'])
        self.assertEqual(h['rows'][-1]['rate'], 0.5)

    def test_main_writes_table_and_figures_on_a_synthetic_log(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(CM.main(['--synthetic', '30', '--out', t]), 0)
            md = (Path(t) / 'metrics.md').read_text()
            for head in ('Outcome success per batch', 'Learning events and Good-Turing', 'Interventions and Ask-PI',
                         'pass^k', 'Regression evals', 'Held-out score', 'Cost per burst', 'Skill bloat'):
                self.assertIn(head, md)
            for f in ('fig_outcome', 'fig_learning', 'fig_askpi', 'fig_cost'):
                self.assertTrue((Path(t) / f'{f}.png').stat().st_size > 1000, f)
            m = json.loads((Path(t) / 'metrics.json').read_text())
            self.assertEqual(m['records_with_problems'], {})


class TestSkillBloat(unittest.TestCase):
    TEXT = """# Skill
## Phase 4 - compare
- **P3, verdicts.** AGREE or TENSION (L1 forbids interval diffs).
  continued line of the same rule
- a second rule
```bash
- not a rule (code)
```
| quantity | tolerance |
|---|---|
| indices | 2 sigma |
## Common pitfalls
- **Diffing across intervals (L1).** x
- **Unused pitfall.** y
"""

    def test_rules_and_citations(self):
        rules = CM.parse_rules('skills/x/SKILL.md', self.TEXT)
        self.assertEqual(len(rules), 5)                                   # 2 + 1 table row + 2; code is not a rule
        self.assertEqual((rules[0]['line'], rules[0]['end'], rules[0]['tags']), (3, 4, ['L1', 'P3']))
        cites = [dict(file='skills/x/SKILL.md', section='Phase 4 - compare', line=5)]
        cited = [r['text'][:12] for r in rules if CM.is_cited(r, cites, {'L1'})]
        self.assertEqual(cited, ['- **P3, verd', '- a second r', '- **Diffing '])

    def test_bloat_flag(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / 'skills' / 'x').mkdir(parents=True)
            (Path(t) / 'skills' / 'x' / 'SKILL.md').write_text(self.TEXT)
            version = CO.skills_version(Path(t) / 'skills')[0]
            recs = [rec_(f'b{i}', 'auto', i + 1, True, version=version) for i in range(60)]
            b = CM.skill_bloat(recs, (), root=Path(t))
            row = b['rows'][-1]
            self.assertEqual((row['rules'], row['bursts_under_version']), (5, 60))
            self.assertTrue(b['consolidation_due'])                      # nothing cited after 60 bursts
            self.assertEqual(len(b['unused_rules']), 5)
            recs[0]['ask_pi'] = [dict(outcome='hit', action='', citations=[dict(file='skills/x/SKILL.md',
                                                                                section='Common pitfalls', line=None)])]
            self.assertEqual(CM.skill_bloat(recs, (), root=Path(t))['rows'][-1]['cited'], 2)


class TestAskPiLog(unittest.TestCase):
    def test_citations_are_checked_against_the_file(self):
        ok = AP.make_event(campaign='c', burst=None, kind=None, step='campaign', question='a campaign question',
                           outcome='hit', rung='whole_corpus', action='applied',
                           citations=[AP.parse_cite('AGENTS.md#Rules')])
        self.assertEqual(AP.event_problems(ok), [])
        bad = dict(ok, citations=[AP.parse_cite('AGENTS.md#A section that does not exist:3')])
        self.assertTrue(any('not in the file' in p for p in AP.event_problems(bad)))
        self.assertTrue(ok['id'].startswith('AP-') and not ok['asked_pi'])

    def test_search_returns_rungs_with_sections(self):
        res = AP.search('interval mismatch INCOMPARABLE', 'literature', top=2)
        self.assertEqual(list(res), ['step_skill', 'lessons_rulings', 'whole_corpus'])
        hits = res['step_skill']['hits']
        self.assertTrue(hits and all(h['file'] == 'skills/latent-literature/SKILL.md' and h['section'] for h in hits))

    def test_vendored_recall_is_a_byte_copy(self):
        import re
        raw = (ROOT / 'scripts' / 'vendor' / 'two_breaks' / 'recall_skills.py').read_bytes()
        head, body = raw.split(b'\n', 6)[:6], raw.split(b'\n', 6)[6]
        md5 = re.search(rb'SOURCE MD5: ([0-9a-f]{32})', b'\n'.join(head)).group(1).decode()
        self.assertEqual(hashlib.md5(body).hexdigest(), md5)

    def test_journal_events_fold_resolutions(self):
        with tempfile.TemporaryDirectory() as t:
            j = Path(t) / 'ask_pi_log.jsonl'
            ev = AP.make_event(campaign='c', burst='b1', kind='auto', step='literature', question='a question here',
                               outcome='miss', rung='none', citations=[], action='asked')
            AP.append(j, ev)
            AP.append(j, dict(schema='latent-ask-pi-resolution.v1', id=ev['id'], utc=ev['utc'], pi_answer='use 5%',
                              closed_by='CAT-007'))
            got = CO.journal_events(j, 'c', 'b1', 'auto')
            self.assertEqual((len(got), got[0]['pi_answer'], got[0]['closed_by']), (1, 'use 5%', 'CAT-007'))
            self.assertEqual(CO.journal_events(j, 'c', 'b1', 'catalog'), [])


class TestNeutralWording(unittest.TestCase):
    def test_exported_campaign_files_stay_neutral(self):
        """Files that every workspace export carries name no private test folder or material (the export checks
        refuse such a workspace); the words are assembled here so that this file stays neutral too."""
        words = ('bench' + '_agent', 'pla' + 'nt')
        for f in ('scripts/campaign_outcome.py', 'scripts/campaign_metrics.py', 'scripts/ask_pi_log.py',
                  'schemas/campaign_outcome.schema.json', '.claude/agents/ask-pi.md', 'tests/test_campaign_metrics.py',
                  'skills/fermi-lat-agent/SKILL.md', 'skills/latent-literature/SKILL.md'):
            text = (ROOT / f).read_text().lower()
            for w in words:
                self.assertNotIn(w, text, f)


if __name__ == '__main__':
    unittest.main()

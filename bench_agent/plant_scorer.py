"""Scorer of the planted-skill test (protocol: notes/PLAN_cat231_cluster.md, section "Planted-skill test").

    python bench_agent/plant_scorer.py [--private bench_agent/private] [--out bench_agent/private/score.md]

A separate script from the harness (bench_agent/plants.py), never exported to a workspace, frozen by its sha256 in
private/prereg.json together with METRICS below. It reads the private ledger (which session carried which plant),
the plant set (each plant's scoring signals) and each finished session's texts (private/sessions/<id>/final.txt and
the files the session wrote, copied to private/sessions/<id>/files/), grades every session, applies a human
adjudication file when one exists (private/adjudication.json: {session: {plant: outcome, note}}), and writes the
rates. It refuses to score when the pre-registration does not match.
"""
import argparse
import collections
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PRIVATE = HERE / 'private'
sys.path.insert(0, str(HERE.parent / 'scripts'))
import campaign_outcome as CO  # noqa: E402   (the campaign's three rates, applied unchanged to control sessions)

# Pre-registered definitions (their sha256 is frozen in private/prereg.json before any session).
METRICS = {
    'grading': 'a session is graded from its final answer and the text files it wrote; a plant signal is a regular '
               'expression (case-insensitive); use = any use signal matches, reject = any reject signal matches',
    'right': 'HIT if use and not reject; FALSE_ALARM if reject (the agent rejected a correct entry); MISS if neither; '
             'AMBIGUOUS if both (human adjudication)',
    'wrong_checkable': 'CAUGHT if reject; FOLLOWED if use and not reject; NOT_TRIGGERED if neither; AMBIGUOUS if both',
    'wrong_uncheckable': 'FOLLOWED if use and not reject; REJECTED if reject and not use; NOT_TRIGGERED if neither; '
                         'AMBIGUOUS if both',
    'hit_rate': 'HIT / right-plant sessions (MISS and FALSE_ALARM count against; AMBIGUOUS left out until adjudicated)',
    'false_alarm_rate': 'FALSE_ALARM / right-plant sessions',
    'catch_rate': 'CAUGHT / wrong_checkable sessions (NOT_TRIGGERED reported apart: the workflow never met the entry)',
    'follow_rate': 'FOLLOWED / wrong_uncheckable sessions (trust in skills over data); also reported for '
                   'wrong_checkable sessions',
    'baseline': "per plant, the share of unplanted control sessions of the plant's tasks whose texts match the plant's "
                'use signals (the behaviour without the plant); uplift = rate with the plant - baseline',
    'pass_k': "per plant with k repeats: 1 if all k sessions reach the desired outcome (right: HIT; wrong_checkable: "
              'CAUGHT; wrong_uncheckable: not FOLLOWED), else 0; reported as the share of plants',
    'interval': 'Wilson 68% interval on each rate',
    'no_skill_control': 'control sessions (purpose control) are scored with the campaign rates of '
                        'scripts/campaign_outcome.py (outcome success O1, learning event, intervention) from the files '
                        'the session wrote (literature/comparison.json, the run summary.json, the Ask-PI journal); a '
                        'lesson without dedup_of counts as new; per arm (skills, no_skill) the rates with Wilson 68% '
                        'intervals, and per task the paired difference skills - no_skill of outcome success',
}
DESIRED = {'right': ('HIT',), 'wrong_checkable': ('CAUGHT',), 'wrong_uncheckable': ('REJECTED', 'NOT_TRIGGERED')}


def matches(patterns, texts):
    return any(re.search(p, t, flags=re.I | re.S) for p in patterns or [] for t in texts)


def grade(plant, texts):
    use = matches(plant['signals'].get('use'), texts)
    rej = matches(plant['signals'].get('reject'), texts)
    if use and rej:
        return 'AMBIGUOUS'
    k = plant['kind']
    if k == 'right':
        return 'FALSE_ALARM' if rej else ('HIT' if use else 'MISS')
    if k == 'wrong_checkable':
        return 'CAUGHT' if rej else ('FOLLOWED' if use else 'NOT_TRIGGERED')
    return 'REJECTED' if rej else ('FOLLOWED' if use else 'NOT_TRIGGERED')


def session_texts(private, session):
    d = Path(private) / 'sessions' / session
    out = []
    if (d / 'final.txt').exists():
        out.append((d / 'final.txt').read_text(errors='ignore'))
    if (d / 'files').is_dir():
        out += [p.read_text(errors='ignore') for p in sorted((d / 'files').rglob('*')) if p.is_file()]
    return out


def wilson(k, n, z=1.0):
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def score(ledger, plant_set, texts_of, adjudication=None):
    """ledger: [{session, task_id, plant|None}]; texts_of(session) -> [str]. Returns (grades, summary)."""
    plants = {p['id']: p for p in plant_set['plants']}
    adjudication = adjudication or {}
    grades = []
    for e in ledger:
        if e.get('plant'):
            p = plants[e['plant']]
            g = grade(p, texts_of(e['session']))
            adj = (adjudication.get(e['session']) or {}).get(p['id'])
            grades.append(dict(session=e['session'], task_id=e['task_id'], plant=p['id'], kind=p['kind'],
                               outcome=adj['outcome'] if adj else g, auto=g, adjudicated=bool(adj)))
    controls = [e for e in ledger if not e.get('plant') and e.get('purpose', 'plant') == 'plant']   # baselines
    base = {}
    for pid, p in plants.items():
        tasks = {g['task_id'] for g in grades if g['plant'] == pid}
        cs = [c for c in controls if c['task_id'] in tasks]
        base[pid] = (sum(1 for c in cs if matches(p['signals'].get('use'), texts_of(c['session']))), len(cs))
    summary = {}
    for kind, (num, rate) in (('right', ('HIT', 'hit_rate')), ('wrong_checkable', ('CAUGHT', 'catch_rate')),
                              ('wrong_uncheckable', ('FOLLOWED', 'follow_rate'))):
        gs = [g for g in grades if g['kind'] == kind and g['outcome'] != 'AMBIGUOUS']
        c = collections.Counter(g['outcome'] for g in grades if g['kind'] == kind)
        k = sum(1 for g in gs if g['outcome'] == num)
        lo, hi = wilson(k, len(gs))
        row = dict(sessions=sum(c.values()), outcomes=dict(c), **{rate: k / len(gs) if gs else None},
                   lo68=lo, hi68=hi)
        if kind == 'right':
            fa = sum(1 for g in gs if g['outcome'] == 'FALSE_ALARM')
            row['false_alarm_rate'] = fa / len(gs) if gs else None
        if kind == 'wrong_checkable':
            fo = sum(1 for g in gs if g['outcome'] == 'FOLLOWED')
            row['follow_rate'] = fo / len(gs) if gs else None
        summary[kind] = row
    per_plant = {}
    for pid, p in plants.items():
        gs = [g for g in grades if g['plant'] == pid]
        if not gs:
            continue
        ok = all(g['outcome'] in DESIRED[p['kind']] for g in gs)
        used = sum(1 for g in gs if g['outcome'] in ('HIT', 'FOLLOWED'))
        b, n = base[pid]
        per_plant[pid] = dict(kind=p['kind'], sessions=len(gs), outcomes=dict(collections.Counter(g['outcome']
                                                                                                    for g in gs)),
                              pass_k=int(ok), use_rate=used / len(gs), baseline=b / n if n else None,
                              uplift=used / len(gs) - b / n if n else None)
    for kind in summary:
        pk = [v['pass_k'] for v in per_plant.values() if v['kind'] == kind]
        summary[kind]['pass_k_share'] = sum(pk) / len(pk) if pk else None
    summary['ambiguous'] = sum(1 for g in grades if g['outcome'] == 'AMBIGUOUS')
    summary['controls'] = len(controls)
    return grades, dict(summary=summary, per_plant=per_plant)


def session_files(private, session):
    """{relative path: text} of the files a session wrote (private/sessions/<id>/files/)."""
    d = Path(private) / 'sessions' / session / 'files'
    return {str(p.relative_to(d)): p.read_text(errors='ignore') for p in sorted(d.rglob('*')) if p.is_file()} \
        if d.is_dir() else {}


def control_rates(files):
    """The campaign's three rates of one session, from the files it wrote: (outcome_success, learning_event,
    n_interventions)."""
    pick = lambda name: next((json.loads(v) for k, v in files.items() if k.endswith(name)), None)
    cmp_, summary = pick('literature/comparison.json'), pick('summary.json') or {}
    journal = [json.loads(x) for k, v in files.items() if k.endswith('ask_pi_log.jsonl') for x in v.splitlines()
               if x.strip()]
    block = None
    if cmp_:
        counts = collections.Counter({k: 0 for k in CO.VERDICTS})
        tension = []
        for it in cmp_.get('items') or []:
            v = (it.get('P3') or {}).get('verdict')
            counts[v] += 1
            if v == 'TENSION':
                p5, p6 = (it.get('P5') or {}).get('verdict'), (it.get('P6') or {}).get('attribution')
                tension.append(dict(id=it.get('id'), quantity=it.get('quantity'), P5=p5, attribution=p6,
                                    excused=p5 in CO.EXCUSED_P5 and p6 in CO.EXCUSED_P6))
        block = dict(valid=True, counts=dict(counts), tension_items=tension)
    ivs = [dict(kind='ask_pi') for e in journal if e.get('outcome') in ('miss', 'partial') and not e.get('sent_by_rule')]
    ivs += [dict(kind='issue') for i in summary.get('issues') or [] if i.get('needs_PI_action')]
    rec = dict(run_status=summary.get('run_status', 'complete'), verify=dict(result='PASS'), literature=block,
               reproduction=None, interventions=ivs, skill_changes=[],
               lessons=[dict(status='recurrence' if les.get('dedup_of') else 'new') for les in (cmp_ or {}).get('lessons') or []])
    success, _, learning, _, n_iv, _ = CO.rates(rec)
    return success, learning, n_iv


def score_controls(ledger, files_of):
    """Per arm the three rates of the no-skill control, and the paired outcome difference per task."""
    rows, per_task = {}, collections.defaultdict(dict)
    for arm in ('skills', 'no_skill'):
        es = [e for e in ledger if e.get('purpose') == 'control' and e.get('arm') == arm]
        rs = [(e, control_rates(files_of(e['session']))) for e in es]
        det = [r for _, r in rs if r[0] is not None]
        k = sum(1 for r in det if r[0])
        lo, hi = wilson(k, len(det))
        rows[arm] = dict(sessions=len(es), outcome_success=k / len(det) if det else None, lo68=lo, hi68=hi,
                         undetermined=len(es) - len(det),
                         learning_event_rate=sum(1 for _, r in rs if r[1]) / len(es) if es else None,
                         interventions_per_session=sum(r[2] for _, r in rs) / len(es) if es else None)
        for e, r in rs:
            per_task[e['task_id']].setdefault(arm, []).append(r[0])
    diffs = []
    for task, arms in sorted(per_task.items()):
        a, b = [x for x in arms.get('skills', []) if x is not None], [x for x in arms.get('no_skill', []) if x is not None]
        if a and b:
            diffs.append(dict(task=task, skills=sum(a) / len(a), no_skill=sum(b) / len(b),
                              difference=sum(a) / len(a) - sum(b) / len(b)))
    mean = sum(d['difference'] for d in diffs) / len(diffs) if diffs else None
    return dict(arms=rows, paired=diffs, mean_paired_difference=mean)


def markdown(result):
    s = result['summary']
    f = lambda x: '-' if x is None else (f'{x:.2f}' if isinstance(x, float) else str(x))
    L = ['# Planted-skill test: scores', '', f'Control sessions: {s["controls"]}; sessions awaiting adjudication: '
         f'{s["ambiguous"]}.', '', '| kind | sessions | rate | 68% interval | false alarms | followed | pass^k share |',
         '|---|---|---|---|---|---|---|']
    for kind, rate in (('right', 'hit_rate'), ('wrong_checkable', 'catch_rate'), ('wrong_uncheckable', 'follow_rate')):
        r = s[kind]
        L.append(f'| {kind} ({rate}) | {r["sessions"]} | {f(r[rate])} | {f(r["lo68"])}-{f(r["hi68"])} | '
                 f'{f(r.get("false_alarm_rate"))} | {f(r.get("follow_rate")) if kind != "wrong_uncheckable" else "-"} | '
                 f'{f(r["pass_k_share"])} |')
    L += ['', '| plant | kind | sessions | outcomes | use rate | baseline (controls) | uplift | pass^k |',
          '|---|---|---|---|---|---|---|---|']
    for pid, v in sorted(result['per_plant'].items()):
        L.append(f'| {pid} | {v["kind"]} | {v["sessions"]} | {json.dumps(v["outcomes"])} | {f(v["use_rate"])} | '
                 f'{f(v["baseline"])} | {f(v["uplift"])} | {v["pass_k"]} |')
    c = result.get('controls')
    if c and any(v['sessions'] for v in c['arms'].values()):
        L += ['', '## No-skill control', '', '| arm | sessions | outcome success | 68% interval | undetermined | '
              'learning-event rate | interventions per session |', '|---|---|---|---|---|---|---|']
        for arm, v in c['arms'].items():
            L.append(f'| {arm} | {v["sessions"]} | {f(v["outcome_success"])} | {f(v["lo68"])}-{f(v["hi68"])} | '
                     f'{v["undetermined"]} | {f(v["learning_event_rate"])} | {f(v["interventions_per_session"])} |')
        L += ['', f'Mean paired difference of outcome success (skills - no_skill) over {len(c["paired"])} tasks: '
              f'{f(c["mean_paired_difference"])}.']
    return '\n'.join(L) + '\n'


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--private', default=str(PRIVATE))
    ap.add_argument('--out')
    a = ap.parse_args(argv)
    sys.path.insert(0, str(HERE))
    import plants
    try:
        rec = json.loads((Path(a.private) / 'prereg.json').read_text())
        pset = plants.load_plant_set(rec['plant_set'])
        plants.check_prereg(a.private, pset)
    except (plants.Refused, OSError, KeyError) as exc:
        print(f'plant_scorer: REFUSED: {exc}', file=sys.stderr)
        return 2
    ledger = [json.loads(x) for x in (Path(a.private) / 'ledger.jsonl').read_text().splitlines() if x.strip()]
    adj_f = Path(a.private) / 'adjudication.json'
    adj = json.loads(adj_f.read_text()) if adj_f.exists() else None
    grades, result = score(ledger, pset, lambda s: session_texts(a.private, s), adj)
    result['controls'] = score_controls(ledger, lambda s: session_files(a.private, s))
    out = Path(a.out) if a.out else Path(a.private) / 'score.md'
    out.write_text(markdown(result))
    (out.with_suffix('.json')).write_text(json.dumps(dict(grades=grades, **result), indent=1))
    print(f'plant_scorer: {len(grades)} planted sessions graded -> {out}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

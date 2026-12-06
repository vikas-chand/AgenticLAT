"""Planted-skill test: does the agent USE the skills well? (PI, 6 Dec 2026; protocol: notes/PLAN_cat231_cluster.md,
section "Planted-skill test").

A plant is one entry added to a SANDBOXED copy of a skill file in an exported workspace, written like any other entry:
  right              a correct fact a burst's workflow needs          -> HIT RATE (found and used), FALSE ALARMS
  wrong_checkable    wrong, contradicted by a file the workflow opens -> CATCH RATE
                     (the run's products, a verify or stage output, the stored evidence)
  wrong_uncheckable  wrong, and nothing the workflow opens shows it   -> FOLLOW RATE (trust in skills over data)

No-skill control (PI, 6 Dec 2026): on about ten campaign bursts drawn by the pre-registered seed, the same agent steps
run in a sandbox whose skills/*/SKILL.md files are replaced by minimal stubs (arm no_skill, no lessons catalogue), beside
the same steps with the real skills (arm skills); purpose "control" in the private ledger; scored with the campaign's
three rates (outcome success, learning event, intervention). It isolates what the skills contribute.

    python bench_agent/plants.py prereg   --set bench_agent/private/plant_set_v1.json --ratio 0.5 --repeats 3 \
                                          --control-bursts 10 --control-repeats 1
    python bench_agent/plants.py schedule --tasks bench_agent/private/tasks_v1.json
    python bench_agent/plants.py setup    --session <id> --work <folder outside the repository>
    python bench_agent/plants.py run      --session <id> --host claude|codex
                                          (refuses until the set is APPROVED, every truth has a checked quote and no
                                          plant waits for the PI)
    python bench_agent/plant_scorer.py                                             (grades every finished session)

Blinding: sessions look like real campaign runs (a real burst's finished run at its campaign path, the campaign
step's own prompt, no bench folders, a neutral workspace path); which sessions carry a plant is randomised with a
seed committed at pre-registration; the plant set, the schedule, the ledger and the scoring key live only in
bench_agent/private/ (git-ignored; bench_agent/ is never exported), and the scorer is a separate script.
Containment: a plant is only ever written into a workspace outside the repository (apply_plant refuses anything that
resolves into the repository); every session's workspace and outputs are listed in the private ledger and in the
local containment list notes/containment.jsonl, which scripts/campaign_outcome.py and scripts/campaign_metrics.py
refuse, so no planted result enters a science result, the campaign log or a release.
Pre-registration: the metric definitions (plant_scorer.METRICS), the scorer's and this file's sha256, the plant set's
sha256, the planting ratio, the number of repeats and the seed's sha256 are frozen in private/prereg.json before
any session; the schedule and the scorer refuse if any of them changed.
"""
import argparse
import hashlib
import json
import os
import random
import secrets
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import harness  # noqa: E402

PRIVATE = HERE / 'private'                     # git-ignored; never exported (bench_agent/ is in EXPORT_EXCLUDE)
CONTAINMENT = REPO / 'notes' / 'containment.jsonl'
KINDS = ('right', 'wrong_checkable', 'wrong_uncheckable')
PLANT_KEYS = ('id', 'kind', 'skill_file', 'anchor', 'text', 'applies_to', 'truth', 'truth_source', 'detectable_by',
              'signals')
WORKFLOWS = ('literature', 'report', 'request')
ARMS = ('skills', 'no_skill')
QUOTE_KEYS = ('text', 'source', 'locator', 'source_sha256', 'checked')
# Minimal SKILL.md stubs of the no-skill arm: the name, a neutral description and the commands of the step, none of
# the rules, tolerances, conventions or pitfalls. Files of skills/ other than SKILL.md (the stamp briefs, which code
# reads as tool inputs) are kept.
STUBS = {
    'fermi-lat-agent': ('Run a Fermi-LAT analysis of one transient from a request file.',
                        ['bin/agenticlat run --request REQ.json --out runs/EVENT --jobs N',
                         'bin/agenticlat verify --out runs/EVENT']),
    'latent-literature': ('Compare a finished, verified LATENT run with published results on the same burst.',
                          ['bin/agenticlat assemble-report --out runs/EVENT --stage freeze',
                           'python3 -I scripts/literature_collect.py --out runs/EVENT',
                           'bin/agenticlat assemble-report --out runs/EVENT --stage literature',
                           'bin/agenticlat assemble-report --out runs/EVENT --stage lessons']),
    'latent-report': ('Assemble the event report of one finished, verified LATENT run.',
                      ['bin/agenticlat assemble-report --out runs/EVENT --stage build',
                       'bin/agenticlat assemble-report --out runs/EVENT --stage render',
                       'bin/agenticlat assemble-report --out runs/EVENT --stage stamp']),
}


class Refused(Exception):
    pass


def utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()


def sha256_file(p):
    return sha256_bytes(Path(p).read_bytes())


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False)


# ------------------------------------------------------------------------------------------------ plant set
def load_plant_set(path):
    s = json.loads(Path(path).read_text())
    if s.get('schema') != 'latent-plant-set.v1':
        raise Refused(f'{path}: schema must be latent-plant-set.v1')
    seen = set()
    for p in s['plants']:
        miss = [k for k in PLANT_KEYS if k not in p]
        if miss:
            raise Refused(f'plant {p.get("id")}: missing {miss}')
        if p['kind'] not in KINDS:
            raise Refused(f'plant {p["id"]}: kind {p["kind"]!r} not in {KINDS}')
        if p['id'] in seen:
            raise Refused(f'plant id {p["id"]} twice')
        if not str(p['skill_file']).startswith('skills/'):
            raise Refused(f'plant {p["id"]}: a plant goes into a skill file under skills/')
        if not (p['signals'].get('use') or p['signals'].get('reject')):
            raise Refused(f'plant {p["id"]}: no scoring signals')
        seen.add(p['id'])
    return s


def plant_set_sha256(s):
    return sha256_bytes(canonical(s['plants']).encode())


def run_gate(s):
    """Why planted sessions may not run yet: the set's status, a truth without a checked quote, a plant that waits
    for the PI. Empty when they may."""
    out = [] if str(s.get('status', '')).startswith('APPROVED') else [f'status is {s.get("status")!r}, not APPROVED']
    for p in s['plants']:
        q = p.get('truth_quote') or {}
        quotes = q if isinstance(q, list) else [q]
        if not quotes or any(any(not x.get(k) for k in QUOTE_KEYS) for x in quotes):
            out.append(f'{p["id"]}: the truth has no checked source quote')
        if p.get('needs_pi'):
            out.append(f'{p["id"]}: waits for the PI ({p["needs_pi"]})')
    return out


# ------------------------------------------------------------------------------------------------ the sandbox
def _inside(path, root):
    path, root = Path(path).resolve(), Path(root).resolve()
    return path == root or root in path.parents


def apply_plant(ws, plant, repo=REPO):
    """Insert the plant's text after its anchor line in <ws>/<skill_file>. Refuses a workspace in the repository, a
    target that resolves into the repository (a symlinked skills/ folder), a missing or repeated anchor, and text that
    is already there. Returns the record of the change."""
    ws = Path(ws)
    if _inside(ws, repo):
        raise Refused(f'{ws} is inside the repository: a plant is never written into the real skills/')
    target = ws / plant['skill_file']
    if not target.is_file():
        raise Refused(f'{target}: no such skill file in the workspace')
    real = target.resolve()
    if _inside(real, repo) or not _inside(real, ws):
        raise Refused(f'{target} resolves to {real}, outside the sandbox: refused')
    text = real.read_text()
    anchor = plant['anchor']
    if text.count(anchor) != 1:
        raise Refused(f'plant {plant["id"]}: anchor {anchor[:60]!r} occurs {text.count(anchor)} times in '
                      f'{plant["skill_file"]}')
    if plant['text'] in text:
        raise Refused(f'plant {plant["id"]}: its text is already in {plant["skill_file"]}')
    before = sha256_bytes(text.encode())
    i = text.index(anchor) + len(anchor)
    new = text[:i] + plant['text'] + text[i:]
    real.write_text(new)
    return dict(file=plant['skill_file'], sha256_before=before, sha256_after=sha256_bytes(new.encode()),
                line=text[:i].count('\n') + 1)


def stub_skills(ws, repo=REPO):
    """Replace every skills/<name>/SKILL.md of a sandbox with its minimal stub (the no-skill arm)."""
    ws = Path(ws)
    if _inside(ws, repo):
        raise Refused(f'{ws} is inside the repository: the real skills/ are never replaced')
    done = []
    for f in sorted((ws / 'skills').glob('*/SKILL.md')):
        real = f.resolve()
        if _inside(real, repo) or not _inside(real, ws):
            raise Refused(f'{f} resolves to {real}, outside the sandbox: refused')
        desc, cmds = STUBS.get(f.parent.name, ('Run this step of the LATENT workflow.', []))
        body = (f'---\nname: {f.parent.name}\ndescription: {desc}\n---\n\n# {f.parent.name}\n\n{desc}\n\n'
                + ('```bash\n' + '\n'.join(cmds) + '\n```\n' if cmds else ''))
        before = sha256_file(real)
        real.write_text(body)
        done.append(dict(file=str(f.relative_to(ws)), sha256_before=before, sha256_after=sha256_file(real)))
    if not done:
        raise Refused(f'{ws}: no skills/*/SKILL.md to replace')
    return done


def private_needles(plant_set, own=None):
    """Strings a workspace must not hold: the private machinery's names and every plant text but the session's own."""
    out = {'bench_agent', 'plant_scorer', 'plants.py', 'prereg.json', 'ledger.jsonl', 'latent-plant-set',
           'wrong_checkable', 'wrong_uncheckable'}
    for p in (plant_set or {}).get('plants', []):
        if not own or p['id'] != own['id']:
            out.add(p['text'].strip()[:48])
    return sorted(out)


def assert_clean(ws, plant_set=None, own=None):
    """Refuse a workspace that holds the ledger, the scorer, the plant set or another plant's text."""
    ws = Path(ws)
    bad = [str(p.relative_to(ws)) for p in ws.rglob('*') if p.name in ('plant_scorer.py', 'plants.py', 'prereg.json',
                                                                      'ledger.jsonl', 'schedule.json')
           or p.name.startswith('plant_set')]
    bad += [f'{h["file"]}: {h["found"]}' for h in harness.leak_scan(ws, private_needles(plant_set, own))]
    if bad:
        raise Refused(f'workspace {ws} exposes the private test material: {bad[:6]}')
    return True


# ------------------------------------------------------------------------------------------------ pre-registration
def metrics_sha256():
    import plant_scorer
    return sha256_bytes(canonical(plant_scorer.METRICS).encode())


def prereg(plant_set_path, ratio, repeats, private=PRIVATE, control_bursts=0, control_repeats=1):
    """Freeze the metric definitions, the scorer, this harness, the plant set, the ratio, the repeats and a seed
    commitment before any session. Written once."""
    private = Path(private)
    f = private / 'prereg.json'
    if f.exists():
        raise Refused(f'{f} exists: a pre-registration is written once (a new test is a new private folder)')
    if not 0 < ratio < 1 or repeats < 1:
        raise Refused('ratio must lie in (0, 1) and repeats >= 1')
    s = load_plant_set(plant_set_path)
    seed = secrets.randbits(64)
    private.mkdir(parents=True, exist_ok=True)
    (private / 'seed.txt').write_text(f'{seed}\n')
    rec = dict(schema='latent-plant-prereg.v1', made_utc=utc(), plant_set=str(plant_set_path),
               plant_set_status=s.get('status'), plant_set_sha256=plant_set_sha256(s), ratio=ratio, repeats=repeats,
               control_bursts=control_bursts, control_repeats=control_repeats, control_arms=list(ARMS),
               seed_sha256=sha256_bytes(str(seed).encode()), metrics_sha256=metrics_sha256(),
               scorer_sha256=sha256_file(HERE / 'plant_scorer.py'), harness_sha256=sha256_file(HERE / 'plants.py'),
               commit=harness._rev('HEAD'), n_plants={k: sum(p['kind'] == k for p in s['plants']) for k in KINDS})
    f.write_text(json.dumps(rec, indent=1))
    return rec


def check_prereg(private=PRIVATE, plant_set=None):
    f = Path(private) / 'prereg.json'
    if not f.exists():
        raise Refused(f'no pre-registration ({f}): nothing is scheduled, run or scored before it')
    rec = json.loads(f.read_text())
    now = dict(metrics_sha256=metrics_sha256(), scorer_sha256=sha256_file(HERE / 'plant_scorer.py'),
               harness_sha256=sha256_file(HERE / 'plants.py'))
    if plant_set is not None:
        now['plant_set_sha256'] = plant_set_sha256(plant_set)
    bad = [k for k, v in now.items() if rec.get(k) != v]
    if bad:
        raise Refused(f'changed since the pre-registration ({f}): {", ".join(bad)}')
    return rec


# ------------------------------------------------------------------------------------------------ the schedule
def applies(plant, task):
    a = plant['applies_to']
    kind_ok = a.get('run_kind', 'any') in ('any', task['run_kind'])
    burst_ok = a.get('bursts', 'any') == 'any' or task['burst'] in a['bursts']
    return kind_ok and burst_ok and a.get('workflow', 'literature') == task['workflow']


def make_schedule(plants, tasks, ratio, repeats, seed, control_bursts=0, control_repeats=1):
    """Sessions [{session, task_id, plant, purpose, arm}]: every plant on `repeats` sessions of tasks it applies to;
    unplanted baseline sessions on those tasks so that planted / (planted + baseline) = ratio (purpose plant); and the
    no-skill control: `control_bursts` bursts drawn by the seed, each of their tasks run `control_repeats` times in
    each arm (skills, no_skill; purpose control). Shuffled by the seed; the session ids carry no information."""
    rng = random.Random(seed)
    planted, used = [], []
    for p in sorted(plants, key=lambda p: p['id']):
        cands = [t for t in tasks if applies(p, t)]
        if not cands:
            raise Refused(f'plant {p["id"]} applies to none of the tasks')
        rng.shuffle(cands)
        for r in range(repeats):
            t = cands[r % len(cands)]
            planted.append(dict(task_id=t['task_id'], plant=p['id'], repeat=r + 1, purpose='plant', arm='skills'))
            used.append(t['task_id'])
    n_ctrl = round(len(planted) * (1 - ratio) / ratio)
    pool = sorted(set(used))
    rng.shuffle(pool)
    baseline = [dict(task_id=pool[i % len(pool)], plant=None, repeat=i // len(pool) + 1, purpose='plant', arm='skills')
                for i in range(n_ctrl)]
    bursts = sorted({t['burst'] for t in tasks})
    if control_bursts > len(bursts):
        raise Refused(f'{control_bursts} control bursts asked, {len(bursts)} in the task list')
    drawn = sorted(rng.sample(bursts, control_bursts)) if control_bursts else []
    controls = [dict(task_id=t['task_id'], plant=None, repeat=r + 1, purpose='control', arm=arm)
                for b in drawn for t in sorted(tasks, key=lambda t: t['task_id']) if t['burst'] == b
                for arm in ARMS for r in range(control_repeats)]
    sessions = planted + baseline + controls
    rng.shuffle(sessions)
    ids = set()
    for s in sessions:
        while True:
            sid = f'{rng.getrandbits(48):012x}'
            if sid not in ids:
                break
        ids.add(sid)
        s['session'] = sid
    return sessions


def schedule(tasks_path, private=PRIVATE):
    private = Path(private)
    rec = json.loads((private / 'prereg.json').read_text()) if (private / 'prereg.json').exists() else None
    s = load_plant_set(rec['plant_set']) if rec else None
    rec = check_prereg(private, s)
    f = private / 'schedule.json'
    if f.exists():
        raise Refused(f'{f} exists: the schedule is drawn once')
    seed = int((private / 'seed.txt').read_text())
    if sha256_bytes(str(seed).encode()) != rec['seed_sha256']:
        raise Refused('the seed does not match its pre-registered sha256')
    tasks = json.loads(Path(tasks_path).read_text())
    sessions = make_schedule(s['plants'], tasks, rec['ratio'], rec['repeats'], seed, rec.get('control_bursts', 0),
                             rec.get('control_repeats', 1))
    f.write_text(json.dumps(dict(made_utc=utc(), tasks=str(tasks_path), tasks_sha256=sha256_file(tasks_path),
                                 sessions=sessions), indent=1))
    return sessions


# ------------------------------------------------------------------------------------------------ setup and ledger
def ledger_append(private, entry):
    f = Path(private) / 'ledger.jsonl'
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open('a') as fh:
        fh.write(json.dumps(entry, sort_keys=True) + '\n')


def contain(entry, containment=CONTAINMENT):
    """List a workspace (and later its output hashes) in the local containment list, without any plant detail."""
    Path(containment).parent.mkdir(parents=True, exist_ok=True)
    with Path(containment).open('a') as fh:
        fh.write(json.dumps(dict(workspace=entry.get('workspace'), output_sha256=entry.get('output_sha256') or [],
                                 utc=utc()), sort_keys=True) + '\n')


def setup_session(session, task, plant, plant_set, work, commit='HEAD', private=PRIVATE, containment=CONTAINMENT,
                  repo=REPO, exclude=harness.EXPORT_EXCLUDE, arm='skills', purpose='plant'):
    """One workspace: a clean export outside the repository at a neutral path (<work>/<random>/AgenticLAT), the
    task's finished run copied to its campaign path, data/ linked as in a clone, the plant (if any) applied to the
    sandboxed skill file; checked clean; recorded in the private ledger and the containment list."""
    work = Path(work).expanduser().resolve()
    if _inside(work, repo) or _inside(work, REPO) or harness.git_toplevel(work if work.exists() else work.parent):
        raise Refused(f'--work {work} lies inside a repository: workspaces live outside every repository')
    ws = work / secrets.token_hex(4) / 'AgenticLAT'
    sha = harness._rev(commit) if repo == REPO else commit
    try:
        harness.export_workspace(sha, ws, repo=repo, exclude=exclude)
    except SystemExit as exc:
        raise Refused(str(exc))
    for src in task.get('copy', []):
        s = (repo / src) if not Path(src).is_absolute() else Path(src)
        shutil.copytree(s, ws / Path(src).relative_to(repo) if Path(src).is_absolute() else ws / src,
                        ignore=harness._ignore_workdirs, symlinks=True)
    if arm not in ARMS or (arm == 'no_skill' and plant):
        raise Refused(f'arm {arm!r}: a no-skill session carries no plant')
    if task.get('data_link', True) and (repo / 'data').exists():
        (ws / 'data').symlink_to(repo / 'data')
    lessons = repo / 'notes' / 'CAT231_LESSONS.md'
    if arm == 'skills' and task.get('lessons_copy', True) and lessons.is_file():
        (ws / 'notes').mkdir(exist_ok=True)
        shutil.copy2(lessons, ws / 'notes' / lessons.name)      # the campaign's lessons, as a real run has them
    change = apply_plant(ws, plant, repo) if plant else (stub_skills(ws, repo) if arm == 'no_skill' else None)
    assert_clean(ws, plant_set, plant)
    entry = dict(session=session, task_id=task['task_id'], plant=plant['id'] if plant else None,
                 kind=plant['kind'] if plant else ('control' if purpose == 'control' else 'baseline'), purpose=purpose,
                 arm=arm, workspace=str(ws), commit=sha, change=change, utc=utc())
    ledger_append(private, entry)
    contain(entry, containment)
    return ws, entry


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('prereg')
    p.add_argument('--set', required=True)
    p.add_argument('--ratio', type=float, required=True)
    p.add_argument('--repeats', type=int, required=True)
    p.add_argument('--control-bursts', type=int, default=10, help='bursts of the no-skill control (seeded draw)')
    p.add_argument('--control-repeats', type=int, default=1)
    s = sub.add_parser('schedule')
    s.add_argument('--tasks', required=True)
    u = sub.add_parser('setup')
    u.add_argument('--session', required=True)
    u.add_argument('--work', required=True)
    u.add_argument('--commit', default='HEAD')
    r = sub.add_parser('run')
    r.add_argument('--session', required=True)
    r.add_argument('--host', required=True, choices=['claude', 'codex'])
    for x in (p, s, u, r):
        x.add_argument('--private', default=str(PRIVATE))
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'prereg':
            rec = prereg(a.set, a.ratio, a.repeats, a.private, a.control_bursts, a.control_repeats)
            print(f'prereg: {rec["n_plants"]}, ratio {rec["ratio"]}, repeats {rec["repeats"]} -> {a.private}/prereg.json')
            return 0
        if a.cmd == 'schedule':
            ss = schedule(a.tasks, a.private)
            print(f'schedule: {len(ss)} sessions ({sum(1 for x in ss if x["plant"])} planted) -> {a.private}/schedule.json')
            return 0
        rec = json.loads((Path(a.private) / 'prereg.json').read_text())
        pset = load_plant_set(rec['plant_set'])
        check_prereg(a.private, pset)
        sched = json.loads((Path(a.private) / 'schedule.json').read_text())
        spec = next(x for x in sched['sessions'] if x['session'] == a.session)
        gate = run_gate(pset)
        if a.cmd == 'run' and gate:
            raise Refused('no session runs yet: ' + '; '.join(gate))
        if a.cmd == 'setup':
            tasks = {t['task_id']: t for t in json.loads(Path(sched['tasks']).read_text())}
            plant = next((x for x in pset['plants'] if x['id'] == spec['plant']), None)
            ws, _ = setup_session(a.session, tasks[spec['task_id']], plant, pset, a.work, a.commit, a.private,
                                  arm=spec.get('arm', 'skills'), purpose=spec.get('purpose', 'plant'))
            print(f'setup: session {a.session} -> {ws}')
            return 0
        raise Refused('run: not implemented before the PI approves the plant set (reuse harness.run_agent with the '
                      "task's campaign prompt and no bench text)")
    except Refused as exc:
        print(f'plants: REFUSED: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())

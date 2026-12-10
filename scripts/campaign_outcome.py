#!/usr/bin/env python3
"""The outcome record of one burst and run kind for the LATENT campaign log (paper 2: agentic engineering).

    python3 scripts/campaign_outcome.py record --run runs/cat231/bn130427324_auto --wave 1
    python3 scripts/campaign_outcome.py freeze --wave 1                 # the skills version frozen for a wave
    python3 scripts/campaign_outcome.py skills-version                  # the sha256 over the skills/ tree
    python3 scripts/campaign_outcome.py validate --log runs/cat231/campaign_log.jsonl

`record` reads a finished run folder after the burst's Mac-side agent steps (verify, the literature step with its
lessons, the report), builds one record (schemas/campaign_outcome.schema.json), validates it and appends it as one
line to runs/<campaign>/campaign_log.jsonl (the campaign is the run folder's parent). It runs `bin/agenticlat verify`
and `bin/agenticlat assemble-report --stage literature` itself (both read-only). It reads:
  summary.json, check_data.json            run status, issues, engine wall time when no status marker exists
  literature/P0_frozen.json                engine commit and code hash, the frozen label
  literature/comparison.json               verdict counts, diagnostic reruns, lessons, proposed skill changes
  report/comparison.ecsv                   the engine's agent-vs-catalog table (catalog-window runs; information)
  notes/CAT231_LESSONS.md                  the catalogue ids of the lessons (new or recurrence)
  runs/<campaign>/ask_pi_log.jsonl         the burst's Ask-PI events (scripts/ask_pi_log.py)
  runs/<campaign>/status/<run>.done        the cluster task's start and end (engine wall time)
  runs/<campaign>/skills_freeze.jsonl      the skills version frozen for the wave (`freeze`)
Nothing in the run folder is written. A record is never edited: a corrected record is a new attempt.

Three rates are recorded separately (PI, 6 Dec 2026; RATES below): outcome success (rule O1), learning event and
intervention; `sufficient` is only derived (outcome success and no learning event). `rates()` computes them from the
record's own fields; scripts/campaign_metrics.py uses it to recheck every stored value.

Containment (notes/PLAN_cat231_cluster.md): a run folder that the local containment list notes/containment.jsonl
names (a workspace path or a product hash) is refused: a contained run never enters the campaign log.
"""
import argparse
import collections
import datetime as dt
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SCHEMA = REPO / 'schemas' / 'campaign_outcome.schema.json'
SKILLS = REPO / 'skills'
CATALOGUE = REPO / 'notes' / 'CAT231_LESSONS.md'
CONTAINMENT = REPO / 'notes' / 'containment.jsonl'      # local, git-ignored
VERDICTS = ('AGREE', 'TENSION', 'INCOMPARABLE', 'PENDING')
SCORING = {'BLIND_FROZEN': 'BLIND', 'CATALOG_WINDOWS': 'REPRODUCTION', 'NONBLIND_CONTAMINATED': 'NOT-BLIND',
           'ARCHIVAL_POSTFIT': 'PRIOR'}       # as src/latent_report/literature.py SCORING (PI, 6 Dec 2026)
RATES = {
    'outcome_success': 'O1: the run is complete with verify PASS, its literature comparison is valid and holds at least '
                       'one comparable item (AGREE or TENSION; PENDING and INCOMPARABLE excluded), and every TENSION is '
                       'resolved and not ours (P5 EXPLAINED or GENUINE-DISAGREEMENT and P6 their-issue or convention); '
                       'false if the run is not complete or verified, or a TENSION is unresolved or attributed to us; '
                       'null when nothing is comparable or there is no valid comparison. all_agree is the strict form '
                       '(every comparable item AGREE)',
    'learning_event': 'the run needed a new lesson (a new catalogue entry) or a skill change; a recurrence of a known '
                      'lesson is not one',
    'intervention': 'an Ask-PI question that reached the PI (miss or partial), an issue item with needs_PI_action '
                    '(AGENTS.md always sends it), or a PI correction or manual action; Ask-PI hits are logged, not counted',
    'sufficient': 'derived convenience: outcome_success and not learning_event (null when outcome_success is null)',
}
EXCUSED_P5 = ('EXPLAINED', 'GENUINE-DISAGREEMENT')
EXCUSED_P6 = ('their-issue', 'convention')
PSC_STATUS = (('ACCEPTED', 'accepted'), ('REJECTED', 'rejected'), ('APPLIED', 'applied'))


class Refused(Exception):
    pass


def utc_now():
    return dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def parse_utc(s):
    return dt.datetime.strptime(s, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=dt.timezone.utc) if s else None


def sha256_file(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def rel(p):
    p = Path(p).resolve()
    try:
        return str(p.relative_to(REPO))
    except ValueError:
        return str(p)


def load_json(p):
    return json.loads(Path(p).read_text())


def git(*args):
    p = subprocess.run(['git', *args], cwd=REPO, capture_output=True, text=True)
    return p.stdout.strip() if p.returncode == 0 else None


# ------------------------------------------------------------------------------------------------ skills version
def skills_version(root=SKILLS):
    """(sha256, n_files) over the tree: sorted relative paths, each with the sha256 of its bytes. Symlinks are hashed
    by target, __pycache__ and .DS_Store are left out."""
    root = Path(root)
    h, n = hashlib.sha256(), 0
    for p in sorted(root.rglob('*')):
        if '__pycache__' in p.parts or p.name == '.DS_Store' or p.is_dir() and not p.is_symlink():
            continue
        r = p.relative_to(root).as_posix()
        digest = ('link:' + str(Path(p).readlink())) if p.is_symlink() else sha256_file(p)
        h.update(f'{r}\0{digest}\n'.encode())
        n += 1
    return h.hexdigest(), n


def freeze_line(log_dir, wave):
    """The last freeze line of a wave in <campaign>/skills_freeze.jsonl, or None."""
    f = Path(log_dir) / 'skills_freeze.jsonl'
    if not f.exists():
        return None
    lines = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
    lines = [x for x in lines if x.get('wave') == wave]
    return lines[-1] if lines else None


def freeze(campaign_dir, wave, allow_dirty=False):
    """Append the frozen skills version of a wave; refuses uncommitted changes under skills/."""
    version, n = skills_version()
    dirty = bool(git('status', '--porcelain', '--', 'skills'))
    if dirty and not allow_dirty:
        raise Refused('skills/ has uncommitted changes: commit them (or pass --allow-dirty and say why) before a freeze')
    rec = dict(schema='latent-skills-freeze.v1', wave=wave, skills_version=version, n_files=n,
               head=git('rev-parse', '--short', 'HEAD'), skills_commit=git('log', '-1', '--format=%h', '--', 'skills'),
               dirty=dirty, utc=utc_now())
    f = Path(campaign_dir) / 'skills_freeze.jsonl'
    f.parent.mkdir(parents=True, exist_ok=True)
    with f.open('a') as fh:
        fh.write(json.dumps(rec, sort_keys=True) + '\n')
    return f, rec


# ------------------------------------------------------------------------------------------------ readers
VERIFY_LINE = re.compile(r'verify: (\d+) bound, (\d+) drifted, (\d+) missing')


def parse_verify(text, exit_code):
    lines = [x for x in (text or '').splitlines() if x.strip()]
    line = next((x for x in reversed(lines) if x.startswith('verify:')), lines[-1] if lines else None)
    m = VERIFY_LINE.search(line or '')
    drifted, missing = (int(m.group(2)), int(m.group(3))) if m else (None, None)
    ok = exit_code == 0 and drifted == 0 and missing == 0
    return dict(result='PASS' if ok else 'FAIL', exit_code=exit_code, line=line, drifted=drifted, missing=missing)


def run_verify(run):
    p = subprocess.run([str(REPO / 'bin' / 'agenticlat'), 'verify', '--out', str(run)], cwd=REPO,
                       capture_output=True, text=True)
    return parse_verify(p.stdout + p.stderr, p.returncode)


def run_literature_check(run):
    """True / False from `assemble-report --stage literature` (read-only); None when there is no comparison."""
    if not (Path(run) / 'literature' / 'comparison.json').is_file():
        return None
    p = subprocess.run([str(REPO / 'bin' / 'agenticlat'), 'assemble-report', '--out', str(run), '--stage',
                        'literature'], cwd=REPO, capture_output=True, text=True)
    return p.returncode == 0 and 'literature: valid' in p.stdout


def parse_done(text):
    """The key=value fields of a status/<run>.done line written by hpc/cat231_array.sbatch."""
    return dict(re.findall(r'(\w+)=(\S+)', text or ''))


def engine_info(run):
    run = Path(run)
    p0 = run / 'literature' / 'P0_frozen.json'
    if p0.is_file():
        e = load_json(p0).get('engine') or {}
        m = re.search(r'engine (\w+)', e.get('commit_record') or '')
        return dict(commit=m.group(1) if m else None, code_sha256=e.get('code_sha256'),
                    unchanged_since_run=e.get('unchanged_since_run'), source=rel(p0) + '#engine')
    c = run.parent / 'COMMIT.txt'
    if c.is_file():
        t = c.read_text()
        m, s = re.search(r'engine (\w+)', t), re.search(r'code_sha256 ([0-9a-f]{64})', t)
        return dict(commit=m.group(1) if m else None, code_sha256=s.group(1) if s else None,
                    unchanged_since_run=None, source=rel(c))
    return dict(commit=git('log', '-1', '--format=%h', '--', 'src/agenticlat'), code_sha256=None,
                unchanged_since_run=None, source='git log -1 -- src/agenticlat (when the record was made)')


def effective_label(run):
    """The frozen label, or the latest dated sidecar bound to it (as latent_report.literature.effective_label)."""
    run = Path(run)
    p0f = run / 'literature' / 'P0_frozen.json'
    label = load_json(p0f).get('P0_STATUS')
    sha = sha256_file(p0f)
    for f in sorted((run / 'literature').glob('P0_status_*.json')):
        side = load_json(f)
        if side.get('frozen_file_sha256') == sha and side.get('P0_STATUS') in SCORING:
            label = side['P0_STATUS']
    return label


def verdict_block(run, cmp_, label, valid):
    counts = collections.Counter({k: 0 for k in VERDICTS})
    after = collections.Counter({k: 0 for k in VERDICTS})
    after_of = {}
    for rr in cmp_.get('reruns') or []:
        for res in rr.get('results') or []:
            if res.get('item') and res.get('verdict_after') in VERDICTS:
                after_of[res['item']] = res['verdict_after']
    tension = []
    for it in cmp_.get('items') or []:
        v = (it.get('P3') or {}).get('verdict')
        if v not in VERDICTS:
            raise Refused(f'item {it.get("id")}: P3 verdict {v!r} is not one of {VERDICTS}')
        counts[v] += 1
        after[after_of.get(it.get('id'), v)] += 1
        if v == 'TENSION':
            p5, p6 = (it.get('P5') or {}).get('verdict'), (it.get('P6') or {}).get('attribution')
            tension.append(dict(id=it.get('id'), quantity=it.get('quantity'), P5=p5, attribution=p6,
                                excused=p5 in EXCUSED_P5 and p6 in EXCUSED_P6))
    return dict(source=rel(Path(run) / 'literature' / 'comparison.json'),
                comparison_sha256=sha256_file(Path(run) / 'literature' / 'comparison.json'), valid=valid,
                scoring=SCORING.get(label, 'NOT-BLIND'), n_items=len(cmp_.get('items') or []),
                counts=dict(counts), counts_after_reruns=dict(after), tension_items=tension)


def catalog_table(run):
    """Counts from the engine's report/comparison.ecsv of a catalog-window run (stdlib parser; information only)."""
    f = Path(run) / 'report' / 'comparison.ecsv'
    if not f.is_file():
        return None
    rows = [x for x in f.read_text().splitlines() if x and not x.startswith('#')]
    if len(rows) < 2:
        return None
    head = rows[0].split()
    tab = [dict(zip(head, r.split())) for r in rows[1:]]

    def num(r, k):
        try:
            return float(r[k])
        except (KeyError, ValueError):
            return None
    meas = [r for r in tab if r.get('agent_upper_limit') == 'False' and r.get('ref_upper_limit') == 'False']
    within = lambda k: sum(1 for r in meas if num(r, k) is not None and abs(num(r, k)) <= 2)
    ts = [num(r, 'TS_ratio') for r in meas if num(r, 'TS_ratio') is not None]
    return dict(source=rel(f), n_windows=len(tab), n_measured=len(meas),
                n_index_within_2sigma=within('index_diff_sigma'), n_flux_within_2sigma=within('flux_diff_sigma'),
                TS_ratio_min=round(min(ts), 4) if ts else None, TS_ratio_max=round(max(ts), 4) if ts else None)


def catalogue_lessons(cmp_, catalogue_text, cmp_sha256=None):
    """[{id, status, key, source}] for the comparison's lessons, from the catalogue: an entry whose key is
    <event>/<lesson id> is new; a recurrence line with that key names the entry it repeats. An entry with that key
    made by another comparison of the same event (its header records that comparison's sha256) is a recurrence for
    this run: the lesson existed before (campaign lesson S9-6, 7 Dec 2026: a pilot comparison of the same burst had
    created CAT-001..003, which a campaign run of that burst then counted as new)."""
    out, missing = [], []
    entries = list(re.finditer(r'^### (CAT-\d{3})\b', catalogue_text or '', flags=re.M))
    for les in cmp_.get('lessons') or []:
        key = f'{cmp_["event"]}/{les["id"]}'
        hit = None
        for i, m in enumerate(entries):
            body = catalogue_text[m.start():entries[i + 1].start() if i + 1 < len(entries) else len(catalogue_text)]
            if f'<!-- key: {key};' in body:
                made_by = re.search(r'comparison sha256 ([0-9a-f]{8,})', body)
                own = cmp_sha256 is None or made_by is None or cmp_sha256.startswith(made_by.group(1))
                hit = (m.group(1), 'new' if own else 'recurrence')
            elif f'(recurrence key {key})' in body:
                hit = (m.group(1), 'recurrence')
            if hit:
                break
        if not hit:
            missing.append(key)
            continue
        out.append(dict(id=hit[0], status=hit[1], key=key, source='literature/comparison.json lessons'))
    if missing:
        raise Refused(f'lessons not in the catalogue (run `bin/agenticlat assemble-report --stage lessons` first): '
                      f'{", ".join(missing)}')
    return out


def skill_changes(cmp_, lessons):
    """SC-<entry> for each NEW lesson that proposes a skill change (a recurrence triggers no new change)."""
    by_key = {x['key']: x for x in lessons}
    out = []
    for les in cmp_.get('lessons') or []:
        psc = les.get('proposed_skill_change')
        entry = by_key.get(f'{cmp_["event"]}/{les["id"]}')
        if not psc or not entry or entry['status'] != 'new':
            continue
        st = next((v for k, v in PSC_STATUS if k in (psc.get('status') or '').upper()), 'proposed')
        out.append(dict(id=f'SC-{entry["id"]}', file=psc.get('file'), lesson=entry['id'], status=st, commit=None,
                        change=psc.get('change')))
    return out


def journal_events(journal, campaign, burst, kind):
    """The Ask-PI events of one burst and run kind, each with its latest resolution folded in."""
    f = Path(journal)
    if not f.exists():
        return []
    events, res = {}, {}
    for line in f.read_text().splitlines():
        if not line.strip():
            continue
        x = json.loads(line)
        if x.get('schema') == 'latent-ask-pi-event.v1':
            events[x['id']] = x
        elif x.get('schema') == 'latent-ask-pi-resolution.v1':
            res[x['id']] = x
    out = []
    for e in events.values():
        if e.get('campaign') == campaign and e.get('burst') == burst and e.get('run_kind') in (kind, None):
            if e['id'] in res:
                e = dict(e, pi_answer=res[e['id']].get('pi_answer'), closed_by=res[e['id']].get('closed_by'))
            out.append(e)
    return sorted(out, key=lambda e: e['utc'])


def containment_guard(run, ledger=CONTAINMENT):
    """Refuse a run folder the containment list names (a workspace it lies in, or a product hash)."""
    f = Path(ledger)
    if not f.exists():
        return
    run = Path(run).resolve()
    hashes = {sha256_file(p) for p in (run / 'literature' / 'comparison.json', run / 'summary.json') if p.is_file()}
    for line in f.read_text().splitlines():
        if not line.strip():
            continue
        x = json.loads(line)
        ws = x.get('workspace')
        if ws and (run == Path(ws).resolve() or Path(ws).resolve() in run.parents):
            raise Refused(f'{rel(run)} lies in a contained workspace (notes/containment.jsonl): never in the campaign log')
        if hashes & set(x.get('output_sha256') or []):
            raise Refused(f'{rel(run)} holds a product listed in notes/containment.jsonl: refused')


# ------------------------------------------------------------------------------------------------ the rule
def rates(rec):
    """The three rates of a record (RATES), from its own fields: (outcome_success, outcome, learning_event,
    intervention, n_interventions, sufficient)."""
    reasons = []
    ran = rec['run_status'] == 'complete' and rec['verify']['result'] == 'PASS'
    if not ran:
        reasons.append(f'run_status {rec["run_status"]}, verify {rec["verify"]["result"]}')
    block = rec.get('reproduction') or rec.get('literature')
    comparable = counted = excused = 0
    all_agree = None
    if not block:
        reasons.append('no literature comparison yet')
        det = None
    elif block.get('valid') is False:
        reasons.append('the literature comparison does not pass --stage literature')
        det = None
    else:
        c = block['counts']
        comparable = c['AGREE'] + c['TENSION']
        counted = [x['id'] for x in block['tension_items'] if not x['excused']]
        excused = [x['id'] for x in block['tension_items'] if x['excused']]
        if comparable == 0:
            reasons.append(f'no comparable item ({c["INCOMPARABLE"]} INCOMPARABLE, {c["PENDING"]} PENDING)')
            det = None
        else:
            det = True
            all_agree = c['TENSION'] == 0
            if counted:
                reasons.append(f'TENSION unresolved or ours: {", ".join(counted)}')
            if excused:
                reasons.append(f'TENSION resolved and not ours (excused): {", ".join(excused)}')
    if not ran:
        success = False
    elif det is None:
        success = None
    else:
        success = not counted
    outcome = dict(rule='O1', comparable=comparable, all_agree=all_agree,
                   tension_counted=counted or [], tension_excused=excused or [],
                   reasons=reasons or [f'{comparable} comparable item(s), all AGREE'])
    learning = bool([x for x in rec['lessons'] if x['status'] == 'new'] or rec['skill_changes'])
    ivs = [i for i in rec['interventions']]
    n_iv = len(ivs)
    sufficient = None if success is None else (success and not learning)
    return success, outcome, learning, n_iv > 0, n_iv, sufficient


def apply_rates(rec):
    s, outcome, learning, iv, n_iv, suff = rates(rec)
    rec.update(outcome_success=s, outcome=outcome, learning_event=learning, intervention=iv, n_interventions=n_iv,
               sufficient=suff)
    return rec


RATE_KEYS = ('outcome_success', 'outcome', 'learning_event', 'intervention', 'n_interventions', 'sufficient')


def rate_problems(rec):
    """Stored rate fields that do not follow from the record's own fields."""
    want = apply_rates(json.loads(json.dumps(rec)))
    return [f'{k}={rec.get(k)!r} but the rates give {want[k]!r}' for k in RATE_KEYS if rec.get(k) != want[k]]


# ------------------------------------------------------------------------------------------------ build
def burst_and_kind(run):
    m = re.match(r'^(.+)_(auto|catalog)$', Path(run).name)
    if not m:
        raise Refused(f'{Path(run).name}: a run folder name ends in _auto or _catalog')
    return m.group(1), m.group(2)


def build_record(run, *, wave, order, campaign=None, purpose='campaign', held_out=False, attempt=1,
                 verify=None, literature_valid=None, catalogue_text=None, ask_pi=(), extra_lessons=(),
                 extra_skill_changes=(), interventions=(), done=None, cpus=None, agent_wall_s=None,
                 agent_source=None, tokens=(None, None, None), made_by='unknown', notes=(), freeze=None,
                 skills=None):
    run = Path(run).resolve()
    burst, kind = burst_and_kind(run)
    campaign = campaign or run.parent.name
    s = load_json(run / 'summary.json') if (run / 'summary.json').is_file() else {}
    status = s.get('run_status') or ('missing' if not s else s.get('status'))
    if status not in ('complete', 'partial', 'refused', 'failed', 'missing'):
        status = 'failed' if status else 'missing'
    issues = s.get('issues') or []
    lit = rep = None
    lessons, changes, reruns = list(extra_lessons), [], dict(n=0, folders=[], kinds=[])
    cmp_file = run / 'literature' / 'comparison.json'
    if cmp_file.is_file():
        cmp_ = load_json(cmp_file)
        block = verdict_block(run, cmp_, effective_label(run), literature_valid)
        if block['scoring'] == 'REPRODUCTION':
            rep = block
        else:
            lit = block
        if block['scoring'] == 'REPRODUCTION' and kind != 'catalog' or kind == 'catalog' and rep is None:
            raise Refused(f'{rel(run)}: run kind {kind} with scoring {block["scoring"]}')
        found = catalogue_lessons(cmp_, catalogue_text if catalogue_text is not None else
                                  (CATALOGUE.read_text() if CATALOGUE.exists() else ''),
                                  cmp_sha256=hashlib.sha256(cmp_file.read_bytes()).hexdigest())
        lessons = found + [x for x in lessons if x['id'] not in {y['id'] for y in found}]
        changes = skill_changes(cmp_, found)
        rr = cmp_.get('reruns') or []
        reruns = dict(n=len(rr), folders=[x.get('folder') for x in rr if x.get('folder')],
                      kinds=[x.get('kind') for x in rr if x.get('kind')])
    for sc in extra_skill_changes:          # a manual entry updates the derived one (status, commit) or adds one
        base = next((x for x in changes if x['id'] == sc['id']), {})
        merged = dict(base, **{k: v for k, v in sc.items() if v is not None})
        changes = [x for x in changes if x['id'] != sc['id']] + [dict(dict.fromkeys(
            ('id', 'file', 'lesson', 'status', 'commit', 'change')), **merged)]
    ivs = [dict(kind='ask_pi', ref=e['id'], note=f'{e["outcome"]}: {e["question"][:160]}')
           for e in ask_pi if e['outcome'] in ('miss', 'partial') and not e.get('sent_by_rule')]
    ivs += [dict(kind='issue', ref=f'report/issues.md#{i.get("kind")}', note=(i.get('request') or '')[:200])
            for i in issues if i.get('needs_PI_action')]
    ivs += list(interventions)
    # cost
    wall, wsrc = None, None
    if done and done.get('start') and done.get('end'):
        wall = (parse_utc(done['end']) - parse_utc(done['start'])).total_seconds()
        wsrc = f'status/{run.name}.done start-end (cluster task {done.get("task")}, {done.get("node")})'
    elif s.get('made_utc') and (run / 'check_data.json').is_file():
        c0 = load_json(run / 'check_data.json').get('utc')
        if c0:
            wall = (parse_utc(s['made_utc']) - parse_utc(c0)).total_seconds()
            wsrc = 'check_data.json utc to summary.json made_utc'
    cpu_h = round(wall * cpus / 3600, 4) if wall is not None and cpus else None
    if agent_wall_s is None and cmp_file.is_file() and (run / 'literature' / 'P0_frozen.json').is_file():
        t0 = load_json(run / 'literature' / 'P0_frozen.json').get('frozen_utc')
        t1 = load_json(cmp_file).get('compared_utc')
        if t0 and t1:
            agent_wall_s = (parse_utc(t1) - parse_utc(t0)).total_seconds()
            agent_source = 'literature/P0_frozen.json frozen_utc to comparison.json compared_utc (literature step only)'
    version, n_files = skills or skills_version()
    fz = freeze
    cat = CATALOGUE if catalogue_text is None else None
    rec = dict(
        schema='latent-campaign-outcome.v1', record_id=f'{campaign}/{burst}_{kind}/{attempt}', made_utc=utc_now(),
        made_by=made_by, campaign=campaign, burst=burst, event=s.get('event'), run_kind=kind, purpose=purpose,
        held_out=bool(held_out), wave=wave, order=order, attempt=attempt,
        run=dict(folder=rel(run), summary_sha256=sha256_file(run / 'summary.json') if s else None,
                 summary_made_utc=s.get('made_utc')),
        engine=engine_info(run),
        skills=dict(version=version, n_files=n_files, head=git('rev-parse', '--short', 'HEAD'),
                    dirty=bool(git('status', '--porcelain', '--', 'skills')) if skills is None else None,
                    frozen_version=fz.get('skills_version') if fz else None,
                    frozen_for_wave=(fz.get('skills_version') == version) if fz else None,
                    lessons_catalogue_sha256=sha256_file(cat) if cat and cat.exists() else None),
        run_status=status, verify=verify or dict(result='NOT_RUN', exit_code=None, line=None),
        issues=dict(n=len(issues), n_needs_PI_action=sum(1 for i in issues if i.get('needs_PI_action')),
                    kinds=sorted({str(i.get('kind')) for i in issues})),
        reproduction=rep, literature=lit, catalog_table=catalog_table(run) if kind == 'catalog' else None,
        outcome_success=None, outcome=None, learning_event=None, intervention=None, n_interventions=None,
        sufficient=None, lessons=lessons,
        skill_changes=changes, ask_pi=list(ask_pi), interventions=ivs, diagnostic_reruns=reruns,
        cost=dict(engine_wall_s=wall, engine_cpus=cpus, engine_cpu_h=cpu_h, engine_source=wsrc,
                  agent_wall_s=agent_wall_s, agent_source=agent_source, tokens_in=tokens[0], tokens_out=tokens[1],
                  tokens_source=tokens[2]),
        notes=list(notes))
    return apply_rates(rec)


# ------------------------------------------------------------------------------------------------ validate, append
def schema_problems(rec):
    try:
        import jsonschema
    except ImportError:
        return [] if rec.get('schema') == 'latent-campaign-outcome.v1' else ['schema field']
    v = jsonschema.Draft7Validator(json.loads(SCHEMA.read_text()))
    return [f'{"/".join(map(str, e.path)) or "<root>"}: {e.message}' for e in v.iter_errors(rec)]


def read_log(log):
    f = Path(log)
    return [json.loads(x) for x in f.read_text().splitlines() if x.strip()] if f.exists() else []


def append(log, rec):
    bad = schema_problems(rec)
    if bad:
        raise Refused('the record does not match schemas/campaign_outcome.schema.json:\n  ' + '\n  '.join(bad))
    why = rate_problems(rec)
    if why:
        raise Refused('the rates do not follow from the record: ' + '; '.join(why))
    old = read_log(log)
    if any(x['record_id'] == rec['record_id'] for x in old):
        raise Refused(f'{rec["record_id"]} is already in {rel(log)}: a corrected record is a new --attempt')
    if any(x['campaign'] == rec['campaign'] and x['order'] == rec['order'] for x in old):
        raise Refused(f'order {rec["order"]} is already used in {rel(log)}')
    Path(log).parent.mkdir(parents=True, exist_ok=True)
    with Path(log).open('a') as fh:
        fh.write(json.dumps(rec, sort_keys=True) + '\n')


def _kv(spec, n):
    parts = spec.split(':', n - 1)
    return parts + [None] * (n - len(parts))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    r = sub.add_parser('record', help='build, validate and append one outcome record')
    r.add_argument('--run', required=True)
    r.add_argument('--wave', type=int, required=True)
    r.add_argument('--order', type=int, help='run order index (default: the next free one in the log)')
    r.add_argument('--log', help='default runs/<campaign>/campaign_log.jsonl (the run folder\'s parent)')
    r.add_argument('--ask-pi-log', help='default runs/<campaign>/ask_pi_log.jsonl')
    r.add_argument('--purpose', default='campaign', choices=['campaign', 'repeat', 'regression', 'held_out',
                                                             'demonstration', 'correction'])
    r.add_argument('--held-out', action='store_true')
    r.add_argument('--attempt', type=int, default=1)
    r.add_argument('--catalogue', default=str(CATALOGUE))
    r.add_argument('--lesson', action='append', default=[], help='ID:new|recurrence (cluster or engine lessons)')
    r.add_argument('--skill-change', action='append', default=[], help='SC-ID:status[:commit[:file]]')
    r.add_argument('--intervention', action='append', default=[], help='kind:note (correction or manual)')
    r.add_argument('--cpus', type=int, help='CPUs of the engine task (3 for hpc/cat231_array.sbatch)')
    r.add_argument('--agent-wall-s', type=float)
    r.add_argument('--tokens-in', type=int)
    r.add_argument('--tokens-out', type=int)
    r.add_argument('--tokens-source')
    r.add_argument('--made-by', default='unknown agent')
    r.add_argument('--note', action='append', default=[])
    r.add_argument('--no-verify', action='store_true', help='take the verify result from the .done marker instead')
    r.add_argument('--dry-run', action='store_true', help='print the record, append nothing')
    f = sub.add_parser('freeze', help='record the skills version frozen for a wave')
    f.add_argument('--wave', type=int, required=True)
    f.add_argument('--campaign-dir', default=str(REPO / 'runs' / 'cat231'))
    f.add_argument('--allow-dirty', action='store_true')
    sub.add_parser('skills-version')
    v = sub.add_parser('validate')
    v.add_argument('--log', required=True)
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'skills-version':
            print('%s %d files' % skills_version())
            return 0
        if a.cmd == 'freeze':
            path, rec = freeze(a.campaign_dir, a.wave, a.allow_dirty)
            print(f'freeze: wave {a.wave} skills {rec["skills_version"][:16]} ({rec["n_files"]} files, HEAD '
                  f'{rec["head"]}) -> {rel(path)}')
            return 0
        if a.cmd == 'validate':
            bad = 0
            for i, rec in enumerate(read_log(a.log), 1):
                probs = schema_problems(rec)
                probs += rate_problems(rec)
                for p in probs:
                    print(f'line {i} ({rec.get("record_id")}): {p}')
                bad += bool(probs)
            print(f'validate: {len(read_log(a.log))} records, {bad} with problems')
            return 1 if bad else 0
        run = Path(a.run).resolve()
        containment_guard(run)
        campaign_dir = run.parent
        log = Path(a.log) if a.log else campaign_dir / 'campaign_log.jsonl'
        journal = Path(a.ask_pi_log) if a.ask_pi_log else campaign_dir / 'ask_pi_log.jsonl'
        burst, kind = burst_and_kind(run)
        done_f = campaign_dir / 'status' / f'{run.name}.done'
        done = parse_done(done_f.read_text()) if done_f.is_file() else None
        if a.no_verify:
            ve = int(done['verify_exit']) if done and 'verify_exit' in done else None
            verify = dict(result='PASS' if ve == 0 else ('NOT_RUN' if ve is None else 'FAIL'), exit_code=ve,
                          line=f'from {rel(done_f)}' if done else None)
        else:
            verify = run_verify(run)
        lessons = [dict(id=i, status=st or 'new', key=None, source='--lesson') for i, st in
                   (_kv(x, 2) for x in a.lesson)]
        scs = [dict(id=i, status=st or 'proposed', commit=c, file=fl, lesson=i[3:] if i.startswith('SC-') else None,
                    change=None) for i, st, c, fl in (_kv(x, 4) for x in a.skill_change)]
        ivs = [dict(kind=k, ref=None, note=n or '') for k, n in (_kv(x, 2) for x in a.intervention)]
        order = a.order or max([x['order'] for x in read_log(log)] + [0]) + 1
        rec = build_record(
            run, wave=a.wave, order=order, purpose=a.purpose, held_out=a.held_out, attempt=a.attempt, verify=verify,
            literature_valid=run_literature_check(run), catalogue_text=Path(a.catalogue).read_text()
            if Path(a.catalogue).exists() else '', ask_pi=journal_events(journal, campaign_dir.name, burst, kind),
            extra_lessons=lessons, extra_skill_changes=scs, interventions=ivs, done=done, cpus=a.cpus,
            agent_wall_s=a.agent_wall_s, agent_source='--agent-wall-s' if a.agent_wall_s is not None else None,
            tokens=(a.tokens_in, a.tokens_out, a.tokens_source), made_by=a.made_by, notes=a.note,
            freeze=freeze_line(campaign_dir, a.wave))
        if Path(a.catalogue).resolve() == CATALOGUE.resolve() and CATALOGUE.exists():
            rec['skills']['lessons_catalogue_sha256'] = sha256_file(CATALOGUE)
        if a.dry_run:
            bad = schema_problems(rec)
            print(json.dumps(rec, indent=1, sort_keys=True))
            print(f'dry run: {"valid" if not bad else bad}; nothing appended', file=sys.stderr)
            return 1 if bad else 0
        append(log, rec)
        print(f'record: {rec["record_id"]} order {order}: outcome success {rec["outcome_success"]} '
              f'({"; ".join(rec["outcome"]["reasons"])}), learning event {rec["learning_event"]}, interventions '
              f'{rec["n_interventions"]} -> {rel(log)}')
        return 0
    except Refused as exc:
        print(f'campaign_outcome: REFUSED: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())

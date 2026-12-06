#!/usr/bin/env python3
"""The agentic-engineering metrics of a LATENT campaign (paper 2), from its outcome log and the lessons catalogue.

    python3 scripts/campaign_metrics.py --log runs/cat231/campaign_log.jsonl --out runs/cat231/metrics
    python3 scripts/campaign_metrics.py --synthetic 40 --out <dir>       # a synthetic log, to check the machinery

Reads runs/<campaign>/campaign_log.jsonl (schemas/campaign_outcome.schema.json, written by
scripts/campaign_outcome.py) and, when present, runs/<campaign>/ask_pi_log.jsonl and the regression set
runs/<campaign>/regression_set.json (a JSON list of "<burst>_<kind>" tasks). Writes metrics.md (tables),
metrics.json (every number) and four PNG figures in the PI's PlotHelper style (src/latent_plot):
  fig_sufficiency.png  sufficiency rate per batch in run order, catalog-window runs (REPRODUCTION) and auto runs
                       (BLIND) apart, with the held-out score; Wilson 68% intervals
  fig_newfix.png       new lessons and skill changes per 10 bursts; Good-Turing P(new fix) = N1/N
  fig_askpi.png        Ask-PI hit rate and PI questions per burst
  fig_cost.png         CPU-h and agent wall time per burst
Definitions (PI, 6 Dec 2026; the rule S1 is scripts/campaign_outcome.py RULE_S1):
  sufficiency rate   share of tasks with sufficient true among those with sufficient true or false (null left out),
                     per batch of --batch tasks of one run kind, records of purpose campaign only
  new-fix rate       new lessons (catalogue entries first triggered) and skill changes (SC ids first seen) per 10
                     bursts, bursts in the order of their first record
  Good-Turing        N1/N after each batch: N1 = lesson ids triggered by exactly one burst so far (new or
                     recurrence), N = bursts so far
  Ask-PI hit rate    hits / intended questions; PI questions per burst = events that reached the PI / bursts
  pass^k             per task (burst, kind, skills version, engine commit) with n >= k attempts and c successes:
                     C(c, k) / C(n, k), averaged over tasks (tau-bench); success = sufficient true (tasks with an
                     undetermined attempt are left out), and separately run complete with verify PASS
  regression         per skills version with regression records: a task of the regression set that was sufficient
                     (or ran clean) under an earlier version and is not now is a regression
  held-out           the sufficiency rate of held_out records (frozen skills), reported apart from the curve
  interventions      share of bursts with at least one human intervention, and interventions per burst
  cost               engine wall and CPU-h, agent wall and tokens per burst (sum over its run kinds)
Records whose run folder the local containment list names are refused (scripts/campaign_outcome.py
containment_guard): a contained run never enters these metrics.
"""
import argparse
import collections
import json
import math
import random
import statistics
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'scripts'))
sys.path.insert(1, str(REPO / 'src'))                 # latent_plot, the PI's PlotHelper style
import campaign_outcome as CO  # noqa: E402

KINDS = (('catalog', 'REPRODUCTION (catalog-window runs)'), ('auto', 'BLIND (auto runs)'))


# ------------------------------------------------------------------------------------------------ helpers
def wilson(k, n, z=1.0):
    """Wilson score interval (z = 1: 68%) for k successes in n."""
    if n == 0:
        return None, None
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def batches(items, size):
    return [items[i:i + size] for i in range(0, len(items), size)]


def fmt(x, nd=2):
    if x is None:
        return '-'
    if isinstance(x, float):
        return f'{x:.{nd}f}'
    return str(x)


def latest(records):
    """The latest attempt per (burst, kind) among records."""
    out = {}
    for r in sorted(records, key=lambda r: (r['attempt'], r['order'])):
        out[(r['burst'], r['run_kind'])] = r
    return out


def check_records(records, ledger=CO.CONTAINMENT):
    """Schema and S1 problems per record; refuses outright if a record's run folder is contained."""
    problems = {}
    for r in records:
        p = CO.schema_problems(r)
        s, _ = CO.sufficiency(r)
        if s != r.get('sufficient'):
            p.append(f'sufficient={r.get("sufficient")} but S1 gives {s}')
        if p:
            problems[r.get('record_id')] = p
        folder = REPO / r['run']['folder'] if not Path(r['run']['folder']).is_absolute() else Path(r['run']['folder'])
        if folder.exists():
            CO.containment_guard(folder, ledger)
    return problems


# ------------------------------------------------------------------------------------------------ metrics
def sufficiency_curve(records, size):
    out = {}
    for kind, _ in KINDS:
        rs = sorted([r for r in records if r['run_kind'] == kind], key=lambda r: r['order'])
        rows = []
        for i, b in enumerate(batches(rs, size), 1):
            t = sum(1 for r in b if r['sufficient'] is True)
            f = sum(1 for r in b if r['sufficient'] is False)
            u = sum(1 for r in b if r['sufficient'] is None)
            lo, hi = wilson(t, t + f)
            rows.append(dict(batch=i, order_from=b[0]['order'], order_to=b[-1]['order'], n=len(b), sufficient=t,
                             insufficient=f, undetermined=u, rate=t / (t + f) if t + f else None, lo68=lo, hi68=hi))
        out[kind] = rows
    return out


def burst_outcomes(records):
    """Per burst: sufficient over its latest campaign records of each kind (all true: true; any false: false)."""
    by = collections.defaultdict(list)
    for (b, _k), r in latest(records).items():
        by[b].append(r)
    out = []
    for b, rs in by.items():
        vals = [r['sufficient'] for r in rs]
        s = False if False in vals else (None if None in vals else True)
        out.append(dict(burst=b, kinds=sorted(r['run_kind'] for r in rs), sufficient=s,
                        order=max(r['order'] for r in rs)))
    return sorted(out, key=lambda x: x['order'])


def burst_sequence(records):
    """Bursts in the order of their first record, each with its records."""
    by = collections.defaultdict(list)
    for r in records:
        by[r['burst']].append(r)
    return sorted(by.items(), key=lambda kv: min(r['order'] for r in kv[1]))


def newfix_and_goodturing(records, size):
    seq = burst_sequence(records)
    seen_sc, seen_versions, trig = set(), set(), collections.defaultdict(set)
    rows = []
    for i, b in enumerate(batches(seq, size), 1):
        n_new = n_sc = n_ver = 0
        for burst, rs in b:
            ids_new = {x['id'] for r in rs for x in r['lessons'] if x['status'] == 'new'}
            n_new += len(ids_new)
            for r in sorted(rs, key=lambda r: r['order']):
                for sc in r['skill_changes']:
                    if sc['id'] not in seen_sc:
                        seen_sc.add(sc['id'])
                        n_sc += 1
                if r['skills']['version'] not in seen_versions:
                    n_ver += bool(seen_versions)          # the first version seen is the baseline, not a change
                    seen_versions.add(r['skills']['version'])
                for x in r['lessons']:
                    trig[x['id']].add(burst)
        n_so_far = sum(len(bb) for bb in batches(seq, size)[:i])
        counts = collections.Counter(len(v) for v in trig.values())
        n1, n2 = counts.get(1, 0), counts.get(2, 0)
        rows.append(dict(batch=i, bursts=len(b), bursts_so_far=n_so_far, new_lessons=n_new,
                         new_lessons_per10=10 * n_new / len(b), skill_changes=n_sc, skill_changes_per10=10 * n_sc / len(b),
                         skills_versions_new=n_ver, lesson_ids_so_far=len(trig), N1=n1, N2=n2,
                         good_turing=n1 / n_so_far if n_so_far else None))
    singletons = sorted(k for k, v in trig.items() if len(v) == 1)
    return rows, dict(lesson_trigger_counts={k: len(v) for k, v in sorted(trig.items())}, singletons=singletons)


def askpi_and_interventions(records, size, journal_events=()):
    seq = burst_sequence(records)
    rows = []
    for i, b in enumerate(batches(seq, size), 1):
        ev = [e for _, rs in b for r in rs for e in r['ask_pi']]
        hits = sum(1 for e in ev if e['outcome'] == 'hit')
        part = sum(1 for e in ev if e['outcome'] == 'partial')
        miss = sum(1 for e in ev if e['outcome'] == 'miss')
        asked = sum(1 for e in ev if e['asked_pi'])
        iv = {burst: sum(len(r['interventions']) for r in rs) for burst, rs in b}
        rows.append(dict(batch=i, bursts=len(b), questions=len(ev), hits=hits, partial=part, misses=miss,
                         hit_rate=hits / len(ev) if ev else None, pi_questions=asked,
                         pi_questions_per_burst=asked / len(b), bursts_with_intervention=sum(1 for v in iv.values() if v),
                         intervention_rate=sum(1 for v in iv.values() if v) / len(b),
                         interventions_per_burst=sum(iv.values()) / len(b)))
    in_records = {e['id'] for r in records for e in r['ask_pi']}
    campaign_level = [e for e in journal_events if e.get('schema') == 'latent-ask-pi-event.v1' and not e.get('burst')]
    orphans = [e['id'] for e in journal_events if e.get('schema') == 'latent-ask-pi-event.v1' and e.get('burst')
               and e['id'] not in in_records]
    return rows, dict(campaign_level_events=len(campaign_level),
                      campaign_level_hits=sum(1 for e in campaign_level if e['outcome'] == 'hit'),
                      orphan_events=orphans)


def pass_k(records, kmax=5):
    groups = collections.defaultdict(list)
    for r in records:
        groups[(r['burst'], r['run_kind'], r['skills']['version'], r['engine']['commit'])].append(r)
    out = {}
    for crit, fn in (('sufficient', lambda r: r['sufficient']),
                     ('ran_clean', lambda r: r['run_status'] == 'complete' and r['verify']['result'] == 'PASS')):
        rows = []
        for k in range(1, kmax + 1):
            vals = []
            for g in groups.values():
                xs = [fn(r) for r in g]
                if len(xs) < k or any(x is None for x in xs):
                    continue
                c = sum(1 for x in xs if x)
                vals.append(math.comb(c, k) / math.comb(len(xs), k))
            if vals:
                rows.append(dict(k=k, tasks=len(vals), pass_k=sum(vals) / len(vals)))
        out[crit] = rows
    out['tasks_with_repeats'] = sum(1 for g in groups.values() if len(g) > 1)
    return out


def regression_status(records, reg_set=None):
    """Per skills version that has regression records: PASS, REGRESSED (with the tasks) or INCOMPLETE."""
    tasks = set(reg_set or []) or {f'{r["burst"]}_{r["run_kind"]}' for r in records if r['purpose'] == 'regression'}
    if not tasks:
        return dict(tasks=[], versions=[])
    order_of_version = {}
    for r in sorted(records, key=lambda r: r['order']):
        order_of_version.setdefault(r['skills']['version'], r['order'])
    versions = sorted({r['skills']['version'] for r in records if r['purpose'] == 'regression'},
                      key=order_of_version.get)
    out = []
    for v in versions:
        regressed, missing, checked = [], [], 0
        for t in sorted(tasks):
            now = [r for r in records if f'{r["burst"]}_{r["run_kind"]}' == t and r['skills']['version'] == v]
            if not now:
                missing.append(t)
                continue
            cur = max(now, key=lambda r: (r['attempt'], r['order']))
            before = [r for r in records if f'{r["burst"]}_{r["run_kind"]}' == t
                      and order_of_version[r['skills']['version']] < order_of_version[v]]
            if not before:
                continue
            prev = max(before, key=lambda r: r['order'])
            checked += 1
            clean = lambda r: r['run_status'] == 'complete' and r['verify']['result'] == 'PASS'
            if prev['sufficient'] is True and cur['sufficient'] is not True or clean(prev) and not clean(cur):
                regressed.append(t)
        status = 'REGRESSED' if regressed else ('INCOMPLETE' if missing else 'PASS')
        out.append(dict(skills_version=v[:12], status=status, checked=checked, regressed=regressed, missing=missing))
    return dict(tasks=sorted(tasks), versions=out)


def held_out(records):
    rs = list(latest(records).values())
    rows = []
    for kind, label in KINDS + (('all', 'all held-out tasks'),):
        sel = [r for r in rs if kind == 'all' or r['run_kind'] == kind]
        t = sum(1 for r in sel if r['sufficient'] is True)
        f = sum(1 for r in sel if r['sufficient'] is False)
        lo, hi = wilson(t, t + f)
        rows.append(dict(kind=kind, label=label, n=len(sel), sufficient=t, insufficient=f,
                         undetermined=len(sel) - t - f, rate=t / (t + f) if t + f else None, lo68=lo, hi68=hi))
    versions = sorted({r['skills']['version'][:12] for r in rs})
    return dict(rows=rows, skills_versions=versions, frozen=len(versions) <= 1)


def cost(records, size):
    seq = burst_sequence(records)
    rows = []
    for i, b in enumerate(batches(seq, size), 1):
        cpu = [sum(r['cost']['engine_cpu_h'] for r in rs if r['cost']['engine_cpu_h'] is not None) for _, rs in b
               if any(r['cost']['engine_cpu_h'] is not None for r in rs)]
        wall = [sum(r['cost']['engine_wall_s'] for r in rs if r['cost']['engine_wall_s'] is not None) / 60
                for _, rs in b if any(r['cost']['engine_wall_s'] is not None for r in rs)]
        agent = [sum(r['cost']['agent_wall_s'] for r in rs if r['cost']['agent_wall_s'] is not None) / 60
                 for _, rs in b if any(r['cost']['agent_wall_s'] is not None for r in rs)]
        tok = [sum((r['cost']['tokens_in'] or 0) + (r['cost']['tokens_out'] or 0) for r in rs) for _, rs in b
               if any(r['cost']['tokens_in'] is not None for r in rs)]
        rows.append(dict(batch=i, bursts=len(b), cpu_h_per_burst_mean=statistics.mean(cpu) if cpu else None,
                         engine_wall_min_per_burst_median=statistics.median(wall) if wall else None,
                         agent_wall_min_per_burst_median=statistics.median(agent) if agent else None,
                         tokens_per_burst_median=statistics.median(tok) if tok else None,
                         cpu_h_total=sum(cpu) if cpu else None))
    return rows


def compute(records, size=10, journal_events=(), reg_set=None, kmax=5):
    curve = [r for r in records if r['purpose'] == 'campaign' and not r['held_out']]
    nf_rows, nf_extra = newfix_and_goodturing(curve, size)
    ap_rows, ap_extra = askpi_and_interventions(curve, size, journal_events)
    bursts = burst_outcomes(curve)
    t = sum(1 for b in bursts if b['sufficient'] is True)
    f = sum(1 for b in bursts if b['sufficient'] is False)
    return dict(
        n_records=len(records), n_campaign_records=len(curve), batch_size=size,
        purposes=dict(collections.Counter(r['purpose'] for r in records)),
        sufficiency=sufficiency_curve(curve, size),
        bursts=dict(n=len(bursts), sufficient=t, insufficient=f, undetermined=len(bursts) - t - f,
                    rate=t / (t + f) if t + f else None),
        newfix=nf_rows, newfix_extra=nf_extra, askpi=ap_rows, askpi_extra=ap_extra,
        pass_k=pass_k([r for r in records if r['purpose'] != 'demonstration'], kmax),
        regression=regression_status([r for r in records if r['purpose'] != 'demonstration'], reg_set),
        held_out=held_out([r for r in records if r['held_out']]),
        cost=cost(curve, size))


# ------------------------------------------------------------------------------------------------ outputs
def table(rows, cols):
    head = '| ' + ' | '.join(c[1] for c in cols) + ' |'
    sep = '|' + '|'.join('---' for _ in cols) + '|'
    body = ['| ' + ' | '.join(fmt(r.get(c[0]), c[2] if len(c) > 2 else 2) for c in cols) + ' |' for r in rows]
    return [head, sep] + (body or ['| ' + ' | '.join('-' for _ in cols) + ' |'])


def markdown(m, source):
    L = [f'# Campaign metrics ({source})', '',
         f'{m["n_records"]} records ({", ".join(f"{k} {v}" for k, v in sorted(m["purposes"].items()))}); the learning '
         f'curve uses the {m["n_campaign_records"]} campaign records; batches of {m["batch_size"]}. Rule '
         f'{CO.RULE_S1}.', '']
    for kind, label in KINDS:
        L += [f'## Sufficiency rate per batch: {label}', '']
        L += table(m['sufficiency'][kind], [('batch', 'batch', 0), ('order_from', 'order from', 0),
                                            ('order_to', 'to', 0), ('n', 'tasks', 0), ('sufficient', 'sufficient', 0),
                                            ('insufficient', 'not', 0), ('undetermined', 'undetermined', 0),
                                            ('rate', 'rate'), ('lo68', '68% low'), ('hi68', '68% high')]) + ['']
    b = m['bursts']
    L += [f'Per burst (latest campaign record of each kind; all sufficient: sufficient): {b["sufficient"]} of '
          f'{b["sufficient"] + b["insufficient"]} determined bursts sufficient (rate {fmt(b["rate"])}), '
          f'{b["undetermined"]} undetermined.', '', '## New-fix rate and Good-Turing saturation', '']
    L += table(m['newfix'], [('batch', 'batch', 0), ('bursts', 'bursts', 0), ('bursts_so_far', 'N', 0),
                             ('new_lessons', 'new lessons', 0), ('new_lessons_per10', 'per 10 bursts', 1),
                             ('skill_changes', 'skill changes', 0), ('skill_changes_per10', 'per 10 bursts', 1),
                             ('skills_versions_new', 'new skills versions', 0), ('lesson_ids_so_far', 'lesson ids', 0),
                             ('N1', 'N1', 0), ('N2', 'N2', 0), ('good_turing', 'P(new fix) = N1/N', 3)]) + ['']
    L += [f'Singletons (lessons triggered by one burst): {", ".join(m["newfix_extra"]["singletons"]) or "none"}.', '',
          '## Ask-PI and human interventions', '']
    L += table(m['askpi'], [('batch', 'batch', 0), ('bursts', 'bursts', 0), ('questions', 'questions', 0),
                            ('hits', 'hits', 0), ('partial', 'partial', 0), ('misses', 'misses', 0),
                            ('hit_rate', 'hit rate'), ('pi_questions', 'to the PI', 0),
                            ('pi_questions_per_burst', 'PI questions per burst'),
                            ('intervention_rate', 'bursts with intervention'),
                            ('interventions_per_burst', 'interventions per burst')]) + ['']
    x = m['askpi_extra']
    L += [f'Campaign-level questions (no burst): {x["campaign_level_events"]} ({x["campaign_level_hits"]} hits). '
          f'Journal events of a burst with no record yet: {len(x["orphan_events"])}.', '', '## pass^k', '']
    for crit, label in (('sufficient', 'success = sufficient (S1)'), ('ran_clean', 'success = complete and verified')):
        L += [f'{label}; tasks with repeats: {m["pass_k"]["tasks_with_repeats"]}', '']
        L += table(m['pass_k'][crit], [('k', 'k', 0), ('tasks', 'tasks with >= k attempts', 0),
                                       ('pass_k', 'pass^k', 3)]) + ['']
    rg = m['regression']
    L += ['## Regression evals', '', f'Regression set: {", ".join(rg["tasks"]) or "none yet"}.', '']
    L += table([dict(v, regressed=', '.join(v['regressed']) or 'none', missing=', '.join(v['missing']) or 'none')
                for v in rg['versions']], [('skills_version', 'skills version', 0), ('status', 'status', 0),
                                           ('checked', 'tasks compared', 0), ('regressed', 'regressed', 0),
                                           ('missing', 'missing', 0)]) + ['']
    h = m['held_out']
    L += ['## Held-out score (frozen skills)', '',
          f'Skills versions used: {", ".join(h["skills_versions"]) or "none"}'
          + ('' if h['frozen'] else ' - NOT FROZEN: more than one version; the held-out score is not valid') + '.', '']
    L += table(h['rows'], [('label', 'tasks', 0), ('n', 'n', 0), ('sufficient', 'sufficient', 0),
                           ('insufficient', 'not', 0), ('undetermined', 'undetermined', 0), ('rate', 'rate'),
                           ('lo68', '68% low'), ('hi68', '68% high')]) + ['', '## Cost per burst', '']
    L += table(m['cost'], [('batch', 'batch', 0), ('bursts', 'bursts', 0),
                           ('cpu_h_per_burst_mean', 'CPU-h per burst (mean)'),
                           ('engine_wall_min_per_burst_median', 'engine wall min (median)', 1),
                           ('agent_wall_min_per_burst_median', 'agent wall min (median)', 1),
                           ('tokens_per_burst_median', 'tokens (median)', 0), ('cpu_h_total', 'CPU-h total', 1)])
    return '\n'.join(L) + '\n'


def figures(m, out):
    from latent_plot import apply_style, save_to, PAL, C_LATENT, C_MODEL, C_GREY
    import matplotlib.pyplot as plt
    apply_style()
    files = []
    style = {'auto': dict(color=C_LATENT, marker='o', label='auto runs (BLIND)'),
             'catalog': dict(color=PAL['B2'], marker='s', label='catalog-window runs (REPRODUCTION)')}
    fig, ax = plt.subplots(figsize=(8, 5))
    for kind, _ in KINDS:
        rows = [r for r in m['sufficiency'][kind] if r['rate'] is not None]
        if rows:
            x = [r['batch'] + (0.08 if kind == 'auto' else -0.08) for r in rows]
            ax.errorbar(x, [r['rate'] for r in rows], yerr=[[r['rate'] - r['lo68'] for r in rows],
                                                             [r['hi68'] - r['rate'] for r in rows]],
                        ls='-', lw=1.8, ms=7, capsize=3, **style[kind])
    h = next(r for r in m['held_out']['rows'] if r['kind'] == 'all')
    nb = max([r['batch'] for k, _ in KINDS for r in m['sufficiency'][k]] + [0])
    ticks, labels = list(range(1, nb + 1)), [str(i) for i in range(1, nb + 1)]
    if h['rate'] is not None:
        ax.errorbar([nb + 1], [h['rate']], yerr=[[h['rate'] - h['lo68']], [h['hi68'] - h['rate']]], color=C_MODEL,
                    marker='D', ms=8, capsize=3, ls='none', label='held-out (frozen skills)')
        ticks, labels = ticks + [nb + 1], labels + ['held-out']
    ax.set_xticks(ticks, labels)
    ax.tick_params(axis='x', which='minor', bottom=False, top=False)
    ax.set_ylim(-0.03, 1.03)
    ax.set_xlabel(f'Batch in run order ({m["batch_size"]} tasks each)')
    ax.set_ylabel('Sufficiency rate')
    ax.legend(loc='upper left')
    files += save_to(fig, str(out / 'fig_sufficiency'), extensions=('png',))

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    rows = m['newfix']
    x = [r['batch'] for r in rows]
    w = 0.38
    a1.bar([v - w / 2 for v in x], [r['new_lessons_per10'] for r in rows], w, color=C_LATENT, label='new lessons')
    a1.bar([v + w / 2 for v in x], [r['skill_changes_per10'] for r in rows], w, color=PAL['B2'], label='skill changes')
    a1.set_ylabel('Per 10 bursts')
    a1.legend(loc='upper right')
    a2.plot(x, [r['good_turing'] for r in rows], color=C_LATENT, marker='o')
    a2.set_ylabel(r'$P_{\rm new} = N_1/N$')
    a2.set_ylim(bottom=0)
    a2.set_xlabel(f'Batch of {m["batch_size"]} bursts in run order')
    a2.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
    files += save_to(fig, str(out / 'fig_newfix'), extensions=('png',))

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    rows = m['askpi']
    x = [r['batch'] for r in rows]
    hr = [(r['batch'], r['hit_rate']) for r in rows if r['hit_rate'] is not None]
    if hr:
        a1.plot([v[0] for v in hr], [v[1] for v in hr], color=C_LATENT, marker='o')
    a1.set_ylim(-0.03, 1.03)
    a1.set_ylabel('Ask-PI hit rate')
    a2.plot(x, [r['pi_questions_per_burst'] for r in rows], color=C_LATENT, marker='o', label='PI questions')
    a2.plot(x, [r['interventions_per_burst'] for r in rows], color=C_GREY, marker='s', ls='--',
            label='all interventions')
    a2.set_ylabel('Per burst')
    a2.set_ylim(bottom=0)
    a2.legend(loc='upper right')
    a2.set_xlabel(f'Batch of {m["batch_size"]} bursts in run order')
    a2.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
    files += save_to(fig, str(out / 'fig_askpi'), extensions=('png',))

    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 7), sharex=True)
    rows = m['cost']
    c = [(r['batch'], r['cpu_h_per_burst_mean']) for r in rows if r['cpu_h_per_burst_mean'] is not None]
    if c:
        a1.plot([v[0] for v in c], [v[1] for v in c], color=C_LATENT, marker='o')
    a1.set_ylabel('CPU-h per burst')
    a1.set_ylim(bottom=0)
    g = [(r['batch'], r['agent_wall_min_per_burst_median']) for r in rows
         if r['agent_wall_min_per_burst_median'] is not None]
    if g:
        a2.plot([v[0] for v in g], [v[1] for v in g], color=C_LATENT, marker='o')
    a2.set_ylabel('Agent wall [min]')
    a2.set_ylim(bottom=0)
    a2.set_xlabel(f'Batch of {m["batch_size"]} bursts in run order')
    a2.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
    files += save_to(fig, str(out / 'fig_cost'), extensions=('png',))
    return files


# ------------------------------------------------------------------------------------------------ synthetic log
def synthetic_log(n_bursts=40, seed=1, held=6, repeats=3):
    """A valid synthetic log: sufficiency rising with run order, lessons drawn from a Zipf-like set, Ask-PI hits
    rising, a few repeats, one regression rerun and a held-out set. For checking the machinery only."""
    rng = random.Random(seed)
    v0, v1 = 'a' * 64, 'b' * 64
    recs, order = [], 0
    lesson_pool = [f'CAT-{i:03d}' for i in range(1, 30)]
    weights = [1 / (i + 1) for i in range(len(lesson_pool))]
    seen = set()
    n_events = iter(range(1, 1 << 16))

    def rec(burst, kind, purpose, wave, version, held_out=False, attempt=1, p_ok=0.5):
        nonlocal order
        order += 1
        lessons, scs = [], []
        if rng.random() > p_ok:
            lid = rng.choices(lesson_pool, weights)[0]
            new = lid not in seen and purpose == 'campaign'
            seen.add(lid)
            lessons.append(dict(id=lid, status='new' if new else 'recurrence', key=None, source='synthetic'))
            if new and rng.random() < 0.5:
                scs.append(dict(id=f'SC-{lid}', file='skills/latent-literature/SKILL.md', lesson=lid,
                                status='proposed', commit=None, change=None))
        tension = 1 if rng.random() > p_ok + 0.2 else 0
        events = []
        for _ in range(rng.choice((0, 0, 1, 2))):
            hit = rng.random() < p_ok
            events.append(dict(schema='latent-ask-pi-event.v1', id=f'AP-20261206T100000Z-{next(n_events):04x}',
                               utc='2026-12-06T10:00:00Z', campaign='synth', burst=burst, run_kind=kind,
                               step='literature', question='a synthetic question of the step', outcome='hit' if hit else 'miss',
                               rung='step_skill' if hit else 'none',
                               citations=[dict(file='skills/latent-literature/SKILL.md', section='Phase 4', line=None)]
                               if hit else [], action='applied' if hit else 'asked', asked_pi=not hit,
                               sent_by_rule=False, pi_answer=None, closed_by=None, units_searched=20))
        counts = dict(AGREE=rng.randint(1, 6), TENSION=tension, INCOMPARABLE=rng.randint(0, 3), PENDING=rng.randint(0, 1))
        block = dict(source='synthetic', comparison_sha256='c' * 64, valid=True,
                     scoring='REPRODUCTION' if kind == 'catalog' else 'BLIND', n_items=sum(counts.values()),
                     counts=counts, counts_after_reruns=counts, tension_items=['Q01 synthetic'] * tension)
        wall = rng.uniform(600, 7200)
        r = dict(schema='latent-campaign-outcome.v1', record_id=f'synth/{burst}_{kind}/{attempt}',
                 made_utc='2026-12-06T10:00:00Z', made_by='synthetic', campaign='synth', burst=burst, event=None,
                 run_kind=kind, purpose=purpose, held_out=held_out, wave=wave, order=order, attempt=attempt,
                 run=dict(folder=f'runs/synth/{burst}_{kind}', summary_sha256=None, summary_made_utc=None),
                 engine=dict(commit='082c1ae', code_sha256=None, source='synthetic'),
                 skills=dict(version=version, n_files=5, head=None, dirty=False, frozen_for_wave=True,
                             lessons_catalogue_sha256=None),
                 run_status='complete' if rng.random() < 0.96 else 'partial',
                 verify=dict(result='PASS', exit_code=0, line='verify: synthetic'),
                 issues=dict(n=0, n_needs_PI_action=0, kinds=[]),
                 reproduction=block if kind == 'catalog' else None, literature=block if kind == 'auto' else None,
                 sufficient=None, sufficiency=dict(rule='S1', reasons=['x']), lessons=lessons, skill_changes=scs,
                 ask_pi=events, interventions=[dict(kind='ask_pi', ref=e['id'], note='synthetic')
                                               for e in events if e['asked_pi']],
                 diagnostic_reruns=dict(n=tension, folders=[], kinds=['windows'] * tension),
                 cost=dict(engine_wall_s=wall, engine_cpus=3, engine_cpu_h=wall * 3 / 3600, engine_source='synthetic',
                           agent_wall_s=rng.uniform(900, 3000), agent_source='synthetic', tokens_in=None,
                           tokens_out=None, tokens_source=None), notes=[])
        r['sufficient'], reasons = CO.sufficiency(r)
        r['sufficiency']['reasons'] = reasons
        return r

    for i in range(n_bursts):
        b = f'bn{100000000 + i:09d}'
        p_ok = 0.25 + 0.7 * i / max(n_bursts - 1, 1)
        version = v0 if i < n_bursts // 2 else v1
        for kind in ('catalog', 'auto'):
            recs.append(rec(b, kind, 'campaign', 1 + i // 20, version, p_ok=p_ok))
    for i in range(repeats):                              # repeats of the first bursts, same version as their run
        for a in (2, 3):
            recs.append(rec(f'bn{100000000 + i:09d}', 'auto', 'repeat', 1, v0, attempt=a, p_ok=0.9))
    for i in range(repeats):                              # regression rerun under the new version
        recs.append(rec(f'bn{100000000 + i:09d}', 'auto', 'regression', 2, v1, attempt=4, p_ok=0.9))
    for i in range(held):
        recs.append(rec(f'bn{230000000 + i:09d}', 'auto', 'held_out', 9, v1, held_out=True, p_ok=0.8))
    return recs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    ap.add_argument('--log', help='runs/<campaign>/campaign_log.jsonl')
    ap.add_argument('--synthetic', type=int, metavar='N', help='use a synthetic log of N bursts instead of --log')
    ap.add_argument('--out', required=True)
    ap.add_argument('--batch', type=int, default=10)
    ap.add_argument('--kmax', type=int, default=5)
    ap.add_argument('--ask-pi-log', help='default: ask_pi_log.jsonl beside the log')
    ap.add_argument('--regression-set', help='default: regression_set.json beside the log, when present')
    ap.add_argument('--no-figures', action='store_true')
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    if a.synthetic:
        records, journal, reg, source = synthetic_log(a.synthetic), [], None, f'synthetic log, {a.synthetic} bursts'
        problems = {r['record_id']: p for r in records if (p := CO.schema_problems(r))}
    else:
        if not a.log:
            ap.error('give --log or --synthetic')
        log = Path(a.log)
        records = CO.read_log(log)
        try:
            problems = check_records(records)
        except CO.Refused as exc:
            print(f'campaign_metrics: REFUSED: {exc}', file=sys.stderr)
            return 2
        jf = Path(a.ask_pi_log) if a.ask_pi_log else log.parent / 'ask_pi_log.jsonl'
        journal = CO.read_log(jf) if jf.exists() else []
        rf = Path(a.regression_set) if a.regression_set else log.parent / 'regression_set.json'
        reg = json.loads(rf.read_text()) if rf.exists() else None
        source = CO.rel(log)
    good = [r for r in records if r['record_id'] not in problems]
    m = compute(good, a.batch, journal, reg, a.kmax)
    m['records_with_problems'] = problems
    md = markdown(m, source)
    if problems:
        md += '\n## Records left out (schema or S1 problems)\n\n' + '\n'.join(
            f'- {k}: {"; ".join(v)}' for k, v in problems.items()) + '\n'
    (out / 'metrics.md').write_text(md)
    (out / 'metrics.json').write_text(json.dumps(m, indent=1, sort_keys=True, default=str))
    files = [] if a.no_figures else figures(m, out)
    print(f'metrics: {len(good)} records ({len(problems)} left out) -> {out / "metrics.md"}, metrics.json'
          + (f', {len(files)} figures' if files else ''))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

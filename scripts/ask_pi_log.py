#!/usr/bin/env python3
"""Ask-PI for the LATENT campaign: search the record before any question reaches the PI, and log every intended
question (protocol: .claude/agents/ask-pi.md, after the PI's Ask-PI agent of the Two_Breaks harness).

    python3 scripts/ask_pi_log.py search --step literature "which catalog column holds the late decay index"
    python3 scripts/ask_pi_log.py log --burst bn130427324 --kind auto --step literature \
        --question "..." --outcome hit --rung step_skill \
        --cite "skills/latent-literature/SKILL.md#Phase 4 — compare (P1–P6)" --action "applied: ..."
    python3 scripts/ask_pi_log.py resolve --id AP-20261206T101500Z-1a2b --pi-answer "..." --closed-by CAT-007
    python3 scripts/ask_pi_log.py list [--burst bn130427324]

`search` runs the PI's term-weighted recall (scripts/vendor/two_breaks/recall_skills.py, a byte copy; only its
SOURCES and ROOT are set here) over three rungs, in the order of the Ask-PI agent: (1) the current step's skill file,
(2) the lessons catalogue and the PI's rulings (notes/CAT231_LESSONS.md, notes/PAPER_DECISIONS_*.md, the project
memory files when present), (3) the whole corpus (every skill, AGENTS.md, docs/, the agent briefs, the campaign
plan). Each hit carries file:line and the section heading it sits under; read it at its source before citing it.

`log` appends one event (schemas/campaign_outcome.schema.json, definitions/ask_pi_event) to
runs/<campaign>/ask_pi_log.jsonl; a hit must cite a file that exists and a section heading found in it. `resolve`
appends the PI's answer to an asked event (append-only: an event line is never edited). scripts/campaign_outcome.py
folds the burst's events into its outcome record. LATENT runs have no human gates: these are the agent's own
questions in the campaign steps (requests, literature, report, issues), never approvals of runs.
"""
import argparse
import datetime as dt
import json
import re
import secrets
import sys
import warnings
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / 'scripts'))
from vendor.two_breaks import recall_skills as RS  # noqa: E402

SCHEMA = REPO / 'schemas' / 'campaign_outcome.schema.json'
MEMORY = Path.home() / '.claude' / 'projects' / re.sub(r'[^A-Za-z0-9]', '-', str(REPO)) / 'memory'
STEP_SKILLS = {           # rung 1: the skill file(s) of the step that wants to ask
    'request': ['skills/fermi-lat-agent/SKILL.md', 'docs/PLUGIN_CONTRACT.md'],
    'run': ['skills/fermi-lat-agent/SKILL.md'],
    'issues': ['skills/fermi-lat-agent/SKILL.md', 'AGENTS.md'],
    'literature': ['skills/latent-literature/SKILL.md'],
    'report': ['skills/latent-report/SKILL.md', 'skills/latent-report/BRIEF_STAMP.md'],
    'campaign': ['notes/PLAN_cat231_cluster.md'],
}
STEPS = tuple(STEP_SKILLS)
OUTCOMES = ('hit', 'partial', 'miss')
RUNGS = ('step_skill', 'lessons_rulings', 'whole_corpus', 'derived', 'none')


def utc_now():
    return dt.datetime.now(dt.timezone.utc)


def rungs(step):
    """[(rung name, SOURCES)] in the vendored tool's (directory, glob, unit) form."""
    one = [(str(REPO / Path(f).parent), Path(f).name, 'para') for f in STEP_SKILLS[step] if (REPO / f).exists()]
    two = [(str(REPO / 'notes'), 'CAT231_LESSONS.md', 'para'), (str(REPO / 'notes'), 'PAPER_DECISIONS_*.md', 'para')]
    if MEMORY.is_dir():
        two.append((str(MEMORY), '[a-z]*.md', 'file'))
    three = [(str(REPO / 'skills'), '*/*.md', 'para'), (str(REPO), 'AGENTS.md', 'para'),
             (str(REPO / 'docs'), '*.md', 'para'), (str(REPO / '.claude' / 'agents'), '*.md', 'para'),
             (str(REPO / 'notes'), 'PLAN_cat231_cluster.md', 'para'), (str(REPO / 'extensions'), 'README.md', 'para')]
    return [('step_skill', one), ('lessons_rulings', two), ('whole_corpus', three)]


def section_of(path, line):
    """The markdown heading a line sits under (the nearest preceding '#' line), or '(top of file)'."""
    try:
        lines = Path(path).read_text(errors='ignore').splitlines()
    except OSError:
        return None
    head, code = '(top of file)', False
    for x in lines[:max(line, 1)]:
        if x.lstrip().startswith('```'):
            code = not code
        elif not code and re.match(r'^#{1,6} ', x):
            head = x.lstrip('#').strip()
    return head


def search(query, step, top=5):
    """{rung: {units_searched, hits: [{score, file, line, section, matched, snippet}]}} for the three rungs."""
    RS.ROOT = str(REPO)
    out = {}
    for name, sources in rungs(step):
        RS.SOURCES = sources
        with warnings.catch_warnings():               # the byte copy reads files without closing them
            warnings.simplefilter('ignore', ResourceWarning)
            n, hits = RS.search(query, top=top, all_paras=True)
        for h in hits:
            h['section'] = section_of(h['file'] if Path(h['file']).is_absolute() else REPO / h['file'], h['line'])
        out[name] = dict(units_searched=n if sources else 0, hits=hits)
    return out


def event_schema():
    s = json.loads(SCHEMA.read_text())
    return {'$ref': '#/definitions/ask_pi_event', 'definitions': s['definitions']}


def event_problems(ev):
    probs = []
    try:
        import jsonschema
        probs += [f'{"/".join(map(str, e.path)) or "<event>"}: {e.message}'
                  for e in jsonschema.Draft7Validator(event_schema()).iter_errors(ev)]
    except ImportError:
        pass
    for c in ev.get('citations') or []:
        p = Path(c['file']) if Path(c['file']).is_absolute() else REPO / c['file']
        if not p.is_file():
            probs.append(f'citation {c["file"]}: no such file')
            continue
        text = p.read_text(errors='ignore')
        if c['section'] not in text:
            probs.append(f'citation {c["file"]}: section {c["section"]!r} is not in the file')
        if c.get('line') and c['line'] > text.count('\n') + 1:
            probs.append(f'citation {c["file"]}: line {c["line"]} is past the end of the file')
    return probs


def parse_cite(spec):
    """FILE#SECTION[:LINE] -> {file, section, line}."""
    if '#' not in spec:
        raise SystemExit(f'--cite {spec!r}: write FILE#SECTION[:LINE]')
    f, sec = spec.split('#', 1)
    m = re.match(r'^(.*):(\d+)$', sec)
    return dict(file=f, section=m.group(1) if m else sec, line=int(m.group(2)) if m else None)


def make_event(*, campaign, burst, kind, step, question, outcome, rung, citations, action, sent_by_rule=False,
               units_searched=None, now=None):
    now = now or utc_now()
    return dict(schema='latent-ask-pi-event.v1', id=f'AP-{now:%Y%m%dT%H%M%SZ}-{secrets.token_hex(2)}',
                utc=f'{now:%Y-%m-%dT%H:%M:%SZ}', campaign=campaign, burst=burst, run_kind=kind, step=step,
                question=question, outcome=outcome, rung=rung, citations=citations, action=action,
                asked_pi=outcome in ('partial', 'miss') or bool(sent_by_rule), sent_by_rule=bool(sent_by_rule),
                pi_answer=None, closed_by=None, units_searched=units_searched)


def read_journal(path):
    f = Path(path)
    return [json.loads(x) for x in f.read_text().splitlines() if x.strip()] if f.exists() else []


def append(path, obj):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    with Path(path).open('a') as fh:
        fh.write(json.dumps(obj, sort_keys=True) + '\n')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    s = sub.add_parser('search')
    s.add_argument('query')
    s.add_argument('--step', required=True, choices=STEPS)
    s.add_argument('--top', type=int, default=5)
    s.add_argument('--json', action='store_true')
    lg = sub.add_parser('log')
    lg.add_argument('--campaign', default='cat231')
    lg.add_argument('--journal', help='default runs/<campaign>/ask_pi_log.jsonl')
    lg.add_argument('--burst')
    lg.add_argument('--kind', choices=['auto', 'catalog'])
    lg.add_argument('--step', required=True, choices=STEPS)
    lg.add_argument('--question', required=True)
    lg.add_argument('--outcome', required=True, choices=OUTCOMES)
    lg.add_argument('--rung', required=True, choices=RUNGS)
    lg.add_argument('--cite', action='append', default=[], help='FILE#SECTION[:LINE] (repeatable)')
    lg.add_argument('--action', required=True, help='what the step does with the answer, or the proposal asked')
    lg.add_argument('--sent-by-rule', action='store_true',
                    help='an issue-report item AGENTS.md requires to be sent even when the record answers it')
    lg.add_argument('--units-searched', type=int)
    rs = sub.add_parser('resolve')
    rs.add_argument('--campaign', default='cat231')
    rs.add_argument('--journal')
    rs.add_argument('--id', required=True)
    rs.add_argument('--pi-answer', required=True, help="the PI's answer, verbatim")
    rs.add_argument('--closed-by', help='the lesson or skill change that wrote the ruling into the record')
    ls = sub.add_parser('list')
    ls.add_argument('--campaign', default='cat231')
    ls.add_argument('--journal')
    ls.add_argument('--burst')
    a = ap.parse_args(argv)
    if a.cmd == 'search':
        res = search(a.query, a.step, a.top)
        if a.json:
            print(json.dumps(dict(query=a.query, step=a.step, rungs=res), indent=1, ensure_ascii=False))
            return 0
        for name, r in res.items():
            print(f'== rung {name}: {r["units_searched"]} units searched for {a.query!r}')
            if not r['hits']:
                print('   no hit')
            for i, h in enumerate(r['hits'], 1):
                print(f'{i:2d}. [{h["score"]:.2f}] {h["file"]}:{h["line"]}  # {h["section"]}\n    {h["snippet"]}')
        print('Read each hit at its source: a snippet is a pointer, not the ruling (.claude/agents/ask-pi.md).')
        return 0
    journal = Path(a.journal) if a.journal else REPO / 'runs' / a.campaign / 'ask_pi_log.jsonl'
    if a.cmd == 'list':
        for x in read_journal(journal):
            if not a.burst or x.get('burst') == a.burst:
                print(json.dumps(x, ensure_ascii=False))
        return 0
    if a.cmd == 'resolve':
        ev = {x['id']: x for x in read_journal(journal) if x.get('schema') == 'latent-ask-pi-event.v1'}
        if a.id not in ev:
            print(f'ask_pi_log: REFUSED: no event {a.id} in {journal}', file=sys.stderr)
            return 2
        if not ev[a.id]['asked_pi']:
            print(f'ask_pi_log: REFUSED: {a.id} was answered by the record, not asked', file=sys.stderr)
            return 2
        append(journal, dict(schema='latent-ask-pi-resolution.v1', id=a.id, utc=f'{utc_now():%Y-%m-%dT%H:%M:%SZ}',
                             pi_answer=a.pi_answer, closed_by=a.closed_by))
        print(f'resolve: {a.id} -> {journal}')
        return 0
    ev = make_event(campaign=a.campaign, burst=a.burst, kind=a.kind, step=a.step, question=a.question,
                    outcome=a.outcome, rung=a.rung, citations=[parse_cite(c) for c in a.cite], action=a.action,
                    sent_by_rule=a.sent_by_rule, units_searched=a.units_searched)
    probs = event_problems(ev)
    if probs:
        print('ask_pi_log: REFUSED:\n  ' + '\n  '.join(probs), file=sys.stderr)
        return 2
    append(journal, ev)
    print(f'log: {ev["id"]} {ev["outcome"]} ({"asked the PI" if ev["asked_pi"] else "answered by the record"}) '
          f'-> {journal}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

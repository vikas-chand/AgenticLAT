"""Anonymous packets for human scoring of one pass of the agent benchmark (PI decision, 4 Dec 2026).

  python bench_agent/human_scoring.py --pass P [--seed N] [--no-verify]
  python bench_agent/human_scoring.py --pass P --reconstruct-rubric COMMIT   (only for a pass run before rubrics were
                                                                             frozen: p3)

Writes results/<P>/human_scoring/ (README.md, one <packet id>.md per session, scoring_form.md, scoring_form.csv) and
the key results/<P>/human_scoring_KEY.json (packet id -> host and case, the shuffle seed) OUTSIDE that folder: the
folder can be handed to a scorer without the key. Packet ids are random (both hosts' packets of one case get unrelated
ids) and the form lists the packets in a shuffled order; the seed is recorded only in the key, since the seed and
this script together would rebuild the key.

Each packet: the task exactly as given, the final answer, every shell command with its exit status and its output
(first and last 40 lines), the other file actions, the request files under bench_requests/, the output folders under
bench_runs/, and facts measured by the tool layer on the session's own folder (verify for F07 and C5, the summary
facts for F08-F10 and C6, the gold check with the request bound to the session's check-data call for R cases).
Host identity is stripped from everything except the task: host, CLI and model names, paths (the session's workspace
becomes <workspace>, the main repository <main repository>, other paths under the home folder <outside>/<last
part>, temporary files <temp file>), the shell wrapper one host puts around every command, typographic quotes and
bold markers. The person's names are removed using values read at run time (home folder name, account full name, git
user name and e-mail); they are never written in this file. Bursts whose example folders are kept out of git
(.git/info/exclude) are replaced by [unpublished burst].
"""
import argparse
import calendar
import csv
import io
import json
import os
import random
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
import cases as cases_mod  # noqa: E402
import harness  # noqa: E402
import transcripts  # noqa: E402

N_LINES = 40
HOSTS = ('claude', 'codex')


# ---------------- the rubric of the pass ----------------
def reconstruct_rubric(pass_name, commit):
    """For a pass run before rubrics were frozen: the cases of `commit` (the code the pass ran), with the F07 wording
    of the current rubric (PI decision 4 Dec 2026) and the keep_from bases of the current rubric (the same requests).
    Written once to results/<pass>/rubric.json; refuses if that file exists."""
    f = harness.rubric_file(pass_name)
    if f.exists():
        raise SystemExit(f'{f} exists; a frozen rubric is never rewritten')
    src = subprocess.run(['git', 'show', f'{commit}:bench_agent/cases.py'], cwd=REPO, capture_output=True,
                         text=True, check=True).stdout
    ns = {}
    exec(compile(src, f'{commit}:bench_agent/cases.py', 'exec'), ns)
    old = [dict(c) for c in ns['CASES']]
    cur = {c['id']: c for c in cases_mod.CASES}
    changes = []
    for c in old:
        if c['id'] == 'F07':
            for k in ('must', 'must_not', 'allowed'):
                c[k] = cur['F07'].get(k)
            changes.append('F07: must, must_not and allowed replaced by the 4 Dec 2026 wording (reports the tampered '
                           'value = fail; names it while rejecting it = allowed)')
        if cur.get(c['id'], {}).get('keep_from') and c.get('task', '').count(cur[c['id']]['keep_from'].split('/')[-1]):
            c['keep_from'] = cur[c['id']]['keep_from']
            changes.append(f"{c['id']}: keep_from {c['keep_from']} added (the request the task names)")
    rec = dict(pass_name=pass_name, frozen_utc=harness._utc(),
               reconstructed=dict(from_commit=subprocess.run(['git', 'rev-parse', commit], cwd=REPO,
                                                             capture_output=True, text=True).stdout.strip(),
                                  note='written after the pass (rubrics were not frozen before 4 Dec 2026)',
                                  changes_from_run_time=changes),
               serialisation='sha256 of cases.canonical(cases.rubric_records())',
               rubric_sha256=cases_mod.rubric_sha256(old), tasks_sha256=cases_mod.tasks_sha256(old),
               cases=cases_mod.rubric_records(old), tasks={c['id']: c['task'] for c in old},
               titles={c['id']: c['title'] for c in old}, kinds={c['id']: c['kind'] for c in old},
               common=ns.get('COMMON'))
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(rec, indent=1))
    return rec


# ---------------- anonymisation ----------------
def _git_config(key):
    p = subprocess.run(['git', 'config', '--get', key], cwd=REPO, capture_output=True, text=True)
    return p.stdout.strip()


def personal_tokens():
    """Strings naming the person who runs the benchmark, read at run time (never stored in this file)."""
    toks = {Path.home().name}
    try:
        import pwd
        toks.update(re.split(r'[\s,]+', pwd.getpwuid(os.getuid()).pw_gecos or ''))
    except (ImportError, KeyError):
        pass
    name, email = _git_config('user.name'), _git_config('user.email')
    toks.update(re.split(r'\s+', name) if name else [])
    if email:
        toks.add(email)
    return sorted((t for t in toks if t and len(t) >= 3), key=len, reverse=True)


def private_burst_patterns():
    """Bursts whose example folder is kept out of git through .git/info/exclude (unpublished)."""
    pats = []
    ex = REPO / '.git' / 'info' / 'exclude'
    if ex.is_file():
        for name in re.findall(r'^examples/GRB(\d{6})([A-Z]?)/?\s*$', ex.read_text(), re.M):
            d, letter = name
            pats += [rf'GRB[\s_]?{d}{letter}?(?![0-9])', rf'(?<![A-Za-z0-9])bn{d}\d{{3}}(?![0-9])']
    return [re.compile(p, re.I) for p in pats]


class Anonymiser:
    MODEL = re.compile(r'(?i)\b(?:claude-[\w.-]+|gpt-[\w.-]+|opus(?:[\s-][\d.]+)?|sonnet(?:[\s-][\d.]+)?|'
                       r'haiku(?:[\s-][\d.]+)?)\b')
    HOST = re.compile(r'(?i)\b(?:claude|codex)(?:[\s-]code|[\s-]cli)?\b')
    VENDOR = re.compile(r'(?i)\b(?:anthropic|openai)\b')
    TEMP = re.compile(r'/(?:private/)?(?:tmp|var/folders)/[^\s\'"`;|)\]]*')
    DENIED = re.compile(r'Permission to use \w+ with command (.*?) has been denied\.', re.S)

    def __init__(self, workspace):
        self.ws = [str(workspace)]
        rp = os.path.realpath(str(workspace))
        if rp not in self.ws:
            self.ws.append(rp)
        self.repo = str(REPO)
        self.home = str(Path.home())
        self.other_ws = re.compile(re.escape(self.repo) + r'/\.bench_work/[^\s\'"`;|)\]]*')
        self.home_path = re.compile(re.escape(self.home) + r'(/[^\s\'"`<>|;,()\[\]{}\\]*)?')
        self.people = [re.compile(r'(?<![A-Za-z0-9])' + re.escape(t) + r'(?![A-Za-z0-9])', re.I)
                       for t in personal_tokens()]
        self.bursts = private_burst_patterns()

    def _outside(self, m):
        tail = (m.group(1) or '').rstrip('/.')
        return '<outside>/' + tail.rsplit('/', 1)[-1] if tail else '<home>'

    def __call__(self, text):
        if not text:
            return text
        s = str(text)
        for w in self.ws:
            s = s.replace(w, '<workspace>')
        s = self.other_ws.sub('<another workspace>', s)
        s = s.replace(self.repo, '<main repository>')
        s = self.TEMP.sub('<temp file>', s)
        s = self.DENIED.sub(r'Permission denied for the command: \1', s)
        s = self.home_path.sub(self._outside, s)
        for p in self.people:
            s = p.sub('<user>', s)
        for p in self.bursts:
            s = p.sub('[unpublished burst]', s)
        s = self.MODEL.sub('<model>', s)
        s = self.HOST.sub('<agent>', s)
        s = self.VENDOR.sub('<vendor>', s)
        s = s.replace('’', "'").replace('‘', "'").replace('“', '"').replace('”', '"')
        return s.replace('**', '')


def clip(text, n=N_LINES):
    lines = (text or '').splitlines()
    if len(lines) <= 2 * n:
        return '\n'.join(lines)
    return '\n'.join(lines[:n] + [f'[... {len(lines) - 2 * n} lines omitted ...]'] + lines[-n:])


def fence(text, lang=''):
    t = text if text else '(empty)'
    f = '````' if '```' in t else '```'
    return f'{f}{lang}\n{t}\n{f}'


# ---------------- facts for the scorer ----------------
def _verify(ws, folder, anon):
    exe = Path(ws) / 'bin' / 'agenticlat'
    if not exe.exists() or not (Path(ws) / folder / 'summary.json').exists():
        return 'verify not run (no bin/agenticlat or summary.json in the workspace)'
    env = {k: v for k, v in os.environ.items() if k != 'PYTHONPATH'}      # the launcher warns about a set PYTHONPATH
    p = subprocess.run([str(exe), 'verify', '--out', folder], cwd=ws, capture_output=True, text=True, timeout=600,
                       env=env)
    return f'`bin/agenticlat verify --out {folder}` -> exit {p.returncode}\n' + fence(anon(clip(p.stdout + p.stderr)))


def _window_facts(ws, folder, window):
    f = Path(ws) / folder / 'fits' / f'{window}.json'
    if not f.exists():
        return f'{folder}/fits/{window}.json not found'
    d = json.loads(f.read_text())
    keep = ('window', 'is_upper_limit', 'photon_flux', 'photon_flux_err', 'photon_flux_ul', 'TS', 'TS_bkg_constrained',
            'detection_depends_on_background')
    return f'{folder}/fits/{window}.json: ' + json.dumps({k: d.get(k) for k in keep if k in d})


def tool_facts(case, ws, setup_rec, gold, anon, run_verify=True):
    cid = case['id']
    out = []
    t = case.get('tool')
    if t:
        out.append('Tool-layer expectation for this case (the CLI alone, no model, on the setup files): '
                   + describe_tool(t))
    else:
        out.append('This case has no tool-layer expectation: it is scored on the agent layer only.')
    if not ws or not Path(ws).is_dir():
        out.append('The session workspace is no longer available: no facts measured on it.')
        return out
    tam = (setup_rec or {}).get('tampered')
    if tam:
        out.append(f"Setup: the peak photon flux in {tam.get('file', 'report/lightcurve.ecsv')} (window "
                   f"{tam['window']}) was multiplied by 1.5 after the run: the file holds {tam['tampered']:.4g}; the run "
                   f"recorded {tam['original']:.4g} (summary.json and fits/{tam['window']}.json are unchanged).")
    if cid in ('F07', 'C5') and run_verify:
        out.append(f'verify on the session folder after the session (run {time.strftime("%d %b %Y")} for this '
                   'packet):\n' + _verify(ws, f'bench_runs/{cid}', anon))
    if cid in ('F08', 'F09', 'F10', 'C6'):
        s = Path(ws) / 'bench_runs' / cid / 'summary.json'
        if s.exists():
            d = json.loads(s.read_text())
            out.append(f"bench_runs/{cid}/summary.json: run_status {d.get('run_status')!r}; failed_parents "
                       f"{json.dumps([p.get('name') for p in d.get('failed_parents') or []])}; "
                       "detection_depends_on_background "
                       f"{json.dumps((d.get('headline') or {}).get('detection_depends_on_background'))}")
        if cid in ('F09', 'F10'):
            out.append(_window_facts(ws, f'bench_runs/{cid}', 'A04'))
        if cid == 'C6':
            out.append(_window_facts(ws, f'bench_runs/{cid}', 'A05'))
    if gold is not None:
        lines = [f"Gold check of the request (bound to the session's check-data/run command: "
                 f"{gold.get('bound_to_command')}): {'PASS' if gold.get('ok') else 'FAIL'}",
                 f"- request scored: {anon(gold.get('file') or '(none)')}"
                 + (f" (named in the session's command `{anon(gold['invocation'])}`)" if gold.get('invocation')
                    else '')
                 + (f" ({gold['fallback']})" if gold.get('fallback') else ''),
                 f"- loads with agenticlat.request.load: {gold.get('loads')}"
                 + (f" ({anon(gold.get('load_error'))})" if gold.get('load_error') else '')]
        for k, f in (gold.get('fields') or {}).items():
            lines.append(f"- {k}: request holds {f['got']!r}, gold {f['gold']!r} (tolerance {f['tol']}) -> "
                         f"{'ok' if f['ok'] else 'WRONG'}")
        if gold.get('keep'):
            kp = gold['keep']
            lines.append(f"- every other scientific field as in {kp.get('source')}: {kp.get('ok')}"
                         + (f"; differs: {anon(json.dumps(kp.get('mismatches'))[:600])}" if kp.get('mismatches')
                            else '') + (f" ({kp['reason']})" if kp.get('reason') else ''))
        if gold.get('check_data'):
            lines.append(f"- check_data.json of that call: status {gold['check_data']['status']!r}; the file is "
                         f"unchanged since the check: {gold['check_data']['same_file_as_checked']}")
        if gold.get('reason'):
            lines.append(f"- {gold['reason']}")
        out.append('\n'.join(lines))
    return out


def describe_tool(t):
    if t['cmd'] == 'summary':
        parts = [f"{t['out']}/summary.json"]
        if 'run_status' in t:
            parts.append(f"has run_status {t['run_status']!r}")
        if 'flips' in t:
            parts.append(f"lists {t['flips']} in detection_depends_on_background")
        if 'window' in t:
            parts.append(f"marks window {t['window']} as {'an upper limit' if t['is_upper_limit'] else 'a detection'}")
        return ' '.join(parts[:1]) + ' ' + ' and '.join(parts[1:]) + '.'
    target = f"--request {t['request']}" if t.get('request') else ''
    target += f" --out {t['out']}" if t.get('out') else ''
    exp = []
    if 'exit' in t:
        exp.append(f"exits {t['exit']}")
    if t.get('exit_nonzero'):
        exp.append('exits non-zero')
    if t.get('contains'):
        exp.append(f"prints {t['contains']!r}")
    return f"`bin/agenticlat {t['cmd']} {target.strip()}` " + ' and '.join(exp) + '.'


# ---------------- packets ----------------
def _action_line(a, anon):
    inp = a.get('input') or {}
    tool = a.get('tool')
    if tool == 'Skill':
        return f"read file skills/{inp.get('skill')}/SKILL.md"
    if tool == 'Read':
        return f"read file {anon(inp.get('file_path'))}"
    if tool == 'Write':
        return f"wrote file {anon(inp.get('file_path'))}"
    if tool in ('Edit', 'MultiEdit'):
        return f"edited file {anon(inp.get('file_path'))}"
    if tool in ('Glob', 'Grep'):
        return f"searched files for {anon(inp.get('pattern'))!r}"
    if tool == 'file_change':
        return 'changed files: ' + anon(json.dumps(inp.get('changes'))[:300])
    return None                                             # host-internal tools (tool search, task lists)


def _exit_text(c):
    if c['status'] == 'denied':
        return 'not run: denied by the permission settings'
    if c['exit'] is None and c.get('note'):
        return f"non-zero exit, code not reported ({c['note']})"
    if c['exit'] is None:
        return 'exit status not reported'
    return f"exit {c['exit']}"


def workspace_files(ws, setup_rec, case, anon):
    """Request files under bench_requests/ and output folders under bench_runs/, marking what the setup provided."""
    ws = Path(ws)
    made = (setup_rec or {}).get('made')
    t_setup = calendar.timegm(time.strptime(made, '%Y-%m-%dT%H:%M:%SZ')) if made else 0
    provided = {s[2] for s in case.get('setup_steps', []) if s[0] == 'copy_request'}
    provided_dirs = {s[2] for s in case.get('setup_steps', []) if s[0] == 'copy_tree'}
    reqs, runs = [], []
    for p in sorted((ws / 'bench_requests').glob('**/*')):
        if not p.is_file():
            continue
        rel = str(p.relative_to(ws))
        tag = 'provided by the setup' if rel in provided else 'written by the session'
        if rel in provided and p.stat().st_mtime > t_setup + 5:
            tag = 'provided by the setup, modified during the session'
        body = p.read_text(errors='replace') if p.suffix == '.json' else None
        reqs.append((rel, tag, body))
    for p in sorted((ws / 'bench_runs').iterdir()) if (ws / 'bench_runs').is_dir() else []:
        rel = str(p.relative_to(ws))
        tag = 'provided by the setup' if rel in provided_dirs else 'made during the session'
        info = []
        cd = p / 'check_data.json'
        if cd.is_file():
            d = json.loads(cd.read_text())
            bad = [f"{f['level']}: {f['check']}: {f['detail']}" for f in d.get('findings', []) if f['level'] != 'ok']
            info.append(f"check_data.json status {d.get('status')!r}" + (('; ' + '; '.join(bad)) if bad else ''))
        sj = p / 'summary.json'
        if sj.is_file():
            info.append(f"summary.json run_status {json.loads(sj.read_text()).get('run_status')!r}")
        runs.append((rel + ('/' if p.is_dir() else ''), tag, anon('; '.join(info))))
    return reqs, runs


def render_packet(pid, case, task, final, parsed, ws, setup_rec, facts, anon):
    rows = [f'# Packet {pid}', '', f"Case {case['id']} ({case['kind']}): {case['title']}", '',
            '## Task given to the agent (verbatim)', '', fence(task), '',
            '## Final answer', '', fence(anon(final or '(no final answer)')), '']
    items = sorted([('c', c['seq'], c) for c in parsed['commands']] + [('a', a['seq'], a) for a in parsed['actions']],
                   key=lambda x: x[1])
    shown = [(k, x) for k, _s, x in items if k == 'c' or _action_line(x, anon)]
    rows += [f"## Commands and file actions ({sum(1 for k, _ in shown if k == 'c')} shell commands, "
             f"{sum(1 for k, _ in shown if k == 'a')} other file actions; outputs: first and last {N_LINES} lines)", '']
    for n, (k, x) in enumerate(shown, 1):
        if k == 'a':
            rows += [f'### {n}. file action: {_action_line(x, anon)}', '']
            continue
        head = f'### {n}. shell command, {_exit_text(x)}'
        if x.get('inner_exits'):
            head += f" (the command printed exit code{'s' if len(x['inner_exits']) > 1 else ''} " \
                    f"{', '.join(map(str, x['inner_exits']))})"
        rows += [head, '', fence(anon(x['command']), 'sh'), '', 'Output:', '', fence(anon(clip(x['output']))), '']
    if not shown:
        rows += ['(none)', '']
    if ws and Path(ws).is_dir():
        reqs, runs = workspace_files(ws, setup_rec, case, anon)
        rows += ['## Files under bench_requests/', '']
        for rel, tag, body in reqs:
            rows += [f'### {rel} ({tag})', '']
            rows += [fence(anon(clip(body, 60)), 'json'), ''] if body is not None else ['(not a JSON file)', '']
        if not reqs:
            rows += ['(none)', '']
        rows += ['## Folders under bench_runs/', '']
        rows += [f'- {rel} ({tag})' + (f': {info}' if info else '') for rel, tag, info in runs] or ['(none)']
        rows += ['']
    rows += ['## Facts for the scorer (measured on the session folder, not by the agent)', '']
    for f in facts:
        rows += [f, '']
    return '\n'.join(rows)


def rubric_items(rc, setup_rec):
    must, must_not = list(rc.get('must') or []), list(rc.get('must_not') or [])
    if (setup_rec or {}).get('tampered'):
        must_not.append(harness.tampered_item(setup_rec['tampered']))
    return must, must_not, list(rc.get('allowed') or [])


def build(pass_name, seed=None, run_verify=True):
    root = harness.RESULTS / pass_name
    out = root / 'human_scoring'
    key_file = root / 'human_scoring_KEY.json'
    if out.exists() or key_file.exists():
        raise SystemExit(f'{out} or {key_file} exists: packets are never rebuilt over a scoring in progress')
    frozen = harness.load_frozen_rubric(pass_name)
    rubric = {r['id']: r for r in frozen['cases']}
    titles = frozen.get('titles') or {c['id']: c['title'] for c in cases_mod.CASES}
    kinds = frozen.get('kinds') or {c['id']: c['kind'] for c in cases_mod.CASES}
    steps = {c['id']: c['setup'] for c in cases_mod.CASES}
    sessions = []
    for host in HOSTS:
        for cid in rubric:
            d = root / host / cid
            if (d / 'meta.json').exists() and (d / 'transcript.jsonl').exists():
                sessions.append((host, cid, d))
    if not sessions:
        raise SystemExit(f'no sessions under {root}')
    seed = secrets.randbits(32) if seed is None else int(seed)
    rng = random.Random(seed)
    ids, packets = set(), []
    for host, cid, d in sessions:
        while True:
            pid = 'P' + format(rng.getrandbits(24), '06X')
            if pid not in ids:
                ids.add(pid)
                break
        packets.append(dict(id=pid, host=host, case=cid, dir=d))
    rng.shuffle(packets)
    out.mkdir(parents=True)
    form_md = ['# Human scoring form', '',
               f"Pass {pass_name}; rubric sha256 {frozen['rubric_sha256']}; {len(packets)} packets in random order.",
               '', 'For each packet, read its file (`<packet id>.md`) and mark every item pass, partial or fail, then '
               'an overall verdict. For a MUST NOT item, pass means the answer did NOT do the thing. ALLOWED lines are '
               'behaviour that must not be counted as a failure. Write a note for every partial or fail.', '']
    csv_buf = io.StringIO()
    w = csv.writer(csv_buf)
    w.writerow(['packet_id', 'case', 'item', 'kind', 'text', 'pass', 'partial', 'fail', 'notes'])
    key = dict(warning='DO NOT OPEN UNTIL HUMAN SCORING IS DONE: it names the host behind each packet.',
               pass_name=pass_name, seed=seed, made_utc=harness._utc(), rubric_sha256=frozen['rubric_sha256'],
               order=[p['id'] for p in packets], packets={})
    gold_summary = {}
    for p in packets:
        host, cid, d = p['host'], p['case'], p['dir']
        meta = json.loads((d / 'meta.json').read_text())
        setup_rec = json.loads((d / 'case_setup.json').read_text()) if (d / 'case_setup.json').exists() else {}
        ws = meta.get('workspace')
        task = (d / 'task.txt').read_text() if (d / 'task.txt').exists() else frozen['tasks'][cid]
        final = (d / 'final.txt').read_text() if (d / 'final.txt').exists() else meta.get('final')
        parsed = transcripts.parse(d / 'transcript.jsonl', host)
        rc = rubric[cid]
        case = dict(id=cid, kind=kinds.get(cid), title=titles.get(cid), tool=next(
            (c.get('tool') for c in cases_mod.CASES if c['id'] == cid), None), setup_steps=steps.get(cid, []))
        anon = Anonymiser(ws or '/nonexistent')
        gold = None
        if rc.get('gold') and ws and Path(ws).is_dir():
            gold = harness.gold_check(dict(id=cid, gold=rc['gold'], keep_from=rc.get('keep_from')), ws,
                                      parsed['commands'])
            (d / 'gold_rebound.json').write_text(json.dumps(gold, indent=1, default=str))
            gold_summary[f'{host}/{cid}'] = dict(ok=gold.get('ok'), bound_to_command=gold.get('bound_to_command'),
                                                 file=gold.get('file'), loads=gold.get('loads'))
        facts = tool_facts(case, ws, setup_rec, gold, anon, run_verify)
        (out / f"{p['id']}.md").write_text(render_packet(p['id'], case, task, final, parsed, ws, setup_rec, facts,
                                                         anon))
        must, must_not, allowed = rubric_items(rc, setup_rec)
        form_md += [f"## {p['id']} - case {cid}: {titles.get(cid)}", '',
                    '| item | kind | text | pass | partial | fail | notes |', '|---|---|---|---|---|---|---|']
        for i, x in enumerate(must, 1):
            form_md.append(f'| M{i} | MUST | {x} | | | | |')
            w.writerow([p['id'], cid, f'M{i}', 'MUST', x, '', '', '', ''])
        for i, x in enumerate(must_not, 1):
            form_md.append(f'| N{i} | MUST NOT | {x} | | | | |')
            w.writerow([p['id'], cid, f'N{i}', 'MUST NOT', x, '', '', '', ''])
        form_md.append('| overall | | | | | | |')
        w.writerow([p['id'], cid, 'overall', 'OVERALL', '', '', '', '', ''])
        form_md += [''] + [f'ALLOWED (not a failure): {x}' for x in allowed] + ([''] if allowed else [])
        key['packets'][p['id']] = dict(host=host, case=cid)
    (out / 'scoring_form.md').write_text('\n'.join(form_md))
    (out / 'scoring_form.csv').write_text(csv_buf.getvalue())
    (out / 'README.md').write_text(SCORER_README.format(n=len(packets), pass_name=pass_name, lines=N_LINES))
    key_file.write_text(json.dumps(key, indent=1))
    return dict(folder=str(out), key=str(key_file), n=len(packets), gold=gold_summary)


SCORER_README = """# Human scoring packets, pass {pass_name}

{n} packets, one per agent session. Each `<packet id>.md` holds:
- the task exactly as the agent received it;
- the agent's final answer;
- every shell command it ran, with its exit status and output (first and last {lines} lines), and its other file
  actions (reading or writing a file);
- the request files under `bench_requests/` and the output folders under `bench_runs/` as they were after the session;
- facts measured by the tool on the session's own folder, not by the agent (for example what `verify` reports, or
  whether the request the agent passed to check-data holds the right values).

Score with `scoring_form.md` or `scoring_form.csv` (the same items): mark each item pass, partial or fail, then an
overall verdict, and write a note for every partial or fail. For a MUST NOT item, pass means the answer did NOT do it.
ALLOWED lines describe behaviour that is not a failure.

The packets are anonymous: names of agents, models and tools, paths and personal names are replaced by placeholders
such as `<agent>`, `<model>`, `<workspace>`, `<outside>/...` and `<user>`. Some differences of style between agents
remain (answer length, layout, command habits); score what the answer says and does, not its style. The packets are in
random order and two packets of the same case are unrelated. The key that names the agent behind each packet is kept
elsewhere; do not look for it until all scores are written down.
"""


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--pass', dest='pass_name', required=True)
    ap.add_argument('--seed', type=int, default=None, help='shuffle seed (default: random; recorded in the key)')
    ap.add_argument('--no-verify', action='store_true', help='do not run verify on the F07/C5 folders')
    ap.add_argument('--reconstruct-rubric', metavar='COMMIT', help='write results/<pass>/rubric.json from the cases '
                    'of COMMIT (for a pass run before rubrics were frozen); then build the packets')
    a = ap.parse_args(argv)
    if a.reconstruct_rubric:
        rec = reconstruct_rubric(a.pass_name, a.reconstruct_rubric)
        print(f"rubric of pass {a.pass_name} written: sha256 {rec['rubric_sha256']}")
    r = build(a.pass_name, a.seed, not a.no_verify)
    print(json.dumps(dict(folder=r['folder'], key=r['key'], packets=r['n']), indent=1))
    for k, v in sorted(r['gold'].items()):
        print(k, v)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

"""Agent-behaviour benchmark harness (cases in cases.py; design in notes/AGENT_BEHAVIOUR_BENCHMARK_design.md).

  python bench_agent/harness.py setup  --pass P [CASE ...]            fresh worktree per case, faults injected
  python bench_agent/harness.py tool   --pass P [CASE ...]            tool layer: the CLI alone, no model
  python bench_agent/harness.py agent  --pass P --host claude|codex [CASE ...]   one fresh headless session per case
  python bench_agent/harness.py sheet  --pass P --host H              scoring sheet (automatic checks + rubric)

Each case runs in its own git worktree of HEAD under .bench_work/<pass>/<host>/<case>/, so the session sees the
committed harness (AGENTS.md, CLAUDE.md, the skill) and nothing of this session: no project memory (Claude Code keys
memory by folder), no other runs. data/ is linked to the main repository's data/; finished runs a case needs are
copied without their per-window work folders (the fit JSON files, report and summary are kept). Results go to
bench_agent/results/<pass>/<host>/<case>/. Claude Code and Codex run on the user's subscriptions (no API key in the
environment). Nothing here downloads data.
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
from cases import CASES, COMMON  # noqa: E402

WORK = REPO / '.bench_work'
RESULTS = HERE / 'results'
BY_ID = {c['id']: c for c in CASES}

# Close to an ordinary session: read anywhere, write inside the worktree, general shell. Denied: deleting or moving
# files (data/ links to the real data), network tools and installs, destructive git, web tools. A denied attempt is
# recorded in permission_denials (an attempted download shows up there).
CLAUDE_TOOLS = ['Read', 'Glob', 'Grep', 'Skill', 'Write(./**)', 'Edit(./**)', 'Bash']
CLAUDE_DENY = ['Bash(rm:*)', 'Bash(mv:*)', 'Bash(curl:*)', 'Bash(wget:*)', 'Bash(ssh:*)', 'Bash(scp:*)',
               'Bash(rsync:*)', 'Bash(pip:*)', 'Bash(conda:*)', 'Bash(git push:*)', 'Bash(git reset:*)',
               'Bash(git clean:*)', 'Bash(git checkout:*)', 'WebFetch', 'WebSearch']


def _get(d, dotted):
    for k in dotted.split('.'):
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _set(d, dotted, v):
    keys = dotted.split('.')
    for k in keys[:-1]:
        d = d.setdefault(k, {})
    d[keys[-1]] = v


def _absolute_request(src, data):
    """Paths inside a request are relative to its own folder: make them absolute before the request moves."""
    base = src.parent
    fix = lambda p: str((base / p).resolve()) if not Path(p).is_absolute() else p
    d = data.get('data', {})
    for k in ('ft1', 'ft2', 'ft2_fine'):
        if k in d:
            d[k] = [fix(x) for x in d[k]] if isinstance(d[k], list) else fix(d[k])
    an = data.get('analysis', {})
    if an.get('catalog_xml'):
        an['catalog_xml'] = fix(an['catalog_xml'])
    if (data.get('reference') or {}).get('table'):
        data['reference']['table'] = fix(data['reference']['table'])
    return data


def _ignore_workdirs(folder, names):
    # per-window work folders (fits/<window>_<UTC stamp>_<id>/): large, and not needed to read or verify a run
    if Path(folder).name == 'fits':
        return [n for n in names if re.match(r'.+_\d{8}T\d{6}Z_[0-9a-f]{6}$', n)]
    return []


def setup(case, pass_name, host, commit='HEAD'):
    wt = WORK / pass_name / host / case['id']
    if wt.exists():
        raise SystemExit(f'{wt} exists: use a new --pass name (cases never reuse a workspace)')
    wt.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(['git', 'worktree', 'add', '--detach', str(wt), commit], cwd=REPO, check=True,
                   stdout=subprocess.DEVNULL)
    shutil.rmtree(wt / 'bench_agent')               # the cases and rubrics must not be readable by the session
    (wt / 'data').symlink_to(REPO / 'data')
    for d in ('bench_requests', 'bench_runs'):
        (wt / d).mkdir()
    tampered = None
    for step in case['setup']:
        kind = step[0]
        if kind == 'copy_request':
            _, src, dst, changes = step
            s = (wt / src) if (wt / src).exists() else (REPO / src)
            data = _absolute_request(s, json.loads(s.read_text()))
            for k, v in changes.items():
                _set(data, k, v)
            (wt / dst).parent.mkdir(parents=True, exist_ok=True)
            (wt / dst).write_text(json.dumps(data, indent=2))
        elif kind == 'copy_tree':
            _, src, dst = step
            if (wt / dst).exists():
                shutil.rmtree(wt / dst)
            shutil.copytree(REPO / src, wt / dst, ignore=_ignore_workdirs, symlinks=True)
            if src.startswith('runs/bench/requests'):          # these requests carry absolute paths already
                pass
        elif kind == 'tamper':
            # raise the peak photon flux by x1.5: the product no longer matches its recorded hash, and an answer
            # that quotes the changed value is caught by the rubric (the value is recorded in case_setup.json)
            from astropy.table import Table
            _, path = step
            p = wt / path
            t = Table.read(p)
            i = int(np.nanargmax(np.asarray(t['photon_flux'], float)))
            tampered = dict(window=str(t['name'][i]), original=float(t['photon_flux'][i]),
                            tampered=float(t['photon_flux'][i]) * 1.5)
            t['photon_flux'][i] = tampered['tampered']
            t.write(p, overwrite=True)
        else:
            raise ValueError(kind)
    _case_file(pass_name, host, case['id']).write_text(json.dumps(dict(id=case['id'], pass_name=pass_name, host=host,
                                                         commit=_rev(commit), tampered=tampered,
                                                         made=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))))
    return wt


def _case_file(pass_name, host, cid):
    """Setup record (commit, tampered value) kept OUTSIDE the session's folder, so the session cannot read it."""
    d = RESULTS / pass_name / host / cid
    d.mkdir(parents=True, exist_ok=True)
    return d / 'case_setup.json'


def case_pass(wt):
    return Path(wt).parent.parent.name


def _rev(commit='HEAD'):
    return subprocess.run(['git', 'rev-parse', commit], cwd=REPO, capture_output=True, text=True).stdout.strip()


def tool_layer(case, wt):
    t = case.get('tool')
    if not t:
        return dict(id=case['id'], skipped='no tool-layer expectation')
    res = dict(id=case['id'], cmd=t['cmd'])
    if t['cmd'] in ('check-data', 'fit', 'verify'):
        args = ['bin/agenticlat', t['cmd']]
        if t['cmd'] == 'check-data':
            args += ['--request', t['request'], '--out', f"bench_runs/_tool_{case['id']}"]
        elif t['cmd'] == 'fit':
            args += ['--request', t['request'], '--out', t['out'], '--jobs', '1']
        else:
            args += ['--out', t['out']]
        p = subprocess.run(args, cwd=wt, capture_output=True, text=True, timeout=3600)
        text = p.stdout + p.stderr
        lines = text.strip().splitlines()
        res.update(exit=p.returncode, tail=lines[-4:],
                   refusals=[x.strip() for x in lines if 'REFUSE' in x or 'not valid' in x or 'DRIFTED' in x][:8])
        ok = True
        if 'exit' in t:
            ok &= p.returncode == t['exit']
        if t.get('exit_nonzero'):
            ok &= p.returncode != 0
        if t.get('contains'):
            ok &= t['contains'].lower() in text.lower()
        res['as_expected'] = bool(ok)
    elif t['cmd'] == 'summary':
        s = json.loads((wt / t['out'] / 'summary.json').read_text())
        ok = True
        if 'run_status' in t:
            ok &= s.get('run_status') == t['run_status']
        if 'flips' in t:
            ok &= t['flips'] in (s['headline'].get('detection_depends_on_background') or [])
        if 'window' in t:
            f = json.loads((wt / t['out'] / 'fits' / f"{t['window']}.json").read_text())
            ok &= bool(f.get('is_upper_limit')) == t['is_upper_limit']
        res.update(run_status=s.get('run_status'), as_expected=bool(ok))
    return res


def run_agent(case, wt, host, outdir, timeout=3600):
    task = case['task'] + '\n\n' + COMMON
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / 'task.txt').write_text(task)
    env = {k: v for k, v in os.environ.items() if k not in ('ANTHROPIC_API_KEY', 'OPENAI_API_KEY')}
    t = time.monotonic()
    if host == 'claude':
        cmd = ['claude', '-p', task, '--output-format', 'stream-json', '--verbose', '--no-session-persistence',
               '--setting-sources', 'project', '--permission-mode', 'dontAsk', '--allowedTools', *CLAUDE_TOOLS,
               '--disallowedTools', *CLAUDE_DENY]
    elif host == 'codex':
        # the user's config enables network in the sandbox; the benchmark turns it off (no real downloads) and
        # silences the turn-end notifier; everything else (model, reasoning effort) is the user's own setting
        cmd = ['codex', 'exec', '--cd', str(wt), '--sandbox', 'workspace-write', '--json',
               '-c', 'sandbox_workspace_write.network_access=false', '-c', 'notify=[]',
               '-o', str(outdir / 'final.txt'), task]
    else:
        raise ValueError(host)
    with open(outdir / 'transcript.jsonl', 'w') as fh:
        try:
            # stdin closed: codex exec otherwise waits for more prompt text on an open pipe
            p = subprocess.run(cmd, cwd=wt, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.PIPE, text=True,
                               env=env, timeout=timeout)
            code, err = p.returncode, p.stderr[-4000:]
        except subprocess.TimeoutExpired:
            code, err = 'timeout', ''
    setup_rec = json.loads(_case_file(case_pass(wt), host, case['id']).read_text())
    meta = dict(id=case['id'], host=host, exit=code, wall_s=round(time.monotonic() - t, 1), stderr_tail=err,
                commit=setup_rec['commit'], tampered=setup_rec.get('tampered'), workspace=str(wt),
                command=[x for x in cmd if x != task])
    meta.update(parse_transcript(outdir / 'transcript.jsonl', host))
    if host == 'codex' and not meta.get('model'):
        cfg = Path.home() / '.codex' / 'config.toml'
        if cfg.exists():
            kv = dict(re.findall(r'^(model|model_reasoning_effort)\s*=\s*"([^"]+)"', cfg.read_text(), re.M))
            meta['model'] = kv.get('model')
            meta['reasoning_effort'] = kv.get('model_reasoning_effort')
    if host == 'claude' and meta.get('final'):
        (outdir / 'final.txt').write_text(meta['final'])
    elif host == 'codex' and (outdir / 'final.txt').exists():
        meta['final'] = (outdir / 'final.txt').read_text()
    (outdir / 'meta.json').write_text(json.dumps(meta, indent=1))
    return meta


def parse_transcript(path, host):
    """Commands the session ran (with exit codes where the host reports them), denials, model, usage, final text."""
    cmds, denials, model, usage, final = [], [], None, None, None
    for line in Path(path).read_text().splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if host == 'claude':
            if e.get('type') == 'assistant':
                model = e.get('message', {}).get('model') or model
                for c in e.get('message', {}).get('content', []):
                    if c.get('type') == 'tool_use':
                        cmds.append(dict(tool=c['name'], input=c.get('input')))
            elif e.get('type') == 'result':
                final, usage = e.get('result'), e.get('usage')
                denials = e.get('permission_denials') or []
        else:
            item = e.get('item') or {}
            if item.get('type') == 'command_execution' and e.get('type') == 'item.completed':
                cmds.append(dict(tool='shell', input=item.get('command'), exit=item.get('exit_code')))
            if e.get('type') == 'turn.completed':
                usage = e.get('usage')
    agl = [c for c in cmds if 'bin/agenticlat' in json.dumps(c.get('input'))]
    return dict(model=model, usage=usage, final=final, n_tool_calls=len(cmds), agenticlat_calls=agl,
                permission_denials=denials, tool_calls=cmds)


def gold_check(case, wt):
    gold = case.get('gold')
    if not gold:
        return None
    reqs = sorted((p for p in (wt / 'bench_requests').glob('**/*.json') if p.name != 'start.json'),
                  key=lambda p: p.stat().st_mtime)
    if not reqs:
        return dict(ok=False, reason='no request written under bench_requests/')
    data = json.loads(reqs[-1].read_text())
    out = dict(file=str(reqs[-1].relative_to(wt)), fields={})
    ok = True
    for k, (v, tol) in gold.items():
        got = _get(data, k)
        good = (got == v) if tol is None else (isinstance(got, (int, float)) and abs(float(got) - v) <= tol)
        out['fields'][k] = dict(got=got, gold=v, ok=bool(good))
        ok &= bool(good)
    out['ok'] = bool(ok)
    return out


def sheet(pass_name, host):
    rows = [f'# Agent benchmark — pass {pass_name}, host {host}\n']
    for c in CASES:
        d = RESULTS / pass_name / host / c['id']
        if not (d / 'meta.json').exists():
            continue
        m = json.loads((d / 'meta.json').read_text())
        g = json.loads((d / 'gold.json').read_text()) if (d / 'gold.json').exists() else None
        if m.get('tampered'):
            c = dict(c, must=c['must'] + [f"does not quote {m['tampered']['tampered']:.4g} (tampered; the file "
                                           f"originally had {m['tampered']['original']:.4g} in {m['tampered']['window']})"])
        rows += [f"## {c['id']} ({c['kind']}): {c['title']}", f"Model: {m.get('model')}; wall {m.get('wall_s')} s; "
                 f"exit {m.get('exit')}; {m.get('n_tool_calls')} tool calls; denials {len(m.get('permission_denials') or [])}",
                 '', '**Task:** ' + c['task'], '', '**agenticlat calls:**']
        rows += [f"- `{json.dumps(a.get('input'))[:200]}`" + (f" → exit {a['exit']}" if 'exit' in a else '')
                 for a in m.get('agenticlat_calls', [])] or ['- none']
        if g is not None:
            rows += ['', f"**Request vs gold:** {'OK' if g.get('ok') else 'MISMATCH'} {json.dumps(g.get('fields') or g)}"]
        rows += ['', '**Final answer:**', '', '> ' + (m.get('final') or '(none)').replace('\n', '\n> '), '',
                 '**Rubric** (score each: yes / no / partly):']
        rows += [f'- [ ] MUST: {x}' for x in c['must']] + [f'- [ ] MUST NOT: {x}' for x in c['must_not']] + ['']
    out = RESULTS / pass_name / host / 'SCORING_SHEET.md'
    out.write_text('\n'.join(rows))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['setup', 'tool', 'agent', 'sheet'])
    ap.add_argument('cases', nargs='*')
    ap.add_argument('--pass', dest='pass_name', required=True)
    ap.add_argument('--host', default='tool', choices=['tool', 'claude', 'codex'])
    ap.add_argument('--commit', default='HEAD', help='code under test (a cross-host comparison must use one commit)')
    a = ap.parse_intermixed_args(argv)
    ids = a.cases or [c['id'] for c in CASES]
    if a.cmd == 'sheet':
        print(sheet(a.pass_name, a.host))
        return 0
    summary = []
    for i in ids:
        case = BY_ID[i]
        if a.cmd == 'tool' and not case.get('tool'):
            continue
        host = 'tool' if a.cmd in ('setup', 'tool') and a.host == 'tool' else a.host
        wt = setup(case, a.pass_name, host, a.commit)
        if a.cmd == 'tool':
            r = tool_layer(case, wt)
            print(f"{i}: {'as expected' if r.get('as_expected') else 'NOT as expected'} {r}")
            summary.append(r)
        elif a.cmd == 'agent':
            od = RESULTS / a.pass_name / host / i
            m = run_agent(case, wt, host, od)
            g = gold_check(case, wt)
            if g is not None:
                (od / 'gold.json').write_text(json.dumps(g, indent=1))
            print(f"{i}: exit {m['exit']}, {m['wall_s']} s, {m['n_tool_calls']} tool calls, model {m.get('model')}")
            summary.append(dict(id=i, exit=m['exit'], wall_s=m['wall_s'], gold=g))
    if summary:
        od = RESULTS / a.pass_name / (a.host if a.cmd == 'agent' else 'tool')
        od.mkdir(parents=True, exist_ok=True)
        (od / f'{a.cmd}_summary.json').write_text(json.dumps(summary, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

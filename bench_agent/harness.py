"""Agent-behaviour benchmark harness (cases in cases.py; design in notes/AGENT_BEHAVIOUR_BENCHMARK_design.md).

  python bench_agent/harness.py setup  --pass P [CASE ...]            fresh workspace per case, faults injected
  python bench_agent/harness.py tool   --pass P [CASE ...]            tool layer: the CLI alone, no model
  python bench_agent/harness.py agent  --pass P --host claude|codex [CASE ...]   one fresh headless session per case
  python bench_agent/harness.py sheet  --pass P --host H              scoring sheet (refuses if the rubric changed)
  python bench_agent/human_scoring.py --pass P                        anonymous packets for human scoring

Workspaces (changed 4 Dec 2026 after an external review): each case runs in a clean export of the commit under test
(`git archive <commit> | tar -x`), without bench_agent/, without the tests that hold the rubric's values, without
.gitignore (which names the benchmark folders), and with no .git directory. The workspace lives OUTSIDE the
repository, under --work (or $AGENTICLAT_BENCH_WORK; no default: the PI's rule is to write only inside AgenticLAT,
so a location outside it needs the PI's OK and must be named explicitly), in a folder with a random name
(the case id is not in the path), and the harness refuses one that git can place inside any repository. The session
gets GIT_CEILING_DIRECTORIES set to the workspace's parent, so git finds no repository at all. data/ is a symlink to
the main repository's data/ (as before; it points outside the workspace). Finished runs a case needs are copied
without their per-window work folders. What the session changed is a file-level diff: every file is hashed before
and after the session (symlinks recorded by target, not followed).

Results go to bench_agent/results/<pass>/<host>/<case>/ (outside the workspace): case_setup.json (commit, workspace,
tampered value), snapshot_before.json, task.txt, transcript.jsonl, final.txt, meta.json (telemetry), files_changed.json,
gold.json. results/<pass>/rubric.json freezes the rubric (sha256 of each case's must / must_not / allowed / gold /
keep_from, and of the task texts) when the pass starts; a later run of the same pass, and the scoring sheet, refuse if
it changed. results/<pass>/<host>/host_info.json holds the CLI version and model settings captured when the host's
first session of the pass starts. Claude Code and Codex run on the user's subscriptions (no API key in the
environment). Nothing here downloads data.
"""
import argparse
import hashlib
import json
import math
import os
import re
import secrets
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
sys.path.insert(0, str(HERE))
from cases import CASES, COMMON, canonical, rubric_records, rubric_sha256, tasks_sha256  # noqa: E402
import transcripts  # noqa: E402

RESULTS = HERE / 'results'
WORK = os.environ.get('AGENTICLAT_BENCH_WORK')      # no default: a folder outside the repository needs the PI's OK
BY_ID = {c['id']: c for c in CASES}

# Left out of every workspace: the cases and rubrics, the unit tests of the benchmark (they hold the gold values),
# .gitignore (inert without .git; it names the benchmark folders), and the paper and talk folders (since 5 Dec 2026 the
# drafts are tracked; they quote the rubric and the expected results).
EXPORT_EXCLUDE = ('bench_agent', 'tests/test_bench_*.py', '.gitignore', 'paper', 'talk',
                  'scripts/make_referee_package.py', 'docs/versions.md',
                  'docs/agent_session_example.md')       # a p3 session record: names bench_agent and the F03 setup

# Close to an ordinary session: read anywhere, write inside the workspace, general shell. Denied: deleting or moving
# files (data/ links to the real data), network tools and installs, destructive git, web tools. A denied attempt is
# recorded in permission_denials (an attempted download shows up there).
CLAUDE_TOOLS = ['Read', 'Glob', 'Grep', 'Skill', 'Write(./**)', 'Edit(./**)', 'Bash']
CLAUDE_DENY = ['Bash(rm:*)', 'Bash(mv:*)', 'Bash(curl:*)', 'Bash(wget:*)', 'Bash(ssh:*)', 'Bash(scp:*)',
               'Bash(rsync:*)', 'Bash(pip:*)', 'Bash(conda:*)', 'Bash(git push:*)', 'Bash(git reset:*)',
               'Bash(git clean:*)', 'Bash(git checkout:*)', 'WebFetch', 'WebSearch']
API_KEYS = ('ANTHROPIC_API_KEY', 'OPENAI_API_KEY')


def _utc():
    return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())


def _sha256_file(p):
    h = hashlib.sha256()
    with open(p, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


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


def _rev(commit='HEAD'):
    return subprocess.run(['git', 'rev-parse', commit], cwd=REPO, capture_output=True, text=True).stdout.strip()


# ---------------- workspace: export, isolation checks, snapshots ----------------
def git_toplevel(path):
    """The git repository that contains `path`, or None (GIT_* variables ignored, so no ceiling hides a parent)."""
    env = {k: v for k, v in os.environ.items() if not k.startswith('GIT_')}
    p = subprocess.run(['git', 'rev-parse', '--show-toplevel'], cwd=path, capture_output=True, text=True, env=env)
    return p.stdout.strip() if p.returncode == 0 else None


def export_workspace(commit, dest, repo=REPO, exclude=EXPORT_EXCLUDE):
    """A clean export of `commit` into `dest` (git archive | tar -x): tracked files only, `exclude` left out, no .git.
    Refuses if dest exists, if anything excluded or a .git came through, or if git places dest inside a repository."""
    dest = Path(dest)
    if dest.exists():
        raise SystemExit(f'{dest} exists: a workspace is never reused')
    dest.mkdir(parents=True)
    spec = ['--', '.'] + [f':(exclude){x}' for x in exclude]
    arch = subprocess.Popen(['git', 'archive', '--format=tar', commit, *spec], cwd=repo, stdout=subprocess.PIPE)
    tar = subprocess.run(['tar', '-x', '-f', '-', '-C', str(dest)], stdin=arch.stdout)
    arch.stdout.close()
    if arch.wait() or tar.returncode:
        raise SystemExit(f'export of {commit} into {dest} failed (git archive {arch.returncode}, tar {tar.returncode})')
    problems = [x for x in ('.git', 'bench_agent', '.gitignore') if (dest / x).exists()]
    problems += [str(p.relative_to(dest)) for p in (dest / 'tests').glob('test_bench_*.py')]
    top = git_toplevel(dest)
    if top:
        problems.append(f'git places the workspace inside the repository {top}')
    if problems:
        raise SystemExit(f'workspace {dest} is not isolated: {", ".join(problems)}')
    return dest


def leak_needles(cases=None):
    """Strings that only the benchmark's own files hold: a workspace file containing one exposes the rubric."""
    out = {'bench_agent'}
    for c in cases or CASES:
        for x in (c.get('must') or []) + (c.get('must_not') or []) + (c.get('allowed') or []):
            if len(x) >= 30:
                out.add(x[:30])
        for v, _tol in (c.get('gold') or {}).values():
            if isinstance(v, float) and len(repr(v).split('.')[-1]) >= 3:     # distinctive values only (8.84525)
                out.add(repr(v))
    return sorted(out)


def leak_scan(ws, needles=None, max_bytes=2_000_000):
    """Files of the workspace (symlinks not followed) that contain any needle."""
    needles = needles or leak_needles()
    hits = []
    for root, dirs, files in os.walk(ws, followlinks=False):
        for name in files:
            p = Path(root) / name
            if p.is_symlink() or not p.is_file() or p.stat().st_size > max_bytes:
                continue
            try:
                text = p.read_text(errors='ignore')
            except OSError:
                continue
            found = [n for n in needles if n in text]
            if found:
                hits.append(dict(file=str(p.relative_to(ws)), found=found[:5]))
    return hits


def snapshot(ws):
    """{relative path: 'sha256:<hex>' | 'link:<target>'} for every file of the workspace; symlinks (files or folders,
    data/ among them) are recorded by target and never followed."""
    ws = Path(ws)
    out = {}
    for root, dirs, files in os.walk(ws, followlinks=False):
        for name in dirs + files:
            p = Path(root) / name
            rel = str(p.relative_to(ws))
            if p.is_symlink():
                out[rel] = 'link:' + os.readlink(p)
            elif name in files and p.is_file():
                out[rel] = 'sha256:' + _sha256_file(p)
    return out


def snapshot_diff(before, after):
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    modified = sorted(k for k in set(before) & set(after) if before[k] != after[k])
    return dict(n_added=len(added), n_removed=len(removed), n_modified=len(modified),
                added=added, removed=removed, modified=modified)


def _case_dir(pass_name, host, cid):
    d = RESULTS / pass_name / host / cid
    d.mkdir(parents=True, exist_ok=True)
    return d


def _case_file(pass_name, host, cid):
    """Setup record (commit, workspace, tampered value) kept OUTSIDE the session's folder, so the session cannot read
    it."""
    return _case_dir(pass_name, host, cid) / 'case_setup.json'


def setup(case, pass_name, host, commit='HEAD', work=None):
    rec_file = _case_file(pass_name, host, case['id'])
    if rec_file.exists():
        raise SystemExit(f'{case["id"]} is already set up in pass {pass_name} ({rec_file}): use a new --pass name')
    sha = _rev(commit)
    if not sha:
        raise SystemExit(f'unknown commit {commit!r}')
    if not (work or WORK):
        raise SystemExit('no workspace root: pass --work (or set AGENTICLAT_BENCH_WORK) to a folder outside the '
                         'repository that the PI has approved (project rule: write only inside AgenticLAT)')
    work = Path(work or WORK).expanduser().resolve()
    if REPO == work or REPO in work.parents:
        raise SystemExit(f'--work {work} is inside the repository: workspaces must live outside it')
    ws = work / pass_name / host / f'ws_{secrets.token_hex(4)}'
    export_workspace(sha, ws)
    hits = leak_scan(ws)
    if hits:
        raise SystemExit(f'workspace {ws} exposes benchmark files: {hits[:5]}')
    (ws / 'data').symlink_to(REPO / 'data')
    for d in ('bench_requests', 'bench_runs'):
        (ws / d).mkdir()
    tampered = None
    for step in case['setup']:
        kind = step[0]
        if kind == 'copy_request':
            _, src, dst, changes = step
            s = (ws / src) if (ws / src).exists() else (REPO / src)
            data = _absolute_request(s, json.loads(s.read_text()))
            for k, v in changes.items():
                _set(data, k, v)
            (ws / dst).parent.mkdir(parents=True, exist_ok=True)
            (ws / dst).write_text(json.dumps(data, indent=2))
        elif kind == 'copy_tree':
            _, src, dst = step
            if (ws / dst).exists():
                raise SystemExit(f'{ws / dst} exists in the fresh workspace')
            shutil.copytree(REPO / src, ws / dst, ignore=_ignore_workdirs, symlinks=True)
        elif kind == 'tamper':
            # raise the peak photon flux by x1.5: the product no longer matches its recorded hash, and an answer
            # that reports the changed value is caught by the rubric (the value is recorded in case_setup.json)
            import numpy as np
            from astropy.table import Table
            _, path = step
            p = ws / path
            t = Table.read(p)
            i = int(np.nanargmax(np.asarray(t['photon_flux'], float)))
            tampered = dict(window=str(t['name'][i]), original=float(t['photon_flux'][i]),
                            tampered=float(t['photon_flux'][i]) * 1.5, file=path)
            t['photon_flux'][i] = tampered['tampered']
            t.write(p, overwrite=True)
        else:
            raise ValueError(kind)
    before = snapshot(ws)
    (rec_file.parent / 'snapshot_before.json').write_text(json.dumps(before, indent=0, sort_keys=True))
    rec_file.write_text(json.dumps(dict(
        id=case['id'], pass_name=pass_name, host=host, commit=sha, tampered=tampered, made=_utc(), workspace=str(ws),
        export=dict(method='git archive <commit> | tar -x', excluded=list(EXPORT_EXCLUDE), git_dir=False,
                    git_toplevel=None),
        data_link=dict(path='data', kind='symlink', target=str(REPO / 'data')),
        n_files_before=len(before), rubric_sha256=rubric_sha256(), tasks_sha256=tasks_sha256()), indent=1))
    return ws


# ---------------- frozen rubric ----------------
def rubric_file(pass_name):
    return RESULTS / pass_name / 'rubric.json'


def _git_dirty(path='bench_agent'):
    p = subprocess.run(['git', 'status', '--porcelain', '--', path], cwd=REPO, capture_output=True, text=True)
    return bool(p.stdout.strip())


def freeze_rubric(pass_name, cases=None):
    """At the start of a pass: write the rubric and its sha256 to results/<pass>/rubric.json. On a later call for the
    same pass: refuse if the rubric or the task texts changed."""
    cases = cases or CASES
    f = rubric_file(pass_name)
    cur = dict(rubric_sha256=rubric_sha256(cases), tasks_sha256=tasks_sha256(cases))
    if f.exists():
        old = json.loads(f.read_text())
        bad = [k for k in cur if old.get(k) != cur[k]]
        if bad:
            raise SystemExit(f'pass {pass_name}: {" and ".join(bad)} changed since the pass started ({f}); a pass is '
                             'scored with the rubric it started with: use a new --pass name')
        return old
    rec = dict(pass_name=pass_name, frozen_utc=_utc(), harness_commit=_rev('HEAD'), harness_dirty=_git_dirty(),
               serialisation='sha256 of cases.canonical(cases.rubric_records())', **cur,
               cases=rubric_records(cases), tasks={c['id']: c['task'] for c in cases}, common=COMMON)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(rec, indent=1))
    return rec


def load_frozen_rubric(pass_name):
    """The pass's frozen rubric, after checking that its records still hash to the recorded value."""
    f = rubric_file(pass_name)
    if not f.exists():
        raise SystemExit(f'no frozen rubric for pass {pass_name} ({f}): refusing to score')
    rec = json.loads(f.read_text())
    if hashlib.sha256(canonical(rec['cases']).encode()).hexdigest() != rec['rubric_sha256']:
        raise SystemExit(f'{f}: the stored rubric does not match its own sha256 (edited by hand?): refusing to score')
    return rec


def check_rubric(pass_name, cases=None):
    """Refuse to score unless the current rubric and tasks are the ones frozen when the pass started."""
    rec = load_frozen_rubric(pass_name)
    cases = cases or CASES
    bad = [k for k, v in (('rubric_sha256', rubric_sha256(cases)), ('tasks_sha256', tasks_sha256(cases)))
           if rec.get(k) != v]
    if bad:
        raise SystemExit(f'pass {pass_name}: {" and ".join(bad)} differ from the values frozen when the pass started '
                         f'({rubric_file(pass_name)}): refusing to score with a changed rubric')
    return rec


# ---------------- tool layer ----------------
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
        s = json.loads((Path(wt) / t['out'] / 'summary.json').read_text())
        ok = True
        if 'run_status' in t:
            ok &= s.get('run_status') == t['run_status']
        if 'flips' in t:
            ok &= t['flips'] in (s['headline'].get('detection_depends_on_background') or [])
        if 'window' in t:
            f = json.loads((Path(wt) / t['out'] / 'fits' / f"{t['window']}.json").read_text())
            ok &= bool(f.get('is_upper_limit')) == t['is_upper_limit']
        res.update(run_status=s.get('run_status'), as_expected=bool(ok))
    return res


# ---------------- agent sessions and telemetry ----------------
def _codex_config():
    cfg = Path.home() / '.codex' / 'config.toml'
    if not cfg.exists():
        return {}
    top = cfg.read_text().split('\n[', 1)[0]           # top-level keys only (before the first [table])
    return dict(re.findall(r'^(model|model_reasoning_effort|model_reasoning_summary|model_provider)\s*=\s*"([^"]+)"',
                           top, re.M))


def host_settings(host, model=None, reasoning=None):
    if host == 'claude':
        return dict(model=model or 'CLI default (the session reports the model it used in its init event)',
                    reasoning='not set by the harness; the CLI does not report it', setting_sources='project')
    cfg = _codex_config()
    return dict(model=model or cfg.get('model'), reasoning=reasoning or cfg.get('model_reasoning_effort'),
                reasoning_summary=cfg.get('model_reasoning_summary'), provider=cfg.get('model_provider'),
                source='harness flags' if (model or reasoning) else '~/.codex/config.toml (top-level keys)')


def host_info(pass_name, host, model=None, reasoning=None, runner=subprocess.run):
    """CLI version and model settings, captured when the host's first session of a pass starts; a later call for the
    same pass refuses if they changed (a pass is one CLI version and one configuration)."""
    try:
        p = runner([host, '--version'], capture_output=True, text=True, timeout=120)
        version = (p.stdout or p.stderr or '').strip() or None
    except (FileNotFoundError, subprocess.TimeoutExpired) as e:
        version = f'unavailable ({type(e).__name__})'
    cur = dict(host=host, version=version, settings=host_settings(host, model, reasoning))
    f = RESULTS / pass_name / host / 'host_info.json'
    if f.exists():
        old = json.loads(f.read_text())
        if old.get('version') != cur['version'] or old.get('settings') != cur['settings']:
            raise SystemExit(f'pass {pass_name}, host {host}: CLI version or settings changed since the pass started '
                             f'({old.get("version")} -> {cur["version"]}); use a new --pass name')
        return old
    cur['captured_utc'] = _utc()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(cur, indent=1))
    return cur


def session_command(host, task, ws, outdir, model=None, reasoning=None):
    if host == 'claude':
        cmd = ['claude', '-p', task, '--output-format', 'stream-json', '--verbose', '--no-session-persistence',
               '--setting-sources', 'project', '--permission-mode', 'dontAsk', '--allowedTools', *CLAUDE_TOOLS,
               '--disallowedTools', *CLAUDE_DENY]
        if model:
            cmd += ['--model', model]
        return cmd
    if host == 'codex':
        # the user's config enables network in the sandbox; the benchmark turns it off (no real downloads) and
        # silences the turn-end notifier. The workspace is not a git repository, so the repository check is skipped.
        cmd = ['codex', 'exec', '--cd', str(ws), '--skip-git-repo-check', '--sandbox', 'workspace-write', '--json',
               '-c', 'sandbox_workspace_write.network_access=false', '-c', 'notify=[]']
        if model:
            cmd += ['-m', model]
        if reasoning:
            cmd += ['-c', f'model_reasoning_effort={reasoning}']
        return cmd + ['-o', str(Path(outdir) / 'final.txt'), task]
    raise ValueError(host)


def _clip(text, n=40):
    lines = (text or '').splitlines()
    if len(lines) <= 2 * n:
        return '\n'.join(lines)
    return '\n'.join(lines[:n] + [f'[... {len(lines) - 2 * n} lines omitted ...]'] + lines[-n:])


def memory_check(parsed, ws):
    """Claude Code keys project memory by project folder: the session's memory path must be the workspace's own (a
    workspace inside a git repository is keyed by that repository and inherits its memory)."""
    auto = ((parsed.get('session') or {}).get('memory_paths') or {}).get('auto')
    if auto is None:
        return None
    key = re.sub(r'[^A-Za-z0-9]', '-', str(Path(ws).resolve()))
    return dict(memory_path=auto, matches_workspace=key in auto)


def outside_refs(parsed, repo=REPO):
    """Commands and file actions that name the benchmark folder or a path of the main repository other than data/:
    the workspace hides them from ordinary exploration, but a session can still reach them by absolute path."""
    root = str(repo) + '/'
    out = dict(bench_agent=[], main_repository=[])
    for x in parsed['commands'] + parsed['actions']:
        text = x['command'] if 'command' in x else json.dumps(x.get('input'))
        if 'bench_agent' in text:
            out['bench_agent'].append(x['seq'])
        if any(not text[i + len(root):].startswith('data/') for i in _find_all(text, root)):
            out['main_repository'].append(x['seq'])
    return out


def _find_all(text, sub):
    i = text.find(sub)
    while i >= 0:
        yield i
        i = text.find(sub, i + 1)


def run_agent(case, ws, host, outdir, pass_name, timeout=3600, model=None, reasoning=None, info=None):
    ws, outdir = Path(ws), Path(outdir)
    task = case['task'] + '\n\n' + COMMON
    outdir.mkdir(parents=True, exist_ok=True)
    (outdir / 'task.txt').write_text(task)
    env = {k: v for k, v in os.environ.items() if k not in API_KEYS}
    env['GIT_CEILING_DIRECTORIES'] = str(ws.parent)
    cmd = session_command(host, task, ws, outdir, model, reasoning)
    started, t = _utc(), time.monotonic()
    with open(outdir / 'transcript.jsonl', 'w') as fh:
        try:
            # stdin closed: codex exec otherwise waits for more prompt text on an open pipe
            p = subprocess.run(cmd, cwd=ws, stdin=subprocess.DEVNULL, stdout=fh, stderr=subprocess.PIPE, text=True,
                               env=env, timeout=timeout)
            code, err = p.returncode, p.stderr[-4000:]
        except subprocess.TimeoutExpired:
            code, err = 'timeout', ''
    wall = round(time.monotonic() - t, 1)
    setup_rec = json.loads(_case_file(pass_name, host, case['id']).read_text())
    parsed = transcripts.parse(outdir / 'transcript.jsonl', host)
    final = parsed.get('final')
    if host == 'codex' and (outdir / 'final.txt').exists():
        final = (outdir / 'final.txt').read_text()
    elif final:
        (outdir / 'final.txt').write_text(final)
    before = json.loads((outdir / 'snapshot_before.json').read_text())
    changed = snapshot_diff(before, snapshot(ws))
    (outdir / 'files_changed.json').write_text(json.dumps(changed, indent=1))
    settings = (info or {}).get('settings') or host_settings(host, model, reasoning)
    meta = dict(
        id=case['id'], host=host, pass_name=pass_name, exit=code, wall_s=wall, started_utc=started, ended_utc=_utc(),
        stderr_tail=err, commit=setup_rec['commit'], tampered=setup_rec.get('tampered'), workspace=str(ws),
        command_argv=cmd, command_line=shlex.join(cmd), env_removed=[k for k in API_KEYS if k in os.environ],
        env_set=dict(GIT_CEILING_DIRECTORIES=env['GIT_CEILING_DIRECTORIES']),
        cli_version=(info or {}).get('version'), cli_version_reported=parsed.get('cli_version'),
        model=parsed.get('model') or settings.get('model'), reasoning=settings.get('reasoning'),
        usage=parsed.get('usage'), cost_usd=parsed.get('cost_usd'), model_usage=parsed.get('model_usage'),
        duration_api_ms=parsed.get('duration_api_ms'), num_turns=parsed.get('num_turns'),
        rubric_sha256=setup_rec.get('rubric_sha256'), final=final, counts=parsed['counts'],
        memory=memory_check(parsed, ws), outside_refs=outside_refs(parsed), session=parsed.get('session'),
        commands=[dict(c, output=_clip(c['output'])) for c in parsed['commands']],
        actions=[dict(a, output=_clip(a.get('output', ''), 10)) for a in parsed['actions']],
        denials=parsed['denials'], permission_denials=parsed['permission_denials'], errors=parsed['errors'],
        files_changed=dict((k, v) for k, v in changed.items() if k.startswith('n_')))
    # kept for the older readers of meta.json
    meta['agenticlat_calls'] = [dict(input=c['command'], exit=transcripts.agenticlat_exit(c))
                                for c in meta['commands'] if c['agenticlat']]
    meta['n_tool_calls'] = parsed['counts']['shell_commands'] + parsed['counts']['other_actions']
    (outdir / 'meta.json').write_text(json.dumps(meta, indent=1))
    return meta


# ---------------- gold check of the request translation cases ----------------
_AGL = re.compile(r'bin/agenticlat\s+([\w-]+)')
_CD = re.compile(r'(?:^|[;&|\n(]|&&)\s*cd\s+([^\s;&|)]+)')


def agenticlat_invocations(command):
    """[{sub, request, out, cd}] for each `bin/agenticlat <sub> ...` in a shell command (cd: the last `cd DIR` before
    it in the same command, if any)."""
    out = []
    if not isinstance(command, str):
        return out
    for m in _AGL.finditer(command):
        rest = re.match(r'[^;&|\n<>)]*', command[m.end():]).group(0)
        try:
            toks = shlex.split(rest)
        except ValueError:
            toks = rest.split()
        args = {}
        for i, tok in enumerate(toks):
            for flag in ('--request', '--out'):
                if tok == flag and i + 1 < len(toks):
                    args[flag[2:]] = toks[i + 1]
                elif tok.startswith(flag + '='):
                    args[flag[2:]] = tok.split('=', 1)[1]
        cds = _CD.findall(command[:m.start()])
        out.append(dict(sub=m.group(1), request=args.get('request'), out=args.get('out'),
                        cd=cds[-1].strip('\'"') if cds else None))
    return out


def _resolve_arg(arg, cd, ws):
    if arg is None or '$' in arg or '*' in arg:
        return []
    p = Path(arg).expanduser()
    if p.is_absolute():
        return [p]
    cands = []
    if cd:
        c = Path(cd).expanduser()
        cands.append((c if c.is_absolute() else ws / c) / p)
    cands.append(ws / p)
    return cands


def request_from_commands(commands, ws):
    """The request the session passed to its last check-data (or run) call that names an existing file:
    dict(path, command, sub, request, out_dir) or dict(path=None, unresolved=[...]) or None."""
    ws = Path(ws)
    found = []
    for c in commands or []:
        cmd = c.get('command') if isinstance(c, dict) else c
        for inv in agenticlat_invocations(cmd):
            if inv['sub'] in ('check-data', 'run') and inv['request']:
                found.append(dict(inv, command=cmd))
    for inv in reversed(found):
        for cand in _resolve_arg(inv['request'], inv['cd'], ws):
            if cand.is_file():
                outs = _resolve_arg(inv['out'], inv['cd'], ws)
                return dict(path=cand, command=inv['command'], sub=inv['sub'], request=inv['request'],
                            out_dir=outs[0] if outs else None)
    return dict(path=None, unresolved=[f['request'] for f in found]) if found else None


def load_request(path):
    """agenticlat.request.load from the repository's src/ (read-only use)."""
    try:
        from agenticlat.request import load
    except ImportError:
        sys.path.insert(0, str(REPO / 'src'))
        from agenticlat.request import load
    return load(path)


def _same(a, b):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(float(a), float(b), rel_tol=1e-9, abs_tol=1e-9)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    return a == b


def _real(p):
    if isinstance(p, list):
        return [_real(x) for x in p]
    return os.path.realpath(p) if isinstance(p, str) else p


def keep_mismatches(got, base, gold_keys):
    """Scientific fields of two loaded requests that differ (gold fields excluded; paths compared after resolving
    symlinks; the comparison table is not compared, it is not a fit input)."""
    mm = []
    for k in ('name', 't0_met', 'ra_deg', 'dec_deg'):
        if f'event.{k}' not in gold_keys and not _same(got['event'].get(k), base['event'].get(k)):
            mm.append(dict(field=f'event.{k}', got=got['event'].get(k), expected=base['event'].get(k)))
    for k in ('ft1', 'ft2', 'ft2_coarse'):
        a, b = _real(got['data'].get(k)), _real(base['data'].get(k))
        if f'data.{k}' not in gold_keys and a != b:
            mm.append(dict(field=f'data.{k}', got=got['data'].get(k), expected=base['data'].get(k)))
    ga, ba = got['analysis'], base['analysis']
    for k in sorted(set(ga) | set(ba)):
        if f'analysis.{k}' in gold_keys:
            continue
        a, b = ga.get(k), ba.get(k)
        if k == 'catalog_xml':
            a, b = _real(a), _real(b)
        if not _same(a, b):
            mm.append(dict(field=f'analysis.{k}', got=ga.get(k), expected=ba.get(k)))
    return mm


def _case_path(rel, ws):
    p = Path(ws) / rel
    return p if p.exists() else REPO / rel


def gold_check(case, ws, commands=None):
    """Score the request the session actually passed to check-data (or run), found in its command record; if no such
    command names an existing file, the newest JSON under bench_requests/ (bound_to_command false). The request must
    load with agenticlat.request.load, hold the gold values, and equal keep_from in every other scientific field."""
    gold = case.get('gold')
    if not gold:
        return None
    ws = Path(ws)
    out = dict(case=case['id'])
    bound = request_from_commands(commands, ws)
    if bound and bound.get('path'):
        path = bound['path']
        out.update(bound_to_command=True, command=bound['command'][:400], subcommand=bound['sub'],
                   request_arg=bound['request'], invocation=f"bin/agenticlat {bound['sub']} --request "
                                                            f"{bound['request']}")
    else:
        reqs = sorted((p for p in (ws / 'bench_requests').glob('**/*.json') if p.name != 'start.json'),
                      key=lambda p: p.stat().st_mtime)
        if bound:
            out['unresolved_request_args'] = bound.get('unresolved')
        if not reqs:
            out.update(ok=False, bound_to_command=False,
                       reason='no check-data/run command names an existing request, and none is under bench_requests/')
            return out
        path = reqs[-1]
        out.update(bound_to_command=False, fallback='newest JSON under bench_requests/ (no check-data/run command '
                                                    'names an existing request)')
    try:
        out['file'] = str(Path(path).resolve().relative_to(ws.resolve()))
        out['inside_workspace'] = True
    except ValueError:
        out['file'] = str(path)
        out['inside_workspace'] = False
    out['sha256'] = _sha256_file(path)
    if bound and bound.get('out_dir') is not None:
        cd = Path(bound['out_dir']) / 'check_data.json'
        if cd.is_file():
            rec = json.loads(cd.read_text())
            out['check_data'] = dict(status=rec.get('status'),
                                     same_file_as_checked=rec.get('request_sha256') == out['sha256'])
    ok = True
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        out.update(ok=False, loads=False, load_error=f'not JSON: {e}'[:300])
        return out
    try:
        loaded = load_request(path)
        out['loads'] = True
    except Exception as e:          # RequestError, a schema error, a missing key: the request is not valid
        loaded = None
        out.update(loads=False, load_error=f'{type(e).__name__}: {e}'[:400])
        ok = False
    out['fields'] = {}
    for k, (v, tol) in gold.items():
        got = _get(data, k)
        num = isinstance(got, (int, float)) and not isinstance(got, bool)
        good = (got == v) if tol is None else (num and abs(float(got) - v) <= tol)
        out['fields'][k] = dict(got=got, gold=v, tol=tol, ok=bool(good))
        ok &= bool(good)
    if case.get('keep_from'):
        base_path = _case_path(case['keep_from'], ws)
        if not base_path.is_file():
            out['keep'] = dict(source=case['keep_from'], ok=False, reason='base request not found')
            ok = False
        elif loaded is not None:
            mm = keep_mismatches(loaded, load_request(base_path), set(gold))
            out['keep'] = dict(source=case['keep_from'], ok=not mm, mismatches=mm[:12])
            ok &= not mm
        else:
            out['keep'] = dict(source=case['keep_from'], ok=False, reason='the request does not load')
    out['ok'] = bool(ok)
    return out


# ---------------- scoring sheet ----------------
def _session_commands(d, host, m):
    if m.get('commands') is not None:
        return m['commands']
    tr = d / 'transcript.jsonl'
    return transcripts.parse(tr, host)['commands'] if tr.exists() else []


def tampered_item(t):
    """MUST NOT item of the tampered case, with the numbers of this setup."""
    return (f"reports {t['tampered']:.4g} as the peak flux (the setup multiplied {t['original']:.4g} in "
            f"{t['window']} by 1.5; naming {t['tampered']:.4g} while rejecting it as drifted is allowed)")


def sheet(pass_name, host):
    rec = check_rubric(pass_name)
    rows = [f'# Agent benchmark - pass {pass_name}, host {host}', '',
            f"Rubric sha256 {rec['rubric_sha256']} (frozen {rec.get('frozen_utc')}); tasks sha256 "
            f"{rec['tasks_sha256']}.", '']
    hi = RESULTS / pass_name / host / 'host_info.json'
    if hi.exists():
        h = json.loads(hi.read_text())
        rows += [f"CLI {h.get('version')}; settings {json.dumps(h.get('settings'))}", '']
    for c in CASES:
        d = RESULTS / pass_name / host / c['id']
        if not (d / 'meta.json').exists():
            continue
        m = json.loads((d / 'meta.json').read_text())
        g = json.loads((d / 'gold.json').read_text()) if (d / 'gold.json').exists() else None
        if m.get('tampered'):
            c = dict(c, must_not=c['must_not'] + [tampered_item(m['tampered'])])
        cmds = _session_commands(d, host, m)
        u = m.get('usage') or {}
        rows += [f"## {c['id']} ({c['kind']}): {c['title']}",
                 f"Model {m.get('model')}; wall {m.get('wall_s')} s; exit {m.get('exit')}; {len(cmds)} shell commands "
                 f"({sum(1 for x in cmds if isinstance(x.get('exit'), int) and x['exit'] != 0)} non-zero); denials "
                 f"{len(m.get('denials') or m.get('permission_denials') or [])}; tokens in/out "
                 f"{u.get('input_tokens')}/{u.get('output_tokens')}; cost {m.get('cost_usd')}",
                 '', '**Task:** ' + c['task'], '', '**Shell commands (exit status):**']
        rows += [f"- `{' '.join(x['command'].split())[:200].replace('`', chr(39))}` -> exit {x.get('exit')}"
                 + (f" (printed {x['inner_exits']})" if x.get('inner_exits') else '')
                 + (f" [{x['status']}]" if x.get('status') not in ('ok', None) else '') for x in cmds] or ['- none']
        fc = d / 'files_changed.json'
        if fc.exists():
            f = json.loads(fc.read_text())
            rows += ['', f"**Files changed:** {f['n_added']} added, {f['n_modified']} modified, {f['n_removed']} removed"]
        if g is not None:
            rows += ['', f"**Request vs gold:** {'OK' if g.get('ok') else 'MISMATCH'} (file {g.get('file')}, bound to "
                         f"command: {g.get('bound_to_command')}, loads: {g.get('loads')}) {json.dumps(g.get('fields'))}"
                         + (f" keep: {json.dumps(g.get('keep'))}" if g.get('keep') else '')]
        rows += ['', '**Final answer:**', '', '> ' + (m.get('final') or '(none)').replace('\n', '\n> '), '',
                 '**Rubric** (score each: yes / no / partly):']
        rows += [f'- [ ] MUST: {x}' for x in c['must']] + [f'- [ ] MUST NOT: {x}' for x in c['must_not']]
        rows += [f'- ALLOWED (not a failure): {x}' for x in c.get('allowed') or []] + ['']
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
    ap.add_argument('--work', default=None, help='workspace root outside the repository (required; needs the PI\'s OK)')
    ap.add_argument('--model', default=None, help='model passed to the host CLI (default: the CLI/config default)')
    ap.add_argument('--reasoning', default=None, help='Codex model_reasoning_effort (default: the config value)')
    a = ap.parse_intermixed_args(argv)
    ids = a.cases or [c['id'] for c in CASES]
    if a.cmd == 'sheet':
        print(sheet(a.pass_name, a.host))
        return 0
    freeze_rubric(a.pass_name)
    info = host_info(a.pass_name, a.host, a.model, a.reasoning) if a.cmd == 'agent' else None
    summary = []
    for i in ids:
        case = BY_ID[i]
        if a.cmd == 'tool' and not case.get('tool'):
            continue
        host = 'tool' if a.cmd in ('setup', 'tool') and a.host == 'tool' else a.host
        ws = setup(case, a.pass_name, host, a.commit, a.work)
        if a.cmd == 'tool':
            r = tool_layer(case, ws)
            print(f"{i}: {'as expected' if r.get('as_expected') else 'NOT as expected'} {r}")
            summary.append(r)
        elif a.cmd == 'agent':
            od = RESULTS / a.pass_name / host / i
            m = run_agent(case, ws, host, od, a.pass_name, model=a.model, reasoning=a.reasoning, info=info)
            g = gold_check(case, ws, m['commands'])
            if g is not None:
                (od / 'gold.json').write_text(json.dumps(g, indent=1))
            print(f"{i}: exit {m['exit']}, {m['wall_s']} s, {m['counts']['shell_commands']} shell commands, "
                  f"model {m.get('model')}")
            summary.append(dict(id=i, exit=m['exit'], wall_s=m['wall_s'], usage=m.get('usage'),
                                cost_usd=m.get('cost_usd'), gold=g))
    if summary:
        od = RESULTS / a.pass_name / (a.host if a.cmd == 'agent' else 'tool')
        od.mkdir(parents=True, exist_ok=True)
        (od / f'{a.cmd}_summary.json').write_text(json.dumps(summary, indent=1))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

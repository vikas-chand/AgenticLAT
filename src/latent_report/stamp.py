"""The independent stamp: its brief, the verifier call, and the validation of the stamp record.

The verifier (Codex, a different AI platform from the producer) works in <report>/stamp/round<N>/ and writes
stamp.json, STAMP.md and claim_coverage.json with its own scripts. This module never judges a claim. It checks that
the stamp record is complete and bound to the bytes on disk:

  schema and counts     every claim has the fields, ids run C001.., kinds and verdicts are from the allowed sets,
                        summary counts equal the claims, verdict STAMPED iff no FAIL, STAMP.md's first line agrees
  binding               verified_files covers the unstamped text, the record, the draft PDF and every figure, and
                        each sha256 equals the file now; inputs_used hashes equal the files now
  locations             every text location is a valid line range whose source_excerpt equals those lines
  coverage              every content line of the unstamped text lies inside at least one claim's location
  independence          no script in the round folder imports latent_report or agenticlat
  confinement           no file of the run folder outside the round folder changed during the call
"""
import ast
import json
import re
import shutil
import subprocess
from pathlib import Path

from .util import REPO, sha256, utc_now, write_json

KINDS = {'NUMBER', 'QUOTE', 'INPUT', 'INTERPRETATION', 'FIGURE', 'PROVENANCE'}
VERDICTS = {'PASS', 'PASS-WITH-NOTE', 'FAIL'}
CLAIM_FIELDS = {'id', 'location', 'text', 'value_in_report', 'kind', 'independent_method', 'recomputed', 'verdict',
                'note'}
BANNED_IMPORTS = {'latent_report', 'agenticlat'}
TEMPLATE = REPO / 'skills' / 'latent-report' / 'BRIEF_STAMP.md'
MARKUP_ONLY = re.compile(r'^\s*(\\(begin|end)\{[^}]*\}(\{[^}]*\})*|\\(toprule|midrule|bottomrule|endfirsthead|endhead|'
                         r'endfoot|endlastfoot|centering|clearpage|tableofcontents|appendix|thispagestyle\{plain\}|'
                         r'noindent|small|footnotesize|scriptsize|item)\s*(\\\\)?|\{\\(small|footnotesize|scriptsize)'
                         r'[^}]*|\}+|\}\}|%.*|\\multicolumn\{\d+\}\{[lr]\}\{\\footnotesize\\itshape (Table~\\thetable\{\} '
                         r'\(continued\)|continued)\}\\\\|\\midrule\\multicolumn\{\d+\}\{r\}\{\\footnotesize\\itshape '
                         r'continued\}\\\\)\s*$')


def content_lines(tex_text):
    """1-based numbers of the lines of the document body that carry content (text or numbers), not markup alone."""
    lines = tex_text.split('\n')
    start = next((i for i, l in enumerate(lines) if l.strip() == r'\begin{document}'), 0)
    out = []
    for i, line in enumerate(lines[start + 1:], start + 2):
        s = line.strip()
        if not s or s.startswith('%') or MARKUP_ONLY.match(s):
            continue
        if not re.search(r'[A-Za-z0-9]', re.sub(r'\\[A-Za-z]+', '', s)):
            continue
        out.append(i)
    return out


def rounds(paths):
    d = paths.out / 'stamp'
    return sorted((int(p.name[5:]), p) for p in d.glob('round*') if p.name[5:].isdigit()) if d.is_dir() else []


def latest_round(paths):
    r = rounds(paths)
    return r[-1] if r else (None, None)


def stamped_files(paths, rec):
    """The files the stamp must bind: unstamped text, record, draft PDF and every figure PDF shown."""
    from .cli import stem_of
    stem = stem_of(rec['event'])
    files = [paths.out / f'{stem}.unstamped.tex', paths.out / f'{stem}.json', paths.out / f'{stem}_DRAFT.pdf']
    for extra in ('lessons_catalogue_snapshot.md', 'build_environment.json'):
        if (paths.out / extra).is_file():
            files.append(paths.out / extra)
    for p in rec['parts']:
        for f in p['figures']:
            files.append(paths.run / f['file'] if f['made_by'].startswith('run') else paths.out / f['file'])
    return files


def snapshot(root, exclude):
    """{relative path: [size, mtime_ns]} of every file under root except those under `exclude`."""
    out = {}
    for p in Path(root).rglob('*'):
        if p.is_file() and Path(exclude) not in p.parents:
            st = p.stat()
            out[str(p.relative_to(root))] = [st.st_size, st.st_mtime_ns]
    return out


def fill_brief(paths, rec, round_dir, n, producer):
    from .cli import stem_of
    stem = stem_of(rec['event'])
    figs = []
    for p in rec['parts']:
        for f in p['figures']:
            path = paths.run / f['file'] if f['made_by'].startswith('run') else paths.out / f['file']
            figs.append(f'  - `{path}` ({f["made_by"]}; PNG twin beside it)')
    benv = paths.out / 'build_environment.json'
    if benv.is_file():
        figs.append(f'- The build environment (versions and time) the provenance names (bind it in `verified_files`):\n'
                    f'  - `{benv}`')
    snap = paths.out / 'lessons_catalogue_snapshot.md'
    if snap.is_file():
        figs.append(f'- The lessons catalogue as it was when the report was built (bind it in `verified_files`):\n'
                    f'  - `{snap}`')
    prev = ''
    if n > 1:
        prev_dir = paths.out / 'stamp' / f'round{n - 1}'
        prev = (f'\n## Previous round\nRound {n - 1} is in `{prev_dir}`. Its FAILs were answered by the producer in the '
                f'new text. Re-derive everything again from the primitives (do not copy verdicts), and for each FAIL '
                f'of round {n - 1} say in `STAMP.md` whether it is RESOLVED.\n')
    fields = {
        'PRODUCER': producer, 'ROUND_DIR': str(round_dir), 'RUN': str(paths.run), 'EVENT': rec['event'],
        'UNSTAMPED_TEX': str(paths.out / f'{stem}.unstamped.tex'), 'UNSTAMPED_NAME': f'{stem}.unstamped.tex',
        'RECORD_JSON': str(paths.out / f'{stem}.json'), 'DRAFT_PDF': str(paths.out / f'{stem}_DRAFT.pdf'),
        'FIGURES': '\n'.join(figs), 'PART_LINES': str(round_dir / 'part_lines.json'),
        'CONTENT_LINES': str(round_dir / 'content_lines.json'), 'PREVIOUS_ROUND': prev,
    }
    text = re.sub(r'\nTemplate\..*?\n\n', '\n', TEMPLATE.read_text(), count=1, flags=re.S)
    for k, v in fields.items():
        text = text.replace('{{' + k + '}}', v)
    left = re.findall(r'\{\{[A-Z_]+\}\}', text)
    if left:
        raise RuntimeError(f'brief template fields not filled: {left}')
    return text


def codex_identity():
    """(codex --version, configured model, configured effort) as the verifier platform reports them."""
    try:
        ver = subprocess.run(['codex', '--version'], capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None, None, None
    model = effort = None
    cfg = Path.home() / '.codex' / 'config.toml'
    if cfg.is_file():
        for line in cfg.read_text().splitlines():
            m = re.match(r'^\s*model\s*=\s*"([^"]+)"', line)
            if m and model is None:
                model = m.group(1)
            m = re.match(r'^\s*model_reasoning_effort\s*=\s*"([^"]+)"', line)
            if m and effort is None:
                effort = m.group(1)
    return ver, model, effort


PRODUCER = 'report-part-generator (Claude Opus 5.5)'


def prepare_round(paths, producer=PRODUCER):
    """Make stamp/round<N>/ with the filled brief, part_lines.json, content_lines.json and input_manifest.json."""
    from .cli import stem_of
    rec = json.loads((paths.out / 'record_data.json').read_text())
    stem = stem_of(rec['event'])
    rec = json.loads((paths.out / f'{stem}.json').read_text())
    n = (latest_round(paths)[0] or 0) + 1
    rd = paths.out / 'stamp' / f'round{n}'
    rd.mkdir(parents=True, exist_ok=False)
    tex_text = (paths.out / f'{stem}.unstamped.tex').read_text()
    shutil.copy(paths.out / 'part_lines.json', rd / 'part_lines.json')
    write_json(rd / 'content_lines.json', content_lines(tex_text))
    write_json(rd / 'input_manifest.json', {str(f): sha256(f) for f in stamped_files(paths, rec)})
    brief = fill_brief(paths, rec, rd, n, producer)
    (rd / 'BRIEF_STAMP.md').write_text(brief)
    return n, rd, rec


GEMINI_MODEL = 'gemini-4-hydrogen-high'
LIMIT = re.compile(r"(You.ve hit your usage limit[^\n]*|[^\n]*(?:quota reached|RESOURCE_EXHAUSTED)[^\n]*)")


def verifier_call(verifier, rd, prompt, model=None):
    """(command, stdin, identity) of the verifier platform's non-interactive call, or (None, reason, None)."""
    if verifier == 'codex':
        if shutil.which('codex') is None:
            return None, 'codex is not installed', None
        ver, cfg_model, effort = codex_identity()
        cmd = ['codex', 'exec', '--sandbox', 'workspace-write', '-C', str(rd), '--skip-git-repo-check',
               '-c', 'sandbox_workspace_write.network_access=false', '-o', str(rd / 'last_message.txt'), '-']
        return cmd, prompt, dict(verifier='codex', codex_version=ver, model=cfg_model, reasoning_effort=effort,
                                 sandbox='workspace-write confined to the round folder, network off')
    if verifier == 'gemini':
        model = model or GEMINI_MODEL
        if not model.startswith('gemini'):                # AGy also serves Claude, the producer's platform
            return None, f'the model {model!r} is not a Gemini model; AGy also serves the producer\'s platform', None
        if shutil.which('agy') is None:
            return None, 'agy is not installed', None
        cmd = ['agy', '-p', prompt, '--model', model, '--mode', 'auto', '--sandbox', '--print-timeout', '0',
               '--add-dir', str(rd), '--add-dir', str(REPO)]
        return cmd, None, dict(verifier='gemini', model=model, reasoning_effort=model.rsplit('-', 1)[-1],
                               sandbox='agy --sandbox; writes outside the round folder are detected by a before/after '
                                       'snapshot of the run folder; the network is forbidden by the brief, not by the sandbox')
    return None, f'unknown verifier {verifier!r}', None


def run_verifier(paths, verifier='codex', model=None, timeout_s=6 * 3600):
    """Send the brief to the verifier platform (Codex, or Gemini through AGy) and record the call."""
    cmd, why, _ = verifier_call(verifier, Path('.'), '', model)
    if cmd is None:
        print(f'stamp: REFUSED: {why}; the report stays unstamped. Do not stamp with the producer\'s platform.')
        return 2
    n, rd, rec = prepare_round(paths)
    vdir = paths.out / 'verification'
    vdir.mkdir(exist_ok=True)
    prompt = (rd / 'BRIEF_STAMP.md').read_text()
    (vdir / f'round{n}_prompt.md').write_text(prompt)
    before = snapshot(paths.run, rd)                      # taken after our own writes, right before the call
    cmd, stdin, who = verifier_call(verifier, rd, prompt, model)
    log_name = f'{verifier}_stdout.log'
    started = utc_now().isoformat()
    print(f'stamp: round {n}: {verifier} (model {who["model"]}, effort {who["reasoning_effort"]}) working in {rd}')
    with open(rd / log_name, 'w') as so:
        try:
            r = subprocess.run(cmd, **({'input': stdin} if stdin is not None else {'stdin': subprocess.DEVNULL}), stdout=so,
                               stderr=subprocess.STDOUT, text=True, timeout=timeout_s, cwd=rd)
            code = r.returncode
        except subprocess.TimeoutExpired:
            code = 'timeout'
    after = snapshot(paths.run, rd)
    changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
    meta = {'round': n, 'command': ['<the brief>' if c == prompt else c for c in cmd], **who,
            'started_utc': started, 'finished_utc': utc_now().isoformat(), 'exit_code': code,
            'prompt': f'round{n}_prompt.md', 'stdout': f'round{n}_stdout.log',
            'last_message': f'round{n}_last_message.txt', 'files_changed_outside_round': changed}
    shutil.copy(rd / log_name, vdir / f'round{n}_stdout.log')
    if (rd / 'last_message.txt').exists():
        shutil.copy(rd / 'last_message.txt', vdir / f'round{n}_last_message.txt')
    write_json(vdir / f'round{n}_call.json', meta)
    log = (rd / log_name).read_text(errors='replace')
    limit = LIMIT.search(log) if not (rd / 'stamp.json').exists() else None
    if changed:
        print(f'stamp: REFUSED: files outside the round folder changed during the call: {changed[:5]}')
        return 1
    if limit or not (rd / 'stamp.json').exists():
        why = limit.group(1) if limit else f'{verifier} wrote no stamp.json (exit {code})'
        meta['verifier_unavailable'] = why
        write_json(vdir / f'round{n}_call.json', meta)
        print(f'stamp: the verifier is UNAVAILABLE: {why}\nstamp: the report stays an UNSTAMPED DRAFT; it is never '
              f'signed by the producer\'s platform. Rerun --stage stamp when the verifier is available.')
        return 3
    if code != 0:
        print(f'stamp: {verifier} exited {code}; see {vdir / f"round{n}_stdout.log"}')
        return 1
    return 0


# ------------------------------------------------------------------------------------------------ validation
def _resolve(path, run_root, local_map=None):
    """The local file behind a key of the stamp: an external round's package path (package_local_map.json), an
    absolute path, or a path relative to the run folder."""
    if local_map and str(path) in local_map:
        return Path(local_map[str(path)])
    p = Path(path)
    return p if p.is_absolute() else Path(run_root) / p


def validate_round(paths, n=None):
    """Problems with a stamp round ([] = valid) and the stamp's summary. Checks form and binding, never verdicts."""
    from .cli import stem_of
    if n is None:
        n, rd = latest_round(paths)
    else:
        rd = paths.out / 'stamp' / f'round{n}'
    if rd is None or not rd.is_dir():
        return [f'no stamp round {n}'], None, None
    bad = []
    try:
        s = json.loads((rd / 'stamp.json').read_text())
    except (OSError, ValueError) as exc:
        return [f'stamp.json unreadable: {exc}'], None, rd
    rec = json.loads((paths.out / 'record_data.json').read_text())
    stem = stem_of(rec['event'])
    rec = json.loads((paths.out / f'{stem}.json').read_text())
    tex_name = f'{stem}.unstamped.tex'
    tex_lines = (paths.out / tex_name).read_text().split('\n')
    for k in ('stamp_version', 'stamper', 'started_utc', 'finished_utc', 'verified_files', 'inputs_used', 'claims',
              'summary', 'verdict'):
        if k not in s:
            bad.append(f'stamp.json has no {k}')
    if bad:
        return bad, None, rd
    if s['stamp_version'] != 1:
        bad.append(f'stamp_version {s["stamp_version"]!r} is not 1')
    claims = s['claims']
    for i, c in enumerate(claims, 1):
        miss = CLAIM_FIELDS - set(c)
        if miss:
            bad.append(f'claim {i}: missing {sorted(miss)}')
            continue
        if c['id'] != f'C{i:03d}' and c['id'] != f'C{i:04d}':
            bad.append(f'claim {i}: id {c["id"]!r} is not C{i:03d}')
        if c['kind'] not in KINDS:
            bad.append(f'{c["id"]}: kind {c["kind"]!r}')
        if c['verdict'] not in VERDICTS:
            bad.append(f'{c["id"]}: verdict {c["verdict"]!r}')
        if not str(c['independent_method']).strip():
            bad.append(f'{c["id"]}: no independent_method')
    counts = {'n_claims': len(claims), 'n_pass': sum(c.get('verdict') == 'PASS' for c in claims),
              'n_pass_with_note': sum(c.get('verdict') == 'PASS-WITH-NOTE' for c in claims),
              'n_fail': sum(c.get('verdict') == 'FAIL' for c in claims)}
    if {k: s['summary'].get(k) for k in counts} != counts:
        bad.append(f'summary {s["summary"]} does not equal the claims {counts}')
    want = 'STAMPED' if counts['n_fail'] == 0 else 'REFUSED'
    if s['verdict'] != want:
        bad.append(f'verdict {s["verdict"]!r} with {counts["n_fail"]} FAIL (must be {want})')
    try:
        first = (rd / 'STAMP.md').read_text().split('\n', 1)[0]
    except OSError:
        first = None
    line = (f'STAMP: {s["verdict"]}; {counts["n_claims"]} claims, {counts["n_pass"]} pass, '
            f'{counts["n_pass_with_note"]} pass-with-note, {counts["n_fail"]} fail')
    if first != line:
        bad.append(f'STAMP.md first line is {first!r}, not {line!r}')
    # binding (an external round keys its files by the package paths of its manifest)
    lm_file = rd / 'package_local_map.json'
    local_map = json.loads(lm_file.read_text()) if lm_file.is_file() else None
    vf = {str(_resolve(p, paths.run, local_map).resolve()): h for p, h in s['verified_files'].items()}
    for f in stamped_files(paths, rec):
        key = str(Path(f).resolve())
        if key not in vf:
            bad.append(f'verified_files does not cover {f}')
        elif vf[key] != sha256(f):
            bad.append(f'verified_files sha256 of {f} is not the file now (it changed since the stamp)')
    for p, h in s['inputs_used'].items():
        f = _resolve(p, paths.run, local_map)
        if not f.is_file():
            bad.append(f'inputs_used {p} does not exist')
        elif sha256(f) != h:
            bad.append(f'inputs_used sha256 of {p} is not the file now')
    # locations and coverage
    covered = set()
    for c in claims:
        loc = str(c.get('location', ''))
        if loc.startswith(tex_name + ':'):
            rng = loc.rsplit(':', 1)[1]
            try:
                a, b = (int(x) for x in (rng.split('-') + [rng])[:2])
            except ValueError:
                bad.append(f'{c.get("id")}: location {loc!r} is not <file>:<line>[-<line>]')
                continue
            if not 1 <= a <= b <= len(tex_lines):
                bad.append(f'{c.get("id")}: location {loc!r} outside the text (1..{len(tex_lines)})')
                continue
            exc = c.get('source_excerpt')
            if exc is not None and exc != '\n'.join(tex_lines[a - 1:b]):
                bad.append(f'{c.get("id")}: source_excerpt is not the text of {loc}')
            covered.update(range(a, b + 1))
    need = content_lines('\n'.join(tex_lines))
    unc = [x for x in need if x not in covered]
    if unc:
        bad.append(f'{len(unc)} content line(s) of the text are covered by no claim, first {unc[:10]}')
    # independence
    for f in rd.glob('*.py'):
        try:
            tree = ast.parse(f.read_text())
        except SyntaxError as exc:
            bad.append(f'{f.name}: does not parse ({exc})')
            continue
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or '']
            for nm in names:
                if nm.split('.')[0] in BANNED_IMPORTS:
                    bad.append(f'{f.name} imports {nm}: the verifier must not use the producer\'s code')
    call = paths.out / 'verification' / f'round{n}_call.json'
    if call.is_file():
        meta = json.loads(call.read_text())
        if meta.get('files_changed_outside_round'):
            bad.append(f'the call changed files outside the round folder: {meta["files_changed_outside_round"][:5]}')
    return bad, counts, rd


def per_part(stamp, part_lines, tex_name):
    """{part: {n_claims, n_pass, n_pass_with_note, n_fail}} from the claims' text locations (first line decides)."""
    out = {k: {'n_claims': 0, 'n_pass': 0, 'n_pass_with_note': 0, 'n_fail': 0} for k in part_lines}
    out['record and other'] = {'n_claims': 0, 'n_pass': 0, 'n_pass_with_note': 0, 'n_fail': 0}
    key = {'PASS': 'n_pass', 'PASS-WITH-NOTE': 'n_pass_with_note', 'FAIL': 'n_fail'}
    for c in stamp['claims']:
        loc = str(c.get('location', ''))
        part = 'record and other'
        if loc.startswith(tex_name + ':'):
            try:
                a = int(loc.rsplit(':', 1)[1].split('-')[0])
            except ValueError:
                a = None
            if a is not None:
                part = next((k for k, (x, y) in part_lines.items() if x <= a <= y), part)
        out[part]['n_claims'] += 1
        out[part][key.get(c.get('verdict'), 'n_fail')] += 1
    return {k: v for k, v in out.items() if v['n_claims'] or k != 'record and other'}


def stage_validate(paths, n=None):
    bad, counts, rd = validate_round(paths, n)
    if rd is None:
        print('validate: no stamp round to validate')
        return 2
    write_json(rd / 'validation.json', {'validated_utc': utc_now().isoformat(), 'valid': not bad, 'problems': bad,
                                        'summary': counts})
    if bad:
        print(f'validate: the stamp in {rd} is NOT valid ({len(bad)} problem(s)):')
        for b in bad[:30]:
            print('  ' + b)
        return 1
    print(f'validate: {rd.name} valid: {counts["n_claims"]} claims, {counts["n_pass"]} PASS, '
          f'{counts["n_pass_with_note"]} PASS-WITH-NOTE, {counts["n_fail"]} FAIL')
    return 0

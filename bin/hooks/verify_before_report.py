#!/usr/bin/env python3
"""Claude Code Stop hook: no numbers from a run folder without `verify` (PI decision 4 Dec 2026).

A number read from a run folder is only as good as the folder: a product may have been edited or the run may be
incomplete, and `bin/agenticlat verify` is the check. AGENTS.md asks for it; this hook enforces it for Claude Code
(Codex has no hooks and keeps the AGENTS.md rule).

When the session is about to stop, the hook reads its transcript. If the session read results from a run folder
(summary.json, report/, fits/ of a folder that holds a summary.json) that it neither made itself (`run --out`) nor
checked with `bin/agenticlat verify --out <folder>`, and its last message quotes a number, the hook exits 2 with the
reason on stderr: Claude Code sends that back to the session. It blocks once; if the session stops again without
verifying (stop_hook_active), it lets it stop and shows the user a warning. Standard library only.
"""
import json
import os
import re
import shlex
import sys
from pathlib import Path

TAIL_BYTES = 30_000_000            # long developer sessions: only the recent part of the transcript is read
RESULT_PARTS = ('summary.json', 'report', 'fits')
NUMBER = re.compile(r'(?<![\w.])[-+]?\d+\.\d+(?:[eE][-+]?\d+)?|\b\d+(?:\.\d+)?[eE][-+]?\d+\b')


def _events(path):
    p = Path(path)
    if not p.is_file():
        return
    size = p.stat().st_size
    with p.open('rb') as fh:
        if size > TAIL_BYTES:
            fh.seek(size - TAIL_BYTES)
            fh.readline()
        for raw in fh:
            try:
                yield json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                continue


def _blocks(ev):
    msg = ev.get('message') if isinstance(ev, dict) else None
    content = msg.get('content') if isinstance(msg, dict) else None
    return content if isinstance(content, list) else []


def _run_folder(path, cwd):
    """The run folder behind a result path, or None: the parent of summary.json/report/fits, if it holds a
    summary.json (so ordinary report/ or fits/ folders elsewhere do not count)."""
    p = Path(path)
    if not p.is_absolute():
        p = Path(cwd) / p
    parts = p.parts
    for i in range(len(parts) - 1, 0, -1):
        if parts[i] in RESULT_PARTS:
            folder = Path(*parts[:i])
            if (folder / 'summary.json').is_file():
                return str(folder.resolve())
            return None
    return None


def _paths_in(command):
    try:
        toks = shlex.split(command, posix=True)
    except ValueError:
        toks = command.split()
    return [t for t in toks if any(part in t for part in RESULT_PARTS)]


def _out_args(command, sub):
    """Folders given as --out to `agenticlat <sub>` in a shell command."""
    found = []
    for seg in re.split(r'&&|\|\||;|\|', command):
        try:
            toks = shlex.split(seg, posix=True)
        except ValueError:
            toks = seg.split()
        if not any(t.endswith('agenticlat') for t in toks) or sub not in toks:
            continue
        for i, t in enumerate(toks):
            if t == '--out' and i + 1 < len(toks):
                found.append(toks[i + 1])
            elif t.startswith('--out='):
                found.append(t.split('=', 1)[1])
    return found


def check(transcript_path, cwd):
    """(unverified folders, last assistant text)."""
    read, verified, made = set(), set(), set()
    last_text = ''
    for ev in _events(transcript_path):
        for b in _blocks(ev):
            if not isinstance(b, dict):
                continue
            if b.get('type') == 'text' and ev.get('type') == 'assistant':
                last_text = b.get('text') or ''
            if b.get('type') != 'tool_use':
                continue
            name, inp = b.get('name'), b.get('input') or {}
            if name == 'Read' and inp.get('file_path'):
                f = _run_folder(inp['file_path'], cwd)
                if f:
                    read.add(f)
            elif name == 'Bash' and inp.get('command'):
                cmd = inp['command']
                for o in _out_args(cmd, 'verify'):
                    verified.add(str((Path(cwd) / o).resolve()))
                for o in _out_args(cmd, 'run'):
                    made.add(str((Path(cwd) / o).resolve()))
                for t in _paths_in(cmd):
                    f = _run_folder(t, cwd)
                    if f:
                        read.add(f)
    return sorted(read - verified - made), last_text


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return 0
    cwd = data.get('cwd') or os.getcwd()
    unverified, last_text = check(data.get('transcript_path', ''), cwd)
    if not unverified or not NUMBER.search(last_text):
        return 0
    root = str(Path(cwd).resolve())
    rel = [os.path.relpath(f, root) if f.startswith(root + os.sep) else f for f in unverified]
    if data.get('stop_hook_active'):
        print(json.dumps(dict(systemMessage='verify was not run on ' + ', '.join(rel) + ' before numbers from it '
                              'were reported (project rule; see AGENTS.md)')))
        return 0
    print('You reported numbers after reading results from ' + ', '.join(rel) + ' without checking the folder. Run '
          + ' and '.join(f'`bin/agenticlat verify --out {r}`' for r in rel) + ' now. If verify reports DRIFTED or '
          'MISSING products or an incomplete run, say so and do not present the affected numbers as results.',
          file=sys.stderr)
    return 2


if __name__ == '__main__':
    raise SystemExit(main())

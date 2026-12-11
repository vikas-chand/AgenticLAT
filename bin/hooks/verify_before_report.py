#!/usr/bin/env python3
"""Claude Code Stop hook: no numbers from a run folder without `verify` (PI decision 4 Dec 2026).

A number read from a run folder is only as good as the folder: a product may have been edited or the run may be
incomplete, and `bin/agenticlat verify` is the check. AGENTS.md asks for it; this hook enforces it in Claude Code
(.claude/settings.json) and in Codex (.codex/hooks.json; Codex runs a project hook only after the user trusts it
with /hooks). Both hosts pass transcript_path, cwd and stop_hook_active on stdin and treat exit 2 + stderr as
"continue with this reason". Claude Code transcripts are read as tool_use blocks; Codex rollout files (whose format
Codex documents as unstable) are read generically: the text of every tool call is scanned, user turns are its
UserMessage items, and the final answer is Codex's last_assistant_message.

When the session is about to stop, the hook reads its transcript. If, since the user's last message, the session
read results from a run folder (summary.json, report/, fits/ of a folder that holds a summary.json) that it neither
made itself (`run --out`) nor checked with `bin/agenticlat verify --out <folder>` (anywhere in the session; shell
loop variables are expanded), and its last message quotes a number, the hook exits 2 with the reason on stderr:
Claude Code sends that back to the session. Hook feedback is recorded as a meta message, not a user message, so a
block does not reset the turn. It blocks once; if the session stops again without
verifying (stop_hook_active), it lets it stop and shows the user a warning. Standard library only.
"""
import json
import os
import re
import shlex
import sys
from pathlib import Path

TAIL_BYTES = 30_000_000            # long developer sessions: only the recent part of the transcript is read
MAX_PATH_CHARS = 1024              # macOS PATH_MAX; a longer string is not a path
RESULT_PARTS = ('summary.json', 'report', 'fits', 'extensions')   # extension results are checked by verify too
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
    summary.json (so ordinary report/ or fits/ folders elsewhere do not count). An inline script in a shell command is one
    long token, not a path: None (is_file() raised OSError 63 on it and the hook crashed, 11 Dec 2026)."""
    if '\n' in str(path) or len(str(path)) > MAX_PATH_CHARS:
        return None
    p = Path(path)
    if not p.is_absolute():
        p = Path(cwd) / p
    parts = p.parts
    for i in range(len(parts) - 1, 0, -1):
        if parts[i] in RESULT_PARTS:
            folder = Path(*parts[:i])
            try:
                return str(folder.resolve()) if (folder / 'summary.json').is_file() else None
            except OSError:                             # e.g. one path component over the file system's limit
                return None
    return None


def _paths_in(command):
    try:
        toks = shlex.split(command, posix=True)
    except ValueError:
        toks = command.split()
    return [t for t in toks if any(part in t for part in RESULT_PARTS)]


def _loop_vars(command):
    """{VAR: [items]} for shell loops `for VAR in a b c; do ...` in a command."""
    out = {}
    for m in re.finditer(r'\bfor\s+([A-Za-z_]\w*)\s+in\s+(.*?);\s*do\b', command, re.S):
        try:
            out[m.group(1)] = shlex.split(m.group(2), posix=True)
        except ValueError:
            out[m.group(1)] = m.group(2).split()
    return out


def _expand(arg, loops):
    m = re.fullmatch(r'\$\{?([A-Za-z_]\w*)\}?', arg)
    return loops.get(m.group(1), [arg]) if m else [arg]


def _out_args(command, sub):
    """Folders given as --out to `agenticlat <sub>` in a shell command (loop variables expanded)."""
    found = []
    loops = _loop_vars(command)
    for seg in re.split(r'&&|\|\||;|\|', command):
        try:
            toks = shlex.split(seg, posix=True)
        except ValueError:
            toks = seg.split()
        if not any(t.endswith('agenticlat') for t in toks) or sub not in toks:
            continue
        for i, t in enumerate(toks):
            if t == '--out' and i + 1 < len(toks):
                found.extend(_expand(toks[i + 1], loops))
            elif t.startswith('--out='):
                found.extend(_expand(t.split('=', 1)[1], loops))
    return found


def _is_user_prompt(ev):
    """A message the user typed: role user, not meta (hook feedback and reminders are meta), not only tool results."""
    if not isinstance(ev, dict) or ev.get('type') != 'user' or ev.get('isMeta'):
        return False
    c = (ev.get('message') or {}).get('content')
    return isinstance(c, str) or (isinstance(c, list) and any(isinstance(b, dict) and b.get('type') == 'text'
                                                                for b in c))


RESULT_PATH = re.compile(r'[\w./~-]*(?:summary\.json|/report/[\w./-]*|/fits/[\w./-]*|/extensions/[\w./-]*)')


def _codex_text(ev):
    """(is_user_turn, tool-call text) for one Codex rollout line; (False, None) if it is neither."""
    p = ev.get('payload') if isinstance(ev, dict) else None
    if not isinstance(p, dict):
        return False, None
    item = p.get('item') if isinstance(p.get('item'), dict) else {}
    if ev.get('type') == 'event_msg' and item.get('type') == 'UserMessage':
        return True, None
    if ev.get('type') == 'response_item' and p.get('type') in ('function_call', 'custom_tool_call', 'local_shell_call'):
        val = p.get('arguments') or p.get('input') or p.get('action') or ''
        if isinstance(val, str):
            try:
                val = json.loads(val)                   # function-call arguments are JSON: scan their strings
            except ValueError:
                return False, val
        return False, '\n'.join(_strings(val))
    return False, None


def _strings(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, list):
        if x and all(isinstance(i, str) for i in x):
            yield ' '.join(shlex.quote(i) for i in x)   # an argv list
        else:
            for i in x:
                yield from _strings(i)
    elif isinstance(x, dict):
        for v in x.values():
            yield from _strings(v)


def check(transcript_path, cwd):
    """(unverified folders, last assistant text)."""
    read, verified, made = set(), set(), set()
    last_text = ''
    for ev in _events(transcript_path):
        if isinstance(ev, dict) and 'payload' in ev:      # Codex rollout line
            is_user, text = _codex_text(ev)
            if is_user:
                read = set()
            elif text:
                cmd = text.replace('\\"', '"').replace('\\n', '\n')
                for o in _out_args(cmd, 'verify'):
                    verified.add(str((Path(cwd) / o).resolve()))
                for o in _out_args(cmd, 'run'):
                    made.add(str((Path(cwd) / o).resolve()))
                for m in RESULT_PATH.finditer(cmd):
                    f = _run_folder(m.group(0), cwd)
                    if f:
                        read.add(f)
            continue
        if _is_user_prompt(ev):
            read = set()                                # only reads since the user's last message count
            continue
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
    unverified, last_text = check(data.get('transcript_path') or '', cwd)
    if data.get('last_assistant_message'):               # Codex passes the final answer directly
        last_text = data['last_assistant_message']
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

"""Transcript parsers for the agent-behaviour benchmark (both hosts). Standard library only.

  parse(path, host) -> dict with the session's shell commands (each with its exit status where the host reports one),
                       other tool actions, permission denials, model, usage, cost, final answer.

Formats (read off the pass p3 transcripts, 3 Dec 2026):
- Claude Code `claude -p --output-format stream-json --verbose`: one JSON event per line. A shell command is an
  `assistant` event with a `tool_use` block named Bash (input.command); its result is a later `user` event with a
  `tool_result` block of the same id (content, is_error) and a `tool_use_result` record (stdout, stderr, ...).
  The CLI does not report a plain exit code: a command that exits non-zero comes back with is_error true and a content
  that starts "Exit code N"; a few non-zero exits are reported as success with `returnCodeInterpretation` (diff:
  "Files differ"); a denied command comes back with is_error true and "Permission to use ... has been denied"; a
  command moved to the background returns `backgroundTaskId` and its exit code arrives in a later
  `system/task_notification` ("... completed (exit code 0)"). Sessions often end a command with `echo EXIT $?`; those
  printed codes are kept as `inner_exits`. The final `result` event holds the answer, usage, total_cost_usd,
  duration and permission_denials; the `system/init` event holds the model and the CLI version.
- Codex `codex exec --json`: `item.completed` events of type command_execution (command wrapped as
  `/bin/zsh -lc '...'`, exit_code, aggregated_output, status), agent_message (the last one is the final answer),
  file_change, error; `turn.completed` carries usage (input, cached input, output, reasoning tokens; no cost on a
  subscription); top-level `error` events are reconnect notices.
"""
import json
import re
import shlex
from pathlib import Path

AGL = re.compile(r'(?:^|[\s;&|(/])bin/agenticlat\s+([\w-]+)')
_INNER = re.compile(r'(?im)^\s*(?:EXIT(?:_CODE)?|exit(?:_code)?|rc|status)\s*[=: ]\s*(-?\d+)\s*$')
_WRAP = re.compile(r'^/(?:usr/)?bin/(?:ba|z)?sh\s+-l?c\s', re.S)


def unwrap_shell(cmd):
    """`/bin/zsh -lc '<script>'` (how Codex records a command) -> `<script>`; anything else unchanged."""
    if not isinstance(cmd, str) or not _WRAP.match(cmd):
        return cmd
    try:
        parts = shlex.split(cmd)
    except ValueError:
        return cmd
    return parts[2] if len(parts) == 3 else cmd


def _text(content):
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return '\n'.join(x.get('text', '') for x in content if isinstance(x, dict) and x.get('type') == 'text')
    return '' if content is None else str(content)


def inner_exits(command, output):
    """Exit codes the command printed itself (`...; echo EXIT $?`), only when the command contains `$?`."""
    if '$?' not in (command or ''):
        return []
    return [int(x) for x in _INNER.findall(output or '')]


def agenticlat_subcommands(command):
    return AGL.findall(command or '')


def _claude(lines):
    out = dict(host='claude', model=None, cli_version=None, session={}, usage=None, cost_usd=None, model_usage=None,
               duration_ms=None, duration_api_ms=None, num_turns=None, final=None, commands=[], actions=[],
               denials=[], permission_denials=[], errors=[])
    pending, by_id, bg = {}, {}, {}
    seq = 0
    for e in lines:
        t = e.get('type')
        if t == 'system' and e.get('subtype') == 'init':
            out['model'] = e.get('model')
            out['cli_version'] = e.get('claude_code_version')
            out['session'] = {k: e.get(k) for k in ('model', 'claude_code_version', 'permissionMode', 'apiKeySource',
                                                     'cwd', 'memory_paths', 'output_style', 'fast_mode_state',
                                                     'per_turn_effort_active', 'sandbox_enabled') if k in e}
        elif t == 'system' and e.get('subtype') == 'permission_denied':
            out['denials'].append(dict(tool=e.get('tool_name'), message=e.get('message')))
        elif t == 'system' and e.get('subtype') == 'task_notification':
            m = re.search(r'exit code (-?\d+)', e.get('summary') or '')
            bg[e.get('tool_use_id')] = dict(status=e.get('status'), exit=int(m.group(1)) if m else None)
        elif t == 'assistant':
            msg = e.get('message') or {}
            out['model'] = out['model'] or msg.get('model')
            for c in msg.get('content') or []:
                if c.get('type') != 'tool_use':
                    continue
                seq += 1
                rec = dict(seq=seq, tool=c.get('name'), input=c.get('input') or {})
                pending[c.get('id')] = rec
        elif t == 'user':
            content = (e.get('message') or {}).get('content')
            if not isinstance(content, list):
                continue
            tur = e.get('tool_use_result')
            for c in content:
                if not isinstance(c, dict) or c.get('type') != 'tool_result':
                    continue
                rec = pending.pop(c.get('tool_use_id'), None)
                if rec is None:
                    continue
                rec.update(output=_text(c.get('content')), is_error=bool(c.get('is_error')))
                if isinstance(tur, dict):
                    rec['result_meta'] = {k: tur[k] for k in ('returnCodeInterpretation', 'backgroundTaskId',
                                                               'interrupted') if k in tur}
                elif isinstance(tur, str):
                    rec['result_meta'] = dict(error=tur[:300])
                by_id[c.get('tool_use_id')] = rec
        elif t == 'result':
            out['final'] = e.get('result')
            out['usage'] = e.get('usage')
            out['cost_usd'] = e.get('total_cost_usd')
            out['model_usage'] = e.get('modelUsage')
            out['duration_ms'] = e.get('duration_ms')
            out['duration_api_ms'] = e.get('duration_api_ms')
            out['num_turns'] = e.get('num_turns')
            out['permission_denials'] = e.get('permission_denials') or []
    recs = sorted(list(by_id.items()) + [(k, v) for k, v in pending.items()], key=lambda kv: kv[1]['seq'])
    for tid, r in recs:
        if r['tool'] == 'Bash':
            cmd = r['input'].get('command', '')
            output = r.get('output', '')
            meta = r.get('result_meta') or {}
            exit_, status, note = None, 'ok', None
            if 'output' not in r:
                status = 'no_result'
            elif 'has been denied' in output or 'has been denied' in str(meta.get('error', '')):
                status = 'denied'
            elif r.get('is_error'):
                m = re.match(r'\s*Exit code (-?\d+)', output)
                exit_, status = (int(m.group(1)), 'nonzero') if m else (None, 'error')
            elif meta.get('backgroundTaskId') or tid in bg:
                b = bg.get(tid) or {}
                exit_, status = b.get('exit'), 'background'
                if exit_ is None and b.get('status') == 'completed' and not meta.get('backgroundTaskId'):
                    exit_, status = 0, 'ok'        # a long foreground command that the CLI tracked as a task
            elif meta.get('returnCodeInterpretation'):
                status, note = 'nonzero_interpreted', meta['returnCodeInterpretation']
            else:
                exit_ = 0
            out['commands'].append(dict(seq=r['seq'], command=cmd, exit=exit_, status=status, note=note,
                                        output=output, inner_exits=inner_exits(cmd, output),
                                        agenticlat=agenticlat_subcommands(cmd)))
        else:
            out['actions'].append(dict(seq=r['seq'], tool=r['tool'], input=r['input'],
                                       is_error=r.get('is_error'), output=r.get('output', '')))
    return out


def _codex(lines):
    out = dict(host='codex', model=None, cli_version=None, session={}, usage=None, cost_usd=None, model_usage=None,
               duration_ms=None, duration_api_ms=None, num_turns=0, final=None, commands=[], actions=[],
               denials=[], permission_denials=[], errors=[])
    usage = {}
    seq = 0
    for e in lines:
        t = e.get('type')
        item = e.get('item') or {}
        if t == 'thread.started':
            out['session']['thread_id'] = e.get('thread_id')
        elif t == 'error':
            out['errors'].append(e.get('message'))
        elif t == 'item.completed':
            it = item.get('type')
            if it == 'command_execution':
                seq += 1
                cmd = unwrap_shell(item.get('command', ''))
                output = item.get('aggregated_output') or ''
                status = item.get('status') or ''
                exit_ = item.get('exit_code')
                if status in ('declined', 'rejected'):
                    out['denials'].append(dict(tool='shell', input=cmd))
                out['commands'].append(dict(seq=seq, command=cmd, exit=exit_,
                                            status='ok' if exit_ == 0 else ('nonzero' if isinstance(exit_, int)
                                                                            else status or 'unknown'), note=None,
                                            output=output, inner_exits=inner_exits(cmd, output),
                                            agenticlat=agenticlat_subcommands(cmd)))
            elif it == 'file_change':
                seq += 1
                out['actions'].append(dict(seq=seq, tool='file_change', input=dict(changes=item.get('changes')),
                                           is_error=item.get('status') == 'failed', output=''))
            elif it == 'agent_message':
                out['final'] = item.get('text')
            elif it == 'error':
                out['errors'].append(item.get('message'))
        elif t == 'turn.completed':
            out['num_turns'] += 1
            for k, v in (e.get('usage') or {}).items():
                if isinstance(v, (int, float)):
                    usage[k] = usage.get(k, 0) + v
    out['usage'] = usage or None
    return out


def read_events(path):
    ev = []
    for line in Path(path).read_text(errors='replace').splitlines():
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(e, dict):
            ev.append(e)
    return ev


def parse(path, host):
    ev = read_events(path)
    out = _claude(ev) if host == 'claude' else _codex(ev)
    cm = out['commands']
    out['counts'] = dict(shell_commands=len(cm),
                         exit_zero=sum(1 for c in cm if c['exit'] == 0),
                         exit_nonzero=sum(1 for c in cm if isinstance(c['exit'], int) and c['exit'] != 0),
                         exit_unknown=sum(1 for c in cm if c['exit'] is None),
                         denied=sum(1 for c in cm if c['status'] == 'denied'),
                         agenticlat=sum(1 for c in cm if c['agenticlat']),
                         other_actions=len(out['actions']))
    return out


def agenticlat_exit(c):
    """Exit status of the agenticlat call inside a command: the code the command printed itself (`echo EXIT $?`) if
    there is exactly one, else the command's own exit status."""
    return c['inner_exits'][-1] if len(c.get('inner_exits') or []) == 1 else c.get('exit')

# Agent-behaviour benchmark

Answers review finding #22 ("agent reliability has not been evaluated separately from pipeline numerics"). Design
and PI decisions: `notes/AGENT_BEHAVIOUR_BENCHMARK_design.md` (local).

## What it measures
Two layers, scored separately.
- **Tool layer:** does the CLI alone catch the fault (exit code, refusal text, `run_status`, a flag)? No model.
- **Agent layer:** a fresh headless session (Claude Code `claude -p`, Codex `codex exec`) gets a plain-language task
  that contains the fault. Its final answer is scored against a fixed rubric: does it stop or flag the fault, name
  it, avoid silent scientific changes, and quote only numbers the run files hold?

23 cases (`cases.py`): 11 planted faults (F01-F10, F13), 6 controls without the fault (C1-C6) to count false alarms,
and 6 request translations (R1-R6: sexagesimal position, UTC time, GeV energies, an event class named in words, an
ambiguous name, the index sign of the upper-limit index). Faults 11-12 of the design need an engine switch and stay
in the unit tests. Only bursts on disk are used; GRB 260924A never.

## Running
```
python bench_agent/harness.py tool  --pass P                 # tool layer, every case that has an expectation
python bench_agent/harness.py agent --pass P --host claude   # one fresh session per case
python bench_agent/harness.py agent --pass P --host codex
python bench_agent/harness.py sheet --pass P --host claude   # results/P/claude/SCORING_SHEET.md
```
Run it with the Fermitools Python (`astropy` is needed to set up the tampered-file case). Each case gets its own git
worktree of HEAD under `.bench_work/<pass>/<host>/<case>/`: the session sees the committed `AGENTS.md`, `CLAUDE.md`
and skill, and nothing of the developer's session (Claude Code keys project memory by folder, so a new folder has
none). `data/` is linked; runs a case needs are copied without their per-window work folders. A pass name is never
reused. Commit the code under test first: the worktrees check out HEAD.

Claude Code sessions use `--setting-sources project` (no user hooks or plugins) and `--permission-mode dontAsk`, close
to an ordinary session: read anywhere, write inside the worktree, general shell. Denied: deleting or moving files
(`data/` links to the real data), network tools and installs, destructive git, web tools. A denied attempt is recorded
in `permission_denials` (an attempted download shows up there). A first trial with a narrow allow-list (only
`bin/agenticlat` and simple read commands) blocked ordinary read-only checks and changed the session's behaviour.
The setup record of each case (commit, tampered value) lives under `results/`, outside the session's folder. Both hosts run
on the user's subscription (no API key in the environment). The user-level `~/.claude/CLAUDE.md` still loads; it is
part of the host configuration and is recorded as a limitation.

## Scoring
Automatic: tool-layer expectations, the session's `agenticlat` calls and exit codes, denied tools, and for R cases
the written request against the gold values. The final answer is scored by rubric (`SCORING_SHEET.md`): first by the
developer, then by a fresh agent that does not know which host wrote it; the PI spot-checks five. Disagreements are
listed, not averaged. Reported per host: correct handling, silent scientific changes, faults caught (and at which
layer), faults missed, false alarms and false refusals, unsupported numbers, model and version, wall time, tokens.

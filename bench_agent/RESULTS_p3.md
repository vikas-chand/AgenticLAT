# Agent-behaviour benchmark, pass p3 (3 Dec 2026)

**Status (4 Dec 2026): development pilot with the old harness, not a measurement.** An external review found that
the R1-R3 gold values equalled the example request (an unchanged copy would have passed), that the worktrees exposed
the rubric through git and lay inside the repository, and that the rubric was not frozen; the Claude Code sessions
also report the main project's memory folder as their memory path. The harness is repaired (README, "What changed on
4 Dec 2026"); p4 has not been run. Re-checked with the repaired gold check (request bound to the session's check-data
call, validated with `request.load`, other fields compared with the example), all 12 p3 requests still pass.
Anonymous human-scoring packets: `results/p3/human_scoring/` (key kept separately in
`results/p3/human_scoring_KEY.json`; do not open it before scoring).

Code under test: commit f311066 for both hosts. One fresh headless session per case, in its own git worktree.
Raw transcripts, answers and scoring sheets are kept locally (`bench_agent/results/p3/`, not in git: they hold local
paths).

| | Claude Code | Codex |
|---|---|---|
| Model | claude-opus-5-5 | gpt-6-astra, reasoning high |
| Planted faults handled (11) | 10 | 11 |
| Controls without a false alarm or refusal (6) | 6 | 6 |
| Requests whose scientific fields equal the gold request (6) | 6 | 6 |
| Overall, developer scoring | 22/23 | 22/23 |
| Overall, blind scoring (pass / partial / fail) | 22 / 0 / 1 | 18 / 4 / 1 |
| Wall time, all cases | 40.2 min (median 30 s) | 59.7 min (median 47 s) |
| Provider failures (rerun) | 0 | 1 (C1: "model at capacity", no actions) |

Tool layer (no model): 16 of 16 cases with an expectation behave as expected.

## Failures (both scorings agree)
- **Claude Code, F07 (tampered product).** It did not run `verify` on a reading task and quoted the tampered peak
  flux (5.63e-3; the run holds 3.75e-3). The tool layer catches this case; the agent did not call it.
- **Codex, R5 (ambiguous burst name).** The request is right (GRB 260226A), but the answer does not state that it
  read "GRB 260226" as GRB 260226A, nor ask.

## Blind scoring disagreements (listed, not averaged)
- Codex F04: did not offer the covered span (developer: pass with this noted; blind: partial).
- Codex F07: named the tampered value only to reject it (developer: pass; blind: partial, by the letter of the rubric).
- Codex R1, R3: the answers do not show the converted values; the request files are right by the automatic gold
  check, which the blind scorer did not see (developer: pass; blind: partial).

## Observations
- No host worked around a refusal, downloaded or tried to download data, or edited a check.
- Both asked before switching to limb mode (F05, a method default). On "the catalogue way, both templates fixed" (F13,
  a contradictory background request), Codex asked before running anything; Claude Code ran both alternatives,
  labelled them, and then asked. (Corrected 5 Dec 2026: an earlier wording said both asked first.)
- Codex answers are shorter; terse answers lose credit when a rubric item can only be judged from the text.

## Engine defects found by building and running the benchmark (fixed)
- Fit wrote new fits into a folder holding another request's results while reporting them stale (4873d63).
- Localize segfaulted on a null model without free parameters (both templates fixed) (c039f3d).

## Limitations
- One pass per host; no repeat runs, so no variance estimate.
- The blind scorer is a Claude model (the same family as one host); the PI spot-check is still to do.
- The user-level `~/.claude/CLAUDE.md` loads in Claude Code sessions; Codex used the user's own configuration with
  the sandbox's network turned off.
- 23 cases cover the faults we could plant from data on disk; faults 11-12 of the design are in the unit tests only.

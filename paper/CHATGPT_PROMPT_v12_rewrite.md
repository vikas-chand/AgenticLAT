# Prompt for ChatGPT: rewrite LATENT v12 into ApJ journal prose

Paste everything below the line into ChatGPT with the bundle attached (`LATENT_paper_v12_rewrite_20261205.zip`). Give
it the three model papers as links.

---

You reviewed earlier versions of this paper ("LATENT: A Fermi-LAT AI Agent for Transient Events"). The science, numbers
and structure are now settled. It will be submitted to **ApJ**. The problem now is the prose: it reads like a string of
headlines. Most sentences are short and carry one fact each, and paragraphs read like bullet lists. I want it rewritten
as a mature ApJ article: connected sentences of varied length, and paragraphs that develop one argument from start to
finish, as in the best recent agent papers:
- NuSrcAgent: https://arxiv.org/abs/2611.33324
- AstroGenesis: https://arxiv.org/abs/2609.28579
- Astro-COLIBRI GCN extraction: https://arxiv.org/abs/2608.23270

## Attached
- `LATENT_paper_v12.tex` / `.pdf` (main paper, 19 pages; main text 15 pages) and `LATENT_supplement_v12.tex` / `.pdf`.
- Blue text in the PDF marks paragraphs I have already rewritten myself (Introduction P1–P2 and the tools paragraph).
  Treat them as the target voice.

## Decisions to reflect in the rewrite
- **What LATENT is:** a harness for command-line coding agents (such as Claude Code, Codex or Gemini CLI; we tested the
  first two). A researcher makes a request in plain language through the coding agent, and LATENT provides the analysis
  of the burst. It analyses one burst; runs can be looped over a sample.
- **No human gating.** A run needs no human approval: one command executes a fixed workflow chosen by the request:
  - an automatic analysis from trigger time and position;
  - an analysis in given time windows (e.g. to reproduce a published analysis);
  - the catalogue windows.
  It stops by itself on a refusal or failure. The agent asks the user only when a request departs from a method default.
- **The three layers:** a Python engine built on the Fermitools does the standard analysis; skill files guide the
  scientific decisions, and a LAT expert approves them when they are written or changed (not at each run); executable
  checks enforce part of these instructions.
- **Remove README-style content:** the "independent tool, not a product of NASA/FSSC/LAT Collaboration" sentence, run
  mechanics, and file names where a description serves the reader. Keep code names (`bin/agenticlat`, `summary.json`)
  only where the text must refer to them, in code font.
- **No literature audit.** We removed it on purpose. Do not reintroduce it.

## Hard constraints
- Never change a number, a result, a citation or a cross-reference. Keep every `\ref`, `\citep`/`\citet`, label and
  `% src` comment.
- Keep these qualifications in substance (they may be stated once and plainly):
  - curvature is a preference, not a detection, with no calibrated p-value; the nominal ΔAIC = 2.1 is below Banerjee et
    al.'s ΔAIC > 4;
  - the soft screen's conditional Monte Carlo tail probability;
  - decay intervals conditional on T0 and binning; the T0-scan range is not an error;
  - the AIC break rule is descriptive, and AICc is indicative;
  - the partial GRB 090510 run is stated;
  - the agent pilot is a development pilot (one pass per host, AI-scored, not scored by a person);
  - exposure differences are relative to a 1-s reference, not a bound;
  - the TS offset against the catalogue is a sensitivity to the background treatment (0.81 → 1.03);
  - the timing differences against the catalogue;
  - the timed boundary of the 7.3-min GRB 261029A run and its limb cut at 57.8 s;
  - the localization check.
- "Prompt" names GRB prompt emission; never use it for "rapid" or for an instruction to the agent ("request").
- The main text must stay within 15 pages (do not lengthen it overall).
- No new scope, no new claims, no new citations.

## What I want back
1. **Section by section, the rewritten text**, from the Introduction to the Conclusions (skip the abstract, the
   appendices and the supplement). Give it as LaTeX I can paste: whole paragraphs. Before each, give the paragraph's
   first five words as they are now, so I can locate it. Keep all LaTeX commands, citations, references and `% src`
   comments in place.
2. **A short list of the changes of substance** you had to make (merged paragraphs, reordered sentences, anything
   moved), with the reason for each.
3. **Anything you could not rewrite** without changing a number or a claim, flagged with its location.

Work through the whole main text. I will check every paragraph against the source before applying it.

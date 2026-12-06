# Prompt for ChatGPT: pre-submission review of LATENT v13

Paste everything below the line into ChatGPT with the bundle attached (`review/LATENT_paper_v13_review_<date>.zip`).
Give it the three model papers as links.

---

You reviewed earlier versions of this paper ("LATENT: A Fermi-LAT AI Agent for Transient Events") and rewrote v12
into journal prose. This is v13, the version we intend to post on arXiv and submit to **ApJ** on Monday. Please
review it as a demanding ApJ referee and as an editor who cares about writing. The model papers for structure and
voice are:
- NuSrcAgent: https://arxiv.org/abs/2611.33324
- AstroGenesis: https://arxiv.org/abs/2609.28579
- Astro-COLIBRI GCN extraction: https://arxiv.org/abs/2608.23270

## Attached
- `LATENT_paper_v13.tex`, `.pdf` (20 pages; main text to p. 11), `agenticlat_v2.bib`, the figures.
- Blue text marks paragraphs the PI has approved; it may still be improved, but say so explicitly.

## What changed since v12 (so you know it is deliberate)
- Structure: Introduction; System Overview (Architecture, Analysis, Workflow); Agent Reliability (short
  paragraphs, no subsections); Validation (matched settings, catalogue comparison, convergence, calibration,
  and the example analyses as its last subsection, one subsubsection per burst); Summary and Discussion (one
  section); appendices A–D (the former supplement: ApJ has no separate supplement).
- Example analyses shortened to two paragraphs per burst; GRB 130427A replaced an unpublished burst.
- One defaults table (Appendix B). Curvature now has a simulated tail probability (p ≈ 0.01, 100 simulations per
  null). Numbers come from the final runs of the release engine.

## What I want
1. **Repetition.** List every fact or number stated more than once (main text, appendices, captions, Summary and
   Discussion, abstract), with locations, and say where it should live. We want each thing said once, in its place.
2. **Writing.** Paragraphs that still read like headlines, lists or README text; sentences that are hard to parse;
   inconsistent terms (e.g. "catalog"/"catalogue", "example"/"showcase", "LATENT"/"the engine"/"the agent").
   Rewrite the worst ten paragraphs, keeping every number, citation, `\ref` and `% src` comment.
3. **Claims against evidence.** Anything stated more strongly than the text supports, or a number whose basis is
   not clear from the paper. Especially: the curvature preference, the soft-spectrum screen, the localization
   check, the agent pilot, run times.
4. **Appendices.** They were moved from a supplement; check that each earns its place, reads as an appendix of
   this paper (not of a supplement), and does not repeat the main text.
5. **ApJ readiness.** Abstract (we will rewrite it last; tell us what it must say), title, keywords, figure and
   table quality and captions, acknowledgements placement, AI-use statement, data and software availability.
6. A short list of what a LAT referee would ask first.

## Constraints
- Never change a number, citation or cross-reference; no new claims or citations.
- Keep the PI's terminology rules: Fermitools model names (PowerLaw2, PLSuperExpCutoff, BrokenPowerLaw2),
  catalogue notation (PL/BPL, α, α1, α2, T_b); "prompt" only for GRB prompt emission; "request" for what a user
  asks of the agent.
- The main text must not grow.

Return: (1) the repetition table; (2) rewritten paragraphs as pasteable LaTeX, each preceded by its first five
words as they are now; (3) the claims list; (4) appendix verdicts; (5) the ApJ-readiness list; (6) referee
questions.

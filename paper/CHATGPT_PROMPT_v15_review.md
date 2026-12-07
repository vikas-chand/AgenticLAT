# Prompt for ChatGPT: final pre-submission review of LATENT v15

Paste everything below the line into ChatGPT with the bundle attached (`review/LATENT_paper_v15_review_20261207.zip`).

---

An earlier ChatGPT review of v13 of this paper ("LATENT: A Fermi-LAT AI Agent for Transient Events") produced a full
editorial revision. This is v15, the version we intend to post on arXiv and submit to **ApJ** today (Monday 7 December). Please
give it one last review as a demanding ApJ referee and as an editor. Unzip the bundle first and read the .tex together
with the PDF.

## Attached
- `LATENT_paper_v15.tex`, `.pdf` (20 pages; Appendix A starts on p. 12), `agenticlat_v2.bib`, `aasjournalv7.bst`,
  the figures.
- Colours in the draft: **blue** = text the PI has approved; **violet** = text taken or merged from your v13 revision
  that the PI has not yet read; **orange with [r4]** = curvature-simulation numbers that a running set of simulations
  will replace (same method, current engine). All print in black in the final version.

## What changed since v13 (deliberate)
- v14: your v13 revision merged paragraph by paragraph (violet where taken from you); a second review (Gemini)
  applied: factual fixes, ten paragraph rewrites, repetition cuts, referee questions answered as limitations.
- v15: every number refreshed from the final runs of release v1.0.0 of the engine (commit 9b93263): run times, the
  engine identifier, and the curvature of the GRB 260226A time-integrated window (PLSuperExpCutoff now TS_curv 5.8,
  Delta AIC 3.8, Index1 -2.83 +- 0.22, Cutoff 667 +- 344 MeV; BrokenPowerLaw2 TS_curv 6.8). Sect. 2.2 and the defaults
  table now say that spectral fits are refined with NewMinuit and that each curved model is fitted from four starting
  break or cutoff energies, keeping the best likelihood (added because single starts gave different minima on two
  platforms).
- Front matter: repository URL and corresponding e-mail set.

## What I want (in this order of priority)
1. **Consistency.** Every number, identifier or claim that appears in more than one place (abstract, text, tables,
   captions, appendices, Summary and Discussion) must agree. List each mismatch with both locations. Check the
   engine identifier, version, run times, test counts and the curvature values especially.
2. **The new and refreshed text.** Is the multi-start sentence in Sect. 2.2 clear and consistent with Appendix A
   (which describes the optimizer ladder of the window fits) and the defaults table? Do the curvature paragraphs
   (Sects. 4.4 and 4.5.1) state the preference at the strength the numbers support, now that PLSuperExpCutoff and
   BrokenPowerLaw2 both improve on the power law?
3. **Violet text.** Check that nothing taken from your revision adds a claim, changes a meaning or drops a caveat.
4. **Claims against evidence.** Anything stated more strongly than the paper supports, or a number whose basis is
   not clear from the paper.
5. **Writing.** At most the five paragraphs that most need it; rewrite them as pasteable LaTeX, keeping every number,
   citation, `\ref` and `% src` comment. Do not re-propose cuts already made unless something is still repeated.
6. **ApJ readiness.** Abstract (limit 250 words), title, keywords, front matter, figure and table captions,
   acknowledgements, AI-use statement, software and data availability: anything missing or non-compliant for
   submission today.
7. **Referee.** The questions a LAT referee would ask first that the text does not already answer.

## Constraints
- Never change a number, citation or cross-reference; no new claims or citations.
- Keep the terminology rules: Fermitools model names (PowerLaw2, PLSuperExpCutoff, BrokenPowerLaw2), catalog notation
  (PL/BPL, alpha, alpha1, alpha2, T_b); "prompt" only for GRB prompt emission; "request" for what a user asks of the
  agent; US spelling.
- The main text must not grow.

Return: (1) the mismatch list; (2) comments on the new text; (3) violet-text findings; (4) the claims list;
(5) rewritten paragraphs, each preceded by its first five words as they are now; (6) the ApJ-readiness list;
(7) referee questions.

# Prompt for Gemini and DeepSeek: independent final review of LATENT v15

Paste the matching first paragraph and then everything below the second line, with the bundle attached
(`review/LATENT_paper_v15_gemini_deepseek_20261207.zip`; for a chat that does not take a zip, attach
`LATENT_paper_v15.pdf` and `LATENT_paper_v15.tex` from it). Neither reviewer is shown the ChatGPT review of v15
(`review/CHATGPT_REVIEW_v15_20261207.md`), so that the reads stay independent.

---

**Gemini:** You reviewed v14 of this paper ("LATENT: A Fermi-LAT AI Agent for Transient Events"); your factual fixes,
paragraph rewrites, repetition cuts and referee questions were applied paragraph by paragraph.

**DeepSeek:** You have not seen this paper ("LATENT: A Fermi-LAT AI Agent for Transient Events") before; it has been
reviewed by two other AI systems, and you are an independent reviewer.

---

This is v15, the version we intend to post on arXiv and submit to **ApJ** today (Monday 7 December). Please give it
one last review as a demanding ApJ referee who knows Fermi-LAT analysis (gtburst, the Fermitools, the LAT GRB
catalogs) and as an editor. Read the .tex together with the PDF; the `%` comments after each paragraph give the
source of its numbers (run files and engine code), so use them to check the text.

## Attached
- `LATENT_paper_v15.tex`, `.pdf` (20 pages; Appendix A starts on p. 12), `agenticlat_v2.bib`, `aasjournalv7.bst`,
  the figures.
- Colours in the draft: **blue** = text the PI has approved; **violet** = text taken from an earlier AI revision that
  the PI has not yet read; **orange with [r4]** = curvature-simulation numbers that a running set of simulations will
  replace (same method, current engine). All print in black in the final version.

## What changed in v15
- Every number refreshed from the final runs of release v1.0.0 of the engine (commit 9b93263): run times, the engine
  identifier, and the curvature of the GRB 260226A time-integrated window.
- Sect. 2.2 and the defaults table now say that spectral fits are refined with NewMinuit and that each curved model is
  fitted from four starting break or cutoff energies, keeping the best likelihood.
- Front matter: repository URL and corresponding e-mail.
- Small corrections after a separate review this morning: the rule when both curved models qualify, the source of
  the photon probabilities in the photon table, the link between the optimizer ladder and the spectral fits, and the
  result of the localization map cross-check (Sect. 5).

## What I want (in this order of priority)
1. **Errors.** Anything wrong in physics, statistics or LAT practice: a misused test or criterion, a wrong statement
   about a Fermitools tool, an exposure, background or likelihood statement that a LAT analyst would dispute.
2. **Consistency.** Every number, identifier or claim that appears in more than one place (abstract, text, tables,
   captions, appendices, Summary and Discussion) must agree, and agree with its `%` source comment. List each mismatch
   with both locations.
3. **Claims against evidence.** Anything stated more strongly than the paper supports, a caveat that is missing, or a
   method step the text does not describe well enough for a reader to reproduce it.
4. **Writing.** At most the five paragraphs that most need it; rewrite them as pasteable LaTeX, keeping every number,
   citation, `\ref` and `% src` comment.
5. **ApJ readiness.** Anything missing or non-compliant for submission today.
6. **Referee.** The five questions a LAT referee would ask first that the text does not already answer.

## Constraints
- Never change a number, citation or cross-reference; no new claims or citations. If a number looks wrong, say so and
  give the source comment that disagrees; do not replace it.
- Keep the terminology rules: Fermitools model names (PowerLaw2, PLSuperExpCutoff, BrokenPowerLaw2), catalog notation
  (PL/BPL, alpha, alpha1, alpha2, T_b); "prompt" only for GRB prompt emission; "request" for what a user asks of the
  agent; US spelling.
- The main text must not grow.
- Say where you are unsure. Quote the sentence you are commenting on, with its section, so that each point can be
  checked.

Return: (1) errors; (2) the mismatch list; (3) the claims list; (4) rewritten paragraphs, each preceded by its first
five words as they are now; (5) the ApJ-readiness list; (6) referee questions.

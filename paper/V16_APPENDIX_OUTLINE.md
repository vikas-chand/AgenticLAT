# Appendix: what is standard (cite and remove) and what is ours (keep)

PI, 11 Dec 2026: standard tools and anything already in the literature should not be presented again; remove it and cite the paper that has it.
This is the outline to approve. **Nothing has been cut yet**; v15 is unchanged in this respect. Word counts exclude tables.

## Appendix A, "Likelihood, exposure, upper limits and the decay fit" (about 1250 words -> about 330)

| Paragraph | Words | Why | Proposal |
|---|---|---|---|
| Expected counts, gtsrcprob, optimizer order | 134 | standard unbinned likelihood; the optimizer order is also in Table (defaults) | REMOVE. Cite Mattox et al. 1996 (already cited) and 2FLGC Sect. 3.6, which uses gtsrcprob |
| Upper limits (profile and Bayesian) | 141 | Fermitools functions; methods in print | REMOVE. One sentence in Sect. 2: profile limit (Rolke et al. 2005), Bayesian limit (Helene 1983), both from the Fermitools. The GRB 140323A limits move to the note of the comparison table |
| PL and BPL formulas, AIC | 154 | the same two functions are 2FLGC Eqs. 9 and 10; AIC is Akaike 1974 (already cited) | REMOVE. Cite 2FLGC Eqs. 9-10 |
| Profile objective (Eq. 1) | 171 | ours for GRB decay, but the method (tabulate each bin's likelihood against flux, then fit a model) is that of Ackermann et al. 2014 for spectra | SHORTEN to ~80 words: keep Eq. 1, cite Ackermann et al. 2014 and Murphy & van der Vaart 2000 |
| Profile grids; Flux profiles | 285 | numerical settings, not science | REMOVE; move the text to docs/ in the repository and say so |
| Window average, exposure weights (Eq. 2) | 194 | ours | SHORTEN to ~110 words, keep Eq. 2 and the stated approximation |
| Break rule and AICc | 68 | AICc is in print | SHORTEN to ~35: our break limits; cite Liddle 2007 for AICc |
| Curvature of a sum of power laws (equation) | 107 | a short mathematical fact | REMOVE the equation; Sect. 2 already says it in one sentence |

## Appendix B, Table of defaults (15 rows)

Seven rows follow gtburst or 2FLGC and can become one sentence with citations: data quality cuts, source model, light-curve threshold (TS >= 10), onset, chi^2 decay
comparator, optimizer, and the 1FLGC/2FLGC precedents listed for information. KEEP the rows that are our choices: event class and ROI, detection claim, time bins, duration,
decay fit, spectral models, exposure, position.
Note: on 5 Dec you asked to keep the complete table, so this row needs your explicit yes.

## Appendix C, "Checks of the method"

| Part | Words | Proposal |
|---|---|---|
| Spacecraft-file cadence and exposure, with its figure | 456 | KEEP (ours; supports the 27% statement), shorten to ~250: the text repeats the caption |
| Numerical checks of the fits | 282 | REMOVE; the main text already states the result; details to the repository |
| Fitted indices in the simulations | 193 | KEEP, shorten to ~110; cite Ackermann et al. 2012 (already cited) for energy dispersion |

## Appendix D, "Settings and results of the paper runs"

| Part | Proposal |
|---|---|
| Settings table | KEEP (reproducibility) |
| Photons, timing, position of GRB 260226A, with figure | KEEP (ours) |
| Comparison table | KEEP |
| GRB 190114C in limb mode | KEEP, shorten from 231 to ~130 words. The campaign adds evidence: the catalog's GBM-window flux times its length is 3.3 times that of its own BEST window |
| Decay tables | KEEP both |

**Result:** appendix text from about 2900 words to about 1400; one displayed equation fewer (Eqs. 1 and 2 stay); about 2 to 2.5 pages shorter.

## New references (each checked on ADS today; the first two also read for the method)
- Liddle 2007, MNRAS 377, L74 (2007MNRAS.377L..74L): gives AICc.
- Ackermann et al. 2014, PhRvD 89, 042001 (2014PhRvD..89d2001A): tabulates the likelihood bin by bin and fits models to it.
- Rolke et al. 2005, NIMPA 551, 493 (2005NIMPA.551..493R): profile-likelihood limits. Title and record checked, text not read.
- Helene 1983, NIMPR 212, 319 (1983NIMPR.212..319H): Bayesian upper limit. Title and record checked, text not read.
- Murphy & van der Vaart 2000, JASA 95, 449 (2000JASA...95..449M): profile likelihood. Title and record checked, text not read.
Already in the bibliography: 1FLGC, 2FLGC, Mattox et al. 1996, Akaike 1974, Ackermann et al. 2012 (IRF paper).

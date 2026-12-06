# v15: method text for the final engine (to apply after the number refresh lands)

Engine v1.0.0 = 9b93263. Two spectral-step changes are not yet described in the paper: the NewMinuit refinement of
spectral-model fits (c2bbc06) and the multi-start of the curved models (9b93263). Both apply only to the spectral
step (src/agenticlat/spectral.py fit_models, polish_newminuit); the window fits keep the ladder of Appendix A.

## 2.2 Spectral models, after "... and \sw{BrokenPowerLaw2}."
\chg{Each spectral-model fit that Minuit completes is refined with NewMinuit, keeping the better likelihood. Because
the likelihood of a curved model can have more than one minimum in its cutoff or break energy, LATENT fits each curved
model from four starting energies spaced logarithmically across the band and keeps the converged fit with the highest
likelihood.}

Source: src/agenticlat/spectral.py (N_STARTS = 4; cut_starts and brk_starts are np.geomspace across the band, bounded
by the highest-energy photon and the parameter limits; best -lnL kept, ties by start order).
Why it is in the paper: without it the same data gave different BrokenPowerLaw2 minima on the Mac and the cluster
(GRB 160625B catalog windows; notes/CAT231_LESSONS.md S1-10, S1-15).

## Table (defaults), Optimizer row: append
\chg{; spectral models refined with NewMinuit, curved models from four starts of the cutoff or break energy}

## Appendix A optimizer sentence (line ~1529): unchanged (it describes the window fits).

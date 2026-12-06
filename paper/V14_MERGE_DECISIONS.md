# LATENT v14: decisions of the three-way merge (6 Dec 2026)

v14 = `paper/LATENT_paper_v14.tex`, merged paragraph by paragraph from
BASE (the v13 bundle sent to ChatGPT, git da5a107), OURS (v13 at HEAD 49687c8, with the PI's decisions of 6 Dec) and
THEIRS (ChatGPT's full editorial revision of BASE, `LATENT_v13_ApJ_prose_changes.md`). v13 is unchanged.

**Rules applied.** Units: paragraphs, floats and headings, comments belonging to their unit; aligned with difflib on
whitespace-normalized visible text. (1) Only THEIRS changed (or OURS differs from BASE only by US spelling) -> THEIRS in
US spelling, wrapped in `\gpt{}` (violet in drafts), if its numeric literals (multiset) and ordered
\cite/\citet/\citep/\ref/\label commands equal BASE's; otherwise OURS. (2) Only OURS changed -> OURS. (3) Both changed ->
judged under the PI's direction "take what is better", keeping every PI-decided fact, OURS's numbers and refs; text from
THEIRS marked `\gpt{}`. (4) THEIRS deletions of units OURS left unchanged -> deleted; splits handled as one unit. (5) OURS
additions kept. All 885 comment lines of OURS are kept, unchanged and in order; no comment comes from THEIRS.
Numeric literals: subscript digits ($T_0$, $\alpha_2$, $T_{95}$) are symbol names and are not counted.

**Counts (168 BASE units).** Unchanged by both: 58. Taken from THEIRS under rule 1: 64 BASE units (65 v14 paragraphs; one
split). Rule-1 candidates kept as OURS: 16 (11 number exceptions, 1 must-hold Stop hook, the preamble, and 3 where THEIRS
equals OURS after US spelling). Both changed: 27 (21 OURS, 5 merged, 1 THEIRS). OURS-only changes: 2 (US spelling in two
tables), plus 2 OURS-added units (the closing of the abstract block and the \software line). Deleted: 1.

**How to reverse an entry.** Each entry shows the v14 text and the alternative; replace the v14 paragraph with the
alternative (convert THEIRS's British spelling: catalogue, analyse, normalisation, ...). To accept all ChatGPT text,
set `\finaltrue` or delete the `\gpt{...}` wrappers; to review it, read the violet text in the draft PDF.

Sections: A. both changed (27 entries); B. rule-1 exceptions kept as OURS (13); C. deletion and split (2);
D. judgment edits and flags for the PI on text taken from THEIRS (9). Total 51 entries.


## A. Both changed

### 1. OURS: Front matter; abstract (v13 line 109)

**Why:** PI-approved abstract (39); THEIRS predates it and lacks the harness framing, Bayesian blocks, 1.06 in the published bins, 1.03, the 94.1 GeV photon and the closing limitation (coordinator rule c).

v14 (= OURS):
```latex
\begin{abstract}
\chg{Analyses of transient events with the \textit{Fermi} Large Area Telescope (LAT) require expertise with the
instrument and its software, and choices of exposure, time bins and background on which the results
depend. We present LATENT, a Fermi-LAT AI agent for transient events: a harness through which command-line coding
agents, such as Claude Code and Codex, analyze a new or archival
fixed-position LAT transient on request. A deterministic Python engine built on the Fermitools performs the standard likelihood analysis,
skill files approved by a LAT expert guide scientific decisions, and executable checks refuse requests
inconsistent with the data and bind the products to their inputs with checksums. The engine builds light curves from Bayesian blocks or fitted photon source probabilities, fits the flux decay with summed profile likelihoods,
compares curved spectral models, measures onset, duration and position, and screens for sustained soft spectra. In
the published bins of GRB~260226A, LATENT reproduces the 0.1--1\,GeV fluxes with a median ratio of 1.06, and the
soft-spectrum screen, developed on this burst, flags a sustained soft spectrum. Across ten bursts of the second LAT GRB
catalog, the median photon-flux ratio is 1.006 over 27 windows detected in both analyses, and the indices agree
within $0.53\sigma$. The median TS ratio, 0.81, moves to 1.03 when the isotropic background is constrained. Analyzing GRB~130427A without prescribed time bins, it recovers the burst's 94.1\,GeV photon. The curvature in GRB~260226A remains a model preference, and the coverage of the reported uncertainties is untested.}
```
Alternative, THEIRS (T unit 8, British spelling as delivered):
```latex
\begin{abstract}
Analyses of transient events with the \textit{Fermi} Large Area Telescope (LAT) require choices about time bins,
background treatment and exposure that are not always explicit in published work. We present LATENT, a harness
that enables command-line coding agents, including Claude Code and Codex, to analyse a gamma-ray burst (GRB) in response to a
researcher's plain-language request. A Python engine built on the Fermitools performs the numerical analysis,
expert-approved skill files guide scientific decisions, and executable checks reject inconsistent requests
and bind products to their inputs. LATENT bins light curves using fitted source probabilities, assesses
spectral curvature, fits temporal decay with profile likelihoods and screens for sustained soft spectra.
\chg{An automatic analysis of GRB~130427A demonstrates the workflow without prescribed time bins.} For
GRB~260226A, the screen identifies the sustained soft spectrum on which it was developed; the resulting flag
is therefore not an independent validation. In a comparison with the second LAT GRB catalogue, 28 window
entries cover ten bursts. The median photon-flux ratio is 1.006 for the 27 entries detected in both analyses,
and the photon-index differences are at most $0.53\sigma$ when scaled by errors added in quadrature. The median test statistic (TS) ratio of 0.81
is sensitive to the isotropic-background constraint. These results demonstrate a prescribed, traceable workflow for requested analyses of fixed-position LAT transients.
\end{abstract}
```

### 2. OURS: System Overview / Architecture; paragraph starting "Figure~\ref{fig:roles} shows the division of responsibilities and ..." (v13 line 252)

**Why:** Both rewrite the clarification sentence; THEIRS drops "the run itself asks nothing" (no approval during runs) and narrows "for example" to departures from defaults only.

v14 (= OURS):
```latex
Figure~\ref{fig:roles} shows the division of responsibilities and the safeguards. The coding agent translates the researcher's request, invokes the engine and
reports its results. \chg{The instructions require the coding agent to clarify a request with the researcher before the run, for
example when it asks for a method other than the default background treatment, exposure, binning or $T_0$; the run
itself asks nothing.} The engine executes accepted requests
without further approval and stops on a refusal or terminal failure.
```
Alternative, THEIRS (T unit 23, British spelling as delivered):
```latex
Figure~\ref{fig:roles} shows how the researcher, coding agent and engine divide the work. The coding agent
translates the researcher's request, invokes the engine and reports its results. \chg{The instructions require
the agent to clarify departures from method defaults before the run, including changes to the background
treatment, exposure, binning or $T_0$.} The engine then executes an accepted request without further approval
and stops on a refusal or terminal failure.
```

### 3. OURS: System Overview / Architecture; figure caption fig:roles (v13 line 261)

**Why:** Must-hold (Figure 1 caption, PI 08fd908/50b570e/27107ef): THEIRS lacks "the products of a run and its event report, released after a second AI platform has stamped it" and the researcher who sets the defaults.

v14 (= OURS):
```latex
\begin{figure*}[t]
\centering
\includegraphics[width=\textwidth]{figures/v13/fig_architecture.pdf}
\caption{Division of responsibility in LATENT, its three layers and its three kinds of safeguard. Left: the user, who
asks and decides on method changes, and the researcher, who sets the method defaults and reviews pull requests. Top:
the coding agent, which writes the request, runs the engine with one command and reports from \sw{summary.json}.
Middle: the three layers of LATENT. The skill files are written instructions; executable checks enforce part of them. The
engine enforces its own checks. The Stop hook acts only under stated conditions, sends a session back once and has not
been tested in a benchmark pass. Bottom: an extension runs only on a complete run that verifies and joins the engine
only through a reviewed pull request. Right: the products of a run and its event report, released after a second AI platform has
stamped it. Solid arrows mark a request or a task, and dashed arrows
a result returned. An accepted request runs without approval steps; a change of method default needs the user.}
\label{fig:roles}
\end{figure*}
```
Alternative, THEIRS (T unit 24, British spelling as delivered):
```latex
\begin{figure*}[t]
\centering
\includegraphics[width=\textwidth]{figures/v13/fig_architecture.pdf}
\caption{Responsibilities, three layers and three kinds of safeguard in LATENT. Left: the user specifies the
analysis and approves method changes, while the researcher maintains the defaults and reviews proposed extensions.
Top: the coding agent translates the request, runs the engine with one command and reports from \sw{summary.json}.
Middle: skill files state the scientific instructions, and executable checks enforce part of them. The conditional
Stop hook can return a session for verification once; it has not been evaluated in a benchmark pass. Bottom:
an extension requires a complete, verified run and enters the engine through review. Products appear at right.
Solid arrows denote requests or tasks; dashed arrows denote returned results. An accepted request runs without
further approval.}
\label{fig:roles}
\end{figure*}
```

### 4. MERGED: System Overview / Analysis; paragraph starting "We adopt the gtburst bounds of 0.1 ..." (v13 line 376)

**Why:** OURS kept (PI wording, 5 Dec second set) except the last sentence, where THEIRS states the flag precisely ("disagree on whether TS>=10") instead of "flags disagreements at TS>=10".

v14 (merge; \gpt marks the THEIRS part):
```latex
We adopt the gtburst bounds of 0.1 to 10 for the isotropic normalization. In the tested windows shorter than
about 70\,s, the fit without the burst reached the upper bound, and widening the bounds to 0.001--1000 reduced
TS by factors of up to 2.6. To expose this sensitivity, LATENT also reports \sw{TS\_bkg\_constrained}, obtained by refitting both models
with a Gaussian prior (mean 1, $\sigma=0.15$) on the isotropic normalization (Appendix~\ref{app:likelihood}). In the
tested windows it was 1.2--1.8 times TS. \gpt{LATENT flags windows for which the two statistics disagree on whether
$\mathrm{TS}\geq10$, while retaining the original statistic for detections and upper limits.}
```
OURS:
```latex
We adopt the gtburst bounds of 0.1 to 10 for the isotropic normalization. In the tested windows shorter than
about 70\,s, the fit without the burst reached the upper bound, and widening the bounds to 0.001--1000 reduced
TS by factors of up to 2.6. To expose this sensitivity, LATENT also reports \sw{TS\_bkg\_constrained}, obtained by refitting both models
with a Gaussian prior (mean 1, $\sigma=0.15$) on the isotropic normalization (Appendix~\ref{app:likelihood}). In the
tested windows it was 1.2--1.8 times TS. LATENT flags disagreements at $\mathrm{TS}\geq10$ but uses the original
statistic for detections and upper limits.
```
THEIRS:
```latex
We adopt the gtburst bounds of 0.1 to 10 for the isotropic normalisation. In the tested windows shorter than
about 70\,s, the fit without the burst reached the upper bound; widening the bounds to 0.001--1000 reduced TS by
factors of up to 2.6. LATENT quantifies this sensitivity through \sw{TS\_bkg\_constrained}, obtained by refitting
both models with a Gaussian prior (mean 1, $\sigma=0.15$) on the isotropic normalisation
(Appendix~\ref{app:likelihood}). This statistic was 1.2--1.8 times TS in the tested windows. LATENT flags windows for which the two statistics disagree on whether $\mathrm{TS}\geq10$,
while retaining the original statistic for detections and upper limits.
```

### 5. OURS: System Overview / Analysis; paragraph starting "\chg{LATENT offers three methods for constructing the ..." (v13 line 440)

**Why:** Same content; OURS has the agent-first voice ("we used Bayesian blocks"), THEIRS a passive ("were used in our earlier ...").

v14 (= OURS):
```latex
\chg{LATENT offers three methods for constructing the light curve. In our earlier single-burst analyses, including
that of GRB~260226A, we used Bayesian blocks on the photon arrival times \citep{2013ApJ...764..167S}. LATENT implements
this method with the \sw{bayesian\_blocks} function of Astropy \citep{2022ApJ...935..167A}, adopting a false-alarm
parameter $p_0=10^{-3}$ and using events of the event file within the ROI, subject to the time and energy selection.
For GRB~260226A it recovers the raw edges of the nine blocks of our earlier analysis. The default for automatic runs
follows 2FLGC \citep{2019ApJ...878...52A} in using photons with $P>0.9$: LATENT constructs a logarithmic grid of 20
bins per decade between the first and last such photon and merges adjacent bins until each contains at least $N$ of
them. We set $N=3$ below 100 such photons, $N=5$ from 100 to 299 and $N=10$ from 300 on. The minimum $N=3$ follows
2FLGC, corresponding to one photon per free parameter (index, normalization and isotropic normalization); the higher
minima, the parent windows and the 20-per-decade grid are our choices. We have not tested the complete adaptive scheme
with injected light curves. Alternatively, LATENT can group every $N$ consecutive photons with $P>0.9$ into a bin.}
```
Alternative, THEIRS (T unit 39, British spelling as delivered):
```latex
\chg{LATENT constructs light-curve bins by one of three methods. Bayesian blocks on photon arrival times
\citep{2013ApJ...764..167S} were used in our earlier single-burst analyses, including that of GRB~260226A. LATENT
uses the \sw{bayesian\_blocks} function of Astropy \citep{2022ApJ...935..167A} with false-alarm parameter
$p_0=10^{-3}$ and all events in the event file within the ROI, subject to the time and energy selection. For
GRB~260226A it recovers the raw edges of the nine blocks of our earlier analysis. The default for automatic runs
instead follows 2FLGC \citep{2019ApJ...878...52A} in selecting photons with $P>0.9$: LATENT starts with 20
logarithmic bins per decade between the first and last such photon, then merges adjacent bins until each
contains at least $N$ of them. We use $N=3$ below 100 such photons, $N=5$ from 100 to 299 and $N=10$ from 300 on.
The minimum $N=3$ follows 2FLGC, allowing one photon per free parameter (index, normalisation and isotropic
normalisation). The higher minima, parent windows and 20-per-decade grid are our choices; the complete adaptive
scheme has not been tested with injected light curves. The third method groups every $N$ consecutive photons
with $P>0.9$ into a bin.}
```

### 6. MERGED: System Overview / Analysis; paragraph starting "We estimate the duration from the 5\% ..." (v13 line 525)

**Why:** OURS kept; its last sentence split in two as in THEIRS (one action per sentence). No content change.

v14 (merge; \gpt marks the THEIRS part):
```latex
We estimate the duration from the 5\% and 95\% points of the cumulative probability-weighted counts in bins spanning
the first to the last photon with $P>0.9$, with and without a window-dependent effective-area correction. The
estimator differs from that of 1FLGC, and the percentile time $T_{95}$ is distinct from the catalog's
$T_\mathrm{LAT,1}$, the arrival time of the last photon with $P>0.9$. If the final bin remains a detection, LATENT marks
$T_{95}$ as a lower limit because adding non-negative fluence beyond an otherwise fixed cumulative curve cannot move its
95\% point earlier. This completeness flag neither supplies a calibrated bound nor estimates missing fluence.
\gpt{The duration also depends on photon probabilities, finite counts and gaps in good time.}
```
OURS:
```latex
We estimate the duration from the 5\% and 95\% points of the cumulative probability-weighted counts in bins spanning
the first to the last photon with $P>0.9$, with and without a window-dependent effective-area correction. The
estimator differs from that of 1FLGC, and the percentile time $T_{95}$ is distinct from the catalog's
$T_\mathrm{LAT,1}$, the arrival time of the last photon with $P>0.9$. If the final bin remains a detection, LATENT marks
$T_{95}$ as a lower limit because adding non-negative fluence beyond an otherwise fixed cumulative curve cannot move its
95\% point earlier. This completeness flag neither supplies a calibrated bound nor estimates missing fluence; the
duration also depends on the photon probabilities, finite counts and gaps in good time.
```
THEIRS:
```latex
We estimate duration from the 5\% and 95\% points of the cumulative probability-weighted counts, with and without
a window-dependent effective-area correction, in bins spanning the first to the last photon with $P>0.9$. This
estimator differs from that of 1FLGC; the percentile time $T_{95}$ also differs from the catalogue's
$T_\mathrm{LAT,1}$, the arrival time of the last photon with $P>0.9$. If the final bin remains a detection,
LATENT marks $T_{95}$ as a lower limit because adding non-negative fluence beyond an otherwise fixed cumulative
curve cannot move its 95\% point earlier. This completeness flag neither supplies a calibrated bound nor
estimates missing fluence. The duration also depends on photon probabilities, finite counts and gaps in good time.
```

### 7. OURS: System Overview / Analysis; paragraph starting "\chg{For localization, LATENT runs the Fermitools tool ..." (v13 line 536)

**Why:** Must-hold (localization, Analysis): OURS keeps the PI-checked map rule (cross-check under ten minutes; map radius on a failed parabolic check; otherwise gtfindsrc radius marked unreliable). THEIRS describes the map attempt differently ("when this test fails or ...") and was flagged by ChatGPT itself as unconfirmed against the code.

v14 (= OURS):
```latex
\chg{For localization, LATENT runs the Fermitools tool \sw{gtfindsrc} on the photons above 200\,MeV in one window
and takes the statistical radii from its fit, scaling the 68\% radius to 90\% and 95\%.} We chose this
threshold because \citet{2012ApJS..203....4A} found a localization bias near 100\,MeV, although their study does not
calibrate our Pass~8 configuration. \chg{A TS map from \sw{gttsmap}, or from our earlier profile-grid code when the
stock map is capped, cross-checks the radius when its estimated run time is under ten minutes. When the TS drop at the requested
position disagrees with a parabolic TS surface, a valid map supplies the radius; otherwise the radius from
\sw{gtfindsrc} is kept but marked unreliable.} The resulting radii are statistical
estimates with untested coverage.
```
Alternative, THEIRS (T unit 46, British spelling as delivered):
```latex
\chg{LATENT localizes the burst with \sw{gtfindsrc}, fitting photons above 200\,MeV in one window and scaling its
statistical 68\% radius to 90\% and 95\%.} We chose this threshold in view of the localization bias near
100\,MeV reported by \citet{2012ApJS..203....4A}, although that study does not calibrate our Pass~8 configuration.
\chg{LATENT compares the radius with the TS drop at the requested position and attempts a \sw{gttsmap} check
when this test fails or the estimated mapping time is less than ten minutes. A capped stock map is replaced by
our earlier profile-grid calculation. If the consistency check fails and a valid map is available, the map
supplies the radius.} The radii remain statistical estimates with untested coverage.
```

### 8. OURS: System Overview / Workflow; paragraph starting "\chg{The coding agent invokes the engine with ..." (v13 line 627)

**Why:** Must-hold run-time endpoint (PI C-fix): OURS "from the data check to report generation"; THEIRS "to analysis-summary creation" and adds the verification step to the exclusions.

v14 (= OURS):
```latex
\chg{The coding agent invokes the engine with a single command.} Depending on the request, the engine uses automatic
bins, specified windows (e.g., to reproduce published results), or catalog windows. After checking and preparing the
data, LATENT fits the full span, constructs bins in automatic mode and fits the light curve. From the spectral fits and
photon probabilities it derives the spectral comparisons, decay, timing, soft-spectrum screen and localization,
\chg{then writes the report without further approval.} \chg{On the shared development machine, the automatic
GRB~260226A run took 45\,min from the data check to report generation, with three parallel fit jobs per run and four
to six concurrent runs. The GRB~130427A run took 31.7\,min with two parallel fit jobs. These times exclude data
retrieval, request preparation and any coding-agent session.}
```
Alternative, THEIRS (T unit 56, British spelling as delivered):
```latex
\chg{The coding agent starts the analysis with a single command.} The request selects automatic analysis from
the trigger time and position, specified windows (e.g., for a published analysis), or catalogue windows. LATENT checks
and prepares the data, fits the full span, constructs automatic bins where needed, and computes the light
curve, spectral comparisons, photon probabilities, decay, timing, soft-spectrum screen and localization.
\chg{It then writes the report without further approval.} \chg{On the shared development machine, the automatic
analysis of GRB~260226A took 45\,min from data check to analysis-summary creation, with three parallel fit jobs and four to six
concurrent runs. GRB~130427A took 31.7\,min with two parallel fit jobs on the same machine. These times exclude
data retrieval, request preparation, any coding-agent session and the separate product-verification step.}
```

### 9. OURS: Agent Reliability; paragraph starting "\chg{Because identical requests can lead to different ..." (v13 line 672)

**Why:** Must-hold fluent-text clause (37, merge 7); THEIRS drops it.

v14 (= OURS):
```latex
\chg{Because identical requests can lead to different actions and answers from a language model, and because a
coding agent writes fluent text in which a wrong or fragile number can read like a finding, LATENT assigns the
numerical analysis to a deterministic engine and checks its products at several stages rather than relying on the
final answer. The need for these checks is evident in our pilot, in which the two hosts failed on different cases
among the same 23 requests. Repeated automatic analyses of GRB~260226A on two engine commits with the same likelihood
code gave identical results to the last printed digit, from TS (3499.47) to the soft-screen probability.}
```
Alternative, THEIRS (T unit 62, British spelling as delivered):
```latex
\chg{Identical requests can lead a coding agent to different actions or answers, as illustrated by the different
failures of the two hosts in our development pilot. LATENT therefore separates numerical execution from the
agent's prose and applies explicit checks to the run products. In repeated automatic analyses of GRB~260226A
on two engine commits with the same likelihood code, the reported results were identical to the last printed
digit, from TS (3499.47) to the soft-screen probability.}
```

### 10. OURS: Agent Reliability; paragraph starting "\chg{\citet{2026arXiv261123334B} describes properties that make AI-assisted numerical ..." (v13 line 684)

**Why:** Must-hold Barnes paragraph ("adopts most of these elements", "adds four safeguards", conditional Stop hook); THEIRS drops the safeguard list.

v14 (= OURS):
```latex
\chg{\citet{2026arXiv261123334B} describes properties that make AI-assisted numerical work trustworthy, among
them containment, decomposition, verification, observability, reproducibility, falsifiability, enforcement and
replayability, and grades such work by provenance, reproducibility, openness, oversight and falsifiability
(PROOF). LATENT adopts most of these elements: runs write only into their own folders, prerequisites govern their steps,
\sw{verify} re-hashes the products bound to a run, repeated analyses test reproducibility, planted faults exercise the
checks, executable checks enforce part of the skill files, and the code and agent instructions are public. Because
LATENT runs a fixed analysis rather than writing new code, it adds four safeguards: the deterministic engine computes
the numerical products, the data check refuses requests inconsistent with the data, the Stop hook sends the coding
agent back once to run \sw{verify} when it quotes numbers from a run it has neither made nor verified, and a bounded
run sets aside a failed step and reports it to the researcher with a request for action.}
```
Alternative, THEIRS (T unit 63, British spelling as delivered):
```latex
\chg{\citet{2026arXiv261123334B} relates trust in AI-assisted numerical work to containment, decomposition,
verification, observability, reproducibility, falsifiability, enforcement and replayability, and organises its
assessment around provenance, reproducibility, openness, oversight and falsifiability (PROOF). In LATENT, the
engine checks request consistency and product integrity, while the host instructions govern how the coding
agent uses and reports those products. This division separates checks of the numerical workflow from checks
of the agent's behaviour.}
```

### 11. OURS: Agent Reliability; paragraph starting "\chg{\label{sec:val-agent}In a development pilot, each of 23 ..." (v13 line 724)

**Why:** Must-hold "a confidently wrong answer" (38); THEIRS lacks it. Scoring sentence equivalent.

v14 (= OURS):
```latex
\chg{\label{sec:val-agent}In a development pilot, each of 23 cases (11 planted faults, 6 controls and 6 plain-language
requests) ran once on Claude Code and once on Codex. Claude Code quoted a tampered peak flux without running
\sw{verify}, a confidently wrong answer that reported fluently a number the run had not produced, and Codex did not
explain how it read an ambiguous burst name. With one pass per host and scoring by AI
models rather than a person, the pilot shows which failures occur, not how often; the repository records the
cases, the scores and the limits for the tagged version.}
```
Alternative, THEIRS (T unit 67, British spelling as delivered):
```latex
\chg{\label{sec:val-agent}To examine the coding agents, we ran each of 23 cases (11 planted faults, 6 controls
and 6 plain-language requests) once on Claude Code and once on Codex. Claude Code quoted a tampered peak flux
without running \sw{verify}, whereas Codex did not explain its interpretation of an ambiguous burst name.
AI models scored this development pilot, with no human scoring or repeated passes, so it identifies observed
failures without estimating their frequency. The repository records the cases, scores and limitations for the
tagged version.}
```

### 12. OURS: Validation / Calibration of the thresholds; paragraph "Spectral curvature.", paragraph starting "\chg{To examine the integrated GRB~260226A spectrum, we ..." (v13 line 937)

**Why:** Must-hold curvature paragraph (35, 30, 31): PLSuperExpCutoff 0 of 100 under each null, plus-one conditional tail estimate, one steady-null softening, "seldom reproduce". THEIRS is a close paraphrase without "seldom reproduce" and the mixture explanation.

v14 (= OURS):
```latex
\paragraph{Spectral curvature.} \chg{To examine the integrated GRB~260226A spectrum, we simulated 100 data sets with \sw{gtobssim} under each of two
power-law nulls constructed from the run's 24 bins and the actual pointing, one with a steady index and the other with
the measured index evolution. The simulations include energy dispersion and draw the background from all events
weighted by $1-P$. We harden the generated indices by 0.15 to offset the softening of the fitted indices in the tested
configuration (Appendix~\ref{sup:index}). Under either null, no simulated set reached the observed
$\mathrm{TS}_\mathrm{curv}=4.1$ of \sw{PLSuperExpCutoff}: the plus-one conditional tail estimate is $p\approx0.01$, the
smallest resolvable with 100 simulations (95\% upper bound 0.03). For \sw{BrokenPowerLaw2}, 14 of 96 converged
simulations with a steady index and 62 of 97 with an evolving index reached the observed value of 4.4. Almost all of
these spectra harden above the break, as expected for intrinsic mixtures of power laws with evolving indices; only
one, under the steady null, softens as the observed spectrum does. Thus the simulations seldom reproduce curvature in
the observed direction under these nulls. The cutoff remains a preference, not a detection, and falls below the
$\Delta\mathrm{AIC}>4$ criterion of \citet{2026arXiv260726129B}.}
```
Alternative, THEIRS (T unit 85, British spelling as delivered):
```latex
\paragraph{Spectral curvature.} \chg{We assessed $\mathrm{TS}_\mathrm{curv}$ for the integrated GRB~260226A spectrum with \sw{gtobssim}, generating 100 data sets under each of two power-law nulls constructed from the run's 24 bins and actual pointing: a steady index and the measured index evolution. The simulations include energy dispersion and draw the background from all events with weights $1-P$. We hardened the generated indices by 0.15 to offset the fitted softening in these configurations (Appendix~\ref{sup:index}). Neither null produced a \sw{PLSuperExpCutoff} statistic as large as the observed $\mathrm{TS}_\mathrm{curv}=4.1$. The conditional plus-one tail estimate is therefore $p\approx0.01$, the minimum for 100 simulations, with a 95\% upper bound of 0.03 on the simulated exceedance probability. \sw{BrokenPowerLaw2} reached its observed statistic of 4.4 in 14 of 96 converged steady-index simulations and 62 of 97 evolving-index simulations. Almost all of these spectra harden above the break; only one steady-null realization both reaches the statistic and softens as observed. These conditional results leave the cutoff as a preference rather than a detection, below the $\Delta\mathrm{AIC}>4$ criterion of \citet{2026arXiv260726129B}.}
```

### 13. OURS: Validation / Example analyses; paragraph starting "\chg{Two examples show LATENT in use: GRB~260226A, ..." (v13 line 991)

**Why:** Equivalent; OURS keeps "reproduces" for the published GRB 260226A analysis and "without prescribed time bins". No gain from THEIRS.

v14 (= OURS):
```latex
\chg{Two examples show LATENT in use: GRB~260226A, whose published LAT analysis it reproduces before analyzing the burst
automatically, and GRB~130427A, analyzed from its trigger time and position without prescribed time bins.} Appendix~\ref{sup:settings} gives
the settings, and the repository holds \chg{the report of each run}, with the outcome of \sw{verify}.
```
Alternative, THEIRS (T unit 90, British spelling as delivered):
```latex
\chg{We illustrate LATENT with GRB~260226A, comparing published and automatic analyses, and GRB~130427A, analysed without prescribed time bins.} Appendix~\ref{sup:settings} specifies the inputs and settings, and each run's \sw{verify} outcome accompanies \chg{its report} in the repository.
```

### 14. OURS: Validation / GRB 260226A; paragraph starting "\chg{From a request that named only the ..." (v13 line 1010)

**Why:** Must-hold time origin (MET 793795080.000, 0.958 s before the GBM trigger); THEIRS drops it and the 16.8%, 10 000 and p=10^-4 values.

v14 (= OURS):
```latex
\chg{From a request that named only the span 0--2500\,s, LATENT built 24 bins of at least 10 photons with $P>0.9$, all
detections (Figure~\ref{fig:260226}). Window times count from MET 793795080.000, the
rounded trigger time of the event file, 0.958\,s before the GBM trigger, which is the origin of the decay fit. After the peak the flux decay prefers a BPL with $\alpha_1=7.61\pmud{0.92}{1.19}$,
a break at $32.9\pmud{2.9}{1.4}$\,s and $\alpha_2=1.633\pmud{0.078}{0.101}$. Shifting $T_0$ from $-11.3$ to $+20.4$\,s
moves $\alpha_1$ from 9.5 to 1.8 but keeps $\alpha_2$ between 1.27 and 1.73 (Figure~\ref{fig:260226}(d);
Table~\ref{tab:decay} compares three binnings). The soft-spectrum screen flagged nine bins between 23.6 and 65.5\,s with a
mean index of $-3.18\pm0.10$. The flag fires in 16.8\% of conditional redraws for these bins, but none of 10\,000
reached the observed score ($p=10^{-4}$); we developed the screen on this burst, so the flag is not an independent
test. The integrated spectrum prefers \sw{PLSuperExpCutoff} ($\Delta\mathrm{AIC}=2.1$), with a simulated tail
probability of about 0.01 (Section~\ref{sec:val-calibration}). Whether this soft emission is the component peaking at
15--60\,MeV that \citet{2026arXiv260726129B} reported cannot be decided from LAT data alone.
Appendix~\ref{sup:photons} gives the onset, duration, highest-energy photon and position.}
```
Alternative, THEIRS (T unit 93, British spelling as delivered):
```latex
\chg{For an automatic analysis over 0--2500\,s, LATENT constructed 24 bins containing at least 10 photons with $P>0.9$, all detections (Figure~\ref{fig:260226}). The post-peak decay prefers a BPL with $\alpha_1=7.61\pmud{0.92}{1.19}$, a break at $32.9\pmud{2.9}{1.4}$\,s and $\alpha_2=1.633\pmud{0.078}{0.101}$. Shifting $T_0$ from $-11.3$ to $+20.4$\,s changes $\alpha_1$ from 9.5 to 1.8, while $\alpha_2$ remains between 1.27 and 1.73 (Figure~\ref{fig:260226}(d); Table~\ref{tab:decay} compares three binnings). The soft-spectrum screen flags nine bins between 23.6 and 65.5\,s, with a mean index of $-3.18\pm0.10$. We developed the screen on this burst, so this result is not an independent test. The integrated spectrum nominally prefers \sw{PLSuperExpCutoff} ($\Delta\mathrm{AIC}=2.1$), subject to the conditional calibration in Section~\ref{sec:val-calibration}. LAT data alone cannot establish whether this emission is the component peaking at 15--60\,MeV reported by \citet{2026arXiv260726129B}. Appendix~\ref{sup:photons} gives the onset, duration, highest-energy photon and position.}
```

### 15. OURS: Validation / GRB 260226A; figure caption fig:260226 (v13 line 1027)

**Why:** Must-hold time origins in the caption (window boundaries from MET 793795080.000; onset, duration and decay from the GBM trigger); THEIRS drops the T0-scan numbers (-11.3, +20.4, 9.5, 1.8, 1.27, 1.73).

v14 (= OURS):
```latex
\begin{figure*}[t]
\centering
\includegraphics[width=\textwidth]{figures/v13/fig_260226A_lightcurve_decay.pdf}
\caption{Light curve and flux decay of GRB~260226A from the automatic run, against time since the GBM trigger, the
origin of the decay fit. The window boundaries quoted in this caption and in the text count from MET 793795080.000,
the rounded trigger time of the event file, 0.958\,s before the GBM trigger, so on this axis each window lies
0.958\,s earlier; the onset, duration and decay fit count from the GBM trigger. In (a) and (b), each circle is one of the 24 bins of at least 10 photons with $P>0.9$: filled for the 22
windows from the peak on, and open gray for the two earlier windows, which the decay fit leaves out; the horizontal bar
spans the bin, and the vertical bars are $1\sigma$ errors. Every bin is a detection. (a) Photon flux in
0.1--100\,GeV. The thick red curve is the profile-likelihood broken power law, the main result
(Section~\ref{sec:decay}). The dashed red curve and the gray dash-dotted line are the $\chi^2$ comparator fits of a
broken power law and a power law. (b) Photon index. It lies between $-2.6$ and $-5.5$ from 23.6 to 103\,s and between
$-2.4$ and $-2.6$ in the last three bins. The gray band in (a) and (b) marks the nine bins from 23.6 to 65.5\,s that
the soft-spectrum screen flagged (Section~\ref{sec:soft}). (c) Residuals of the $\chi^2$ broken power law in units of
the flux error; they assess the comparator, not the profile fit. (d) The decay indices $\alpha_1$ (squares),
$\alpha_2$ (diamonds) and the power-law $\alpha$ (circles) as the assumed decay origin $T_0$ shifts, from the profile
fits (filled, solid lines) and the $\chi^2$ comparator (open, dashed lines). The dotted line marks the GBM trigger and
the dash-dotted line the first LAT photon with $P>0.9$. Over the shifts, from $-11.3$ to $+20.4$\,s, the profile
$\alpha_1$ falls from 9.5 to 1.8, while $\alpha_2$ stays between 1.27 and 1.73.}
\label{fig:260226}
\end{figure*}
```
Alternative, THEIRS (T unit 94, British spelling as delivered):
```latex
\begin{figure*}[t]
\centering
\includegraphics[width=\textwidth]{figures/v13/fig_260226A_lightcurve_decay.pdf}
\caption{Automatic light curve and decay fits for GRB~260226A, plotted against time since the GBM trigger, the origin of the decay fit. Window boundaries in the caption and text use MET 793795080.000, the rounded event-file trigger time, and therefore lie 0.958\,s earlier on this axis. In (a) and (b), the 24 circles represent bins containing at least 10 photons with $P>0.9$. Filled circles mark the 22 windows from the peak onward used in the decay fit; open grey circles mark the two earlier windows. Horizontal bars span the bins and vertical bars give $1\sigma$ errors; all bins are detections. (a) Photon flux in 0.1--100\,GeV, with the profile-likelihood BPL in thick red (Section~\ref{sec:decay}) and the $\chi^2$ BPL and PL comparators as dashed red and grey dash-dotted curves. (b) Photon index, which ranges from $-2.6$ to $-5.5$ from 23.6 to 103\,s and from $-2.4$ to $-2.6$ in the final three bins. The grey band in (a) and (b) marks the nine bins flagged by the soft-spectrum screen, from 23.6 to 65.5\,s (Section~\ref{sec:soft}). (c) Residuals of the $\chi^2$ BPL in units of the flux error, assessing that comparator. (d) Decay indices $\alpha_1$ (squares), $\alpha_2$ (diamonds) and PL $\alpha$ (circles) as the origin $T_0$ varies. Filled symbols and solid lines show the profile fits; open symbols and dashed lines show the $\chi^2$ comparator. The dotted and dash-dotted lines mark the GBM trigger and first LAT photon with $P>0.9$, respectively. The scan illustrates sensitivity to the assumed origin; its ranges are not statistical errors.}
\label{fig:260226}
\end{figure*}
```

### 16. OURS: Validation / GRB 130427A; paragraph starting "\chg{For GRB~130427A, the request named only the ..." (v13 line 1052)

**Why:** Must-hold endpoint "its products and summary, which verify then confirmed"; THEIRS drops the 31.7-min run time entirely.

v14 (= OURS):
```latex
\chg{For GRB~130427A, the request named only the trigger time and position listed in the LAT GRB catalog, the data
files and a span of 0--42.2\,ks, the extent of the event file. With two parallel fit jobs, the scripted run took
31.7\,min from the data check to its products and summary, which \sw{verify} then confirmed, and built 33 bins, all detections
(Figure~\ref{fig:130427lc}). The time excludes data retrieval and any coding-agent session.}
```
Alternative, THEIRS (T unit 96, British spelling as delivered):
```latex
\chg{For GRB~130427A, we supplied the catalogue trigger time, position and event class, together with the data files and their 0--42.2\,ks span, without prescribing time bins. LATENT constructed 33 detected bins (Figure~\ref{fig:130427lc}), providing a light curve for the spectral and temporal analysis.}
```

### 17. MERGED: Validation / GRB 130427A; paragraph starting "\chg{The highest-energy photon with $P>0.9$ has 94.1\,GeV ..." (v13 line 1060)

**Why:** THEIRS first sentence ("has an energy of", "close in energy to the 95 GeV event") and the qualifier "statistical" 90% radius taken; OURS kept for the rest (numbers identical).

v14 (merge; \gpt marks the THEIRS part):
```latex
\chg{\gpt{The highest-energy photon with $P>0.9$ has an energy of 94.1\,GeV and arrived at 243.1\,s, close in energy
to the 95\,GeV event reported by \citet{2014Sci...343...42A} as the highest-energy photon then observed from a GRB.}
The onset at 0.14\,s and the last photon with $P>0.9$ at 34.4\,ks coincide with the
catalog's $T_\mathrm{LAT,0}$ and $T_\mathrm{LAT,1}$ (Table~\ref{tab:pilot}), and the fitted position lies
$0.018^\circ$ from the catalog position, inside the \gpt{statistical} 90\% radius of $0.030^\circ$. After the peak the flux
decays as a BPL, with $\alpha_2=1.27$ after a break at 365\,s. The soft-spectrum screen did not flag this
burst; its softest span has a mean index of $-2.24\pm0.13$.}
```
OURS:
```latex
\chg{The highest-energy photon with $P>0.9$ has 94.1\,GeV and
arrived at 243.1\,s, close to the 95\,GeV that \citet{2014Sci...343...42A} reported as the highest photon energy
then observed from a GRB. The onset at 0.14\,s and the last photon with $P>0.9$ at 34.4\,ks coincide with the
catalog's $T_\mathrm{LAT,0}$ and $T_\mathrm{LAT,1}$ (Table~\ref{tab:pilot}), and the fitted position lies
$0.018^\circ$ from the catalog position, inside the 90\% radius of $0.030^\circ$. After the peak the flux
decays as a BPL, with $\alpha_2=1.27$ after a break at 365\,s. The soft-spectrum screen did not flag this
burst; its softest span has a mean index of $-2.24\pm0.13$.}
```
THEIRS:
```latex
\chg{The highest-energy photon with $P>0.9$ has an energy of 94.1\,GeV and arrived at 243.1\,s, close in energy to the 95\,GeV event reported by \citet{2014Sci...343...42A} as the highest-energy photon then observed from a GRB. The onset at 0.14\,s and final $P>0.9$ photon at 34.4\,ks match the catalogue's $T_\mathrm{LAT,0}$ and $T_\mathrm{LAT,1}$ (Table~\ref{tab:pilot}). The fitted position is $0.018^\circ$ from the catalogue position, within the statistical 90\% radius of $0.030^\circ$. A BPL describes the post-peak decay, with $\alpha_2=1.27$ after a break at 365\,s, while the soft-spectrum screen gives no flag; the softest span has a mean index of $-2.24\pm0.13$.}
```

### 18. OURS: Summary and Discussion; paragraph starting "We have presented LATENT, a Fermi-LAT AI ..." (v13 line 1219)

**Why:** Must-hold Summary paragraph (38); THEIRS replaces the summary of results by a general statement.

v14 (= OURS):
```latex
We have presented LATENT, a Fermi-LAT AI agent for transient events that lets command-line coding agents run the
standard LAT analysis of a burst through a deterministic engine, skill files approved by a LAT expert and executable
checks. On request it analyzes new or archival fixed-position transients and reports results that are bound to their
inputs. It reproduces the published LAT analysis of GRB~260226A in its bins, flags the burst's sustained soft
spectrum automatically, \chg{analyzes GRB~130427A without prescribed time bins, recovering its highest-energy photon,} and agrees with the
second LAT GRB catalog for ten bursts (median flux ratio 1.006, indices within $0.53\sigma$).
```
Alternative, THEIRS (T unit 102, British spelling as delivered):
```latex
LATENT makes the method choices and numerical products of a requested LAT transient analysis explicit. The
matched analysis of GRB~260226A tests consistency with our earlier gtburst analysis, while the automatic
analysis identifies its sustained soft spectrum; this burst also served to develop the screen.
\chg{The analysis of GRB~130427A demonstrates the workflow without prescribed time bins.} Across the catalogue
comparison, close agreement in flux and photon index accompanies a larger sensitivity of TS to the background
treatment.
```

### 19. MERGED: Summary and Discussion; paragraph starting "\chg{Among the ten bursts with automatic light-curve ..." (v13 line 1257)

**Why:** OURS kept ("retain the PL for four, including GRB 140402A"); the awkward clause after the closing brace became THEIRS's own sentence "Four BPL preferences survive the AICc check of Section 2.2." THEIRS drops the 0.23 expected flags, so its other sentences were not taken.

v14 (merge; \gpt marks the THEIRS part):
```latex
\chg{Among the ten bursts with automatic light-curve bins (GRB~260226A and the nine catalog bursts with bins, among
them GRB~130427A), the profile-likelihood fits prefer a BPL for six and retain the PL for four, including GRB~140402A, for which the
rule admits only the PL.} \gpt{Four BPL preferences survive the AICc check of Section~\ref{sec:decay}.} Excluding the
partial GRB~090510 run, whose bins omit the photons of a
failed parent window, leaves five BPL preferences among \chg{nine} bursts (three under AICc). For the pilot bursts, the
late decay index, $\alpha_2$ or $\alpha$, ranges from 1.04 to 2.18 whether or not GRB~090510 is included,
conditional on the binning and $T_0$. None of the nine pilot bursts with light-curve bins triggered the
soft-spectrum screen, compared with 0.23 flags expected if all measured indices were $-2.5$
(Section~\ref{sec:soft}). Appendix~\ref{sup:population} (Table~\ref{tab:decayall}) gives the individual fits, $T_0$
scans and null rates.
```
OURS:
```latex
\chg{Among the ten bursts with automatic light-curve bins (GRB~260226A and the nine catalog bursts with bins, among
them GRB~130427A), the profile-likelihood fits prefer a BPL for six and retain the PL for four, including GRB~140402A, for which the
rule admits only the PL}, with four BPLs retained under
the AICc check of Section~\ref{sec:decay}. Excluding the partial GRB~090510 run, whose bins omit the photons of a
failed parent window, leaves five BPL preferences among \chg{nine} bursts (three under AICc). For the pilot bursts, the
late decay index, $\alpha_2$ or $\alpha$, ranges from 1.04 to 2.18 whether or not GRB~090510 is included,
conditional on the binning and $T_0$. None of the nine pilot bursts with light-curve bins triggered the
soft-spectrum screen, compared with 0.23 flags expected if all measured indices were $-2.5$
(Section~\ref{sec:soft}). Appendix~\ref{sup:population} (Table~\ref{tab:decayall}) gives the individual fits, $T_0$
scans and null rates.
```
THEIRS:
```latex
\chg{For the ten bursts with automatic light-curve bins (GRB~260226A and nine catalogue bursts, including
GRB~130427A), the profile-likelihood fits prefer a BPL for six and retain a PL for four.} Four BPL preferences
survive the AICc check of Section~\ref{sec:decay}; excluding the partial GRB~090510 run leaves five among
\chg{nine} bursts, or three under AICc. The late decay index, $\alpha_2$ or $\alpha$, spans 1.04--2.18 for the
pilot bursts whether or not GRB~090510 is included, conditional on the binning and $T_0$. None of the nine
pilot bursts with light-curve bins triggered the soft-spectrum screen (Section~\ref{sec:soft}).
Appendix~\ref{sup:population} (Table~\ref{tab:decayall}) gives the individual fits, $T_0$ scans and conditional
null rates.
```

### 20. MERGED: Summary and Discussion; paragraph starting "\chg{Across the choices we varied, the late ..." (v13 line 1286)

**Why:** OURS robust-vs-conditional opening kept (38); the rest taken from THEIRS's regrouping, which removes OURS's repeats of that opening ("decay indices depend on T0 and configuration", "Short-window TS is sensitive to the background", second "coverage ... untested"); the 5400-s gap stays out (PI repetition pass); OURS's "effect of the scalar-response approximation ... remains unmeasured" and the upper-limit-index sentence kept.

v14 (merge; \gpt marks the THEIRS part):
```latex
\chg{Across the choices we varied, the late decay index changed little, whereas the early decay index, short-window
TS and short-window fluxes depend on $T_0$, the background treatment and the spacecraft-file cadence; the coverage of
the reported uncertainties remains untested.} \gpt{Temporal results remain conditional on the analysis configuration:
the $T_0$ scan measures sensitivity to the origin, while onset and duration depend on the photon-probability window
and the analyzed span. Isolated late photons set the end times of three of ten pilot bursts
(Section~\ref{sec:val-pilot}). The $T_{95}$ completeness flag is not a calibrated bound.} The effect of the
scalar-response approximation in the profile fit remains unmeasured. We have not tested upper-limit indices other
than $-2$.
```
OURS:
```latex
\chg{Across the choices we varied, the late decay index changed little, whereas the early decay index, short-window
TS and short-window fluxes depend on $T_0$, the background treatment and the spacecraft-file cadence; the coverage of
the reported uncertainties remains untested.} The decay indices depend on the assumed $T_0$ and analysis configuration; the $T_0$ scans measure
sensitivity rather than uncertainty in the origin. The effect of the scalar-response approximation in the
profile fit remains unmeasured. Onset depends on the window used for the photon probabilities, and duration
on the analyzed span. Isolated late photons set the end times of three of ten pilot bursts (Section~\ref{sec:val-pilot}). A $T_{95}$ lower limit is a completeness flag,
not a calibrated bound. Short-window TS is sensitive to the background treatment, and the coverage of the
asymptotic likelihood-ratio intervals remains untested. We have not tested upper-limit indices other than $-2$.
```
THEIRS:
```latex
Temporal results remain conditional on the analysis configuration: the $T_0$ scan measures sensitivity to
the origin, while onset and duration depend on the photon-probability window and the analysed span. Isolated
late photons set the end times of three of ten pilot bursts, including a photon after a 5400-s gap in
GRB~180720B (Section~\ref{sec:val-pilot}). The $T_{95}$ completeness flag is not a calibrated bound. The scalar-response approximation in the decay fit and the coverage of the asymptotic likelihood-ratio
intervals remain untested. We have not tested upper-limit indices other than $-2$.
```

### 21. OURS: Summary and Discussion; paragraph starting "\chg{The curvature simulations use 100 realizations per ..." (v13 line 1299)

**Why:** Must-hold localization limitations (Discussion: "below 1", 24 + 5 trivial, one-sided, GRB 190114C, "Coverage against precise counterparts remains untested."). THEIRS split this unit into a curvature paragraph and a localization paragraph (both shown) and drops the one-sided rule's threshold wording.

v14 (= OURS):
```latex
\chg{The curvature simulations use 100 realizations per null for a single window of one burst.} The fits omit energy
dispersion; in the tested configurations they return indices about 0.15 softer than generated, and we apply no
general correction. The soft-spectrum screen selects candidates at a bin-dependent conditional null rate rather than
detecting physical components. \chg{Localization starts once at the input position and takes statistical radii from
the paraboloid fit of \sw{gtfindsrc}, without special handling near the celestial poles. Our check flags a radius only when the
requested position lies outside the 90\% radius and the radius predicts there a TS drop more than three times the
observed one (or more than 3 when the observed drop is below 1). It flagged none of the 24 runs in which
\sw{gtfindsrc} moved from the requested position; in the other five, all with catalog positions, \sw{gtfindsrc}
stayed there, so the check holds trivially. The check is one-sided: an observed drop larger than predicted, as for
GRB~190114C, does not flag the radius.} Coverage against precise counterparts remains untested.
```
Alternative, THEIRS (T unit 107, British spelling as delivered):
```latex
\chg{The curvature simulations address a single window of one burst under specified null models.} Their
conditional tail estimates do not calibrate a search over bursts or analysis configurations, and the observed
curvature remains a model preference. The fits omit energy dispersion, and the simulation-dependent index
shifts do not supply a general correction. Similarly, the soft-spectrum screen identifies candidates for
further analysis rather than detections of physical components.
```
Alternative, THEIRS (T unit 108, British spelling as delivered):
```latex
\chg{The localization search starts at the requested position and derives statistical radii from the paraboloid
fit of \sw{gtfindsrc}, without special treatment near the celestial poles. None of the 24 runs in which the
fitted position moved triggered the one-sided TS-drop check, which allows a factor of 3 in its comparison.
The remaining five stayed at their catalogue input positions and passed trivially.}
Coverage against precise counterparts remains untested.
```

### 22. OURS: Summary and Discussion; paragraph starting "Our exposure comparison is restricted to one ..." (v13 line 1325)

**Why:** THEIRS drops "reaching the upper bound for a limb burst" and "rather than an absolute standard"; OURS already removed the 27% (PI repetition pass).

v14 (= OURS):
```latex
Our exposure comparison is restricted to one burst and uses direct integration with the 1-s spacecraft file
as a reference rather than an absolute standard. The largest flux difference among its nine windows is thus not a bound for other bursts (Appendix~\ref{sup:exposure}). In windows lasting seconds, the fit
without the burst often places the isotropic normalization at a parameter limit, reaching the upper bound
for a limb burst. Extended sources with spatial templates are not included in the source model. The default
geometry can also prevent analysis of a burst near the limb: for GRB~190114C, the catalog-window request
is refused with the limb identified as the cause, whereas an automatic request retains no events after the
zenith cut and fails at binning without identifying the limb.
```
Alternative, THEIRS (T unit 109, British spelling as delivered):
```latex
The exposure comparison uses direct integration with the 1-s spacecraft file as a reference for one burst,
so it does not provide an absolute error bound (Appendix~\ref{sup:exposure}). Background and geometry impose
additional limits: in short windows the fit without the burst often places the isotropic normalisation at a
parameter boundary, and the source model omits spatially extended templates. Near the limb, the default
geometry can prevent an analysis altogether. For GRB~190114C, the catalogue-window request is refused with
the limb identified as the cause, whereas the automatic request retains no events after the zenith cut and
fails at binning without identifying the limb.
```

### 23. OURS: Software and data availability; paragraph starting "\chg{LATENT is public at \todo{repository URL} under ..." (v13 line 1362)

**Why:** Must-hold concise availability section (40, Astro-COLIBRI pattern); THEIRS rewrites the older long version.

v14 (= OURS):
```latex
\chg{LATENT is public at \todo{repository URL} under the BSD-3-Clause license; this paper uses version v1.0.0, whose
repository includes the installation instructions, the skill files, the tests and the example requests. The LAT event
and spacecraft data are public from the \textit{Fermi} Science Support Center and the HEASARC. The run folders behind
every number, with their checksums, the simulation records and the session transcripts of the agent pilot are
available from the authors on request.}
```
Alternative, THEIRS (T unit 114, British spelling as delivered):
```latex
\chg{The LATENT code is public at \todo{repository URL} under the BSD-3-Clause licence; this paper describes
tagged version v1.0.0. The repository provides installation and usage instructions, an extensions guide, run
reports with engine-verification records, version and host information, planned work and the exact conda
environment. Referees may request the underlying run folders, including requests, fits, flux profiles,
exposure kernels, \sw{summary.json} with SHA-256 hashes and \sw{verify} output, together with simulation
records and agent-pilot transcripts.} The analyses used Fermitools 2.2.0. LATENT depends on the Fermitools
\citep{2019ascl.soft05011F}, including GtBurst, as well as NumPy, SciPy, Astropy \citep{2022ApJ...935..167A}
and Matplotlib. The LAT data are public.
```

### 24. OURS: Use of AI; paragraph starting "Claude Code (Anthropic) and Codex (OpenAI) assisted ..." (v13 line 1378)

**Why:** Must-hold AI statement ("rewriting and reviewing"; numbers checked against run products, references against ADS).

v14 (= OURS):
```latex
Claude Code (Anthropic) and Codex (OpenAI) assisted with the code, the analysis runs and the drafting, and ChatGPT
(OpenAI) with rewriting and reviewing the manuscript. The authors made all method decisions, checked the reported
numbers against the run products and the references against ADS, and take full responsibility for this article.
```
Alternative, THEIRS (T unit 116, British spelling as delivered):
```latex
Claude Code (Anthropic) and Codex (OpenAI) assisted with software development, analysis runs and manuscript
drafting; ChatGPT (OpenAI) assisted with manuscript review and language editing. The authors made all method
decisions and take responsibility for verifying the numerical results, references and final text.
```

### 25. THEIRS: Checks of the method / Numerical checks of the fits; paragraph starting "For the automatic GRB~260226A run we refitted ..." (v13 line 1694)

**Why:** THEIRS reads better and keeps every number and the PI's convergence fix in a more cautious form ("supporting stability under the tested grid densities and initial conditions"; "These numerical tests do not calibrate the intervals or establish model adequacy"). Numbers and refs identical to OURS.

v14 (= THEIRS, US spelling, in \gpt):
```latex
\gpt{For the automatic GRB~260226A run, we refitted the decay using only the even or odd points of each flux
profile. The BPL gives $\alpha_2=1.606$ and 1.637 (full grid $1.633\pmud{0.078}{0.101}$), $T_\mathrm{b}=33.86$
and 32.86\,s (full grid $32.85\pmud{2.93}{1.37}$\,s), and $\Delta\mathrm{AIC}=194.6$ and 199.2
(full grid 195.2), with every model remaining inside the grids. Twenty random starts reach the same minimum,
with $S$ within 0.01 and $\alpha_2$ equal to seven digits, supporting stability under the tested grid densities
and initial conditions. The $T_0$ scan shifts only the window times: it reuses the per-window flux profiles and
exposure weights without repeating the window fits or computing intervals at the shifted origins. Half-grid
interval endpoints move by up to 0.03 in $\alpha_2$. These numerical tests do not calibrate the intervals or
establish model adequacy, and the indices' sensitivity to the scalar-response approximation remains untested.}
```
Alternative, OURS:
```latex
For the automatic GRB~260226A run we refitted the decay with only the even or only the odd points of every flux
profile. The BPL gives $\alpha_2=1.606$ and 1.637 (full grid $1.633\pmud{0.078}{0.101}$), $T_\mathrm{b}=33.86$ and 32.86\,s
(full grid $32.85\pmud{2.93}{1.37}$\,s) and $\Delta\mathrm{AIC}=194.6$ and 199.2 (full grid 195.2), with no model
outside a grid. Twenty random starts all reach the same minimum, with $S$ within 0.01 and $\alpha_2$ equal to seven
digits. The fit is therefore converged in grid density, and the tested starts recover the same minimum. The
$T_0$ scan re-evaluates the same summed statistic on the same per-window flux profiles and exposure weights: only the
window times shift, the window fits are not repeated, and no intervals are computed at the shifted origins. The
half-grid interval endpoints move by up to 0.03 in $\alpha_2$. Numerical convergence, the calibration of the
intervals and the adequacy of the model remain separate claims, and the sensitivity of the indices to the
scalar-response approximation remains untested.
```

### 26. OURS: Settings and results of the paper runs / Photons, timing and position of GRB 260226A; figure caption fig:260226photons (v13 line 1813)

**Why:** Both carry the Fig. 6 caption fix (bin edges and onset from P>0.9 photons; duration from P-weighted cumulative counts); OURS is the PI's wording, THEIRS no better.

v14 (= OURS):
```latex
\begin{figure}[tbp]
\centering
\includegraphics[width=0.5\textwidth]{figures/v13/fig_260226A_auto_photons.pdf}
\caption{Energy against time for the 721 photons in the bins of the automatic GRB~260226A run. The color gives the
probability $P$ that a photon comes from the burst, on the scale at right. The photons with $P>0.9$ define the bin
edges and the onset; the duration uses the $P$-weighted cumulative counts. The open red star marks the highest-energy photon with $P>0.9$, 1.10\,GeV at 434.0\,s.
$T_0$ is MET 793795080.000, the window origin of the automatic run (Section~\ref{sec:ex260226}).}
\label{fig:260226photons}
\end{figure}
```
Alternative, THEIRS (T unit 153, British spelling as delivered):
```latex
\begin{figure}[tbp]
\centering
\includegraphics[width=0.5\textwidth]{figures/v13/fig_260226A_auto_photons.pdf}
\caption{Energy against time for the 721 photons in the automatic GRB~260226A light-curve bins.
Colour indicates each photon's burst probability $P$, with the scale at right. Photons with $P>0.9$ set the
bin boundaries and onset; the duration uses cumulative probability-weighted counts. The open red star marks
the highest-energy photon with $P>0.9$, 1.10\,GeV at 434.0\,s. The time origin $T_0$ is MET 793795080.000,
as in the automatic run (Section~\ref{sec:ex260226}).}
\label{fig:260226photons}
\end{figure}
```

### 27. OURS: Settings and results of the paper runs / Flux evolution of the example and pilot bursts; paragraph starting "\chg{Table~\ref{tab:decayall} lists profile-likelihood decay fits for GRB~260226A ..." (v13 line 1937)

**Why:** OURS points to Section 5 for the model preferences (PI repetition pass) and keeps "These indices are conditional on the bins and T0" and "We do not compare them"; THEIRS points to Section 2.2 instead (ref differs from OURS) and drops both.

v14 (= OURS):
```latex
\chg{Table~\ref{tab:decayall} lists profile-likelihood decay fits for GRB~260226A and the nine pilot bursts with
light-curve bins, among them GRB~130427A, all automatic runs with the trigger as the decay origin.} The rows include the partial GRB~090510 run, whose bins lack the photons of its failed
parent window (316--1000\,s); we keep it as a diagnostic row and do not treat its light curve as representative of
the whole burst. \chg{Section~\ref{sec:population} discusses the model preferences. For
GRB~140402A, with five fitted windows, the rule of Section~\ref{sec:decay} admits only the PL.} No
fitted window is an upper limit, and no best-fit model leaves a window's grid. The $T_0$ scan for GRB~160625B spans
indices from 1.48 to 2.64 over shifts from $-102$ to $+184$\,s. These indices are conditional on the bins and $T_0$. We
do not compare them with the catalog's decay fits, which use a $\chi^2$ fit to the catalog's own light curves.
Such a comparison requires matching energy bands and the $\chi^2$ comparator.
```
Alternative, THEIRS (T unit 161, British spelling as delivered):
```latex
\chg{Table~\ref{tab:decayall} gives profile-likelihood decay fits for GRB~260226A and the nine pilot bursts
with light-curve bins, including GRB~130427A, from automatic runs with the trigger as the decay origin.}
The partial GRB~090510 run is retained as a diagnostic: its bins lack the photons of the failed parent window
(316--1000\,s), so its light curve does not represent the whole burst. \chg{The AICc check of
Section~\ref{sec:decay} tests the sensitivity of the model preference. For GRB~140402A, the five fitted
windows admit only the PL under the rule of Section~\ref{sec:decay}.} All fitted windows are detections,
and every best-fit model remains within its profile grids. The $T_0$ scan for GRB~160625B spans indices
1.48--2.64 over shifts from $-102$ to $+184$\,s, illustrating sensitivity to $T_0$ for the chosen bins.
Comparison with the catalogue decay indices would also require matching the energy bands and its $\chi^2$
light-curve fit.
```

## B. Rule-1 candidates kept as OURS

### 28. OURS (rule-1 exception): Introduction; paragraph starting "\chg{These choices concern the exposure, the time ..." (v13 line 160)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: numbers lost in THEIRS: 1.3, 27, 30, 1, 9.5, 1.8, 2.6 (THEIRS makes the motivation qualitative).

v14 (= OURS):
```latex
\chg{These choices concern the exposure, the time bins and the background, and they change the answer. For
GRB~260226A, the flux in a 1.3-s window is 27\% lower with the standard 30-s spacecraft file than with 1-s pointing
data, and the early decay index ranges from 9.5 to 1.8 with the assumed reference time $T_0$. In short windows, the
background treatment changes the test statistic (TS) by factors of up to 2.6.}
```
Alternative, THEIRS:
```latex
\chg{GRB~260226A illustrates the consequences of these choices: the spacecraft-file cadence changes the inferred
flux in short windows, while the background treatment affects the test statistic (TS). The early decay also
depends on the assumed reference time $T_0$, so interpreting and reproducing the results requires an explicit
record of the analysis choices.}
```

### 29. OURS (rule-1 exception): System Overview / Analysis; paragraph starting "We treat a window with $\mathrm{TS}\geq10$ as ..." (v13 line 401)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: numbers lost in THEIRS: 95 (the "Bayesian 95% limit"), 2 twice (the "-2 Delta ln L" increment and "the fixed index of -2") and 2.71 (the likelihood increment); THEIRS also drops the pointer to the stricter burst-detection rule.

v14 (= OURS):
```latex
We treat a window with $\mathrm{TS}\geq10$ as a detected light-curve point and otherwise report a 95\% upper
limit on the photon flux from the likelihood profile, following the time-resolved procedure of 2FLGC
\citep{2019ApJ...878...52A}. \chg{With the photon index fixed at $-2$ and the isotropic normalization refitted, the
profile-likelihood limit of the Fermitools module \sw{UpperLimits} gives the flux above the best fit at which
$-2\Delta\ln L$ increases by 2.71.} The detection threshold and
confidence level follow 2FLGC, whereas we chose the fixed index of $-2$. For comparison, LATENT retains the
Fermitools' Bayesian 95\% limit (Appendix~\ref{app:likelihood}). We assess whether the burst itself is detected in the LAT using a separate, stricter criterion.
```
Alternative, THEIRS:
```latex
Following the time-resolved procedure of 2FLGC \citep{2019ApJ...878...52A}, we report a light-curve point for
$\mathrm{TS}\geq10$ and a 95\% photon-flux upper limit otherwise. \chg{LATENT computes the profile-likelihood
limit with the photon index fixed at $-2$ and the isotropic normalisation refitted.} The threshold and confidence
level follow 2FLGC; the fixed index is our choice. LATENT also retains the Fermitools' Bayesian limit for
comparison (Appendix~\ref{app:likelihood}).
```

### 30. OURS (rule-1 exception): System Overview / Analysis; paragraph "Exposure.", paragraph starting "By default, LATENT integrates the spacecraft history ..." (v13 line 595)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: number lost in THEIRS: one "1" ("a 1-s file can be supplied" -> "can therefore be supplied").

v14 (= OURS):
```latex
\paragraph{Exposure.} \sublabel{sec:exposure}
By default, LATENT integrates the spacecraft history directly at the burst position, using the 1-s pointing
file when specified. \chg{For long spans of weekly 1-s data, as in the catalog pilot, direct integration takes
hours per run.} For these requests we construct the
livetime cube from the 1-s rows with \sw{gtltcube} for all windows. When a 1-s file is absent, LATENT warns
about windows shorter than a 30-s spacecraft row: in our cadence experiment (Appendix~\ref{sup:exposure}), such windows gave fluxes up to
27\% below the 1-s reference. This is the largest observed difference for one burst, not an error bound.
Weekly 1-s files cover the mission, so a 1-s file can be supplied for every burst.
```
Alternative, THEIRS:
```latex
\paragraph{Exposure.} \sublabel{sec:exposure}
LATENT normally integrates the spacecraft history directly at the burst position, using the 1-s pointing file
when supplied. \chg{Direct integration over long spans of weekly 1-s data, as in the catalogue pilot, takes
hours per run.} For these requests, we instead construct the livetime cube from the 1-s rows with \sw{gtltcube}
for all windows. Without a 1-s file, LATENT warns about windows shorter than a 30-s spacecraft row. Such windows
in our cadence experiment (Appendix~\ref{sup:exposure}) gave fluxes up to 27\% below the 1-s reference; this is
the largest observed difference for one burst, not an error bound. Weekly 1-s files cover the mission and can
therefore be supplied for every burst.
```

### 31. OURS (rule-1 exception): Validation / Comparison with the LAT GRB catalog; paragraph starting "The LAT GRB catalog gives TS, photon ..." (v13 line 818)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: numbers lost in THEIRS: the ten burst names (080916C ... 180720B) listed in the catalog-window paragraph.

v14 (= OURS):
```latex
The LAT GRB catalog gives TS, photon flux and index in three windows (GBM, LAT and BEST), as well as onset
and end times, $T_\mathrm{LAT,0}$ and $T_\mathrm{LAT,1}$, defined by the first and last photons with $P>0.9$
\citep{2019ApJ...878...52A}. To examine agreement across a range of observing conditions, rather than estimate a
representative success fraction, we selected ten bursts spanning bright and faint events, long and short
events and a burst near the Earth limb: GRB~080916C, 090510, 090902B, 130427A, 140323A, 140402A, 150523A,
150627A, 160625B and 180720B. For each burst we ran the paper's engine (commit \chg{082c1ae}) twice, once with the
catalog windows and event class and once with automatic binning over the event-file span. We used limb
mode for GRB~150627A, whose zenith angle at the trigger was $98^\circ$. All 20 runs finished, of which 19
were complete and passed \sw{verify}. The automatic run of GRB~090510 was partial because the parent window
at 316--1000\,s (19 events) failed with all three optimizers, leaving its photons out of the automatic bins.
```
Alternative, THEIRS:
```latex
The LAT GRB catalogue reports TS, photon flux and index in the GBM, LAT and BEST windows, together with onset and end times, $T_\mathrm{LAT,0}$ and $T_\mathrm{LAT,1}$, defined by the first and last photons with $P>0.9$ \citep{2019ApJ...878...52A}. We selected ten bursts spanning brightness, duration and viewing conditions, including an event near the Earth limb, to test agreement across these conditions rather than estimate a representative success fraction. For each burst we ran the paper's engine (commit \chg{082c1ae}) with the catalogue windows and event class, then with automatic binning over the event-file span. GRB~150627A required limb mode because its zenith angle at the trigger was $98^\circ$. Of the 20 runs, 19 completed and passed \sw{verify}; the automatic GRB~090510 run was partial. All three optimisers failed in its 316--1000\,s parent window, which contained 19 events, so those photons did not enter the automatic bins.
```

### 32. OURS (rule-1 exception): Validation / Comparison with the LAT GRB catalog; paragraph starting "Table~\ref{tab:pilot} compares the results in 28 windows ..." (v13 line 837)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: numbers lost in THEIRS: 0.90 and 1.12 (the values of the largest departures).

v14 (= OURS):
```latex
Table~\ref{tab:pilot} compares the results in 28 windows for the ten bursts: the catalog lists no GBM
window for GRB~140323A or GRB~150627A, and only 26 windows are distinct because the LAT and BEST windows
coincide for GRB~150627A, as do GBM and BEST for GRB~160625B. Among the 27 windows detected in both
analyses, the median photon flux ratio is 1.006 (range 0.90--1.12). The remaining window, the LAT window of
GRB~140323A, has TS below 10 in both analyses. The largest departures are for GRB~150627A in limb mode
(0.90) and the LAT window of GRB~090902B (1.12); their causes have not been established. All freely fitted
indices are away from their parameter limits and agree within $0.53\sigma$ across the 28 windows. Counting
coinciding windows only once does not change the medians at the stated precision.
```
Alternative, THEIRS:
```latex
The ten bursts contribute 28 window entries to Table~\ref{tab:pilot}. Only 26 are distinct: the catalogue has no GBM window for GRB~140323A or GRB~150627A, while LAT and BEST coincide for GRB~150627A and GBM and BEST coincide for GRB~160625B. Across the 27 entries detected in both analyses, the median photon flux ratio is 1.006, with a range of 0.90--1.12; the remaining entry, the LAT window of GRB~140323A, has TS below 10 in both analyses. The largest departures occur for GRB~150627A in limb mode and the LAT window of GRB~090902B, but their causes remain undetermined. All freely fitted indices lie away from their parameter limits and agree within $0.53\sigma$ across the 28 entries. Counting coincident windows once leaves the medians unchanged at the stated precision.
```

### 33. OURS (rule-1 exception): Validation / Calibration of the thresholds; paragraph starting "The fits omit energy dispersion, and in ..." (v13 line 981)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: number lost in THEIRS: 0.15 (index offset).

v14 (= OURS):
```latex
The fits omit energy dispersion, and in the tested simulation configurations the fitted indices were about
0.15 softer than the generated indices. We apply no general correction (Appendix~\ref{sup:index}).
```
Alternative, THEIRS:
```latex
The index shifts are specific to these simulated configurations and are not applied as a general correction to the observations (Appendix~\ref{sup:index}).
```

### 34. OURS (rule-1 exception): Validation / GRB 130427A; figure caption fig:130427lc (v13 line 1073)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: numbers lost in THEIRS (Figure 4 caption, GRB 130427A): 0, 42.2, 33.

v14 (= OURS):
```latex
\begin{figure}[tbp]
\centering
\includegraphics[width=\columnwidth]{figures/v13/fig_130427A_auto_lightcurve.pdf}
\caption{\chg{Light curve of GRB~130427A from the automatic run. Its request named the trigger time and position
listed in the LAT GRB catalog, the data files, the catalog's event class and a span of 0--42.2\,ks, and no
windows. Top: photon flux in 0.1--100\,GeV. Bottom: photon index. Each circle is one of the 33 automatic bins of
at least 10 photons with $P>0.9$; the horizontal bar spans the bin, and the vertical bars are $1\sigma$ errors.
All 33 bins are detections, and every index was fitted freely. The gray bands mark the intervals without good
time, which some of the long bins from 440\,s on include. The arrow marks the arrival of the highest-energy photon
with $P>0.9$, 94.1\,GeV at 243.1\,s. $T_0$ is the catalog's trigger time, MET 388741629.420.}}
\label{fig:130427lc}
\end{figure}
```
Alternative, THEIRS:
```latex
\begin{figure}[tbp]
\centering
\includegraphics[width=\columnwidth]{figures/v13/fig_130427A_auto_lightcurve.pdf}
\caption{\chg{Automatic light curve of GRB~130427A. The panels show photon flux in 0.1--100\,GeV (top) and photon index (bottom). Each of the 33 bins contains at least 10 photons with $P>0.9$; all are detections with freely fitted indices. Horizontal bars span the bins and vertical bars give $1\sigma$ errors. Grey bands mark gaps in good time, crossed by some long bins from 440\,s onward. The arrow marks the highest-energy $P>0.9$ photon, 94.1\,GeV at 243.1\,s. $T_0$ is the catalogue trigger time, MET 388741629.420.}}
\label{fig:130427lc}
\end{figure}
```

### 35. OURS (rule-1 exception): Summary and Discussion; paragraph starting "The evaluation of the coding agent consists ..." (v13 line 1336)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: number lost in THEIRS: 23 (pilot cases).

v14 (= OURS):
```latex
The evaluation of the coding agent consists of a single development pass on 23 cases for each of two hosts,
with no human scoring, and does not estimate either host's reliability. The subsequent Stop hook, extension
mechanism and harness repairs were not exercised in that pass. Similarly, the ten-burst catalog pilot
compares the quantities in the published windows and the onset and end times rather than reproducing the
catalog's full analysis procedure.
```
Alternative, THEIRS:
```latex
The agent pilot predates the Stop hook, extension mechanism and subsequent harness repairs, so it does not
evaluate their effect on agent behaviour. The numerical validation has a separate boundary: the ten-burst
catalogue comparison covers the published-window quantities and photon-based onset and end times, rather
than a reproduction of the catalogue's full analysis procedure.
```

### 36. OURS (rule-1 exception): Likelihood, exposure, upper limits and the decay fit; paragraph starting "For a source with spectrum $S(E)$, the ..." (v13 line 1407)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: numbers lost in THEIRS: three "1" (the 1-s pointing-file sentence on the exposure options dropped).

v14 (= OURS):
```latex
For a source with spectrum $S(E)$, the expected number of photons in a window is
$N_\mathrm{pred}=\int S(E)\,\epsilon(E)\,dE$, where the exposure $\epsilon(E)$ is the effective area integrated over the
livetime in the window at the source's inclination. By default the agent integrates the spacecraft history directly
at the source position; with a 1-s pointing file it uses that file, and over long spans with 1-s pointing it uses the
livetime cube built from the 1-s rows. Photon probabilities come from \sw{gtsrcprob}
with the best-fit model of the window. Each fit, with and without the burst, starts with Minuit; if Minuit fails,
the engine restarts from the same values with NewMinuit, and then with DRMNFB followed by NewMinuit.
```
Alternative, THEIRS:
```latex
For a source with spectrum $S(E)$, the expected photon count in a window is
$N_\mathrm{pred}=\int S(E)\,\epsilon(E)\,dE$, where $\epsilon(E)$ is the effective area integrated over the
livetime at the source's inclination. The engine obtains photon probabilities from \sw{gtsrcprob} using the
window's best-fit model. It fits the models with and without the burst using Minuit. If Minuit fails, the engine
restarts from the same values with NewMinuit, then with DRMNFB followed by NewMinuit.
```

### 37. OURS (rule-1 exception): Defaults and their basis; table tab:defaults (v13 line 1552)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: numbers changed in THEIRS: column widths 3.6/4.3/4.0 cm -> 4.2/5.2/4.8 cm in all 15 rows (plus "whole ROI passes the zenith cut"). Layout, not data, but the rule says OURS. NOTE for the PI: THEIRS's widths remove the pre-existing "Float too large for page by 40.5pt" warning that v13 and v14 both show for this table.

v14 (= OURS):
```latex
\begin{table*}[!tbp]
\centering
\caption{Defaults of LATENT and their basis.}
\label{tab:defaults}
\footnotesize
\begin{tabular}{lll}
\hline\hline
Setting and default & Precedent in a LAT catalog & Chosen for this implementation \\
\hline
\cell[3.6cm]{Data: event file (FT1) and spacecraft file (FT2) on disk; a 1-s pointing file when given} &
\cell[4.3cm]{---} & \cell[4.0cm]{No data are downloaded during a run} \\[7mm]
\cell[3.6cm]{Event class \sw{P8R3\_TRANSIENT020E\_V3} (class 8), event type 3; ROI $12^\circ$; zenith $<100^\circ$;
0.1--100\,GeV} &
\cell[4.3cm]{The catalog table uses TRANSIENT010E for 135, TRANSIENT020E for 85 and SOURCE for 11 of its 231 bursts} & \cell[4.0cm]{Repository defaults; the catalog requests take the catalog's class per burst} \\[9mm]
\cell[3.6cm]{Good time: \sw{(DATA\_QUAL>0)\&\&}\\ \sw{(LAT\_CONFIG==1)\&\&}\\ \sw{(IN\_SAA!=T)\&\&}\\ \sw{(LIVETIME>0)};\\ whole ROI above the zenith limit} &
\cell[4.3cm]{---} & \cell[4.0cm]{Standard LAT data-quality cuts, as gtburst} \\[9mm]
\cell[3.6cm]{Source model: burst \sw{PowerLaw2}, index in $[-6, 0.01]$; Galactic \sw{gll\_iem\_v07} fixed at 1,
isotropic \sw{iso\_P8R3\_TRANSIENT020E\_}\allowbreak\sw{V3\_v1} free in $[0.1, 10]$ (gtburst); 4FGL-DR4 sources within $5^\circ$ of the
ROI edge, frozen} &
\cell[4.3cm]{2FLGC time-resolved fits; 2FLGC search: both free; 1FLGC: Galactic at 1, BKGE isotropic
estimate with a ${\sim}15\%$ prior (Transient class)} & \cell[4.0cm]{Follows gtburst; other treatments available; second TS with a 15\% prior beside
(Section~\ref{sec:background})} \\[9mm]
\cell[3.6cm]{Light-curve point: TS $\geq10$, else 95\% upper limit} &
\cell[4.3cm]{2FLGC time-resolved fits: TS $<10$ gives a 95\% limit from the likelihood profile} &
\cell[4.0cm]{\chg{Profile limit of \sw{UpperLimits}}, index $-2$; the Bayesian limit kept as a second value} \\[9mm]
\cell[3.6cm]{LAT detection claim: TS $\geq25$ and $\geq3$ photons with $P>0.9$ in one window fixed in advance} &
\cell[4.3cm]{2FLGC detection criterion} &
\cell[4.0cm]{Window fixed before the fit (INT by default)} \\[9mm]
\cell[3.6cm]{Time bins: logarithmic grid merged until $\geq N$ photons with $P>0.9$} &
\cell[4.3cm]{2FLGC time-resolved light curves merge logarithmic bins until each holds $\geq3$ photons with $P>0.9$} & \cell[4.0cm]{20 grid bins per decade; $N=3$, 5 or 10 by photon count; probabilities from parent
windows} \\[9mm]
\cell[3.6cm]{Onset: first photon with $P>0.9$; uncertainty half the gap to the second} &
\cell[4.3cm]{2FLGC onset and its uncertainty} & \cell[4.0cm]{Time origin is the GBM trigger, also for the decay fit; the window that gave the photon its $P$ is
reported} \\[9mm]
\cell[3.6cm]{Duration: 5\% and 95\% of the cumulative $P$-weighted counts} &
\cell[4.3cm]{Related to the 1FLGC estimator, not identical; differs from the 2FLGC $T_\mathrm{LAT,1}$} & \cell[4.0cm]{Effective-area correction; $T_{95}$ flagged as a lower limit while the last bin is detected} \\[9mm]
\cell[3.6cm]{Decay fit} &
\cell[4.3cm]{$\chi^2$ on the flux light curve (2FLGC), kept as a catalog-style comparator} & \cell[4.0cm]{Main result: summed profile likelihoods, exposure-weighted; $T_0$ at the GBM trigger} \\[7mm]
\cell[3.6cm]{Spectral models} & \cell[4.3cm]{---} &
\cell[4.0cm]{Refit at TS $\geq25$ and $N_\mathrm{pred}\geq15$; preference at $\Delta\mathrm{AIC}>2$, no parameter at a limit} \\[7mm]
\cell[3.6cm]{Exposure} & \cell[4.3cm]{---} &
\cell[4.0cm]{Direct integration; 1-s pointing file when given; livetime cube on the 1-s rows for long spans
(Section~\ref{sec:exposure})} \\[7mm]
\cell[3.6cm]{Optimizer} & \cell[4.3cm]{---} &
\cell[4.0cm]{Unbinned likelihood; Minuit, as gtburst; NewMinuit, then DRMNFB and NewMinuit if it fails; converged only
with return code 0} \\[7mm]
\cell[3.6cm]{Position} & \cell[4.3cm]{---} &
\cell[4.0cm]{\chg{\sw{gtfindsrc} above 200\,MeV; its statistical radii; a TS map as a cross-check}} \\[5mm]
\cell[3.6cm]{Soft-spectrum screen} & \cell[4.3cm]{---} &
\cell[4.0cm]{Rules developed on GRB~260226A (Section~\ref{sec:soft})} \\
\hline
\end{tabular}
\tablecomments{$P$ is the probability that a photon comes from the burst. AIC: Akaike information criterion.}
\end{table*}
```
Alternative, THEIRS:
```latex
\begin{table*}[!tbp]
\centering
\caption{Defaults of LATENT and their basis.}
\label{tab:defaults}
\footnotesize
\begin{tabular}{lll}
\hline\hline
Setting and default & Precedent in a LAT catalogue & Chosen for this implementation \\
\hline
\cell[4.2cm]{Data: event file (FT1) and spacecraft file (FT2) on disk; a 1-s pointing file when given} &
\cell[5.2cm]{---} & \cell[4.8cm]{No data are downloaded during a run} \\[7mm]
\cell[4.2cm]{Event class \sw{P8R3\_TRANSIENT020E\_V3} (class 8), event type 3; ROI $12^\circ$; zenith $<100^\circ$;
0.1--100\,GeV} &
\cell[5.2cm]{The catalogue table uses TRANSIENT010E for 135, TRANSIENT020E for 85 and SOURCE for 11 of its 231 bursts} & \cell[4.8cm]{Repository defaults; the catalogue requests take the catalogue's class per burst} \\[9mm]
\cell[4.2cm]{Good time: \sw{(DATA\_QUAL>0)\&\&}\\ \sw{(LAT\_CONFIG==1)\&\&}\\ \sw{(IN\_SAA!=T)\&\&}\\ \sw{(LIVETIME>0)};\\ whole ROI passes the zenith cut} &
\cell[5.2cm]{---} & \cell[4.8cm]{Standard LAT data-quality cuts, as gtburst} \\[9mm]
\cell[4.2cm]{Source model: burst \sw{PowerLaw2}, index in $[-6, 0.01]$; Galactic \sw{gll\_iem\_v07} fixed at 1,
isotropic \sw{iso\_P8R3\_TRANSIENT020E\_}\allowbreak\sw{V3\_v1} free in $[0.1, 10]$ (gtburst); 4FGL-DR4 sources within $5^\circ$ of the
ROI edge, frozen} &
\cell[5.2cm]{2FLGC time-resolved fits; 2FLGC search: both free; 1FLGC: Galactic at 1, BKGE isotropic
estimate with a ${\sim}15\%$ prior (Transient class)} & \cell[4.8cm]{Follows gtburst; other treatments available; second TS with a 15\% prior beside
(Section~\ref{sec:background})} \\[9mm]
\cell[4.2cm]{Light-curve point: TS $\geq10$, else 95\% upper limit} &
\cell[5.2cm]{2FLGC time-resolved fits: TS $<10$ gives a 95\% limit from the likelihood profile} &
\cell[4.8cm]{\chg{Profile limit of \sw{UpperLimits}}, index $-2$; the Bayesian limit kept as a second value} \\[9mm]
\cell[4.2cm]{LAT detection claim: TS $\geq25$ and $\geq3$ photons with $P>0.9$ in one window fixed in advance} &
\cell[5.2cm]{2FLGC detection criterion} &
\cell[4.8cm]{Window fixed before the fit (INT by default)} \\[9mm]
\cell[4.2cm]{Time bins: logarithmic grid merged until $\geq N$ photons with $P>0.9$} &
\cell[5.2cm]{2FLGC time-resolved light curves merge logarithmic bins until each holds $\geq3$ photons with $P>0.9$} & \cell[4.8cm]{20 grid bins per decade; $N=3$, 5 or 10 by photon count; probabilities from parent
windows} \\[9mm]
\cell[4.2cm]{Onset: first photon with $P>0.9$; uncertainty half the gap to the second} &
\cell[5.2cm]{2FLGC onset and its uncertainty} & \cell[4.8cm]{Time origin is the GBM trigger, also for the decay fit; the window that gave the photon its $P$ is
reported} \\[9mm]
\cell[4.2cm]{Duration: 5\% and 95\% of the cumulative $P$-weighted counts} &
\cell[5.2cm]{Related to the 1FLGC estimator, not identical; differs from the 2FLGC $T_\mathrm{LAT,1}$} & \cell[4.8cm]{Effective-area correction; $T_{95}$ flagged as a lower limit while the last bin is detected} \\[9mm]
\cell[4.2cm]{Decay fit} &
\cell[5.2cm]{$\chi^2$ on the flux light curve (2FLGC), kept as a catalogue-style comparator} & \cell[4.8cm]{Main result: summed profile likelihoods, exposure-weighted; $T_0$ at the GBM trigger} \\[7mm]
\cell[4.2cm]{Spectral models} & \cell[5.2cm]{---} &
\cell[4.8cm]{Refit at TS $\geq25$ and $N_\mathrm{pred}\geq15$; preference at $\Delta\mathrm{AIC}>2$, no parameter at a limit} \\[7mm]
\cell[4.2cm]{Exposure} & \cell[5.2cm]{---} &
\cell[4.8cm]{Direct integration; 1-s pointing file when given; livetime cube on the 1-s rows for long spans
(Section~\ref{sec:exposure})} \\[7mm]
\cell[4.2cm]{Optimiser} & \cell[5.2cm]{---} &
\cell[4.8cm]{Unbinned likelihood; Minuit, as gtburst; NewMinuit, then DRMNFB and NewMinuit if it fails; converged only
with return code 0} \\[7mm]
\cell[4.2cm]{Position} & \cell[5.2cm]{---} &
\cell[4.8cm]{\chg{\sw{gtfindsrc} above 200\,MeV; its statistical radii; a TS map as a cross-check}} \\[5mm]
\cell[4.2cm]{Soft-spectrum screen} & \cell[5.2cm]{---} &
\cell[4.8cm]{Rules developed on GRB~260226A (Section~\ref{sec:soft})} \\
\hline
\end{tabular}
\tablecomments{$P$ is the probability that a photon comes from the burst. AIC: Akaike information criterion.}
\end{table*}
```

### 38. OURS (rule-1 exception): Checks of the method / Spacecraft-file cadence and exposure; figure caption fig:exposure (v13 line 1649)

**Why:** Only THEIRS changed this unit, but its numeric literals differ from BASE: numbers lost in THEIRS (Figure 5 caption, cadence): 1, 1, 30 x3, 0.73, 1.3, 1.05, 6.1, 23.7, 481, 0.93 (caption no longer lists the results).

v14 (= OURS):
```latex
\begin{figure}[tbp]
\centering
\includegraphics[width=0.5\textwidth]{figures/v10/fig_exposure_referee.pdf}
\caption{Photon flux in the nine Bayesian-block windows of GRB~260226A relative to the reference fit, which uses direct
exposure and the 1-s pointing file, against the window duration. Open red squares: livetime cube with the 30-s
spacecraft file. Filled blue circles: direct integration with the 30-s file. Open gray diamonds: cube with the 1-s
file. The gray band marks windows shorter than one 30-s row, and the dashed line marks equality with the reference.
With the 30-s file, both methods depart from the reference in the short windows, with ratios from 0.73 at 1.3\,s to
1.05 at 6.1 and 23.7\,s. With the 1-s file, the cube agrees with the reference within 1\%. In the longest window,
481\,s, the cube with the 30-s file gives 0.93. The ratios are relative to the reference, not absolute errors.}
\label{fig:exposure}
\end{figure}
```
Alternative, THEIRS:
```latex
\begin{figure}[tbp]
\centering
\includegraphics[width=0.5\textwidth]{figures/v10/fig_exposure_referee.pdf}
\caption{Photon flux relative to direct integration with the 1-s pointing file as a function of duration for
the nine Bayesian-block windows of GRB~260226A. Open red squares and filled blue circles use the 30-s spacecraft
file with a livetime cube and direct integration, respectively; open grey diamonds use a cube with the 1-s file.
The grey band identifies windows shorter than one 30-s row, and the dashed line marks equality with the
reference. These ratios describe differences from that reference, not absolute errors.}
\label{fig:exposure}
\end{figure}
```

### 39. OURS (must-hold override of rule 1): Agent Reliability; paragraph starting "\chg{\label{sec:instructions}\label{sec:hook}The written instructions for the coding agent ..." (v13 line 707)

**Why:** Only THEIRS changed this unit (numbers and refs pass), but the Stop-hook sentences are on the must-hold list. THEIRS keeps the conditional hook ("return the agent once ... neither created nor verified") and adds "was not evaluated in that pass"; the PI may prefer it.

v14 (= OURS):
```latex
\chg{\label{sec:instructions}\label{sec:hook}The written instructions for the coding agent (\sw{AGENTS.md} and the
skill) require it to respect refusals and finished runs, to report only quantities present in the run products, and to
run \sw{verify} before quoting results from a run it did not produce. Claude Code and Codex can run a project hook when a
session is about to end.\footnote{Claude Code hooks:
\url{https://code.claude.com/docs/en/hooks}; Codex hooks: \url{https://developers.openai.com/codex/hooks}.} LATENT's hook sends the agent back once if its final message quotes numbers
from a run folder that it neither created nor verified, asking it to run \sw{verify}. The hook targets this one
reporting failure and was added after the pilot.}
```
Alternative, THEIRS:
```latex
\chg{\label{sec:instructions}\label{sec:hook}The agent instructions (\sw{AGENTS.md} and the skill) require it to
respect refusals and completed runs, quote only quantities present in the products, and run \sw{verify} before
reporting from a run it did not produce. Claude Code and Codex support a project hook at the end of a
session.\footnote{Claude Code hooks:
\url{https://code.claude.com/docs/en/hooks}; Codex hooks: \url{https://developers.openai.com/codex/hooks}.}
LATENT uses this hook to return the agent once to a verification request if its final message quotes numbers
from a run folder that it neither created nor verified. This intervention addresses a specific reporting
failure; it was added after the pilot and was not evaluated in that pass.}
```

### 40. OURS (preamble): macro block, v13 line 71

**Why:** THEIRS sets \finaltrue (proof in black). v14 keeps OURS's \finalfalse (PI 27107ef: "draft colours back"), otherwise \gpt and \chg would not show; \gpt is defined beside \chg (violet; plain with \finaltrue; a \chg inside \gpt prints violet). Switch to \finaltrue for the final proof.

THEIRS line that was not taken:
```latex
\newif\iffinal \finaltrue
```

## C. Deletion and split

### 41. DELETED (rule 4): System Overview; paragraph starting "We first describe the three layers of ..." (v13 line 227)

**Why:** THEIRS deleted this System Overview lead-in; OURS had not changed it. The subsection headings that follow carry the same order.

Deleted text (OURS = BASE):
```latex
We first describe the three layers of LATENT and the division of responsibility among them, then the analysis
method and the measurements of the engine and its provenance checks, and finally follow one analysis from the
request to the report.
```

### 42. SPLIT (rule 4, taken from THEIRS): Settings and results of the paper runs / GRB 190114C in limb mode; paragraph starting "Beyond the pilot, GRB~190114C tests limb mode ..." (v13 line 1902)

**Why:** THEIRS split this Appendix D.4 paragraph into two (limb-mode fluxes; background, extended source and position). Aligned as one unit: the two THEIRS paragraphs together pass the number and ref check against BASE; both are taken in \gpt; OURS differed from BASE only in spelling.

v14 (THEIRS, two paragraphs):
```latex
\gpt{GRB~190114C provides an additional test of limb mode (Section~\ref{sec:ex190114}). Its zenith angle of
$91^\circ$ exceeds the $88^\circ$ allowed for a $12^\circ$ ROI under a $100^\circ$ zenith cut, so the default
data check refuses the catalog windows and identifies limb mode as the alternative. Using that mode with the
catalog windows and event class gives a LAT and BEST flux (both 2.18--33.0\,s) of 0.993 times the catalog
value, an index agreement within $0.08\sigma$ and a TS ratio of 0.741. In the GBM window
(0.704--117.058\,s), the index agrees within $0.46\sigma$ and the TS ratio is 0.97, whereas the flux ratio
is 0.41. LATENT retains 116.4\,s of good time; a catalog selection ending near 40\,s would infer a higher
flux from the same photons, although the observed ratio cannot establish that explanation.}

\gpt{The isotropic normalization reaches its upper bound of 10 in the LAT and BEST window, limiting confidence in
its TS and photon probabilities. The source model also omits the extended source 4FGL J0322.6$-$3712e and its
spatial template. LATENT's position is $0.11^\circ$ from the catalog position, whose quoted error radius of
$0.3^\circ$ is about three times that offset. \chg{In the GBM window, \sw{gtfindsrc} gives a statistical 90\%
radius of $0.065^\circ$, and the TS map's 90\% contour reaches $0.059^\circ$. The TS drop at the catalog
position is 27.7, compared with the radius-based prediction of 12.5, so the surface passes the parabolic check.
Nevertheless, the catalog position lies outside this statistical radius, which excludes the effects of the
isotropic normalization at its bound and the missing extended source.}}
```
Alternative, OURS:
```latex
Beyond the pilot, GRB~190114C tests limb mode (Section~\ref{sec:ex190114}). It lay at a zenith angle of $91^\circ$, beyond the
$88^\circ$ that a $12^\circ$ ROI allows under a $100^\circ$ zenith cut, so in default mode the data check refuses the
catalog windows and names limb mode. In limb mode, with the catalog's windows and event class, the agent's flux
in the LAT and BEST window (both 2.18--33.0\,s) is 0.993 times the catalog's, the index agrees within $0.08\sigma$
and TS is 0.741 times the catalog's. In the GBM window (0.704--117.058\,s) the index agrees within $0.46\sigma$ and
TS is 0.97 times, but the flux is 0.41 times; the agent's window holds 116.4\,s of good time, and a catalog analysis
whose good time ended near 40\,s would give a higher flux from the same photons, which the ratio is consistent with
but cannot prove. The isotropic normalization sits at its upper bound of 10 in the LAT and BEST window, so TS and the
photon probabilities there are suspect, and an extended source with a spatial template, 4FGL J0322.6$-$3712e, is
missing from the source model. The agent's position lies $0.11^\circ$ from the catalog position, whose error radius in
the catalog table is $0.3^\circ$, about three times the offset. \chg{The statistical 90\% radius from \sw{gtfindsrc}
in the GBM window is $0.065^\circ$, and the 90\% contour of the TS map reaches $0.059^\circ$. At the catalog position
TS drops by 27.7, against 12.5 predicted by the radius, so the TS surface passes the parabolic check. The catalog
position lies outside this statistical radius, which does not include the effects of the isotropic normalization at
its bound or of the missing extended source.}
```

## D. Judgment edits and flags (text taken from THEIRS)

### 43. JUDGMENT (text taken from THEIRS): System Overview / Analysis; paragraph "Flux decay.", paragraph starting "We model the decay of the photon ..." (v13 line 484)

**Why:** Edit to THEIRS: "Both the peak and the binning are therefore determined from the data." -> without "therefore". THEIRS's connective makes the data-dependent binning follow from fitting from the peak onward, which it does not; BASE states the two facts side by side.

v14:
```latex
\paragraph{Flux decay.} \sublabel{sec:decay}
\gpt{We model the photon-flux decay with a power law (PL) of index $\alpha$ or a sharply broken power law (BPL), whose
index changes from $\alpha_1$ to $\alpha_2$ at $T_\mathrm{b}$. LATENT fits all windows from the highest detected
flux onward, including upper limits. Both the peak and the binning are determined from the data. The
primary fit minimizes the sum of the window profile likelihoods, evaluated at the corresponding window averages
of the temporal model (Appendix~\ref{app:likelihood}, Equations~\ref{eq:profile} and \ref{eq:average}).}
```
OURS (= BASE apart from spelling):
```latex
\paragraph{Flux decay.} \sublabel{sec:decay}
We model the decay of the photon flux with a power law (PL) of index $\alpha$ and a sharply broken power law
(BPL), with the index changing from $\alpha_1$ to $\alpha_2$ at the break time $T_\mathrm{b}$. LATENT uses all windows from the
highest detected flux onward, including upper limits; both the peak and the binning are determined from
the data. For the primary fit, it minimizes the sum of the window profile likelihoods, evaluating each at
the corresponding window average of the temporal model (Appendix~\ref{app:likelihood}, Equations~\ref{eq:profile}
and \ref{eq:average}).
```

### 44. JUDGMENT (text taken from THEIRS): Checks of the method / Fitted indices in the curvature simulations; paragraph starting "\chg{We measured the fitted index in the ..." (v13 line 1721)

**Why:** Edit to THEIRS: "an incident spectrum extending to 30 MeV" -> "starting at 30 MeV" (BASE wording). "Extending to" reads as an upper bound; the simulations start the incident spectrum at 30 MeV.

v14:
```latex
\gpt{\chg{Earlier curvature simulations in Section~\ref{sec:val-calibration} used the measured indices directly,
without shifting the generated spectra.} LATENT's fits omit energy dispersion. A steady generated index of
$-3.25$, simulated with dispersion and an incident spectrum starting at 30\,MeV, returned $-3.40$
(standard deviation 0.09 across 56 sets). The measured, evolving indices gave $-3.39$ under the same
conditions, compared with $-3.24$ when dispersion was omitted and the incident spectrum began at 100\,MeV.
The steady fit was therefore about 0.15 softer than the generated spectrum.
\chg{Hardening the steady generated index by 0.15 to $-3.10$ in the simulations of
Section~\ref{sec:val-calibration} returned $-3.24$ (standard deviation 0.08 across 100 sets), close to the
observed $-3.25$.} The evolving-index contrast is also about 0.15, but changes dispersion and the incident
spectrum's lower boundary together. It therefore cannot separate dispersion within the band from migration
into the band from below 100\,MeV, and we apply no general index correction.}
```
OURS (= BASE apart from spelling):
```latex
\chg{We measured the fitted index in the earlier rounds of the curvature simulations of
Section~\ref{sec:val-calibration}, which generated the measured indices without a shift.} The agent's fits omit energy
dispersion. For a steady generated index of $-3.25$, simulations with dispersion and an incident spectrum starting at 30\,MeV returned $-3.40$ (standard
deviation 0.09 over 56 sets). Simulations with the measured, evolving indices returned $-3.39$ under the same
conditions. They returned $-3.24$ without dispersion and with an incident spectrum starting at 100\,MeV. The
steady-index fit is about 0.15 softer than the generated spectrum. \chg{With the steady generated index hardened by
0.15, to $-3.10$, the simulations of Section~\ref{sec:val-calibration} returned $-3.24$ (standard deviation 0.08 over
100 sets), close to the observed $-3.25$.} The evolving-index comparison also gives a
difference of about 0.15. It changes dispersion and the lower edge of the incident spectrum together, so the
contrast is conditional: it cannot separate dispersion within the band from migration into the band from below
100\,MeV. We apply no general index correction.
```

### 45. JUDGMENT (text taken from THEIRS): Introduction; paragraph starting "\chg{LATENT analyzes fixed-position point-source LAT transients on ..." (v13 line 207)

**Why:** Spelling: THEIRS "LATENT analyses fixed-position ..." is a verb -> "analyzes". Every other "analyses" in v14 is a noun (checked one by one).

v14:
```latex
\gpt{\chg{LATENT analyzes fixed-position point-source transients on request, one burst at a time, and repeated runs
can cover a sample of new or archival events.} We assess its reproduction of published results, the failures
it identifies and the sensitivity of its results to analysis choices.}
```
OURS (= BASE apart from spelling):
```latex
\chg{LATENT analyzes fixed-position point-source LAT transients on a user's request, for new or archival events,
one burst at a time; runs can be looped over a sample.} We test which
published results LATENT reproduces, which failures it catches and how its results depend on analysis choices.
```

### 46. FLAG for the PI (rule 1, THEIRS taken): Introduction; paragraph starting "We present LATENT (LAT agENT, and LAT ..." (v13 line 193)

**Why:** THEIRS moves the three-layer description and "A LAT expert approves the skill files when they are written or revised, not during individual runs" out of the Introduction (Architecture keeps the approval sentence, B22). "not during runs" is no longer said anywhere in those words; the Workflow and Figure 1 still say an accepted request runs without approval.

v14 (THEIRS, in \gpt):
```latex
\gpt{We present LATENT (LAT agENT, and LAT transiENT), a Fermi-LAT analysis harness for command-line coding agents
such as Claude Code, Codex and Gemini CLI; we tested the first two. A researcher describes an analysis in plain
language, and the coding agent uses LATENT to analyze the burst and report the results. LATENT supplies the
prescribed methods, numerical tools and checks for this task, which we demonstrate here on GRBs.}
```
OURS (to restore):
```latex
We present LATENT (LAT agENT, and LAT transiENT), a Fermi-LAT analysis harness for command-line coding
agents such as Claude Code, Codex and Gemini CLI; we tested the first two. A researcher describes the
analysis in plain language, and the coding agent uses LATENT to analyze the burst and report the results. A
Python engine built on the Fermitools performs the standard analysis, skill files guide the scientific
decisions, and executable checks enforce part of those instructions. A LAT expert approves the skill files
when they are written or revised, not during individual runs. Here we demonstrate its use on GRBs.
```

### 47. FLAG for the PI (rule 1, THEIRS taken): System Overview / Architecture; paragraph starting "LATENT supplies instructions, tools and a command ..." (v13 line 235)

**Why:** Architecture: THEIRS keeps "A LAT expert approves the skill files when they are written or revised" but drops "not during runs" (see the previous entry).

v14 (THEIRS, in \gpt):
```latex
\gpt{LATENT provides a Python engine and written instructions to coding agents that can read files and execute shell
commands. The engine implements the standard analysis; skill files document the defaults, their interpretation
and known pitfalls; and executable checks enforce part of these instructions. A LAT expert approves the skill
files when they are written or revised. \chg{The skills refer to the first and second Fermi-LAT GRB catalogs
(1FLGC and 2FLGC; \citealt{2013ApJS..209...11A, 2019ApJ...878...52A}) for the background treatment and to 2FLGC for
the detection rule.} Together, these three layers specify the method that the coding agent executes.}
```
OURS (to restore):
```latex
LATENT supplies instructions, tools and a command to coding agents that read files and execute shell
commands. Its first layer, the Python engine, implements the standard analysis. The second consists of skill
files documenting the defaults, their interpretation and known pitfalls; a LAT expert approves them when they
are written or revised, not during runs. \chg{The skills refer to the first and second Fermi-LAT GRB catalogs
(1FLGC and 2FLGC; \citealt{2013ApJS..209...11A, 2019ApJ...878...52A}) for the background treatment and to 2FLGC for
the detection rule.} The third layer comprises checks enforcing part of the instructions. Thus the
method resides in the engine and skills rather than being reconstructed by the language model.
```

### 48. FLAG for the PI (rule 1, THEIRS taken): System Overview / Analysis; paragraph "Soft-spectrum screen.", paragraph starting "GRB~260226A exhibited photon indices softer than $-3$ ..." (v13 line 560)

**Why:** Soft-spectrum screen: BASE "Each span begins and ends with a measured index"; THEIRS "Starting at each eligible bin ... ends at a measured index". Equivalent only if an eligible bin is one with a measured index; please confirm against the screen code.

v14 (THEIRS, in \gpt):
```latex
\paragraph{Soft-spectrum screen.} \sublabel{sec:soft}
\gpt{The photon indices of GRB~260226A were softer than $-3$ in 11 of the 13 LAT bins between 23.6 and 103\,s,
motivating a screen for sustained soft spectra. LATENT examines consecutive bins after the highest detected
flux, allowing gaps of at most 1\,s. A measured index must come from a detection with a free index inside its
fit range and a finite error. Starting at each eligible bin, LATENT selects the shortest span that lasts at
least 40\,s, contains at least three measured indices and ends at a measured index. It retains the span only
if bins with measured indices cover at least half its duration, then computes their error-weighted mean
$\mu\pm\sigma$. A burst is flagged if any span satisfies $\mu\leq-3$ and $(-2.5-\mu)/\sigma\geq2$; fewer than
three detected bins or no eligible span instead yields ``not tested''. A flag identifies a candidate from its
fitted LAT indices and does not establish a distinct physical component.}
```
OURS (to restore):
```latex
\paragraph{Soft-spectrum screen.} \sublabel{sec:soft}
GRB~260226A exhibited photon indices softer than $-3$ in 11 of the 13 LAT bins between 23.6 and 103\,s,
motivating a screen for sustained soft spectra in other bursts. LATENT examines spans of consecutive bins
after the highest detected flux, with gaps no longer than 1\,s. Each span begins and ends with a measured
index, defined here as a detection with a free index inside its fit range and a finite error. Starting at
each eligible bin, LATENT selects the shortest span lasting at least 40\,s and containing at least three
measured indices, retaining it only if the bins with measured indices cover at least half its duration. For
each retained span it computes the error-weighted mean $\mu\pm\sigma$, and flags the burst if any span
satisfies $\mu\leq-3$ and $(-2.5-\mu)/\sigma\geq2$. If fewer than three bins are detected or no span meets
the selection, the burst is classified as ``not tested'' rather than negative. A flag identifies a candidate
on the basis of its fitted LAT indices, not a distinct physical component.
```

### 49. FLAG for the PI (rule 1, THEIRS taken): Likelihood, exposure, upper limits and the decay fit; paragraph "Profile objective.", paragraph starting "The main decay result (Section~\ref{sec:decay}) minimizes the ..." (v13 line 1454)

**Why:** Profile objective: THEIRS drops "not an exact photon-level likelihood of a continuously varying source" (the next paragraph keeps "not a time-dependent likelihood of individual photons") and turns "Such a window enters through its profile, not through its upper limit" into "These windows contribute their profiles to the decay fit".

v14 (THEIRS, in \gpt):
```latex
\paragraph{Profile objective.} \gpt{The main decay result (Section~\ref{sec:decay}) minimizes the profile statistic
\begin{equation}
S(\theta)=\sum_i -2\left[\max_{\nu_i}\ell_i\big(\bar F_i(\theta),\nu_i\big)-\hat\ell_i\right],
\label{eq:profile}
\end{equation}
where $\ell_i$ is the log-likelihood of window $i$, $\bar F_i(\theta)$ is the window-averaged temporal model with
parameters $\theta$, $\nu_i$ denotes the window's nuisance parameters and $\hat\ell_i$ is its maximum over flux
and nuisance parameters. Because the windows are disjoint and have separate nuisance parameters, the sum gives the
profile likelihood of the time-marginalized window model under the assumptions below. At each fixed flux, the
engine refits the photon index and isotropic normalization for a detected window, while keeping the Galactic
normalization and field sources fixed. For an upper-limit window it also fixes the index at $-2$, so only the
isotropic normalization is refitted. These windows contribute their profiles to the decay fit.}
```
OURS (to restore):
```latex
\paragraph{Profile objective.} The main decay result (Section~\ref{sec:decay}) minimizes the profile statistic
\begin{equation}
S(\theta)=\sum_i -2\left[\max_{\nu_i}\ell_i\big(\bar F_i(\theta),\nu_i\big)-\hat\ell_i\right],
\label{eq:profile}
\end{equation}
where $\ell_i$ is the log-likelihood of window $i$, $\bar F_i(\theta)$ the window average of the temporal model with
parameters $\theta$, $\nu_i$ the nuisance parameters of that window and $\hat\ell_i$ its maximum over flux and
nuisance parameters. The windows are disjoint and each has its own nuisance parameters, so the sum is the profile
likelihood of the time-marginalized window model under the assumptions below, not an exact photon-level likelihood of
a continuously varying source. At fixed flux, the fit of a detected window refits the photon index and the
isotropic normalization; the Galactic normalization and the field sources stay fixed. In an upper-limit window the
index stays fixed at the upper-limit index of $-2$ and only the isotropic normalization is refitted. Such a window
enters through its profile, not through its upper limit.
```

### 50. FLAG for the PI (rule 1, THEIRS taken): Settings and results of the paper runs / Flux evolution of the example and pilot bursts; paragraph starting "The soft-spectrum screen flagged none of the ..." (v13 line 1990)

**Why:** Appendix D.5: THEIRS drops the sentence that the screen flagged none of the nine pilot bursts (the observed result); the Discussion (Section 5) still states it.

v14 (THEIRS, in \gpt):
```latex
\gpt{For the nine pilot bursts with light-curve bins, including the partial GRB~090510 run, the conditional null
fire rates range from 0.08\% to 6.0\%. In the all-null scenario of Section~\ref{sec:soft}, with each index drawn about $-2.5$ using its measured error, their sum gives 0.23 expected flags, or 0.21 without GRB~090510. This calculation
does not calibrate the screen developed on GRB~260226A.}
```
OURS (to restore):
```latex
The soft-spectrum screen flagged none of the nine pilot bursts with light-curve bins, including the partial GRB~090510
run. Their null fire rates range from 0.08\% to 6.0\%. Under the all-null scenario of Section~\ref{sec:soft}, with
every measured index at $-2.5$, the expected number of flags is the sum of these rates, 0.23 (0.21 without
GRB~090510). This is a conditional calculation, not a calibration of the screen, which we developed on GRB~260226A.
```

### 51. FLAG for the PI (rule 1, THEIRS taken): Validation / Matched settings; paragraph starting "\chg{We first compare LATENT with our earlier ..." (v13 line 788)

**Why:** Wording: THEIRS uses "manual gtburst analysis" / "manual analysis" (also B136), while the comparisons table (tab:validation) and the text elsewhere say "analysis by hand". Choose one term.

v14 (THEIRS, in \gpt):
```latex
\gpt{\chg{We first compare LATENT with our manual gtburst analysis of GRB~260226A in nine Bayesian-block windows, matching the windows, event class, TS threshold, livetime-cube exposure and 30-s spacecraft file. TS agrees within 0.7\% in eight windows and differs by 2.7\% in the ninth; the fluxes agree within 1.9\% and the indices within $0.01\sigma$. The shared gtburst/Fermitools chain makes this a test of LATENT's implementation and surrounding analysis, rather than an independent method or a test of spacecraft-file cadence.}}
```
OURS (to restore):
```latex
\chg{We first compare LATENT with our earlier analysis of GRB~260226A, a by-hand gtburst analysis in nine
Bayesian-block windows, using its windows, event class, TS threshold, livetime-cube exposure and 30-s spacecraft file;
this does not test the effect of the spacecraft-file cadence. TS agrees within 0.7\% in eight windows and differs by
2.7\% in the ninth, the fluxes agree within 1.9\% and the indices within $0.01\sigma$. Because both analyses use the
gtburst chain of the Fermitools, this comparison tests LATENT's implementation of that chain and the surrounding
analysis, not an independent method.}
```

## E. Units taken from THEIRS under rule 1 (list only; text in v14, violet)

OURS for each of these equals BASE apart from US spelling; THEIRS passed the number and ref check. Entries 43-51 above cover the ones with an edit or a flag.

- Introduction; paragraph starting "\chg{The \textit{Fermi} Large Area Telescope (LAT; \citealt{2009ApJ...697.1071A}) ..." (v13 line 152)
- Introduction; paragraph starting "\chg{The Fermitools \citep{2019ascl.soft05011F} provide the analysis software, ..." (v13 line 173)
- Introduction; paragraph starting "AI agents now write and run analysis ..." (v13 line 183)
- Introduction; paragraph starting "We present LATENT (LAT agENT, and LAT ..." (v13 line 193)
- Introduction; paragraph starting "\chg{LATENT analyzes fixed-position point-source LAT transients on ..." (v13 line 207)
- Introduction; paragraph starting "\chg{Section~\ref{sec:design} gives an overview of LATENT: its ..." (v13 line 213)
- System Overview / Architecture; paragraph starting "LATENT supplies instructions, tools and a command ..." (v13 line 235)
- System Overview / Architecture; paragraph starting "The Markdown skill specifies the inputs, outputs ..." (v13 line 246)
- System Overview / Analysis; paragraph starting "LATENT operates on calibrated LAT products rather ..." (v13 line 338)
- System Overview / Analysis; paragraph starting "By default, LATENT selects photons in the ..." (v13 line 347)
- System Overview / Analysis; paragraph starting "The source model includes a point source ..." (v13 line 355)
- System Overview / Analysis; paragraph starting "For the background normalizations we follow gtburst,\footnote{GtBurst, ..." (v13 line 361)
- System Overview / Analysis; paragraph starting "In each time window, LATENT maximizes the ..." (v13 line 392)
- System Overview / Analysis; paragraph starting "We measure times from the trigger time ..." (v13 line 418)
- System Overview / Analysis; paragraph "Photon probabilities and binning.", paragraph starting "The source probability $P$ of each photon ..." (v13 line 429)
- System Overview / Analysis; paragraph "Spectral models.", paragraph starting "For windows with $\mathrm{TS}\geq25$ and at least ..." (v13 line 468)
- System Overview / Analysis; paragraph "Flux decay.", paragraph starting "We model the decay of the photon ..." (v13 line 484)
- System Overview / Analysis; paragraph starting "The PL fit requires at least three ..." (v13 line 494)
- System Overview / Analysis; paragraph starting "To examine the dependence of the decay ..." (v13 line 507)
- System Overview / Analysis; paragraph "Onset, duration and position.", paragraph starting "Following 2FLGC, we define the LAT onset ..." (v13 line 517)
- System Overview / Analysis; paragraph "Soft-spectrum screen.", paragraph starting "GRB~260226A exhibited photon indices softer than $-3$ ..." (v13 line 560)
- System Overview / Analysis; paragraph starting "We rank candidates by the largest score ..." (v13 line 576)
- System Overview / Analysis; paragraph "LAT detection claim.", paragraph starting "To distinguish a detected light-curve point ($\mathrm{TS}\geq10$) ..." (v13 line 586)
- System Overview / Workflow; paragraph starting "A researcher can describe the analysis in ..." (v13 line 619)
- System Overview / Workflow; paragraph starting "The coding agent reports the results from ..." (v13 line 650)
- Agent Reliability; paragraph starting "\chg{\label{sec:provenance}Before running, the engine checks a request ..." (v13 line 698)
- Agent Reliability; paragraph starting "\chg{\label{sec:safeguard-tests}\label{sec:val-failures}We tested the safeguards by planting 16 ..." (v13 line 716)
- Validation; paragraph starting "We distinguish tests of numerical agreement with ..." (v13 line 735)
- Validation / Matched settings; paragraph starting "\chg{We first compare LATENT with our earlier ..." (v13 line 788)
- Validation / Matched settings; paragraph starting "Adopting LATENT's defaults, direct exposure and the ..." (v13 line 810)
- Validation / Comparison with the LAT GRB catalog; paragraph starting "The median TS ratio is 0.81 for ..." (v13 line 853)
- Validation / Comparison with the LAT GRB catalog; paragraph starting "The onset agrees with the catalog $T_\mathrm{LAT,0}$ ..." (v13 line 874)
- Validation / Comparison with the LAT GRB catalog; paragraph starting "For GRB~140323A the parent windows yield only ..." (v13 line 892)
- Validation / Comparison with the LAT GRB catalog; paragraph starting "An additional test of limb mode is ..." (v13 line 902)
- Validation / Convergence of the decay fit; paragraph starting "For the automatic analysis of GRB~260226A we ..." (v13 line 914)
- Validation / Calibration of the thresholds; paragraph "Soft-spectrum screen.", paragraph starting "For all three GRB~260226A binnings, none of ..." (v13 line 928)
- Validation / Calibration of the thresholds; figure caption fig:banerjee (v13 line 964)
- Validation / GRB 260226A; paragraph starting "\chg{In the 14 bins of \citet{2026arXiv260726129B}, with ..." (v13 line 997)
- Summary and Discussion; paragraph starting "The current implementation is limited to LAT ..." (v13 line 1280)
- Summary and Discussion; paragraph "Future work.", paragraph starting "Our priorities are LAT systematics and engine ..." (v13 line 1343)
- Likelihood, exposure, upper limits and the decay fit; paragraph "Upper limits.", paragraph starting "For a window with TS below the ..." (v13 line 1418)
- Likelihood, exposure, upper limits and the decay fit; paragraph "Flux-decay models.", paragraph starting "The PL is $F(t)=F_\mathrm{ref}(t/t_\mathrm{ref})^{-\alpha}$, with $t_\mathrm{ref}$ the ..." (v13 line 1447)
- Likelihood, exposure, upper limits and the decay fit; paragraph "Profile objective.", paragraph starting "The main decay result (Section~\ref{sec:decay}) minimizes the ..." (v13 line 1454)
- Likelihood, exposure, upper limits and the decay fit; paragraph "Profile grids.", paragraph starting "The fit step tabulates each term of ..." (v13 line 1473)
- Likelihood, exposure, upper limits and the decay fit; paragraph "Flux profiles.", paragraph starting "Between grid points the profile is a ..." (v13 line 1487)
- Likelihood, exposure, upper limits and the decay fit; paragraph "Window average and exposure weighting.", paragraph starting "The window average approximates the time dependence ..." (v13 line 1497)
- Likelihood, exposure, upper limits and the decay fit; paragraph "Break rule and AICc.", paragraph starting "The break must lie between the centers ..." (v13 line 1517)
- Likelihood, exposure, upper limits and the decay fit; paragraph "Spectral evolution and curvature.", paragraph starting "A cutoff makes the spectrum softer with ..." (v13 line 1530)
- Likelihood, exposure, upper limits and the decay fit; paragraph "Background prior.", paragraph starting "$\mathrm{TS}_\mathrm{bkg\,constrained}$ comes from refits of the models ..." (v13 line 1542)
- Defaults and their basis; paragraph starting "\chg{Table~\ref{tab:defaults} lists the defaults and the basis ..." (v13 line 1549)
- Checks of the method / Spacecraft-file cadence and exposure; paragraph starting "\chg{Section~\ref{sec:exposure} gives the result in one sentence; ..." (v13 line 1630)
- Checks of the method / Spacecraft-file cadence and exposure; paragraph starting "With the agent's own defaults, direct exposure ..." (v13 line 1668)
- Checks of the method / Spacecraft-file cadence and exposure; paragraph starting "Tests that isolate the exposure further (fixed ..." (v13 line 1676)
- Checks of the method / Numerical checks of the fits; paragraph starting "The checks of Appendix~\ref{app:likelihood} compare each profile ..." (v13 line 1685)
- Checks of the method / Numerical checks of the fits; paragraph starting "At the likelihood maximum, with a free ..." (v13 line 1711)
- Checks of the method / Fitted indices in the curvature simulations; paragraph starting "\chg{We measured the fitted index in the ..." (v13 line 1721)
- Checks of the method / Fitted indices in the curvature simulations; paragraph starting "Mapping the fitted index against the generated ..." (v13 line 1740)
- Settings and results of the paper runs / Photons, timing and position of GRB 260226A; paragraph starting "The onset is at $15.84\pm0.54$\,s after the ..." (v13 line 1800)
- Settings and results of the paper runs / Comparisons with other analyses; paragraph starting "Table~\ref{tab:validation} lists the comparisons of Sections~\chg{\ref{sec:val-numerical}, \ref{sec:val-pilot} ..." (v13 line 1840)
- Settings and results of the paper runs / Comparisons with other analyses; table tab:validation (v13 line 1845)
- Settings and results of the paper runs / GRB 190114C in limb mode; paragraph starting "Beyond the pilot, GRB~190114C tests limb mode ..." (v13 line 1902)
- Settings and results of the paper runs / Flux evolution of the example and pilot bursts; paragraph starting "\chg{Table~\ref{tab:decay} compares the decay of GRB~260226A in ..." (v13 line 1958)
- Settings and results of the paper runs / Flux evolution of the example and pilot bursts; table tab:decay (v13 line 1963)
- Settings and results of the paper runs / Flux evolution of the example and pilot bursts; paragraph starting "The soft-spectrum screen flagged none of the ..." (v13 line 1990)

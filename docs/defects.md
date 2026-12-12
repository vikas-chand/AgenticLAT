# Defects found while building

Defects that our earlier analyses inherited or that building and reviewing the agent exposed, with the check now in
place and the commit that introduced it. This record moved on 5 Dec 2026 from the LATENT paper's former supplement
(draft v13), when the paper was set up for ApJ, which publishes no separate supplement. It records the enumerated
defects at the named commits; it does not certify the code.

| Defect | How it showed or was found | Check in the agent | Since |
| --- | --- | --- | --- |
| Every window given the livetime of the whole observation (inherited) | TS 29 where the parents gave 208–1636 | one exposure per window | 824c1b3 |
| Event class and response mismatched (inherited) | TS near zero in every fit | response derived from the class in one place | 824c1b3 |
| `gtsrcprob` wrote no probability column (inherited) | the task reported success | assert a finite column | 824c1b3 |
| Analysis region beyond the file's region (inherited) | the exposure step aborted | refuse the request | 1a944ae |
| One probability model over a long span (inherited) | 5 photons with P > 0.9 over 30 ks | probabilities from parent windows | 6670bd0 |
| 30-s spacecraft rows for short windows | flux 27% below the 1-s reference in a 1.3-s window | 1-s pointing file when given; short windows flagged | ce91925 |
| Failed parent dropped silently; partial run marked finished; cached fits reused without an identity check | first external review | run partial with failed windows listed; window identities | 85c156e |
| Null fit not checked for convergence | first external review | explicit null fit; return code 0 | 31104de |
| Fit identity missed templates, responses and modules | second external review | checksums of every module, the Fermitools packages and all inputs | 9a2e17e |
| Fit wrote new windows into another request's folder | pilot case F06 | refuse such a folder | 4873d63 |
| Localization crashed without free parameters | pilot case F13 | evaluate the model instead of minimising it | c039f3d |
| Profile tails outside the grid invented; timing origin could fall back to the decay origin | third external review | wider grid, zero-flux point, tested tails; timing from the GBM trigger | fc25ae5 |
| Profile refits fell into worse minima (α2 moved from 1.535 to 1.607 between reruns) | comparing reruns | two starts per grid point; a profile must reach its window fit | 1167cde |
| Simulated background drawn from three events | background check of the simulations | all events weighted by 1 − P (round 3) | fe1a2a8 |
| A rejected NewMinuit polish returned Minuit's earlier −lnL with refitted parameters | code review of 7 Dec 2026 | the refit's own −lnL returned (v1.0.1) | 0b1ca25 |
| The v1.0.1 refit failed good starts: Minuit restarted at its own minimum returned code 1 at the same −lnL | round 5 of the curvature simulations (51 BrokenPowerLaw2 starts in 45 of 200 simulations) | no refit: Minuit's own converged fit is restored (values, errors, covariance) and must give back its −lnL | v1.0.2 |
| A window whose burst flux is zero failed when no optimiser converged | catalog campaign: 53 of 54 faint-burst automatic runs partial (CAT-016) | refit with the index fixed at `ul_index`; the window gives an upper limit | v1.1.0 |
| A parent window without exposure to the burst made the run partial | catalog campaign (CAT-017) | the window is set aside and recorded; the run stays complete | v1.1.0 |
| Position radii up to 10^7 deg recorded as reliable; a burst without a measurable position failed the step | 7 campaign runs; windows without photons above `emin_loc` | radii above 5 deg rejected; `not_localized.json` and `summary.json` `localization_status` give the reason | v1.1.0 |
| The position window was the highest-TS window, even when it held few photons above `emin_loc` (GRB 170115B 1.7 deg from the catalog) | test reruns of 54 faint bursts, 11 Dec 2026 | the window with the most expected burst photons above `emin_loc` among windows with TS >= `ts_detect` | v1.1.0 |
| The photon figure stopped the run when no photon followed T0 | campaign lesson S1-24 | the figure is drawn without them | v1.1.0 |

Notes. Since: the commit that introduced the check. All checks are in the code of the v6 paper runs (1167cde); the
last is in the simulation scripts.

Sources (the paper's source record; the run of an unpublished burst is not named):

```text
paper/FermiLATAgent_paper_v3.tex (Tables 8-9, merged and shortened); paper/FermiLATAgent_paper_v2.tex (Table 3);
the automatic v6 run of an unpublished burst in runs/v6/ (summary.json: 5 photons);
review/FermiLATAgent_review_20261129/evidence/exposure_test_GRB260226A.csv;
git log and git show (824c1b3 likelihood.py docstring: gtsrcprob assert, irf/evclass assert; 1a944ae "refuse partly
overlapping ROI cones"; 6670bd0 parents; ce91925 short windows flagged; 85c156e failure propagation, cached-result
validation, run completion; 31104de explicit null fit; 9a2e17e full fit identity; 4873d63; c039f3d; fc25ae5;
1167cde; fe1a2a8 background generator); notes/REVIEW3_round3_adjudication.md (v5 reruns: 1.535 -> 1.607)
```

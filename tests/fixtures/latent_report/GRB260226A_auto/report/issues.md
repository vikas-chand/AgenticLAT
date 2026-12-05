# Issues: GRB 260226A (run status: complete)

Run folder: `/fixture/run`  
Made 2026-12-05T20:53:33Z from the run's own records.

1 issue(s); 0 need(s) the PI's action.

## Handled (informative)

### 1. null_fit_isotropic_at_bound (step fit, window 24 window(s))

- Error: IsotropicTemplate.Normalization at a bound of [0.1, 10] in the null fit (the model without the GRB)
- Windows: INT, P04, P05, P06, A01, A02, A03, A04, A05, A06, A07, A08, A09, A10, A11, A12, A13, A14, A15, A16, A17, A18, A19, A20
- Handled: informative: TS in these windows is set by the isotropic bounds; TS_bkg_constrained (isotropic prior N(1, 0.15)) is reported beside it

"""issues: the explicit issue report of a run (summary.json "issues" and report/issues.md), for the researcher.

The engine bounds its own retries (three optimisers per fit), sets a failed window aside, continues the independent
steps and marks the run partial. This module lists what happened, from the run folder's own records, so that the
coding agent can show it to the user and ask for a decision (PI decision, 5 Dec 2026). Each issue:
  kind             short category (window_failed, parent_window_failed, window_no_exposure, upper_limit_failed,
                   upper_limit_fallback, null_fit_isotropic_at_bound, localization_radius_unreliable,
                   localization_map_failed, step_failed, refused)
  step             the engine step (check-data, prepare, fit-INT, bin, fit, report, spectra, ..., localize)
  window, product  the window (or windows) or the product concerned, else null
  attempts         the optimisers or tools tried, with their return codes or errors
  error            what went wrong
  handled          how the engine handled it ("window set aside; run partial"), or "not handled: ..."
  needs_PI_action  true when a result is missing or cannot be quoted, with `request`: a one-line question to the PI
A refusal adds `suggested_fix`. Nothing here changes a result; it only reads the records the steps wrote.
"""
import json
import re
from pathlib import Path

from .util import angsep_deg, utc_now

SET_ASIDE = ('no_exposure', 'no_source_exposure')     # windows set aside without making the run partial
OPTIONAL_STEPS = ('spectra', 'photons', 'evolution', 'timing', 'soft', 'localize')
_LADDER = re.compile(r'no optimiser converged: (.*?)(?:\'\)|"\)|$)')


def _issue(kind, step, error, handled, needs, request=None, window=None, product=None, attempts=None, **extra):
    d = dict(kind=kind, step=step, window=window, product=product, attempts=attempts or [], error=error,
             handled=handled, needs_PI_action=bool(needs), request=request if needs else None)
    d.update(extra)
    return d


def parse_attempts(error):
    """Optimiser attempts from a retry-ladder error string ('no optimiser converged: Minuit code 101; NewMinuit code
    156; ...'), for records written before the attempts were stored as a list."""
    m = _LADDER.search(error or '')
    if not m:
        return []
    out = []
    for part in m.group(1).split('; '):
        mm = re.match(r'^(\S+) code (-?\d+)$', part.strip())
        out.append(dict(optimizer=mm.group(1), return_code=int(mm.group(2))) if mm else
                   dict(optimizer=part.split(' ')[0], error=part[len(part.split(' ')[0]):].strip()))
    return out


def fmt_attempts(attempts):
    out = []
    for a in attempts:
        bits = ([f"code {a['return_code']}"] if a.get('return_code') is not None else []) + \
               ([f"exit {a['exit_code']}"] if a.get('exit_code') is not None else []) + \
               ([str(a['status'])] if a.get('status') else [])
        if not bits and a.get('error'):
            bits = [str(a['error'])[:80]]
        out.append(f"{a.get('optimizer') or a.get('tool')} ({', '.join(bits) or 'no code'})")
    return '; '.join(out) or 'none recorded'


def _latest_attempt(out, name):
    """The last attempt_result.json of a window (fits/<name>_<UTC>_<id>/), or None."""
    cands = sorted((Path(out) / 'fits').glob(f'{name}_*/attempt_result.json'))
    cands = [c for c in cands if c.parent.name[len(name) + 1:len(name) + 2].isdigit()]
    return json.loads(cands[-1].read_text()) if cands else None


def _log_tail(out, name):
    f = Path(out) / 'logs' / f'fit_{name}.log'
    if not f.exists():
        return None
    lines = [x for x in f.read_text(errors='replace').strip().splitlines() if x.strip()]
    return lines[-1][:300] if lines else None


def _failure(out, name):
    """(error, attempts) of a window without an accepted result."""
    rec = _latest_attempt(out, name)
    if rec is None:
        return (_log_tail(out, name) or 'no result recorded'), []
    err = rec.get('error') or rec.get('reason') or f"status {rec.get('status')}"
    att = rec.get('fit_attempts') or parse_attempts(err)
    if not att and rec.get('null_fit'):
        nf = rec['null_fit']
        att = [dict(optimizer=e.split(':')[0], error=e.split(':', 1)[-1].strip()) for e in nf.get('errors', [])]
    m = re.match(r"^\w+\('(.*)'\)$", err)
    return (m.group(1) if m else err), att


def _all_three(att):
    return len(att) >= 3 and all(a.get('return_code') not in (0,) for a in att)


def no_exposure_cause(prep, req, t0, t1):
    """The likely reason a window has no good time: where the run's good time ends before it, and what the spacecraft
    file says just after that end (ROI beyond the zenith limit, SAA, data quality, LAT configuration). None if
    unknown."""
    gtis = prep.get('gtis_relative_s') or []
    if not gtis:
        return 'the selection has no good time at all'
    before = [b for a, b in gtis if b <= t0 + 1e-6]
    after = [a for a, b in gtis if a >= t1 - 1e-6]
    where = (f'the good time ends at {max(before):.1f} s' if before else 'no good time before the window') + \
        (f' and resumes at {min(after):.1f} s' if after else '')
    if not before:
        return where
    tend = max(before)
    why = None
    try:
        import numpy as np
        from astropy.io import fits
        T0 = float(req['event']['t0_met'])
        an = req['analysis']
        with fits.open(prep['ft2_path']) as h:
            sc = h['SC_DATA'].data
            start = np.asarray(sc['START'], float) - T0
            k = int(np.searchsorted(start, tend - 1e-6))
            if k >= len(sc):
                return where
            r = sc[k]
            zen = float(angsep_deg(float(req['event']['ra_deg']), float(req['event']['dec_deg']),
                                   float(r['RA_ZENITH']), float(r['DEC_ZENITH'])))
            if an.get('roicut', True) and zen + float(an['roi_deg']) >= float(an['zmax_deg']) - 0.5:
                why = (f"the ROI reached the zenith limit (source zenith {zen:.1f} deg + ROI {float(an['roi_deg']):g} "
                       f"deg >= zmax {float(an['zmax_deg']):g} deg)")
            elif 'IN_SAA' in sc.columns.names and bool(r['IN_SAA']):
                why = 'the spacecraft entered the SAA'
            elif 'DATA_QUAL' in sc.columns.names and int(r['DATA_QUAL']) <= 0:
                why = f"the spacecraft-file data quality is {int(r['DATA_QUAL'])}"
            elif 'LAT_CONFIG' in sc.columns.names and int(r['LAT_CONFIG']) != 1:
                why = f"LAT_CONFIG is {int(r['LAT_CONFIG'])}"
    except Exception:                       # the cause is informative only; never fail the report over it
        why = None
    return f'{where}: {why}' if why else where


def _step_issues(out, stages, window_kinds):
    """Issues of steps that exited nonzero. A required step that failed but let the run go on (fit with failed windows,
    an intermediate report over missing windows) is covered by the window issues, not repeated here."""
    issues = []
    for name, code in stages.items():
        if code in (0, None) or code == 2:
            continue
        if name in ('fit', 'fit-INT') and 'window_failed' in window_kinds:
            continue
        if name == 'report' and (Path(out) / 'summary.json').exists():
            continue
        if name in OPTIONAL_STEPS:
            err = f'exit {code}'
            if name == 'localize':
                fails = sorted((Path(out) / 'localization').glob('*/attempt_*/localization_failed.json'))
                if fails:
                    lf = json.loads(fails[-1].read_text())
                    err = f"exit {code}: {lf.get('step')} " + (f"exit code {lf['exit_code']}" if 'exit_code' in lf
                                                               else str(lf.get('reason', '')))
            issues.append(_issue('step_failed', name, err, 'step set aside: its results are missing; the other steps '
                                 'ran and their results stand; run partial', True,
                                 request=f"The optional step {name} failed ({err}). Please advise: rerun it after a "
                                         f"fix, or accept the partial run without its results."))
        else:
            issues.append(_issue('step_failed', name, f'exit {code}', 'not handled: a required step failed and the '
                                 'run stopped; later steps did not run', True,
                                 request=f"The required step {name} failed (exit {code}); details below and in the run "
                                         f"log. Please advise how to proceed."))
    return issues


def collect(out, req, stages=None, refusal=None):
    """The issue list of a run folder. stages: the run's step exit codes; refusal: dict(step, reason, suggested_fix)
    when a step refused."""
    out = Path(out)
    issues = []
    stages = stages or {}
    pj = out / 'prepare' / 'prepare_summary.json'
    prep = json.loads(pj.read_text()) if pj.exists() else None
    if refusal:
        issues.append(_issue('refused', refusal['step'], refusal['reason'],
                             'not handled: the run stopped (exit 2); nothing after this step ran', True,
                             request=(f"The request was refused at {refusal['step']}: {refusal['reason']}. Suggested "
                                      f"fix: {refusal['suggested_fix']}. Please correct the request (or confirm the "
                                      f"fix) and rerun into a new --out folder."),
                             suggested_fix=refusal['suggested_fix']))
    if prep is None:
        return issues + _step_issues(out, stages, set())
    n_head = len(issues)
    from .likelihood import all_windows, helper_windows
    helpers = helper_windows(out)
    parents = set()
    pp = out / 'prepare' / 'parents.json'
    if pp.exists():
        parents = {r['name'] for r in json.loads(pp.read_text())['windows']}
    rows = all_windows(out, prep)
    lc_rows = [r for r in rows if r['name'] not in helpers]
    finals = {}
    for r in rows:
        f = out / 'fits' / f"{r['name']}.json"
        if f.exists():
            finals[r['name']] = json.loads(f.read_text())
    with_exposure = [r for r in lc_rows if r['name'] in finals and finals[r['name']].get('status') not in SET_ASIDE]
    iso_bound = []
    for r in rows:
        name, d = r['name'], finals.get(r['name'])
        span = f"{float(r['tstart_s']):.4g}–{float(r['tstop_s']):.4g} s"
        if d is None:
            if r.get('status') != 'ready':
                continue
            ran = (name in parents and 'bin' in stages) or (name == 'INT' and 'fit-INT' in stages) or \
                (name not in helpers and 'fit' in stages) or _latest_attempt(out, name) is not None
            if not ran:
                continue
            err, att = _failure(out, name)
            three = 'with all three optimisers' if _all_three(att) else f'({err[:120]})'
            if name in parents:
                issues.append(_issue(
                    'parent_window_failed', 'bin', err, 'window set aside: its photons are not in the bins; the other '
                    'parent windows gave the probabilities; run partial', True, window=name, attempts=att,
                    request=f"Parent window {name} ({float(r['tstart_s']):.0f}–{float(r['tstop_s']):.0f} s, "
                            f"{r.get('n_events')} events) failed {three}; its photons are not in the bins. Please "
                            f"advise: widen or split the window, or accept the partial run."))
            elif name == 'INT':
                issues.append(_issue(
                    'window_failed', 'fit-INT', err, 'not handled: the whole-span window INT is required for the '
                    'automatic bins; the run stopped', True, window=name, attempts=att,
                    request=f"The whole-span window INT ({span}) failed {three}. Please advise: change the span or "
                            f"the background treatment, or give the windows explicitly."))
            else:
                issues.append(_issue(
                    'window_failed', 'fit', err, 'window set aside: not in the light curve or the decay fit; run '
                    'partial', True, window=name, attempts=att,
                    request=f"Window {name} ({span}, {r.get('n_events')} events) failed {three}; it is missing from "
                            f"the light curve. Please advise: merge or split the window, change the binning, or "
                            f"accept the partial run."))
            continue
        st = d.get('status')
        if st in SET_ASIDE:
            if name in helpers:
                continue
            cause = no_exposure_cause(prep, req, float(r['tstart_s']), float(r['tstop_s'])) \
                if st == 'no_exposure' else d.get('reason')
            none_left = not with_exposure
            issues.append(_issue(
                'window_no_exposure', 'fit', 'no good time / no exposure in the window'
                + (' (nonpositive source response)' if st == 'no_source_exposure' else '')
                + (f'; {cause}' if cause else ''),
                'window set aside (no flux, no upper limit); other windows analysed' if not none_left else
                'window set aside; no window of the request has exposure', none_left, window=name,
                request='No window of the request has exposure (' + (cause or 'no good time') + '). Please advise: '
                        'move the windows into the good time, or use the limb option (analysis.roicut false).'))
        elif st == 'upper_limit_failed':
            issues.append(_issue(
                'upper_limit_failed', 'fit', d.get('UL_error') or 'upper limit failed', 'window kept without an upper '
                'limit (not plotted); run partial', True, window=name,
                request=f"Window {name} ({span}) is below the TS threshold but both upper-limit methods failed. "
                        f"Please advise: accept it without a limit, or merge it with a neighbour."))
        if st == 'ok' and 'fallback' in str(d.get('UL_method') or ''):
            prof = d.get('UL_profile') or {}
            issues.append(_issue(
                'upper_limit_fallback', 'fit', str(prof.get('error') or d['UL_method'])[:300],
                'the Fermitools Bayesian upper limit is reported instead (UL_method in fits/' + name + '.json)', False,
                window=name, attempts=[dict(tool=prof.get('tool', 'UpperLimits.UpperLimit.compute'), status='failed'),
                                       dict(tool='UpperLimits.bayesianUL', status='ok')]))
        nf = d.get('null_fit') or {}
        if st == 'ok' and any(k.startswith('IsotropicTemplate.') for k in nf.get('nuisance_at_bound') or []):
            iso_bound.append(name)
    if iso_bound:
        issues.append(_issue(
            'null_fit_isotropic_at_bound', 'fit', 'IsotropicTemplate.Normalization at a bound of [0.1, 10] in the null '
            'fit (the model without the GRB)', 'informative: TS in these windows is set by the isotropic bounds; '
            'TS_bkg_constrained (isotropic prior N(1, 0.15)) is reported beside it', False,
            window=f'{len(iso_bound)} window(s)', windows=iso_bound))
    lj = out / 'report' / 'localization.json'
    if lj.exists() and stages.get('localize', 0) == 0:
        loc = json.loads(lj.read_text())
        att = [dict(tool='gtfindsrc', exit_code=0)]
        for m in (loc.get('gttsmap') or {}).get('maps') or []:
            att.append(dict(tool='gttsmap', exit_code=m.get('exit_code'), status='capped' if m.get('capped') else
                            ('valid' if m.get('valid') else 'not valid')))
        for m in ((loc.get('profile_grid') or {}).get('maps') or []):
            att.append(dict(tool='profile_grid', status=m.get('status') if m.get('status') != 'ok' else
                            ('valid' if m.get('valid') else 'not valid'), error=m.get('error', '')))
        if loc.get('radius_reliable') is False:
            issues.append(_issue(
                'localization_radius_unreliable', 'localize', loc.get('radius_reason') or 'radius unreliable',
                'position reported; the radius is flagged radius_reliable false (do not quote it)', True,
                window=loc.get('window'), product='report/localization.json', attempts=att,
                request=f"The localization radius of window {loc.get('window')} is unreliable "
                        f"({loc.get('radius_reason')}). Please advise: localize on another window (localize --window), "
                        f"or accept the position without a quotable radius."))
        else:
            bad = [a for a in att[1:] if (a.get('exit_code') not in (None, 0)) or a.get('status') == 'failed']
            if bad:
                issues.append(_issue(
                    'localization_map_failed', 'localize', '; '.join(f"{a['tool']} " + (
                        f"exit {a['exit_code']}" if a.get('exit_code') not in (None, 0) else str(a.get('error'))[:150])
                        for a in bad), f"cross-check map not available; radius from {loc.get('radius_source')}",
                    False, window=loc.get('window'), product='report/localization.json', attempts=att))
    kinds = {i['kind'] for i in issues[n_head:]}
    return issues[:n_head] + _step_issues(out, stages, kinds) + issues[n_head:]


def counts(issues):
    return dict(n_issues=len(issues), n_needs_PI_action=sum(bool(i['needs_PI_action']) for i in issues))


def render_md(issues, event=None, run_status=None, out=None):
    """report/issues.md: the same list, for a person."""
    c = counts(issues)
    lines = [f"# Issues: {event or 'run'} (run status: {run_status or 'unknown'})", '',
             f"Run folder: `{out}`  " if out else '', f"Made {utc_now()} from the run's own records.", '']
    if not issues:
        lines += ['No issues: no step failed or refused, no window was set aside and no result needs a decision.', '']
        return '\n'.join(lines)
    lines += [f"{c['n_issues']} issue(s); {c['n_needs_PI_action']} need(s) the PI's action.", '']
    for title, sel in (('Needs the PI\'s action', True), ('Handled (informative)', False)):
        group = [i for i in issues if bool(i['needs_PI_action']) == sel]
        if not group:
            continue
        lines += [f'## {title}', '']
        for k, i in enumerate(group, 1):
            where = ', '.join(x for x in (f"window {i['window']}" if i.get('window') else '',
                                          f"product {i['product']}" if i.get('product') else '') if x)
            lines += [f"### {k}. {i['kind']} (step {i['step']}{', ' + where if where else ''})", '',
                      f"- Error: {i['error']}"]
            if i.get('windows'):
                lines.append(f"- Windows: {', '.join(i['windows'])}")
            if i.get('attempts'):
                lines.append(f"- Attempts: {fmt_attempts(i['attempts'])}")
            lines.append(f"- Handled: {i['handled']}")
            if i.get('suggested_fix'):
                lines.append(f"- Suggested fix: {i['suggested_fix']}")
            if i.get('request'):
                lines.append(f"- Request to the PI: {i['request']}")
            lines.append('')
    return '\n'.join(lines)


SUGGESTED_FIX = (
    ('ft1 coverage', 'give FT1 files that cover every window, or shorten the windows to the FT1 span'),
    ('ft1 duplicates', 'remove the duplicated FT1 file from data.ft1'),
    ('environment', 'run through bin/agenticlat (it activates the Fermitools environment)'),
    ('irf', 'use a GtBurst IRF key such as p8_transient020e'),
    ('ft1', 'correct the data.ft1 path'),
    ('ft2 coverage', 'give a spacecraft file that covers the windows (plus the margin)'),
    ('ft2', 'correct the data.ft2 path'),
    ('event class', 'use an irf_key whose event class the FT1 file holds'),
    ('roi', 'use the FT1 ROI centre as the position, or a smaller analysis.roi_deg inside the file ROI'),
    ('energy', 'set analysis.emin_mev/emax_mev inside the energy range of the FT1 file'),
    ('limb', 'use the limb option (analysis.roicut false with analysis.exposure cube)'),
    ('catalog', 'correct analysis.catalog_xml'),
    ('reference', 'correct reference.table'),
    ('templates', 'install the diffuse templates of the Fermitools environment'),
)


def suggested_fix(step, reason):
    """A one-line fix for a refusal."""
    low = (reason or '').lower()
    if 'new --out folder' in low or 'different request' in low or 'another request' in low or 'belong to another' in low:
        return 'use a new --out folder (a finished run is never overwritten)'
    if step == 'request':
        return 'correct the request field named in the reason (schemas/request.schema.json, docs/PLUGIN_CONTRACT.md)'
    if step == 'check-data':
        for check, fix in SUGGESTED_FIX:
            if low.startswith(check + ':'):
                return fix
        return 'correct the request or the files named in check_data.json'
    if 'check-data' in low:
        return 'run check-data for this request first and resolve every REFUSE'
    return 'see the reason; correct the request and rerun into a new --out folder'


def refusal_record(step, out, printed):
    """dict(step, reason, suggested_fix) of a refused step; the reason from check_data.json for check-data, else from
    the lines the step printed."""
    reason = None
    if step == 'check-data' and (Path(out) / 'check_data.json').exists():
        cd = json.loads((Path(out) / 'check_data.json').read_text())
        refs = [f for f in cd.get('findings', []) if f.get('level') == 'refuse']
        if refs:
            reason = '; '.join(f"{f['check']}: {f['detail']}" for f in refs)
            fixes = list(dict.fromkeys(suggested_fix(step, f"{f['check']}: {f['detail']}") for f in refs))
            return dict(step=step, reason=reason[:600], suggested_fix='; '.join(fixes))
    if not reason:
        hits = [x.strip() for x in printed if 'refus' in x.lower()]
        reason = ' '.join(hits[-2:]) if hits else (printed[-1].strip() if printed else 'refused (no reason printed)')
    return dict(step=step, reason=reason[:600], suggested_fix=suggested_fix(step, reason))


def write_standalone(out, req, run_status, stages, refusal=None, event=None):
    """Issue report of a run that stopped before the report step (a refusal or a failed required step). A run folder
    without summary.json gets report/issues.md and a minimal summary.json (run_status, stages, issues, the issues file
    as its one product). A folder that already holds a summary.json (another run) is not touched: the report goes to
    a new file issues_<UTC>.md beside it. Returns the path of the markdown file."""
    import time
    from .util import sha256, write_json
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    issues = collect(out, req, stages=stages, refusal=refusal) if req else \
        ([_issue('refused', refusal['step'], refusal['reason'], 'not handled: the run stopped (exit 2); nothing ran',
                 True, request=f"The request was refused: {refusal['reason']}. Suggested fix: "
                               f"{refusal['suggested_fix']}. Please correct the request and rerun.",
                 suggested_fix=refusal['suggested_fix'])] if refusal else [])
    ev = event or ((req or {}).get('event') or {}).get('name')
    md = render_md(issues, ev, run_status, out)
    if (out / 'summary.json').exists():
        path = out / f"issues_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}.md"
        path.write_text(md)
        return path
    (out / 'report').mkdir(exist_ok=True)
    path = out / 'report' / 'issues.md'
    path.write_text(md)
    write_json(out / 'summary.json', dict(
        status='refused' if run_status == 'refused' else 'failed', made_utc=utc_now(), event=ev, out_dir=str(out),
        run_status=run_status, stages=stages, issues=issues, issues_counts=counts(issues),
        issues_file=str(path), products=[dict(path=str(path), sha256=sha256(path))],
        request_sha256=(req or {}).get('_sha256')))
    return path

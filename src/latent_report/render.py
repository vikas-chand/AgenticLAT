"""Render the record as one LaTeX document. The renderer owns the shape; the agent owns only the prose slots.

The document carries four placeholder lines, each a LaTeX comment so the unstamped file compiles:
  %%STAMP-STATUS%%   the stamp line in the front-page status box
  %%STAMP-ISSUES%%   the stamp's FAIL items (or the statement that there are none) in the issues section
  %%STAMP-PROV%%     the stamp paragraph in the provenance section
  %%STAMP-CLOSING%%  the per-section stamp table on the closing page
The release differs from the stamped (unstamped) text only at these four lines (sign.release checks it).
"""
import math
import re
import platform
from pathlib import Path

from . import AUTHOR, GENAI_STATEMENT, PDF_CREATOR, __version__
from .util import finite, fnum, fpm, fsci, mant_exp, tex, tex_break, tex_path

RUN_PREFIX = '../'   # the run folder as seen from the report folder; set by render()
PLACEHOLDERS = ('%%STAMP-STATUS%%', '%%STAMP-ISSUES%%', '%%STAMP-PROV%%', '%%STAMP-CLOSING%%')


# ------------------------------------------------------------------------------------------------ small helpers
def V(part, name, default=None):
    sv = part['values'].get(name)
    return default if sv is None else sv['value']


def P(part, name, default=None):
    sv = part['presentation'].get(name)
    return default if sv is None else sv['value']


def T(part, tid):
    return next(t for t in part['tables'] if t['id'] == tid)


def F(part, fid):
    return next((f for f in part['figures'] if f['id'] == fid), None)


def deg(x, nd=4):
    return f'{x:.{nd}f}$^\\circ$' if finite(x) else '--'


def yesno(x):
    return 'yes' if x is True else 'no' if x is False else '--'


def lst(items):
    items = [str(i) for i in items or []]
    return ', '.join(items) if items else 'none'


def cell(x, nd=2):
    if isinstance(x, bool):
        return yesno(x)
    if isinstance(x, int):
        return str(x)
    if isinstance(x, float):
        return fnum(x, nd)
    if x is None:
        return '--'
    return tex(x)


def scol(x, nd):
    """A cell for a siunitx S column: a plain number, or a braced text for anything else."""
    if isinstance(x, bool) or not finite(x):
        return '{--}'
    return f'{x:.{nd}f}'


def longtable(spec, head, rows, caption, label, size=r'\small', note=None):
    n = len(head)
    out = ['{' + size, r'\begin{longtable}{' + spec + '}', r'\caption{' + caption + r'}\label{' + label + r'}\\',
           r'\toprule', ' & '.join(head) + r' \\', r'\midrule', r'\endfirsthead',
           r'\multicolumn{' + str(n) + r'}{l}{\footnotesize\itshape Table~\thetable{} (continued)}\\',
           r'\toprule', ' & '.join(head) + r' \\', r'\midrule', r'\endhead', r'\bottomrule']
    if note:
        out.append(r'\multicolumn{' + str(n) + r'}{L{0.95\linewidth}}{\footnotesize ' + note + r'}\\')
    out += [r'\endlastfoot', r'\midrule\multicolumn{' + str(n) + r'}{r}{\footnotesize\itshape continued}\\',
            r'\endfoot']
    out += [r if isinstance(r, str) else ' & '.join(r) + r' \\' for r in rows]
    out += [r'\end{longtable}', '}']
    return '\n'.join(out)


def figure(path, caption, label, width=r'\linewidth'):
    return '\n'.join([r'\begin{figure}[htbp]', r'\centering', rf'\includegraphics[width={width}]{{{path}}}',
                      r'\caption{' + caption + r'}\label{' + label + '}', r'\end{figure}'])


def prose(part, slot):
    t = (part.get('prose') or {}).get(slot, {}).get('text', '').strip()
    return t


# The engine's notes are written for code; the report prints them in words and math. FULL holds the faithful written
# form of each known note (exact match); any other text is escaped and its code tokens rewritten (TOKENS).
FULL = {
    "TS: isotropic normalisation free within [0.1, 10] (gtburst bounds); detections and upper limits use TS. "
    "TS_bkg_constrained: both models refitted with a Gaussian prior (mean 1, sigma 0.15) on the isotropic template "
    "normalisation (after the 1st LAT GRB catalog, which puts such a prior on its BKGE background estimate instead). In "
    "windows of seconds the isotropic normalisation is not constrained by the data, so TS there depends on this "
    "treatment.":
        r"TS is computed with the isotropic normalisation free within [0.1, 10] (the gtburst bounds), and detections "
        r"and upper limits use it. TS$_\mathrm{bkg}$ refits both models with a Gaussian prior of mean 1 and width 0.15 "
        r"on the normalisation of the isotropic template (after the first LAT GRB catalogue, which puts such a prior on "
        r"its BKGE background estimate instead). In windows of seconds the data do not constrain the isotropic "
        r"normalisation, so TS there depends on this treatment.",
    "the onset photon gets its P from the model fitted in its window (first_photon_window), so another binning can "
    "move the onset; first_photon_err_s is the catalogue uncertainty (t2 - t1)/2 and does not include that dependence":
        r"The onset photon takes its probability from the model fitted in its own window, so another binning can move "
        r"the onset; the quoted uncertainty is the catalogue's $(t_2 - t_1)/2$ and does not include that dependence",
    "probability-weighted duration, conditional on the analysed windows, the fitted probabilities and the response "
    "(related to, not the same as, the 1st-catalog estimator)":
        r"a probability-weighted duration, conditional on the analysed windows, the fitted probabilities and the "
        r"response (related to, but not the same as, the estimator of the first LAT GRB catalogue)",
    "T95 is a lower limit when the last analysed window is still a detection":
        r"$T_{95}$ is a lower limit when the last analysed window is still a detection",
    "gtfindsrc: 68% radius of the tool's circular paraboloid fit to -lnL (1.51/sqrt(2 AA)), scaled by "
    "sqrt(chi2_2dof(CL))/1.51":
        r"the 68\% radius of the circular paraboloid that \texttt{gtfindsrc} fits to $-\ln L$, $1.51/\sqrt{2A}$, scaled "
        r"to other levels by $\sqrt{\chi^2_2(\mathrm{CL})}/1.51$",
    "fails when offset > r90 and 4.605 (offset/r90)^2 > 3 max(delta_TS_request, 1)":
        r"it fails when the offset exceeds $r_{90}$ and $4.605\,(\mathrm{offset}/r_{90})^2 > "
        r"3\max(\Delta\mathrm{TS}_\mathrm{request}, 1)$",
    "direct FT2 integration (expCube=None)": "direct integration over the FT2 (no exposure cube)",
    "direct FT2 integration (expcube=none)": "direct integration over the FT2 (no exposure cube)",
    "S = sum of -2 Delta lnL from each window's own best flux: for Gaussian windows it is the chi^2; descriptive, not a "
    "calibrated goodness of fit":
        r"$S$ is the sum over the windows of $-2\Delta\ln L$ from each window's own best flux; for Gaussian windows it "
        r"is the $\chi^2$; it is descriptive, not a calibrated goodness of fit",
    "likelihood-ratio intervals (Delta S = 1): asymptotic, conditional on T0 and the binning; the T0-scan range is a "
    "separate systematic, not a Gaussian error":
        r"The errors are likelihood-ratio intervals ($\Delta S = 1$), asymptotic and conditional on $T_0$ and the "
        r"binning; the range of the T0 scan is a separate systematic, not a Gaussian error",
    "descriptive; relative preference (AIC) is not adequacy":
        "descriptive; a relative preference by the AIC is not adequacy",
    "a model is valid if its fit converged with finite errors and no parameter at a fit limit; an alternative is "
    "preferred if valid and Delta AIC > 2 against a valid PL (penalty = extra free parameters actually fitted); "
    "preferred is null when the PL baseline is not valid":
        r"a model is valid if its fit converged with finite errors and no parameter at a fit limit; an alternative is "
        r"preferred if it is valid and $\Delta$AIC $> 2$ against a valid PowerLaw2, with the penalty counted from the "
        r"extra free parameters actually fitted; no model is preferred when the PowerLaw2 baseline is not valid",
    "Delta AIC > 2 is a model preference, not a detection of curvature; TS_curv_nominal_sigma assumes Wilks and is not "
    "calibrated":
        r"A $\Delta$AIC $> 2$ is a model preference, not a detection of curvature; the nominal significance of "
        r"TS$_\mathrm{curv}$ assumes Wilks' theorem and is not calibrated",
    "Monte Carlo over the measured indices: each drawn from N(gamma_soft, its error); spans fixed":
        r"a Monte Carlo over the measured indices, each drawn from a Gaussian with mean $\gamma_\mathrm{soft}$ and the "
        r"bin's error; spans fixed",
    "a retrieval flag: sufficient LAT emission with an unusually soft fitted index; not by itself a second component. "
    "The maximised local score is a ranking statistic; trials.p_value corrects it for the many overlapping spans "
    "(conditional on the bins and their errors)":
        r"A retrieval flag: sufficient LAT emission with an unusually soft fitted index, not by itself a second "
        r"component. The maximised local score is a ranking statistic; the trials-corrected $p$ corrects it for the many "
        r"overlapping spans (conditional on the bins and their errors).",
    "no span with mean index <= gamma_mean: nothing to test":
        r"no span has a mean index at or below $\gamma_\mathrm{mean}$, so there is nothing to test",
    "informative: TS in these windows is set by the isotropic bounds; TS_bkg_constrained (isotropic prior N(1, 0.15)) "
    "is reported beside it":
        r"informative: TS in these windows is set by the isotropic bounds; TS$_\mathrm{bkg}$ (isotropic prior of mean 1 "
        r"and width 0.15) is reported beside it",
}
TOKENS = [(r'TS\_bkg\_constrained', r'TS$_\mathrm{bkg}$'), (r'TS\_curv', r'TS$_\mathrm{curv}$'),
          ('Delta AIC', r'$\Delta$AIC'), (' >= ', r' $\ge$ '), (' <= ', r' $\le$ '), (' > ', ' $>$ '),
          (' < ', ' $<$ '), (r'gamma\_soft', r'$\gamma_\mathrm{soft}$'), (r'gamma\_mean', r'$\gamma_\mathrm{mean}$'),
          (r'profile\_grid.run\_map', r'\texttt{profile\_grid.run\_map}'), ('1st-catalog', 'first LAT GRB catalogue')]


def words(s):
    """An engine note in words and math: its faithful written form when known, else escaped with code tokens rewritten."""
    if s is None:
        return '--'
    s = str(s)
    if s in FULL:
        return FULL[s]
    t = tex(s)
    for a, b in TOKENS:
        t = t.replace(a, b)
    return t


def sources_line(part):
    """One unobtrusive line at the end of a section naming the run files behind it."""
    names = _files_of(part)
    if not names:
        return ''
    return (r'\par\smallskip\noindent{\footnotesize\textcolor{black!55}{Sources of this section: '
            + ', '.join(r'\texttt{' + tex_break(n) + '}' for n in names) + '.}}')


def gti_text(ivs, nd=2):
    return '; '.join(f'{a:.{nd}f}--{b:.{nd}f}' for a, b in ivs) if ivs else 'none'


INDEX_NAMES = {'alpha': r'$\alpha$', 'alpha1': r'$\alpha_1$', 'alpha2': r'$\alpha_2$'}
BIN_LABELS = {'span': 'Span [s]', 'scheme': 'Scheme', 'min_photons': 'Minimum photons per window',
              'p_min': r'Probability threshold $p_\mathrm{min}$', 'per_decade': 'Fine bins per decade',
              'p0': r'Bayesian-block false-alarm probability $p_0$', 'bb_input': 'Bayesian-block input'}
SOFT_LABELS = {'gamma_soft': r'Soft threshold $\gamma_\mathrm{soft}$', 'gamma_mean': r'Mean-index limit $\gamma_\mathrm{mean}$',
               't_min_s': 'Minimum duration [s]', 'n_sigma': r'Required significance [$\sigma$]',
               'min_coverage': 'Minimum measured coverage', 'max_gap_s': 'Largest gap [s]', 'start': 'Start',
               'measured': 'Measured bins'}


def rule_words(ld, meta):
    """The run's detection rule in words and math, from its structured fields (and its citation, when it names one)."""
    m = re.search(r'\(([0-9]{4}\S+)\s+Sect\.\s*([\d.]+)\)', str(ld.get('rule', '')))
    cite = f' after the second LAT GRB catalogue ({tex(m.group(1))}, Sect.~{m.group(2)})' if m else ''
    return (f'which asks for TS\\,$\\ge$\\,{ld["TS_min"]:g} and at least {ld["n_P_gt_0p9_min"]} photons with $P>0.9$ in '
            f'one window fixed before the fit{cite}; light-curve points use the weaker threshold TS\\,$\\ge$\\,'
            f'{meta.get("ts_detect", 10):g}. It is an operational criterion for a window chosen in advance, not an '
            f'unconditional 5$\\sigma$ claim.')


# ------------------------------------------------------------------------------------------------ preamble
def preamble(rec, front):
    ev = rec['event']
    keywords = ', '.join([ev, ev.replace(' ', ''), 'Fermi-LAT', 'gamma-ray burst', 'LATENT', 'AI agent',
                          'Agentic AI'])
    return '\n'.join([
        r'\documentclass[11pt,a4paper]{article}',
        r'\usepackage[a4paper,margin=2.2cm,headheight=14pt]{geometry}',
        r'\usepackage[T1]{fontenc}', r'\usepackage{newtxtext,newtxmath}', r'\usepackage{microtype}',
        r'\usepackage{graphicx,booktabs,longtable,array,xcolor,caption,fancyhdr}',
        r'\usepackage[section]{placeins}', r'\usepackage{siunitx}',
        r'\sisetup{group-digits=false,table-alignment-mode=format,table-number-alignment=center}',
        r'\usepackage{hyperref}',
        r'\hypersetup{colorlinks,linkcolor=blue!45!black,urlcolor=blue!45!black,',
        r'  pdftitle={' + tex(ev) + r': Fermi-LAT analysis by LATENT},',
        r'  pdfauthor={' + AUTHOR + '},',
        r'  pdfsubject={LATENT event report of the run ' + tex(rec['run']) + r': every product of the run, presented; '
        r'released only with an independent stamp},',
        r'  pdfkeywords={' + tex(keywords) + '},',
        r'  pdfcreator={' + PDF_CREATOR + '}}',
        r'\captionsetup{font=small,labelfont=bf}',
        r'\setlength{\emergencystretch}{3em}',
        r'\newcolumntype{L}[1]{>{\raggedright\arraybackslash}p{#1}}',
        r'\newcommand{\src}[1]{{\footnotesize\textcolor{black!60}{[#1]}}}',
        r'\pagestyle{fancy}\fancyhf{}',
        r'\lhead{\small LATENT event report: ' + tex(ev) + '}',
        r'\rhead{\small run \texttt{' + tex(rec['run']) + '}}',
        r'\cfoot{\thepage}', r'\renewcommand{\headrulewidth}{0.4pt}',
        r'\fancypagestyle{plain}{\fancyhf{}\cfoot{\thepage}\renewcommand{\headrulewidth}{0pt}}',
        r'\begin{document}', '',
    ])


# ------------------------------------------------------------------------------------------------ front matter
def front_page(rec, parts, made_utc):
    p0 = parts['request']
    issues = parts['issues']
    ver = V(issues, 'verify')
    vline = (ver['output'][0] if ver and ver['output'] else 'no output')
    sm = rec['summary']
    findings = (sm.get('prose') or {}).get('findings', {}).get('text', '')
    items = [s.strip() for s in findings.split('\n') if s.strip()]
    out = [
        r'\thispagestyle{plain}',
        r'\begin{center}',
        r'{\LARGE\bfseries ' + tex(rec['event']) + r': Fermi-LAT analysis by LATENT}\\[5pt]',
        r'{\large Event report of the run \texttt{' + tex(rec['run']) + r'}}\\[10pt]',
        r'{\normalsize ' + AUTHOR + r'}\\[2pt]',
        r'{\small ' + made_utc + r'}',
        r'\end{center}', '',
        r'\noindent\fbox{\parbox{\dimexpr\linewidth-2\fboxsep-2\fboxrule}{\small',
        r'\textbf{GenAI statement.} ' + GENAI_STATEMENT + r'\\[3pt]',
        r'\textbf{Status.} Unofficial report. It presents the products '
        r'of one LATENT run and recomputes no analysis result. Run status: \texttt{' + tex(V(p0, 'run_status'))
        + r'} (\texttt{summary.json}). \texttt{agenticlat verify} at report time: ' + tex(vline.replace('verify: ', ''))
        + f' (exit code {ver["exit_code"]})' + r'.'
        + (r' Section~\ref{sec:literature} compares the run with published results; unlike the rest of the report, '
           r'it reads sources outside the run (\texttt{literature/}), and it refits nothing.' if 'literature' in parts
           else '') + r'\\[3pt]',
        PLACEHOLDERS[0],
        r'}}', '',
        r'\section*{Summary}',
        r'\begin{enumerate}\itemsep2pt',
    ]
    out += [r'\item ' + it for it in items] or [r'\item (no findings written)']
    out += [r'\end{enumerate}', '']
    out.append(inputs_table(rec, parts))
    out += [r'\clearpage', r'\tableofcontents', r'\clearpage']
    return '\n'.join(out)


def inputs_table(rec, parts):
    p0, p2 = parts['request'], parts['selection']
    files = {f['role']: f for f in T(p0, 'files')['rows']}
    sel = V(p2, 'gtselect')

    def fl(role):
        f = files.get(role)
        return (tex_path(Path(f['path']).name) + f' ({f["bytes"]} bytes)') if f else '--'
    rq = V(p0, 'request_path')
    rq_ok = V(p0, 'request_sha256_now') == V(p0, 'request_sha256_recorded')
    trig = V(p0, 'trigger_met')
    rows = [
        ('Event', tex(V(p0, 'event'))),
        ('Run folder', tex_path(rec['run'])),
        ('Request', tex_path(Path(rq).name if rq else '--') + (' (SHA-256 equals the run\'s record)' if rq_ok else
                                                                ' (SHA-256 differs from the run\'s record)')),
        ('$T_0$ of the windows', f'MET {V(p0, "t0_met"):.3f}'),
        ('Timing origin', (f'MET {trig:.3f}; ' + tex(V(p0, 'trigger_source') or '')) if finite(trig) else
         'the window $T_0$'),
        ('Request position (J2000)', f'RA {deg(V(p0, "ra_deg"))}, Dec {deg(V(p0, "dec_deg"))}'),
        ('IRF and event class', tex(V(p0, 'irf')) + f', evclass {V(p0, "evclass")}'),
        ('Band, ROI, zenith limit', f'{sel["emin"]:g}--{sel["emax"]:g} MeV, {sel["rad"]:g}$^\\circ$, '
                                    f'{sel["zmax"]:g}$^\\circ$'),
        ('FT1 events', fl('ft1')), ('FT2 pointing', fl('ft2')), ('Source catalogue', fl('catalog')),
        ('Diffuse templates', fl('galactic_template') + '; ' + fl('isotropic_template')),
        ('Fermitools', tex(lst(V(p0, 'software')))),
        ('Engine code', r'\texttt{code\_sha256} ' + r'\texttt{' + V(p0, 'code_sha256')[:16] + r'}\ldots'
         + ((' (' + tex(V(p0, 'commit_record')) + ')') if V(p0, 'commit_record') else '')),
        ('Run made', tex(V(p0, 'made_utc')) + r'; run status \texttt{' + tex(V(p0, 'run_status')) + '}'),
    ]
    body = [rf'{a} & {b} \\' for a, b in rows]
    return '\n'.join([r'\begin{table}[htbp]', r'\centering', r'\caption{Inputs of the run}\label{tab:inputs}',
                      r'\small', r'\begin{tabular}{@{}L{0.27\linewidth}L{0.68\linewidth}@{}}', r'\toprule',
                      r'Item & Value \\', r'\midrule'] + body + [r'\bottomrule', r'\end{tabular}', r'\end{table}'])


# ------------------------------------------------------------------------------------------------ sections
def sec_request(p, rec):
    out = [r'\section{Request and data check}\label{sec:request}', prose(p, 'opening'), '']
    fnd = T(p, 'findings')['rows']
    n_ok = sum(f['level'] == 'ok' for f in fnd)
    out.append(f'The data check (\\texttt{{check-data}}, {tex(V(p, "check_utc"))}) returned status '
               f'\\texttt{{{tex(V(p, "check_status"))}}} with {len(fnd)} findings, {n_ok} of them at level '
               r'\texttt{ok} (Table~\ref{tab:findings}). ')
    rows = [[tex(f['level']), tex(f['check']), tex_break(f['detail'])] for f in fnd]
    out.append(longtable(r'@{}l l L{0.62\linewidth}@{}', ['Level', 'Check', 'Detail'], rows,
                         'Findings of the data check, as recorded in \\texttt{check\\_data.json}.', 'tab:findings'))
    rq = T(p, 'request')
    rows = [[r'\texttt{' + tex(r_['key']) + '}', tex_break(r_['value']) if not isinstance(r_['value'], list) else
             tex_break(', '.join(map(str, r_['value'])))] for r_ in rq['rows']]
    same = V(p, 'request_sha256_now') == V(p, 'request_sha256_recorded')
    out.append(f'The request file {tex_path(Path(V(p, "request_path") or "--").name)} has SHA-256 '
               f'\\texttt{{{(V(p, "request_sha256_now") or "--")[:16]}}}\\ldots{{}} at report time, '
               + ('the value the run recorded' if same else 'which is NOT the value the run recorded')
               + r' (Table~\ref{tab:request}). ')   # the resolved-settings hash cannot be recomputed from the run folder: not printed (stamp C036)
    out.append(longtable(r'@{}L{0.34\linewidth}L{0.6\linewidth}@{}', ['Field', 'Value'], rows,
                         'The request as written (fields left out take the engine defaults; the resolved values '
                         'appear in the sections that use them).', 'tab:request'))
    st = T(p, 'stages')['rows']
    out.append('Every stage of the run returned an exit code: ' +
               ', '.join(f'\\texttt{{{tex(s["stage"])}}}~{s["exit"]}' for s in st) + '. ')
    eq = V(p, 'code_sha256') == V(p, 'engine_code_sha256_now')
    out.append(f'All {V(p, "n_fit_records")} fit records carry the engine identity \\texttt{{code\\_sha256}} '
               f'\\texttt{{{V(p, "code_sha256")[:16]}}}\\ldots{{}}'
               + ('' if V(p, 'code_sha256_all_fits_equal') else ' (the records do NOT agree)')
               + ', and the engine code hashed at report time ' + ('has the same value' if eq else
                                                                   'has a DIFFERENT value')
               + f'. The Fermitools packages were {tex(lst(V(p, "fermitools")))}.'
               + (f' The batch that made the run recorded ``{tex(V(p, "commit_record"))}\'\'.'
                  if V(p, 'commit_record') else '') + ' ')
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


def sec_navigation(p, rec):
    out = [r'\section{Navigation and good time}\label{sec:navigation}', prose(p, 'opening'), '']
    gtis = V(p, 'gtis_run')
    limb = V(p, 'gtmktime_roicut') == 'no'                 # limb mode (campaign lesson S9-12)
    if p['presentation'].get('unavailable'):
        out.append('The FT2 file is not on disk, so no navigation curves are drawn: ' +
                   tex(P(p, 'unavailable')) + '.')
    else:
        nav = F(p, 'navigation')
        trk = F(p, 'groundtrack')
        ft2 = Path(P(p, 'ft2')).name
        span = P(p, 'span_s')
        out.append(figure(nav['file'],
                          f'Pointing history over the analysed span $T_0+{span[0]:g}$ to $T_0+{span[1]:g}$\\,s, drawn '
                          f'for presentation from the run\'s FT2 file {tex_path(ft2)} ({P(p, "n_rows")} rows, cadence '
                          f'{P(p, "cadence_s"):g}\\,s). Blue: angle $\\theta$ between the LAT boresight and the request '
                          f'position; red: zenith angle $\\zeta$ of that position; '
                          + ('' if limb else            # limb mode draws no ROI-cut curve (figures.navigation; stamp, 10 Dec 2026)
                             f'dashed red: $\\zeta+{V(p, "roi_deg"):g}^\\circ$, the quantity the ROI cut compares with '
                             'the zenith limit (not an angle on the sky once it exceeds 180$^\\circ$); ')
                          + f'dotted: the zenith limit of '
                          f'{V(p, "zmax_deg"):g}$^\\circ$. Green bands: the good-time intervals of the run '
                          f'(\\texttt{{gtmktime}}, Table~\\ref{{tab:gtis}}); grey bands: FT2 rows flagged '
                          r'\texttt{IN\_SAA}' + (' (none in this span)' if not P(p, 'saa_intervals_s') else '') + '.',
                          'fig:navigation'))
        out.append(figure(trk['file'],
                          'Geographic track of \\textit{Fermi} over the same span from the FT2 columns '
                          r'\texttt{LON\_GEO} and \texttt{LAT\_GEO}, coloured by time since $T_0$; green: rows inside '
                          r'the good time; red: rows flagged \texttt{IN\_SAA}'
                          + (' (none in this span)' if not P(p, 'saa_intervals_s') else '') + '. Presentation only.',
                          'fig:groundtrack', width=r'0.92\linewidth'))
        out.append(f'Read from the FT2 for presentation, the boresight angle at $T_0$ was {deg(P(p, "theta_at_T0_deg"), 1)} '
                   f'and the zenith angle {deg(P(p, "zenith_at_T0_deg"), 1)}; over the span $\\theta$ ranged from '
                   f'{deg(P(p, "theta_range_deg")[0], 1)} to {deg(P(p, "theta_range_deg")[1], 1)} and $\\zeta$ from '
                   f'{deg(P(p, "zenith_range_deg")[0], 1)} to {deg(P(p, "zenith_range_deg")[1], 1)}. ')
    out.append(f'The run selected good time with \\texttt{{gtmktime}}, filter {tex_path(V(p, "gtmktime_filter"))} '
               f'and \\texttt{{roicut={tex(V(p, "gtmktime_roicut"))}}}, '
               + (f'so the good time keeps the times when the {V(p, "roi_deg"):g}$^\\circ$ ROI reaches beyond the '
                  f'{V(p, "zmax_deg"):g}$^\\circ$ zenith limit (limb mode: the limit is applied to each photon and to the '
                  'livetime cube instead). ' if limb else
                  f'which also removes the times when the {V(p, "roi_deg"):g}$^\\circ$ ROI reaches beyond the '
                  f'{V(p, "zmax_deg"):g}$^\\circ$ zenith limit. ')
               + f'It kept {len(gtis)} interval' + ('s' if len(gtis) != 1 else '') + ' (Table~\\ref{tab:gtis}). ')
    pres = P(p, 'good_intervals_s') or []
    rows = []
    for i in range(max(len(gtis), len(pres))):
        a = gtis[i] if i < len(gtis) else (None, None)
        b = pres[i] if i < len(pres) else (None, None)
        rows.append([str(i + 1), scol(a[0], 2), scol(a[1], 2), scol(b[0], 2), scol(b[1], 2)])
    out.append(longtable(r'@{}c S[table-format=5.2] S[table-format=5.2] S[table-format=5.2] S[table-format=5.2]@{}',
                         ['\\#', '{Start [s]}', '{Stop [s]}', '{Start [s]}', '{Stop [s]}'], rows,
                         'Good-time intervals in seconds from $T_0$. Columns 2--3: the run\'s intervals '
                         '(\\texttt{prepare\\_summary.json}, \\texttt{gtis\\_relative\\_s}). Columns 4--5: the '
                         'intervals that the same filter' + (' (no ROI cut)' if limb else ' and ROI cut') + ' keep in '
                         'the FT2 rows, recomputed for presentation only.', 'tab:gtis'))
    agree = P(p, 'gti_max_edge_difference_s')
    if not p['presentation'].get('unavailable'):
        if agree is None:
            out.append(f'The presentation intervals ({len(pres)}) and the run\'s ({len(gtis)}) differ in number; the '
                       'run\'s intervals are the analysis result.')
        else:
            out.append(f'The presentation intervals reproduce the run\'s to within {agree:.2f}\\,s at every edge, so the '
                       'curves above describe the good time the analysis used.')
        sa = P(p, 'saa_intervals_s')
        out.append('FT2 rows flagged \\texttt{IN\\_SAA} inside the span: ' + (gti_text(sa) + '\\,s.' if sa else 'none.'))
    wg = V(p, 'window_good_time')
    out.append('Good time inside each prepared window: ' + '; '.join(
        f'\\texttt{{{tex(w["name"])}}} ({w["tstart_s"]:.2f}--{w["tstop_s"]:.2f}\\,s): {w["good_time_s"]:.2f}\\,s'
        for w in wg) + '. ')
    out.append(prose(p, 'reading'))
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


def sec_selection(p, rec):
    out = [r'\section{Event selection and the field}\label{sec:selection}', prose(p, 'opening'), '']
    g = T(p, 'gtselect')['rows']
    half = math.ceil(len(g) / 2)
    rows = []
    for i in range(half):
        a = g[i]
        b = g[i + half] if i + half < len(g) else None
        rows.append([r'\texttt{' + tex(a['k']) + '}', tex(a['v']),
                     r'\texttt{' + tex(b['k']) + '}' if b else '', tex(b['v']) if b else ''])
    out.append(longtable('@{}l l l l@{}', ['Parameter', 'Value', 'Parameter', 'Value'], rows,
                         '\\texttt{gtselect} parameters of the run (input and output file names left out).',
                         'tab:gtselect'))
    ext = V(p, 'catalog_extended_in_field')
    out.append(f'The FT1 file held {tex(V(p, "ft1_finding"))} (data check). After \\texttt{{gtselect}} and '
               f'\\texttt{{gtmktime}} the selected file holds {V(p, "n_events_selected")} events '
               + (f'(SHA-256 \\texttt{{{V(p, "selected_sha256")[:16]}}}\\ldots). '
                  if (Path(rec['run_folder']) / 'prepare' / 'selected_gti.fits').is_file() else
                  '(the run recorded its SHA-256, but the file is not in this copy of the run folder, so the report '
                  'neither prints nor checks that hash). ')
               + f'The sky model takes '
               f'{V(p, "catalog_n_sources")} sources from the catalogue, held fixed{_spatial_words(V(p, "catalog_spatial_types"))}; '
               f'{V(p, "catalog_n_extended_skipped")} extended sources with spatial templates are not modelled, and '
               + ('none of them lies in the field' if not ext else 'these lie in the field: ' + tex(lst(ext)))
               + f'. The {V(p, "n_field_sources")} catalogue sources of the model are listed by separation in '
               'Appendix~\\ref{app:field}; the ten nearest are in Table~\\ref{tab:field10}. ')
    fr = T(p, 'field')['rows'][:10]
    rows = [[tex(r_['name']), scol(r_['ra_deg'], 4), scol(r_['dec_deg'], 4), scol(r_['separation_deg'], 3),
             tex(r_['spectrum'])] for r_ in fr]
    out.append(longtable(r'@{}l S[table-format=3.4] S[table-format=-2.4] S[table-format=2.3] l@{}',
                         ['Source', '{RA [deg]}', '{Dec [deg]}', '{Separation [deg]}', 'Spectrum'], rows,
                         'The ten catalogue sources nearest to the burst in the sky model '
                         '(\\texttt{prepare/catalog\\_sources.ecsv}).', 'tab:field10'))
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


def sec_windows(p, rec):
    if V(p, 'params') is None and V(p, 'mode'):          # requested windows, no binning (campaign lesson S9-4)
        out = [r'\section{Windows}\label{sec:windows}', prose(p, 'opening'), '']
        win = T(p, 'windows')['rows']
        rows = [[tex(w['name']), scol(w['tstart_s'], 2), scol(w['tstop_s'], 2), str(w['n_events']),
                 scol(w['good_time_s'], 2), tex(w['status'])] for w in win]
        out.append(longtable(r'@{}l S[table-format=5.2] S[table-format=5.2] r S[table-format=5.2] l@{}',
                             ['Window', '{Start [s]}', '{Stop [s]}', 'Events', '{Good time [s]}', 'Status'], rows,
                             f'The {V(p, "n_windows")} requested windows (\\texttt{{prepare/windows.ecsv}}).',
                             'tab:windows'))
        out.append(sources_line(p))
        return '\n\n'.join(x for x in out if x)
    out = [r'\section{Windows and binning}\label{sec:windows}', prose(p, 'opening'), '']
    pr = V(p, 'params')
    rows = [[BIN_LABELS.get(k, r'\texttt{' + tex(k) + '}'), tex(v if not isinstance(v, list) else ', '.join(map(str, v)))]
            for k, v in pr.items()]
    rows += [['Minimum photons used per window', str(V(p, 'n_min_used'))],
             [r'Photons with $P>p_\mathrm{min}$', str(V(p, 'n_photons_P_gt_pmin'))],
             ['Parent windows per decade', cell(V(p, 'parents_per_decade'), 1)],
             ['Failed parent windows', tex(lst(V(p, 'failed_parents')))],
             ['Bayesian blocks', tex(V(p, 'bayesian_blocks')) if V(p, 'bayesian_blocks') else 'none'],
             ['Status', tex(V(p, 'status'))]]
    out.append(longtable('@{}l l@{}', ['Parameter', 'Value'], rows,
                         'Binning parameters and outcome (\\texttt{prepare/binning.json}).', 'tab:binning'))
    par = T(p, 'parents')['rows']
    rows = [[tex(w['name']), scol(w['tstart_s'], 2), scol(w['tstop_s'], 2), str(w['n_events']),
             scol(w['good_time_s'], 2), tex(w['status']), scol(w.get('TS'), 1)] for w in par]
    out.append(longtable(r'@{}l S[table-format=5.2] S[table-format=5.2] r S[table-format=5.2] l S[table-format=4.1]@{}',
                         ['Parent', '{Start [s]}', '{Stop [s]}', 'Events', '{Good time [s]}', 'Status', '{TS}'], rows,
                         'Parent windows, logarithmic in time; the photon probabilities that set the light-curve '
                         'windows come from their fits. TS from \\texttt{probabilities\\_from\\_parents} in '
                         '\\texttt{binning.json}; parents without a fit show --.', 'tab:parents'))
    win = T(p, 'windows')['rows']
    rows = [[tex(w['name']), scol(w['tstart_s'], 2), scol(w['tstop_s'], 2), str(w['n_events']),
             str(w.get('n_P_gt_pmin_INT', '--')), scol(w['good_time_s'], 2)] for w in win]
    out.append(f'The merging rule produced {V(p, "n_windows")} light-curve windows (Table~\\ref{{tab:windows}}). ')
    out.append(longtable(r'@{}l S[table-format=5.2] S[table-format=5.2] r r S[table-format=5.2]@{}',
                         ['Window', '{Start [s]}', '{Stop [s]}', 'Events', r'$P>p_\mathrm{min}$', '{Good time [s]}'],
                         rows, f'Light-curve windows (\\texttt{{prepare/binning.json}}); $p_\\mathrm{{min}}={pr.get("p_min")}$.',
                         'tab:windows'))
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


def sec_lightcurve(p, rec):
    out = [r'\section{Light curve}\label{sec:lightcurve}', prose(p, 'opening'), '']
    meta = V(p, 'meta')
    band = meta.get('energy_band_MeV', [None, None])
    fa = F(p, 'figA')
    has_ref = (Path(rec['run_folder']) / 'report' / 'comparison.ecsv').is_file()     # a request with a reference table
    out.append(figure(RUN_PREFIX + fa['file'],
                      f'Light curve made by the run (\\texttt{{report/figA\\_lightcurve.pdf}}, shown as the run drew '
                      f'it). Top: photon flux in {band[0]:g}--{band[1]:g}\\,MeV of each window from the likelihood fit; '
                      f'bottom: the fitted photon index. Horizontal bars span the windows on a logarithmic time axis; a window that '
                      f'starts at $T_0$ cannot start on that axis, so the run draws its point at half its end time and its bar '
                      f'from a quarter of its end time to its end. '
                      + ('Open squares are the values of the reference table the request names (the catalog row for a '
                         'catalog-window run), shifted by a factor 1.04 in time for legibility. ' if has_ref else '')
                      + f'Vertical bars are 1$\\sigma$ '
                      f'errors. Times from $T_0$ = MET {meta.get("T0_MET"):.3f}. Every point of this run is listed in '
                      r'Tables~\ref{tab:lc1} and~\ref{tab:lc2}'
                      + ("; the reference values are those of the request's reference table." if has_ref else '.'), 'fig:figA'))
    ld = V(p, 'lat_detection')
    ti = V(p, 'time_integrated')
    if not ti or 'window' not in (ld or {}):              # requested windows without INT (campaign lesson S9-4)
        out.append(f'The run has no time-integrated window, so the run-wide detection rule was not evaluated '
                   f'(\\texttt{{{tex((ld or {}).get("status", "not evaluated"))}}}: {tex((ld or {}).get("reason", ""))}). ')
    else:
        out.append(f'The time-integrated window \\texttt{{{tex(ld["window"])}}} ({ld["span_s"][0]:.2f}--{ld["span_s"][1]:.2f}\\,s) '
                   f'gives TS\\,=\\,{ld["TS"]:.1f} (TS\\,=\\,{ld["TS_bkg_constrained"]:.1f} with the isotropic prior) and '
                   f'{ld["n_P_gt_0p9"]} photons with $P>0.9$; the run marks the LAT detection \\texttt{{{tex(ld["status"])}}} '
                   f'under its rule, {rule_words(ld, meta)} Over that window the index is {fpm(ti["index"], ti["index_err"])} '
                   f'and the photon flux {fsci(ti["photon_flux"], ti["photon_flux_err"])}\\,cm$^{{-2}}$\\,s$^{{-1}}$. ')
    if not V(p, 'n_windows') and V(p, 'TS_max') is None:
        # a faint burst: the binning made no light-curve window (campaign lesson S9-7)
        out.append('The binning made no light-curve window (Section~\\ref{sec:windows} gives the binning record), so '
                   'the light curve has no points and the table lists only the time-integrated window. '
                   f'Background treatment: {words(V(p, "TS_background"))}; exposure: {words(V(p, "exposure_method"))}. '
                   f'{words(V(p, "ts_note")) if V(p, "ts_note") else ""} ')
    else:
        out.append(f'Of the {V(p, "n_expected")} expected windows, {V(p, "n_windows")} were fitted and '
               f'{V(p, "n_detected")} pass TS\\,$\\ge$\\,{meta.get("ts_detect"):g}'
               + (f' ({V(p, "n_detected_bkg_constrained")} with the isotropic prior)' if V(p, 'n_detected_bkg_constrained') is not None else '')
               + f'; failed windows: {tex(lst(V(p, "failed")))}; windows without exposure: {tex(lst(V(p, "no_exposure")))}; '
               f'indices fixed among the detections: {tex(lst(V(p, "index_fixed")))} (upper limits are computed with the index fixed at $-2$); indices at a fit limit: {tex(lst(V(p, "index_at_bound")))}; '
               f'detections that depend on the background treatment: {tex(lst(V(p, "detection_depends_on_background")))}. '
               f'The largest TS is {V(p, "TS_max"):.1f}. Background treatment: {words(V(p, "TS_background"))}; '
               f'exposure: {words(V(p, "exposure_method"))}. {words(V(p, "ts_note")) if V(p, "ts_note") else ""} ')
    rows_ = T(p, 'lc')['rows']
    r1 = []
    for r in rows_:
        r1.append([tex(r['name']), scol(r['t0'], 2), scol(r['t1'], 2), str(r['n_events']), scol(r['good_time_s'], 2),
                   scol(r['TS'], 1), scol(r.get('TS_bkg_constrained'), 1), scol(r['Npred'], 1),
                   str(r['n_P_gt_0p9']), scol(r['max_photon_MeV'], 1)])
    if ti and 'window' in (ld or {}):                     # no INT row for requested windows (S9-4)
        r1.append(r'\midrule')
        r1.append([r'\textit{' + tex(ld['window']) + '}', scol(ti['span_s'][0], 2), scol(ti['span_s'][1], 2),
                   str(ti['n_events']), '{--}', scol(ti['TS'], 1), scol(ld['TS_bkg_constrained'], 1),
                   scol(ti['Npred'], 1), str(ld['n_P_gt_0p9']), '{--}'])
    out.append(longtable(r'@{}l S[table-format=5.2] S[table-format=5.2] r S[table-format=5.2] S[table-format=4.1] '
                         r'S[table-format=4.1] S[table-format=3.1] r S[table-format=4.1]@{}',
                         ['Window', '{$t_0$ [s]}', '{$t_1$ [s]}', 'Events', '{Good [s]}', '{TS}', r'{TS$_\mathrm{bkg}$}',
                          r'{$N_\mathrm{pred}$}', r'$n_{P>0.9}$', r'{$E_\mathrm{max}$ [MeV]}'], r1,
                         'Likelihood results of every window (\\texttt{report/lightcurve.ecsv})'
                         + ('; the last row is the time-integrated window (\\texttt{summary.json}, \\texttt{headline})'
                            if ti and 'window' in (ld or {}) else '') + '. TS$_\\mathrm{bkg}$: TS '   # stamp C074
                         'with a Gaussian prior N(1, 0.15) on the isotropic normalisation; $E_\\mathrm{max}$: highest '
                         'photon energy among the window\'s events (any $P_\\mathrm{GRB}$).', 'tab:lc1', size=r'\footnotesize'))
    r2 = []
    for r in rows_:
        if r.get('upper_limit'):
            pf = '$<$' + fsci(r['photon_flux_ul'], None, math_mode=True)
            ef = '$<$' + fsci(r['energy_flux_ul'], None, math_mode=True)
        else:
            pf = fsci(r['photon_flux'], r['photon_flux_err'])
            ef = fsci(r['energy_flux'], r['energy_flux_err'])
        flags = []
        for k, lab in (('index_free', None), ('index_at_bound', 'index at limit'), ('short_window', 'short'),
                       ('detection_depends_on_background', 'bkg-dependent'), ('upper_limit', 'UL')):
            if k == 'index_free':
                if r.get(k) is False:
                    flags.append('index fixed')
            elif r.get(k):
                flags.append(lab)
        r2.append([tex(r['name']), fpm(r['index'], r['index_err']), pf, ef, tex(r.get('optimizer', '')),
                   tex(', '.join(flags) or '--')])
    if ti and 'window' in (ld or {}):                     # no INT row for requested windows (S9-4)
        r2.append(r'\midrule')
        r2.append([r'\textit{' + tex(ld['window']) + '}', fpm(ti['index'], ti['index_err']),
                   fsci(ti['photon_flux'], ti['photon_flux_err']), fsci(ti['energy_flux'], ti['energy_flux_err']),
                   '--', '--'])
    out.append(longtable('@{}l c c c l l@{}', ['Window', 'Index', r'Photon flux [cm$^{-2}$\,s$^{-1}$]',
                                               r'Energy flux [erg\,cm$^{-2}$\,s$^{-1}$]', 'Optimizer', 'Flags'], r2,
                         f'Spectral index and fluxes ({band[0]:g}--{band[1]:g}\\,MeV) of every window, PowerLaw2 '
                         f'model, 1$\\sigma$ errors; index convention: {tex(meta.get("index_convention", ""))}. Upper '
                         'limits, where a window has one, are marked $<$.', 'tab:lc2', size=r'\footnotesize'))
    w = T(p, 'warnings')['rows']
    rows = [[tex(x['example']), tex(lst(x['windows']))] for x in w]
    out.append(longtable(r'@{}L{0.55\linewidth}L{0.4\linewidth}@{}', ['Warning (first instance)', 'Windows'], rows,
                         'Warnings of the run (\\texttt{summary.json}, \\texttt{warnings}), grouped where only the '
                         'numbers differ; the first instance is printed.', 'tab:warnings', size=r'\footnotesize'))
    out.append(prose(p, 'reading'))
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


def _dur(d, k):
    v = d.get(k)
    e = d.get(k + '_err')
    if not finite(v):
        return '--'
    if isinstance(e, list) and len(e) == 2:
        return fpm(v, None, 2, minus=e[0], plus=e[1])
    return fnum(v, 2)


def sec_photons(p, rec):
    out = [r'\section{Photons, onset and duration}\label{sec:photons}', prose(p, 'opening'), '']
    fb = F(p, 'figB')
    me, f100, f1g = V(p, 'max_energy'), V(p, 'first_above_100MeV'), V(p, 'first_above_1GeV')
    out.append(figure(RUN_PREFIX + fb['file'],
                      f'Photons of the analysis made by the run (\\texttt{{report/figB\\_photons.pdf}}): energy '
                      f'against time from $T_0$, coloured by the probability $P_\\mathrm{{GRB}}$ that each photon '
                      f'belongs to the burst (\\texttt{{gtsrcprob}} with the best-fit model of its window). The star '
                      + (f'marks the highest-energy photon with $P>{V(p, "p_min")}$: {me["energy_MeV"]:.1f}\\,MeV at '
                         f'{me["t"]:.2f}\\,s. ' if me else f'would mark the highest-energy photon with $P>{V(p, "p_min")}$; the run has none. ')
                      + 'The full list is in Appendix~\\ref{app:photons}.', 'fig:figB'))   # no photon above p_min (S9-19)
    rows = [['Photons in the analysis', str(V(p, 'n_photons'))],
            [f'Photons with $P>{V(p, "p_min")}$', str(V(p, 'n_P_gt'))],
            ['Sum of $P_\\mathrm{GRB}$', fnum(V(p, 'sum_P'), 2)],
            [f'Highest energy with $P>{V(p, "p_min")}$', (f'{me["energy_MeV"]:.1f}\\,MeV at {me["t"]:.2f}\\,s, $P$={me["P_GRB"]:.4f}, '
                                f'window {tex(me.get("window", "--"))}') if me else 'none'],
            [f'First photon above 100\\,MeV with $P>{V(p, "p_min")}$', (f'{f100["energy_MeV"]:.1f}\\,MeV at {f100["t"]:.2f}\\,s, '
                                             f'$P$={f100["P_GRB"]:.4f}, window {tex(f100.get("window", "--"))}') if f100 else 'none'],
            [f'First photon above 1\\,GeV with $P>{V(p, "p_min")}$', (f'{f1g["energy_MeV"]:.1f}\\,MeV at {f1g["t"]:.2f}\\,s, $P$={f1g["P_GRB"]:.4f}, '
                                          f'window {tex(f1g.get("window", "--"))}') if f1g else 'none']]
    out.append(longtable(r'@{}L{0.35\linewidth}L{0.6\linewidth}@{}', ['Quantity', 'Value'], rows,
                         'Photon summary (\\texttt{report/photons\\_summary.json}); times from $T_0$ = MET '
                         f'{V(p, "photons_meta").get("T0_MET"):.3f}.', 'tab:photsum'))
    top = T(p, 'top10')['rows']
    rows = [[str(i + 1), scol(r['t'], 2), scol(r['energy_MeV'], 1), scol(r['P_GRB'], 4)] for i, r in enumerate(top)]
    out.append(longtable(r'@{}r S[table-format=4.2] S[table-format=4.1] S[table-format=1.4]@{}',
                         ['\\#', '{$t$ [s]}', '{Energy [MeV]}', r'{$P_\mathrm{GRB}$}'], rows,
                         f'The photons with $P>{V(p, "p_min")}$ in decreasing energy, up to ten (\\texttt{{photons\\_summary.json}}, \\texttt{{top10}}).',
                         'tab:top10'))
    on = V(p, 'timing_onset') or {}
    c, a = V(p, 'timing_counts') or {}, V(p, 'timing_aeff_corrected') or {}
    if on.get('first_photon_s') is None:                  # no photon with P > p_onset: no onset (S9-19)
        out.append(f'Timing is measured from the timing origin MET {V(p, "timing_T0_MET"):.3f} '
                   f'({tex(V(p, "timing_T0_source"))}). The run records no onset: '
                   f'{tex(on.get("status") or "no photon above the probability threshold")}. '
                   f'The durations are {words(V(p, "timing_estimator"))}.')
    else:
      out.append(f'Timing is measured from the timing origin MET {V(p, "timing_T0_MET"):.3f} '
               f'({tex(V(p, "timing_T0_source"))}), which can differ from the window $T_0$. The first photon with '
               f'$P>{V(p, "timing_p_onset")}$ arrived at {on.get("first_photon_s", float("nan")):.3f}\\,s '
               + (f'$\\pm$\\,{on["first_photon_err_s"]:.3f}\\,s ' if on.get('first_photon_err_s') is not None else '')   # none without light-curve windows (S9-13)
               + f'({on.get("first_photon_energy_MeV", float("nan")):.1f}\\,MeV, '
               f'$P$={on.get("first_photon_P", float("nan")):.4f}, window {tex(on.get("first_photon_window", "--"))}); the '
               + (f'first photon above 1\\,GeV at {on["first_above_1GeV_s"]:.2f}\\,s. ' if on.get('first_above_1GeV_s') is not None
                  else 'run has no photon above 1\\,GeV with that probability. ')   # campaign lesson S9-13
               + f'{words(on.get("binning_note", ""))}. The durations are {words(V(p, "timing_estimator"))}.')
    rows = [' & '.join(['Photon counts', _dur(c, 'T05'), _dur(c, 'T95'), _dur(c, 'T90'),
                        yesno(c.get('T95_is_lower_limit'))]) + r' \\[5pt]',      # room for the errors (Gemini stamp, 11 Dec 2026)
            ['Effective-area corrected', _dur(a, 'T05'), _dur(a, 'T95'), _dur(a, 'T90'),
             yesno(a.get('T95_is_lower_limit'))]]
    out.append(longtable('@{}l c c c c@{}', ['Weighting', '$T_{05}$ [s]', '$T_{95}$ [s]', '$T_{90}$ [s]',
                                             '$T_{95}$ lower limit'], rows,
                         'Duration estimates (\\texttt{report/timing.json}), from the timing origin; the run quotes '
                         f'the \\texttt{{{tex(V(p, "duration_estimate") or "--")}}} values in \\texttt{{summary.json}}. '
                         + words(c.get('note', '')) + '.', 'tab:durations'))
    out.append(prose(p, 'reading'))
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


SPATIAL = {'SkyDirFunction': 'point', 'RadialDisk': 'RadialDisk', 'RadialGaussian': 'RadialGaussian'}


def _spatial_words(types):
    """' (142 point sources, 1 RadialDisk and 1 RadialGaussian)' from the spatial models of prepare/catalog_roi.xml: the engine
    counts every modelled catalogue source as n_point_sources, the analytic extended ones included (stamp, 10 Dec 2026)."""
    if not types:
        return ''
    w = [f'{n} point source' + ('' if n == 1 else 's') if k == 'SkyDirFunction' else f'{n} {SPATIAL.get(k, k)}'
         for k, n in sorted(types.items(), key=lambda x: (x[0] != 'SkyDirFunction', x[0]))]
    return ' (' + (', '.join(w[:-1]) + ' and ' + w[-1] if len(w) > 1 else w[0]) + ')'


def _plan_note(plan):
    """The reason quotes the estimate for the full map grid; when the full grid is over budget the plan records the
    smaller grid and its estimate (agenticlat.localize.plan_map). Say so when the two numbers differ (stamp C108)."""
    m = re.search(r'estimated (\d+) s', str(plan.get('reason', '')))
    est, npix = plan.get('estimated_s'), plan.get('npix')
    if not m or est is None or npix is None or abs(float(m.group(1)) - est) < 1:
        return ''
    from agenticlat.localize import MAP_NPIX               # the engine's full grid (localize.plan_map)
    return (f'; the reason quotes the estimate for the full {MAP_NPIX}$\\times${MAP_NPIX} grid, while the recorded estimate, '
            f'{est:.0f}\\,s, is for the {npix}$\\times${npix} grid the engine would use if a map were needed: the same time '
            f'per pixel, {m.group(1)} $\\times$ ({npix}/{MAP_NPIX})$^2$ = {float(m.group(1)) * (npix / MAP_NPIX) ** 2:.0f}\\,s')


def sec_localization(p, rec):
    out = [r'\section{Position}\label{sec:localization}', prose(p, 'opening'), '']
    r = V(p, 'stat_radii_deg')
    sk = F(p, 'sky')
    maps = V(p, 'gttsmap_maps') or []
    if sk:
        tsm = [m for m in maps if m.get('valid') and m.get('file')]
        out.append(figure(sk['file'],
                          f'Position of the burst from \\texttt{{gtfindsrc}} in window \\texttt{{{tex(V(p, "window"))}}} '
                          f'above {V(p, "emin_MeV"):g}\\,MeV: best position (red cross) at RA {deg(V(p, "best_ra_deg"))}, '
                          f'Dec {deg(V(p, "best_dec_deg"))}, with its statistical 68, 90 and 95\\% radii '
                          f'({r["0.68"]:.4f}, {r["0.9"]:.4f} and {r["0.95"]:.4f}$^\\circ$; solid, dashed and dotted '
                          f'red circles), and the request position (black cross), {V(p, "offset_from_request_deg"):.4f}'
                          f'$^\\circ$ away. Offsets in arcminutes from the best position, east to the left.'
                          + (f' Background and blue contours: the \\texttt{{gttsmap}} TS map the run made as a '
                             f'cross-check ({tsm[0]["npix"]}$\\times${tsm[0]["npix"]} pixels of {tsm[0]["binsz_deg"]:g}$^\\circ$), '
                             r'contours at $\Delta$TS = 2.30, 4.61 and 5.99 below its maximum (68, 90 and 95\% for two '
                             r'parameters), drawn for presentation.' if tsm else
                             (' No TS map is drawn here; the \\texttt{gttsmap} maps of the run are listed in Table~\\ref{tab:tsmaps}, and any other map '
                              'is recorded in \\texttt{report/localization.json}.' if maps else
                              ' The run made no TS map for this burst (Table~\\ref{tab:loc}).')), 'fig:sky', width=r'0.7\linewidth'))
    pc = V(p, 'parabolic_check') or {}
    plan = V(p, 'gttsmap_plan') or {}
    rows = [['Window, energy cut', f'\\texttt{{{tex(V(p, "window"))}}} ({V(p, "window_s")[0]:.2f}--{V(p, "window_s")[1]:.2f}\\,s), '
                                   f'$E>{V(p, "emin_MeV"):g}$\\,MeV, {V(p, "n_events")} events'],
            ['Best position (J2000)', f'RA {deg(V(p, "best_ra_deg"))}, Dec {deg(V(p, "best_dec_deg"))}'],
            ['Statistical radii', f'68\\%: {deg(r["0.68"])}; 90\\%: {deg(r["0.9"])}; 95\\%: {deg(r["0.95"])}'],
            ['Radius definition', words(V(p, 'radii_definition'))],
            ['Radius source', tex(V(p, 'radius_source')) + f'; reliable: {yesno(V(p, "radius_reliable"))} '
                                                           f'({tex(V(p, "radius_reason"))})'],
            ['Systematic', words(V(p, 'systematic'))],
            ['Request position', f'RA {deg(V(p, "request_position_deg")[0])}, Dec {deg(V(p, "request_position_deg")[1])}'],
            ['Offset from request', f'{deg(V(p, "offset_from_request_deg"))} ({V(p, "offset_over_r90"):.3f} $r_{{90}}$)'],
            ['TS at best / request position', f'{V(p, "peak_TS"):.2f} / {V(p, "TS_at_request_position"):.2f} '
                                              f'($\\Delta$TS = {V(p, "delta_TS_request"):.3f})'],
            ['Parabolic check', ('passed' if pc.get('passed') else 'failed') + f'; {words(pc.get("rule", ""))}; '
                                f'$\\Delta$TS if parabolic {pc.get("delta_TS_if_parabolic", float("nan")):.3f}'],
            ['\\texttt{gtfindsrc}', f'{V(p, "gtfindsrc_n_trials")} trials, $-\\ln L$ = {V(p, "gtfindsrc_neglogL"):.4f}, '
                                    f'tool $r_{{68}}$ {deg(V(p, "gtfindsrc_r68_tool_deg"))}, wall time '
                                    f'{V(p, "gtfindsrc_wall_s"):.1f}\\,s, exposure: {words(V(p, "gtfindsrc_exposure"))}'],
            ['TS map plan', ('run' if plan.get('run') else 'not run') + ': '
             + words(re.sub(r'^not run: ', '', str(plan.get('reason', '')))) + _plan_note(plan)],
            ['Method', words(V(p, 'method'))],
            ['Warnings', tex(lst(V(p, 'warnings')))]]
    out.append(longtable(r'@{}L{0.27\linewidth}L{0.68\linewidth}@{}', ['Quantity', 'Value'], rows,
                         'Localization of the run (\\texttt{report/localization.json}).', 'tab:loc'))
    if maps:
        rows = []
        for m in maps:
            rr, ea = m.get('radii_deg') or {}, m.get('radii_equal_area_deg') or {}
            rows.append([tex(m.get('tool')), f'{m.get("npix")}$\\times${m.get("npix")}, {m.get("binsz_deg"):g}$^\\circ$',
                         fnum(m.get('TS_max'), 2), f'{m.get("peak_ra_deg"):.4f}, {m.get("peak_dec_deg"):.4f}',
                         ', '.join(fnum(rr.get(k), 4) for k in ('0.68', '0.9', '0.95')),
                         ', '.join(fnum(ea.get(k), 4) for k in ('0.68', '0.9', '0.95')),
                         yesno(m.get('valid')) + ('; capped' if m.get('capped') else '')])
        out.append(longtable('@{}l l r l l l l@{}', ['Tool', 'Grid', 'TS$_\\mathrm{max}$', 'Peak RA, Dec [deg]',
                                                     'Radii 68/90/95 [deg]', 'Equal-area radii [deg]', 'Valid'], rows,
                             'TS maps of the run (\\texttt{localization.json}, \\texttt{gttsmap}); used for the radius: '
                             + yesno(V(p, 'gttsmap_used_for_radius')) + '.', 'tab:tsmaps', size=r'\footnotesize'))
    out.append(prose(p, 'reading'))
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


def sec_decay(p, rec):
    out = [r'\section{Flux decay}\label{sec:decay}', prose(p, 'opening'), '']
    fc = F(p, 'figC')
    if fc is None:                                        # no decay fit (overlapping requested windows; S9-4)
        out.append(prose(p, 'reading'))
        out.append(f'The run records the decay as \\texttt{{{tex(V(p, "decay_status") or "not fitted")}}}: '
                   f'{tex(V(p, "decay_reason") or "")}.')
        out.append(sources_line(p))
        return '\n\n'.join(x for x in out if x)
    pPL, pBPL = V(p, 'profile_PL') or {}, V(p, 'profile_BPL') or {}
    cPL, cBPL = V(p, 'chi2_PL') or {}, V(p, 'chi2_BPL') or {}
    pref_p, pref_c = V(p, 'profile_preferred') or 'PL', V(p, 'chi2_preferred') or 'PL'
    fph = V(p, 'chi2_first_LAT_photon_P_gt_0p9_s')
    shifts = [r['t0_shift_s'] for r in T(p, 't0scan_chi2')['rows'] if r.get('t0_shift_s') is not None]
    in_scan = fph is not None and shifts and min(shifts) < fph < max(shifts)   # the run draws the line only then
    out.append(figure(RUN_PREFIX + fc['file'],
                      'Flux decay made by the run (\\texttt{report/figC\\_decay.pdf}). Left: photon flux of the fitted '
                      f'windows against time from the decay origin MET {V(p, "chi2_T0_decay_MET"):.3f} '
                      f'({tex(V(p, "chi2_T0_decay_source"))}), with the power law (PL)'
                      + (' and broken power law (BPL)' if cBPL else '') + ' fitted by $\\chi^2$ on $\\log_{10}$ flux '
                      f'and the profile-likelihood {tex(pref_p)} (the main result); windows before the peak are not fitted. '
                      f'Lower left: residuals of the $\\chi^2$ {tex(pref_c)}. Right: decay '
                      'indices against a shift of the decay origin (T0 scan), both fits'
                      + ('' if (cBPL or pBPL) else ', power law only') + '; the dotted line marks zero shift'
                      + ('; the dash-dotted line marks the first LAT photon' if in_scan else '')
                      + '. Every model is listed in Table~\\ref{tab:decay}.', 'fig:figC'))

    def row(name, m, stat, kind):
        a1 = fpm(m.get('alpha1'), None, 2, m.get('alpha1_err_minus'), m.get('alpha1_err_plus')) if 'alpha1_err_minus' in m \
            else fpm(m.get('alpha1'), m.get('alpha1_err'))
        a2 = fpm(m.get('alpha2'), None, 2, m.get('alpha2_err_minus'), m.get('alpha2_err_plus')) if 'alpha2_err_minus' in m \
            else fpm(m.get('alpha2'), m.get('alpha2_err'))
        tb = fpm(m.get('t_break'), None, 2, m.get('t_break_err_minus'), m.get('t_break_err_plus')) if 't_break_err_minus' in m \
            else fpm(m.get('t_break'), m.get('t_break_err'))
        al = fpm(m.get('alpha'), None, 2, m.get('alpha_err_minus'), m.get('alpha_err_plus')) if 'alpha_err_minus' in m \
            else fpm(m.get('alpha'), m.get('alpha_err'))
        if kind == 'PL':
            a1 = a2 = tb = '--'
        else:
            al = '--'
        return [name, al, a1, a2, tb, stat, fnum(m.get('AIC'), 2), yesno(m.get('converged'))]
    rows = [row('Profile PL', pPL, f'$S$ = {fnum(pPL.get("S"), 2)}', 'PL'),
            row('Profile BPL', pBPL, f'$S$ = {fnum(pBPL.get("S"), 2)}', 'BPL'),
            row('$\\chi^2$ PL', cPL, f'{fnum(cPL.get("chi2"), 2)}/{cPL.get("dof")}' if cPL else '--', 'PL'),
            row('$\\chi^2$ BPL', cBPL, f'{fnum(cBPL.get("chi2"), 2)}/{cBPL.get("dof")}' if cBPL else '--', 'BPL')]
    out.append(longtable('@{}l c c c c l r c@{}', ['Fit', r'$\alpha$', r'$\alpha_1$', r'$\alpha_2$', r'$T_b$ [s]',
                                                   'Statistic', 'AIC', 'Conv.'], rows,
                         'Every decay model of the run (\\texttt{report/evolution.json}): profile likelihood '
                         '(\\texttt{profile\\_fit}, the main result; errors from $\\Delta S=1$) and $\\chi^2$ on '
                         '$\\log_{10}$ flux (1$\\sigma$ errors). Flux $\\propto t^{-\\alpha}$; $T_b$ from the decay origin. '
                         f'$\\Delta$AIC(PL$-$BPL) = {fnum(V(p, "profile_delta_AIC_PL_minus_BPL"), 2)} (profile) and '
                         f'{fnum(V(p, "chi2_delta_AIC_PL_minus_BPL"), 2)} ($\\chi^2$); preferred: '
                         f'{tex(V(p, "profile_preferred"))} and {tex(V(p, "chi2_preferred"))}.', 'tab:decay',
                         size=r'\footnotesize'))
    notes = [(V(p, 'profile_note'), 'profile likelihood'), (V(p, 'chi2_note'), '$\\chi^2$')]
    if any(n for n, _ in notes):                          # why a model was not fitted (campaign lesson S9-10)
        out.append('The run records why not every model was fitted: '
                   + '; '.join(f'{words(n)} ({k})' for n, k in notes if n) + '.')
    ad = V(p, 'chi2_adequacy') or {}
    w = V(p, 'profile_weighting') or {}
    dh = V(p, 'decay_headline') or {}
    t0s = dh.get('T0_scan_range') or {}
    out.append(f'The profile fit used {V(p, "profile_n_windows")} windows ({V(p, "profile_n_detected")} detections, '
               f'{V(p, "profile_n_upper_limits")} upper limits) with reference time {V(p, "profile_t_ref"):.2f}\\,s; '
               f'method: {words(V(p, "profile_method"))}; weighting: {words(w.get("kind", "--"))} ({words(w.get("tool", ""))}). '
               f'{words(V(p, "profile_deviance_note")) if V(p, "profile_deviance_note") else ""}. The $\\chi^2$ {tex(pref_c)} has $\\chi^2/\\nu$ = '
               f'{fnum(ad.get("chi2_per_dof"), 3)}, nominal $p$ = {fnum(ad.get("p_nominal"), 4)}, AICc = '
               f'{fnum(ad.get("AICc"), 2)}, poor fit: {yesno(ad.get("poor_fit"))}, break at the edge: '
               + (yesno(ad.get("break_at_edge")) if pref_c == 'BPL' else 'not applicable (no broken power law preferred)')
               + f' ({words(ad.get("note", ""))}). Over the T0 scan '
               f'({t0s.get("n_shifts", "--")} shifts from {fnum((t0s.get("shift_range_s") or [None, None])[0], 2)} to '
               f'{fnum((t0s.get("shift_range_s") or [None, None])[1], 2)}\\,s) the profile-fit {INDEX_NAMES.get(t0s.get("index"), tex(t0s.get("index", "--")))} '
               f'ranges from {fnum(t0s.get("min"), 3)} to {fnum(t0s.get("max"), 3)}; its statistical error is '
               f'{fnum(t0s.get("statistical_err"), 3)}. {words(dh.get("errors_note", ""))}.')
    sc = T(p, 't0scan_profile')['rows']
    rows = [[scol(r['t0_shift_s'], 2), scol(r['alpha_PL'], 3), scol(r['alpha1'], 3), scol(r['alpha2'], 3),
             scol(r['t_break'], 2), tex(r.get('preferred')), yesno(r.get('converged_PL')) + '/' +
             yesno(r.get('converged_BPL')), str(r.get('n_outside_grid', '--'))] for r in sc]
    out.append(longtable(r'@{}S[table-format=-2.2] S[table-format=1.3] S[table-format=2.3] S[table-format=1.3] '
                         r'S[table-format=3.2] l l r@{}',
                         ['{Shift [s]}', r'{$\alpha$ (PL)}', r'{$\alpha_1$}', r'{$\alpha_2$}', r'{$T_b$ [s]}',
                          'Preferred', 'Conv. PL/BPL', 'Outside grid'], rows,
                         'T0 scan of the profile-likelihood fit (\\texttt{evolution.json}, '
                         '\\texttt{profile\\_fit.t0\\_scan}).', 'tab:t0p', size=r'\footnotesize'))
    sc = T(p, 't0scan_chi2')['rows']
    rows = [[scol(r['t0_shift_s'], 2), scol(r['alpha_PL'], 3), scol(r['chi2_PL'], 2), scol(r['alpha1'], 3),
             scol(r['alpha2'], 3), scol(r['t_break'], 2), scol(r['chi2_BPL'], 2)] for r in sc]
    out.append(longtable(r'@{}S[table-format=-2.2] S[table-format=1.3] S[table-format=4.2] S[table-format=2.3] '
                         r'S[table-format=1.3] S[table-format=3.2] S[table-format=3.2]@{}',
                         ['{Shift [s]}', r'{$\alpha$ (PL)}', r'{$\chi^2$ PL}', r'{$\alpha_1$}', r'{$\alpha_2$}',
                          r'{$T_b$ [s]}', r'{$\chi^2$ BPL}'], rows,
                         'T0 scan of the $\\chi^2$ fit (\\texttt{evolution.json}, \\texttt{t0\\_scan}).', 'tab:t0c',
                         size=r'\footnotesize'))
    lt = T(p, 'lower_tails')['rows']
    rows = [[tex(r['window']), scol(r['index'], 3), tex(r['tail'] or '--')] for r in lt]
    out.append(longtable(r'@{}l S[table-format=-1.3] l@{}', ['Window', '{Weighting index}', 'Lower tail of the profile'],
                         rows, 'Per-window inputs of the profile fit: the index that weights the exposure and the '
                         'extension of the flux profile below its grid (\\texttt{evolution.json}).', 'tab:tails',
                         size=r'\footnotesize'))
    out.append(prose(p, 'reading'))
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


def sec_spectra(p, rec):
    out = [r'\section{Spectral models}\label{sec:spectra}', prose(p, 'opening'), '']
    if V(p, 'table_status') == 'not written':
        # no window met the step's selection (campaign lesson S9-7)
        sel = V(p, 'selection') or {}
        rows = [[tex(r['window']), tex(r.get('status') or '--'), fnum(r.get('TS'), 2), fnum(r.get('Npred'), 2)]   # two decimals: a value just under a threshold must not print as reaching it (S9-16)
                for r in T(p, 'spectra_considered')['rows']]
        out.append(f'The spectral-model step ran (exit code {V(p, "stage_exit")}) and wrote no model comparison: it '
                   f'compares models only in windows with TS $\\ge$ {fnum(sel.get("TS_min"), 0)} and '
                   f'$N_\\mathrm{{pred}}$ $\\ge$ {sel.get("Npred_min")}, and no window of this run met both.')
        out.append(longtable('@{}l l r r@{}', ['Window', 'Fit status', 'TS', r'$N_\mathrm{pred}$'], rows,
                             'Windows the spectral-model step considered (\\texttt{fits/<window>.json}; parent '
                             'windows are not refitted).', 'tab:spec', size=r'\footnotesize'))
        out.append(prose(p, 'reading'))
        out.append(sources_line(p))
        return '\n\n'.join(x for x in out if x)
    hd = V(p, 'shown') or V(p, 'headline') or {}           # counts over every row shown (S9-9)
    pc = hd.get('preferred_counts', {})
    ff = V(p, 'windows_from_fit_files') or []
    if ff and V(p, 'table_written') is False:            # stamp of GRB 130325A, C172
        out.append('The run wrote no table \\texttt{report/spectral\\_models.ecsv}: the spectral step fitted no light-curve '
                   'window, and that table leaves out the integrated window when the light curve has more than one window. '
                   f'The comparison in window(s) {tex(lst(ff))} is read from its own file '
                   '(\\texttt{fits/<window>\\_spectra.json}). ')
    elif ff:
        out.append(f'The run\'s table lists the light-curve windows only; the comparison in window(s) {tex(lst(ff))}, '
                   'which the spectral step also fitted, is read from its own file (\\texttt{fits/<window>\\_spectra.json}). ')
    out.append(f'The run compared models in {hd.get("n_windows")} windows; preferred counts: '
               + ', '.join(f'{tex(k)} {v}' for k, v in pc.items())
               + f'. Windows preferring curvature: {tex(lst(hd.get("windows_preferring_curvature")))}; windows without '
               f'a valid baseline: {tex(lst(hd.get("windows_without_valid_baseline")))}. Rule: {words(V(p, "rule"))}. '
               f'{words(V(p, "preference_note")) if V(p, "preference_note") else ""}.'
               + (f' The table file lists window(s) {tex(lst(V(p, "repeated_windows")))} twice with identical values; '
                  'both rows are printed.' if V(p, 'repeated_windows') else '') + ' ')
    sm = T(p, 'spectral_models')['rows']
    rows = [[tex(r['window']), tex(r['preferred']), scol(r['TS_curv_PLEC'], 2), scol(r['TS_curv_PLEC_nominal_sigma'], 2),
             scol(r['TS_curv_BPL'], 2), fpm(r['cutoff_MeV'], r['cutoff_err_MeV'], 0) if finite(r['cutoff_MeV']) else '--',
             yesno(r['cutoff_at_bound'])] for r in sm]
    out.append(longtable(r'@{}l l S[table-format=-2.2] S[table-format=1.2] S[table-format=-2.2] c c@{}',
                         ['Window', 'Preferred', r'{TS$_\mathrm{curv}$ PLEC}', r'{nominal $\sigma$}',
                          r'{TS$_\mathrm{curv}$ BPL}', r'$E_\mathrm{cut}$ [MeV]', 'Cutoff at limit'], rows,
                         'Spectral model comparison (\\texttt{' + tex(T(p, 'spectral_models')['source']) + '}); TS$_\\mathrm{curv}$ is twice '   # audit A05
                         'the log-likelihood gain over PowerLaw2; the nominal $\\sigma$ assumes Wilks and is not '
                         'calibrated.', 'tab:spec', size=r'\footnotesize'))
    mp = T(p, 'model_parameters')['rows']

    def pe(r, k, nd=2):
        return fpm(r.get(k), r.get(k + '.err'), nd) + (r'$^\dagger$' if r.get(k + '.at_bound') else '')
    rows = [[tex(r['window']), pe(r, 'PL.Index'), fnum(r.get('PL.logL'), 2), pe(r, 'PLEC.Index1'),
             pe(r, 'PLEC.Cutoff', 0), fnum(r.get('PLEC.logL'), 2), fnum(r.get('PLEC.delta_AIC_vs_PL'), 2),
             yesno(r.get('PLEC.valid')), tex(r.get('preferred') or '--')] for r in mp]
    out.append(longtable('@{}l c r c c r r c l@{}', ['Window', 'PL index', r'$\ln L$', 'PLEC index',
                                                     r'$E_\mathrm{cut}$ [MeV]', r'$\ln L$', r'$\Delta$AIC', 'Valid',
                                                     'Pref.'], rows,
                         'PowerLaw2 (PL) and power law with exponential cutoff (PLEC) in every window '
                         '(\\texttt{fits/<window>\\_spectra.json}). $\\Delta$AIC = AIC(PL)$-$AIC(PLEC) as the run '
                         'records it (\\texttt{delta\\_AIC\\_vs\\_PL}): positive favours PLEC, which is preferred only '
                         'when its fit is valid and $\\Delta$AIC $>2$. $^\\dagger$ a parameter at its fit limit.',
                         'tab:plec', size=r'\footnotesize'))
    rows = [[tex(r['window']), pe(r, 'BPL.Index1'), pe(r, 'BPL.Index2'), pe(r, 'BPL.BreakValue', 0),
             fnum(r.get('BPL.logL'), 2), fnum(r.get('BPL.TS_curv'), 2), fnum(r.get('BPL.delta_AIC_vs_PL'), 2),
             yesno(r.get('BPL.valid'))] for r in mp]
    out.append(longtable('@{}l c c c r r r c@{}', ['Window', 'Index 1', 'Index 2', r'$E_\mathrm{b}$ [MeV]', r'$\ln L$',
                                                   r'TS$_\mathrm{curv}$', r'$\Delta$AIC', 'Valid'], rows,
                         'Broken power law (BPL) in every window (\\texttt{fits/<window>\\_spectra.json}). '
                         '$\\Delta$AIC = AIC(PL)$-$AIC(BPL) as recorded: positive favours BPL, which is preferred only '
                         'when its fit is valid and $\\Delta$AIC $>2$. $^\\dagger$ a parameter at its fit limit.',
                         'tab:bpl', size=r'\footnotesize'))
    out.append(prose(p, 'reading'))
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


def sec_soft(p, rec):
    out = [r'\section{Soft-spectrum screen}\label{sec:soft}', prose(p, 'opening'), '']
    st = V(p, 'status')
    fs = F(p, 'soft')
    crit = V(p, 'criteria') or {}
    run = V(p, 'longest_soft_run') or {}
    tr = V(p, 'trials') or {}
    ap = V(p, 'after_peak_overall') or {}
    if fs:
        out.append(figure(fs['file'],
                          'Fitted photon index of each light-curve window with a free, measured index '
                          '(\\texttt{report/lightcurve.ecsv}), with the screen\'s thresholds $\\gamma_\\mathrm{soft}$ '
                          f'= {crit.get("gamma_soft")} (dashed) and $\\gamma_\\mathrm{{mean}}$ = {crit.get("gamma_mean")} '
                          '(dotted) and its best-scoring run shaded '
                          f'({run.get("t_start", float("nan")):.2f}--{run.get("t_stop", float("nan")):.2f}\\,s, '
                          '\\texttt{report/soft\\_component.json}). Drawn for presentation from the run\'s files.',
                          'fig:soft', width=r'0.9\linewidth'))
    rows = [[SOFT_LABELS.get(k, r'\texttt{' + tex(k) + '}'), words(v) if isinstance(v, str) else tex(v)]
            for k, v in crit.items()]
    out.append(longtable(r'@{}l L{0.7\linewidth}@{}', ['Criterion', 'Value'], rows,
                         'Criteria of the soft-spectrum screen (\\texttt{soft\\_component.json}).', 'tab:softcrit'))
    if run:
        rows = [['Status, flag', f'\\texttt{{{tex(st)}}}, flagged: {yesno(V(p, "flagged"))}'],
                ['Windows tested', str(V(p, 'n_windows_tested'))],
                ['Best-scoring run', f'{tex(lst(run.get("windows")))} ({run.get("n_bins")} windows with a measured index)'],
                ['Span', f'{run["t_start"]:.2f}--{run["t_stop"]:.2f}\\,s ({run["duration_s"]:.2f}\\,s); measured '
                         f'coverage {run.get("measured_coverage", float("nan")):.2f}'],
                ['Mean index', f'{fpm(run["mean_index"], run["mean_index_err"], 3)}; '
                               f'{fnum(run.get("softer_than_threshold_sigma"), 2)}$\\sigma$ softer than '
                               f'$\\gamma_\\mathrm{{soft}}$ (local)'],
                ['Trials', f'{words(tr.get("method", "--"))}; {tr.get("n_mc", "--")} sets, seed {tr.get("seed", "--")}, '
                           f'{tr.get("n_candidate_spans", "--")} candidate spans, {tr.get("n_measured_bins", "--")} '
                           f'measured bins'],
                ['Trials-corrected $p$', (f'{tr["p_value"]:.3g}' if finite(tr.get('p_value')) else '--')
                 + f' ({tr.get("n_exceed", "--")} of {tr.get("n_mc", "--")} sets exceed $T_\\mathrm{{obs}}$ = '
                   f'{fnum(tr.get("T_obs"), 3)})'],
                ['False-flag rate at the null', fnum(tr.get('false_flag_rate_at_null'), 4)]]
        if ap:
            rows.append(['After the peak, overall', f'{ap.get("n_bins")} bins, {ap["t_start"]:.2f}--{ap["t_stop"]:.2f}\\,s, '
                                                     f'mean index {fpm(ap["mean_index"], ap["mean_index_err"], 3)}'])
        out.append(longtable(r'@{}L{0.27\linewidth}L{0.68\linewidth}@{}', ['Quantity', 'Value'], rows,
                             'Outcome of the screen (\\texttt{soft\\_component.json}). ' + words(V(p, 'note') or ''),
                             'tab:softres'))
    else:
        out.append(f'The screen status is \\texttt{{{tex(st)}}}: {words(V(p, "reason") or V(p, "note") or "")}.')
    out.append(prose(p, 'reading'))
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


def sec_issues(p, rec):
    out = [r'\section{Issues and verification}\label{sec:issues}', prose(p, 'opening'), '']
    cnt = V(p, 'issues_counts') or {}
    iss = V(p, 'issues') or []
    out.append(f'The run recorded {cnt.get("n_issues", len(iss))} issue' + ('s' if cnt.get('n_issues') != 1 else '')
               + f'; {cnt.get("n_needs_PI_action", 0)} need the PI\'s action (\\texttt{{report/issues.md}}, '
               r'\texttt{summary.json}).')
    items = []
    for i, x in enumerate(iss, 1):
        items.append(r'\item \textbf{' + tex(x.get('kind')) + '} (step ' + tex(x.get('step')) + ', ' + tex(x.get('window'))
                     + '). Error: ' + words(x.get('error')) + '. Handled: ' + words(x.get('handled')) + '. Needs the PI: '
                     + yesno(x.get('needs_PI_action')) + '.' + (' Windows: ' + tex(lst(x.get('windows'))) + '.'
                                                                if x.get('windows') else '')
                     + (' Request: ' + words(x['request']) + '.' if x.get('request') else ''))
    if items:
        out.append('\\begin{enumerate}\n' + '\n'.join(items) + '\n\\end{enumerate}')
    ver = V(p, 'verify') or {}
    out.append('\\texttt{agenticlat verify} on the run folder at report time (exit code ' + str(ver.get('exit_code'))
               + '):\n\\begin{quote}\\small\\raggedright\n' + '\\\\\n'.join(tex_path(l) for l in ver.get('output', []))
               + '\n\\end{quote}')
    out.append(f'The run also recorded {V(p, "warnings_n")} warnings (Table~\\ref{{tab:warnings}}).')
    out.append(PLACEHOLDERS[1])
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


# ------------------------------------------------------------------------------------------------ literature
UNI = {'\u00b1': r'$\pm$', '\u2212': '-', '\u2013': '--', '\u2014': '---', '\u00d7': r'$\times$',
       '\u2248': r'$\approx$', '\u223c': r'$\sim$', '\u2243': r'$\simeq$', '\u2265': r'$\ge$', '\u2264': r'$\le$',
       '\u00b0': r'$^\circ$', '\u2032': "'", '\u2033': "''", '\u221d': r'$\propto$', '\u03b1': r'$\alpha$',
       '\u03b2': r'$\beta$', '\u03b3': r'$\gamma$', '\u0393': r'$\Gamma$', '\u03c3': r'$\sigma$', '\u03bc': r'$\mu$',
       '\u03bd': r'$\nu$', '\u0394': r'$\Delta$', '\u03b4': r'$\delta$', '\u03b8': r'$\theta$', '\u03c4': r'$\tau$',
       '\u03b5': r'$\epsilon$', '\u2009': ' ', '\u00a0': ' ', '\u2019': "'", '\u2018': '`', '\u201c': '``',
       '\u201d': "''", '\u2026': r'\ldots{}', '\ufb01': 'fi', '\ufb02': 'fl', '\u2010': '-', '\u2011': '-'}


def texu(s):
    """Escape a published text (a quote, a title) for LaTeX, with its Unicode symbols in their typeset form; a symbol
    with no known form prints as a bold ?."""
    out = []
    for c in tex(s if s is not None else '--'):
        if c in UNI:
            out.append(UNI[c])
        elif ord(c) < 128 or (ord(c) < 256 and c.isalpha()):
            out.append(c)
        else:
            out.append(r'\textbf{?}')
    return ''.join(out)


def lnum(x):
    """A number of the comparison file, at up to six significant figures (scientific outside 1e-3..1e6)."""
    if x is None:
        return '--'
    if isinstance(x, bool):
        return yesno(x)
    if x != 0 and (abs(x) < 1e-3 or abs(x) >= 1e6):
        return fsci(x, math_mode=False)
    return f'{x:.6g}'


def lval(side):
    """One side of a comparison: value with its errors and limit, or a position with its radius."""
    v = side.get('value')
    if v is None:
        return '--'
    if isinstance(v, list):
        s = f'RA {v[0]:.6g}$^\\circ$, Dec {v[1]:.6g}$^\\circ$'
        return s + (f'; $r={lnum(side["err"])}^\\circ$' if side.get('err') is not None else '')
    lim = {'lower': r'$\ge$\,', 'upper': r'$\le$\,'}.get(side.get('limit'), '')
    em, ep, e = side.get('err_minus'), side.get('err_plus'), side.get('err')
    sci = v != 0 and (abs(v) < 1e-3 or abs(v) >= 1e6)
    if sci:
        m, k = mant_exp(v)
        f = lambda x: f'{x / 10 ** k:.3g}'
        if em is not None and ep is not None:
            return lim + f'$({f(v)}^{{+{f(ep)}}}_{{-{f(em)}}})\\times10^{{{k}}}$'
        if e is not None:
            return lim + f'$({f(v)}\\pm{f(e)})\\times10^{{{k}}}$'
        return lim + f'${f(v)}\\times10^{{{k}}}$'
    if em is not None and ep is not None:
        return lim + f'${v:.6g}^{{+{ep:.6g}}}_{{-{em:.6g}}}$'
    if e is not None:
        return lim + f'${v:.6g}\\pm{e:.6g}$'
    return lim + f'${v:.6g}$'


def ltol(tol):
    if not tol:
        return '--'
    k = tol['kind']
    return {'combined_sigma': lambda: f'$\\le{tol["n"]:g}\\sigma_\\mathrm{{c}}$',
            'absolute': lambda: f'$|\\Delta|\\le{lnum(tol["value"])}$',
            'relative': lambda: f'$|\\Delta|/|x_\\mathrm{{lit}}|\\le{lnum(tol["fraction"])}$',
            'position': lambda: f'sep.\\ $\\le{tol.get("n", 1):g}\\,r_\\mathrm{{c}}$',
            'limit': lambda: 'limit'}[k]()


def lmetric(p3):
    m, tol = p3.get('metric') or {}, p3.get('tolerance') or {}
    k = tol.get('kind')
    if not m:
        return ''
    if k == 'combined_sigma':
        return f'$\\Delta={lnum(m.get("delta"))}$, ${lnum(m.get("n_sigma"))}\\sigma_\\mathrm{{c}}$'
    if k == 'absolute':
        return f'$\\Delta={lnum(m.get("delta"))}$'
    if k == 'relative':
        return f'$\\Delta={lnum(m.get("delta"))}$, rel.\\ ${lnum(m.get("relative"))}$'   # lnum may be scientific: math mode (S9-18)
    if k == 'position':
        return (f'sep.\\ ${lnum(m.get("separation_deg"))}^\\circ$, ${lnum(m.get("ratio"))}\\,r_\\mathrm{{c}}$')
    if k == 'limit':
        return 'satisfied' if m.get('satisfied') else 'violated'
    return ''


def sec_literature(p, rec):
    out = [r'\section{Comparison with the literature}\label{sec:literature}', prose(p, 'opening'), '']
    eng, col, tol = V(p, 'engine') or {}, V(p, 'collect') or {}, V(p, 'tolerance_default') or {}
    counts = V(p, 'counts') or {}
    srows, irows = T(p, 'litsources')['rows'], T(p, 'litcompare')['rows']
    n_used = sum(r['use'] == 'compare' for r in srows)
    disc = V(p, 'disclosures') or []
    chans = ', '.join(f'{tex(c["channel"])} ({tex(c["status"])})' for c in V(p, 'channels') or [])
    cnt = ', '.join(f'{counts[k]} {k}' for k in ('AGREE', 'TENSION', 'INCOMPARABLE', 'PENDING') if counts.get(k))
    qc = V(p, 'qc') or []
    nq = {s: sum(q['status'] == s for q in qc) for s in ('PASS', 'NOTE', 'FLAG')}
    out.append(
        f'The verified run is the frozen result (\\texttt{{literature/P0\\_frozen.json}}, {tex(V(p, "frozen_utc"))}): '
        f'\\texttt{{summary.json}} SHA-256 \\texttt{{{V(p, "summary_sha256")[:16]}}}\\ldots, engine commit record '
        f'``{tex(eng.get("commit_record") or "none")}\'\', engine code '
        f'{"unchanged" if eng.get("unchanged_since_run") else "changed"} since the run. Its label is '
        f'\\texttt{{{tex(V(p, "P0_STATUS"))}}}: {tex(V(p, "P0_meaning"))}; the frozen record carries the D1 rule '
        f'(``{tex(V(p, "P0_rule_D1"))}\'\').'
        + (' Disclosure: ' + ' '.join(texu(d.rstrip('.')) + '.' for d in disc) if disc else '')
        + f' The cross-step QC of the run gave {nq["PASS"]} PASS, {nq["NOTE"]} NOTE and {nq["FLAG"]} FLAG '
        r'(Table~\ref{tab:litqc}). '
        + f'{texu(V(p, "collector"))} searched {chans} in {lnum(col.get("minutes_spent"))} minutes against a cap of '
        f'{lnum(col.get("cap_minutes"))}' + (', and the cap stopped the collection' if col.get('cap_hit') else '')
        + f'; {len(srows)} sources were listed and {n_used} used for comparison (Table~\\ref{{tab:litsources}}). '
        f'{texu(V(p, "comparer"))} compared {V(p, "n_items")} quantities (Table~\\ref{{tab:litcompare}}): '
        f'{cnt or "none"}. Scoring: '
        + '; '.join(f'{tex(k)} ' + ', '.join(f'{n} {tex(v)}' for v, n in sorted(d.items()))
                    for k, d in sorted((V(p, 'scoring') or {}).items()))
        + (' (a REPRODUCTION item tests the reproduction of the catalog analysis and is kept apart from blind '
           'comparisons)' if 'REPRODUCTION' in (V(p, 'scoring') or {}) else '')
        + f'. Default tolerance: {ltol(tol)} ({texu(tol.get("why", ""))}). Every difference is '
        r'published minus ours; $\sigma_\mathrm{c}$ combines the two errors in quadrature, each on the side facing '
        r'the other value, and $r_\mathrm{c}$ the two radii. Differences are reconciled by explanation and, at most, '
        r'capped diagnostic reruns, which never replace the frozen run.')
    out.append(longtable(r'@{}l l L{0.75\linewidth}@{}', ['Check', 'Status', 'Detail'],
                         [[tex(q['check']), tex(q['status']), texu(q['detail'])] for q in qc],
                         'Cross-step sanity of the frozen run (QC at the freeze, from \\texttt{summary.json}).'
                         + (' The railing check counts the detected windows only; an upper limit is computed with the '
                            'photon index fixed at $-2$.' if any(q['check'] == 'railing' for q in qc) else ''),
                         'tab:litqc', size=r'\footnotesize\setlength{\tabcolsep}{3pt}'))
    rows = []
    for r in srows:
        ident = ('GCN ' + str(r['gcn'])) if r.get('gcn') else (r.get('bibcode') or r.get('arxiv') or '--')
        rows.append([tex(r['id']), r'\textbf{' + texu(r['label']) + '}: ' + texu(r['title']), tex_break(ident).replace('.', r'.\allowbreak{}'),
                     tex(r['use']), texu('; '.join(r['measures']) or '--')])
    out.append(longtable(r'@{}l L{0.36\linewidth} L{0.17\linewidth} l L{0.3\linewidth}@{}',
                         ['Id', 'Source', 'Identifier', 'Use', 'Measures (from the abstract or circular)'], rows,
                         'Sources listed at the collection (\\texttt{literature/sources.json}); the match evidence of '
                         'each is in that file.', 'tab:litsources', size=r'\footnotesize\setlength{\tabcolsep}{3pt}'))
    cards = T(p, 'litcards')['rows']
    if cards:
        names = {'episode': 'Episode', 'intervals': 'Intervals', 'instrument': 'Instrument, event class',
                 'energy_range': 'Energy range', 'binning': 'Binning', 'statistic': 'Statistic',
                 'cl_convention': 'Confidence level', 'model_menu': 'Model menu', 'best_model': 'Best model'}
        rows = []
        for c in cards:
            rows.append(r'\multicolumn{3}{@{}l}{\textbf{' + tex(c['source_id']) + ' ' + texu(c['label']) + r'}}\\')
            for k, nm in names.items():
                f = c[k]
                q = (("``" + texu(f['quote']) + "'' (" + texu(f['locator']) + ')') if f['status'] == 'VERIFIED'
                     else 'PENDING')
                rows.append([nm, texu(f['value'] or '--'), q])
        out.append(longtable(r'@{}L{0.17\linewidth} L{0.3\linewidth} L{0.47\linewidth}@{}',
                             ['Entry', 'Value', 'Quote and locator (P1)'], rows,
                             'P1 cards: what each compared source analysed, each entry quoted from the source or '
                             'PENDING.', 'tab:litcards', size=r'\footnotesize\setlength{\tabcolsep}{3pt}'))
    ivs = T(p, 'litintervals')['rows']
    if ivs:
        rows = [[tex(i['id']), tex(i['side']), texu(i['label']), f'{i["start_s"]:.6g}', f'{i["stop_s"]:.6g}',
                 f'{i["T0_MET"]:.3f}',
                 ('--' if not i.get('band_MeV') else '--'.join(f'{x:g}' for x in i['band_MeV'])),
                 tex_break(i.get('event_class') or '--')] for i in ivs]
        out.append(longtable(r'@{}l l L{0.2\linewidth} r r r l L{0.15\linewidth}@{}',
                             ['Id', 'Side', 'Interval', 'Start [s]', 'Stop [s]', '$T_0$ [MET]', 'Band [MeV]',
                              'Class'], rows, 'P2 intervals: each side\'s intervals with their own $T_0$.',
                             'tab:litintervals', size=r'\footnotesize\setlength{\tabcolsep}{3pt}'))
        ov = T(p, 'litoverlap')['rows']
        rows = [[tex(o['ours']), tex(o['theirs']), f'{o["overlap_s"]:.6g}', f'{o["fraction_ours"]:.3f}',
                 f'{o["fraction_theirs"]:.3f}', f'{o["start_offset_s"]:.6g}', f'{o["stop_offset_s"]:.6g}']
                for o in ov]
        out.append(longtable(r'@{}l l r r r r r@{}', ['Ours', 'Theirs', 'Overlap [s]', 'Of ours', 'Of theirs',
                                                     'Start offset [s]', 'Stop offset [s]'], rows,
                             'P2 interval overlap, computed by the report from the intervals in MET: the overlap, '
                             'the fraction of each interval it covers, and the offsets of their edges (theirs minus '
                             'ours). L1: a trigger is not an episode; a mismatch makes a quantity incomparable unless '
                             'it is normalised.', 'tab:litoverlap', size=r'\footnotesize'))
    cmpbl = V(p, 'comparable') or []
    nm = V(p, 'normalisation_map') or []
    camps = V(p, 'camps') or []
    out.append('Comparable subset (P2): ' + (tex(', '.join(cmpbl)) if cmpbl else 'none') + '. Normalisation map: '
               + ('; '.join(tex(x['item']) + ': ' + texu(x['transform']) for x in nm) if nm else 'none') + '.'
               + (' Camps (L2): ' + '; '.join(texu(c['name']) + ' (' + tex(', '.join(c['sources'])) + ')'
                                              + (': ' + texu(c['note']) if c.get('note') else '') for c in camps)
                  + '.' if camps else ''))
    rows = []
    for r in irows:
        a, p3, p5, p6 = r['alignment'], r['P3'], r['P5'], r['P6']
        lit = r['literature']
        lit_cell = lval(lit) + (r' (no error; read as a limit by rule 5)' if lit.get('limit') and lit.get('err') is None
                                and 'FERMILGRB' in (lit.get('locator') or '') else '') \
            + r' \newline\textit{' + texu(r['source_label']) + '}'
        if lit.get('camp'):
            lit_cell += r' \newline camp: ' + texu(lit['camp'])
        if a['status'] == 'NORMALISED' and a.get('literature_aligned'):
            lit_cell += r' \newline aligned: ' + lval(a['literature_aligned'])
        rows.append([tex(r['id']), texu(r['quantity']), lval(r['ours']), lit_cell, tex(a['status'].lower().replace('-', ' ')),
                     r'\textbf{' + tex(p3['verdict']) + '}' + (r' \newline ' + lmetric(p3) if p3.get('metric') else '')
                     + (r' \newline tol.\ ' + ltol(p3.get('tolerance')) if p3.get('tolerance') else '')
                     + r' \newline \textit{' + tex(r.get('scoring', '').lower()) + '}',
                     tex(p5['verdict']) + ('' if p5['better_supported'] == 'n/a' else
                                           r' \newline better: ' + tex(p5['better_supported'])),
                     tex(p6['attribution']) + (f' ({tex(p6["lesson_id"])})' if p6.get('lesson_id') else '')])
    out.append(longtable(r'@{}L{0.04\linewidth} L{0.13\linewidth} L{0.13\linewidth} L{0.17\linewidth} '
                         r'L{0.08\linewidth} L{0.16\linewidth} L{0.12\linewidth} L{0.09\linewidth}@{}',
                         ['Item', 'Quantity', 'Ours', 'Literature (source)', 'P2', 'P3', 'P5', 'P6'], rows,
                         'Quantities compared (\\texttt{literature/comparison.json}). Ours: the run file named in that '
                         'file; literature: the published value as quoted (Table~\\ref{tab:litquotes}) and, where the '
                         'conventions differ, its aligned form. P2 alignment, P3 verdict with its metric and '
                         'tolerance, P5 verdict and the better-supported result, P6 attribution and lesson.',
                         'tab:litcompare', size=r'\scriptsize\setlength{\tabcolsep}{2pt}'))
    fg = F(p, 'literature')
    if fg:
        out.append(figure(fg['file'], 'The comparison by eye (P3, L10): for each comparable item with a numerical tolerance (verdict AGREE or TENSION; incomparable items and items compared as limits are omitted), this run '
                          '(square, at zero) and the aligned published value (circle; red for a tension) as the '
                          'difference published minus ours in units of the item\'s tolerance threshold; the bars are '
                          'each side\'s error (on the side facing the other value) in the same units, where the '
                          'tolerance has them (a position is drawn at its angular separation, which has no sign), and the grey band is '
                          'the tolerance (\\texttt{literature/comparison.json}).', 'fig:literature'))
    rows = []
    for r in irows:
        lit = r['literature']
        chk = ('PENDING (no quote)' if lit['P1'] == 'PENDING' else
               (r'evidence \texttt{' + tex_break(lit['evidence_file']) + '}') if lit.get('evidence_file') else
               'cited source only')
        rows.append([tex(r['id']), texu(r['source_label']) + ', ' + texu(lit.get('locator') or '--'),
                     ("``" + texu(lit['quote']) + "''") if lit.get('quote') else '--', chk])
    out.append(longtable(r'@{}l L{0.2\linewidth} L{0.5\linewidth} L{0.2\linewidth}@{}',
                         ['Item', 'Source, locator', 'Quote (P1)', 'Checkable against'], rows,
                         'Published values verified at source (P1): the quote that holds each number, and whether a '
                         'stored text holds the quote or only the cited source does.', 'tab:litquotes',
                         size=r'\footnotesize\setlength{\tabcolsep}{3pt}'))
    rows = []
    for r in irows:
        a, p3, p4, p5 = r['alignment'], r['P3'], r['P4'], r['P5']
        d = '; '.join(texu(x) for x in a['differences']) or 'no convention difference recorded'
        _ivs = {iv.get('id'): iv for iv in (T(p, 'litintervals') or {}).get('rows', []) if isinstance(iv, dict)}
        _eo, _el = (_ivs.get(r['ours'].get('interval')) or {}).get('event_class'), (_ivs.get(r['literature'].get('interval')) or {}).get('event_class')
        if _eo and _el and _eo != _el:                      # the responses differ even when nothing else does (stamp C168)
            d += r'. Responses: ' + texu(_eo) + ' (ours), ' + texu(_el) + ' (theirs)'
        if a.get('transform'):
            d += r'. Normalised: ' + texu(a['transform'])
        if p3.get('shared_primitive'):
            d += r'. Shared primitive: ' + texu(p3['shared_primitive'])
        parts_ = [texu(p4['explanation']) if p4.get('explanation') else '',
                  ('L7: ' + texu(p4['L7_railing'])) if p4.get('L7_railing') else '',
                  ('Reruns: ' + tex(', '.join(p4['reruns'])) + '.') if p4.get('reruns') else '',
                  ('P5: ' + texu(p5['why'])) if p5.get('why') else '',
                  ('Choice: ' + texu(p5['choice'])) if p5.get('choice') else '',
                  ('Evidence: ' + texu(p5['evidence'])) if p5.get('evidence') else '',
                  ('Domain: ' + texu(p5['domain'])) if p5.get('domain') else '',
                  ('Would discriminate: ' + texu(p5['discriminating_data'])) if p5.get('discriminating_data') else '',
                  (r'\textit{Refit proposal (awaits the PI):} ' + texu(p4['refit_proposal']))
                  if p4.get('refit_proposal') else '',
                  ('P3 note: ' + texu(p3['note'])) if p3.get('note') else '']
        rows.append([tex(r['id']), d, ' '.join(x if x.rstrip().endswith(('.', ')', ';', '?')) else x + '.'
                                               for x in parts_ if x) or '--'])
    out.append(longtable(r'@{}l L{0.36\linewidth} L{0.56\linewidth}@{}',
                         ['Item', 'Conventions that differ (P2)', 'Reconciliation (P4) and verdict (P5)'], rows,
                         'Conventions and reconciliation of each comparison.', 'tab:litconv',
                         size=r'\footnotesize\setlength{\tabcolsep}{3pt}'))
    rr = V(p, 'reruns') or []
    if rr:
        rows = []
        for x in rr:
            for res in x['results']:
                rows.append([tex(x['id']), tex(x['kind']) + ': ' + texu(x['change']), tex(res['item']), lval(res),
                             f'{lnum(res["gap_before"])} $\\to$ {lnum(res["gap_after"])}',
                             yesno(res['moved_toward_theirs']), yesno(res['closes_gap']), tex(res['verdict_after'])])
        out.append(longtable(r'@{}l L{0.27\linewidth} l L{0.16\linewidth} l l l l@{}',
                             ['Rerun', 'One request change', 'Item', 'Value after', 'Gap', 'Toward', 'Closes',
                              'Verdict'], rows,
                             'Capped diagnostic reruns (P4; labelled DIAGNOSTIC, each a new run folder with one '
                             'request change toward the published setup, for a tension or for an item incomparable '
                             'only by its interval; the frozen run and its verdicts are unchanged). Gap: the '
                             'difference in units of the tolerance threshold, frozen run (none for an interval rerun) '
                             'then rerun; Verdict: the diagnostic verdict with the rerun\'s value.', 'tab:litreruns',
                             size=r'\footnotesize\setlength{\tabcolsep}{3pt}'))
    out.append(prose(p, 'reading'))
    for r in irows:
        txt = prose(p, f'item_{r["id"]}')
        if txt:
            out.append(r'\paragraph{' + tex(r['id']) + ': ' + texu(r['quantity']) + '.} ' + txt)
    les = V(p, 'lessons') or []
    if les:
        items = []
        for x in les:
            rule = {'our-bug': ('Issue to open', x.get('issue')), 'their-issue': ('Discriminating test',
                                                                                 x.get('separating_test')),
                    'convention': ('Normalisation rule', x.get('normalisation_rule'))}[x['attribution']]
            psc = x.get('proposed_skill_change')
            items.append(r'\item \textbf{' + tex(x['id']) + ' (' + tex(x['attribution']) + '; '
                         + tex(', '.join(x['items'])) + '): ' + texu(x['title']) + '.} ' + rule[0] + ': '
                         + texu(rule[1]) + '. When: ' + texu(x['trigger']) + ' Check: ' + texu(x['verification_hook'])
                         + (' Repeats ' + tex(x['dedup_of']) + '.' if x.get('dedup_of') else '')
                         + (r' \textit{Proposed skill change (awaits the PI):} \texttt{' + tex_break(psc['file'])
                            + '}: ' + texu(psc['change']) if psc else ''))
        out.append(r'\paragraph{Lessons (P6).} Each lesson is also appended to the campaign catalogue (its state when '
                   r'this report was built: \texttt{lessons\_catalogue\_snapshot.md} in the report folder); a proposed '
                   r'change to a skill waits for the PI.' + '\n\\begin{enumerate}\n' + '\n'.join(items)
                   + '\n\\end{enumerate}')
    rp = V(p, 'refit_proposals') or []
    out.append(r'\paragraph{Refit proposals beyond the cap.} ' + ('None.' if not rp else 'Not run; each awaits the PI.\n'
               + '\\begin{itemize}\n' + '\n'.join(r'\item ' + tex(', '.join(x['items'])) + ': ' + texu(x['change'])
                                                 + ' (' + texu(x['why']) + ')' for x in rp) + '\n\\end{itemize}'))
    out.append(sources_line(p))
    return '\n\n'.join(x for x in out if x)


def sec_provenance(rec, prov, record_name, record_sha):
    out = [r'\section{Provenance}\label{sec:provenance}', r'\noindent\textbf{GenAI statement.} ' + GENAI_STATEMENT, '']
    import astropy
    import matplotlib
    import numpy
    out.append(f'Made by \\texttt{{bin/agenticlat assemble-report}} (package \\texttt{{latent\\_report}} {__version__}, '
               f'code SHA-256 \\texttt{{{prov["report_code_sha256"][:16]}}}\\ldots) with Python '
               f'{platform.python_version()}, numpy {numpy.__version__}, astropy {astropy.__version__} and matplotlib '
               f'{matplotlib.__version__} (as the build recorded them in \\texttt{{build\\_environment.json}} in the report folder). The report reads the run folder and writes only into its '
               f'\\texttt{{assembled\\_report/}} subfolder. Every value comes from a run file named in the machine '
               f'record {tex_path(record_name)} (SHA-256 \\texttt{{{record_sha[:16]}}}\\ldots), which gives the file and '
               f'key of each one. The report computes no analysis result; its own arithmetic is for presentation only: '
               f'the navigation curves of Section~\\ref{{sec:navigation}}, from the run\'s FT2'
               + (f', and the interval overlaps, comparison metrics and the comparison figure, whose differences are '
                  f'divided by their tolerances, of Section~\\ref{{sec:literature}}'
                  if any(q['key'] == 'literature' for q in rec['parts']) else '')
               + f'. Table~\\ref{{tab:prov}} lists the SHA-256 (first 16 hex '
               f'digits) of every file, hashed at report time; ``recorded\'\' marks a hash the run itself recorded, '
               f'and the state says whether the file still has it. Changed files: {prov["n_changed"]}; missing files: '
               f'{prov["n_missing"]}.')
    out.append(PLACEHOLDERS[2])
    rows = []
    for r in prov['rows']:
        name = Path(r['path']).name if r['kind'] == 'input' else r['label']
        rows.append([tex(r['kind']), tex_path(name if r['kind'] != 'input' else f'{r["label"]}: {name}'),
                     r'\texttt{' + (r['sha256_now'] or 'missing')[:16] + '}',
                     'yes' if r['sha256_recorded'] else 'no', tex(r['state'].lower())])
    out.append(longtable(r'@{}l L{0.5\linewidth} l c l@{}', ['Kind', 'File', 'SHA-256', 'Recorded', 'State'], rows,
                         'SHA-256 of the inputs, run products, run files read, figures and report code.', 'tab:prov',
                         size=r'\footnotesize'))
    return '\n\n'.join(x for x in out if x)


def app_photons(parts):
    p = parts['photons']
    rows_ = T(p, 'photons')['rows']
    n = 3
    body = []
    for i in range(0, len(rows_), n):
        cells = []
        for r in rows_[i:i + n]:
            cells += [tex(r['window']), f'{r["t"]:.2f}', f'{r["energy_MeV"]:.1f}', f'{r["P_GRB"]:.3f}']
        cells += [''] * (4 * n - len(cells))
        body.append(cells)
    head = ['Win.', '$t$ [s]', '$E$ [MeV]', '$P$'] * n
    spec = '@{}' + '|'.join(['lrrr'] * n) + '@{}'
    return '\n\n'.join([
        r'\section{Photon list}\label{app:photons}',
        f'Every photon of the analysis ({len(rows_)} rows of \\texttt{{report/photons.ecsv}}), in the file\'s order and '
        'read left to right, three photons per line: its light-curve window, arrival time from $T_0$ = MET '
        f'{V(p, "photons_meta").get("T0_MET"):.3f}, energy and the probability $P_\\mathrm{{GRB}}$.',
        longtable(spec, head, body, 'Photon list (\\texttt{report/photons.ecsv}).', 'tab:photlist',
                  size=r'\scriptsize\setlength{\tabcolsep}{3pt}')])


def app_field(parts):
    p = parts['selection']
    rows_ = T(p, 'field')['rows']
    body = []
    for i in range(0, len(rows_), 2):
        cells = []
        for r in rows_[i:i + 2]:
            cells += [tex(r['name'].replace('4FGL ', '')), f'{r["ra_deg"]:.3f}', f'{r["dec_deg"]:.3f}',
                      f'{r["separation_deg"]:.2f}', tex(r['spectrum'])]
        cells += [''] * (10 - len(cells))
        body.append(cells)
    head = ['4FGL', 'RA', 'Dec', 'Sep.', 'Spectrum'] * 2
    return '\n\n'.join([
        r'\section{Catalogue sources of the sky model}\label{app:field}',
        f'The {len(rows_)} catalogue sources of the sky model (\\texttt{{prepare/catalog\\_sources.ecsv}}), by separation '
        'from the burst, two per line; coordinates and separation in degrees.',
        longtable('@{}lrrrl|lrrrl@{}', head, body, 'Catalogue sources of the sky model.', 'tab:fieldall',
                  size=r'\scriptsize\setlength{\tabcolsep}{3pt}')])


def _files_of(p):
    names = []
    srcs = [sv['source'] for sv in p['values'].values()] + [t['source'] for t in p['tables']]
    srcs += [r_['source'] for t in p['tables'] for r_ in (t.get('rows') or [])            # actual files behind a
             if isinstance(r_, dict) and isinstance(r_.get('source'), str)]               # template source (audit A06)
    srcs += [f['file'] for f in p['figures']]
    for s_ in srcs:
        if '(absent)' in s_ or '(not written)' in s_:      # a file the run did not write is not presented (stamp C121)
            continue
        f = s_.split('#')[0].split(' (')[0].split(';')[0].strip()
        if f.startswith('FT2 '):
            f = 'FT2 ' + Path(f[4:].strip()).name + ' (presentation)'
        elif not f or f.startswith(('agenticlat ', 'src/', 'no COMMIT')) or '*' in f or '<' in f:
            continue
        n = Path(f).name if f.startswith(('/', '~')) else f
        if n not in names:
            names.append(n)
    return names


def closing(rec, parts):
    rows = []
    for k, p in parts.items():
        names = _files_of(p)
        rows.append([tex(p['title']), str(len(p['figures'])), str(len(p['tables'])),
                     r'\texttt{' + r', \allowbreak '.join(tex(n) for n in names) + '}'])
    return '\n\n'.join([
        r'\clearpage', r'\section*{Closing summary}\addcontentsline{toc}{section}{Closing summary}',
        'This report presents the available products of the LATENT run \\texttt{' + tex(rec['run']) + '} for '
        + tex(rec['event']) + ', in the order of the pipeline; a product the run did not make is named in its '
        'section. Table~\\ref{tab:closing} lists what each section shows; Appendix~\\ref{app:photons} lists every '
        'photon and Appendix~\\ref{app:field} every catalogue source of the sky model. Nothing in it was refitted; '
        'its presentation arithmetic is named in the provenance section.',
        longtable(r'@{}L{0.25\linewidth} c c L{0.5\linewidth}@{}', ['Section', 'Figures', 'Record tables',
                                                                 'Files presented'], rows,
                  'What the report contains: per section, the figures, the number of tables the machine record holds '
                  'for it (a record table can be empty, and some typeset tables are built from single record values), '
                  'and the files presented.', 'tab:closing', size=r'\small'),
        PLACEHOLDERS[3]])


def render(rec, made_utc, record_name, record_sha, run_prefix='../'):
    global RUN_PREFIX
    RUN_PREFIX = run_prefix.rstrip('/') + '/'
    parts = {p['key']: p for p in rec['parts']}
    body = [preamble(rec, None), front_page(rec, parts, made_utc)]
    for fn, key in ((sec_request, 'request'), (sec_navigation, 'navigation'), (sec_selection, 'selection'),
                    (sec_windows, 'windows'), (sec_lightcurve, 'lightcurve'), (sec_photons, 'photons'),
                    (sec_localization, 'localization'), (sec_decay, 'decay'), (sec_spectra, 'spectra'),
                    (sec_soft, 'soft'), (sec_issues, 'issues')):
        body.append(f'% ===== PART {parts[key]["id"]} {key} =====')
        body.append(fn(parts[key], rec))
    if 'literature' in parts:
        body.append(f'% ===== PART {parts["literature"]["id"]} literature =====')
        body.append(sec_literature(parts['literature'], rec))
    body.append('% ===== PROVENANCE =====')
    body.append(sec_provenance(rec, rec['provenance'], record_name, record_sha))
    body.append('% ===== APPENDICES =====')
    body.append(r'\appendix')
    body.append(app_photons(parts))
    body.append(app_field(parts))
    body.append('% ===== CLOSING =====')
    body.append(closing(rec, parts))
    body.append(r'\end{document}')
    return '\n\n'.join(body) + '\n'


def part_lines(tex_text):
    """{part key: [first line, last line]} of each part in a rendered document (1-based), from the PART markers."""
    marks = []
    for i, line in enumerate(tex_text.splitlines(), 1):
        if line.startswith('% ===== '):
            name = line.strip('% =').strip()
            marks.append((i, name))
    out = {}
    for j, (i, name) in enumerate(marks):
        end = marks[j + 1][0] - 1 if j + 1 < len(marks) else len(tex_text.splitlines())
        key = name.split()[-1].lower() if name.startswith('PART') else name.lower()
        out[key] = [i, end]
    first = marks[0][0] - 1 if marks else len(tex_text.splitlines())
    out = {'front': [1, first], **out}
    return out

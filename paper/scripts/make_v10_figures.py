#!/usr/bin/env python3
"""Rebuild every v10 paper figure, record the value checks and make the contact sheet.

  /Users/salim/anaconda3/bin/python3 paper/scripts/make_v10_figures.py

1. runs each paper/scripts/fig_*.py (each one plots from the run products, then checks the plotted values against them
   and exits 1 on a failure);
2. compiles paper/figures/v10/fig_architecture.tex (standalone TikZ, pdflatex) and renders its PNG at 300 dpi;
3. writes paper/figures/v10/value_checks.txt (the check output of every script) and
   paper/figures/v10/contact_sheet.png (all figures, each at its printed width).
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / 'figures' / 'v10'
PY = sys.executable
SCRIPTS = ['fig_261029A_auto_lightcurve.py', 'fig_260226A_auto_lightcurve.py', 'fig_260226A_auto_decay.py',
           'fig_exposure_referee.py', 'fig_banerjee_comparison.py', 'fig_260226A_auto_photons.py']
# (stem, label in the paper, printed width in inches)
SHEET = [('fig_architecture', 'Fig. 1  architecture (figure*, textwidth)', 7.10),
         ('fig_261029A_auto_lightcurve', 'Fig. 2  GRB 261029A light curve (column)', 3.35),
         ('fig_260226A_auto_lightcurve', 'Fig. 3  GRB 260226A light curve (column)', 3.35),
         ('fig_260226A_auto_decay', 'Fig. 4  GRB 260226A decay (figure*, 0.78 textwidth)', 5.54),
         ('fig_exposure_referee', 'Fig. 5  exposure comparison (column)', 3.35),
         ('fig_banerjee_comparison', 'Fig. 6  Banerjee et al. bins (figure*, 0.9 textwidth)', 6.39),
         ('fig_260226A_auto_photons', 'Fig. S1  GRB 260226A photons (column)', 3.35)]


def main():
    log, failed = [], []
    for s in SCRIPTS:
        r = subprocess.run([PY, str(HERE / s)], capture_output=True, text=True, cwd=HERE)
        out = '\n'.join(ln for ln in (r.stdout + r.stderr).splitlines() if 'DeprecationWarning' not in ln
                        and 'np.trapz' not in ln and 'num += ' not in ln)
        log.append(f'### {s} (exit {r.returncode})\n{out}\n')
        if r.returncode:
            failed.append(s)
    r = subprocess.run(['pdflatex', '-interaction=nonstopmode', '-halt-on-error', 'fig_architecture.tex'],
                       capture_output=True, text=True, cwd=FIG)
    log.append(f'### fig_architecture.tex (pdflatex exit {r.returncode})\n')
    if r.returncode:
        failed.append('fig_architecture.tex')
    subprocess.run(['pdftoppm', '-r', '300', '-png', '-singlefile', 'fig_architecture.pdf', 'fig_architecture'],
                   cwd=FIG, check=True)
    for ext in ('aux', 'log'):
        (FIG / f'fig_architecture.{ext}').unlink(missing_ok=True)
    (FIG / 'value_checks.txt').write_text(
        'Value checks of the v10 paper figures (make_v10_figures.py). Each script reads the run products with astropy\n'
        'to plot, then re-reads them with the csv module and json and compares the values drawn by matplotlib.\n\n'
        + '\n'.join(log))
    contact_sheet()
    print('\n'.join(log))
    print('FAILED: ' + ', '.join(failed) if failed else 'all figure scripts passed their value checks')
    return 1 if failed else 0


def contact_sheet():
    """All figures on one sheet, each scaled to its printed width (100 px per inch), with its slot as title."""
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.image as mpimg
    import matplotlib.pyplot as plt
    ppi = 110
    imgs = [(stem, lab, w, mpimg.imread(FIG / f'{stem}.png')) for stem, lab, w in SHEET]
    rows = [[0], [1, 2], [3, 4], [5], [6]]          # architecture; two light curves; decay + exposure; Banerjee; photons
    pad, title_h = 0.25, 0.28
    row_h = [max(imgs[i][3].shape[0] / imgs[i][3].shape[1] * imgs[i][2] for i in r) for r in rows]
    W = max(sum(imgs[i][2] for i in r) + pad * (len(r) + 1) for r in rows)
    H = sum(h + title_h + pad for h in row_h) + pad
    fig = plt.figure(figsize=(W, H), dpi=ppi)
    y = H - pad
    for r, h in zip(rows, row_h):
        x = pad
        for i in r:
            stem, lab, w, im = imgs[i]
            hh = im.shape[0] / im.shape[1] * w
            ax = fig.add_axes([x / W, (y - title_h - hh) / H, w / W, hh / H])
            ax.imshow(im, interpolation='lanczos')
            ax.set_axis_off()
            fig.text(x / W, (y - 0.04) / H, lab, ha='left', va='top', fontsize=10, family='serif', color='0.2')
            x += w + pad
        y -= h + title_h + pad
    fig.savefig(FIG / 'contact_sheet.png', dpi=ppi, facecolor='white')
    plt.close(fig)


if __name__ == '__main__':
    sys.exit(main())

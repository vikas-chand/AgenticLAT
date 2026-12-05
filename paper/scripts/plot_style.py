#!/usr/bin/env python3
"""
FBOT paper figure style — implements ~/Desktop/Projects/reference_general_figure_style.md
(the cross-project default; no FBOT-specific override exists, so §1-13 apply as written).

Import and call apply_style() at the top of every figure script:
    from plot_style import apply_style, PAL, save
    apply_style()

House rules enforced here or noted for the caller:
  * serif, mathtext=stix, base 16 / label 18 / tick 14
  * ticks direction='in' on all four sides, minor ticks always visible
  * legend framealpha 0.9, edgecolor '0.6', fancybox off
  * savefig dpi 300, white background, bbox tight
  * TRIANGLES ARE RESERVED FOR UPPER/LOWER LIMITS (FXT feedback_no_triangles).
    Use circle/square/diamond/pentagon/hexagon for data categories.
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

# One consistent palette reused across every figure in the paper (§7).
# Hand-picked, high contrast, colour-blind safe, not matplotlib defaults.
PAL = {
    'G1':    '#1b4f9c',   # primary LFBOT sample — deep blue
    'G1G2':  '#5b8bd0',   # provisional variant  — light blue
    'B1':    '#c0392b',   # spectroscopic RET    — red
    'B2':    '#e08a1e',   # photometric RET      — orange
    'RET':   '#4a4a4a',   # all-RET context      — grey
    'pre':   '#7f7f7f',   # pre-discovery controls
    'accent': '#2a7f62',  # green, for a single highlighted curve
    'cow':   '#8e44ad',   # AT2018cow, when singled out
}


def apply_style():
    plt.rcParams.update({
        'font.family': 'serif', 'font.weight': 'normal', 'font.size': 16,
        'mathtext.fontset': 'stix', 'text.usetex': False,
        'axes.labelsize': 18, 'axes.linewidth': 1.2,
        'axes.facecolor': 'white', 'axes.edgecolor': 'black',
        'xtick.labelsize': 14, 'ytick.labelsize': 14,
        'xtick.direction': 'in', 'ytick.direction': 'in',
        'xtick.top': True, 'ytick.right': True,
        'xtick.major.width': 1.2, 'ytick.major.width': 1.2,
        'xtick.major.size': 6, 'ytick.major.size': 6,
        'xtick.minor.width': 0.8, 'ytick.minor.width': 0.8,
        'xtick.minor.size': 3, 'ytick.minor.size': 3,
        'xtick.minor.visible': True, 'ytick.minor.visible': True,
        'lines.linewidth': 1.8, 'lines.markersize': 6,
        'legend.fontsize': 12, 'legend.framealpha': 0.9,
        'legend.edgecolor': '0.6', 'legend.fancybox': False,
        'legend.borderpad': 0.4, 'legend.handlelength': 1.8,
        'legend.labelspacing': 0.3,
        'figure.facecolor': 'white', 'savefig.facecolor': 'white',
        'figure.dpi': 150, 'savefig.dpi': 300,
        'savefig.bbox': 'tight', 'savefig.pad_inches': 0.03,
    })


def save(fig, stem, outdir='figures'):
    """Save PDF (paper) + PNG (preview), per §6."""
    from pathlib import Path
    d = Path(__file__).resolve().parent / outdir
    d.mkdir(exist_ok=True)
    for ext in ('pdf', 'png'):
        fig.savefig(d / f'{stem}.{ext}')
    plt.close(fig)
    print(f"  wrote {d}/{stem}.pdf and .png")

"""Shared settings and value-check helpers for the LATENT paper figures, v10 (imported by every fig_*.py).

Style: PlotHelper (plot_style.py, a byte copy of ~/Desktop/Projects/FBOTs_LAT/paper/plot_style.py, md5
31cd48d4874799d78605b6302e7b5cac) sets every rcParam through apply_style(); its rcParams are not retyped here.
This module only
  1. scales the PlotHelper sizes to the printed slot (see SCALE),
  2. sets the STIX text face to match the STIX mathtext that PlotHelper selects, and TrueType font embedding,
  3. holds the slot widths, the colours and the helpers that read run products and plotted values back.

Size. reference_general_figure_style.md gives absolute sizes (base 16, label 18, tick 14, legend 12 pt; axes 1.2 pt;
ticks 6/3 pt) without a canvas width; the FBOT paper scripts that use PlotHelper draw a single-column figure at
7.2-7.4 in and let LaTeX shrink it by about 0.46. Here each figure is drawn at its slot width, measured from aastex701
(\\columnwidth 242.27 pt = 3.352 in, \\textwidth 513.12 pt = 7.100 in), and every size-type rcParam is multiplied by
SCALE = 0.55, which is the same as drawing at 1/0.55 = 1.8 times the slot and shrinking. Printed sizes: axis labels
9.9 pt, text 8.8 pt, tick labels 7.7 pt, legend 6.6 pt (the legend size of the NPP proposal figures); axes 0.66 pt and
ticks 3.3/1.65 pt, as thin as the NPP figures (0.7 pt, 3.5/1.8 pt).

Colours. PAL (PlotHelper) is the base: LATENT points are PAL['G1'], grey context PAL['RET'] and PAL['pre']. Model
curves and the reference analysis take the red hues of the NPP proposal palette (fig_facilities.py C['gam'] and
C['xr']). Filled markers use a pastel tint of their hue with a darker edge, as the NPP bars do (alpha 0.45 face, full
hue edge).
"""
import csv
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]                       # repository root
sys.path.insert(0, str(HERE))
from plot_style import apply_style, PAL, save   # noqa: E402  (PlotHelper; imports matplotlib with the Agg backend)
import matplotlib.pyplot as plt  # noqa: E402

PT_PER_IN = 72.27                            # TeX points
COL_W = 242.26653 / PT_PER_IN                # aastex701 twocolumn \columnwidth (3.352 in)
TEXT_W = 513.11743 / PT_PER_IN               # aastex701 \textwidth (7.100 in)
SCALE = 0.55
OUTDIR = '../figures/v10'                    # save() writes relative to this folder
W_PAD = 0.01                                 # constrained-layout pad (in); savefig adds pad_inches on each side


def canvas(slot):
    """Figure width that gives a saved (bbox tight) width equal to the slot: the tight box keeps the constrained-layout
    content and adds savefig.pad_inches on each side."""
    return slot - 2 * float(plt.rcParams['savefig.pad_inches']) + 2 * W_PAD

# NPP proposal hues (fig_facilities.py, dict C) used where they fit a category
NPP = {'gam': '#b2182b', 'xr': '#ef8a62', 'opt': '#2166ac', 'pol': '#762a83', 'rad': '#4d9221', 'vhe': '#67001f'}
C_LATENT = PAL['G1']                         # LATENT measurements
C_MODEL = NPP['gam']                         # broken power law (profile fit and chi^2 comparator)
C_MODEL2 = NPP['xr']                         # second index of the broken power law in the T0 scan
C_REF = PAL['B1']                            # a reference analysis (Banerjee et al.)
C_GREY = PAL['RET']
C_LIGHT = PAL['pre']
SHADE = '0.90'                               # light shading for spans and bands (NPP: 0.90 at alpha 0.55)

_SIZE_KEYS = ['font.size', 'axes.labelsize', 'axes.titlesize', 'xtick.labelsize', 'ytick.labelsize',
              'legend.fontsize', 'axes.linewidth', 'lines.linewidth', 'lines.markersize', 'lines.markeredgewidth',
              'patch.linewidth', 'hatch.linewidth', 'axes.labelpad', 'errorbar.capsize',
              'xtick.major.size', 'xtick.minor.size', 'ytick.major.size', 'ytick.minor.size',
              'xtick.major.width', 'xtick.minor.width', 'ytick.major.width', 'ytick.minor.width',
              'xtick.major.pad', 'xtick.minor.pad', 'ytick.major.pad', 'ytick.minor.pad']


def setup():
    """apply_style() (PlotHelper), then the uniform print-size scaling and the STIX text face."""
    apply_style()
    rc = plt.rcParams
    base = float(rc['font.size'])
    for k in _SIZE_KEYS:
        v = rc[k]
        if isinstance(v, str):               # relative font size such as 'large': resolve against the base size
            from matplotlib.font_manager import font_scalings
            v = base * font_scalings[v]
        rc[k] = float(v) * SCALE
    rc['font.serif'] = ['STIXGeneral'] + [f for f in rc['font.serif'] if f != 'STIXGeneral']
    rc['pdf.fonttype'] = 42
    rc['legend.handletextpad'] = 0.5
    rc['legend.borderaxespad'] = 0.4


def pt(x):
    """A PlotHelper-scale size in points (as written in the style guide) converted to the printed size."""
    return x * SCALE


def tint(color, a=0.45):
    """Pastel tint: the colour at opacity a over white (the NPP bars use alpha 0.45 with a full-hue edge)."""
    from matplotlib.colors import to_rgb
    r = np.array(to_rgb(color))
    return tuple(a * r + (1 - a))


def savefig(fig, stem):
    save(fig, stem, outdir=OUTDIR)
    return HERE / OUTDIR / f'{stem}.pdf'


def xpos(t0, t1):
    """Copy of src/agenticlat/report.py _xpos: geometric mid of the window on a log axis, or half the window if it
    starts at the origin; returns (x, x - lower edge, upper edge - x)."""
    import math
    x = math.sqrt(t0 * t1) if t0 > 0 else 0.5 * t1
    lo = t0 if t0 > 0 else 0.5 * x
    return x, x - lo, t1 - x


# ------------------------------------------------------------------ value checks
# The figure scripts read the run products with astropy; the checks read them with the csv module (ECSV data lines)
# and json, so a check and the plot share no reader. Plotted values are read back from the matplotlib artists.

def read_ecsv_plain(path):
    """Rows of an ECSV table as dicts of str -> float/bool/str, parsed with the csv module (no astropy)."""
    lines = [ln for ln in Path(path).read_text().splitlines() if not ln.startswith('#')]
    rows = list(csv.reader(lines, delimiter=' ', quotechar='"', skipinitialspace=True))
    head, body = rows[0], rows[1:]

    def conv(s):
        if s in ('True', 'False'):
            return s == 'True'
        try:
            return float(s)
        except ValueError:
            return s
    return [dict(zip(head, [conv(s) for s in r])) for r in body if r]


def ecsv_meta(path, key):
    """A scalar from the YAML header of an ECSV file, read with a regular expression (no astropy)."""
    import re
    for ln in Path(path).read_text().splitlines():
        if not ln.startswith('#'):
            break
        m = re.search(r'\b' + re.escape(key) + r':\s*([^,}\]]+)', ln)
        if m:
            return float(m.group(1))
    raise KeyError(key)


def read_json(path):
    return json.loads(Path(path).read_text())


def errorbar_arrays(cont):
    """x, y and the drawn error-bar ends of an ErrorbarContainer: returns dict(x, y, xlo, xhi, ylo, yhi), where the
    ends are absolute coordinates of the drawn bars (nan where a bar is absent)."""
    line, _caps, cols = cont.lines
    out = {}
    if line is not None:
        out['x'] = np.asarray(line.get_xdata(), float)
        out['y'] = np.asarray(line.get_ydata(), float)
    for col in cols:
        seg = np.array(col.get_segments(), float)          # (n, 2, 2): [[x0, y0], [x1, y1]]
        if np.allclose(seg[:, 0, 1], seg[:, 1, 1]):          # horizontal bars: x errors
            out['xlo'], out['xhi'] = seg[:, :, 0].min(axis=1), seg[:, :, 0].max(axis=1)
            out.setdefault('y_from_bars', seg[:, 0, 1])
        else:                                                # vertical bars: y errors
            out['ylo'], out['yhi'] = seg[:, :, 1].min(axis=1), seg[:, :, 1].max(axis=1)
            out.setdefault('x_from_bars', seg[:, 0, 0])
    return out


def layout_check(ck, fig, pad_px=1.0):
    """Collision check without a vision pass: in every axes, no data marker, error-bar end or data-curve vertex may lie
    inside the legend or a text label, and no two of these boxes may overlap (display pixels at savefig dpi)."""
    from matplotlib.collections import LineCollection, PathCollection
    fig.set_dpi(plt.rcParams['savefig.dpi'])
    fig.canvas.draw()
    r = fig.canvas.get_renderer()
    for i, ax in enumerate(fig.axes):
        boxes = []
        if ax.get_legend() is not None:
            boxes.append(('legend', ax.get_legend().get_window_extent(r)))
        boxes += [(f'text "{t.get_text()[:24]}"', t.get_window_extent(r)) for t in ax.texts if t.get_text().strip()]
        pts = []
        for ln in ax.lines:
            if ln.get_transform() != ax.transData or not len(ln.get_xdata()):
                continue                       # axhline/axvline live in axes coordinates
            xy = np.c_[np.asarray(ln.get_xdata(), float), np.asarray(ln.get_ydata(), float)]
            pts.append(ax.transData.transform(xy[np.all(np.isfinite(xy), axis=1)]))
        for col in ax.collections:
            if isinstance(col, PathCollection) and len(col.get_offsets()):
                pts.append(ax.transData.transform(np.asarray(col.get_offsets(), float)))
            elif isinstance(col, LineCollection):
                for seg in col.get_segments():
                    seg = np.asarray(seg, float)
                    if len(seg) == 2:
                        seg = np.linspace(seg[0], seg[1], 9)
                    pts.append(ax.transData.transform(seg))
        P = np.vstack(pts) if pts else np.zeros((0, 2))
        abox = ax.get_window_extent(r)
        P = P[(P[:, 0] >= abox.x0) & (P[:, 0] <= abox.x1) & (P[:, 1] >= abox.y0) & (P[:, 1] <= abox.y1)]
        for name, bb in boxes:
            inside = np.sum((P[:, 0] > bb.x0 - pad_px) & (P[:, 0] < bb.x1 + pad_px) &
                            (P[:, 1] > bb.y0 - pad_px) & (P[:, 1] < bb.y1 + pad_px))
            ck.true(f'layout, axes {i}: {name} free of data ({inside} data vertices inside)', inside == 0)
        for j in range(len(boxes)):
            for k in range(j + 1, len(boxes)):
                ck.true(f'layout, axes {i}: {boxes[j][0]} and {boxes[k][0]} do not overlap',
                        not boxes[j][1].overlaps(boxes[k][1]))
        for name, bb in boxes:
            ck.true(f'layout, axes {i}: {name} inside its axes',
                    bb.x0 >= abox.x0 - 1 and bb.x1 <= abox.x1 + 1 and bb.y0 >= abox.y0 - 1 and bb.y1 <= abox.y1 + 1)
        fb = fig.bbox
        labs = [ax.xaxis.label, ax.yaxis.label, ax.title]
        for axis in (ax.xaxis, ax.yaxis):          # only the tick labels drawn, i.e. inside the view interval
            lo, hi = sorted(axis.get_view_interval())
            labs += [t for v, t in zip(axis.get_majorticklocs(), axis.get_majorticklabels())
                     if lo - 1e-9 * abs(hi - lo) <= v <= hi + 1e-9 * abs(hi - lo)]
        def outside(t):
            bb = t.get_window_extent(r)
            return bb.x0 < fb.x0 - 1 or bb.x1 > fb.x1 + 1 or bb.y0 < fb.y0 - 1 or bb.y1 > fb.y1 + 1
        out = [t.get_text() for t in labs if t.get_text() and t.get_visible() and outside(t)]
        ck.true(f'layout, axes {i}: axis and tick labels inside the figure{" (" + ", ".join(out) + ")" if out else ""}',
                not out)


class Check:
    """Collects comparisons of plotted values with run-product values; report() prints them and exits 1 on failure."""

    def __init__(self, name, rtol=1e-12):
        self.name, self.rtol, self.items, self.ok = name, rtol, [], True

    def count(self, what, n_plot, n_prod):
        good = int(n_plot) == int(n_prod)
        self.items.append(f"{'ok  ' if good else 'FAIL'} {what}: {n_plot} plotted, {n_prod} in the products")
        self.ok &= good

    def close(self, what, plotted, product, rtol=None):
        a, b = np.asarray(plotted, float), np.asarray(product, float)
        if a.shape != b.shape:
            self.items.append(f"FAIL {what}: shape {a.shape} plotted vs {b.shape} in the products")
            self.ok = False
            return
        both_nan = np.isnan(a) & np.isnan(b)
        with np.errstate(invalid='ignore', divide='ignore'):
            rel = np.where(both_nan, 0.0, np.abs(a - b) / np.maximum(np.abs(b), 1e-300))
        m = float(np.nanmax(rel)) if rel.size else 0.0
        good = bool(np.all(np.isfinite(rel))) and m <= (rtol if rtol is not None else self.rtol)
        self.items.append(f"{'ok  ' if good else 'FAIL'} {what}: {a.size} values, max relative difference {m:.1e}")
        self.ok &= good

    def true(self, what, cond):
        self.items.append(f"{'ok  ' if cond else 'FAIL'} {what}")
        self.ok &= bool(cond)

    def report(self):
        print(f"VALUE CHECK {self.name}: {'PASS' if self.ok else 'FAIL'}")
        for it in self.items:
            print('   ' + it)
        if not self.ok:
            sys.exit(1)

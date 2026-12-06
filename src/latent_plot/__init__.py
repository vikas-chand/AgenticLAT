"""latent_plot: the standard figure style for LATENT products outside the engine (PI, 6 Dec 2026).

plot_style.py is a byte copy of the PI's PlotHelper, ~/Desktop/Projects/FBOTs_LAT/paper/plot_style.py
(md5 31cd48d4874799d78605b6302e7b5cac), which implements the cross-project figure style guide
(~/Desktop/Projects/reference_general_figure_style.md). The same file drives the paper's figures
(paper/scripts/plot_style.py, via latent_figstyle.py). Colours follow the paper: LATENT measurements in PAL['G1'],
models in the NPP gamma red, references in PAL['B1'], secondary elements in PAL['RET'].

Use:
    from latent_plot import apply_style, save, PAL, C_LATENT, C_MODEL, C_REF, C_GREY
    apply_style()

The engine's own run figures (src/agenticlat/style.py) keep their style until v1.1: the engine code is bound by
code_sha256 to the paper runs of v1.0.0.
"""
from .plot_style import PAL, apply_style, save  # noqa: F401

NPP = {'gam': '#b2182b', 'xr': '#ef8a62', 'opt': '#2166ac', 'pol': '#762a83', 'rad': '#4d9221', 'vhe': '#67001f'}
C_LATENT = PAL['G1']     # LATENT measurements (as in the paper's figures)
C_MODEL = NPP['gam']     # fitted models
C_REF = PAL['B1']        # a reference or published analysis
C_GREY = PAL['RET']      # secondary elements

# The keys the event-report code uses, mapped to the paper's colours.
COLORS = dict(agent=C_LATENT, reference=C_REF, model=C_MODEL, ul=C_GREY)


def save_to(fig, path_stem, extensions=('png', 'pdf')):
    """Save a figure at an explicit path stem (PlotHelper's save() writes next to its own file), with the savefig
    settings apply_style() sets; returns the written paths."""
    import matplotlib.pyplot as plt
    out = []
    for ext in extensions:
        p = f'{path_stem}.{ext}'
        fig.savefig(p)
        out.append(p)
    plt.close(fig)
    return out

"""Figure style: serif + STIX, inward ticks on all four sides with minor ticks, semi-framed legends, 300 dpi.

Ported (values only) from the publication style module of an earlier by-hand LAT analysis
(plot_config.py, sha256 8be5b693db86...; apply_pub_style and save_fig), which follows the
group's cross-project figure style guide. Burst-specific helpers were not ported.
"""
import matplotlib

matplotlib.use('Agg')
import matplotlib.pyplot as plt  # noqa: E402

PUB = dict(font_size=16, label_size=18, tick_size=14, legend_size=12, dpi=300, tick_major=6, tick_minor=3)
COLORS = dict(agent='#1f4e9c', reference='#c0392b', ul='0.45')


def apply_pub_style():
    plt.rcParams.update({
        'font.family': 'serif', 'font.size': PUB['font_size'], 'mathtext.fontset': 'stix', 'text.usetex': False,
        'axes.labelsize': PUB['label_size'], 'axes.titlesize': PUB['label_size'], 'axes.linewidth': 1.2,
        'axes.grid': False, 'xtick.labelsize': PUB['tick_size'], 'ytick.labelsize': PUB['tick_size'],
        'xtick.direction': 'in', 'ytick.direction': 'in', 'xtick.top': True, 'ytick.right': True,
        'xtick.major.size': PUB['tick_major'], 'xtick.minor.size': PUB['tick_minor'],
        'ytick.major.size': PUB['tick_major'], 'ytick.minor.size': PUB['tick_minor'],
        'xtick.major.width': 1.2, 'xtick.minor.width': 0.8, 'ytick.major.width': 1.2, 'ytick.minor.width': 0.8,
        'xtick.minor.visible': True, 'ytick.minor.visible': True,
        'legend.fontsize': PUB['legend_size'], 'legend.frameon': True, 'legend.framealpha': 0.9,
        'legend.edgecolor': '0.6', 'legend.fancybox': False, 'legend.borderpad': 0.4,
        'legend.handlelength': 1.8, 'legend.labelspacing': 0.3,
        'savefig.dpi': PUB['dpi'], 'savefig.bbox': 'tight', 'savefig.pad_inches': 0.03,
        'figure.facecolor': 'white', 'savefig.facecolor': 'white',
    })


def save_fig(fig, path_stem, extensions=('png', 'pdf')):
    out = []
    for ext in extensions:
        p = f'{path_stem}.{ext}'
        fig.savefig(p, dpi=PUB['dpi'], bbox_inches='tight')
        out.append(p)
    plt.close(fig)
    return out

"""Shared figure style, and the two settings that make a figure reproducible.

The palette is a validated reference set: the categorical order is CVD-safe in
adjacent pairs, the sequential ramp is one hue running light to dark so that
near-zero recedes, and the chrome inks are deliberately recessive so the data
carries the figure. Do not re-order the categorical slots, because a figure
regenerated after a re-order changes colour without changing meaning.

TWO LINES BELOW ARE LOAD-BEARING, and both exist because of a real failure.

`mpl.use("Agg", force=True)` pins the backend before anything is drawn. An
interactive backend and Agg write BYTE-DIFFERENT PDFs from the same figure, so
without the pin it is whoever ran the stage, rather than the data, that decides
whether a regenerated figure matches the committed one.

`metadata={"CreationDate": None}` strips the timestamp matplotlib otherwise
embeds in every PDF. With the timestamp in place, `git status` is dirty after
every run even when nothing changed, which destroys the merge-checklist item
that says a clean tree proves the committed outputs match the code.
"""
from __future__ import annotations

import matplotlib as mpl
from matplotlib.colors import LinearSegmentedColormap

# Categorical slots, fixed order (blue, orange, aqua, yellow, magenta, green).
CATEGORICAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]

# Sequential blue ramp, light -> dark.
SEQ_STEPS = ["#cde2fb", "#b7d3f6", "#9ec5f4", "#86b6ef", "#6da7ec", "#5598e7",
             "#3987e5", "#2a78d6", "#256abf", "#1c5cab", "#184f95", "#104281",
             "#0d366b"]
SEQ_CMAP = LinearSegmentedColormap.from_list("seq_blue", SEQ_STEPS)

INK = "#0b0b0b"          # primary ink
INK_2 = "#52514e"        # secondary ink
MUTED = "#898781"        # axis and tick labels
GRID = "#e1e0d9"         # hairline gridlines
BASELINE = "#c3c2b7"     # axis lines
NODATA = "#f0efec"       # neutral no-data fill
ACCENT = CATEGORICAL[1]  # fit lines and emphasis

# The figure is drawn at exactly the width the manuscript sets for an exhibit,
# so \includegraphics never rescales it and the type inside a figure matches
# the type inside a table. Keep this equal to \widewidth in manuscript.tex.
WIDE_WIDTH_PT = 430.0
WIDE_WIDTH_IN = WIDE_WIDTH_PT / 72.27


def apply_rcparams() -> None:
    mpl.use("Agg", force=True)
    mpl.rcParams.update({
        "figure.dpi": 150,
        "savefig.dpi": 300,
        "font.size": 8.5,
        "font.family": "sans-serif",
        "text.color": INK,
        "axes.edgecolor": BASELINE,
        "axes.labelcolor": INK,
        "axes.labelsize": 8.5,
        "axes.titlesize": 9,
        "axes.titlecolor": INK,
        "axes.titlelocation": "left",
        "axes.grid": True,
        "grid.color": GRID,
        "grid.linewidth": 0.5,
        "xtick.color": MUTED,
        "ytick.color": MUTED,
        "xtick.labelsize": 7.5,
        "ytick.labelsize": 7.5,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
        "legend.fontsize": 7.5,
        "pdf.fonttype": 42,
    })


def save_pdf(fig, path) -> None:
    """Byte-stable PDF output: no embedded creation date."""
    fig.savefig(path, metadata={"CreationDate": None}, bbox_inches="tight")

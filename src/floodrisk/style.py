"""Consistent matplotlib styling for every figure in the project."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")           # headless: works on servers and in CI
import matplotlib.pyplot as plt  # noqa: E402

PALETTE = {
    "flood": "#c0392b",
    "no_flood": "#2c7fb8",
    "accent": "#f39c12",
    "neutral": "#5d6d7e",
    "good": "#27ae60",
}
CLASS_COLORS = [PALETTE["no_flood"], PALETTE["flood"]]
SEQ = "viridis"


def apply_style() -> None:
    plt.rcParams.update({
        "figure.dpi": 130,
        "savefig.dpi": 150,
        "savefig.bbox": "tight",
        "font.size": 10,
        "axes.titlesize": 12,
        "axes.titleweight": "bold",
        "axes.labelsize": 10,
        "axes.grid": True,
        "grid.alpha": 0.25,
        "grid.linestyle": "--",
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
    })


def save(fig, path, tight: bool = True) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    if tight:
        fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return str(path)

"""
Genera dos laminas compactas de metricas CQB con la nomenclatura oficial.

Salidas:
  output/metrics_sheet_1.png -> R_BE, R_CT
  output/metrics_sheet_2.png -> R_RE, R_CP, diagnosticos auxiliares
"""

from __future__ import annotations

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.gridspec as gridspec
import matplotlib.patches as patches
import matplotlib.pyplot as plt

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from utils.radar_axes import (  # noqa: E402
    DIAGNOSTIC_METRICS,
    RADAR_AXES,
)


FIG_BG = "#F8FAFC"
TEXT = "#172033"
MUTED = "#5B667A"
LINE = "#CBD5E1"
COLORS = {
    "exposure_balance": "#EF4444",
    "topological_complexity": "#3B82F6",
    "spatial_richness": "#8B5CF6",
    "corridor_coherence": "#0EA5E9",
    "diagnostics": "#F59E0B",
}


FORMULAS = {
    "exposure_balance": [
        r"$R_{BE} = S(E_{bal}; \mu_{BE}, \Delta_{BE})$",
        r"$E_{bal} = (funnel\_exp + LoS\_risk + room\_elongation) / 3$",
        "Premia exposicion moderada; centro y margen se calibran.",
    ],
    "topological_complexity": [
        r"$R_{CT} = clip(C_{top})$",
        r"$C_{top} = (\hat{D}_G + B_{max}) / 2$",
        "Resume profundidad y nodos intermedios relevantes.",
    ],
    "spatial_richness": [
        r"$R_{RE} = S(Q_{esp}; \mu_{RE}, \Delta_{RE})$",
        r"$Q_{esp} = min(h_{div}, v_{div})$",
        "Premia variedad controlada; centro y margen se calibran.",
    ],
    "corridor_coherence": [
        r"$R_{CP} = clip(C_{pas})$",
        r"$C_{pas} = coherent\_branches / |branches|$",
        "Mide si los ramales conectan con el tronco principal.",
    ],
}


def text(ax, x, y, value, size=10, color=TEXT, weight="normal", ha="center"):
    ax.text(
        x,
        y,
        value,
        fontsize=size,
        color=color,
        fontweight=weight,
        ha=ha,
        va="center",
        clip_on=True,
    )


def rect(ax, x, y, w, h, fc, ec=TEXT, lw=1.0):
    ax.add_patch(patches.Rectangle((x, y), w, h, facecolor=fc, edgecolor=ec, linewidth=lw))


def circle(ax, x, y, label, fc="white", ec=TEXT):
    ax.add_patch(patches.Circle((x, y), 0.28, facecolor=fc, edgecolor=ec, linewidth=1.2))
    text(ax, x, y, label, size=7, color=TEXT, weight="bold")


def setup_panel(ax, axis):
    color = COLORS[axis["key"]]
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    rect(ax, 0, 0, 10, 10, "white", color, 2.0)
    rect(ax, 0, 9.1, 10, 0.9, color, color, 0)
    text(ax, 0.9, 9.55, axis["symbol"], size=13, color="white", weight="bold")
    ax.plot([1.65, 1.65], [9.2, 9.9], color="white", linewidth=1.0, alpha=0.45)
    text(ax, 5.25, 9.67, axis["label"], size=11, color="white", weight="bold")
    text(ax, 5.25, 9.27, axis["source_metric"], size=7.4, color="white")
    text(ax, 9.15, 9.55, f"Eje {axis['index']}/4", size=7.4, color="white", weight="bold")

    rect(ax, 0.35, 6.9, 9.3, 2.0, "#F1F5F9", LINE, 0.8)
    formulas = FORMULAS[axis["key"]]
    text(ax, 0.65, 8.45, "Formula radar", size=7.5, color=color, weight="bold", ha="left")
    text(ax, 5.0, 8.05, formulas[0], size=10.0, color=TEXT)
    ax.plot([0.55, 9.45], [7.65, 7.65], color=LINE, linewidth=0.8)
    text(ax, 0.65, 7.35, "Base", size=7.5, color=MUTED, weight="bold", ha="left")
    text(ax, 5.0, 7.05, formulas[1], size=8.8, color=TEXT)
    text(ax, 5.0, 0.72, formulas[2], size=8.3, color=color, weight="bold")
    ax.plot([0.45, 9.55], [1.28, 1.28], color=LINE, linewidth=0.8)


def draw_exposure_balance(ax):
    color = COLORS["exposure_balance"]
    rect(ax, 1.0, 3.8, 1.35, 1.2, "#FFFFFF")
    rect(ax, 2.35, 4.25, 5.2, 0.32, "#CBD5E1", "#64748B")
    rect(ax, 7.55, 3.8, 1.35, 1.2, "#FFFFFF")
    ax.plot([2.35, 2.35], [4.28, 4.55], color="#059669", linewidth=4)
    ax.plot([7.55, 7.55], [4.28, 4.55], color="#059669", linewidth=4)
    ax.annotate("", xy=(7.4, 4.42), xytext=(2.5, 4.42), arrowprops=dict(arrowstyle="->", color=color, lw=1.5, linestyle="--"))
    text(ax, 5.0, 5.15, "LoS + puertas alineadas", size=8, color=color, weight="bold")
    text(ax, 5.0, 3.35, "centro tactico: exposicion moderada", size=8, color=MUTED)


def draw_topological_complexity(ax):
    color = COLORS["topological_complexity"]
    nodes = {
        "R1": (1.7, 4.35),
        "C1": (3.1, 4.35),
        "C*": (4.6, 4.35),
        "C2": (6.1, 4.35),
        "R4": (7.5, 4.35),
        "R2": (3.1, 5.45),
        "R5": (3.1, 3.25),
        "R3": (6.1, 5.45),
        "R7": (6.1, 3.25),
    }
    for a, b in [("R1", "C1"), ("C1", "C*"), ("C*", "C2"), ("C2", "R4"), ("C1", "R2"), ("C1", "R5"), ("C2", "R3"), ("C2", "R7")]:
        x0, y0 = nodes[a]
        x1, y1 = nodes[b]
        ax.plot([x0, x1], [y0, y1], color=LINE, linewidth=1.2)
    for name, (x, y) in nodes.items():
        circle(ax, x, y, name, fc="#DBEAFE" if name == "C*" else "white", ec=color if name == "C*" else TEXT)
    text(ax, 5.0, 2.75, "grafo = habitaciones + corredores + puertas", size=8, color=MUTED)


def draw_spatial_richness(ax):
    color = COLORS["spatial_richness"]
    for i in range(3):
        for j in range(2):
            rect(ax, 0.8 + i * 0.75, 3.25 + j * 0.8, 0.58, 0.58, "#FFFFFF", TEXT, 0.8)
    text(ax, 1.9, 2.75, "repetitivo", size=8, color=MUTED)
    for x, y, w, h in [(5.0, 3.2, 1.0, 0.65), (6.2, 3.4, 0.7, 0.9), (7.15, 3.05, 1.1, 1.25), (5.4, 4.35, 1.3, 0.7), (7.0, 4.6, 0.85, 0.55)]:
        rect(ax, x, y, w, h, "#FFFFFF", TEXT, 0.8)
    text(ax, 6.65, 2.75, "variado", size=8, color=color, weight="bold")
    text(ax, 5.0, 5.65, "$Q_{esp}=min(h_{div}, v_{div})$", size=12, color=color, weight="bold")


def draw_corridor_coherence(ax):
    color = COLORS["corridor_coherence"]
    rect(ax, 1.2, 4.25, 7.2, 0.48, "#64748B", "#64748B", 0)
    text(ax, 5.0, 4.48, "trunk", size=8, color="white", weight="bold")
    for x, y, ok in [(2.0, 4.73, True), (4.7, 3.05, True), (7.0, 5.05, False)]:
        rect(ax, x, y, 0.58, 1.25, "#BAE6FD" if ok else "#FEE2E2", color if ok else "#EF4444", 1.4)
        if not ok:
            ax.plot([x + 0.29, x + 0.29], [4.73, 5.05], color="#EF4444", linestyle=":", linewidth=1.6)
    text(ax, 5.0, 2.75, "coherente = toca el trunk", size=8, color=MUTED)


DRAWERS = {
    "exposure_balance": draw_exposure_balance,
    "topological_complexity": draw_topological_complexity,
    "spatial_richness": draw_spatial_richness,
    "corridor_coherence": draw_corridor_coherence,
}


def draw_axis_panel(ax, axis):
    setup_panel(ax, axis)
    DRAWERS[axis["key"]](ax)


def draw_diagnostics_panel(ax):
    color = COLORS["diagnostics"]
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")
    rect(ax, 0, 0, 10, 10, "white", color, 2.0)
    rect(ax, 0, 9.1, 10, 0.9, color, color, 0)
    text(ax, 1.05, 9.55, "AUX", size=13, color="white", weight="bold")
    ax.plot([1.85, 1.85], [9.2, 9.9], color="white", linewidth=1.0, alpha=0.45)
    text(ax, 5.4, 9.65, "Diagnosticos", size=11, color="white", weight="bold")
    text(ax, 5.4, 9.27, "no son ejes directos del radar", size=7.4, color="white")

    rect(ax, 0.65, 6.25, 8.7, 2.45, "#FFF7ED", "#FDBA74", 0.9)
    text(ax, 1.0, 8.25, "Se reportan para explicar el layout:", size=8.5, color=color, weight="bold", ha="left")
    y = 7.7
    for metric in DIAGNOSTIC_METRICS:
        text(ax, 1.05, y, f"- {metric}", size=8.4, color=TEXT, ha="left")
        y -= 0.38

    rect(ax, 1.0, 3.55, 2.0, 1.15, "#FFFFFF")
    rect(ax, 3.0, 4.05, 4.6, 0.35, "#CBD5E1", "#64748B")
    circle(ax, 2.0, 5.3, "C", fc="#FEF3C7", ec=color)
    circle(ax, 5.3, 5.3, "B", fc="#FEF3C7", ec=color)
    ax.plot([2.0, 5.3], [5.3, 5.3], color=color, linewidth=1.3)
    text(ax, 5.0, 2.45, "repair burden, ciclos y chokes ayudan a interpretar", size=8, color=MUTED)
    text(ax, 5.0, 1.95, "la causa de un resultado, sin cambiar los cuatro ejes", size=8, color=MUTED)
    text(ax, 5.0, 0.72, "Validacion C1..C8 se mantiene separada del radar", size=8.3, color=color, weight="bold")


def make_sheet(panels, title, filename):
    fig = plt.figure(figsize=(18, 7.4), facecolor=FIG_BG)
    gs = gridspec.GridSpec(
        1,
        len(panels),
        figure=fig,
        wspace=0.08,
        left=0.015,
        right=0.985,
        top=0.89,
        bottom=0.04,
    )
    for i, panel in enumerate(panels):
        ax = fig.add_subplot(gs[0, i])
        panel(ax)
    fig.suptitle(title, fontsize=14, fontweight="bold", y=0.965, color=TEXT)
    out = ROOT_DIR / "output" / filename
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=150, bbox_inches="tight", facecolor=FIG_BG)
    plt.close(fig)
    print(f"Guardado: {out.relative_to(ROOT_DIR)}")


if __name__ == "__main__":
    axes = list(RADAR_AXES)
    make_sheet(
        [lambda ax, axis=axis: draw_axis_panel(ax, axis) for axis in axes[:2]],
        "Metricas CQB - ejes oficiales del radar (1/2)",
        "metrics_sheet_1.png",
    )
    make_sheet(
        [
            lambda ax, axis=axes[2]: draw_axis_panel(ax, axis),
            lambda ax, axis=axes[3]: draw_axis_panel(ax, axis),
            draw_diagnostics_panel,
        ],
        "Metricas CQB - ejes oficiales y diagnosticos (2/2)",
        "metrics_sheet_2.png",
    )

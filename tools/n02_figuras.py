"""Figuras de N02 a partir de los resultados conservados.

Uso: python tools/n02_figuras.py --n02 output/navegabilidad_N02_20261209 --output DIR
"""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import ListedColormap

from tools import n02_navegabilidad as n02

METHODS = [("bsp_baseline", "Binary Space\nPartitioning", "#257de0"), ("partition_pack", "Partition-Pack", "#f47230"), ("shape_grammar", "Shape Grammar", "#00b894")]
TEXT, TEXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "serif", "font.size": 9, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT, "xtick.color": TEXT2,
                     "ytick.color": TEXT2, "axes.spines.top": False, "axes.spines.right": False, "pdf.fonttype": 42})


def example(n02_dir, out, case="bsp_baseline_2000", diameter=0.50, iso=12, name="fig_N02_espacio_configuraciones"):
    data = json.loads((n02_dir / "entradas" / case / "response.json").read_text(encoding="utf-8"))
    L = n02.Layout(data)
    adm = n02.admissible(L, diameter)
    img = np.zeros(L.free.shape)          # 0 obstáculo, 1 libre no admisible, 2 admisible
    img[L.free] = 1
    img[adm] = 2
    pair = n02.endpoint_rooms(L.rooms)
    a, b = n02.best_cell(L, adm, pair[0]), n02.best_cell(L, adm, pair[1])
    _, path = n02.astar(adm, a, b, L.g)
    fig, ax = plt.subplots(figsize=(4.6, 4.6))
    ax.imshow(img, origin="lower", extent=(L.x0, L.x0 + L.W, L.y0, L.y0 + L.H), interpolation="nearest",
              cmap=ListedColormap(["#3a3f44", "#f2f2f2", "#cce3fd"]), vmin=0, vmax=2)
    xs = [L.point(p)[0] for p in path]; ys = [L.point(p)[1] for p in path]
    ax.plot(xs, ys, color="#1757ac", lw=2, solid_capstyle="round")
    for p, lab in ((a, "inicio"), (b, "meta")):
        x, y = L.point(p)
        ax.plot(x, y, "o", ms=8, mfc="#1757ac", mec="white", mew=2)
        ax.annotate(lab, (x, y), xytext=(6, 6), textcoords="offset points", color=TEXT, fontsize=8)
    if iso is not None:  # habitación anidada que sólo alcanzan agentes pequeños
        r = L.rooms[iso]
        ax.add_patch(plt.Rectangle((float(r["x"]), float(r["y"])), float(r["w"]), float(r["h"]), fill=False, ec="#f47230", lw=1.8, ls=(0, (3, 2)), zorder=5))
    ax.set_xlabel("x (m)"); ax.set_ylabel("y (m)")
    ax.set_aspect("equal")
    handles = [plt.Rectangle((0, 0), 1, 1, fc=c, ec=TEXT2, lw=0.5) for c in ("#3a3f44", "#f2f2f2", "#cce3fd")]
    handles += [plt.Line2D([], [], color="#1757ac", lw=2)]
    labels = ["obstáculo (muro, hoja o exterior)", "libre, no admisible para el centro", f"admisible (diámetro {diameter:.2f} m)", "ruta A*"]
    if iso is not None:
        handles.append(plt.Rectangle((0, 0), 1, 1, fill=False, ec="#f47230", lw=1.8, ls=(0, (3, 2))))
        labels.append("habitación interior no alcanzable")
    ax.legend(handles, labels,
              loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=2, frameon=False, fontsize=7)
    fig.tight_layout()
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(out / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def results(n02_dir, out, results_dir=None):
    source = (results_dir or n02_dir / "resultados") / "resultados_por_plano.csv"
    with source.open(encoding="utf-8", newline="") as fh:
        rows = list(csv.DictReader(fh))
    main = [r for r in rows if not r["control"]]
    panels = [
        ("max_diameter_all_m", None, "Diámetro máximo para alcanzar\ntodas las habitaciones (m)"),
        ("tortuosity", "0.3", "Tortuosidad de la ruta\n(diámetro 0.30 m)"),
        ("doors_crossed", "0.3", "Vanos de puerta cruzados\n(diámetro 0.30 m)"),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(6.3, 2.6))
    rng = np.random.default_rng(1)
    for ax, (field, D, label) in zip(axes, panels):
        for i, (m, name, col) in enumerate(METHODS):
            sel = [r for r in main if r["algorithm"] == m and (D is None or float(r["diameter_m"]) == float(D))]
            if D is None:
                seen = {}
                for r in sel:
                    seen[r["case"]] = r
                sel = list(seen.values())
            v = np.array([float(r[field]) for r in sel if r[field] != ""])
            jitter = rng.uniform(-0.18, 0.18, len(v)) if field != "doors_crossed" else rng.uniform(-0.22, 0.22, len(v))
            ax.scatter(i + jitter, v, s=14, color=col, alpha=0.75, linewidths=0.6, edgecolors="white", zorder=3)
            med = np.median(v)
            ax.plot([i - 0.3, i + 0.3], [med, med], color=TEXT, lw=1.6, zorder=4)
        if field == "max_diameter_all_m":
            ax.axhline(0.813 - 2 * n02.MARGIN, color=TEXT2, lw=0.8, ls="--", zorder=2)
            ax.text(2.45, 0.753, "cota por ancho\nde puerta", fontsize=6.5, color=TEXT2, va="bottom", ha="right")
            ax.set_ylim(0.25, 0.82)
        ax.set_xticks(range(3), [n.replace("Binary Space\n", "Binary\nSpace\n").replace("Partition-Pack", "Partition-\nPack").replace("Shape Grammar", "Shape\nGrammar") for _, n, _ in METHODS], fontsize=7.5)
        ax.set_title(label, fontsize=8, color=TEXT, loc="left")
        ax.yaxis.grid(True, color=GRID, lw=0.6); ax.set_axisbelow(True)
        ax.set_xlim(-0.6, 2.6)
    fig.tight_layout(w_pad=1.6)
    fig.savefig(out / "fig_N02_resultados.pdf", bbox_inches="tight")
    fig.savefig(out / "fig_N02_resultados.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n02", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    ap.add_argument("--results", type=Path, help="Resultados de una revisión posterior; las entradas originales no se duplican.")
    a = ap.parse_args()
    a.output.mkdir(parents=True, exist_ok=True)
    example(a.n02, a.output)
    results(a.n02, a.output, a.results)

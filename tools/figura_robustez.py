"""Figura de validez técnica por tamaño de mapa (análisis posterior de robustez).

Uso: python -X utf8 tools/figura_robustez.py <tamanos_200_resumen.json> <salida_sin_extension>
"""
import json
import sys

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

COLORES = {"bsp_baseline": "#4C78A8", "partition_pack": "#59A14F", "shape_grammar": "#E15759"}
NOMBRES = {"bsp_baseline": "Binary Space Partitioning", "partition_pack": "Partition-Pack",
           "shape_grammar": "Shape Grammar"}
TINTA, TINTA2, REJILLA = "#253C45", "#5B6B73", "#E3E7EE"

plt.rcParams.update({
    "font.size": 11, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": REJILLA, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "pdf.fonttype": 42, "axes.edgecolor": TINTA2, "xtick.color": TINTA2, "ytick.color": TINTA2,
    "axes.labelcolor": TINTA,
})


def main(entrada, salida):
    datos = json.load(open(entrada, encoding="utf-8"))
    n = datos["semillas"][1] - datos["semillas"][0] + 1
    fig, ax = plt.subplots(figsize=(6.2, 2.3))
    for x in (50, 80):
        ax.axvline(x, color="#AEB6C1", lw=0.9, ls=(0, (3, 3)), zorder=0)
    ax.text(65, 104, "50 y 80 m: corrida oficial", ha="center", va="bottom", fontsize=9, color=TINTA2)
    for metodo in ("bsp_baseline", "partition_pack", "shape_grammar"):
        filas = sorted((t for t in datos["tasas"] if t["metodo"] == metodo), key=lambda t: t["tamano"])
        xs = [f["tamano"] for f in filas]
        ys = [100 * f["tasa"] for f in filas]
        lo = [100 * f["ic95"][0] for f in filas]
        hi = [100 * f["ic95"][1] for f in filas]
        c = COLORES[metodo]
        ax.fill_between(xs, lo, hi, color=c, alpha=0.14, lw=0)
        ax.plot(xs, ys, color=c, lw=2, solid_capstyle="round", zorder=3)
        ax.plot(xs, ys, "o", ms=5, color=c, mec="white", mew=1.2, zorder=4)
        ax.text(xs[-1] + 2, ys[-1], NOMBRES[metodo], va="center", fontsize=10, color=TINTA)
    ax.set_xlim(17, 158)
    ax.set_xticks([20, 30, 40, 50, 60, 70, 80, 90, 100, 120])
    ax.set_ylim(-3, 112)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_xlabel("Lado del mapa (m)")
    ax.set_ylabel(f"Planos válidos (%)\nde {n} semillas")
    for s in ("left", "bottom"):
        ax.spines[s].set_color(TINTA2)
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(f"{salida}.{ext}", dpi=220)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

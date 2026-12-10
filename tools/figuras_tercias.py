"""Figuras del Capítulo 4 agrupadas por tamaño de mapa (tercias Binary Space Partitioning, Partition-Pack, Shape Grammar).

Uso: python tools/figuras_tercias.py <per_seed_metrics_combined.csv> <carpeta_salida>
Lee sólo los 600 registros oficiales; no genera ni modifica datos.
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ALGOS = ["bsp_baseline", "partition_pack", "shape_grammar"]
LABELS = {"bsp_baseline": "Binary Space Partitioning", "partition_pack": "Partition-Pack", "shape_grammar": "Shape Grammar"}
COLORS = {"bsp_baseline": "#4C78A8", "partition_pack": "#59A14F", "shape_grammar": "#E15759"}
SIZES = [50.0, 80.0]
GAP = 1.0  # separación entre tercias

plt.rcParams.update({
    "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": "#E3E7EE", "grid.linewidth": 0.6, "axes.axisbelow": True,
})


def positions():
    """Posición x de cada (tamaño, algoritmo) y centro de cada tercia."""
    pos, centers = {}, {}
    x = 0.0
    for s in SIZES:
        xs = []
        for a in ALGOS:
            pos[(s, a)] = x
            xs.append(x)
            x += 1
        centers[s] = float(np.mean(xs))
        x += GAP
    return pos, centers


def axis_groups(ax, pos, centers):
    ax.set_xticks([pos[(s, a)] for s in SIZES for a in ALGOS])
    ax.set_xticklabels([LABELS[a].replace("-", "-\n", 1) if a == "partition_pack"
                        else LABELS[a].replace("Space ", "Space\n") if a == "bsp_baseline"
                        else LABELS[a].replace(" ", "\n")
                        for s in SIZES for a in ALGOS], fontsize=8)
    for s in SIZES:
        ax.annotate(f"{int(s)} m", xy=(centers[s], 0), xycoords=("data", "axes fraction"),
                    xytext=(0, -34), textcoords="offset points", ha="center", va="top",
                    fontsize=9.5, fontweight="bold")
    sep = (pos[(SIZES[0], ALGOS[-1])] + pos[(SIZES[1], ALGOS[0])]) / 2
    ax.axvline(sep, color="#B8C0CC", linewidth=0.8, linestyle=":")
    ax.grid(axis="x", visible=False)


def save(fig, out, name):
    fig.savefig(out / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(out / f"{name}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def validez(df, out):
    pos, centers = positions()
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    for s in SIZES:
        for a in ALGOS:
            g = df[(df.algorithm == a) & (df.map_size == s)]
            n = len(g)
            ok = g.valid_technical.sum() / n
            desc = ((g.valid_technical == 0) & (g.valid_structure == 0)).sum() / n
            otras = 1 - ok - desc
            x = pos[(s, a)]
            ax.bar(x, ok, 0.72, color="#59A14F", edgecolor="white", linewidth=0.8)
            ax.bar(x, desc, 0.72, bottom=ok, color="#F28E2B", edgecolor="white", linewidth=0.8)
            if otras > 1e-9:
                ax.bar(x, otras, 0.72, bottom=ok + desc, color="#E15759", edgecolor="white", linewidth=0.8)
            ax.text(x, ok / 2 if ok > 0.12 else ok + 0.03, f"{int(round(ok * n))}/{n}", ha="center",
                    va="center", fontsize=7.5, color="white" if ok > 0.12 else "#253C45")
    axis_groups(ax, pos, centers)
    ax.set_ylim(0, 1.0)
    ax.set_ylabel("Proporción de corridas")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in ("#59A14F", "#F28E2B")]
    ax.legend(handles, ["Técnicamente válida", "No válida: desconexión"],
              loc="upper center", bbox_to_anchor=(0.5, -0.30), ncol=2, frameon=False, fontsize=8)
    save(fig, out, "fig_4_02_validez_tecnica_tercias")


def boxes(df, out, col, name, ylabel, log=False):
    pos, centers = positions()
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    for s in SIZES:
        for a in ALGOS:
            v = df[(df.algorithm == a) & (df.map_size == s)][col].dropna().values
            bp = ax.boxplot(v, positions=[pos[(s, a)]], widths=0.6, patch_artist=True, showfliers=True,
                            medianprops=dict(color="#253C45", linewidth=1.4),
                            flierprops=dict(marker="o", markersize=2.5, markerfacecolor=COLORS[a],
                                            markeredgecolor="none", alpha=0.6))
            for b in bp["boxes"]:
                b.set_facecolor(COLORS[a]); b.set_alpha(0.75); b.set_edgecolor(COLORS[a])
    axis_groups(ax, pos, centers)
    if log:
        ax.set_yscale("log")
    ax.set_ylabel(ylabel)
    save(fig, out, name)


def ecdf(df, out):
    fig, axes = plt.subplots(1, 2, figsize=(7.4, 3.2), sharey=True)
    for ax, s in zip(axes, SIZES):
        for a in ALGOS:
            v = np.sort(df[(df.algorithm == a) & (df.map_size == s)].m_repair_burden.dropna().values)
            y = np.arange(1, len(v) + 1) / len(v)
            ax.step(np.r_[0, v], np.r_[0, y], where="post", color=COLORS[a], linewidth=1.6,
                    label=f"{LABELS[a]} (n={len(v)})")
        ax.set_title(f"{int(s)} m", fontweight="bold", fontsize=9.5)
        ax.set_xlabel("Carga de reparación")
        ax.set_ylim(0, 1.02)
    axes[0].set_ylabel("Proporción acumulada")
    h, l = axes[1].get_legend_handles_labels()  # leyenda debajo, sin tapar curvas
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=8)
    fig.subplots_adjust(bottom=0.27)
    save(fig, out, "fig_4_04_reparacion_ecdf_tercias")


def main(csv, outdir):
    out = Path(outdir); out.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(csv)
    assert len(df) == 600, len(df)
    validez(df, out)
    boxes(df, out, "e_branch_trunk_connection", "fig_4_03_coherencia_tercias", "Coherencia de corredores")
    ecdf(df, out)
    boxes(df, out, "generation_ms", "fig_A_01_tiempo_generacion_tercias", "Tiempo de generación (ms, escala log.)", log=True)
    inv = ((df.valid_technical == 0) & (df.valid_structure == 0)).sum()
    print("inválidas por desconexión:", inv, "de", int((df.valid_technical == 0).sum()))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

"""Figuras del Capítulo 4 con los nombres completos de las implementaciones.

Genera, sin modificar datos:
- fig_4_05_quality_lollipop: incumplimientos del perfil de calidad exploratoria
  (tesis/plot_data/quality_failure_plot.csv).
- fig_4_06_radar_secundario: perfil radial promedio por tamaño de mapa
  (registros oficiales, columnas radar_*).
- fig_4_07_criterios_multiples: calidad, controlabilidad y diversidad con sus
  intervalos (CRITERIOS_MULTIPLES_POSTERIOR.json de tools/criterios_multiples.py).

Uso:
  python tools/figuras_criterios.py <per_seed_metrics_combined.csv> <quality_failure_plot.csv> \
      <CRITERIOS_MULTIPLES_POSTERIOR.json> <carpeta_salida>
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ALGOS = ["bsp_baseline", "partition_pack", "shape_grammar"]
NOMBRES = {"bsp_baseline": "Binary Space Partitioning", "partition_pack": "Partition-Pack", "shape_grammar": "Shape Grammar"}
COLORES = {"bsp_baseline": "#4C78A8", "partition_pack": "#59A14F", "shape_grammar": "#E15759"}
TINTA, TINTA2, REJILLA = "#253C45", "#5B6B73", "#E3E7EE"
BANDERAS = {
    "quality_choke_ratio": "Proporción de cuellos",
    "quality_corridor_coherence": "Coherencia de corredores",
    "quality_funnel_exposure": "Exposición en embudo",
    "quality_los_risk": "Riesgo LOS",
    "quality_room_elongation": "Elongación de recintos",
    "quality_circulation": "Circulación",
    "quality_spatial_complexity": "Complejidad espacial",
}

plt.rcParams.update({
    "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": REJILLA, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "pdf.fonttype": 42,
})


def guardar(fig, out: Path, nombre: str) -> None:
    fig.savefig(out / f"{nombre}.pdf", bbox_inches="tight")
    fig.savefig(out / f"{nombre}.png", dpi=200, bbox_inches="tight")
    plt.close(fig)


def lollipop(csv: str, out: Path) -> None:
    df = pd.read_csv(csv).sort_values(["failed_count", "group"], ascending=[True, True])
    etiquetas = [f"{BANDERAS.get(r.metric, r.metric)}\n{NOMBRES[r.algorithm]} {int(r.map_size)} m" for r in df.itertuples()]
    y = np.arange(len(df))
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.hlines(y, 0, df["failed_count"], color="#8A94A6", linewidth=1.3)
    ax.scatter(df["failed_count"], y, s=58, color=[COLORES[a] for a in df.algorithm], edgecolor="#273142", linewidth=0.5, zorder=3)
    ax.set_yticks(y, etiquetas, fontsize=8)
    ax.set_xlabel("Semillas incumplidas")
    ax.set_xlim(0, max(30, int(df["failed_count"].max()) + 3))
    ax.set_title("Incumplimientos del perfil de calidad exploratoria", fontsize=10)
    ax.grid(axis="y", visible=False)
    guardar(fig, out, "fig_4_05_quality_lollipop")


def radar(csv: str, out: Path) -> None:
    df = pd.read_csv(csv)
    ejes = [("radar_topological_complexity", "Balance\ntopológico"),
            ("radar_exposure_balance", "Balance de\nexposición"),
            ("radar_corridor_coherence", "Conexión\nramal–troncal"),
            ("radar_spatial_richness", "Diversidad de\nalineaciones")]
    ang = np.linspace(0, 2 * math.pi, len(ejes), endpoint=False).tolist()
    fig, axes = plt.subplots(1, 2, figsize=(7.8, 3.8), subplot_kw={"polar": True})
    for ax, tam in zip(axes, (50.0, 80.0)):
        ax.set_theta_zero_location("N"); ax.set_theta_direction(-1)
        for a in ALGOS:
            g = df[(df.algorithm == a) & (df.map_size == tam)]
            v = [g[c].mean() for c, _ in ejes]
            ax.plot(ang + ang[:1], v + v[:1], color=COLORES[a], linewidth=1.6, label=NOMBRES[a])
            ax.fill(ang + ang[:1], v + v[:1], color=COLORES[a], alpha=0.06)
        ax.set_ylim(0, 1)
        ax.set_xticks(ang, [e for _, e in ejes], fontsize=8)
        ax.tick_params(axis="x", pad=8)
        for label, alignment in zip(ax.get_xticklabels(), ("center", "left", "center", "right")):
            label.set_horizontalalignment(alignment)
        ax.set_yticks([0.25, 0.5, 0.75, 1.0], ["0.25", "0.50", "0.75", "1.00"], fontsize=7)
        ax.set_rlabel_position(45)
        ax.set_title(f"{int(tam)} m", fontsize=11, pad=16)
        ax.grid(color="#D9DEE7")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.04))
    fig.subplots_adjust(wspace=1.20, bottom=0.18)
    guardar(fig, out, "fig_4_06_radar_secundario")


def criterios(js: str, out: Path) -> None:
    r = json.loads(Path(js).read_text(encoding="utf-8"))
    G = r["grupos"]
    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.4))
    paneles = [
        (axes[0, 0], "calidad", "Calidad: proporción técnicamente válida", (0, 1.05)),
        (axes[0, 1], "controlabilidad", "Controlabilidad: cumple el perfil espacial", (0, 1.05)),
        (axes[1, 0], "diversidad_metricas_validos", "Diversidad en métricas (salidas válidas)", None),
    ]
    desp = {"bsp_baseline": -0.22, "partition_pack": 0.0, "shape_grammar": 0.22}
    for ax, clave, titulo, lim in paneles:
        for a in ALGOS:
            for i, tam in enumerate((50, 80)):
                d = G[f"{a}@{tam}"][clave]
                v = d["p"] if "p" in d else d["valor"]
                lo, hi = d["ic95"]
                x = i + desp[a]
                ax.plot([x, x], [lo, hi], color=COLORES[a], linewidth=2, solid_capstyle="round")
                ax.plot(x, v, "o", ms=7, color=COLORES[a], mec="white", mew=1.5, zorder=3)
        ax.set_xticks([0, 1], ["50 m", "80 m"], fontweight="bold")
        ax.set_xlim(-0.55, 1.55)
        if lim:
            ax.set_ylim(*lim)
        ax.set_title(titulo, fontsize=9, loc="left", color=TINTA)
        ax.grid(axis="x", visible=False)
    ax = axes[1, 1]
    D = r["diversidad_geometrica_20m"]
    for i, a in enumerate(ALGOS):
        lo, hi = D[a]["ic95"]
        ax.plot([i, i], [lo, hi], color=COLORES[a], linewidth=2, solid_capstyle="round")
        ax.plot(i, D[a]["valor"], "o", ms=7, color=COLORES[a], mec="white", mew=1.5, zorder=3)
    ax.set_xticks(range(3), ["Binary Space\nPartitioning", "Partition-\nPack", "Shape\nGrammar"], fontsize=8)
    ax.set_xlim(-0.6, 2.6)
    ax.set_title("Diversidad geométrica, planos de 20 m", fontsize=9, loc="left", color=TINTA)
    ax.grid(axis="x", visible=False)
    handles = [plt.Line2D([], [], color=COLORES[a], marker="o", lw=2, ms=7, mec="white") for a in ALGOS]
    fig.legend(handles, [NOMBRES[a] for a in ALGOS], loc="lower center", ncol=3, frameon=False, bbox_to_anchor=(0.5, -0.02))
    fig.tight_layout(rect=(0, 0.05, 1, 1), h_pad=1.6, w_pad=2.0)
    guardar(fig, out, "fig_4_07_criterios_multiples")


def main(csv: str, calidad: str, js: str, salida: str) -> None:
    out = Path(salida); out.mkdir(parents=True, exist_ok=True)
    lollipop(calidad, out)
    radar(csv, out)
    criterios(js, out)
    print(out)


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])

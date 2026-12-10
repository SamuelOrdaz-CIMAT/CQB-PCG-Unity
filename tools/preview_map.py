"""
Genera y muestra un mapa CQB con los 3 algoritmos lado a lado.

Uso:
    python tools/preview_map.py [--seed N] [--algo bsp|partition_pack|shape_grammar|all]

Por defecto genera los 3 algoritmos con seed aleatorio y los guarda en output/.
"""
import argparse
import random
import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.gridspec as gridspec

import config as cfg
import generators.bsp as bsp_gen
from generators.partition_pack import generate_partition_structure
from generators.shape_grammar import generate_grammar_structure
from utils.exporter import enrich_and_dedupe_doors
from utils.layout_spec import LayoutSpec
from utils.metrics_core import calculate_metrics
from utils.tactical_chokepoints import ChokePointAnalyzer
from utils.tactical_visibility import VisibilityCalculator, LosRiskCalculator

import matplotlib.patches as patches
import matplotlib.colors as mcolors


# ── Helpers ───────────────────────────────────────────────────────────────────

def run_generator(name: str, seed: int):
    random.seed(seed)
    t0 = time.perf_counter()
    if name == "partition_pack":
        leaves, corridors, adj = generate_partition_structure()
    elif name == "shape_grammar":
        leaves, corridors, adj = generate_grammar_structure()
    else:
        root, leaves = bsp_gen.generate_structure_with_root()
        corridors = bsp_gen.collect_corridors(root)
        adj = bsp_gen.collect_adjacent_leaf_pairs(root)

    rooms, doors, stats = bsp_gen.generate_tactical_elements(leaves, corridors, adj)
    doors, _ = enrich_and_dedupe_doors(doors, rooms, corridors, float(cfg.DOOR_WIDTH))
    elapsed = (time.perf_counter() - t0) * 1000
    return rooms, corridors, doors, stats, elapsed


def get_overlays(rooms, corridors, doors):
    """Calcula choke_ids, exposure por habitación y LoS por corredor."""
    spec = LayoutSpec.from_config()
    metrics = calculate_metrics(rooms, corridors, doors, spec)

    # Choke nodes
    choke_ids = set()
    try:
        analyzer = ChokePointAnalyzer(rooms, corridors, doors)
        choke_ids = analyzer.find_choke_nodes()
    except Exception:
        pass

    # Visibilidad / dead space por room
    exposure_levels = {}
    corridor_risk_levels = {}
    funnel_pairs = []
    try:
        vis = VisibilityCalculator(rooms, corridors, doors, float(cfg.DOOR_WIDTH))
        for room in rooms:
            rid = room.get("id")
            dsi = vis.compute_dead_space_index(room)
            if dsi > 0:
                exposure_levels[rid] = dsi

        los_calc = LosRiskCalculator(rooms, corridors, doors, float(cfg.DOOR_WIDTH))
        for i, corridor in enumerate(corridors):
            risk = los_calc.compute_corridor_los_risk(corridor)
            corridor_risk_levels[i] = risk

        funnel_pairs = vis.find_funnel_pairs(doors)
    except Exception:
        pass

    return choke_ids, exposure_levels, corridor_risk_levels, funnel_pairs, metrics


def draw_map(ax, rooms, corridors, doors, choke_ids, exposure_levels,
             corridor_risk_levels, funnel_pairs, title, metrics, map_size):
    """Dibuja un mapa completo en el Axes dado."""
    BG_COLOR = "#b8b8b8"
    ax.add_patch(patches.Rectangle((0, 0), map_size, map_size, facecolor=BG_COLOR, zorder=0))

    funnel_door_indices = {idx for pair in funnel_pairs for idx in pair}

    room_cmap = mcolors.LinearSegmentedColormap.from_list(
        "ds", ["#ffffff", "#fef3c7", "#fbbf24", "#f59e0b"])
    max_exp = max(exposure_levels.values(), default=0.0)

    def exp_color(v):
        scale = max(0.04, max_exp)
        return mcolors.to_hex(room_cmap(min(1.0, v / scale))) if v > 0 else "white"

    # Corridors
    for i, c in enumerate(corridors or []):
        is_trunk = c.get("type") == "trunk"
        is_choke = f"C:{i}" in choke_ids
        fc = "#fecaca" if is_choke else ("#6b7280" if is_trunk else "#9aa0a6")
        ec = "#dc2626" if is_choke else "none"
        ax.add_patch(patches.Rectangle(
            (c["x"], c["y"]), c["w"], c["h"],
            facecolor=fc, edgecolor=ec, linewidth=2 if is_choke else 0, zorder=1))

        risk = float(corridor_risk_levels.get(i, 0.0))
        if risk >= 0.999:
            cx_m = c["x"] + c["w"] / 2
            cy_m = c["y"] + c["h"] / 2
            if c["w"] >= c["h"]:
                ax.plot([c["x"] + 0.5, c["x"] + c["w"] - 0.5], [cy_m, cy_m],
                        color="#dc2626", lw=2 + 4 * min(1.0, risk), alpha=0.8,
                        solid_capstyle="round", zorder=3)
            else:
                ax.plot([cx_m, cx_m], [c["y"] + 0.5, c["y"] + c["h"] - 0.5],
                        color="#dc2626", lw=2 + 4 * min(1.0, risk), alpha=0.8,
                        solid_capstyle="round", zorder=3)

    # Rooms
    for room in rooms or []:
        rid = room.get("id")
        is_dominant = room.get("room_type") == "dominant" or room.get("type") == "dominant"
        is_nested = room.get("nested", False)
        is_choke = rid in choke_ids or f"R:{rid}" in choke_ids
        exp = exposure_levels.get(rid, 0.0)

        if is_choke:
            fc = "#fecaca"
        elif is_dominant:
            fc = "#fef08a"
        elif exp > 0:
            fc = exp_color(exp)
        elif is_nested:
            fc = "#bae6fd"
        else:
            fc = "white"

        ec = "#dc2626" if is_choke else "black"
        lw = 3 if is_choke else 1.5
        ax.add_patch(patches.Rectangle(
            (room["x"], room["y"]), room["w"], room["h"],
            facecolor=fc, edgecolor=ec, linewidth=lw, zorder=2))

        label = ""
        if is_dominant:
            label += "MAIN\n"
        label += f"{room['w']:.1f}×{room['h']:.1f}"
        ax.text(room["x"] + room["w"] / 2, room["y"] + room["h"] / 2, label,
                ha="center", va="center", fontsize=5.5,
                fontweight="bold" if is_dominant else "normal", color="black", zorder=3)

    # Fatal funnel overlays
    for idx, door in enumerate(doors or []):
        if idx not in funnel_door_indices:
            continue
        d = 2.0
        if door.get("axis") == "x":
            ax.add_patch(patches.Polygon(
                [[door["x"], door["y"]], [door["x"] - d, door["y"] + 0.9],
                 [door["x"] + d, door["y"] + 0.9]], color="#a855f7", alpha=0.18, zorder=1))
            ax.add_patch(patches.Polygon(
                [[door["x"], door["y"]], [door["x"] - d, door["y"] - 0.9],
                 [door["x"] + d, door["y"] - 0.9]], color="#a855f7", alpha=0.18, zorder=1))
        else:
            ax.add_patch(patches.Polygon(
                [[door["x"], door["y"]], [door["x"] - 0.9, door["y"] - d],
                 [door["x"] - 0.9, door["y"] + d]], color="#a855f7", alpha=0.18, zorder=1))
            ax.add_patch(patches.Polygon(
                [[door["x"], door["y"]], [door["x"] + 0.9, door["y"] - d],
                 [door["x"] + 0.9, door["y"] + d]], color="#a855f7", alpha=0.18, zorder=1))

    for i, j in funnel_pairs:
        if i < len(doors) and j < len(doors):
            d1, d2 = doors[i], doors[j]
            ax.plot([d1["x"], d2["x"]], [d1["y"], d2["y"]],
                    color="#dc2626", lw=1.2, ls="--", alpha=0.7, zorder=5)

    # Doors
    color_by_type = {"normal": "#059669", "forced": "#d97706",
                     "interior": "#0369a1", "repair": "#7c3aed", "loop": "#dc2626"}
    for door in doors or []:
        color = color_by_type.get(door.get("type", "normal"), "#059669")
        dw = float(cfg.DOOR_WIDTH) / 2
        if door.get("axis") == "x":
            ax.plot([door["x"] - dw, door["x"] + dw], [door["y"], door["y"]],
                    color=color, lw=3.5, zorder=4)
        else:
            ax.plot([door["x"], door["x"]], [door["y"] - dw, door["y"] + dw],
                    color=color, lw=3.5, zorder=4)

    # Métricas en el panel
    if metrics:
        txt = (f"Combat: {metrics.get('m_combat_exposure', 0):.3f}\n"
               f"Topo:   {metrics.get('m_topological_complexity', 0):.3f}\n"
               f"Spatial:{metrics.get('m_spatial_complexity', 0):.3f}\n"
               f"Choke:  {metrics.get('m_choke_pressure', 0):.3f}\n"
               f"Repair: {metrics.get('m_repair_burden', 0):.3f}\n"
               f"Coher:  {metrics.get('e_corridor_coherence', 0):.3f}")
        ax.text(0.01, 0.01, txt, transform=ax.transAxes,
                fontsize=6, va="bottom", ha="left", family="monospace",
                bbox=dict(facecolor="white", edgecolor="#cbd5e1",
                          boxstyle="round,pad=0.4", alpha=0.85))

    ax.set_xlim(0, map_size)
    ax.set_ylim(0, map_size)
    ax.set_aspect("equal")
    ax.set_title(title, fontsize=10, fontweight="bold", pad=6)
    ax.tick_params(labelsize=6)


# ── Main ──────────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Preview de mapas CQB")
    parser.add_argument("--seed", type=int, default=None, help="Semilla (default: aleatoria)")
    parser.add_argument("--algo", type=str, default="all",
                        choices=["bsp_baseline", "partition_pack", "shape_grammar", "all"],
                        help="Algoritmo a mostrar")
    parser.add_argument("--save", action="store_true", help="Guardar PNG en output/")
    args = parser.parse_args()

    seed = args.seed if args.seed is not None else random.randint(0, 99999)
    print(f"Semilla: {seed}")

    algos = (["bsp_baseline", "partition_pack", "shape_grammar"]
             if args.algo == "all" else [args.algo])

    labels = {
        "bsp_baseline": "BSP Baseline",
        "partition_pack": "Partition-Pack",
        "shape_grammar": "Shape Grammar ✓",
    }

    n = len(algos)
    fig = plt.figure(figsize=(7 * n, 8))
    fig.patch.set_facecolor("#F0F2F5")

    if n == 1:
        axes = [fig.add_subplot(1, 1, 1)]
    else:
        gs = gridspec.GridSpec(1, n, figure=fig, wspace=0.06)
        axes = [fig.add_subplot(gs[0, i]) for i in range(n)]

    for ax, algo in zip(axes, algos):
        print(f"Generando {algo}...")
        rooms, corridors, doors, stats, elapsed = run_generator(algo, seed)
        choke_ids, exposure_levels, corridor_risk_levels, funnel_pairs, metrics = \
            get_overlays(rooms, corridors, doors)

        title = (f"{labels[algo]}\n"
                 f"{len(rooms)} cuartos · {len(corridors)} pasillos · "
                 f"{len(doors)} puertas  ({elapsed:.0f}ms)")
        draw_map(ax, rooms, corridors, doors, choke_ids, exposure_levels,
                 corridor_risk_levels, funnel_pairs, title, metrics, cfg.MAP_SIZE)

    # Leyenda global
    legend_elements = [
        mpatches.Patch(facecolor="#fef08a", edgecolor="black", label="Habitación principal"),
        mpatches.Patch(facecolor="white", edgecolor="black", label="Habitación normal"),
        mpatches.Patch(facecolor="#bae6fd", edgecolor="black", label="Nested / servicio"),
        mpatches.Patch(facecolor="#fecaca", edgecolor="#dc2626", lw=2, label="CHOKE"),
        mpatches.Patch(facecolor="#f59e0b", label="Dead space"),
        mpatches.Patch(facecolor="#6b7280", label="Pasillo troncal"),
        mpatches.Patch(facecolor="#9aa0a6", label="Pasillo secundario"),
        plt.Line2D([0], [0], color="#059669", lw=3, label="Puerta normal"),
        plt.Line2D([0], [0], color="#d97706", lw=3, label="Puerta forzada"),
        plt.Line2D([0], [0], color="#7c3aed", lw=3, label="Puerta repair"),
        plt.Line2D([0], [0], color="#dc2626", lw=2, label="LoS alto"),
        mpatches.Patch(facecolor="#a855f7", alpha=0.3, label="Fatal funnel"),
    ]
    fig.legend(handles=legend_elements, loc="lower center",
               ncol=6, fontsize=7.5, framealpha=0.9,
               bbox_to_anchor=(0.5, -0.01))

    fig.suptitle(f"Mapas CQB generados  —  seed {seed}  —  {cfg.MAP_SIZE}×{cfg.MAP_SIZE}m",
                 fontsize=13, fontweight="bold", y=1.01)

    plt.tight_layout()

    if args.save:
        out = Path("output") / f"preview_{seed}.png"
        out.parent.mkdir(exist_ok=True)
        plt.savefig(out, dpi=150, bbox_inches="tight")
        print(f"Guardado: {out}")

    plt.show()


if __name__ == "__main__":
    main()

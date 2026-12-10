"""Prepare missing thesis figures requested for PRISM integration.

The script collects real Unity captures already present in the repository and
generates explanatory figures that can be derived from code/data. It also writes
an inventory that separates available figures from captures that still require a
new Unity screenshot.
"""

from __future__ import annotations

import json
import math
import random
import shutil
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import matplotlib.patches as patches
import numpy as np

REPO_ROOT = Path(__file__).resolve().parents[2]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from api.service import apply_map_size, build_generation_control, generate_cqb_plan
from generators import bsp as bsp_gen
from generators.partition_pack import generate_partition_structure
from generators.shape_grammar import generate_grammar_structure
from utils.exporter import enrich_and_dedupe_doors
from utils.funnel_events import build_funnel_events
from utils.layout_spec import LayoutSpec
from utils.metrics_core import calculate_metrics
from utils.renderer import render_map
from utils.tactical_chokepoints import ChokePointAnalyzer
from utils.tactical_visibility import VisibilityCalculator


OUT_ROOT = REPO_ROOT / "tesis" / "figuras_faltantes"
UNITY_SRC = OUT_ROOT / "01_capturas_unity_reales"


COLORS = {
    "room": "#FFFFFF",
    "room_edge": "#273142",
    "dominant": "#FDE68A",
    "nested": "#BAE6FD",
    "trunk": "#6B7280",
    "branch": "#9AA0A6",
    "door": "#059669",
    "repair": "#7C3AED",
    "accent": "#E15759",
    "green": "#59A14F",
    "blue": "#4C78A8",
    "amber": "#F28E2B",
}


def ensure_dirs() -> dict[str, Path]:
    paths = {
        "unity": OUT_ROOT / "01_capturas_unity_reales",
        "generated": OUT_ROOT / "02_generadas_desde_codigo",
        "pending": OUT_ROOT / "03_pendientes",
        "data": OUT_ROOT / "datos",
    }
    for path in paths.values():
        path.mkdir(parents=True, exist_ok=True)
    return paths


def save(fig: plt.Figure, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path.with_suffix(".pdf"), bbox_inches="tight")
    fig.savefig(path.with_suffix(".png"), bbox_inches="tight", dpi=220)
    plt.close(fig)


def style_axes(ax: plt.Axes, map_size: float | None = None) -> None:
    ax.set_aspect("equal", adjustable="box")
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(True, color="#D9DEE7", linewidth=0.7)
    if map_size is not None:
        ax.set_xlim(0, map_size)
        ax.set_ylim(0, map_size)
    ax.tick_params(labelsize=7)


def rect(ax: plt.Axes, obj: Any, face: str, edge: str = "#273142", lw: float = 1.2, alpha: float = 1.0) -> None:
    ax.add_patch(
        patches.Rectangle(
            (obj["x"] if isinstance(obj, dict) else obj.x, obj["y"] if isinstance(obj, dict) else obj.y),
            obj["w"] if isinstance(obj, dict) else obj.w,
            obj["h"] if isinstance(obj, dict) else obj.h,
            facecolor=face,
            edgecolor=edge,
            linewidth=lw,
            alpha=alpha,
        )
    )


def copy_unity_captures(paths: dict[str, Path]) -> list[dict[str, str]]:
    copied = []
    filenames = [
        "fig_5_unity_escenario_y_plano_referencia.jpeg",
        "fig_5_unity_puerta_interactiva.jpeg",
        "fig_5_unity_radar_overlay_disponible.jpeg",
    ]
    for dst_name in filenames:
        src = UNITY_SRC / dst_name
        if src.is_file():
            dst = paths["unity"] / dst_name
            if src.resolve() != dst.resolve():
                shutil.copy2(src, dst)
            copied.append({"status": "conservada", "file": dst.relative_to(OUT_ROOT).as_posix(), "source": src.relative_to(REPO_ROOT).as_posix()})
    return copied


def partition_pack_sequence(paths: dict[str, Path]) -> dict[str, str]:
    random.seed(42)
    spec = LayoutSpec.from_config()
    apply_map_size(spec, 50)
    leaves, corridors, pairs = generate_partition_structure(spec)
    rooms, raw_doors, _stats = bsp_gen.generate_tactical_elements(leaves, corridors, pairs, spec=spec)
    doors, _removed = enrich_and_dedupe_doors(raw_doors, rooms, corridors, spec.geometric.door_width)

    fig, axes = plt.subplots(1, 4, figsize=(13.4, 3.6))
    titles = [
        "1. Lienzo",
        "2. Particiones / strips",
        "3. Empaquetamiento",
        "4. Puertas y postproceso",
    ]
    for ax, title in zip(axes, titles):
        ax.add_patch(patches.Rectangle((0, 0), 50, 50, facecolor="#F3F4F6", edgecolor="#111827", linewidth=1.2))
        ax.set_title(title, fontsize=10, fontweight="bold")
        style_axes(ax, 50)

    for c in corridors:
        rect(axes[1], c, COLORS["trunk"] if c.get("type") == "trunk" else COLORS["branch"], edge="none", alpha=0.9)
    for leaf in leaves:
        rect(axes[2], leaf, COLORS["room"], lw=0.9)
    for c in corridors:
        rect(axes[2], c, COLORS["trunk"] if c.get("type") == "trunk" else COLORS["branch"], edge="none", alpha=0.9)

    for room in rooms:
        face = COLORS["dominant"] if room.get("room_type") == "dominant" else (COLORS["nested"] if room.get("nested") else COLORS["room"])
        rect(axes[3], room, face, lw=1.0)
    for c in corridors:
        rect(axes[3], c, COLORS["trunk"] if c.get("type") == "trunk" else COLORS["branch"], edge="none", alpha=0.9)
    for door in doors:
        dw = spec.geometric.door_width / 2
        color = COLORS["repair"] if door.get("type") == "repair" else COLORS["door"]
        if door.get("axis") == "x":
            axes[3].plot([door["x"] - dw, door["x"] + dw], [door["y"], door["y"]], color=color, lw=2.4)
        else:
            axes[3].plot([door["x"], door["x"]], [door["y"] - dw, door["y"] + dw], color=color, lw=2.4)

    fig.suptitle("Secuencia conceptual de Partition-Pack", fontsize=12, fontweight="bold")
    save(fig, paths["generated"] / "fig_3_partition_pack_sequence")
    return {"status": "generada", "file": "02_generadas_desde_codigo/fig_3_partition_pack_sequence.pdf"}


def before_after_postprocess(paths: dict[str, Path]) -> dict[str, str]:
    random.seed(77)
    spec = LayoutSpec.from_config()
    apply_map_size(spec, 50)
    leaves, corridors, pairs = generate_partition_structure(spec)
    rooms, raw_doors, stats = bsp_gen.generate_tactical_elements(leaves, corridors, pairs, spec=spec)
    doors, removed = enrich_and_dedupe_doors(raw_doors, rooms, corridors, spec.geometric.door_width)

    fig, axes = plt.subplots(1, 2, figsize=(9.8, 4.4))
    for ax, title in zip(axes, ("Geometría cruda", "Postproceso táctico")):
        ax.add_patch(patches.Rectangle((0, 0), 50, 50, facecolor="#F3F4F6", edgecolor="#111827", linewidth=1.2))
        ax.set_title(title, fontsize=10, fontweight="bold")
        style_axes(ax, 50)

    for leaf in leaves:
        rect(axes[0], leaf, "#FFFFFF", lw=0.8)
    for c in corridors:
        rect(axes[0], c, COLORS["trunk"] if c.get("type") == "trunk" else COLORS["branch"], edge="none", alpha=0.9)

    for room in rooms:
        face = COLORS["dominant"] if room.get("room_type") == "dominant" else (COLORS["nested"] if room.get("nested") else COLORS["room"])
        rect(axes[1], room, face, lw=1.0)
    for c in corridors:
        rect(axes[1], c, COLORS["trunk"] if c.get("type") == "trunk" else COLORS["branch"], edge="none", alpha=0.9)
    for door in doors:
        dw = spec.geometric.door_width / 2
        color = COLORS["repair"] if door.get("type") == "repair" else COLORS["door"]
        if door.get("axis") == "x":
            axes[1].plot([door["x"] - dw, door["x"] + dw], [door["y"], door["y"]], color=color, lw=2.7)
        else:
            axes[1].plot([door["x"], door["x"]], [door["y"] - dw, door["y"] + dw], color=color, lw=2.7)
    axes[1].text(
        0.02,
        0.02,
        f"Puertas crudas: {len(raw_doors)}\nPuertas finales: {len(doors)}\nDuplicadas removidas: {removed}",
        transform=axes[1].transAxes,
        fontsize=7,
        va="bottom",
        bbox={"facecolor": "white", "edgecolor": "#CBD5E1", "alpha": 0.9},
    )
    fig.suptitle("Antes/después del postproceso común", fontsize=12, fontweight="bold")
    save(fig, paths["generated"] / "fig_3_before_after_postprocess")
    return {"status": "generada", "file": "02_generadas_desde_codigo/fig_3_before_after_postprocess.pdf"}


def isovista_vga(paths: dict[str, Path]) -> dict[str, str]:
    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.2))
    rooms = [
        {"x": 1, "y": 1, "w": 4, "h": 3},
        {"x": 6, "y": 1, "w": 4, "h": 3},
        {"x": 1, "y": 5, "w": 4, "h": 3},
        {"x": 6, "y": 5, "w": 4, "h": 3},
    ]
    corridors = [{"x": 5, "y": 1, "w": 1, "h": 7}, {"x": 1, "y": 4, "w": 9, "h": 1}]
    observer = np.array([5.5, 4.5])
    visible_poly = np.array([[5.5, 4.5], [1.0, 4.0], [1.0, 5.0], [5.0, 8.0], [6.0, 8.0], [10.0, 5.0], [10.0, 4.0], [6.0, 1.0], [5.0, 1.0]])

    ax = axes[0]
    ax.add_patch(patches.Rectangle((0, 0), 11, 9, facecolor="#F3F4F6", edgecolor="#111827"))
    for room in rooms:
        rect(ax, room, "#FFFFFF")
    for c in corridors:
        rect(ax, c, "#9AA0A6", edge="none")
    ax.add_patch(patches.Polygon(visible_poly, closed=True, facecolor="#FDE68A", edgecolor="#F59E0B", alpha=0.55))
    ax.scatter([observer[0]], [observer[1]], s=70, color="#E15759", edgecolor="white", zorder=5)
    ax.set_title("Isovista desde punto de observación", fontsize=10, fontweight="bold")
    style_axes(ax, 11)
    ax.set_ylim(0, 9)

    ax = axes[1]
    ax.add_patch(patches.Rectangle((0, 0), 11, 9, facecolor="#F3F4F6", edgecolor="#111827"))
    xs = np.arange(1.5, 10.0, 1.0)
    ys = np.arange(1.5, 8.0, 1.0)
    points = []
    for x in xs:
        for y in ys:
            in_room = any(r["x"] <= x <= r["x"] + r["w"] and r["y"] <= y <= r["y"] + r["h"] for r in rooms)
            in_corr = any(c["x"] <= x <= c["x"] + c["w"] and c["y"] <= y <= c["y"] + c["h"] for c in corridors)
            if in_room or in_corr:
                points.append((x, y))
    for i, p in enumerate(points):
        for q in points[i + 1 :]:
            if abs(p[0] - q[0]) <= 1.5 and abs(p[1] - q[1]) <= 1.5:
                ax.plot([p[0], q[0]], [p[1], q[1]], color="#94A3B8", lw=0.35, alpha=0.65)
    ax.scatter([p[0] for p in points], [p[1] for p in points], s=20, color="#4C78A8", zorder=4)
    ax.scatter([observer[0]], [observer[1]], s=70, color="#E15759", edgecolor="white", zorder=5)
    ax.set_title("Grafo de visibilidad discretizado (VGA)", fontsize=10, fontweight="bold")
    style_axes(ax, 11)
    ax.set_ylim(0, 9)
    fig.suptitle("Isovista y grafo de visibilidad", fontsize=12, fontweight="bold")
    save(fig, paths["generated"] / "fig_2_isovista_vga")
    return {"status": "generada", "file": "02_generadas_desde_codigo/fig_2_isovista_vga.pdf"}


def paradigm_map(paths: dict[str, Path]) -> dict[str, str]:
    fig, ax = plt.subplots(figsize=(9.4, 4.8))
    ax.axis("off")
    cols = [0.16, 0.50, 0.84]
    titles = ["BSP", "Partition-Pack", "Shape Grammar"]
    subtitles = ["Top-down\ncortes recursivos", "Bottom-up\npartición + empaque", "Reglas\nproducción iterativa"]
    colors = [COLORS["blue"], COLORS["green"], COLORS["accent"]]
    for x, title, subtitle, color in zip(cols, titles, subtitles, colors):
        ax.add_patch(patches.FancyBboxPatch((x - 0.13, 0.60), 0.26, 0.22, boxstyle="round,pad=0.02", facecolor=color, edgecolor="#111827", alpha=0.92))
        ax.text(x, 0.71, title, ha="center", va="center", fontsize=12, fontweight="bold", color="white")
        ax.text(x, 0.49, subtitle, ha="center", va="center", fontsize=10)
        ax.add_patch(patches.Rectangle((x - 0.10, 0.18), 0.20, 0.18, facecolor="#F3F4F6", edgecolor="#111827"))
    for x in cols:
        ax.annotate("", xy=(x, 0.37), xytext=(x, 0.58), arrowprops={"arrowstyle": "->", "lw": 1.5, "color": "#374151"})
    ax.text(0.50, 0.05, "Salida común: habitaciones, pasillos, puertas y métricas evaluables", ha="center", fontsize=10, fontweight="bold")
    ax.set_title("Mapa comparativo de paradigmas de generación", fontsize=13, fontweight="bold")
    save(fig, paths["generated"] / "fig_2_paradigms_comparative_map")
    return {"status": "generada", "file": "02_generadas_desde_codigo/fig_2_paradigms_comparative_map.pdf"}


def metric_families(paths: dict[str, Path]) -> dict[str, str]:
    fig, ax = plt.subplots(figsize=(9.8, 5.2))
    ax.axis("off")
    families = [
        ("Visibilidad", "m_longitudinal_visibility_proxy\nm_geometric_exposure_index"),
        ("Topología", "m_topological_composite_index\nm_cycle_complexity"),
        ("Espacial", "m_alignment_diversity\ne_useful_area_ratio"),
        ("Coherencia", "e_branch_trunk_connection"),
        ("Cuellos", "structure_choke_ratio\nm_choke_pressure"),
        ("Calidad", "valid_technical\nmeets_layout_profile\nquality profile"),
    ]
    positions = [(0.18, 0.70), (0.50, 0.70), (0.82, 0.70), (0.18, 0.35), (0.50, 0.35), (0.82, 0.35)]
    colors = ["#DBEAFE", "#DCFCE7", "#FEF3C7", "#EDE9FE", "#FFE4E6", "#E0F2FE"]
    for (title, body), (x, y), color in zip(families, positions, colors):
        ax.add_patch(patches.FancyBboxPatch((x - 0.13, y - 0.10), 0.26, 0.20, boxstyle="round,pad=0.018", facecolor=color, edgecolor="#334155"))
        ax.text(x, y + 0.045, title, ha="center", va="center", fontsize=10, fontweight="bold")
        ax.text(x, y - 0.035, body, ha="center", va="center", fontsize=7.5, family="monospace")
    ax.add_patch(patches.FancyBboxPatch((0.31, 0.08), 0.38, 0.12, boxstyle="round,pad=0.018", facecolor="#F5F3FF", edgecolor="#7C3AED", linewidth=1.4))
    ax.text(0.50, 0.14, "Diagnóstico auxiliar: m_repair_burden\nNo define por sí solo la calidad del generador", ha="center", va="center", fontsize=9)
    ax.set_title("Seis familias de métricas y diagnóstico auxiliar", fontsize=13, fontweight="bold")
    save(fig, paths["generated"] / "fig_4_metric_families_diagram")
    return {"status": "generada", "file": "02_generadas_desde_codigo/fig_4_metric_families_diagram.pdf"}


def contribution_map(paths: dict[str, Path]) -> dict[str, str]:
    fig, ax = plt.subplots(figsize=(10.2, 3.8))
    ax.axis("off")
    nodes = [
        ("Problema", "Entrenamiento CQB\nrequiere escenarios\ncontrolados"),
        ("Generación", "BSP\nPartition-Pack\nShape Grammar"),
        ("Evaluación", "Contrato 3.0\nmétricas + validez\n600 corridas"),
        ("API-Unity", "Servicio Flask\nescenario 20x20\nvisualización Unity"),
    ]
    xs = [0.12, 0.37, 0.63, 0.88]
    for x, (title, body) in zip(xs, nodes):
        ax.add_patch(patches.FancyBboxPatch((x - 0.105, 0.38), 0.21, 0.34, boxstyle="round,pad=0.02", facecolor="#F8FAFC", edgecolor="#334155", linewidth=1.3))
        ax.text(x, 0.64, title, ha="center", va="center", fontsize=11, fontweight="bold")
        ax.text(x, 0.50, body, ha="center", va="center", fontsize=8.5)
    for a, b in zip(xs[:-1], xs[1:]):
        ax.annotate("", xy=(b - 0.12, 0.55), xytext=(a + 0.12, 0.55), arrowprops={"arrowstyle": "->", "lw": 1.8, "color": "#E15759"})
    ax.text(0.50, 0.18, "Contribución: pipeline reproducible de generación, evaluación y despliegue interactivo", ha="center", fontsize=10, fontweight="bold")
    ax.set_title("Mapa general de contribuciones de la tesis", fontsize=13, fontweight="bold")
    save(fig, paths["generated"] / "fig_1_contribution_map")
    return {"status": "generada", "file": "02_generadas_desde_codigo/fig_1_contribution_map.pdf"}


def api_20m_cross(paths: dict[str, Path]) -> dict[str, Any]:
    spec = LayoutSpec.from_config()
    apply_map_size(spec, 20)
    control = build_generation_control(
        scenario="fatal_funnel",
        target_funnels=1,
        funnel_kind="cross",
        difficulty="novice",
    )
    work_dir = paths["data"] / "api_20m_cross_seed1027"
    work_dir.mkdir(parents=True, exist_ok=True)
    plan = generate_cqb_plan(
        seed=1027,
        spec=spec,
        strict=False,
        max_retries=120,
        min_score=0.0,
        include_image=True,
        image_dir=work_dir,
        generation_control=control,
    )
    plan_path = work_dir / "api_20m_cross_seed1027_plan.json"
    plan_path.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    image_path = REPO_ROOT / plan["reference_image"]["path"]
    final_png = paths["generated"] / "fig_5_api_20m_cross_seed1027.png"
    shutil.copy2(image_path, final_png)

    fig, ax = plt.subplots(figsize=(5.5, 2.4))
    ax.axis("off")
    stats = plan["stats"]
    scenario = stats["scenario_report"]
    lines = [
        "Distribución API aceptada 20 x 20 m",
        f"Semilla base: {stats['base_seed']}",
        f"Semilla aceptada: {stats['seed']}",
        f"Intentos: {stats['attempts']}",
        f"Evento cross: {scenario.get('actual_funnels')}/{scenario.get('target_funnels')}",
        f"Resultado: accepted={stats['accepted']}",
    ]
    ax.add_patch(patches.FancyBboxPatch((0.02, 0.08), 0.96, 0.82, boxstyle="round,pad=0.02", facecolor="#F8FAFC", edgecolor="#334155"))
    ax.text(0.06, 0.80, lines[0], fontsize=12, fontweight="bold", va="center")
    ax.text(0.06, 0.56, "\n".join(lines[1:]), fontsize=10, va="center", family="monospace")
    save(fig, paths["generated"] / "fig_5_api_20m_cross_seed1027_metadata")
    return {
        "status": "generada",
        "file": "02_generadas_desde_codigo/fig_5_api_20m_cross_seed1027.png",
        "metadata_figure": "02_generadas_desde_codigo/fig_5_api_20m_cross_seed1027_metadata.pdf",
        "plan_json": "datos/api_20m_cross_seed1027/api_20m_cross_seed1027_plan.json",
        "accepted": str(stats["accepted"]),
        "seed": str(stats["seed"]),
        "attempts": str(stats["attempts"]),
    }


def render_comparative_samples(paths: dict[str, Path]) -> dict[str, str]:
    random.seed(123)
    spec = LayoutSpec.from_config()
    apply_map_size(spec, 50)
    generators = [
        ("BSP", lambda: (lambda root_leaves: (root_leaves[1], bsp_gen.collect_corridors(root_leaves[0]), bsp_gen.collect_adjacent_leaf_pairs(root_leaves[0])))(bsp_gen.generate_structure_with_root(spec))),
        ("Partition-Pack", lambda: generate_partition_structure(spec)),
        ("Shape Grammar", lambda: generate_grammar_structure(spec)),
    ]
    fig, axes = plt.subplots(1, 3, figsize=(11.6, 3.9))
    for ax, (title, fn) in zip(axes, generators):
        leaves, corridors, pairs = fn()
        rooms, raw_doors, _stats = bsp_gen.generate_tactical_elements(leaves, corridors, pairs, spec=spec)
        doors, _ = enrich_and_dedupe_doors(raw_doors, rooms, corridors, spec.geometric.door_width)
        ax.add_patch(patches.Rectangle((0, 0), 50, 50, facecolor="#F3F4F6", edgecolor="#111827", linewidth=1.1))
        for room in rooms:
            face = COLORS["dominant"] if room.get("room_type") == "dominant" else (COLORS["nested"] if room.get("nested") else COLORS["room"])
            rect(ax, room, face, lw=0.8)
        for c in corridors:
            rect(ax, c, COLORS["trunk"] if c.get("type") == "trunk" else COLORS["branch"], edge="none", alpha=0.9)
        for door in doors[:80]:
            dw = spec.geometric.door_width / 2
            if door.get("axis") == "x":
                ax.plot([door["x"] - dw, door["x"] + dw], [door["y"], door["y"]], color=COLORS["door"], lw=1.7)
            else:
                ax.plot([door["x"], door["x"]], [door["y"] - dw, door["y"] + dw], color=COLORS["door"], lw=1.7)
        ax.set_title(title, fontsize=10, fontweight="bold")
        style_axes(ax, 50)
    fig.suptitle("Comparación visual de paradigmas sobre una escala común", fontsize=12, fontweight="bold")
    save(fig, paths["generated"] / "fig_2_paradigms_layout_samples")
    return {"status": "generada", "file": "02_generadas_desde_codigo/fig_2_paradigms_layout_samples.pdf"}


def write_inventory(paths: dict[str, Path], items: list[dict[str, Any]]) -> None:
    pending = [
        {
            "status": "pendiente",
            "item": "Captura real de regeneración",
            "motivo": "No hay screenshot inequívoco del momento posterior a presionar Nuevo mapa/Reiniciar; solo hay interfaz con esos botones visibles.",
            "recomendacion": "Tomar una captura antes/después o una captura con el HUD mostrando nueva semilla tras pulsar Nuevo mapa.",
        }
    ]
    inventory = {
        "root": OUT_ROOT.relative_to(REPO_ROOT).as_posix(),
        "available_or_generated": items,
        "pending": pending,
        "prism_destination_suggestion": "figures/figuras_faltantes_tesis/",
    }
    (OUT_ROOT / "INVENTARIO_PRISM.md").write_text(render_inventory_markdown(inventory), encoding="utf-8")
    (OUT_ROOT / "inventario_figuras.json").write_text(json.dumps(inventory, indent=2, ensure_ascii=False), encoding="utf-8")


def render_inventory_markdown(inventory: dict[str, Any]) -> str:
    lines = [
        "# Inventario de figuras faltantes para PRISM",
        "",
        f"Carpeta raiz: `{inventory['root']}`",
        "",
        "## Disponibles o generadas",
        "",
    ]
    for item in inventory["available_or_generated"]:
        file_value = item.get("file", "")
        status = item.get("status", "")
        extra = ", ".join(f"{k}={v}" for k, v in item.items() if k not in {"file", "status"})
        lines.append(f"- `{file_value}`: {status}" + (f" ({extra})" if extra else ""))
    lines.extend(["", "## Pendientes reales", ""])
    for item in inventory["pending"]:
        lines.append(f"- {item['item']}: {item['motivo']} Recomendación: {item['recomendacion']}")
    lines.extend([
        "",
        "## Instruccion breve para PRISM",
        "",
        "```text",
        "Copia tesis/figuras_faltantes a figures/figuras_faltantes_tesis/.",
        "Usa los PDF generados para diagramas y los JPEG/PNG reales para capturas de Unity.",
        "No presentes la captura de regeneración como completada: aún falta una captura real inequívoca del antes/después o del HUD con nueva semilla.",
        "Para el caso API 20 x 20 m, cita semilla 1027, intentos 1, accepted=True y evento cross 1/1.",
        "```",
        "",
    ])
    return "\n".join(lines)


def main() -> None:
    paths = ensure_dirs()
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
    items: list[dict[str, Any]] = []
    items.extend(copy_unity_captures(paths))
    items.append(contribution_map(paths))
    items.append(paradigm_map(paths))
    items.append(render_comparative_samples(paths))
    items.append(isovista_vga(paths))
    items.append(partition_pack_sequence(paths))
    items.append(before_after_postprocess(paths))
    items.append(metric_families(paths))
    items.append(api_20m_cross(paths))
    write_inventory(paths, items)
    print(f"Prepared missing figures under: {OUT_ROOT.resolve()}")


if __name__ == "__main__":
    main()

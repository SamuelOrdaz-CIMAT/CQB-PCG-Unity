import os

import matplotlib

matplotlib.use("Agg")

import matplotlib.patches as patches
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors

import config as cfg


def render_map(
    rooms,
    corridors,
    doors,
    choke_ids=None,
    exposure_levels=None,
    push_points=None,
    title="Mapa Tactico CQB Parametrizado",
    save_path="output/plano_tactico.png",
    show=False,
    funnel_pairs=None,
    funnel_events=None,
    corridor_risk_levels=None,
    combat_components=None,
    legend_mode="full",
    show_dead_space=True,
    map_size=None,
):
    """Renderiza un layout con overlays tacticos auditables.

    - choke_ids acepta nodos tipo "R:12" o "C:4".
    - exposure_levels es un dict {room_id: score}, usado como heatmap local.
    - show_dead_space permite ocultar el heatmap/labels DS en samples de presentacion.
    - funnel_pairs contiene pares de indices de puertas que forman funnel real.
    - corridor_risk_levels es un dict {corridor_index: score LoS}.
    - combat_components resume funnel, LoS, dead space y combat exposure.
    """
    if map_size is None:
        map_size = cfg.MAP_SIZE

    fig, ax = plt.subplots(figsize=(12, 11))
    ax.add_patch(
        patches.Rectangle((0, 0), map_size, map_size, facecolor="#b8b8b8")
    )

    choke_ids = set(choke_ids or [])
    funnel_pairs = list(funnel_pairs or [])
    funnel_events = list(funnel_events or [])
    funnel_door_indices = {idx for pair in funnel_pairs for idx in pair}
    exposure_levels = exposure_levels or {}
    visual_exposure_levels = exposure_levels if show_dead_space else {}
    corridor_risk_levels = corridor_risk_levels or {}
    max_room_exposure = max(visual_exposure_levels.values(), default=0.0)

    room_exposure_cmap = mcolors.LinearSegmentedColormap.from_list(
        "room_exposure", ["#ffffff", "#fef3c7", "#fbbf24", "#f59e0b"]
    )

    def room_exposure_color(value):
        if value <= 0.0:
            return "white"
        # Samples have low absolute dead-space values. The relative scale keeps
        # the visual cue legible while the numeric label preserves the real value.
        scale = max(0.04, max_room_exposure)
        relative = min(1.0, value / scale)
        return mcolors.to_hex(room_exposure_cmap(relative))

    def los_color(value):
        if value >= 0.35:
            return "#dc2626"
        if value >= 0.18:
            return "#f97316"
        return "#f59e0b"

    # Corridors
    for i, corridor in enumerate(corridors or []):
        is_trunk = corridor.get("type") == "trunk"
        is_choke = f"C:{i}" in choke_ids

        face_color = "#fecaca" if is_choke else ("#6b7280" if is_trunk else "#9aa0a6")
        edge_color = "#dc2626" if is_choke else "none"
        line_width = 2 if is_choke else 0

        ax.add_patch(
            patches.Rectangle(
                (corridor["x"], corridor["y"]),
                corridor["w"],
                corridor["h"],
                facecolor=face_color,
                edgecolor=edge_color,
                linewidth=line_width,
                zorder=1,
            )
        )

        risk = float(corridor_risk_levels.get(i, 0.0))
        if risk >= 0.999:
            cx1, cy1 = corridor["x"], corridor["y"]
            cx2, cy2 = corridor["x"] + corridor["w"], corridor["y"] + corridor["h"]
            if corridor["w"] >= corridor["h"]:
                x_values = [cx1 + 0.5, cx2 - 0.5]
                y_values = [corridor["y"] + corridor["h"] / 2] * 2
            else:
                x_values = [corridor["x"] + corridor["w"] / 2] * 2
                y_values = [cy1 + 0.5, cy2 - 0.5]
            ax.plot(
                x_values,
                y_values,
                color=los_color(risk),
                linewidth=1.5 + 5.0 * min(1.0, risk),
                alpha=0.82,
                solid_capstyle="round",
                zorder=3,
            )
            ax.text(
                corridor["x"] + corridor["w"] / 2,
                corridor["y"] + corridor["h"] / 2,
                f"LoS {risk:.2f}",
                ha="center",
                va="center",
                fontsize=5.5,
                fontweight="bold",
                color="#7f1d1d",
                bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.65, "pad": 1},
                zorder=6,
            )
        if is_choke:
            ax.text(
                corridor["x"] + corridor["w"] / 2,
                corridor["y"] + corridor["h"] / 2,
                "[CHOKE]",
                ha="center",
                va="center",
                fontsize=6,
                fontweight="bold",
                color="#dc2626",
                alpha=0.9,
                zorder=3,
            )

    # Rooms
    for room in rooms or []:
        rid = room.get("id")
        is_dominant = room.get("room_type") == "dominant" or room.get("type") == "dominant"
        is_service = room.get("nested", False)
        is_choke = rid in choke_ids or f"R:{rid}" in choke_ids
        exposure = visual_exposure_levels.get(rid, 0.0)

        if is_choke:
            face_color = "#fecaca"
        elif is_dominant:
            face_color = "#fef08a"
        elif exposure > 0.0:
            face_color = room_exposure_color(exposure)
        elif is_service:
            face_color = "#bae6fd"
        else:
            face_color = "white"

        edge_color = "#dc2626" if is_choke else "black"
        line_width = 3 if is_choke else 2

        ax.add_patch(
            patches.Rectangle(
                (room["x"], room["y"]),
                room["w"],
                room["h"],
                facecolor=face_color,
                edgecolor=edge_color,
                linewidth=line_width,
                zorder=2,
            )
        )

        label = ""
        if is_dominant:
            label += "MAIN\n"
        if is_choke:
            label += "[CHOKE]\n"
        label += f"{room['w']:.1f}x{room['h']:.1f}m"
        if exposure >= 0.02:
            label += f"\nDS {exposure:.2f}"

        ax.text(
            room["x"] + room["w"] / 2,
            room["y"] + room["h"] / 2,
            label,
            ha="center",
            va="center",
            fontsize=7,
            fontweight="bold" if (is_dominant or is_choke) else "normal",
            color="black",
            alpha=0.9,
            zorder=3,
        )

        # Optional furniture overlay.
        for furniture in room.get("furniture", []) or []:
            try:
                fx = room["x"] + float(furniture.get("local_x", 0))
                fy = room["y"] + float(furniture.get("local_y", 0))
                fw = float(furniture.get("width", 1))
                fh = float(furniture.get("height", 1))
                ax.add_patch(
                    patches.Rectangle(
                        (fx, fy),
                        fw,
                        fh,
                        facecolor="#8b5a2b",
                        edgecolor="black",
                        linewidth=1,
                        zorder=4,
                        alpha=0.85,
                    )
                )
                ax.text(
                    fx + fw / 2,
                    fy + fh / 2,
                    furniture.get("name", "obj")[:5],
                    ha="center",
                    va="center",
                    fontsize=4,
                    color="white",
                    zorder=5,
                    fontweight="bold",
                )
            except Exception:
                pass

    color_by_type = {
        "normal": "#059669",
        "forced": "#d97706",
        "interior": "#0369a1",
        "repair": "#7c3aed",
        "loop": "#dc2626",
    }

    # Verified fatal-funnel areas only.
    for idx, door in enumerate(doors or []):
        if idx not in funnel_door_indices:
            continue
        funnel_color = "#a855f7"
        funnel_depth = 2.0

        if door.get("axis") == "x":
            f_up = [
                [door["x"], door["y"]],
                [door["x"] - funnel_depth, door["y"] + 0.9],
                [door["x"] + funnel_depth, door["y"] + 0.9],
            ]
            f_dn = [
                [door["x"], door["y"]],
                [door["x"] - funnel_depth, door["y"] - 0.9],
                [door["x"] + funnel_depth, door["y"] - 0.9],
            ]
            ax.add_patch(patches.Polygon(f_up, color=funnel_color, alpha=0.20, zorder=1))
            ax.add_patch(patches.Polygon(f_dn, color=funnel_color, alpha=0.20, zorder=1))
        else:
            f_lt = [
                [door["x"], door["y"]],
                [door["x"] - 0.9, door["y"] - funnel_depth],
                [door["x"] - 0.9, door["y"] + funnel_depth],
            ]
            f_rt = [
                [door["x"], door["y"]],
                [door["x"] + 0.9, door["y"] - funnel_depth],
                [door["x"] + 0.9, door["y"] + funnel_depth],
            ]
            ax.add_patch(patches.Polygon(f_lt, color=funnel_color, alpha=0.20, zorder=1))
            ax.add_patch(patches.Polygon(f_rt, color=funnel_color, alpha=0.20, zorder=1))

    # LoS segments for verified funnel pairs.
    for i, j in funnel_pairs:
        if i >= len(doors or []) or j >= len(doors or []):
            continue
        d1, d2 = doors[i], doors[j]
        ax.plot(
            [d1["x"], d2["x"]],
            [d1["y"], d2["y"]],
            color="#dc2626",
            linewidth=1.4,
            linestyle="--",
            alpha=0.75,
            zorder=5,
        )

    # Curated fatal-funnel events used by Unity scenarios.
    primary_funnel = next((e for e in funnel_events if e.get("primary")), None)
    visible_funnels = [primary_funnel] if primary_funnel else [
        e for e in funnel_events if e.get("pertinent")
    ][:1]
    for event in visible_funnels:
        try:
            tx = float(event.get("tx", 0.0))
            ty = float(event.get("ty", 0.0))
            if event.get("on_enfilade") and "enf_x1" in event and "enf_x2" in event:
                x1 = float(event.get("enf_x1", tx))
                y1 = float(event.get("enf_y1", ty))
                x2 = float(event.get("enf_x2", tx))
                y2 = float(event.get("enf_y2", ty))
            else:
                x1, y1 = tx, ty
                x2 = float(event.get("sentry_x", event.get("ex", tx)))
                y2 = float(event.get("sentry_y", event.get("ey", ty)))
            severity = float(event.get("severity", 0.0))
        except (TypeError, ValueError):
            continue

        ax.plot(
            [x1, x2],
            [y1, y2],
            color="#e11d48",
            linewidth=2.4,
            linestyle="-.",
            alpha=0.92,
            zorder=7,
        )
        ax.scatter([x1], [y1], s=95, color="#e11d48", edgecolor="white", linewidth=1.2, zorder=8)
        ax.scatter([x2], [y2], s=120, marker="X", color="#7f1d1d", edgecolor="white", linewidth=1.2, zorder=8)
        ax.text(
            (x1 + x2) / 2,
            (y1 + y2) / 2 + 0.55,
            f"ENFILADA {str(event.get('enfilade_kind') or '').upper()}\nsev {severity:.2f}",
            ha="center",
            va="bottom",
            fontsize=7,
            fontweight="bold",
            color="#7f1d1d",
            bbox={"facecolor": "#fff1f2", "edgecolor": "#e11d48", "alpha": 0.86, "pad": 2},
            zorder=9,
        )

    # Doors
    for door in doors or []:
        color = color_by_type.get(door.get("type", "normal"), "#16a34a")
        if door.get("axis") == "x":
            ax.plot(
                [door["x"] - cfg.DOOR_WIDTH / 2, door["x"] + cfg.DOOR_WIDTH / 2],
                [door["y"], door["y"]],
                color=color,
                linewidth=4,
                zorder=4,
            )
        else:
            ax.plot(
                [door["x"], door["x"]],
                [door["y"] - cfg.DOOR_WIDTH / 2, door["y"] + cfg.DOOR_WIDTH / 2],
                color=color,
                linewidth=4,
                zorder=4,
            )

    has_dominant = any(
        room.get("room_type") == "dominant" or room.get("type") == "dominant"
        for room in rooms or []
    )
    has_service = any(room.get("nested", False) for room in rooms or [])
    has_choke = bool(choke_ids)
    has_dead_space = any(value > 0.0 for value in visual_exposure_levels.values())
    has_los_risk = any(value >= 0.999 for value in corridor_risk_levels.values())
    has_trunk = any(corridor.get("type") == "trunk" for corridor in corridors or [])
    has_branch = any(corridor.get("type") != "trunk" for corridor in corridors or [])
    door_types = {door.get("type", "normal") for door in doors or []}

    legend_mode = (legend_mode or "full").strip().lower()
    minimal_legend = legend_mode == "minimal"

    legend_elements = []
    if minimal_legend:
        if has_dominant:
            legend_elements.append(
                patches.Patch(facecolor="#fef08a", edgecolor="black", label="MAIN")
            )
        if has_service:
            legend_elements.append(
                patches.Patch(facecolor="#bae6fd", edgecolor="black", label="Nested")
            )
        if has_choke:
            legend_elements.append(
                patches.Patch(
                    facecolor="#fecaca",
                    edgecolor="#dc2626",
                    linewidth=2,
                    label="CHOKE",
                )
            )
        if has_dead_space:
            legend_elements.append(
                patches.Patch(
                    facecolor="#f59e0b",
                    alpha=0.85,
                    label="Dead space (DS)",
                )
            )
        if has_los_risk:
            legend_elements.append(
                plt.Line2D([0], [0], color="#dc2626", lw=5, label="Linea de tiro (LoS=1.00)")
            )
        if funnel_pairs:
            legend_elements.append(
                plt.Line2D([0], [0], color="#dc2626", alpha=0.75, ls="--", label="LoS de funnel")
            )
        if visible_funnels:
            legend_elements.append(
                plt.Line2D([0], [0], color="#e11d48", alpha=0.92, ls="-.", label="Enfilada objetivo")
            )
    else:
        if has_dominant:
            legend_elements.append(patches.Patch(facecolor="#fef08a", edgecolor="black", label="Habitacion dominante"))
        if has_service:
            legend_elements.append(patches.Patch(facecolor="#bae6fd", edgecolor="black", label="Servicio / nested"))
        if has_choke:
            legend_elements.append(patches.Patch(facecolor="#fecaca", edgecolor="#dc2626", linewidth=2, label="CHOKE: una puerta / dead-end"))
        if has_dead_space:
            legend_elements.append(patches.Patch(facecolor="#fb923c", alpha=0.8, label="Dead space en room (DS)"))
        legend_elements.append(patches.Patch(facecolor="white", edgecolor="black", label="Habitacion normal"))
        if has_trunk:
            legend_elements.append(patches.Patch(facecolor="#6b7280", label="Pasillo troncal"))
        if has_branch:
            legend_elements.append(patches.Patch(facecolor="#9aa0a6", label="Pasillo secundario"))
        if has_los_risk:
            legend_elements.append(plt.Line2D([0], [0], color="#dc2626", lw=5, label="Linea de tiro (LoS=1.00)"))
        if "normal" in door_types:
            legend_elements.append(plt.Line2D([0], [0], color="#16a34a", lw=4, label="Puerta normal"))
        if "interior" in door_types:
            legend_elements.append(plt.Line2D([0], [0], color="#0ea5e9", lw=4, label="Puerta interior"))
        if "forced" in door_types:
            legend_elements.append(plt.Line2D([0], [0], color="#d97706", lw=4, label="Puerta forzada"))
        if "repair" in door_types:
            legend_elements.append(plt.Line2D([0], [0], color="#7c3aed", lw=4, label="Puerta repair"))
        if funnel_pairs:
            legend_elements.append(plt.Line2D([0], [0], color="#dc2626", alpha=0.75, ls="--", label="LoS de funnel real"))
            legend_elements.append(patches.Patch(facecolor="#a855f7", alpha=0.20, label="Fatal funnel verificado"))
        if visible_funnels:
            legend_elements.append(plt.Line2D([0], [0], color="#e11d48", alpha=0.92, ls="-.", label="Enfilada objetivo"))

    if legend_elements:
        ax.legend(handles=legend_elements, loc="upper left", bbox_to_anchor=(1, 1), title="Leyenda visible")

    if combat_components:
        dead_line = (
            f"\nDead: {combat_components.get('dead', 0.0):.3f}"
            if show_dead_space else ""
        )
        summary = (
            "Exposicion combate\n"
            f"Combat: {combat_components.get('combat', 0.0):.3f}\n"
            f"Funnel: {combat_components.get('funnel', 0.0):.3f}\n"
            f"LoS: {combat_components.get('los', 0.0):.3f}"
            f"{dead_line}"
        )
        ax.text(
            1.01,
            0.02,
            summary,
            transform=ax.transAxes,
            ha="left",
            va="bottom",
            fontsize=9,
            color="#111827",
            bbox={"facecolor": "white", "edgecolor": "#cbd5e1", "boxstyle": "round,pad=0.5"},
        )

    ax.set_xlim(0, map_size)
    ax.set_ylim(0, map_size)
    ax.set_aspect("equal", adjustable="box")
    plt.title(title, pad=20, fontsize=14, fontweight="bold")
    plt.tight_layout()
    os.makedirs(os.path.dirname(save_path) or ".", exist_ok=True)
    plt.savefig(save_path, dpi=150, bbox_inches="tight")
    if show:
        plt.show()
    else:
        plt.close(fig)

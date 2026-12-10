"""Render de samples resaltando los fatal funnels curados por la API.

Genera una rejilla de mapas (via api.service, asi los funnel_events coinciden
con lo que recibe Unity) y dibuja:
  - PRINCIPAL  : linea de fuego roja gruesa + etiqueta (el que tendra centinela).
  - pertinente : naranja discontinuo (linea de fuego >= umbral).
  - trivial    : gris claro punteado (par alineado pero linea corta).

Uso:
    python tools/preview_funnels.py --algo shape_grammar --seeds 1002 1004 1011 1015 1024 1005
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

from api import service
from utils.layout_spec import LayoutSpec


def draw(ax, plan, map_size):
    ax.add_patch(patches.Rectangle((0, 0), map_size, map_size,
                                   facecolor="#b8b8b8", zorder=0))

    for c in plan["corridors"]:
        is_trunk = c.get("type") == "trunk"
        ax.add_patch(patches.Rectangle(
            (c["x"], c["y"]), c["w"], c["h"],
            facecolor="#6b7280" if is_trunk else "#9aa0a6", zorder=1))

    for r in plan["rooms"]:
        is_dom = r.get("room_type") == "dominant"
        ax.add_patch(patches.Rectangle(
            (r["x"], r["y"]), r["w"], r["h"],
            facecolor="#fef08a" if is_dom else "white",
            edgecolor="black", linewidth=1.2, zorder=2))

    for d in plan["doors"]:
        dw = 0.4
        if d.get("axis") == "x":
            ax.plot([d["x"] - dw, d["x"] + dw], [d["y"], d["y"]],
                    color="#059669", lw=2.0, zorder=4)
        else:
            ax.plot([d["x"], d["x"]], [d["y"] - dw, d["y"] + dw],
                    color="#059669", lw=2.0, zorder=4)

    # Fatal funnels por umbral (doctrinal): umbral -> linea de fuego -> centinela.
    # El umbral es peligroso en casi toda puerta; mostramos el principal + los
    # de mayor severidad para legibilidad (top_k), no los ~70 por mapa.
    top_k = 6
    ranked = sorted(plan["funnel_events"], key=lambda e: e["severity"], reverse=True)
    show = {id(e) for e in ranked[:top_k]}
    for ev in plan["funnel_events"]:
        if not (ev["primary"] or id(ev) in show):
            continue
        xs, ys = [ev["tx"], ev["ex"]], [ev["ty"], ev["ey"]]
        primary = ev["primary"]
        col = "#dc2626" if primary else "#ea580c"
        ax.plot(xs, ys, color=col, lw=3.0 if primary else 1.8,
                ls="-" if primary else "--", alpha=0.95 if primary else 0.85,
                zorder=6 if primary else 5, solid_capstyle="round")
        # Centinela (point of domination)
        ax.scatter([ev["sentry_x"]], [ev["sentry_y"]], s=46 if primary else 22,
                   marker="X", color=col, edgecolor="white", linewidth=0.6,
                   zorder=8)
        if primary:
            # Enfilada (caso peor combinado): carril de tiro recto a traves del umbral.
            tag = f"  funnel\n  sev {ev['severity']:.2f}"
            if ev.get("on_enfilade"):
                ax.plot([ev["enf_x1"], ev["enf_x2"]], [ev["enf_y1"], ev["enf_y2"]],
                        color="#7f1d1d", lw=1.6, ls=(0, (1, 1.2)), alpha=0.95, zorder=7)
                tag += f"\n  +enfilada {ev['enfilade_len']:.1f}m"
            ax.text(ev["tx"], ev["ty"], tag, color="#dc2626", fontsize=6,
                    fontweight="bold", ha="left", va="center", zorder=9,
                    bbox=dict(facecolor="white", alpha=0.8,
                              edgecolor="#dc2626", boxstyle="round,pad=0.2"))

    s = plan["funnel_summary"]
    ax.text(0.01, 0.99,
            f"puertas {s['doors_evaluated']} | pertinentes {s['pertinent_count']} | "
            f"sev_max {s['max_severity']:.2f}",
            transform=ax.transAxes, fontsize=6, va="top", ha="left",
            family="monospace",
            bbox=dict(facecolor="white", alpha=0.85, edgecolor="#cbd5e1",
                      boxstyle="round,pad=0.3"))

    ax.set_xlim(0, map_size)
    ax.set_ylim(0, map_size)
    ax.set_aspect("equal")
    ax.tick_params(labelsize=5)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--algo", default="shape_grammar",
                    choices=["bsp", "partition_pack", "shape_grammar"])
    ap.add_argument("--seeds", type=int, nargs="+",
                    default=[1002, 1004, 1011, 1015, 1024, 1005])
    args = ap.parse_args()

    spec = LayoutSpec.from_config()
    map_size = spec.geometric.map_size
    seeds = args.seeds
    cols = 3
    rows = (len(seeds) + cols - 1) // cols

    fig, axes = plt.subplots(rows, cols, figsize=(5 * cols, 5 * rows))
    axes = axes.flatten() if hasattr(axes, "flatten") else [axes]

    for ax, seed in zip(axes, seeds):
        plan = service.generate_cqb_plan(seed=seed, algo=args.algo,
                                         strict=False, max_retries=30, spec=spec)
        draw(ax, plan, map_size)
        prim = next((e for e in plan["funnel_events"] if e["primary"]), None)
        sub = (f"principal: sev {prim['severity']:.2f}, prof {prim['depth']:.1f}m, "
               f"dom {prim['dominated']:.0%}" if prim else "sin funnel")
        ax.set_title(f"seed {seed} — {plan['stats']['room_count']} cuartos, "
                     f"{plan['stats']['door_count']} puertas\n{sub}",
                     fontsize=8, fontweight="bold")

    for ax in axes[len(seeds):]:
        ax.axis("off")

    fig.suptitle(f"Samples {args.algo.upper()} — fatal funnel por umbral (doctrinal): "
                 f"linea=fuego rojo/principal, naranja/pertinente; X=centinela",
                 fontsize=12, fontweight="bold", y=1.0)
    fig.tight_layout()

    out = ROOT_DIR / "output" / f"preview_funnels_{args.algo}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out, dpi=140, bbox_inches="tight")
    print(f"Guardado: {out.relative_to(ROOT_DIR).as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

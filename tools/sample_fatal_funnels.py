"""Muestreo de fatal funnels en mapas generados.

Reproduce EXACTAMENTE el detector del backend (utils/metrics_core.py:314-338):
puertas en muros opuestos, alineadas dentro de min_offset y con linea de
vision real confirmada por raycast. Para cada mapa devuelve la lista concreta
de eventos funnel (no solo el conteo agregado del radar) y reporta cuantos
mapas alcanzan un minimo de funnels, para decidir si el generador produce
suficientes escenarios de adiestramiento.

Uso:
    python tools/sample_fatal_funnels.py
    python tools/sample_fatal_funnels.py --algo bsp --count 80 --seed-start 1000
    python tools/sample_fatal_funnels.py --min-funnels 2 --save

No modifica codigo de produccion: solo genera, mide y reporta.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api import service
from utils.layout_spec import LayoutSpec
# Fuente unica de la deteccion: el mismo modulo que usa la API para exportar.
from utils.funnel_events import detect_funnel_events as detect_funnels


def main() -> int:
    ap = argparse.ArgumentParser(description="Muestreo de fatal funnels por algoritmo.")
    ap.add_argument("--algo", default="all",
                    choices=["all", "bsp", "partition_pack", "shape_grammar"])
    ap.add_argument("--count", type=int, default=60, help="Mapas por algoritmo.")
    ap.add_argument("--seed-start", type=int, default=1000)
    ap.add_argument("--min-funnels", type=int, default=1,
                    help="Umbral de funnels para considerar el mapa 'apto'.")
    ap.add_argument("--save", action="store_true",
                    help="Guardar reporte JSON con seeds y eventos por mapa.")
    args = ap.parse_args()

    algos = (["bsp", "partition_pack", "shape_grammar"]
             if args.algo == "all" else [args.algo])
    spec = LayoutSpec.from_config()

    report = {}
    for algo in algos:
        per_map = []
        for k in range(args.count):
            seed = args.seed_start + k
            plan = service.generate_cqb_plan(
                seed=seed, algo=algo, strict=False, max_retries=30, spec=spec,
            )
            events = detect_funnels(
                plan["rooms"], plan["corridors"], plan["doors"], spec,
            )
            per_map.append({
                "seed": seed,
                "doors": plan["stats"]["door_count"],
                "funnels": len(events),
                "events": events,
            })

        counts = [m["funnels"] for m in per_map]
        n = len(counts)
        apt = [m for m in per_map if m["funnels"] >= args.min_funnels]
        best = sorted(per_map, key=lambda m: m["funnels"], reverse=True)[:10]
        dist = Counter(counts)

        report[algo] = {
            "maps": n,
            "with_funnel": sum(1 for c in counts if c >= 1),
            "apt_maps": len(apt),
            "mean_funnels": round(sum(counts) / n, 2) if n else 0.0,
            "max_funnels": max(counts) if counts else 0,
            "distribution": dict(sorted(dist.items())),
            "best_seeds": [(m["seed"], m["funnels"]) for m in best],
            "per_map": per_map,
        }

        print(f"\n===== {algo.upper()} ({n} mapas, seeds {args.seed_start}..{args.seed_start + n - 1}) =====")
        print(f"  Mapas con >=1 funnel : {report[algo]['with_funnel']}/{n} "
              f"({100 * report[algo]['with_funnel'] / n:.0f}%)")
        print(f"  Mapas aptos (>={args.min_funnels})   : {len(apt)}/{n} "
              f"({100 * len(apt) / n:.0f}%)")
        print(f"  Funnels por mapa     : media={report[algo]['mean_funnels']}, "
              f"max={report[algo]['max_funnels']}")
        print(f"  Distribucion (funnels:mapas): "
              + ", ".join(f"{k}:{v}" for k, v in report[algo]["distribution"].items()))
        print(f"  Mejores seeds        : "
              + ", ".join(f"{s}({f})" for s, f in report[algo]["best_seeds"] if f > 0))

    if args.save:
        out = ROOT_DIR / "output" / "fatal_funnel_samples.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nReporte guardado en: {out.relative_to(ROOT_DIR).as_posix()}")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

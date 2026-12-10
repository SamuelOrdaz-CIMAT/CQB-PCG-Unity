"""Analiza si los mapas estan 'saturados' de fatal funnels o si el conteo
crudo engana.

Toma los eventos crudos del detector (tools/sample_fatal_funnels.detect_funnels)
y los filtra por dos criterios de pertinencia tactica:

  1) Longitud de linea de fuego  -> embudos muy cortos (puertas casi pegadas a
     ambos lados de un corredor delgado) no son un problema de adiestramiento.
  2) Separacion espacial         -> agrupa embudos cercanos / que comparten
     puerta; deja un representante por zona (greedy por longitud).

Asi convierte "20 eventos" en "N problemas distintos y pertinentes".

Uso:
    python tools/analyze_funnel_saturation.py --algo bsp --count 30
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from api import service
from utils.layout_spec import LayoutSpec
from tools.sample_fatal_funnels import detect_funnels

# Bandas de longitud de linea de fuego (map_size=50, rooms 3.8-10 m).
LEN_BANDS = (3.0, 6.0, 10.0)
SEPARATION = 8.0  # m: dos embudos mas cercanos que esto se consideran la misma zona


def length(ev) -> float:
    return math.hypot(ev["bx"] - ev["ax"], ev["by"] - ev["ay"])


def midpoint(ev):
    return ((ev["ax"] + ev["bx"]) / 2.0, (ev["ay"] + ev["by"]) / 2.0)


def separated(events):
    """Greedy: ordena por longitud desc y descarta los que comparten puerta o
    cuyo punto medio cae a < SEPARATION de uno ya elegido."""
    chosen = []
    for ev in sorted(events, key=length, reverse=True):
        mx, my = midpoint(ev)
        clash = False
        for c in chosen:
            if ev["door_a"] in (c["door_a"], c["door_b"]) or ev["door_b"] in (c["door_a"], c["door_b"]):
                clash = True
                break
            cx, cy = midpoint(c)
            if math.hypot(mx - cx, my - cy) < SEPARATION:
                clash = True
                break
        if not clash:
            chosen.append(ev)
    return chosen


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--algo", default="bsp",
                    choices=["bsp", "partition_pack", "shape_grammar"])
    ap.add_argument("--count", type=int, default=30)
    ap.add_argument("--seed-start", type=int, default=1000)
    args = ap.parse_args()

    spec = LayoutSpec.from_config()
    n = args.count
    raw_tot = sep_tot = 0
    band_tot = {b: 0 for b in LEN_BANDS}
    sep_band_tot = {b: 0 for b in LEN_BANDS}
    sep_counts = []

    for k in range(n):
        seed = args.seed_start + k
        plan = service.generate_cqb_plan(seed=seed, algo=args.algo,
                                         strict=False, max_retries=30, spec=spec)
        ev = detect_funnels(plan["rooms"], plan["corridors"], plan["doors"], spec)
        sep = separated(ev)
        raw_tot += len(ev)
        sep_tot += len(sep)
        sep_counts.append(len(sep))
        for b in LEN_BANDS:
            band_tot[b] += sum(1 for e in ev if length(e) >= b)
            sep_band_tot[b] += sum(1 for e in sep if length(e) >= b)

    print(f"\n===== {args.algo.upper()} | {n} mapas =====")
    print(f"  Eventos crudos / mapa            : {raw_tot / n:.1f}")
    print(f"  Tras separar zonas / mapa        : {sep_tot / n:.1f}  "
          f"(min {min(sep_counts)}, max {max(sep_counts)})")
    print("  --- embudos con linea de fuego larga (problemas pertinentes) ---")
    for b in LEN_BANDS:
        print(f"  >= {b:>4.0f} m : crudos/mapa = {band_tot[b] / n:4.1f}   "
              f"separados/mapa = {sep_band_tot[b] / n:4.1f}")
    print("\n  Lectura: 'separados >= 6 m' aprox. = numero de problemas")
    print("  tacticos distintos y legibles por mapa.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

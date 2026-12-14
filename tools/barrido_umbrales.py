"""Barrido continuo de los umbrales del perfil de calidad (análisis posterior).

Amplía la sensibilidad de ±20 % de ``tools/analyze_contract_v3_sensitivity.py``
(que no se modifica): cada umbral se escala por un factor de 0.5 a 1.5, primero
todos a la vez y después uno a la vez con el resto en su valor base. Un factor
mayor que 1 relaja el umbral (los máximos suben y los mínimos bajan con 2 - f,
igual que en la herramienta original). Se registra, por tamaño, qué método
cumple más planos y en qué factor cambia ese orden.

El perfil de calidad es exploratorio: no interviene en la validez técnica ni en
la aceptación. La validez técnica sólo depende de la tolerancia de contacto, que
ya se barrió de 0 a 0.20 m en ``tools/robustez_benchmark.py reproducir``.

Uso:
    python -X utf8 tools/barrido_umbrales.py <per_seed_metrics_combined.csv> <salida.json>
"""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import config as cfg  # noqa: E402

METODOS = ("bsp_baseline", "partition_pack", "shape_grammar")
FACTORES = [round(0.5 + 0.05 * i, 2) for i in range(21)]
UMBRALES = {  # nombre: (columna o función, valor base, tipo)
    "MAX_FUNNEL_EXP": ("max", cfg.MAX_FUNNEL_EXP),
    "MAX_LOS_RISK": ("max", cfg.MAX_LOS_RISK),
    "MAX_ROOM_ELONGATION": ("max", cfg.MAX_ROOM_ELONGATION),
    "MAX_CIRCULATION": ("max", cfg.MAX_CIRCULATION),
    "MIN_SPATIAL_COMPLEXITY": ("min", cfg.MIN_SPATIAL_COMPLEXITY),
    "MIN_CORRIDOR_COHERENCE": ("min", cfg.MIN_CORRIDOR_COHERENCE),
    "MIN_CHOKE_RATIO": ("min", cfg.MIN_CHOKE_RATIO),
    "MAX_CHOKE_RATIO": ("max", cfg.MAX_CHOKE_RATIO),
}


def num(v):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def valores(row):
    u = num(row.get("e_useful_area_ratio"))
    return {
        "MAX_FUNNEL_EXP": num(row.get("m_funnel_exp")),
        "MAX_LOS_RISK": num(row.get("m_longitudinal_visibility_proxy")),
        "MAX_ROOM_ELONGATION": num(row.get("m_room_elongation")),
        "MAX_CIRCULATION": None if u is None else 1.0 - u,
        "MIN_SPATIAL_COMPLEXITY": num(row.get("m_alignment_diversity")),
        "MIN_CORRIDOR_COHERENCE": num(row.get("e_branch_trunk_connection")),
        "MIN_CHOKE_RATIO": num(row.get("structure_choke_ratio")),
        "MAX_CHOKE_RATIO": num(row.get("structure_choke_ratio")),
    }


def cumple(v, factores):
    if any(x is None for x in v.values()):
        return None
    for k, (tipo, base) in UMBRALES.items():
        f = factores.get(k, 1.0)
        if tipo == "max" and not v[k] <= min(1.0, base * f):
            return False
        if tipo == "min" and not v[k] >= max(0.0, base * (2.0 - f)):
            return False
    return True


def tasas(filas, factores):
    out = {}
    for m in METODOS:
        r = [cumple(f["v"], factores) for f in filas if f["metodo"] == m]
        ev = [x for x in r if x is not None]
        out[m] = sum(ev) / len(ev) if ev else None
    return out


def orden(t):
    return sorted(METODOS, key=lambda m: -(t[m] or 0))


def cambia(c, base):
    """El primero de la base deja de serlo sólo si otro lo supera estrictamente."""
    lider = orden(base)[0]
    return max(c[m] or 0 for m in METODOS if m != lider) > (c[lider] or 0) + 1e-9


def sg_vs_pp(curva):
    return sorted({("SG>PP" if c["shape_grammar"] > c["partition_pack"] + 1e-9 else
                    "SG<PP" if c["shape_grammar"] < c["partition_pack"] - 1e-9 else "SG=PP") for c in curva})


def main():
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    filas = {}
    for row in csv.DictReader(open(src, encoding="utf-8")):
        t = num(row.get("map_size"))
        filas.setdefault(t, []).append({"metodo": row["algorithm"], "v": valores(row)})
    res = {"fuente": str(src), "factores": FACTORES, "umbrales_base": {k: v[1] for k, v in UMBRALES.items()}, "tamanos": {}}
    for t in sorted(filas):
        g = filas[t]
        base = tasas(g, {})
        todos = [{"factor": f, **tasas(g, {k: f for k in UMBRALES})} for f in FACTORES]
        uno = {}
        for k in UMBRALES:
            curva = [{"factor": f, **tasas(g, {k: f})} for f in FACTORES]
            cambios = [c["factor"] for c in curva if cambia(c, base)]
            uno[k] = {"curva": curva, "factores_donde_cambia_el_primero": cambios, "sg_vs_pp": sg_vs_pp(curva)}
        cambios_todos = [c["factor"] for c in todos if cambia(c, base)]
        res["tamanos"][f"{t:g}"] = {"base": base, "primero_base": orden(base)[0], "todos_a_la_vez": todos,
                                    "factores_donde_cambia_el_primero_todos": cambios_todos, "sg_vs_pp_todos": sg_vs_pp(todos), "uno_a_la_vez": uno}
        print(f"{t:g} m base", {m: round(base[m], 2) for m in METODOS}, "primero:", orden(base)[0],
              "| cambia (todos):", cambios_todos, sg_vs_pp(todos),
              "| cambia (uno):", {k: v["factores_donde_cambia_el_primero"] for k, v in uno.items() if v["factores_donde_cambia_el_primero"]})
    json.dump(res, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()

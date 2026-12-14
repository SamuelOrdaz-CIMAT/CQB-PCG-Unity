"""Comprobaciones posteriores de robustez del benchmark oficial (contrato 3.0).

Análisis posterior: no modifica archivos congelados ni las salidas por semilla.
Usa el mismo despacho de generadores que el benchmark
(``tools.benchmark_algorithms._run_generation``) y la misma función de
condiciones técnicas (``utils.evaluation_contract.evaluate_structure``).

Subcomandos:

- ``reproducir``: regenera las 600 corridas oficiales (semillas 0-99, 50 y 80 m)
  y coteja validez técnica, componentes, habitaciones y puertas con el CSV
  oficial. Para los planos desconectados mide cuántas habitaciones quedan
  fuera del componente principal y recalcula la conectividad con otras
  tolerancias de contacto entre corredores.
- ``tamanos``: validez técnica de 20 a 120 m con semillas nuevas.
- ``configuracion``: variación de un parámetro a la vez a 50 y 80 m con
  semillas nuevas.

Uso:
    python -X utf8 tools/robustez_benchmark.py reproducir --out DIR
    python -X utf8 tools/robustez_benchmark.py tamanos --out DIR
    python -X utf8 tools/robustez_benchmark.py configuracion --out DIR
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

METODOS = ("bsp_baseline", "partition_pack", "shape_grammar")
TOLERANCIAS = (0.0, 0.02, 0.05, 0.10, 0.20)
SEMILLAS_NUEVAS = tuple(range(1000, 1050))
TAMANOS = (20.0, 30.0, 40.0, 50.0, 60.0, 70.0, 80.0, 90.0, 100.0, 120.0)

# Un parámetro a la vez; el resto conserva la configuración congelada.
VARIANTES = {
    "base": {},
    "min_room_3.2": {"MIN_ROOM_SIZE": 3.2},
    "min_room_4.4": {"MIN_ROOM_SIZE": 4.4},
    "max_room_8": {"MAX_ROOM_SIZE": 8.0},
    "max_room_12": {"MAX_ROOM_SIZE": 12.0},
    "aspecto_1.3": {"MAX_ASPECT_RATIO": 1.3},
    "aspecto_2.0": {"MAX_ASPECT_RATIO": 2.0},
    "puerta_0.9": {"DOOR_WIDTH": 0.9},
    "puerta_1.0": {"DOOR_WIDTH": 1.0},
    "troncal_1.5": {"CORRIDOR_WIDTH_TRUNK": 1.5},
    "troncal_2.4": {"CORRIDOR_WIDTH_TRUNK": 2.4},
    "ramal_1.0": {"CORRIDOR_WIDTH_BRANCH": 1.0},
    "ramal_1.5": {"CORRIDOR_WIDTH_BRANCH": 1.5},
    "separacion_0.9": {"MIN_OFFSET": 0.9},
    "separacion_1.5": {"MIN_OFFSET": 1.5},
    "segunda_puerta_0.5": {"CORRIDOR_SECOND_DOOR_PROB": 0.5},
    "segunda_puerta_1.0": {"CORRIDOR_SECOND_DOOR_PROB": 1.0},
    "anidados_0": {"NESTED_ROOM_PROB": 0.0},
    "anidados_0.25": {"NESTED_ROOM_PROB": 0.25},
    "sin_ciclo_garantizado": {"LOOP_GUARANTEE": False},
}


def wilson(k: int, n: int, z: float = 1.959963984540054):
    if n == 0:
        return (None, None)
    p = k / n
    den = 1 + z * z / n
    centro = (p + z * z / (2 * n)) / den
    medio = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centro - medio), min(1.0, centro + medio))


def _componentes(rooms, corridors, doors, tolerancia: float):
    """Réplica de ``_graph_diagnostics`` con tolerancia de contacto variable."""
    graph = defaultdict(set)
    for room in rooms:
        graph[f"R:{room['id']}"]
    for index, _ in enumerate(corridors):
        graph[f"C:{index}"]
    for door in doors:
        nodes = []
        references = door.get("room_ids")
        if not references and door.get("room_id") is not None:
            references = [door.get("room_id")]
        for reference in references or []:
            if isinstance(reference, int):
                nodes.append(f"R:{reference}")
            elif isinstance(reference, str):
                nodes.append(reference if reference.startswith("C:") else f"R:{reference}")
        for i, first in enumerate(nodes):
            for second in nodes[i + 1:]:
                graph[first].add(second)
                graph[second].add(first)
    for i, a in enumerate(corridors):
        for j in range(i + 1, len(corridors)):
            b = corridors[j]
            if (float(a["x"]) <= float(b["x"]) + float(b["w"]) + tolerancia
                    and float(b["x"]) <= float(a["x"]) + float(a["w"]) + tolerancia
                    and float(a["y"]) <= float(b["y"]) + float(b["h"]) + tolerancia
                    and float(b["y"]) <= float(a["y"]) + float(a["h"]) + tolerancia):
                graph[f"C:{i}"].add(f"C:{j}")
                graph[f"C:{j}"].add(f"C:{i}")
    seen, comps = set(), []
    for node in graph:
        if node in seen:
            continue
        stack, comp = [node], []
        seen.add(node)
        while stack:
            cur = stack.pop()
            comp.append(cur)
            for nb in graph[cur]:
                if nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        comps.append(comp)
    return comps


def _evaluar(tarea):
    """Genera un plano y devuelve sus condiciones técnicas."""
    metodo, semilla, tamano, overrides, detalle = tarea
    from tools.benchmark_algorithms import _run_generation
    from utils.evaluation_contract import TECHNICAL_STRUCTURE_FLAG_NAMES as TECHNICAL_FLAG_NAMES, evaluate_structure

    cfg = {"MAP_SIZE": float(tamano)}
    cfg.update(overrides)
    fila = {"metodo": metodo, "semilla": semilla, "tamano": tamano}
    try:
        rooms, corridors, doors, ms, stats, spec = _run_generation(semilla, cfg, metodo)
    except Exception as exc:  # se registra; no se sustituye la semilla
        fila.update(generado=False, valida=False, error=f"{type(exc).__name__}: {exc}")
        return fila
    est = evaluate_structure(rooms, corridors, doors, spec)
    flags = est["technical_flags"]
    fallos = [k for k in TECHNICAL_FLAG_NAMES if not flags[k]["value"]]
    fila.update(generado=True, valida=not fallos, fallos=fallos,
                habitaciones=len(rooms), corredores=len(corridors), puertas=len(doors))
    if detalle:
        comps = _componentes(rooms, corridors, doors, 0.02)
        fila["componentes"] = len(comps)
        if len(comps) > 1:
            principal = max(comps, key=len)
            fuera = [n for c in comps if c is not principal for n in c]
            fila["habitaciones_fuera"] = sum(n.startswith("R:") for n in fuera)
            fila["corredores_fuera"] = sum(n.startswith("C:") for n in fuera)
        else:
            fila["habitaciones_fuera"] = 0
            fila["corredores_fuera"] = 0
        fila["conectado_por_tolerancia"] = {
            f"{t:.2f}": len(_componentes(rooms, corridors, doors, t)) == 1 for t in TOLERANCIAS
        }
    return fila


def _ejecutar(tareas, procesos):
    with ProcessPoolExecutor(max_workers=procesos) as ex:
        return list(ex.map(_evaluar, tareas, chunksize=1))


def _tasas(filas, claves):
    grupos = defaultdict(list)
    for f in filas:
        grupos[tuple(f[c] for c in claves)].append(f)
    salida = []
    for key, g in sorted(grupos.items(), key=lambda kv: tuple(str(x) for x in kv[0])):
        k = sum(bool(f["valida"]) for f in g)
        lo, hi = wilson(k, len(g))
        salida.append({**dict(zip(claves, key)), "validas": k, "n": len(g),
                       "tasa": k / len(g), "ic95": [lo, hi]})
    return salida


OFICIAL = ROOT / "sweep_results/contract_v3/analysis/official_analysis_20260812T213200_294807Z/per_seed_metrics_combined.csv"
SHA_OFICIAL = "9305242105199ccc4c1d8f32dd60dff8b1a7b5f5eef49b94ba3cd4bc33a65103"


def cargar_oficial(path=OFICIAL):
    """Rechaza bases incompletas, duplicadas o distintas antes de generar."""
    esperadas = {(m, s, t) for m in METODOS for s in range(100) for t in (50., 80.)}
    oficial = {}
    with path.open(encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            k = (r["algorithm"], int(r["seed"]), float(r["map_size"]))
            if k in oficial or k not in esperadas:
                raise ValueError(f"Clave duplicada o fuera del experimento: {k}")
            if r["valid_technical"] not in ("0", "1") or any(
                int(r[field]) < 0 for field in ("graph_components", "rooms", "doors")
            ):
                raise ValueError(f"Campos inválidos: {k}")
            oficial[k] = r
    if oficial.keys() != esperadas:
        raise ValueError(f"Se requieren seis grupos de 100 claves. Hay {len(oficial)}.")
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA_OFICIAL:
        raise ValueError(f"La huella no corresponde al conjunto oficial: {path}")
    return oficial


def cmd_reproducir(out: Path, procesos: int):
    oficial = cargar_oficial()
    tareas = [(m, s, t, {}, True) for t in (50.0, 80.0) for m in METODOS for s in range(100)]
    filas = _ejecutar(tareas, procesos)
    discrepancias = []
    for f in filas:
        r = oficial[(f["metodo"], f["semilla"], f["tamano"])]
        esperado = {"valida": r["valid_technical"] == "1", "componentes": int(r["graph_components"]),
                    "habitaciones": int(r["rooms"]), "puertas": int(r["doors"])}
        for k, v in esperado.items():
            if f.get(k) != v:
                discrepancias.append({"clave": [f["metodo"], f["semilla"], f["tamano"]],
                                      "campo": k, "oficial": v, "regenerado": f.get(k)})
    resumen = {"corridas": len(filas), "discrepancias": discrepancias,
               "por_grupo": {}, "tolerancias_m": list(TOLERANCIAS)}
    for t in (50.0, 80.0):
        for m in METODOS:
            g = [f for f in filas if f["metodo"] == m and f["tamano"] == t]
            inval = [f for f in g if not f["valida"]]
            resumen["por_grupo"][f"{m}@{int(t)}"] = {
                "validas": len(g) - len(inval),
                "fallos": sorted({x for f in inval for x in f["fallos"]}),
                "habitaciones_fuera_por_plano_invalido": sorted(f["habitaciones_fuera"] for f in inval),
                "fraccion_habitaciones_fuera_mediana": (
                    sorted(f["habitaciones_fuera"] / f["habitaciones"] for f in inval)[len(inval) // 2]
                    if inval else None),
                "conectados_por_tolerancia": {
                    f"{tol:.2f}": sum(f["conectado_por_tolerancia"][f"{tol:.2f}"] for f in g)
                    for tol in TOLERANCIAS},
            }
    _guardar(out, "reproduccion", filas, resumen)


def cmd_tamanos(out: Path, procesos: int, semillas: int = 50):
    rango = range(SEMILLAS_NUEVAS[0], SEMILLAS_NUEVAS[0] + semillas)
    tareas = [(m, s, t, {}, False) for t in TAMANOS for m in METODOS for s in rango]
    filas = _ejecutar(tareas, procesos)
    nombre = "tamanos" if semillas == 50 else f"tamanos_{semillas}"
    _guardar(out, nombre, filas, {"semillas": [rango[0], rango[-1]],
                                  "tasas": _tasas(filas, ("metodo", "tamano"))})


def cmd_configuracion(out: Path, procesos: int):
    tareas = []
    for nombre, ov in VARIANTES.items():
        for t in (50.0, 80.0):
            for m in METODOS:
                for s in SEMILLAS_NUEVAS:
                    tareas.append((m, s, t, ov, False))
    filas = _ejecutar(tareas, procesos)
    nombres = []
    for nombre in VARIANTES:
        nombres.extend([nombre] * (2 * len(METODOS) * len(SEMILLAS_NUEVAS)))
    for f, n in zip(filas, nombres):
        f["variante"] = n
    tasas = _tasas(filas, ("variante", "tamano", "metodo"))
    orden = {}
    for nombre in VARIANTES:
        for t in (50.0, 80.0):
            g = {x["metodo"]: x["validas"] for x in tasas if x["variante"] == nombre and x["tamano"] == t}
            orden[f"{nombre}@{int(t)}"] = g
    _guardar(out, "configuracion", filas, {"semillas": [SEMILLAS_NUEVAS[0], SEMILLAS_NUEVAS[-1]],
                                           "variantes": VARIANTES, "validas": orden, "tasas": tasas})


def _guardar(out: Path, nombre: str, filas, resumen):
    out.mkdir(parents=True, exist_ok=True)
    with open(out / f"{nombre}_filas.jsonl", "w", encoding="utf-8") as fh:
        for f in filas:
            fh.write(json.dumps(f, ensure_ascii=False) + "\n")
    with open(out / f"{nombre}_resumen.json", "w", encoding="utf-8") as fh:
        json.dump(resumen, fh, ensure_ascii=False, indent=2)
    print(json.dumps(resumen, ensure_ascii=False)[:4000])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("comando", choices=("reproducir", "tamanos", "configuracion"))
    ap.add_argument("--out", required=True)
    ap.add_argument("--procesos", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    ap.add_argument("--semillas", type=int, default=50, help="solo para tamanos")
    a = ap.parse_args()
    if a.comando == "tamanos":
        cmd_tamanos(Path(a.out), a.procesos, a.semillas)
    else:
        {"reproducir": cmd_reproducir,
         "configuracion": cmd_configuracion}[a.comando](Path(a.out), a.procesos)


if __name__ == "__main__":
    main()

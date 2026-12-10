"""N02: cierre de una puerta a la vez (análisis posterior declarado).

Para cada una de las 90 distribuciones de 20 m de N02 y cada puerta, se cierra
sólo esa puerta (su vano pasa a ser muro y su hoja deja de existir) y se
comprueba, con la misma geometría y regla de espacio libre de N02, si un agente
circular de 0.30 m y de 0.50 m sigue alcanzando todas las habitaciones.

Por distribución se calculan:
- puertas críticas: proporción de puertas cuyo cierre deja alguna habitación
  fuera de la componente principal;
- habitaciones persistentes en la componente principal: proporción de
  habitaciones que pertenecen a esa componente ante cada cierre individual.
  No mide rutas alternativas desde un origen fijo. Si hay empate entre
  componentes principales, ninguna habitación cuenta como persistente.

Sólo entran las distribuciones que con todas las puertas abiertas alcanzan
todas sus habitaciones con ese diámetro. El agente no abre puertas.

Uso: python -m tools.n02_puertas --n02 output/navegabilidad_N02_20261209 --output DIR
"""
import argparse
import copy
import csv
import json
import platform
import random
import sys
from pathlib import Path

import numpy as np

from tools import n02_navegabilidad as n02

DIAMETROS = (0.30, 0.50)
B, SEMILLA = 10000, 20261210


def _clave(d):
    return n02._door_key(d)


def sin_puerta(data, clave):
    """Copia del plano con la puerta indicada cerrada (retirada de la lista)."""
    out = copy.deepcopy(data)
    out["doors"] = [d for d in (data.get("doors") or []) if d is None or _clave(d) != clave]
    return out


def habitaciones_componente_principal(L, diametro):
    """Habitaciones que tocan la componente admisible que toca más habitaciones.

    Si dos componentes empatan en número de habitaciones no hay componente
    principal y ninguna habitación cuenta como alcanzable (criterio conservador).
    """
    mask = n02.admissible(L, diametro)
    lab, _ = n02.label_admissible(mask)
    toca = [set(np.unique(lab[m & mask]).tolist()) - {0} for m in L.room_masks]
    cuenta = {}
    for s in toca:
        for k in s:
            cuenta[k] = cuenta.get(k, 0) + 1
    if not cuenta:
        return set()
    mayor = max(cuenta.values())
    principales = [k for k, v in cuenta.items() if v == mayor]
    if len(principales) > 1:
        return set()
    return {i for i, s in enumerate(toca) if principales[0] in s}


def analizar(data):
    """Filas por puerta y por diámetro, y resumen por distribución."""
    L = n02.Layout(data)
    n = len(L.rooms)
    base = {D: habitaciones_componente_principal(L, D) for D in DIAMETROS}
    claves = [_clave(d) for d in L.doors]
    por_puerta, perdidas = [], {D: [set() for _ in claves] for D in DIAMETROS}
    for j, k in enumerate(claves):
        Lk = n02.Layout(sin_puerta(data, k))
        for D in DIAMETROS:
            alc = habitaciones_componente_principal(Lk, D)
            perdidas[D][j] = base[D] - alc
            por_puerta.append({"puerta": k, "tipo": L.doors[j].get("type"), "diametro_m": D,
                               "habitaciones_perdidas": len(perdidas[D][j]), "critica": bool(perdidas[D][j])})
    resumen = {}
    for D in DIAMETROS:
        completo = len(base[D]) == n
        if not completo or not claves:
            resumen[D] = {"incluida": False, "habitaciones": n, "puertas": len(claves)}
            continue
        criticas = sum(1 for p in perdidas[D] if p)
        nunca = set(range(n)).difference(*perdidas[D]) if perdidas[D] else set(range(n))
        resumen[D] = {"incluida": True, "habitaciones": n, "puertas": len(claves), "puertas_criticas": criticas,
                      "frac_puertas_criticas": round(criticas / len(claves), 4),
                      "habitaciones_persistentes_componente_principal": len(nunca),
                      "frac_habitaciones_persistentes_componente_principal": round(len(nunca) / n, 4)}
    return por_puerta, resumen


def ejecutar(n02_dir, salida):
    salida.mkdir(parents=True, exist_ok=True)
    filas_puerta, filas_plano = [], []
    for f in sorted((n02_dir / "entradas").glob("*/response.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        caso, alg, semilla = f.parent.name, data["meta"]["algorithm"], int(data["stats"]["seed"])
        por_puerta, resumen = analizar(data)
        for r in por_puerta:
            filas_puerta.append({"caso": caso, "algoritmo": alg, "semilla": semilla, **r})
        for D, r in resumen.items():
            filas_plano.append({"caso": caso, "algoritmo": alg, "semilla": semilla, "diametro_m": D, "input_sha256": n02.sha(f), **r})
        print(caso, {D: (r.get("puertas_criticas"), r.get("puertas")) for D, r in resumen.items()}, flush=True)

    def escribir(nombre, filas):
        campos = list(dict.fromkeys(k for r in filas for k in r))
        with open(salida / nombre, "w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=campos)
            w.writeheader()
            w.writerows(filas)

    escribir("puertas_por_cierre.csv", filas_puerta)
    escribir("resumen_por_plano.csv", filas_plano)

    rng = random.Random(SEMILLA)
    algs = sorted({r["algoritmo"] for r in filas_plano})
    res = {"por_metodo": {}, "diferencias": {}}
    for D in DIAMETROS:
        clave_d = f"D{D:.2f}"
        grupos = {a: [r for r in filas_plano if r["algoritmo"] == a and r["diametro_m"] == D and r["incluida"]] for a in algs}
        for a, g in grupos.items():
            pc = [r["frac_puertas_criticas"] for r in g]
            ha = [r["frac_habitaciones_persistentes_componente_principal"] for r in g]
            res["por_metodo"].setdefault(a, {})[clave_d] = {
                "n_planos": len(g),
                "puertas": int(sum(r["puertas"] for r in g)), "puertas_criticas": int(sum(r["puertas_criticas"] for r in g)),
                "frac_puertas_criticas_media": round(n02.mean(pc), 4), "frac_puertas_criticas_ic95": n02.boot(pc, n02.mean, rng, B),
                "frac_habitaciones_persistentes_componente_principal_media": round(n02.mean(ha), 4),
                "frac_habitaciones_persistentes_componente_principal_ic95": n02.boot(ha, n02.mean, rng, B),
                "planos_con_habitaciones_persistentes": sum(1 for r in g if r["habitaciones_persistentes_componente_principal"] > 0),
                "planos_sin_puertas_criticas": sum(1 for r in g if r["puertas_criticas"] == 0),
            }
        for i, a in enumerate(algs):
            for b in algs[i + 1:]:
                ga, gb = grupos[a], grupos[b]
                res["diferencias"].setdefault(f"{a} - {b}", {})[clave_d] = {
                    "frac_puertas_criticas_dif_ic95": n02.boot_diff([r["frac_puertas_criticas"] for r in ga], [r["frac_puertas_criticas"] for r in gb], n02.mean, rng, B),
                    "frac_habitaciones_persistentes_componente_principal_dif_ic95": n02.boot_diff(
                        [r["frac_habitaciones_persistentes_componente_principal"] for r in ga],
                        [r["frac_habitaciones_persistentes_componente_principal"] for r in gb], n02.mean, rng, B),
                }
    res["procedencia"] = {"script": "tools/n02_puertas.py", "script_sha256": n02.sha(__file__), "geometria": "tools/n02_navegabilidad.py",
                          "geometria_sha256": n02.sha(n02.__file__), "python": sys.version.split()[0], "platform": platform.platform(),
                          "numpy": np.__version__, "diametros_m": list(DIAMETROS), "bootstrap": {"B": B, "semilla": SEMILLA, "estadistico": "media"},
                          "connectivity_revision": n02.CONNECTIVITY_REVISION,
                          "room_metric": "Permanencia en la componente que toca más habitaciones ante todos los cierres individuales; sin origen fijo y sin acreditar rutas alternativas.",
                          "declaracion": "Revisión posterior N02-R1 del 10 de diciembre de 2026. Reconcilia conectividad con A* y precisa el nombre del indicador; conserva la ejecución original de N02."}
    (salida / "RESULTADOS_PUERTAS.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    return res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--n02", type=Path, required=True)
    ap.add_argument("--output", type=Path, required=True)
    a = ap.parse_args()
    print(json.dumps(ejecutar(a.n02, a.output)["por_metodo"], ensure_ascii=False, indent=1))

"""Variación conjunta de la configuración (hipercubo latino).

Complementa ``tools/robustez_benchmark.py configuracion`` (un parámetro a la vez):
aquí los diez parámetros cambian a la vez dentro del intervalo que cubren las
19 variantes de aquel análisis. Usa el mismo despacho de generadores y la misma
función de condiciones técnicas (``_evaluar``). No modifica archivos congelados.

Para cada configuración se generan las mismas semillas nuevas con los tres
métodos, de modo que la comparación entre métodos es pareada por semilla.

Uso:
    python -X utf8 tools/robustez_conjunta.py --out DIR [--configuraciones 200] [--semillas 30]
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
for p in (ROOT, ROOT / "tools"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
from robustez_benchmark import METODOS, _ejecutar, wilson  # noqa: E402

# Intervalos: mínimo y máximo de las variantes de un parámetro a la vez (la base queda dentro).
CONTINUOS = {
    "MIN_ROOM_SIZE": (3.2, 4.4),            # base 3.8
    "MAX_ROOM_SIZE": (8.0, 12.0),           # base 10.0
    "MAX_ASPECT_RATIO": (1.3, 2.0),         # base 1.5
    "DOOR_WIDTH": (0.813, 1.0),             # base 0.813 (IBC)
    "CORRIDOR_WIDTH_TRUNK": (1.5, 2.4),     # base 1.8
    "CORRIDOR_WIDTH_BRANCH": (1.0, 1.5),    # base 1.2
    "MIN_OFFSET": (0.9, 1.5),               # base 1.2
    "CORRIDOR_SECOND_DOOR_PROB": (0.5, 1.0),  # base 0.92
    "NESTED_ROOM_PROB": (0.0, 0.25),        # base 0.12
}
BINARIOS = {"LOOP_GUARANTEE": (True, False)}  # base True
SEMILLA_MUESTREO = 20261212
SEMILLA_INICIAL = 4000  # semillas nunca usadas en corridas anteriores
TAMANOS = (50.0, 80.0)


def hipercubo(n: int, rng: np.random.Generator):
    """Hipercubo latino: cada parámetro recorre n estratos, con permutaciones independientes."""
    nombres = list(CONTINUOS) + list(BINARIOS)
    u = np.empty((n, len(nombres)))
    for j in range(len(nombres)):
        u[:, j] = (rng.permutation(n) + rng.random(n)) / n
    configs = []
    for i in range(n):
        c = {}
        for j, k in enumerate(nombres):
            if k in CONTINUOS:
                lo, hi = CONTINUOS[k]
                c[k] = round(float(lo + u[i, j] * (hi - lo)), 3)
            else:
                c[k] = BINARIOS[k][0] if u[i, j] < 0.5 else BINARIOS[k][1]
        if c["MIN_ROOM_SIZE"] > c["MAX_ROOM_SIZE"]:  # no ocurre con estos intervalos
            raise ValueError(c)
        configs.append(c)
    return configs


def resumir(configs, filas, semillas, tamano):
    from scipy.stats import spearmanr, wilcoxon, binomtest
    por = {}
    for f in filas:
        if f["tamano"] != tamano:
            continue
        por.setdefault(f["config"], {m: 0 for m in METODOS})
        por[f["config"]][f["metodo"]] += bool(f["valida"])
    ids = sorted(por)
    sg = np.array([por[i]["shape_grammar"] for i in ids])
    pp = np.array([por[i]["partition_pack"] for i in ids])
    bsp = np.array([por[i]["bsp_baseline"] for i in ids])
    d = sg - pp
    gana, empata, pierde = int((d > 0).sum()), int((d == 0).sum()), int((d < 0).sum())
    nz = d[d != 0]
    total = len(ids) * semillas
    res = {
        "tamano": tamano,
        "configuraciones": len(ids),
        "semillas_por_configuracion": semillas,
        "validas_totales": {"bsp_baseline": int(bsp.sum()), "partition_pack": int(pp.sum()), "shape_grammar": int(sg.sum()), "n": total},
        "tasa_total": {m: float(v) / total for m, v in (("bsp_baseline", bsp.sum()), ("partition_pack", pp.sum()), ("shape_grammar", sg.sum()))},
        "ic95_total": {m: wilson(int(v), total) for m, v in (("bsp_baseline", bsp.sum()), ("partition_pack", pp.sum()), ("shape_grammar", sg.sum()))},
        "sg_vs_pp": {"gana": gana, "empata": empata, "pierde": pierde,
                     "ic95_gana_entre_no_empates": wilson(gana, gana + pierde) if gana + pierde else None,
                     "signo_p": binomtest(gana, gana + pierde, 0.5).pvalue if gana + pierde else None,
                     "wilcoxon_p": float(wilcoxon(nz).pvalue) if len(nz) else None,
                     "diferencia_mediana_planos": float(np.median(d)),
                     "diferencia_cuartiles": [float(np.percentile(d, 25)), float(np.percentile(d, 75))]},
        "configuraciones_con_sg_menor_80": int((sg < 0.8 * semillas).sum()),
        "configuraciones_con_pp_menor_80": int((pp < 0.8 * semillas).sum()),
    }
    # Qué parámetros explican la diferencia (correlación de rangos; descriptiva).
    efectos = {}
    for k in list(CONTINUOS) + list(BINARIOS):
        x = np.array([float(configs[i][k]) for i in ids])
        efectos[k] = {
            "spearman_diferencia": float(spearmanr(x, d).statistic),
            "spearman_sg": float(spearmanr(x, sg).statistic),
            "spearman_pp": float(spearmanr(x, pp).statistic),
        }
    res["efectos"] = efectos
    res["peores_para_sg"] = [dict(config=i, sg=int(por[i]["shape_grammar"]), pp=int(por[i]["partition_pack"]),
                                  parametros=configs[i]) for i in sorted(ids, key=lambda i: por[i]["shape_grammar"] - por[i]["partition_pack"])[:8]]
    return res


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", required=True)
    ap.add_argument("--configuraciones", type=int, default=200)
    ap.add_argument("--semillas", type=int, default=30)
    ap.add_argument("--procesos", type=int, default=max(1, (os.cpu_count() or 2) - 4))
    a = ap.parse_args()
    out = Path(a.out)
    if out.exists():
        raise SystemExit("Usa una carpeta nueva; las corridas anteriores no se sobrescriben.")
    out.mkdir(parents=True)
    rng = np.random.default_rng(SEMILLA_MUESTREO)
    configs = hipercubo(a.configuraciones, rng)
    semillas = list(range(SEMILLA_INICIAL, SEMILLA_INICIAL + a.semillas))
    json.dump({"semilla_muestreo": SEMILLA_MUESTREO, "intervalos": CONTINUOS, "binarios": {k: list(v) for k, v in BINARIOS.items()},
               "semillas": [semillas[0], semillas[-1]], "tamanos": TAMANOS, "configuraciones": configs},
              open(out / "diseno.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    tareas, etiquetas = [], []
    for t in TAMANOS:
        for i, c in enumerate(configs):
            for m in METODOS:
                for s in semillas:
                    tareas.append((m, s, t, c, False))
                    etiquetas.append(i)
    inicio = time.time()
    filas = _ejecutar(tareas, a.procesos)
    for f, i in zip(filas, etiquetas):
        f["config"] = i
    with open(out / "filas.jsonl", "w", encoding="utf-8") as fh:
        for f in filas:
            fh.write(json.dumps(f, ensure_ascii=False) + "\n")
    resumen = {"segundos": round(time.time() - inicio, 1), "corridas": len(filas),
               "por_tamano": [resumir(configs, filas, len(semillas), t) for t in TAMANOS]}
    json.dump(resumen, open(out / "resumen.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print(json.dumps(resumen, ensure_ascii=False, indent=1)[:6000])


if __name__ == "__main__":
    main()

"""Sensibilidad de la selección a los pesos de los criterios (análisis posterior).

La tesis elige Shape Grammar con una prioridad declarada (validez técnica al
ampliar el mapa). Aquí se recorre el simplex completo de pesos y se registra qué
método obtiene la mayor puntuación ponderada, para dos contextos:

- ``mapas_grandes``: criterios a 80 m del benchmark oficial (calidad = validez
  técnica, controlabilidad = perfil espacial, diversidad en métricas de salidas
  válidas, eficiencia = mediana de ms) más la validez a 50 m.
- ``mapa_20m``: perfil espacial, cumplimiento automático de C01, diversidad geométrica y
  eficiencia a 20 m (la validez técnica es 100 % en los tres métodos y no
  discrimina).

Cada criterio se normaliza de dos maneras: mín-máx entre los tres métodos
(mejor = 1, peor = 0) y razón respecto del mejor. El simplex se recorre con una
rejilla de paso 1/40 (todas las combinaciones de pesos no negativos que suman 1).

Uso:
    python -X utf8 tools/pesos_seleccion.py <criterios_final.json> <c01_r2_summary.json> <salida.json>
"""
from __future__ import annotations

import itertools
import json
import sys
from pathlib import Path

METODOS = ("bsp_baseline", "partition_pack", "shape_grammar")
PASO = 40


def rejilla(k: int, n: int = PASO):
    for c in itertools.combinations(range(n + k - 1), k - 1):
        partes, prev = [], -1
        for x in c:
            partes.append(x - prev - 1)
            prev = x
        partes.append(n + k - 2 - prev)
        yield [p / n for p in partes]


def normalizar(valores: dict, mayor_mejor: bool, modo: str):
    v = {m: float(valores[m]) for m in METODOS}
    if modo == "minmax":
        lo, hi = min(v.values()), max(v.values())
        if hi == lo:
            return {m: 1.0 for m in METODOS}
        return {m: ((x - lo) if mayor_mejor else (hi - x)) / (hi - lo) for m, x in v.items()}
    mejor = max(v.values()) if mayor_mejor else min(v.values())
    return {m: (x / mejor if mayor_mejor else mejor / x) if x else 0.0 for m, x in v.items()}


def barrer(criterios: dict, modo: str, foco: str | None = None):
    nombres = list(criterios)
    norm = {c: normalizar(criterios[c]["valores"], criterios[c]["mayor_mejor"], modo) for c in nombres}
    gana = {m: 0 for m in METODOS}
    total = 0
    por_foco = {}
    for w in rejilla(len(nombres)):
        punt = {m: sum(wi * norm[c][m] for wi, c in zip(w, nombres)) for m in METODOS}
        mejor = max(punt.values())
        ganadores = [m for m in METODOS if abs(punt[m] - mejor) < 1e-12]
        for m in ganadores:
            gana[m] += 1 / len(ganadores)
        total += 1
        if foco:
            wf = round(w[nombres.index(foco)], 3)
            d = por_foco.setdefault(wf, {m: 0.0 for m in METODOS} | {"n": 0})
            for m in ganadores:
                d[m] += 1 / len(ganadores)
            d["n"] += 1
    res = {"combinaciones": total, "fraccion_gana": {m: gana[m] / total for m in METODOS}, "normalizados": norm}
    if foco:
        filas = []
        for wf in sorted(por_foco):
            d = por_foco[wf]
            filas.append({"peso": wf, **{m: d[m] / d["n"] for m in METODOS}})
        res["por_peso_de_" + foco] = filas
        umbral = next((f["peso"] for f in filas if f["shape_grammar"] >= 0.5), None)
        res["peso_minimo_para_que_sg_gane_en_la_mayoria"] = umbral
    return res


def huellas(casos):
    return {c["caseId"]: c["geometry_sha256"] for c in casos}


def main():
    crit, c01, salida = (Path(x) for x in sys.argv[1:4])
    d = json.load(open(crit, encoding="utf-8"))
    g = d["grupos"]
    grandes = {
        "validez_80m": {"valores": {m: g[f"{m}@80"]["calidad"]["p"] for m in METODOS}, "mayor_mejor": True},
        "validez_50m": {"valores": {m: g[f"{m}@50"]["calidad"]["p"] for m in METODOS}, "mayor_mejor": True},
        "perfil_80m": {"valores": {m: g[f"{m}@80"]["controlabilidad"]["p"] for m in METODOS}, "mayor_mejor": True},
        "diversidad_80m": {"valores": {m: g[f"{m}@80"]["diversidad_metricas_validos"]["valor"] for m in METODOS}, "mayor_mejor": True},
        "tiempo_80m": {"valores": {m: g[f"{m}@80"]["eficiencia_mediana_ms"]["valor"] for m in METODOS}, "mayor_mejor": False},
    }
    s = json.load(open(c01, encoding="utf-8-sig"))
    casos = s["cases"]
    n = {m: sum(c["algorithm"] == m for c in casos) for m in METODOS}
    if any(n[m] != 100 or d['diversidad_geometrica_20m'][m]['n'] != n[m] for m in METODOS):
        raise ValueError('Se requieren las mismas 100 entradas por método en C01-R2 y diversidad.')
    if d.get('c01_r2_huellas') != huellas(casos):
        raise ValueError('No coinciden las geometrías de C01-R2 y de diversidad. Usa reproducir_pesos_r2.py.')
    perfil = {m: sum(bool(c.get("spatial_profile")) for c in casos if c["algorithm"] == m) / n[m] for m in METODOS}
    prep = {m: sum(bool(c.get("automatic_pass")) for c in casos if c["algorithm"] == m) / n[m] for m in METODOS}
    tiempo = {r["algorithm"]: r["mean_generation_ms"] for r in s["summary"]}
    chico = {
        "perfil_20m": {"valores": perfil, "mayor_mejor": True},
        "c01_20m": {"valores": prep, "mayor_mejor": True},
        "diversidad_geometrica_20m": {"valores": {m: d["diversidad_geometrica_20m"][m]["valor"] for m in METODOS}, "mayor_mejor": True},
        "tiempo_20m": {"valores": tiempo, "mayor_mejor": False},
    }
    out = {"fuentes": {"criterios": str(crit), "c01": str(c01)}, "paso_rejilla": 1 / PASO,
           "mapas_grandes": {"criterios": grandes,
                             "minmax": barrer(grandes, "minmax", "validez_80m"),
                             "razon": barrer(grandes, "razon", "validez_80m")},
           "mapa_20m": {"criterios": chico,
                        "minmax": barrer(chico, "minmax", "perfil_20m"),
                        "razon": barrer(chico, "razon", "perfil_20m")}}
    json.dump(out, open(salida, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    for ctx in ("mapas_grandes", "mapa_20m"):
        for modo in ("minmax", "razon"):
            r = out[ctx][modo]
            print(ctx, modo, {m: round(v, 3) for m, v in r["fraccion_gana"].items()},
                  "umbral SG:", r.get("peso_minimo_para_que_sg_gane_en_la_mayoria"))


if __name__ == "__main__":
    main()

"""Comparación con varios criterios de evaluación de generadores (análisis posterior).

Adapta calidad, diversidad y controlabilidad del PCG Benchmark (Khalifa et al.,
2025) al estudio de planos. Las medidas concretas y la eficiencia son propias.

- Calidad: proporción de planos técnicamente válidos (``valid_technical``).
- Controlabilidad: proporción de planos que cumplen el perfil espacial pedido
  (``meets_layout_profile``: tamaños de habitación, retícula, corredor troncal,
  ciclo, recinto dominante y recinto anidado).
- Diversidad en métricas: distancia euclídea promedio entre pares de planos del
  mismo grupo, sobre cinco métricas espaciales continuas en [0, 1], dividida
  entre la raíz del número de métricas para quedar en [0, 1]. Se excluye la
  coherencia de corredores en el análisis principal sobre salidas válidas.
  Se compara con seis métricas sobre esas mismas salidas y, por separado,
  con ambos conjuntos de métricas sobre todas las salidas.
- Diversidad geométrica: en los 90 planos de 20 m con geometría completa,
  fracción de celdas distintas entre pares de planos rasterizados a 0.25 m
  (habitación, corredor u otro), tomando el mínimo sobre las ocho simetrías del
  cuadrado para no contar como distintos planos girados o reflejados
  (adaptación propia de una opción de distancia visual descrita por Beukman
  et al., 2022, al tratar la novedad).
- Eficiencia: mediana de ``generation_ms``.

Intervalos: Wilson al 95 % para proporciones; bootstrap percentil (B = 2000,
semilla 20261209) para diversidad y mediana, remuestreando planos y omitiendo
los pares formados por el mismo plano original.

Uso:
  python tools/criterios_multiples.py <per_seed_metrics_combined.csv> <carpeta_entradas_20m> <salida.json>
"""

from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import numpy as np

Z = 1.959963984540054
B = 2000
SEMILLA = 20261209
METRICAS = [
    "m_longitudinal_visibility_proxy",
    "m_geometric_exposure_index",
    "m_topological_composite_index",
    "m_alignment_diversity",
    "e_useful_area_ratio",
]
COHERENCIA = "e_branch_trunk_connection"
ALGORITMOS = ["bsp_baseline", "partition_pack", "shape_grammar"]
CELDA = 0.25


def wilson(k: int, n: int) -> tuple[float, float]:
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return c - h, c + h


def es_verdadero(v: str) -> bool:
    return str(v).strip().lower() in ("1", "1.0", "true")


def diversidad_pares(D: np.ndarray, idx: np.ndarray | None = None) -> float:
    """Promedio de D[i, j] sobre pares i < j (con remuestreo, omite pares del mismo plano)."""
    if idx is None:
        n = D.shape[0]
        iu = np.triu_indices(n, 1)
        return float(D[iu].mean())
    sub = D[np.ix_(idx, idx)]
    mismo = idx[:, None] == idx[None, :]
    iu = np.triu_indices(len(idx), 1)
    valores = sub[iu][~mismo[iu]]
    return float(valores.mean())


def ic_bootstrap(D: np.ndarray, rng: np.random.Generator) -> tuple[float, float]:
    n = D.shape[0]
    est = [diversidad_pares(D, rng.integers(0, n, n)) for _ in range(B)]
    return float(np.percentile(est, 2.5)), float(np.percentile(est, 97.5))


def matriz_euclidea(X: np.ndarray) -> np.ndarray:
    dif = X[:, None, :] - X[None, :, :]
    return np.sqrt((dif ** 2).sum(-1)) / math.sqrt(X.shape[1])


def rasterizar(plano: dict) -> np.ndarray:
    b = plano["meta"]["bounds"]
    lado = float(b["max_x"]) - float(b["min_x"])
    n = int(round(lado / CELDA))
    m = np.zeros((n, n), dtype=np.int8)

    def pintar(r, valor):
        x0 = int(round(r["x"] / CELDA)); y0 = int(round(r["y"] / CELDA))
        x1 = int(round((r["x"] + r["w"]) / CELDA)); y1 = int(round((r["y"] + r["h"]) / CELDA))
        m[max(y0, 0):min(y1, n), max(x0, 0):min(x1, n)] = valor

    for c in plano["corridors"]:
        pintar(c, 2)
    for h in plano["rooms"]:
        pintar(h, 1)
    return m


def simetrias(m: np.ndarray) -> list[np.ndarray]:
    out = []
    for k in range(4):
        r = np.rot90(m, k)
        out += [r, np.fliplr(r)]
    return out


def matriz_geometrica(planos: list[np.ndarray]) -> np.ndarray:
    n = len(planos)
    D = np.zeros((n, n))
    sims = [simetrias(p) for p in planos]
    for i in range(n):
        for j in range(i + 1, n):
            d = min(float((planos[i] != s).mean()) for s in sims[j])
            D[i, j] = D[j, i] = d
    return D


def main(csv_path: str, entradas: str, salida: str) -> None:
    rng = np.random.default_rng(SEMILLA)
    filas = list(csv.DictReader(open(csv_path, encoding="utf-8")))
    grupos: dict[tuple[str, int], list[dict]] = {}
    for f in filas:
        grupos.setdefault((f["algorithm"], int(float(f["map_size"]))), []).append(f)

    resultado: dict = {
        "fuente": csv_path.replace("\\", "/"),
        "criterios": "Adaptación propia de calidad, controlabilidad, diversidad y eficiencia",
        "bootstrap": {"B": B, "semilla": SEMILLA},
        "metricas_diversidad": METRICAS,
        "grupos": {},
        "diversidad_geometrica_20m": {},
    }
    for alg in ALGORITMOS:
        for tam in (50, 80):
            g = grupos[(alg, tam)]
            n = len(g)
            kq = sum(es_verdadero(f["valid_technical"]) for f in g)
            kc = sum(es_verdadero(f["meets_layout_profile"]) for f in g)
            X = np.array([[float(f[m]) for m in METRICAS] for f in g])
            Xc = np.array([[float(f[m]) for m in METRICAS + [COHERENCIA]] for f in g])
            D = matriz_euclidea(X)
            Dc = matriz_euclidea(Xc)
            validos = np.array([es_verdadero(f["valid_technical"]) for f in g])
            Dv = matriz_euclidea(X[validos])
            # Mantener la misma selección y el orden histórico del remuestreo.
            Dcv = matriz_euclidea(Xc[validos])
            rng_cv = np.random.default_rng(np.random.SeedSequence([SEMILLA, ALGORITMOS.index(alg), tam]))
            t = np.array([float(f["generation_ms"]) for f in g])
            med = [float(np.median(t[rng.integers(0, n, n)])) for _ in range(B)]
            resultado["grupos"][f"{alg}@{tam}"] = {
                "n": n,
                "calidad": {"k": kq, "p": kq / n, "ic95": wilson(kq, n)},
                "controlabilidad": {"k": kc, "p": kc / n, "ic95": wilson(kc, n)},
                "diversidad_metricas": {"valor": diversidad_pares(D), "ic95": ic_bootstrap(D, rng)},
                "diversidad_metricas_validos": {"n": int(validos.sum()), "valor": diversidad_pares(Dv), "ic95": ic_bootstrap(Dv, rng)},
                "diversidad_metricas_validos_con_coherencia": {
                    "n": int(validos.sum()), "valor": diversidad_pares(Dcv),
                    "ic95": ic_bootstrap(Dcv, rng_cv),
                    "semilla_componentes": [SEMILLA, ALGORITMOS.index(alg), tam],
                },
                "diversidad_metricas_con_coherencia": {"valor": diversidad_pares(Dc), "ic95": ic_bootstrap(Dc, rng)},
                "eficiencia_mediana_ms": {"valor": float(np.median(t)), "ic95": (float(np.percentile(med, 2.5)), float(np.percentile(med, 97.5)))},
            }

    base = Path(entradas)
    for alg in ALGORITMOS:
        carpetas = sorted(p for p in base.iterdir() if p.is_dir() and p.name.startswith(alg + "_"))
        planos = [rasterizar(json.loads((p / "response.json").read_text(encoding="utf-8"))) for p in carpetas]
        D = matriz_geometrica(planos)
        resultado["diversidad_geometrica_20m"][alg] = {
            "n": len(planos),
            "celda_m": CELDA,
            "valor": diversidad_pares(D),
            "ic95": ic_bootstrap(D, rng),
        }

    Path(salida).write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(resultado, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])

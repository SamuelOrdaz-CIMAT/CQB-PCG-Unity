"""Intervalos al 95 % de diferencias entre grupos del benchmark oficial (análisis posterior).

Uso: python tools/ic_diferencias.py <per_seed_metrics_combined.csv> <salida.json>
Se supone independencia entre grupos. Las semillas comunes por sí solas no
acreditan independencia ni emparejamiento. Proporciones:
Newcombe (híbrido de Wilson, método 10). Diferencias de diferencias y medias:
bootstrap percentil, B=10000, semilla 20261209.
"""
import csv, json, math, sys
import numpy as np

Z = 1.959963984540054
B = 10000
SEED = 20261209


def wilson(k, n):
    p = k / n
    d = 1 + Z * Z / n
    c = (p + Z * Z / (2 * n)) / d
    h = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return c - h, c + h


def newcombe(k1, n1, k2, n2):
    """IC de p1 - p2 (Newcombe 1998, método 10)."""
    p1, p2 = k1 / n1, k2 / n2
    l1, u1 = wilson(k1, n1)
    l2, u2 = wilson(k2, n2)
    d = p1 - p2
    lo = d - math.sqrt((p1 - l1) ** 2 + (u2 - p2) ** 2)
    hi = d + math.sqrt((u1 - p1) ** 2 + (p2 - l2) ** 2)
    return d, lo, hi


def main(path, out):
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    g = {}
    for r in rows:
        key = (r["algorithm"], int(float(r["map_size"])))
        g.setdefault(key, []).append(r)
    algs = sorted({a for a, _ in g})
    rng = np.random.default_rng(SEED)

    def col(a, s, c):
        return np.array([float(r[c]) for r in g[(a, s)]])

    def valid(a, s):
        return col(a, s, "valid_technical") if g[(a, s)][0]["valid_technical"] not in ("True", "False") else np.array([r["valid_technical"] == "True" for r in g[(a, s)]], float)

    def boot_mean(x):
        idx = rng.integers(0, len(x), (B, len(x)))
        return x[idx].mean(axis=1)

    res = {"metodo": __doc__.strip(), "fuente": path, "B": B, "semilla": SEED,
           "cambio_validez_80_menos_50": {}, "diferencia_de_cambios_validez": {},
           "cambio_coherencia_80_menos_50": {}, "diferencia_carga_reparacion": {}}
    bv = {}
    for a in algs:
        v50, v80 = valid(a, 50), valid(a, 80)
        d, lo, hi = newcombe(int(v80.sum()), len(v80), int(v50.sum()), len(v50))
        res["cambio_validez_80_menos_50"][a] = {"k50": int(v50.sum()), "k80": int(v80.sum()), "dif": d, "ic95": [lo, hi]}
        bv[a] = boot_mean(v80) - boot_mean(v50)
        c50, c80 = col(a, 50, "e_branch_trunk_connection"), col(a, 80, "e_branch_trunk_connection")
        bc = boot_mean(c80) - boot_mean(c50)
        res["cambio_coherencia_80_menos_50"][a] = {"dif": float(c80.mean() - c50.mean()), "ic95": list(np.percentile(bc, [2.5, 97.5]))}
    for a in algs:
        for b in algs:
            if a < b:
                x = bv[a] - bv[b]
                v = lambda q, s: valid(q, s).mean()
                est = (v(a, 80) - v(a, 50)) - (v(b, 80) - v(b, 50))
                res["diferencia_de_cambios_validez"][f"{a} - {b}"] = {"dif": est, "ic95": list(np.percentile(x, [2.5, 97.5]))}
    for s in (50, 80):
        for a in algs:
            for b in algs:
                if a < b:
                    xa, xb = col(a, s, "m_repair_burden"), col(b, s, "m_repair_burden")
                    x = boot_mean(xa) - boot_mean(xb)
                    res["diferencia_carga_reparacion"][f"{s} m: {a} - {b}"] = {"dif": float(xa.mean() - xb.mean()), "ic95": list(np.percentile(x, [2.5, 97.5]))}
    json.dump(res, open(out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

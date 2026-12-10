"""Recalcula N02-R1 sobre entradas conservadas, sin regenerar geometrías.

Conserva N02 original, compara cada resultado y registra la corrección de
conectividad y el nombre preciso del indicador de componente principal.
Uso: python -B -m tools.reconcile_n02_revision --output DIR
"""
from __future__ import annotations

import argparse
import contextlib
import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path
from unittest.mock import patch

from tools import n02_navegabilidad as n02
from tools import n02_puertas as puertas


ROOT = Path(__file__).resolve().parents[1]
FIELD_RENAMES = {
    "habitaciones_con_alternativa": "habitaciones_persistentes_componente_principal",
    "frac_habitaciones_con_alternativa": "frac_habitaciones_persistentes_componente_principal",
    "planos_con_alguna_alternativa": "planos_con_habitaciones_persistentes",
}


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def write(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def hashes(folder):
    return {str(p.relative_to(folder)): sha(p) for p in sorted(folder.rglob("*")) if p.is_file()}


def canonical_key(k):
    for old, new in sorted(FIELD_RENAMES.items(), key=lambda x: -len(x[0])):
        if k.startswith(old):
            return new + k[len(old):]
    return k


def differences(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        a = {canonical_key(k): v for k, v in a.items()}
        b = {canonical_key(k): v for k, v in b.items()}
        out = []
        for k in sorted(set(a) | set(b)):
            if k in {"provenance", "procedencia"}:
                continue
            if k not in a or k not in b:
                out.append({"field": f"{path}/{k}", "before": a.get(k), "after": b.get(k)})
            else:
                out.extend(differences(a[k], b[k], f"{path}/{k}"))
        return out
    if a != b:
        return [{"field": path, "before": a, "after": b}]
    return []


def csv_differences(before, after, keys):
    def rows(p):
        with p.open(encoding="utf-8-sig", newline="") as fh:
            r = [{canonical_key(k): v for k, v in row.items()} for row in csv.DictReader(fh)]
        return {tuple(row[k] for k in keys): row for row in r}
    a, b = rows(before), rows(after)
    if set(a) != set(b):
        raise ValueError(f"Cambió el conjunto de casos: {before}")
    out = []
    for key in sorted(a):
        for field in sorted(set(a[key]) | set(b[key])):
            if a[key].get(field) != b[key].get(field):
                out.append({"case": list(key), "field": field, "before": a[key].get(field), "after": b[key].get(field)})
    return {"rows": len(a), "differences": out}


def run(original, n01, output):
    if (output / "CONTROL_RECONCILIACION.json").exists():
        raise FileExistsError("La revisión ya existe; usar otra salida para conservarla.")
    output.mkdir(parents=True, exist_ok=True)
    protected = hashes(original)
    official = {str(p.relative_to(ROOT)): sha(p) for p in (ROOT / "sweep_results").rglob("*") if p.is_file()}
    expected = json.loads((original / "entradas_sha256.json").read_text(encoding="utf-8"))
    for case, h in expected.items():
        if sha(original / "entradas" / case / "response.json") != h:
            raise ValueError(f"Entrada no coincide: {case}")
    write(output / "ENTRADAS_ORIGINALES.json", expected)
    protocol = {
        "revision": n02.CONNECTIVITY_REVISION, "date": "2026-12-10",
        "original_protocol": str(original / "PROTOCOLO_N02.json"),
        "nature": "Corrección posterior de implementación y precisión terminológica. No es una ejecución prospectiva nueva.",
        "changes": ["Componentes de cuatro vecinos, equivalentes a A* de ocho vecinos sin cortar esquinas.",
                    "El indicador de habitaciones mide permanencia en la componente principal; no rutas alternativas desde un origen fijo."],
        "unchanged": ["90 JSON", "diámetros", "margen", "retículas", "semillas bootstrap", "A*", "reglas geométricas", "casos históricos", "C01", "N01"],
        "input_folder": str(original / "entradas"),
    }
    write(output / "PROTOCOLO_CORRECCION.json", protocol)
    print("N02-R1: recalculando resultados de las 90 entradas", flush=True)
    with (output / "navegabilidad.log").open("w", encoding="utf-8") as log, contextlib.redirect_stdout(log):
        result = n02.run(original / "entradas", output / "resultados", n01)
    print("N02-R1: comprobando cierres individuales", flush=True)
    with (output / "puertas.log").open("w", encoding="utf-8") as log, contextlib.redirect_stdout(log):
        doors = puertas.ejecutar(original, output / "puertas_cerradas")

    print("N02-R1: sensibilidad de resolución y casos restrictivos", flush=True)
    sens = {"note": "Reevaluación posterior N02-R1 con conectividad reconciliada; retículas 0.05 y 0.025 m.",
            "geometric_bound_m": 0.753, "summary": {}, "per_case": {"0.05": {}, "0.025": {}}}
    with (output / "resultados/resultados_por_plano.csv").open(encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh):
            if not r["control"]:
                sens["per_case"]["0.05"][r["case"]] = float(r["max_diameter_all_m"])
    for f in sorted((original / "entradas").glob("*/response.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        L = n02.Layout(data, grid=0.025)
        sens["per_case"]["0.025"][f.parent.name] = round(n02.max_diameter(L, range(len(L.rooms))), 4)
    for grid, vals in sens["per_case"].items():
        for alg in sorted(result["per_method"]):
            v = [d for case, d in vals.items() if case.startswith(alg + "_")]
            sens["summary"][f"{grid}:{alg}"] = {"median": round(n02.median(v), 4), "min": min(v),
                                                    "n_ge_0.70": sum(d >= 0.70 for d in v), "n_lt_0.50": sum(d < 0.50 for d in v)}
    write(output / "resultados/SENSIBILIDAD_RETICULA_POSTERIOR.json", sens)
    old_diag = json.loads((original / "resultados/DIAGNOSTICO_PEORES_CASOS_POSTERIOR.json").read_text(encoding="utf-8"))
    diag = {"note": "Casos restrictivos del diagnóstico original reevaluados con N02-R1.", "cases": []}
    for c in old_diag["cases"]:
        data = json.loads((original / "entradas" / c["case"] / "response.json").read_text(encoding="utf-8"))
        L = n02.Layout(data)
        with patch.object(n02, "panel_segments", return_value=[]):
            no_panels = n02.Layout(data)
        diag["cases"].append({**c, "max_diameter_all_m_with_panels": round(n02.max_diameter(L, range(len(L.rooms))), 3),
                              "without_panels": round(n02.max_diameter(no_panels, range(len(no_panels.rooms))), 3)})
    write(output / "resultados/DIAGNOSTICO_PEORES_CASOS_POSTERIOR.json", diag)

    old_result = json.loads((original / "resultados/RESULTADOS_N02.json").read_text(encoding="utf-8"))
    old_doors = json.loads((original / "puertas_cerradas/RESULTADOS_PUERTAS.json").read_text(encoding="utf-8"))
    old_sens = json.loads((original / "resultados/SENSIBILIDAD_RETICULA_POSTERIOR.json").read_text(encoding="utf-8"))
    comparison = {
        "navegabilidad": csv_differences(original / "resultados/resultados_por_plano.csv", output / "resultados/resultados_por_plano.csv", ["case", "control", "diameter_m"]),
        "puertas": csv_differences(original / "puertas_cerradas/puertas_por_cierre.csv", output / "puertas_cerradas/puertas_por_cierre.csv", ["caso", "puerta", "diametro_m"]),
        "resumen_puertas": csv_differences(original / "puertas_cerradas/resumen_por_plano.csv", output / "puertas_cerradas/resumen_por_plano.csv", ["caso", "diametro_m"]),
        "estadisticas_navegabilidad": differences(old_result, result),
        "estadisticas_puertas": differences(old_doors, doors),
        "sensibilidad": differences(old_sens["per_case"], sens["per_case"]),
        "field_renames": FIELD_RENAMES,
    }
    write(output / "COMPARACION_CON_ORIGINAL.json", comparison)
    print("N02-R1: ejecutando suite de pruebas", flush=True)
    tests = subprocess.run([sys.executable, "-B", "-m", "unittest", "discover", "-s", "tests", "-v"], cwd=ROOT, capture_output=True)
    (output / "pruebas.txt").write_bytes(tests.stdout + tests.stderr)
    if tests.returncode:
        raise RuntimeError("Fallaron pruebas; ver pruebas.txt")
    if hashes(original) != protected:
        raise RuntimeError("Se alteró N02 original")
    if {str(p.relative_to(ROOT)): sha(p) for p in (ROOT / "sweep_results").rglob("*") if p.is_file()} != official:
        raise RuntimeError("Se alteró evidencia histórica")
    control = {"revision": n02.CONNECTIVITY_REVISION, "status": "checked", "inputs": len(expected),
               "original_N02_unchanged": True, "historical_sweep_unchanged": True,
               "numeric_differences": {k: len(v["differences"]) if isinstance(v, dict) and "differences" in v else len(v)
                                       for k, v in comparison.items() if k != "field_renames"},
               "tests": {"returncode": tests.returncode, "log": "pruebas.txt"},
               "files": hashes(output)}
    write(output / "CONTROL_RECONCILIACION.json", control)
    print(json.dumps({k: v for k, v in control.items() if k != "files"}, ensure_ascii=False, indent=2), flush=True)
    return control


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--original", type=Path, default=ROOT / "output/navegabilidad_N02_20261209")
    ap.add_argument("--n01", type=Path, default=ROOT / "output/navegacion_N01_20261209/RESULTADOS_N01.json")
    ap.add_argument("--output", type=Path, required=True)
    a = ap.parse_args()
    run(a.original.resolve(), a.n01.resolve(), a.output.resolve())

"""Recalcula la diversidad de las 300 entradas C01-R2 y el barrido de pesos."""
import argparse
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import c01_study, criterios_multiples, robustez_benchmark
from tools.benchmark_algorithms import _run_generation
from utils.exporter import compute_bounds


def preparar(casos, base):
    claves = {(m, s) for m in c01_study.ALGORITHMS for s in range(3000, 3100)}
    if len(casos) != len(claves) or {(c["algorithm"], c["seed"]) for c in casos} != claves:
        raise ValueError("Se requieren exactamente las 300 entradas de C01-R2.")
    huellas = {}
    for c in casos:
        metodo, semilla = c["algorithm"], c["seed"]
        clave = f"{metodo}_{semilla}"
        np.random.seed(semilla)
        rooms, corridors, doors, *_ = _run_generation(semilla, {"MAP_SIZE": 20.0}, metodo)
        plano = dict(rooms=rooms, corridors=corridors, doors=doors,
                     meta=dict(bounds=compute_bounds(rooms + corridors)))
        huellas[clave] = c01_study.geometry_fingerprint(plano)
        if clave != c["caseId"] or huellas[clave] != c["geometry_sha256"]:
            raise ValueError(f"La geometría regenerada difiere en {clave}")
        c01_study.save(base / clave / "response.json", plano)
    return huellas


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--out", type=Path, required=True)
    out = ap.parse_args().out.resolve()
    if out.exists():
        ap.error("Usa una carpeta nueva.")
    resumen = ROOT / "docs/c01_r2/summary.json"
    casos = c01_study.load(resumen)["cases"]
    robustez_benchmark.cargar_oficial()
    with tempfile.TemporaryDirectory() as temp:
        hashes = preparar(casos, Path(temp))
        out.mkdir(parents=True)
        destino = out / "criterios_final.json"
        criterios_multiples.main(str(robustez_benchmark.OFICIAL), temp, str(destino))
    datos = c01_study.load(destino)
    datos["fuente"] = robustez_benchmark.OFICIAL.relative_to(ROOT).as_posix()
    datos["c01_r2_huellas"] = hashes
    c01_study.save(destino, datos)
    subprocess.run([sys.executable, "-X", "utf8", "tools/pesos_seleccion.py",
                    str(destino), str(resumen.relative_to(ROOT)), str(out / "pesos.json")],
                   cwd=ROOT, check=True)
    pesos = c01_study.load(out / "pesos.json")
    pesos["fuentes"]["criterios"] = destino.name
    c01_study.save(out / "pesos.json", pesos)


if __name__ == "__main__":
    main()

"""Cotejo descriptivo de las entradas conservadas de C01-R1 y N02-R1."""

import csv
import hashlib
import json
from collections import Counter
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def index_by(rows, field):
    indexed = {}
    for row in rows:
        case = row[field]
        if case in indexed:
            raise ValueError(f"Identificador repetido: {case}")
        indexed[case] = row
    return indexed


def main():
    c01 = ROOT / "docs/c01_r2/revision1/summary.json"
    n02 = ROOT / "examples/N02"
    cases = index_by(json.loads(c01.read_text(encoding="utf-8-sig"))["cases"], "caseId")
    with (n02 / "revision_R1/resultados/resultados_por_plano.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        rows = index_by(
            (r for r in csv.DictReader(stream) if not r["control"] and float(r["diameter_m"]) == 0.5),
            "case",
        )
    if cases.keys() != rows.keys() or len(rows) != 90:
        raise ValueError("Se esperaban las mismas 90 solicitudes en ambos estudios")

    totals = Counter()
    exceptions = []
    for key, record in cases.items():
        row = rows[key]
        source = n02 / "original/entradas" / key / "response.json"
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        if not digest == row["input_sha256"] == record["input_sha256"]:
            raise ValueError(f"La entrada y sus huellas no coinciden en {key}")
        if type(record["automatic_pass"]) is not bool or type(record["technical"]) is not bool:
            raise ValueError(f"Estado de C01 sin determinar en {key}")
        if any(row[k] not in {"True", "False"} for k in ("pair_success", "reach_all")):
            raise ValueError(f"Estado de N02 sin determinar en {key}")
        complete = row["reach_all"] == "True"
        totals[record["automatic_pass"], complete] += 1
        totals["valid"] += record["technical"]
        totals["route"] += row["pair_success"] == "True"
        if not complete:
            rooms = int(row["rooms"])
            reachable = round(rooms * float(row["reach_fraction"]))
            exceptions.append(f"{key}: {reachable}/{rooms} habitaciones en la componente principal")

    unique = len({c["geometry_sha256"] for c in cases.values()})
    print(f"{len(rows)} solicitudes, {unique} geometrías distintas, diámetro 0.50 m")
    print(f"Validez técnica: {totals['valid']}. Ruta entre extremos: {totals['route']}.")
    print("C01-R1 | acceso total | acceso parcial")
    for passed, label in [(True, "Sí"), (False, "No")]:
        print(f"{label:6} | {totals[passed, True]:12} | {totals[passed, False]:14}")
    for message in exceptions:
        print(message)


if __name__ == "__main__":
    main()

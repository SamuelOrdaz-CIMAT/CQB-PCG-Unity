# N02 — Navegabilidad comparada para agentes móviles (9 dic 2026)

Estudio computacional fijado antes de calcular resultados (`PROTOCOLO_N02.json`, `CONGELAMIENTO_N02.json`).
90 distribuciones conservadas a 20 m (30 por implementación), agentes de disco de 0.30/0.50/0.70 m, puertas abiertas.

- Repetir: `python tools/n02_navegabilidad.py --inputs examples/N02/entradas --output <nueva_carpeta> --n01 docs/N01/RESULTADOS_N01.json`
- Figuras: `python -m tools.n02_figuras --n02 examples/N02 --output <carpeta>`
- Pruebas: `python -B -m unittest tests.test_n02_navigability`
- Resultados: `resultados/RESULTADOS_N02.json`, `resultados/resultados_por_plano.csv`
- Validación cruzada con Unity (N01): 30/30 coincidencias en existencia de ruta.
- Análisis posteriores (declarados): `resultados/SENSIBILIDAD_RETICULA_POSTERIOR.json`, `resultados/DIAGNOSTICO_PEORES_CASOS_POSTERIOR.json`.
- Cierre de una puerta a la vez (análisis posterior, 10 dic 2026): `puertas_cerradas/` (`RESULTADOS_PUERTAS.json`, `resumen_por_plano.csv`, `puertas_por_cierre.csv`). Repetir: `python -B -m tools.n02_puertas --n02 examples/N02 --output <carpeta>`; pruebas: `python -B -m unittest tests.test_n02_puertas`.
- Huellas: `entradas_sha256.json` y la columna de huella de `puertas_cerradas/resumen_por_plano.csv` corresponden a los archivos originales, con fin de línea CRLF. Este repositorio guarda los JSON con LF (`.gitattributes`), así que la huella de la copia descargada difiere aunque el contenido sea el mismo; convertir los fines de línea a CRLF devuelve los bytes originales.

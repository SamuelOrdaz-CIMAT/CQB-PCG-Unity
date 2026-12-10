# N02 — Navegabilidad comparada para agentes móviles (9 dic 2026)

Estudio computacional fijado antes de calcular resultados (`PROTOCOLO_N02.json`, `CONGELAMIENTO_N02.json`).
90 distribuciones conservadas a 20 m (30 por implementación), agentes de disco de 0.30/0.50/0.70 m, puertas abiertas.

- Repetir: `python tools/n02_navegabilidad.py --inputs output/navegabilidad_N02_20261209/entradas --output <nueva_carpeta> --n01 output/navegacion_N01_20261209/RESULTADOS_N01.json`
- Figuras: `python -m tools.n02_figuras --n02 output/navegabilidad_N02_20261209 --output <carpeta>`
- Pruebas: `python -B -m unittest tests.test_n02_navigability`
- Resultados: `resultados/RESULTADOS_N02.json`, `resultados/resultados_por_plano.csv`
- Validación cruzada con Unity (N01): 30/30 coincidencias en existencia de ruta.
- Análisis posteriores (declarados): `resultados/SENSIBILIDAD_RETICULA_POSTERIOR.json`, `resultados/DIAGNOSTICO_PEORES_CASOS_POSTERIOR.json`.
- Tesis vigente y fuentes para PRISM: `output/entrega_N02_OE7_20261209/` (194 páginas, con OE7).

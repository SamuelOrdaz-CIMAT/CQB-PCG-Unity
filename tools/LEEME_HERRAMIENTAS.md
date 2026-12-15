# Herramientas del proyecto

Todas se ejecutan desde la raíz del repositorio. Las entradas y resultados de N01 y N02 que se publican están en `examples/` y `docs/N01/`.

**No mover ni renombrar estos archivos.** Los manifiestos de las corridas oficiales y de N01, conservados en el paquete de entrega de la tesis, registran cada herramienta por ruta y huella SHA-256; moverlas rompería esa trazabilidad. Lo mismo vale para `utils/tactical_generator.py`, `utils/metrics_core.py`, `utils/tactical_repairs.py` y `unity/CQBFlow/Assets/Scripts/CQBLevelGenerator.cs`, que coinciden byte a byte con lo registrado.

## Vigentes: resultados de la tesis

| Herramienta | Para qué | Sección de la tesis |
|---|---|---|
| `benchmark_algorithms.py` | Corridas del experimento (100 semillas por implementación y tamaño) | Cap. 4 |
| `analyze_official_contract_v3.py` | Auditoría y resumen de las 600 corridas del contrato 3.0 | Cap. 4 |
| `analyze_contract_v3_sensitivity.py` | Sensibilidad a umbrales, pesos y omisión de comprobaciones | 4.6 |
| `ic_diferencias.py` | Intervalos de diferencias (análisis posterior) | Tabla 4.2 |
| `criterios_multiples.py` | Comparación con varios criterios (análisis posterior) | 4.7, Tabla 4.14 |
| `robustez_benchmark.py` | Reproducción de las 600 corridas, validez por tamaño y por configuración (análisis posterior) | 4.6, párrafo de robustez |
| `figura_robustez.py` | Figura de validez según el tamaño del mapa | Figura 4.7 |
| `figuras_tercias.py`, `figuras_criterios.py` | Figuras del Capítulo 4 | Cap. 4 |
| `c01_study.py`, `verify_c01_release.py` | Caso de uso C01 y comparación a 20 m | 5.4–5.5 |
| `c01_r2.py` | Revisión 2 de la comparación C01 (búsqueda de colocación ampliada, semillas 3000–3099); reutiliza `c01_study.py` sin modificarlo; ver `docs/c01_r2/` | Tabla 5.4 |
| `robustez_conjunta.py` | Variación conjunta de diez parámetros de configuración (hipercubo latino; análisis posterior); ver `docs/robustez_conjunta/` | 4.6, párrafo de robustez |
| `reproducir_pesos_r2.py`, `pesos_seleccion.py`, `barrido_umbrales.py` | Sensibilidad de la selección a los pesos de los criterios y a los umbrales del perfil de calidad (análisis posteriores); ver `docs/sensibilidad_seleccion/` | 4.6–4.7 |
| `n01_study.py` | Repetición de N01 en un proyecto Unity aislado | 5.6 |
| `n02_navegabilidad.py`, `n02_figuras.py` | Navegabilidad N02 y sus figuras | 5.7 |
| `n02_puertas.py` | Cierre de una puerta a la vez (análisis posterior); resultados en `examples/N02/original/puertas_cerradas/` y `examples/N02/revision_R1/puertas_cerradas/` | 5.7.4, Tabla 5.8 |
| `comprobaciones_cqb.py` | Comprobaciones documentales de los 390 planos de 20 m frente a fuentes sobre instalaciones de entrenamiento (accesos exteriores, puertas por habitación, pasillos sin salida, visual más larga, tamaño de habitación y diversidad; análisis descriptivo); ver `docs/comprobaciones_cqb/` | 5.5, Tabla 5.5 |
| `reconcile_n02_revision.py` | Revisión N02-R1: recalcula sobre los 90 JSON conservados, comprueba sus huellas y compara con el original; ver `examples/N02/LEEME.md` | 5.7 |
| `verify_geometry_revision.py` | Casos geométricos focales de la revisión r2 | A.5.1 |

## Vigentes: servicio y versión portable

| Herramienta | Para qué |
|---|---|
| `run_api.py` | Servidor local de planos que usa Unity |
| `servidor_portable.py` | Servidor empaquetado con PyInstaller para la versión portable |
| `verify_delivery.py` | Comprobación rápida de HTTP y generación (crea salidas de diagnóstico nuevas) |

## Históricas: se conservan por trazabilidad

| Herramienta | Por qué se conserva |
|---|---|
| `analyze_official_contract_v2.py` | Contrato 2.0, antecedente; registrada en los manifiestos de las corridas oficiales |
| `run_evaluation_pilot.py` | Piloto del contrato 3.0 (60 corridas) previo al experimento |
| `analyze_funnel_saturation.py`, `sample_fatal_funnels.py`, `preview_funnels.py` | Diagnóstico de cuellos de botella usado al diseñar las métricas |

## Exploración (no producen resultados de la tesis)

- `preview_map.py`: muestra un mapa con los tres algoritmos lado a lado.
- `plot_metrics_sheet.py`: láminas de métricas para presentaciones.

Las figuras de la tesis a partir de datos se regeneran con `tesis/scripts/` (lo usan las pruebas).

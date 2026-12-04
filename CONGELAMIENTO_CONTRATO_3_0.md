# Congelamiento del contrato de evaluacion 3.0

Fecha de congelamiento: 2026-08-12.

## Alcance

Este documento congela el contrato, la configuracion, los perfiles y las formulas que se utilizaran en las 600 corridas oficiales: 100 semillas por cada combinacion de tres generadores y dos escalas. No se modificaran despues de observar los resultados oficiales.

El contrato distingue cinco resultados:

1. `valid_technical`: factibilidad tecnica del objeto generado.
2. `meets_layout_profile`: cumplimiento del perfil espacial experimental.
3. `meets_exploratory_quality_profile`: cumplimiento de umbrales calibrados y exploratorios.
4. `valid_scenario`: cumplimiento del escenario runtime solicitado.
5. `accepted`: generacion, validez tecnica y escenario; el perfil exploratorio de calidad no interviene.

`valid_computational` se conserva exclusivamente como alias de compatibilidad de `valid_technical`.

## Verificacion previa

- Pruebas automatizadas: 29/29 aprobadas.
- Cobertura funcional: contrato compartido benchmark-API, constructos, fronteras, valores nulos, sensibilidad, compatibilidad y separacion entre validez tecnica y perfiles.
- Piloto: 60/60 corridas producidas, sin excepciones y sin metricas continuas centrales no calculables.
- Errores registrados en el piloto: 0.
- Corrida piloto conservada: `sweep_results/pilot_contract_v3/pilot_contract_v3_0_20260812T191634_089252Z`.
- Identificador integral del manifiesto piloto: `5b2c2fddcf1553525c1c4c607cd7a3b9691773a7aae071fc66f6d91ba19b506d`.
- Commit base registrado por el manifiesto: `376d1dc5aeb316c8867144a85f1982c8eac7b169`.
- El manifiesto registra el arbol de trabajo como modificado; la reproducibilidad se apoya en sus hashes por archivo y no solamente en el commit.

## Hallazgos del piloto

| Metodo | Escala | Validez tecnica | Perfil espacial | Calidad exploratoria |
| --- | ---: | ---: | ---: | ---: |
| BSP | 50 m | 0.80 | 0.40 | 1.00 |
| BSP | 80 m | 0.10 | 0.80 | 1.00 |
| Partition-Pack | 50 m | 1.00 | 1.00 | 0.90 |
| Partition-Pack | 80 m | 0.80 | 1.00 | 1.00 |
| Shape Grammar | 50 m | 1.00 | 0.90 | 0.90 |
| Shape Grammar | 80 m | 1.00 | 1.00 | 0.90 |

La ablacion muestra que el requisito de recinto anidado explica la mayor parte de los fallos del perfil espacial en el piloto. La tasa de calidad cambia al endurecer o flexibilizar 20 % sus umbrales. Estos resultados confirman que ambos son perfiles experimentales dependientes de decisiones de diseno, no condiciones de validez tecnica.

No se ajusta ningun criterio tras el piloto. En particular, no se elimina el requisito de recinto anidado ni se modifican los umbrales de calidad para favorecer a un metodo.

## Artefactos congelados

| Archivo | SHA-256 |
| --- | --- |
| `config.py` | `07937fba2a5e8d1b90c9e5327e174d85cdc99f0b8eca78d30ef4a4b3c9d0561e` |
| `utils/evaluation_contract.py` | `4449253a657f2bc7d5367fc5215f72a2d1a67269665c04edc7198e39c9e9c0b4` |
| `utils/metrics_core.py` | `1f4ee597e1ddf456873084d5f2c1db20e8a66d684478aaffd403d6f85de26028` |
| `tools/benchmark_algorithms.py` | `e8178ac661f801a6ed7e473139f26f4080f77fff4f3738444f1a68c71d6d4f84` |
| `tools/run_evaluation_pilot.py` | `8159ff6040095fb5a7a6fa61cfe29105e6f12caf60d946b3c4ed15ea73c1e6e6` |
| `tools/analyze_contract_v3_sensitivity.py` | `ea7e66fd5d4e305d0c421c791f8d482a9e1939194221a04724f8eef1660ba1f7` |
| `requirements-lock.txt` | `9c269b08828a8d79331909f82a424490cf8a50e52c14fa44945234c7c114447a` |

## Configuracion oficial

- Generadores: `bsp_baseline`, `partition_pack`, `shape_grammar`.
- Escalas: 50 m y 80 m.
- Semillas: 0-99.
- Corridas: 600.
- Perfil espacial: habitacion dominante, recinto anidado, corredor troncal y al menos un ciclo.
- Perfil runtime: ninguno durante el benchmark; por ello `valid_scenario=true`.
- Perfil de calidad: se calcula y reporta como exploratorio, separado de la validez tecnica.
- Radar: visualizacion exploratoria; no produce ranking ni decide el metodo seleccionado.

## Regla posterior

Despues de este congelamiento solo se permiten cambios en herramientas de analisis que no alteren los archivos congelados ni las salidas por semilla. Cualquier cambio en un artefacto congelado obliga a invalidar las corridas oficiales, repetir el piloto y generar un nuevo documento de congelamiento.

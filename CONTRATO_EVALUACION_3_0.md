# Contrato de evaluacion 3.0

Estado: implementado; congelamiento y experimento 3.0 conservados desde el
12 de agosto de 2026. Ver `CONGELAMIENTO_CONTRATO_3_0.md` y
`sweep_results/contract_v3/`.

El contrato 3.0 separa propiedades tecnicas observables de requisitos del perfil
experimental. Su objetivo es impedir que una decision de diseno del prototipo se
presente como requisito universal de validez.

## Estados principales

```text
generated
    El generador produjo una distribucion y termino el postproceso.

valid_config
    La configuracion necesaria para generar geometria es internamente coherente.

valid_structure
    La distribucion satisface exclusivamente las condiciones tecnicas generales.

valid_technical
    generated AND valid_config AND valid_structure.

meets_layout_profile
    Cumple los requisitos espaciales activados para el experimento.

meets_exploratory_quality_profile
    Cumple los umbrales calibrados del perfil exploratorio de calidad.

valid_scenario
    Cumple el escenario runtime solicitado; es true si no se solicito escenario.

accepted
    generated AND valid_technical AND valid_scenario.
```

`valid_computational` se conserva temporalmente como alias de
`valid_technical` para no romper consumidores existentes. No incluye el perfil
espacial ni el perfil exploratorio de calidad.

## Configuracion

`valid_config` considera solamente las condiciones necesarias para ejecutar la
generacion de forma coherente:

- valores geometricos y funcionales finitos;
- dimensiones positivas;
- limites de habitaciones y recintos anidados ordenados;
- anchos de corredores ordenados;
- puerta dimensionalmente compatible;
- proporcion maxima mayor o igual que uno;
- probabilidades dentro de `[0, 1]`;
- selector de ciclo booleano.

La configuracion de las metricas y la de los umbrales se reportan por separado:

- `valid_metric_config`: referencias necesarias para calcular metricas validas;
- `valid_quality_config`: umbrales finitos y dentro de sus dominios.

Fallar una de estas dos ultimas no convierte por si mismo la geometria en
tecnicamente invalida. Puede volver no evaluable una metrica o el perfil de
calidad correspondiente.

La bandera `meets_door_reference_0813` continua siendo informativa. No acredita
cumplimiento normativo general.

## Estructura tecnica

`valid_structure` es la conjuncion de:

- `structure_geometry_nonempty`;
- `structure_geometry_finite`;
- `structure_dimensions_positive`;
- `structure_within_map`;
- `structure_door_references`;
- `structure_connected`;
- `structure_door_clearance`.

Estas condiciones describen una distribucion computable y navegable dentro de
la representacion del prototipo. No demuestran validez normativa, tactica,
operacional, pedagogica o humana.

## Perfil espacial experimental

`meets_layout_profile` se calcula independientemente mediante:

- `structure_room_sizes`;
- `structure_grid_aligned`;
- `structure_trunk_requirement`;
- `structure_cycle_requirement`;
- `structure_dominant_requirement`;
- `structure_nested_requirement`.

Los cuatro ultimos requisitos se activan segun el contrato experimental. Son
caracteristicas objetivo del artefacto generado, no condiciones universales de
factibilidad computacional.

## Familias y salidas continuas

El estudio conserva seis familias de evaluacion. Conectividad se reporta mediante
banderas y diagnosticos del grafo. Las seis salidas continuas requeridas son:

| Familia | Nombre canonico 3.0 | Alias historico |
| --- | --- | --- |
| Visibilidad | `m_longitudinal_visibility_proxy` | `_raw_los_risk` |
| Exposicion | `m_geometric_exposure_index` | `m_combat_exposure` |
| Complejidad | `m_topological_composite_index` | `m_topological_complexity` |
| Complejidad | `m_alignment_diversity` | `m_spatial_complexity` |
| Circulacion | `e_useful_area_ratio` | `e_space_ratio` |
| Coherencia | `e_branch_trunk_connection` | `e_corridor_coherence` |

Los nombres canonicos delimitan lo que realmente calcula cada formula. Los alias
historicos se conservan para reproducir el contrato 2.0 y sus archivos.

Conectividad se acompana con numero de componentes, numero de nodos, numero de
aristas y numero ciclomatico `beta = |E| - |V| + k`.

## Diagnosticos auxiliares

`m_repair_burden`, `m_cycle_complexity` y `m_choke_pressure` son diagnosticos.
No forman parte de `metrics_evaluable`, `valid_technical` ni `accepted`.

La carga de reparacion debe interpretarse junto con sus conteos de puertas
normales, forzadas y de emergencia. Un denominador nulo es no evaluable y se
representa con `null`; no significa reparacion cero.

## Calidad exploratoria

Los siete umbrales existentes se conservan para trazabilidad bajo el nombre
`meets_exploratory_quality_profile`. Se calculan, pero:

- no intervienen en `valid_technical`;
- no intervienen en `accepted`;
- no constituyen calidad universal;
- no determinan por si solos la seleccion de un generador;
- no deben reajustarse con las corridas oficiales del contrato 3.0.

`meets_quality_profile` se mantiene como alias de compatibilidad durante la
migracion.

## Radar

El radar conserva sus transformaciones y pesos para comparabilidad historica,
pero se etiqueta como sintesis visual exploratoria. No produce un ranking oficial
y su puntaje no sustituye tasas, distribuciones, intervalos ni diagnosticos.

## Evidencia de seleccion

La comparacion debe reportar por metodo y escala:

1. tasa de generacion;
2. tasa de `valid_technical` con intervalo Wilson de 95%;
3. tasa de `meets_layout_profile` con intervalo Wilson de 95%;
4. distribuciones e intervalos de las seis salidas continuas;
5. componentes del grafo y numero ciclomatico;
6. carga y conteos de reparacion;
7. estabilidad entre 50 m y 80 m;
8. sensibilidad a decisiones numericas seleccionadas.

No se genera una clasificacion automatica basada en un unico puntaje.

## Compatibilidad

Los resultados del contrato 2.0 permanecen inmutables y se interpretan con su
propio documento. Una salida 3.0 puede incluir los siguientes alias:

- `valid_computational -> valid_technical`;
- `valid_all -> valid_technical`;
- `is_valid -> valid_technical`;
- `valid_c8 -> meets_exploratory_quality_profile`;
- nombres historicos de metricas -> nombres canonicos 3.0.

Toda corrida 3.0 debe registrar version, configuracion, perfiles, semillas,
dependencias, huella del codigo y errores de evaluacion.

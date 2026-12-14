# Sensibilidad de la selección: pesos de los criterios y umbrales del perfil de calidad

Son análisis posteriores. Se hicieron sobre los registros oficiales del contrato 3.0 y sobre la revisión 2 de C01, sin generar planos nuevos ni modificar archivos congelados.

## 1. Pesos de los criterios (`pesos.json`, `tools/pesos_seleccion.py`)

La tesis elige Shape Grammar con una prioridad declarada: conservar la validez técnica al ampliar el mapa. Este análisis recorre todas las combinaciones de pesos no negativos que suman 1, con paso de 1/40, y registra qué método obtiene la mayor puntuación ponderada en cada combinación.

Cada criterio se normaliza de dos maneras:

- mín-máx entre los tres métodos (mejor = 1, peor = 0);
- razón respecto del mejor.

| Contexto | Criterios | Shape Grammar gana | Partition-Pack gana |
|---|---|---|---|
| Mapas grandes | Validez a 80 y 50 m, perfil espacial a 80 m, diversidad en métricas a 80 m, tiempo a 80 m | 91 % (mín-máx) · 60 % (razón) | 9 % · 40 % |
| Mapa de 20 m | Perfil espacial, C01 (revisión 2), diversidad geométrica, tiempo | 14 % · 6 % | 82 % · 91 % |

- **En mapas grandes,** Shape Grammar gana en la mitad o más de las combinaciones en cuanto la validez a 80 m pesa al menos 0.1 (normalización por razón). Con mín-máx gana la mayoría con cualquier peso.
- **A 20 m,** Partition-Pack gana en todas las combinaciones en cuanto el perfil espacial pesa al menos 0.2 (por razón) o 0.3 (mín-máx).
- **Lectura:** la elección depende del tamaño del mapa y no de un ajuste fino de los pesos.

Nota sobre las fuentes: la diversidad geométrica a 20 m procede de la revisión 1 (30 planos por método); el perfil, C01 y el tiempo a 20 m, de la revisión 2 (100 por método).

## 2. Umbrales del perfil de calidad (`umbrales.json`, `tools/barrido_umbrales.py`)

Amplía la sensibilidad de ±20 % a un barrido de 0.5 a 1.5 veces cada umbral, primero todos a la vez y después uno a la vez. Se calculó sobre las 600 salidas oficiales de 50 y 80 m.

- **Todos a la vez:** Shape Grammar nunca supera a Partition-Pack en ningún factor (queda por debajo o empata).
  - A 50 m, el primer lugar es siempre Binary Space Partitioning.
  - A 80 m, el primer lugar es siempre Partition-Pack, salvo empates.
- **Uno a la vez:** sólo endurecimientos fuertes (factor de 0.8 o menos) de la visibilidad longitudinal, el área de circulación o el cociente de estrechamientos cambian el primer lugar.

Por qué no afecta a la selección: el perfil de calidad es exploratorio y no interviene en la validez técnica, en la aceptación ni en la selección. Como en ningún factor favorece a Shape Grammar, la elección no pudo depender de cómo se fijaron esos umbrales.

La validez técnica sólo depende de la tolerancia de contacto entre corredores. Esa tolerancia ya se barrió de 0 a 0.20 m ([`docs/robustez/`](../robustez/LEEME.md)), y las tasas no cambian entre 0.02 y 0.20 m.

## Reproducir

`criterios_final.json` es la salida de `tools/criterios_multiples.py` con los registros oficiales (Sección 4.7 de la tesis).

```
python -X utf8 tools/pesos_seleccion.py docs/sensibilidad_seleccion/criterios_final.json docs/c01_r2/summary.json <salida>/pesos.json
python -X utf8 tools/barrido_umbrales.py sweep_results/contract_v3/analysis/official_analysis_20260812T213200_294807Z/per_seed_metrics_combined.csv <salida>/umbrales.json
```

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
| Mapa de 20 m | Perfil espacial, C01, diversidad geométrica y tiempo medio en R2 | 18,5 % · 8,8 % | 71,79 % · 85,99 % |

Los primeros puestos empatados se reparten. Las proporciones corresponden a una rejilla de preferencias. El contraste entre contextos cambia las muestras, los criterios y la forma de resumir el tiempo, por lo que no identifica un efecto aislado del tamaño.

El recálculo usa las mismas 300 solicitudes (semillas 3000–3099 por método) para los cuatro criterios. Las huellas geométricas se comprueban antes de medir la diversidad. Se conservan las repeticiones. Los resultados de C01 y los tiempos proceden del registro archivado. La diversidad geométrica de las 90 entradas de la revisión 1 se conserva para la comparación separada de la tesis.

## 2. Umbrales del perfil de calidad (`umbrales.json`, `tools/barrido_umbrales.py`)

Amplía la sensibilidad de ±20 % a un barrido de 0.5 a 1.5 veces cada umbral, primero todos a la vez y después uno a la vez. Se calculó sobre las 600 salidas oficiales de 50 y 80 m.

- **Todos a la vez:** Shape Grammar nunca supera a Partition-Pack en ningún factor (queda por debajo o empata).
  - A 50 m, el primer lugar es siempre Binary Space Partitioning.
  - A 80 m, el primer lugar es siempre Partition-Pack, salvo empates.
- **Uno a la vez:** sólo endurecimientos fuertes (factor de 0.8 o menos) de la visibilidad longitudinal, el área de circulación o el cociente de estrechamientos cambian el primer lugar.

Por qué no afecta a la selección: el perfil de calidad es exploratorio y no interviene en la validez técnica, en la aceptación ni en la selección. Como en ningún factor favorece a Shape Grammar, la elección no pudo depender de cómo se fijaron esos umbrales.

El diagnóstico de conectividad a 0,20 m cambia dos casos respecto a 0,02 m. Véase [robustez](../robustez/LEEME.md).

## Reproducir

Para regenerar las geometrías y los criterios ejecuta `python -X utf8 tools/reproducir_pesos_r2.py --out salida_pesos`. Para repetir solo los cálculos con los archivos incluidos usa los comandos siguientes.

```
python -X utf8 tools/pesos_seleccion.py docs/sensibilidad_seleccion/criterios_final.json docs/c01_r2/summary.json <salida>/pesos.json
python -X utf8 tools/barrido_umbrales.py sweep_results/contract_v3/analysis/official_analysis_20260812T213200_294807Z/per_seed_metrics_combined.csv <salida>/umbrales.json
```

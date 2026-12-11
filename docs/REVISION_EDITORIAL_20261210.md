# Lectura del radar y sincronización editorial

10 de diciembre de 2026. Revisión de presentación sobre N02-R1.

El flujo publicado se representa en seis etapas: configuración, generación,
postproceso común, enriquecimiento y deduplicación, evaluación, y registro y
exportación. Unity consume el JSON para construir y comprobar la escena; N02
analiza la navegabilidad geométrica y N01 ejecuta navegación simulada.

## Cuatro ejes del radar

| Campo conservado | Rótulo de presentación | Interpretación |
|---|---|---|
| `radar_exposure_balance` | Balance de exposición | Ajuste al centro de exposición elegido. |
| `radar_topological_complexity` | Balance topológico | Ajuste al centro topológico elegido. |
| `radar_spatial_richness` | Diversidad de alineaciones | Puntuación de alineaciones limitada a [0, 1]. |
| `radar_corridor_coherence` | Conexión ramal–troncal | Contacto geométrico entre categorías de corredores. |

![Radar complementario por implementación y tamaño](figures/fig_4_06_radar_secundario.png)

Los cuatro ejes parten de cero en el centro y llegan a uno hacia afuera. Los
ceros observados se conservan. En los balances, un valor alto indica mayor
ajuste a la referencia elegida: no implica mayor complejidad bruta ni mayor
exposición. El radar no acredita por sí solo navegabilidad física, adecuación
táctica ni eficacia de entrenamiento.

La figura se regenera con `radar()` de `tools/figuras_criterios.py` a partir del
CSV oficial conservado en `sweep_results/contract_v3/analysis/`. Se mantienen
los nombres de campos, las transformaciones y los 24 promedios (cuatro ejes
por tres implementaciones y dos tamaños). Cambian los rótulos y su disposición.

No se modifican los datos, generadores, evaluador, pruebas ni ejecutables.
La evidencia de 87 pruebas corresponde a la revisión N02-R1 ya registrada;
no se atribuye una ejecución nueva a esta sincronización editorial. La Release
Windows conserva sus ejecutables. Las guías privadas y la tesis se entregan
aparte y no forman parte de este repositorio público.

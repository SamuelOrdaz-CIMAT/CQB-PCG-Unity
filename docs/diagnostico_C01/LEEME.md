# Diagnóstico posterior de los 5 casos no preparados de Shape Grammar en C01 (20 m)

12 de diciembre de 2026. Es un análisis posterior: no sustituye el resultado prospectivo de
C01 (25 de 30 casos preparados con Shape Grammar) ni modifica la actividad, el estudio o sus
archivos.

## Qué se hizo

- **Entradas.** Los 90 JSON del estudio de 20 m: `examples/N02/original/entradas`. Son
  idénticos byte por byte a los registrados en `summary.json` del estudio.
- **Instrumento.** `unity/CQBFlow/Assets/Scripts/Editor/C01Diagnostico.cs`, ejecutado en
  Unity 2022.3.62f3 en modo por lotes. Para cada plano:
  1. Ejecuta la preparación de la actividad tal como está.
  2. Repite la búsqueda fija y cuenta en qué etapa se detiene cada posición.
  3. Prueba una búsqueda ampliada con los mismos criterios: con la puerta cerrada A queda
     oculto por esa puerta; con la puerta abierta A es visible; B es visible con la puerta
     abierta y cerrada.
- **Búsqueda fija.** Distancias de 0.85, 1.15 y 1.45 m detrás de la puerta, sobre la recta
  ocupante A–puerta. B se prueba con 4 desplazamientos de 1.6 m.
- **Búsqueda ampliada.** Distancias de 0.60 a 3.00 m cada 0.15 m y giros de −40° a 40°
  cada 10°. B se prueba con radios de 1.0 a 3.0 m en 8 direcciones.

## Resultados

- **Reproducción.** La preparación coincide con el estudio en los 90 casos. La réplica con
  contadores coincide con la preparación en los 90 casos.
- **Etapa del fallo.** En los 5 casos, la puerta cerrada sí ocultaba a A en todas las
  posiciones libres, pero al abrirla A seguía tapado por la pared opuesta del corredor o por
  la hoja abierta.
- **Búsqueda ampliada.** Prepara 30 de 30 casos en los tres métodos.

| Caso | Sala de A | Puertas | Espacio tras la puerta | Búsqueda ampliada |
|---|---|---|---|---|
| shape_grammar_2006 | 8.4 × 7.5 m | 2 | corredor troncal de 1.8 m; la hoja abierta tapa la línea | 0.75 m, giro de 20° |
| shape_grammar_2014 | 4.3 × 7.6 m | 1 | corredor ramal de 1.2 m | 0.60 m |
| shape_grammar_2015 | 4.7 × 6.1 m | 2 | corredor ramal de 1.2 m | 0.60 m |
| shape_grammar_2017 | 6.3 × 8.6 m | 2 | corredor ramal de 1.2 m | 0.60 m |
| shape_grammar_2028 | 8.8 × 7.1 m | 1 | corredor ramal de 1.2 m | 0.60 m |

**Por qué fallaron 4 de los 5 casos.** En los 85 casos preparados, la sala de A tenía al
menos una puerta hacia un espacio de 1.8 m o más de fondo. En 4 de los 5 fallos, la sala de
A sólo daba a un corredor ramal de 1.2 m. En ese corredor, el observador a 0.85–1.45 m de la
puerta queda contra la pared opuesta o fuera del corredor. La causa es la distancia fija de
la búsqueda, no la falta de una configuración válida en el plano.

**Perfil espacial a 20 m.** Este resultado es distinto de la preparación y no cambia.

| Método | Perfil completo | Sin el requisito de recinto anidado |
|---|---|---|
| Binary Space Partitioning | 1/30 | 30/30 |
| Partition-Pack | 27/30 | 30/30 |
| Shape Grammar | 7/30 | 26/30 |

En Shape Grammar, 22 planos no tienen recinto anidado y 4 no tienen corredor troncal. Sin el
requisito de anidación, la diferencia entre Partition-Pack y Shape Grammar es de 30 frente a
26 de 30 (Fisher, p = 0.11).

## Alcance

La búsqueda ampliada sólo comprueba los criterios físicos de la preparación. No repite las
máscaras de imagen ni las transiciones animadas de la puerta del instrumento C01.

## Archivos

- `diagnostico.json`: los 90 casos, con contadores por etapa y las configuraciones halladas.
- `resumen.json`: el resumen de esta página.
La revisión 2 de la comparación, con la búsqueda ampliada incorporada a la actividad, está en [`docs/c01_r2/`](../c01_r2/LEEME.md).

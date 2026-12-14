# Variación conjunta de la configuración (hipercubo latino)

Este análisis posterior complementa la variación de un parámetro a la vez ([`docs/robustez/`](../robustez/LEEME.md), 19 variantes). Aquí los diez parámetros cambian a la vez. No se modificó ningún archivo congelado.

## Diseño (`diseno.json`)

- **Configuraciones:** 200 combinaciones de hipercubo latino (semilla de muestreo 20261212). Cada parámetro recorre el intervalo que cubren las variantes de un parámetro a la vez, con la base dentro:

  | Parámetro | Intervalo |
  |---|---|
  | `MIN_ROOM_SIZE` | 3.2–4.4 m |
  | `MAX_ROOM_SIZE` | 8–12 m |
  | `MAX_ASPECT_RATIO` | 1.3–2.0 |
  | `DOOR_WIDTH` | 0.813–1.0 m |
  | `CORRIDOR_WIDTH_TRUNK` | 1.5–2.4 m |
  | `CORRIDOR_WIDTH_BRANCH` | 1.0–1.5 m |
  | `MIN_OFFSET` | 0.9–1.5 m |
  | `CORRIDOR_SECOND_DOOR_PROB` | 0.5–1.0 |
  | `NESTED_ROOM_PROB` | 0–0.25 |
  | `LOOP_GUARANTEE` | sí o no |

- **Semillas:** 30 semillas nuevas (4000–4029), nunca usadas antes. Son las mismas en cada configuración y en los tres métodos, así que la comparación entre métodos es pareada.
- **Corridas:** a 50 y 80 m, 36 000 en total, sin errores de ejecución.
- **Generación y evaluación:** el mismo despacho de generadores y la misma función de condiciones técnicas que el benchmark.

## Resultados (`resumen.json`)

| | 50 m | 80 m |
|---|---|---|
| Válidas en conjunto: Binary Space Partitioning | 56.4 % | 5.9 % |
| Válidas en conjunto: Partition-Pack | 88.3 % | 63.3 % |
| Válidas en conjunto: Shape Grammar | 85.6 % | 71.4 % |
| Configuraciones en que Shape Grammar supera a Partition-Pack | 79 | 136 |
| Empates | 41 | 8 |
| Configuraciones en que queda por debajo | 80 | 56 |
| Prueba de signos | p = 1.0 | p < 0.001 |
| Diferencia mediana (planos de 30) | 0 | +3 (cuartiles −1 y +6) |
| Configuraciones con menos del 80 % válido: Shape Grammar | 48 | 82 |
| Configuraciones con menos del 80 % válido: Partition-Pack | 37 | 136 |

### Cómo leerlo

- **A 80 m,** la ventaja de Shape Grammar en validez se mantiene con la configuración variada en conjunto, aunque no en todas las combinaciones. Gana en el 71 % de las configuraciones sin empate (IC 95 %: 64–77 %).
- **A 50 m** Shape Grammar obtuvo más planos válidos en 79 configuraciones, menos en 80 y tantos como Partition-Pack en 41. Las victorias se repartieron casi por igual. La prueba de signos y la de Wilcoxon evalúan aspectos distintos. Estos resultados describen las configuraciones y semillas del estudio.
- **Qué parámetros pesan,** según la correlación de rangos con la diferencia a 80 m:
  - la ventaja se reduce con lados máximos de habitación mayores (ρ = −0.37);
  - crece con lados mínimos mayores (ρ = 0.24) y con razones de aspecto más altas (ρ = 0.26);
  - la validez de Shape Grammar baja con separaciones mínimas mayores (ρ = −0.36).
- **Ningún método conserva la validez en todas las combinaciones.** Con algunas combinaciones Shape Grammar cae casi a cero mientras Partition-Pack conserva la mitad o más (`peores_para_sg`).
- **Tipos de fallo:** casi todos los planos inválidos fallan por conectividad. Aparecen algunos fallos de contención en el mapa y de referencias de puerta que no se observaron con la configuración base.

## Reproducir

```
python -X utf8 tools/robustez_conjunta.py --out <carpeta_nueva>
```

La corrida también escribe `filas.jsonl` (una fila por plano, unos 7 MB), que no se publica.

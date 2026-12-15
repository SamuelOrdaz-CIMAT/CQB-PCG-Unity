# Comprobaciones documentales CQB sobre los planos de 20 m

Fecha: 2026-12-14. Análisis descriptivo de los planos ya generados.

## Planos

390 planos de 20 × 20 m, todos con validez técnica, con los mismos parámetros (habitación de 3.8 a 10 m, pasillo troncal de 1.8 m y de rama de 1.2 m, puerta de 0.813 m):

- N02: [`examples/N02/original/entradas`](../../examples/N02/original/entradas) (semillas 2000–2029, 30 por generador)
- C01-R2: [`docs/c01_r2/inputs`](../c01_r2/inputs) (semillas 3000–3099, 100 por generador)

## Fuentes

| Fuente | Pasajes usados |
|---|---|
| [DSA 03.OME Parte 3 Vol. 2, v2.2 (sep. 2026)](https://www.gov.uk/government/publications/dsa03-ome-part-3-ranges) | cap. 5: 5-01 y 5-32 sin distribución fija; 5-32 una entrada y salida, habitaciones adyacentes unidas por pasillos; 5-35 varias entradas, una sola en uso; 5-10 muro de 2.4 m |
| [UFC 4-179-02 (2020, cambio 1 de 13 mar. 2025)](https://www.wbdg.org/FFC/DOD/UFC/ufc_4_179_02_2020_c1.pdf) | 5-2.1 (pp. 60–61) pasillos, puertas y tamaños según el entrenamiento, paneles que crean o abren pasillos sin salida; 5-10.1 (p. 63) paneles de 2.4 m |
| [ATP 3-21.8 (11 ene. 2024)](https://armypubs.army.mil/epubs/DR_pubs/DR_a/ARN44065-ATP_3-21.8-001-WEB-3.pdf) | D-26 (p. D-13) enfrentamientos a 35 m o menos; nota de D-14 y tabla D-3: recinto mínimo 12 × 15 × 7 ft (3.66 × 4.57 × 2.13 m) para disparar AT4-CS o Javelin |

Ninguna fuente pública fija dimensiones de planta para casas de tiro. La TC 25-8 (2021), que contiene los planos estándar del Ejército, es de acceso restringido. Los umbrales de la ATP se usan como referencia.

## Resultados

| Comprobación | Fuente | Binary Space Partitioning | Partition-Pack | Shape Grammar |
|---|---|---:|---:|---:|
| Accesos al exterior por plano (mediana, mín–máx) | DSA 5-32 | 8 (4–9) | 4 (2–8) | 4 (0–7) |
| Planos con exactamente un acceso | DSA 5-32 | 0 | 0 | 0 |
| Planos sin acceso (edificio cerrado, sin pasillos) | DSA 5-32 | 0 | 0 | 23 |
| Habitaciones con puerta a un pasillo | DSA 5-32 | 96.7 % | 87.8 % | 82.0 % |
| Habitaciones con dos o más puertas | DSA 5-35 | 95.4 % | 84.9 % | 94.3 % |
| Planos con algún pasillo sin salida | UFC 5-2.1 | 14 | 0 | 0 |
| Visual recta más larga (mediana, máx.) | ATP D-26 | 19.95 m, 20.45 m | 20.25 m, 21.8 m | 20.25 m, 21.8 m |
| Planos con visual mayor que 35 m | ATP D-26 | 0 | 0 | 0 |
| Habitaciones de al menos 3.66 × 4.57 m (nominal / neta de muro) | ATP D-14 | 73.9 % / 60.9 % | 82.6 % / 78.3 % | 94.3 % / 92.0 % |
| Geometrías distintas | DSA 5-01 | 130 de 130 | 130 de 130 | 119 de 130 |
| Topologías distintas (hash Weisfeiler-Lehman) | DSA 5-01 | 130 | 84 | 92 |
| Distancia de Jaccard del espacio libre entre pares (mediana) | DSA 5-01 | 0.123 | 0.087 | 0.077 |

Unity: muro de 3.0 m, por encima de los 2.4 m de DSA 5-10 y UFC 5-10.1 y de los 2.13 m de la ATP; puertas de 2.1 m de alto.

## Lectura

- Ningún plano define una entrada: los pasillos llegan abiertos al borde del mapa (la fila «Accesos al exterior» cuenta esos tramos) y Unity cierra todo el perímetro (`unity/CQBFlow/Assets/Scripts/CQBScenePresentation.cs`). Elegir la entrada y cerrar las demás aberturas, como prevé la DSA 5-35, corresponde a la configuración del escenario.
- Los 23 planos sin acceso son de Shape Grammar: 12 de cuatro habitaciones de 10 × 10 m y 11 de cinco habitaciones, sin pasillos y con puertas solo entre habitaciones. La geometría de cuatro habitaciones se repite 12 veces y explica las 11 geometrías repetidas.
- Los pasillos sin salida solo aparecen en Binary Space Partitioning. La UFC los trata como una opción de diseño para el entrenamiento, no como un defecto.
- La visual más larga queda por debajo de 35 m por construcción: la diagonal del mapa mide 28.3 m. La comprobación muestra que la escala de 20 m está dentro de la distancia de combate cercano que describe la ATP; no discrimina entre generadores.
- El umbral de 3.66 × 4.57 m es una restricción de un arma, no un tamaño normativo de habitación.

## Reproducción

```
python -X utf8 tools/comprobaciones_cqb.py --inputs examples/N02/original/entradas docs/c01_r2/inputs --output <carpeta>
```

Archivos: `RESULTADOS_COMPROBACIONES_CQB.json` (resumen, umbrales, parámetros y entorno) y `comprobaciones_por_plano.csv` (una fila por plano, con su sha256). La visual se mide con 400 puntos × 72 direcciones (semilla 20261214) más todos los tramos ortogonales de la malla de 0.05 m.

En la tesis corresponde al párrafo «Contraste con fuentes sobre instalaciones de entrenamiento» y a la Tabla 5.5 (Sección 5.5).

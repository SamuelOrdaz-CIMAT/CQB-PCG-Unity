# Robustez posterior del benchmark (12 de diciembre de 2026)

Análisis posterior al contrato 3.0. No modifica archivos congelados.

| Archivo | Contenido |
|---|---|
| `reproduccion_resumen.json` | Las 600 corridas oficiales regeneradas: 0 discrepancias en validez, componentes, habitaciones y puertas. Habitaciones fuera del componente principal y conectividad con tolerancias de 0 a 0.20 m. |
| `tamanos_200_resumen.json` | Validez técnica de 20 a 120 m, semillas 1000–1199. |
| `configuracion_resumen.json` | 19 variantes de un parámetro a la vez a 50 y 80 m, semillas 1000–1049. |
| `fig_validez_por_tamano.*` | Figura 4.7 de la tesis. |

Se verificaron los cuatro campos de las 600 claves del CSV combinado. Las 155 salidas inválidas fallaron por conectividad. Quedaron entre 0 y 45 habitaciones fuera del componente principal. En cuatro casos se aisló solo un corredor. Al pasar de 0,02 a 0,20 m de tolerancia en el diagnóstico, BSP a 50 m pasó de 67 a 68 grafos conectados y Partition-Pack a 80 m de 76 a 77. Se conservan las tasas oficiales.

En el barrido de 200 semillas a 80 m, Partition-Pack obtuvo 158/200 y Shape Grammar 188/200. En 17 de 19 variantes de un solo parámetro a 80 m Shape Grammar superó a Partition-Pack. Las excepciones fueron el lado mínimo de 3,2 m y el máximo de 12 m. Las semillas 1000–1049 también forman parte del barrido de tamaños.

Para repetirlo, con una carpeta de salida nueva:

```
python -X utf8 tools/robustez_benchmark.py reproducir --out <carpeta>
python -X utf8 tools/robustez_benchmark.py tamanos --semillas 200 --out <carpeta>
python -X utf8 tools/robustez_benchmark.py configuracion --out <carpeta>
python -X utf8 tools/figura_robustez.py <carpeta>/tamanos_200_resumen.json <carpeta>/fig_validez_por_tamano
```

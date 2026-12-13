# Robustez posterior del benchmark (12 de diciembre de 2026)

Análisis posterior al contrato 3.0. No modifica archivos congelados.

| Archivo | Contenido |
|---|---|
| `reproduccion_resumen.json` | Las 600 corridas oficiales regeneradas: 0 discrepancias en validez, componentes, habitaciones y puertas. Habitaciones fuera del componente principal y conectividad con tolerancias de 0 a 0.20 m. |
| `tamanos_200_resumen.json` | Validez técnica de 20 a 120 m, semillas 1000–1199. |
| `configuracion_resumen.json` | 19 variantes de un parámetro a la vez a 50 y 80 m, semillas 1000–1049. |
| `fig_validez_por_tamano.*` | Figura 4.7 de la tesis. |

Resultados principales: todas las salidas inválidas fallan sólo por conectividad
(1 a 9 habitaciones aisladas); a 80 m, con 200 semillas, Partition-Pack 158/200 y
Shape Grammar 188/200; en 17 de 19 variantes a 80 m Shape Grammar supera a
Partition-Pack (excepciones: lado mínimo 3.2 m y lado máximo 12 m).

Para repetirlo, con una carpeta de salida nueva:

```
python -X utf8 tools/robustez_benchmark.py reproducir --out <carpeta>
python -X utf8 tools/robustez_benchmark.py tamanos --semillas 200 --out <carpeta>
python -X utf8 tools/robustez_benchmark.py configuracion --out <carpeta>
python -X utf8 tools/figura_robustez.py <carpeta>/tamanos_200_resumen.json <carpeta>/fig_validez_por_tamano
```

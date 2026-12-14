# C01-R2: comparación a 20 m con la búsqueda de colocación ampliada

Revisión prospectiva de la comparación C01 (`C01_comparison_20m_r1`, semillas 2000–2029). El resultado de la revisión 1 (Shape Grammar 25 de 30) se conserva tal como se informó. Esta revisión no lo sustituye.

## Por qué existe

El diagnóstico de [`docs/diagnostico_C01/`](../diagnostico_C01/LEEME.md) encontró la causa de los cinco casos de Shape Grammar sin preparar. Las distancias fijas de la búsqueda (0.85, 1.15 y 1.45 m más allá de la puerta) no dejaban una posición libre válida en dos situaciones:

- detrás de puertas que dan a pasillos de rama de 1.2 m;
- cuando la hoja abierta de la puerta tapaba la línea de visión.

## Qué cambió

La actividad pasa a la revisión r5 (`unity/CQBFlow/Assets/Scripts/CQBDesktopActivity.cs`, `desktop_r5_wider_placement_20261212`). Primero prueba los candidatos de r4. Después recorre una rejilla fija, igual para los tres métodos:

- **Observador:** de 0.60 a 3.00 m en pasos de 0.15 m, con desviaciones de 0°, ±10°, ±20°, ±30° y ±40° respecto de la línea entre A y la puerta.
- **Control de B:** de 1.0 a 3.0 m en ocho direcciones.

Los criterios V1–V4 y las comprobaciones de imagen son las mismas.

## Protocolo

| Elemento | Valor |
|---|---|
| Congelado antes de generar | `protocol.json`, con las huellas de todos los archivos |
| Entorno | Regenera idénticas las 90 geometrías de la revisión 1 (`environment_check.json`, 90 de 90) |
| Semillas | 3000–3099, nunca usadas antes |
| Solicitudes | 100 por método |
| Reintentos y sustituciones | Ninguno |
| Lanzador | `tools/c01_r2.py`, que reutiliza `tools/c01_study.py` sin modificarlo |

## Resultados

| Método | Válidas | Admitidas | Preparadas | Superan C01 | Perfil espacial | Geometrías distintas |
|---|---|---|---|---|---|---|
| Binary Space Partitioning | 100 | 97 | 97 | 97 | 7 | 100 |
| Partition-Pack | 100 | 100 | 100 | 99 | 96 | 100 |
| Shape Grammar | 100 | 100 | 100 | 100 | 13 | 92 |

- **Con los candidatos de r4 solos** se habrían preparado 89 escenas de Binary Space Partitioning, 95 de Partition-Pack y 95 de Shape Grammar. Las demás sólo se prepararon con la rejilla ampliada. La limitación de la búsqueda original afecta a los tres métodos por igual; no es propia de Shape Grammar.
- **Superar C01:** la diferencia entre Partition-Pack y Shape Grammar no es significativa (Fisher, p = 1.0).
- **Perfil espacial:** sí lo es (Fisher, p < 0.001). A 20 m, Partition-Pack sigue siendo la opción indicada.
- **Casos que no superaron C01:**
  - tres planos de Binary Space Partitioning (semillas 3029, 3065 y 3092), rechazados en la admisión por un muro en el vano de una puerta;
  - un plano de Partition-Pack (semilla 3054): la prueba analítica independiente discrepó en V2, mientras que el rayo físico y la máscara de imagen coinciden con lo esperado.
- **Geometrías repetidas:** Shape Grammar produjo la misma geometría en 9 semillas (3016, 3023, 3040, 3043, 3050, 3067, 3068, 3091 y 3098). Concuerda con su menor diversidad geométrica a 20 m.

## Alcance

Son comprobaciones automáticas de visibilidad en una escena acotada. No incluyen la revisión visual de las imágenes ni demuestran eficacia táctica, desempeño humano o validez en realidad virtual.

## Archivos

| Archivo | Contenido |
|---|---|
| `protocol.json` | Protocolo congelado, con las huellas de los archivos usados |
| `environment_check.json` | Comprobación del entorno (90 de 90) |
| `inputs.json` | Entradas generadas, con su huella |
| `summary.json` y `summary.csv` | Resumen del instrumento por caso |
| `analisis_R2.json` | Etapa de búsqueda por caso, duplicados y pruebas de Fisher |
| `revision1/` | Resumen, protocolo y calibración de la revisión 1 (semillas 2000–2029) |

Las imágenes y los registros de Unity de cada caso no se publican; se regeneran al repetir el estudio.

## Reproducir

Requiere Unity 2022.3.62f3. El lanzador comprueba primero que el entorno regenere las 90 geometrías de la revisión 1, así que necesita su resumen en la ruta que registra el protocolo:

```
mkdir -p output/navegacion_N01_20261209/FUENTES_PRISM/evidencia_comparacion_C01_20261208
cp docs/c01_r2/revision1/summary.json output/navegacion_N01_20261209/FUENTES_PRISM/evidencia_comparacion_C01_20261208/
python -X utf8 tools/c01_r2.py --output output/c01_r2_<fecha> --project unity/CQBFlow --unity "<ruta>/Unity.exe"
```

`docs/c01_r2/revision1/` conserva los bytes originales (sin conversión de finales de línea), así que la huella de `summary.json` coincide con la registrada en `environment_check.json`.

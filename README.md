<p align="center">
  <img src="docs/images/portada.png" alt="CQB · PCG · Unity: entornos procedurales para entrenamiento CQB y robots móviles simulados" width="100%">
</p>

<p align="center">
  <a href="https://github.com/SamuelOrdaz-CIMAT/CQB-PCG-Unity/releases/latest"><b>⬇ Descargar la versión portable para Windows</b></a>
  ·
  <a href="#video-de-demostración">Video</a>
  ·
  <a href="#inicio-rápido">Inicio rápido</a>
  ·
  <a href="#resultados-principales">Resultados</a>
  ·
  <a href="#robots-móviles-simulados-n01-y-n02">Robots móviles</a>
  ·
  <a href="#cómo-citar">Cómo citar</a>
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white">
  <img alt="Unity" src="https://img.shields.io/badge/Unity-2022.3.62f3-222222?logo=unity&logoColor=white">
  <img alt="Pruebas" src="https://img.shields.io/badge/pruebas-99%20OK-59A14F">
  <img alt="Contrato" src="https://img.shields.io/badge/contrato%20de%20evaluaci%C3%B3n-3.0-4C78A8">
  <img alt="Plataforma" src="https://img.shields.io/badge/Windows-portable-E15759?logo=windows&logoColor=white">
</p>

# Generación procedural y evaluación de distribuciones interiores para CQB

Software de la tesis **«Generación procedural y evaluación de distribuciones
interiores orientadas a la simulación de combate en espacios cerrados»**

Maestría en Ciencias con Orientación en Robótica (MCR) · CIMAT, 2026.

El proyecto genera plantas interiores (habitaciones, corredores y puertas) con
tres algoritmos implementados desde cero, las evalúa con un contrato de métricas
fijado de antemano y las lleva a una escena de Unity. En esa escena se pueden
recorrer, se puede interactuar con las puertas y un **robot móvil simulado**
planifica y ejecuta rutas sobre ellas.

| | |
|---|---|
| **Generadores** | Binary Space Partitioning, Partition-Pack y Shape Grammar (implementaciones propias) |
| **Evaluación** | Contrato 3.0: validez técnica, coherencia de corredores, carga de reparación, visibilidad, cuellos de botella y complejidad topológica |
| **Integración** | API local en Flask → JSON identificado → escena de escritorio en Unity |
| **Robótica** | Espacio de configuraciones, búsqueda A*, agente cinemático con cámara RGB y estudio de navegabilidad por tamaño de robot |

---

## Contenido

- [Video de demostración](#video-de-demostración)
- [Vista rápida](#vista-rápida)
- [Inicio rápido](#inicio-rápido)
- [Flujo del sistema](#flujo-del-sistema)
- [Resultados principales](#resultados-principales)
- [Robots móviles simulados (N01 y N02)](#robots-móviles-simulados-n01-y-n02)
- [Uso de la API](#uso-de-la-api)
- [Proyecto Unity y controles](#proyecto-unity-y-controles)
- [Reproducir los análisis](#reproducir-los-análisis)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Alcance](#alcance)
- [Cómo citar](#cómo-citar)
- [Licencia y recursos](#licencia-y-recursos)

---

## Video de demostración

<p align="center">
  <a href="https://drive.google.com/file/d/1ru7tp1XA0EHL2rbgvNAMwWD7-HAzyD9C/view"><img src="docs/video/PORTADA_DEMO_FLUJO_CQB.png" alt="Del plano a Unity · Maestría en Ciencias con Orientación en Robótica (MCR)" width="100%"></a>
</p>
<p align="center"><sub><a href="https://drive.google.com/file/d/1ru7tp1XA0EHL2rbgvNAMwWD7-HAzyD9C/view"><b>▶ Ver el video en Google Drive</b></a> (4 min 54 s, sin audio)</sub></p>

La edición del 14 de diciembre de 2026 muestra cómo se genera un plano, se
construye la escena en Unity y se comprueba qué habitaciones puede alcanzar un
agente móvil. Las capturas corresponden al proyecto de trabajo.

| Tiempo | Qué se muestra |
|---|---|
| 00:07 | Generación, evaluación, exportación y selección de planos |
| 01:58 | Variación entre semillas y validez técnica en mapas de 50 y 80 m |
| 02:34 | [Caso de uso y perfil espacial a 20 m](docs/c01_r2/LEEME.md) |
| 02:47 | Regreso a Unity y recorrido de un agente de 0.40 m de diámetro |
| 04:11 | Otro plano y otro agente. Con 0.50 m de diámetro hay ruta hasta la meta, pero una habitación queda inaccesible |
| 04:25 | [Ruta entre extremos y acceso a todas las habitaciones en 90 solicitudes](#robots-móviles-simulados-n01-y-n02) |
| 04:35 | Contribuciones y créditos |

---

## Vista rápida

<p align="center">
  <img src="docs/images/escena_ocupante.png" alt="Escena de Unity en primera persona con un ocupante y la pistola del jugador" width="100%">
</p>
<p align="center"><sub>Escena generada en Unity a partir del JSON de una distribución: ocupante, puerta y vista en primera persona.</sub></p>

<table>
  <tr>
    <td width="50%"><img src="docs/images/n01_vista_cenital.png" alt="Vista cenital de N01 con la ruta de A*, el recorrido y la cámara del robot"></td>
    <td width="50%"><img src="docs/images/n01_explicacion.png" alt="Panel de N01 que explica qué es el robot, qué hace y para qué sirve"></td>
  </tr>
  <tr>
    <td><b>N01 en ejecución.</b> Ruta planificada con A* (cian), recorrido real (amarillo) y lo que ve la cámara del robot.</td>
    <td><b>Panel F12.</b> Qué es el agente, qué hace y para qué sirve, antes de evaluar el plano.</td>
  </tr>
  <tr>
    <td><img src="docs/images/planos_generacion.png" alt="Panel de planos con generación de un plano nuevo"></td>
    <td><img src="docs/images/n01_resumen.png" alt="Resumen de N01: puertas cerradas sin ruta, abiertas con llegada sin choques"></td>
  </tr>
  <tr>
    <td><b>Planos (F5).</b> Identidad del plano activo, elección del método, generación de planos nuevos con el servidor local y planos guardados.</td>
    <td><b>Resumen de N01.</b> Puertas cerradas: sin ruta. Puertas abiertas: llegada sin choques.</td>
  </tr>
</table>

> **Sobre los modelos de las capturas.** Las imágenes muestran el proyecto de trabajo, con modelos 3D de terceros (soldados, pistola y manos). Esos modelos no se redistribuyen: el proyecto `unity/CQBFlow` y la versión portable usan figuras equivalentes hechas con primitivas de Unity, con los mismos identificadores, posiciones y colisiones. Generación, evaluación, N01 y N02 funcionan igual en ambas variantes.

---

## Inicio rápido

### Opción A: versión portable (sin instalar nada)

1. Descarga `CQB_PORTABLE_20261214.zip` desde
   [Releases](https://github.com/SamuelOrdaz-CIMAT/CQB-PCG-Unity/releases/latest).
2. Descomprímelo en cualquier carpeta.
3. Abre **`INICIAR_DEMOSTRACION.bat`**. Se abren el servidor de planos y la aplicación de Unity.

Requisitos: Windows 10 u 11 de 64 bits. No hace falta instalar Python ni Unity.
Si Windows muestra «Windows protegió su PC», elige *Más información → Ejecutar de todas formas*
(los ejecutables no están firmados).

### Opción B: desde el código

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -B -m unittest discover -s tests      # 99 pruebas
.\.venv\Scripts\python.exe tools/run_api.py                       # http://127.0.0.1:5000
```

Después abre `unity/CQBFlow/` con Unity **2022.3.62f3** y entra en Play en
`Assets/Scenes/CQBFlow.unity`. La escena carga un plano incluido aunque la API no
esté activa; la API hace falta para generar planos nuevos.

---

## Flujo del sistema

```mermaid
flowchart LR
    A[1. Configuración<br/>parámetros y semilla] --> B[2. Generación<br/>Binary Space Partitioning · Partition-Pack · Shape Grammar]
    B --> C[3. Postproceso común<br/>habitaciones y puertas]
    C --> D[4. Enriquecimiento<br/>y deduplicación]
    D --> E[5. Evaluación<br/>métricas y estados del contrato]
    E --> F[6. Registro y exportación<br/>identidad + geometría + métricas]
    F --> G[Unity<br/>lectura JSON y construcción de escena]
    G --> H[C01: caso de uso<br/>puerta y observación]
    G --> I[N01: robot móvil<br/>A* + ejecución + cámara]
    F --> J[N02: navegabilidad<br/>espacio de configuraciones]
```

Las métricas se calculan en Python. Unity no recalcula el contrato: carga el JSON,
construye la escena y conserva registros de lo que ocurre en ella.

---

## Resultados principales

Comparación oficial: 600 corridas (3 implementaciones × 2 tamaños de mapa × 100 semillas).

| Implementación | Validez técnica 50 m | Validez técnica 80 m | Coherencia de corredores 50 m → 80 m | Carga de reparación 80 m |
|---|---:|---:|---:|---:|
| Binary Space Partitioning | 0.67 | 0.08 | 0.627 → 0.426 | 0.0638 |
| Partition-Pack | 1.00 | 0.76 | 0.826 → 0.704 | 0.0071 |
| **Shape Grammar** | **0.99** | **0.95** | **1.000 → 1.000** | **0.0020** |

- **Shape Grammar** tiene el menor descenso de validez técnica al pasar de 50 a 80 m:
  −0.04 [−0.102, 0.013], frente a −0.24 de Partition-Pack y −0.59 de Binary Space Partitioning
  (intervalos de Newcombe al 95 %).
- Conserva la coherencia de corredores en ambos tamaños, como corresponde a su
  estructura troncal–ramal.
- A 80 m Shape Grammar registró la menor carga media de reparación. A 50 m
  Partition-Pack registró una carga nula y la mayor proporción de planos válidos.
  También tuvo la menor mediana del tiempo de generación en ambos tamaños.
- La selección de Shape Grammar fue descriptiva y posterior al análisis.
  Se priorizó conservar la validez técnica al ampliar el mapa.
  A 80 m produjo más planos válidos que Partition-Pack en 136 de 200 configuraciones,
  menos en 56 y la misma cantidad en 8.
- A 20 m las comprobaciones automáticas de C01-R2 se cumplieron en 97, 99 y 100
  de las 100 solicitudes por método en el orden Binary Space Partitioning, Partition-Pack y Shape Grammar.
  Si se prioriza el perfil espacial, destaca Partition-Pack (96 frente a 7 y 13).
- La participación en el primer puesto de Shape Grammar en el análisis de 50 y 80 m
  fue del 90,82 % y el 60,20 % según la normalización. Con los cuatro criterios
  calculados sobre las mismas 300 entradas de 20 m, la de Partition-Pack fue
  del 71,79 % y el 85,99 %. Cambian también las muestras y los criterios. Véanse
  [docs/c01_r2](docs/c01_r2/LEEME.md), [docs/robustez_conjunta](docs/robustez_conjunta/LEEME.md)
  y [docs/sensibilidad_seleccion](docs/sensibilidad_seleccion/LEEME.md).

<p align="center">
  <img src="docs/images/fig_4_02_validez_tecnica_tercias.png" alt="Validez técnica por tamaño de mapa e implementación" width="49%">
  <img src="docs/images/fig_4_03_coherencia_tercias.png" alt="Coherencia de corredores por tamaño de mapa e implementación" width="49%">
</p>

---

El radar complementario usa cuatro puntuaciones en [0, 1]: **balance de exposición**,
**balance topológico**, **diversidad de alineaciones** y **conexión ramal–troncal**.
Los balances expresan ajuste a una referencia; una puntuación alta no significa
un índice bruto mayor. Véase la [lectura del radar y revisión editorial](docs/REVISION_EDITORIAL_20261210.md).

---

## Robots móviles simulados (N01 y N02)

**N01: navegación ejecutada en Unity.** Un agente cinemático (0.40 m de diámetro,
0.70 m de alto, cámara RGB) conoce el mapa y su posición exacta.

1. Construye una retícula de configuraciones libres de 0.20 m.
2. Elige los dos cuartos más alejados entre sí.
3. Planifica con **A***.
4. Ejecuta la ruta con `CharacterController` y cuenta choques y pérdidas de piso.
5. Orienta la cámara hacia un ocupante y guarda la imagen.

En las 15 escenas examinadas llegó a la meta sin colisiones con las puertas
abiertas. Con las puertas cerradas no encontró ruta en ninguna de las mismas
escenas. Son 30 episodios sobre 15 planos.

**N02. Navegabilidad comparada.** Se reconstruyó el espacio libre en dos
dimensiones para agentes circulares de 0.30, 0.50 y 0.70 m de diámetro.
Las 90 entradas de 20 m corresponden a 88 geometrías distintas. La unidad
de conteo es la solicitud.

- Con 0.30 m hubo acceso a todas las habitaciones en las 90 entradas.
  Con 0.50 m hubo ruta entre las habitaciones extremas en las 90,
  pero acceso a todas las habitaciones en **88 de 90**.
- En los casos más restrictivos, la hoja abierta o la separación entre
  muros limitó el paso. Con 0.70 m, la clasificación cambió al refinar la
  retícula de 0.05 a 0.025 m. Con 0.30 y 0.50 m se mantuvo.
- Hubo concordancia con N01 en la existencia o ausencia de ruta en los 30 episodios.
- **Cierre de una puerta a la vez** (análisis posterior): cerrar una sola puerta
  deja todas las habitaciones conectadas en más del 90 % de los casos en las tres
  implementaciones. Partition-Pack tiene más puertas críticas (9.7 % por plano,
  frente a 2.4 % de Binary Space Partitioning y 4.4 % de Shape Grammar); casi
  todas son la única entrada de una habitación. Resultados en
  [`examples/N02/revision_R1/puertas_cerradas/`](examples/N02/revision_R1/puertas_cerradas/).

**Revisión N02-R1 (10 dic. 2026).** La conectividad se calcula sin contacto sólo
diagonal, igual que A* sin cortar esquinas, y el indicador de habitaciones describe
la permanencia en la componente principal. Sobre los mismos 90 JSON cambiaron tres
diámetros mínimos (el mayor cambio, 0.4283 → 0.3997 m); las tasas, las rutas y los
resúmenes del cierre de puertas se conservan. Original, revisión y comparación en
[`examples/N02/`](examples/N02/LEEME.md).

### ¿Una ruta basta para considerar accesible todo el plano?

El cotejo de [C01-R1](docs/c01_r2/revision1/summary.json) con
[N02-R1](examples/N02/revision_R1/resultados/resultados_por_plano.csv)
usa el identificador y la huella SHA-256 de cada entrada. Se excluyeron los
controles de puertas cerradas y se fijó el diámetro en 0.50 m.

| Comprobación automática de C01-R1 | Acceso total | Acceso parcial | Solicitudes |
|---|---:|---:|---:|
| Superada | 83 | 2 | 85 |
| Sin candidato | 5 | 0 | 5 |
| Total | 88 | 2 | 90 |

Las dos excepciones eran técnicamente válidas y superaron C01-R1. En Binary
Space Partitioning con la semilla 2000 la componente principal conectaba
12 de 13 habitaciones. En Partition-Pack con la semilla 2012 conectaba 11 de 12.
Si una tarea exige visitar todas las habitaciones, conviene verificar el espacio
de configuraciones del agente antes de evaluar el planificador.

Este cotejo descriptivo usa las 90 entradas de la primera revisión de C01.
Las 300 solicitudes nuevas de C01-R2 se analizan por separado.

<p align="center">
  <img src="docs/images/fig_N02_espacio_configuraciones.png" alt="Espacio de configuraciones para distintos tamaños de robot" width="49%">
  <img src="docs/images/fig_N02_resultados.png" alt="Resultados de navegabilidad N02" width="49%">
</p>

---

## Uso de la API

La API ejecuta el método indicado en `algo` (`bsp_baseline`, `partition_pack` o `shape_grammar`) con el mismo despacho que el estudio por lotes; si no se indica, usa Shape Grammar. Un nombre desconocido devuelve 400 en lugar de sustituirse por otro método.

Para repetir N01, conserva los bytes de las entradas y del protocolo. La regla examples/N01/** -text evita la conversión automática de finales de línea por Git.

```powershell
curl.exe http://127.0.0.1:5000/health
curl.exe "http://127.0.0.1:5000/generate?algo=shape_grammar&seed=10&map_size=20"
curl.exe "http://127.0.0.1:5000/generate?algo=partition_pack&seed=10&map_size=20"
```

| Ruta | Método | Uso |
|---|---|---|
| `/health` | GET | Estado del servicio, métodos admitidos, predeterminado y versión del contrato |
| `/generate` | GET | Genera y evalúa un plano (`seed`, `map_size`, `algo`, `instruction`, `include_image`, …) |
| `/layout-spec/parse` | POST | Interpreta una instrucción de texto como especificación del plano |
| `/pipeline/run` | POST | Ejecuta el flujo completo y guarda el resultado |
| `/maps`, `/maps/load` | GET | Lista y carga planos guardados |

El servicio escucha sólo en `127.0.0.1`. En Unity, el botón «Método» del panel de
planos (F5) elige cuál de los tres pide la escena; la comparación por lotes y la
robustez por tamaño y configuración están en `tools/`.

---

## Proyecto Unity y controles

Proyecto: `unity/CQBFlow/` · Escena: `Assets/Scenes/CQBFlow.unity` · Unity 2022.3.62f3.

| Tecla | Acción |
|---|---|
| `F1` | Instrucciones |
| `F4` / `M` | Mapa del plano / ampliarlo |
| `F5` | Planos: elegir el método, generar planos nuevos y cargar guardados |
| `E` | Abrir o cerrar la puerta cercana |
| `F9` → `F6` · `F7` · `F8` | Actividad C01: preparar · iniciar · reiniciar (responder con `Y`/`U`) |
| `F10` · `F11` | Práctica de objetivos · restaurar objetivos |
| `F12` | Robot móvil N01: explicación, evaluación del plano y resumen (`Esc` detiene) |
| `F3` · `F2` | Diagnóstico · ocultar la interfaz |
| `Ctrl` + `Q` | Salir (Enter confirma, Escape cancela) |

Para compilar el ejecutable de Windows: método de editor `CQBRobotBuild.Run`, con la
ruta de salida en la variable de entorno `CQB_N01_BUILD`.

---

## Reproducir los análisis

| Análisis | Comando |
|---|---|
| Pruebas | `python -B -m unittest discover -s tests` |
| Intervalos de diferencias (Newcombe y *bootstrap*) | `python tools/ic_diferencias.py <per_seed_metrics_combined.csv> <salida.json>` |
| Figuras en tercias por tamaño de mapa | `python tools/figuras_tercias.py sweep_results/contract_v3/analysis/official_analysis_20260812T213200_294807Z/per_seed_metrics_combined.csv <carpeta>` |
| Cotejo C01-R1 y N02-R1, sólo con la biblioteca estándar | `python -B -X utf8 tools/cotejo_c01_n02.py` |
| Comprobar las 90 entradas de referencia sin Unity | `python -X utf8 tools/c01_r2.py --check-only --output control_90` |
| Comparar 600 corridas con el CSV incluido | `python -X utf8 tools/robustez_benchmark.py reproducir --out control_600 --procesos 4` |
| Estudio C01 | `python tools/c01_study.py run --output <carpeta> --unity "<ruta>/Unity.exe"` |
| C01, revisión 2 (búsqueda ampliada; ver [docs/c01_r2](docs/c01_r2/LEEME.md)) | `python -X utf8 tools/c01_r2.py --output <carpeta> --project unity/CQBFlow --unity "<ruta>/Unity.exe"` |
| Variación conjunta de la configuración (200 × 30 semillas, 50 y 80 m) | `python -X utf8 tools/robustez_conjunta.py --out <carpeta>` |
| Regenerar las 300 geometrías de C01-R2 y recalcular los pesos | `python -X utf8 tools/reproducir_pesos_r2.py --out salida_pesos` |
| Pesos de los criterios con los datos incluidos | `python -X utf8 tools/pesos_seleccion.py docs/sensibilidad_seleccion/criterios_final.json docs/c01_r2/summary.json <salida.json>` |
| Umbrales del perfil de calidad (×0.5–1.5) | `python -X utf8 tools/barrido_umbrales.py sweep_results/contract_v3/analysis/official_analysis_20260812T213200_294807Z/per_seed_metrics_combined.csv <salida.json>` |
| Estudio N01 | `python tools/n01_study.py --unity "<ruta>/Unity.exe" --output <carpeta>` |
| Navegabilidad N02-R1 (reproduce `examples/N02/revision_R1/`) | `python -B -m tools.reconcile_n02_revision --original examples/N02/original --n01 examples/N02/contraste_N01/RESULTADOS_N01.json --output <carpeta>` |
| Cierre de una puerta a la vez (unos 3 min) | `python -B -m tools.n02_puertas --n02 examples/N02/original --output <carpeta>` |
| Comprobaciones frente a fuentes sobre instalaciones de entrenamiento (390 solicitudes de 20 m; ver [docs/comprobaciones_cqb](docs/comprobaciones_cqb/LEEME.md)) | `python -X utf8 tools/comprobaciones_cqb.py --inputs examples/N02/original/entradas docs/c01_r2/inputs --output <carpeta>` |
| Comparación con varios criterios | `python tools/criterios_multiples.py sweep_results/contract_v3/analysis/official_analysis_20260812T213200_294807Z/per_seed_metrics_combined.csv examples/N02/original/entradas <salida.json>` |
| Servidor portable | `python -m PyInstaller --onedir --name ServidorPlanos --paths . --collect-submodules generators --collect-submodules utils tools/servidor_portable.py` |

Las herramientas se describen en [tools/LEEME_HERRAMIENTAS.md](tools/LEEME_HERRAMIENTAS.md).
Los datos por semilla de la comparación oficial están en `sweep_results/contract_v3/analysis/`.

---

## Estructura del repositorio

```
api/            Servicio Flask local (generación, evaluación, planos guardados)
generators/     Binary Space Partitioning, Partition-Pack y Shape Grammar
utils/          Contrato de evaluación, métricas, validación, reparaciones, exportación
tools/          Análisis, estudios C01/N01/N02, verificadores y servidor portable
tests/          99 pruebas de regresión
examples/       Planos y entradas fijadas (C01, N01, N02) para repetir los estudios
unity/CQBFlow/  Proyecto Unity portable (Assets, Packages, ProjectSettings)
sweep_results/  Métricas por semilla de la comparación oficial
docs/           Contrato, procedencia, evidencia N01, licencias e imágenes
tesis/scripts/  Scripts que generan las figuras de la tesis
```

---

## Alcance

- Las conclusiones describen **estas tres implementaciones** con una configuración
  experimental y mapas de 50 y 80 m. No describen a toda la familia de cada algoritmo.
- N01 y N02 usan un agente **holonómico ideal con mapa conocido**; no modelan
  ruedas, dinámica, ruido de sensores ni robots físicos. N02 examina puertas
  abiertas y el cierre de una a la vez; el agente no abre puertas.
- Los ocupantes son estáticos. El software no modela acciones tácticas ni evalúa
  la eficacia del entrenamiento.

---

## Cómo citar

```bibtex
@mastersthesis{OrdazSanchez2026CQB,
  author = {Ordaz S{\'a}nchez, Samuel},
  title  = {Generaci{\'o}n procedural y evaluaci{\'o}n de distribuciones interiores
            orientadas a la simulaci{\'o}n de combate en espacios cerrados},
  school = {Centro de Investigaci{\'o}n en Matem{\'a}ticas (CIMAT)},
  year   = {2026},
  type   = {Tesis de Maestr{\'i}a en Ciencias con orientaci{\'o}n en Rob{\'o}tica}
}
```

También puedes usar el botón *Cite this repository* (archivo `CITATION.cff`).

---

## Licencia y recursos

La licencia del código propio **aún no está definida**: el repositorio es público
para consulta, pero esto no concede una licencia de software libre. Detalles en
[docs/LICENCIA_Y_RECURSOS.md](docs/LICENCIA_Y_RECURSOS.md).

- La variante de Unity publicada usa figuras y armas hechas con primitivas. Los
  modelos de terceros del proyecto de trabajo no se distribuyen.
- La versión portable incluye bibliotecas de Python (Flask, NumPy, SciPy, pandas,
  Shapely, Matplotlib, NetworkX) con sus propias licencias, listadas en
  [docs/DEPENDENCIAS_LICENCIAS.json](docs/DEPENDENCIAS_LICENCIAS.json).

**Autor:** Samuel Ordaz Sánchez · CIMAT

**Dirección de tesis:** Dr. Hector Cardona Reyes · **Codirección:** Dr. Carlos Alberto Lara Álvarez

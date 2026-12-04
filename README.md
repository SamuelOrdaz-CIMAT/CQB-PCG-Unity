# Generación de distribuciones espaciales e integración con Unity

Flujo de investigación que configura, genera, postprocesa, enriquece y deduplica,
evalúa y exporta distribuciones de habitaciones, corredores y puertas. Compara
implementaciones propias de BSP, Partition-Pack y Shape Grammar. La API del
demostrador utiliza Shape Grammar.

El proyecto Unity permite cargar un JSON identificado, orientarse con el plano,
observar ocupantes estáticos, interactuar con una puerta y conservar registros.
Esta entrega portable utiliza figuras humanas simples hechas con primitivas de
Unity. Los modelos detallados, armas, efectos y ML-Agents del proyecto de trabajo
no se distribuyen ni son necesarios para este caso.

## Requisitos

- Python 3.12 de 64 bits.
- Unity **2022.3.62f3** para abrir la escena o compilarla.
- Windows para el ejecutable de escritorio y los comandos de este documento.
- Git para conservar versiones. La licencia del código propio está pendiente;
  véase [docs/LICENCIA_Y_RECURSOS.md](docs/LICENCIA_Y_RECURSOS.md).

## Inicio rápido en Windows

Desde la raíz de este repositorio:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
.\.venv\Scripts\python.exe tools/run_api.py
```

El servicio escucha en `http://127.0.0.1:5000`. Está configurado para uso local.
En otra terminal:

```powershell
curl.exe http://127.0.0.1:5000/health
curl.exe "http://127.0.0.1:5000/generate?algo=shape_grammar&seed=10&map_size=20&max_retries=1&min_score=0&strict=false"
```

`/health` declara el contrato 3.0 y el motor del servicio. `/generate` devuelve
JSON con configuración, semilla, identidad, geometría, métricas y estados.
Una respuesta rechazada debe conservarse como tal. `ok` refleja aceptación;
generar una distribución no garantiza su aceptación técnica o de escenario.

## Abrir Unity

1. Añade `unity/CQBFlow/` a Unity Hub y abre con la versión indicada.
2. Abre `Assets/Scenes/CQBFlow.unity` y entra en Play.
3. La escena carga inicialmente el JSON incluido; no requiere la API para esa
   carga. El selector permite solicitar otros planos cuando la API está activa.
4. Usa F1 para instrucciones, F4 para el plano y F9 para el estado del caso.
   El panel identifica el siguiente paso y sus condiciones.
5. F6 prepara el candidato y F7 inicia. Desplázate con WASD, mira manteniendo
   el botón derecho y acciona puertas con E. Registra observaciones con Y/U;
   F8 reinicia conservando el registro. Sigue las instrucciones del panel.

Los puntos P1/P2 son de observación; D identifica la puerta y A/B los ocupantes.
El caso conserva el orden V1, V2, V4, V3 y distingue la puerta cerrada y abierta.
Las poses automáticas de comprobación no sustituyen un recorrido humano.

![Vista de la puerta abierta y el ocupante procedural](docs/images/puerta_abierta.png)

Vista capturada durante una comprobación automática de la variante portable.
La puerta oculta o permite observar a A; esta imagen no documenta una actividad
humana completa ni un dictamen de adecuación.

Los JSON, estados, sesiones y eventos se escriben en
`Application.persistentDataPath/CQBPlans_UnityCaso/`, bajo la identidad
`CQBResearchPortable/CQBFlowPortable`. La ubicación exacta aparece en los registros
de Unity. Las comprobaciones del editor escriben también en `DesktopEvidence/`.

Para regenerar la escena y los recursos procedurales se incluye
`Tools > CQB > Portable > Preparar escena`. Para compilar:
`Tools > CQB > Portable > Compilar escritorio`.

## Comparar las tres implementaciones

```powershell
.\.venv\Scripts\python.exe tools/benchmark_algorithms.py --algorithms bsp_baseline partition_pack shape_grammar --num-seeds 1 --seed-start 0 --map-size 20 --output-dir output/ejemplo_comparativo
```

Este comando crea una comparación nueva y pequeña; no reproduce el experimento
histórico. La API conserva alias de compatibilidad como `bsp`, pero los resuelve
a Shape Grammar. Para comparar realmente los métodos utiliza el comando anterior.

## Comprobaciones y procedencia

```powershell
.\.venv\Scripts\python.exe tools/verify_geometry_revision.py --output output/verificacion_geometrica.json
.\.venv\Scripts\python.exe tools/verify_delivery.py --output output/verificacion_entrega.json
```

Las pruebas geométricas cubren casos focales y no constituyen verificación
exhaustiva. El CSV histórico incluido contiene los 600 registros conservados y
se utiliza para regresiones de presentación; no contiene sus geometrías completas
ni permite reconstruir el ejecutable histórico. El ejemplo JSON de semilla 10 es
una exportación archivada, no una ejecución nueva. Sus huellas y las copias de
código constan en [docs/PROCEDENCIA_COPIA.json](docs/PROCEDENCIA_COPIA.json).

[docs/VERIFICACION_ENTREGA.json](docs/VERIFICACION_ENTREGA.json) identifica las
comprobaciones de esta entrega y sus límites. La plantilla para GitHub Actions
se conserva en `docs/ci/checks.yml.example`. Su activación está pendiente porque
la conexión de publicación no autoriza escribir workflows. No se ha ejecutado
CI en GitHub.

La guía de [publicación](docs/PUBLICACION.md) separa el contenido del repositorio,
los ejecutables y las decisiones de licencia aún pendientes.

## Alcance

Las métricas describen propiedades computacionales de las distribuciones.
Validez técnica, aceptación y perfiles espacial y exploratorio son estados
distintos. La coherencia ramal–troncal no equivale a conectividad global y la
carga de reparación es un cociente parcial de contadores del postproceso.

La actividad se realiza en escritorio. VR es un uso posterior previsto. El
recorrido humano completo y el dictamen de adecuación del caso siguen pendientes;
las comprobaciones automáticas no acreditan eficacia de entrenamiento, desempeño
robótico ni adecuación táctica general. Esta variante portable no sustituye las
capturas ni los recursos visuales identificados en la tesis.

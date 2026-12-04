# Publicación del entregable

Repositorio público: [SamuelOrdaz-CIMAT/CQB-PCG-Unity](https://github.com/SamuelOrdaz-CIMAT/CQB-PCG-Unity).

La licencia del código propio todavía debe acordarse. Las verificaciones locales
se documentan por separado de la publicación. GitHub Actions no está activado;
su plantilla permanece en `docs/ci/checks.yml.example`.

## Contenido

- `api/`, `generators/`, `utils/` y `config.py`: flujo Python.
- `tools/`: comparación, verificadores y arranque local de la API.
- `tests/`: regresiones de código y presentación de registros.
- `unity/CQBFlow/`: Assets, Packages y ProjectSettings con sus metadatos.
- `examples/`: JSON archivado para la demostración sin conexión.
- `sweep_results/contract_v3/analysis/`: un CSV histórico para las regresiones.
- `docs/`: alcance, procedencia, verificaciones y recursos utilizados.

El repositorio excluye los cachés Unity y Python, entornos virtuales, registros
de usuario, compilaciones, tesis, biblioteca de artículos y recursos visuales
de terceros no autorizados. La ausencia de archivos grandes en esta variante
evita requerir Git LFS para el contenido actual; si se incorporan nuevos modelos,
deben revisarse tamaño y permisos antes de añadirlos.

## Pendientes de publicación y mantenimiento

1. Acordar y añadir la licencia del código propio.
2. Activar GitHub Actions cuando exista una conexión con permiso de workflows,
   trasladando `docs/ci/checks.yml.example` a `.github/workflows/checks.yml`.
3. Conservar la procedencia de futuras revisiones y repetir las comprobaciones
   que correspondan a sus cambios.

Esta publicación parte de una instantánea del entregable verificado. El historial
de preparación local se conserva en el paquete de entrega y su bundle. Los dos
repositorios anteriores del proyecto no se sobrescriben ni se modifican.

## Ejecutable

Una compilación de escritorio es un artefacto separado del código fuente.
Puede adjuntarse a una versión de GitHub una vez acordadas licencia y publicación.
Debe conservarse su registro de compilación y distinguir las comprobaciones
automatizadas de un recorrido humano y de una evaluación de adecuación.

## Referencias de herramientas

- [Unity 2022.3: argumentos de línea de comandos](https://docs.unity3d.com/2022.3/Documentation/Manual/EditorCommandLineArguments.html).
- [Unity: BuildPipeline.BuildPlayer](https://docs.unity3d.com/2022.3/Documentation/ScriptReference/BuildPipeline.BuildPlayer.html).
- [GitHub: archivos grandes](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github).

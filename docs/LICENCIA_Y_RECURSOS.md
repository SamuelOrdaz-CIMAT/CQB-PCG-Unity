# Licencia y recursos de la entrega

La licencia del código propio debe acordarse con el autor y, cuando corresponda,
con sus asesores o CIMAT. No se ha asignado una licencia de software abierto en
esta entrega. La visibilidad pública en GitHub no debe presentarse como una
concesión de licencia abierta.

Esta variante excluye los modelos FBX de soldados, armas, efectos, modelos de
aprendizaje y paquetes locales de ML-Agents del proyecto de trabajo. Sus permisos
de redistribución no están documentados aquí. No se han convertido sus mallas ni
texturas a otro formato para distribuirlas indirectamente.

Los ocupantes de la variante portable se construyen mediante primitivas y
materiales creados con Unity. Conservan identificadores, posiciones y colliders
del procedimiento de colocación; su apariencia es distinta de la tesis. No tienen
movimiento autónomo ni una política aprendida.

El editor y el motor Unity son requisitos externos sujetos a sus condiciones.
Las bibliotecas Python se instalan desde su distribuidor y mantienen sus licencias;
no se incluye su código dentro del repositorio. La versión portable publicada como *Release* sí las incluye, empaquetadas con PyInstaller, bajo sus propias licencias (véase `docs/DEPENDENCIAS_LICENCIAS.json`). La lista de paquetes queda fijada
en `requirements-lock.txt` y se comprueba con `pip check`.


# Reproducción de N02-R1

Las 90 entradas y los resultados originales se conservan en `original/`.
`revision_R1/` conserva la corrección posterior. Los registros de `contraste_N01/`
permiten repetir el cotejo de existencia de ruta; no son una copia de todas las imágenes de N01.

Desde la raíz de CQB, con las dependencias de `requirements.txt` instaladas:

```powershell
python -B -m unittest discover -s tests -v
python -B -m tools.reconcile_n02_revision --original examples/N02/original --n01 examples/N02/contraste_N01/RESULTADOS_N01.json --output output/N02_repeticion_nueva
python -B -m tools.n02_figuras --n02 examples/N02/original --results output/N02_repeticion_nueva/resultados --output output/N02_repeticion_nueva/figuras
```

Usa una salida nueva. La herramienta comprueba las huellas, recalcula sobre los JSON
conservados y compara con el original; no genera geometrías. Los registros originales
y las 600 corridas históricas no se sobrescriben. El cambio de nombre del indicador de
habitaciones se reconcilia explícitamente al comparar resultados.

El indicador actual mide permanencia en la componente que toca más habitaciones,
sin origen fijo; no demuestra dos rutas alternativas para el robot. La conectividad
se calcula sin permitir contacto sólo diagonal, igual que A* sin cortar esquinas.

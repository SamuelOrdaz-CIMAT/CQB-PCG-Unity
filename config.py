"""
Configuracion principal del generador de mapas CQB.

Lee esto como un panel de control. Cambia valores, no nombres: otros modulos
importan estas constantes directamente.

Unidades:
  - Longitudes: metros
  - Areas: metros cuadrados
  - Ratios y probabilidades: 0.0 a 1.0

Nota:
  Las referencias externas delimitan conceptos o aportan valores de contexto.
  Salvo indicacion expresa de aplicabilidad, los numeros son decisiones de diseno
  o calibraciones del prototipo y no acreditan cumplimiento normativo o tactico.
"""


# -----------------------------------------------------------------------------
# Mapa
# -----------------------------------------------------------------------------

# Tamano del mapa. Rango recomendado: 20.0 a 80.0 m; ideal CQB: 30.0 a
# 50.0 m. El valor 80.0 m es prueba de estres: no es minimo normativo, evalua
# si el generador conserva conectividad, circulacion y visibilidad en plantas
# grandes. Marco: NTOA TROS 2023 + NIJ/OJP 2024 para escenarios de
# entrenamiento; FGI queda pendiente si se requiere programa clinico formal.
MAP_SIZE = 50.0


# -----------------------------------------------------------------------------
# Puertas
# -----------------------------------------------------------------------------

# IBC 2021 sec. 1010: vano libre minimo de 32 in = 0.813 m.
DOOR_WIDTH = 0.813

# Heuristica tactica: separa vanos enfrentados para reducir alineaciones directas
# de umbral. Marco: NTOA TROS 2023 + College of Policing APP 2024.
# Valor calibrado por el proyecto, no cita dimensional literal.
MIN_OFFSET = 1.2


# -----------------------------------------------------------------------------
# Pasillos
# -----------------------------------------------------------------------------

# Pasillo principal. Decision geometrica del perfil experimental. Las referencias
# de egreso y circulacion son contexto dimensional, no validacion del escenario.
CORRIDOR_WIDTH_TRUNK = 1.8

# Pasillo secundario. Decision geometrica del perfil experimental.
CORRIDOR_WIDTH_BRANCH = 1.2


# -----------------------------------------------------------------------------
# Habitaciones y programa arquitectonico
# -----------------------------------------------------------------------------

# Decision del programa del prototipo; la referencia clinica es contextual y no
# convierte el entorno generado en una instalacion conforme a FGI.
MIN_ROOM_AREA_SMALL = 8

# Decision para distinguir una habitacion dominante dentro del perfil.
MIN_ROOM_AREA_DOMINANT = 18.58

# Lado minimo usable. Esta por encima del minimo habitable IBC de 7 ft / 2.134 m
# y produce cuartos mas jugables/creibles.
MIN_ROOM_SIZE = 3.8

# Heuristica de subdivision: evita cuartos muy profundos antes de partirlos.
MAX_ROOM_SIZE = 10.0

# Criterio de proporcion: evita cuartos tipo tunel y mejora visibilidad/uso.
MAX_ASPECT_RATIO = 1.5


# -----------------------------------------------------------------------------
# Construccion
# -----------------------------------------------------------------------------

# ISO 1006: modulo basico de coordinacion modular = 100 mm.
GRID_SNAP = 0.10

# Muro delgado para simulacion. Marco: ACI 318-19 y tamanos nominales CMU.
WALL_THICKNESS = 0.10

# ~60 in / 1.525 m, asociado a clearance accesible para banos/servicios.
# Es una adaptacion geometrica, no una verificacion de accesibilidad.
MIN_NESTED_SIZE = 1.5

# Cantidades objetivo del perfil espacial experimental.
DOMINANT_ROOMS_TARGET = 1
NESTED_ROOMS_TARGET = 2


# -----------------------------------------------------------------------------
# Conectividad y egreso
# -----------------------------------------------------------------------------

# Limites exploratorios del perfil de calidad; no son requisitos universales.
MIN_CHOKE_RATIO = 0.05

# Limite exploratorio superior del mismo perfil.
MAX_CHOKE_RATIO = 0.30

# Activa el requisito de ciclo del perfil espacial, no de la validez tecnica.
LOOP_GUARANTEE = True

# Referencia de normalizacion adaptada. No es un umbral publicado de riesgo LoS.
L_REF = 15.0


# -----------------------------------------------------------------------------
# Umbrales exploratorios de calidad
# -----------------------------------------------------------------------------

# Umbrales del perfil exploratorio. Se reportan por sensibilidad y no intervienen
# en valid_technical ni accepted.
MAX_FUNNEL_EXP = 0.60

# Calibracion del prototipo. La doctrina urbana aporta contexto conceptual, no
# prescribe este valor.
MAX_LOS_RISK = 0.85

# Calibracion de la razon geometrica 1 - lado_corto/lado_largo.
MAX_ROOM_ELONGATION = 0.65

# Calibracion de diversidad de alineaciones. La literatura espacial es conceptual.
MIN_SPATIAL_COMPLEXITY = 0.10

# Calibracion de la proporcion de ramales conectados a troncales.
MIN_CORRIDOR_COHERENCE = 0.30

# Calibracion del maximo de area de circulacion respecto del area neta.
MAX_CIRCULATION = 0.35


# -----------------------------------------------------------------------------
# Aleatoriedad
# -----------------------------------------------------------------------------

# Usa un entero para reproducibilidad; None para aleatorio.
SEED = None


# -----------------------------------------------------------------------------
# Probabilidades de generacion
# -----------------------------------------------------------------------------

# Probabilidad calibrada del generador; no proviene de una frecuencia publicada.
CORRIDOR_SECOND_DOOR_PROB = 0.92

# Probabilidad calibrada para crear recintos anidados.
NESTED_ROOM_PROB = 0.12


# -----------------------------------------------------------------------------
# Referencias contextuales
# -----------------------------------------------------------------------------
# Su presencia no convierte automaticamente un parametro en requisito normativo.
# La matriz de fundamentacion registra aplicabilidad, pagina y papel de cada una.
#
# IBC 2021, Chapter 10 Means of Egress:
# https://codes.iccsafe.org/content/IBC2021P2/chapter-10-means-of-egress
#
# IBC, Chapter 12 Interior Environment:
# https://codes.iccsafe.org/content/IBC2018/chapter-12-interior-environment
#
# FGI Guidelines:
# https://fgiguidelines.org/
# Nota: FGI 2022 queda pendiente si se requiere programa clinico formal; no se
# usa como fuente principal sin consulta directa.
#
# 2010 ADA Standards:
# https://www.ada.gov/law-and-regs/design-standards/2010-stds/
#
# ISO 1006 modular coordination:
# https://www.iso.org/standard/5470.html
#
# ACI 318-19 preview:
# https://www.concrete.org/Portals/0/Files/PDF/Previews/318-19_preview.pdf
#
# CMU sizes:
# https://www.masonryandhardscapes.org/resource/cmu-tec-001/
#
# NTOA Tactical Response and Operations Standard 2023:
# https://ntoa.org/pdf/TROS.pdf
#
# ATP 3-06 / MCTP 12-10B Urban Operations (2022):
# https://irp.fas.org/doddir/army/atp3_06.pdf
#
# Kleygrewe et al., Virtual reality training for police officers:
# https://doi.org/10.1080/15614263.2023.2176307
#
# Fuentes actualizadas 2021-2026 para metricas espaciales:
# docs/FUENTES_ACTUALIZADAS_2021_2026.md

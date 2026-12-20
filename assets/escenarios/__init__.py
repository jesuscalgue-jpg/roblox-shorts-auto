"""
Paquete modular de escenarios 3D reutilizables para Shorts verticales estilo Roblox.
Incluye constructores, puntos de vista de cámara precalculados y waypoints transitables.
"""

from .metadatos import (
    ALIAS_ESCENARIOS,
    CAMARAS_DISPONIBLES_POR_ESCENARIO,
    ESCENARIOS_CANONICOS,
    LIMITES_SUELO_POR_ESCENARIO,
    OBSTACULOS_2D_POR_ESCENARIO,
    WAYPOINTS_POR_ESCENARIO,
    calcular_ruta_segura_2d,
    resolver_nombre_escenario,
    resolver_waypoint_escenario,
)

try:
    import bpy as _bpy  # noqa: F401
    _TIENE_BPY = True
except ImportError:
    _TIENE_BPY = False

if _TIENE_BPY:
    from .banco import CAMARAS_BANCO, LIMITES_CAMARA_BANCO, construir_escenario_banco
    from .campo_futbol import CAMARAS_CAMPO_FUTBOL, construir_escenario_campo_futbol
    from .colegio import CAMARAS_COLEGIO, LIMITES_CAMARA_COLEGIO, construir_escenario_colegio
    from .dormitorio import CAMARAS_DORMITORIO, LIMITES_CAMARA_DORMITORIO, construir_escenario_dormitorio
    from .gran_calle import CAMARAS_GRAN_CALLE, PUNTOS_VECINOS_GRAN_CALLE, construir_escenario_gran_calle
    from .hospital import CAMARAS_HOSPITAL, LIMITES_CAMARA_HOSPITAL, construir_escenario_hospital
    from .mansion import CAMARAS_MANSION, LIMITES_CAMARA_MANSION, construir_escenario_mansion
    from .parque import CAMARAS_PARQUE, construir_escenario_parque
    from .playa import CAMARAS_PLAYA, construir_escenario_playa
    from .prision import CAMARAS_PRISION, LIMITES_CAMARA_PRISION, construir_escenario_prision

    CONSTRUCTORES_ESCENARIOS_NUEVOS = {
        "dormitorio": construir_escenario_dormitorio,
        "colegio": construir_escenario_colegio,
        "parque": construir_escenario_parque,
        "hospital": construir_escenario_hospital,
        "campo_futbol": construir_escenario_campo_futbol,
        "gran_calle": construir_escenario_gran_calle,
        "banco": construir_escenario_banco,
        "prision": construir_escenario_prision,
        "playa": construir_escenario_playa,
        "mansion": construir_escenario_mansion,
    }

    CAMARAS_ESCENARIOS_MODULARES = {
        "dormitorio": CAMARAS_DORMITORIO,
        "colegio": CAMARAS_COLEGIO,
        "parque": CAMARAS_PARQUE,
        "hospital": CAMARAS_HOSPITAL,
        "campo_futbol": CAMARAS_CAMPO_FUTBOL,
        "gran_calle": CAMARAS_GRAN_CALLE,
        "banco": CAMARAS_BANCO,
        "prision": CAMARAS_PRISION,
        "playa": CAMARAS_PLAYA,
        "mansion": CAMARAS_MANSION,
    }
else:
    CONSTRUCTORES_ESCENARIOS_NUEVOS = {}
    CAMARAS_ESCENARIOS_MODULARES = {}

__all__ = [
    "ALIAS_ESCENARIOS",
    "ESCENARIOS_CANONICOS",
    "LIMITES_SUELO_POR_ESCENARIO",
    "WAYPOINTS_POR_ESCENARIO",
    "OBSTACULOS_2D_POR_ESCENARIO",
    "CAMARAS_DISPONIBLES_POR_ESCENARIO",
    "CONSTRUCTORES_ESCENARIOS_NUEVOS",
    "CAMARAS_ESCENARIOS_MODULARES",
    "calcular_ruta_segura_2d",
    "resolver_nombre_escenario",
    "resolver_waypoint_escenario",
]

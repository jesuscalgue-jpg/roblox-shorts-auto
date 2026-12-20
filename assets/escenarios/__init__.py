"""
Paquete modular de escenarios 3D reutilizables para Shorts verticales estilo Roblox.
"""

from .dormitorio import construir_escenario_dormitorio
from .colegio import construir_escenario_colegio
from .parque import construir_escenario_parque
from .hospital import construir_escenario_hospital
from .campo_futbol import construir_escenario_campo_futbol
from .gran_calle import PUNTOS_VECINOS_GRAN_CALLE, construir_escenario_gran_calle

CONSTRUCTORES_ESCENARIOS_NUEVOS = {
    "dormitorio": construir_escenario_dormitorio,
    "colegio": construir_escenario_colegio,
    "parque": construir_escenario_parque,
    "hospital": construir_escenario_hospital,
    "campo_futbol": construir_escenario_campo_futbol,
    "gran_calle": construir_escenario_gran_calle,
}

__all__ = [
    "CONSTRUCTORES_ESCENARIOS_NUEVOS",
    "PUNTOS_VECINOS_GRAN_CALLE",
    "construir_escenario_dormitorio",
    "construir_escenario_colegio",
    "construir_escenario_parque",
    "construir_escenario_hospital",
    "construir_escenario_campo_futbol",
    "construir_escenario_gran_calle",
]

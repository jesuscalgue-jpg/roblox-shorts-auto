"""Parámetros que corresponden a canales existentes de PersonajeBase."""
import json

from .recetas import CatalogoRecetas, claves, numero


LIMITES = {
    "cejas_mm": (-19, 36), "cejas_grados": (-26, 29),
    "apertura_ojos": (.07, 1.25), "escala_pupilas": (.42, 1.16),
    "ancho_boca": (.48, 1.32), "apertura_boca": (.49, 2.52), "sonrisa_grados": (-30, 34),
}
MIRADA = {"mirada_x_mm": (-12, 12), "mirada_z_mm": (-10, 10)}
INSTRUCCIONES = f"""Crea una expresión facial. Parámetros numéricos obligatorios y sus intervalos
inclusivos: {json.dumps(LIMITES)}. Opcionales: {json.dumps(MIRADA)}.
Usa escala 1 para tamaño normal, 0 para ángulos y desplazamientos neutros.
cejas_grados positivo indica enfado y sonrisa_grados negativo indica tristeza.
Excepto ancho_boca y apertura_boca, admite también pares [izquierda,derecha] para asimetrías.
Sin campos adicionales."""


def validar_expresion(receta):
    claves(receta, LIMITES, MIRADA)
    for campo, limites in (LIMITES | MIRADA).items():
        valor = receta.get(campo, 0)
        if isinstance(valor, list) and campo not in ("ancho_boca", "apertura_boca"):
            if len(valor) != 2:
                raise ValueError(f"{campo} requiere dos lados")
            for lado in valor:
                numero(lado, *limites, campo)
        else:
            numero(valor, *limites, campo)


def pose_facial(receta):
    validar_expresion(receta)

    def canal(nombre):
        valor = receta.get(nombre, 0)
        return tuple(valor) if isinstance(valor, list) else valor

    pose = ((canal("cejas_mm"), canal("cejas_grados")),
            (canal("apertura_ojos"), canal("escala_pupilas")),
            (canal("ancho_boca"), canal("apertura_boca"), canal("sonrisa_grados")))
    return pose, (canal("mirada_x_mm"), canal("mirada_z_mm"))


def catalogo_expresiones(escenas=(), cabecera=None):
    from .expresiones import listar_expresiones
    return CatalogoRecetas("expresiones", listar_expresiones(), validar_expresion, INSTRUCCIONES,
                           lambda d: {"uso": str(d.get("uso") or "")[:300]}, escenas, cabecera)

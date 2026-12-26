"""Peinados en coordenadas de Slot_Cabeza (coronilla en Z=0, frente hacia -Y)."""

from math import cos, isclose, pi, sin

import bmesh
import bpy
from mathutils import Matrix


# RGB lineal para Base Color de Principled BSDF.
COLORES_PELO = {
    "castano_claro": (0.32, 0.16, 0.065),
    "castano_oscuro": (0.095, 0.043, 0.018),
    "negro": (0.016, 0.012, 0.010),
    "rubio": (0.80, 0.52, 0.19),
    "pelirrojo": (0.48, 0.095, 0.025),
    "gris_canoso": (0.41, 0.42, 0.44),
    "blanco_viejo": (0.85, 0.83, 0.78),
}
PEINADOS_SOLO_ADULTOS = {"calvo_viejo"}


# Cada bloque define dimensiones, centro y giro alrededor de Z en radianes.
def _casquete():
    yield (0.55, 0.55, 0.14), (0, 0, 0.035), 0
    yield (0.54, 0.13, 0.27), (0, 0.22, -0.07), 0
    for lado in (-1, 1):
        yield (0.09, 0.42, 0.20), (lado * 0.245, 0.025, -0.055), 0


def _afro():
    yield (0.59, 0.59, 0.29), (0, 0, 0.08), 0
    for cantidad, radio, z, ancho in ((10, 0.285, 0.025, 0.25), (8, 0.21, 0.18, 0.23)):
        for i in range(cantidad):
            angulo = 2 * pi * i / cantidad
            yield (ancho, ancho, 0.23), (radio*cos(angulo), radio*sin(angulo), z), angulo
    yield (0.31, 0.31, 0.15), (0, 0, 0.245), 0


def _calvo_viejo():
    yield (0.51, 0.105, 0.21), (0, 0.234, -0.18), 0
    for lado in (-1, 1):
        yield (0.092, 0.39, 0.17), (lado * 0.239, 0.045, -0.145), 0
        yield (0.072, 0.09, 0.14), (lado * 0.247, -0.124, -0.21), 0


def _flequillo():
    yield from _casquete()
    for x, z, giro in ((-0.166, -0.005, -0.10), (0, -0.025, -0.08), (0.165, -0.048, -0.06)):
        yield (0.185, 0.145, 0.13), (x, -0.239, z), giro


def _largo_recto():
    yield from _casquete()
    yield (0.55, 0.15, 0.55), (0, 0.222, -0.26), 0
    for lado in (-1, 1):
        yield (0.108, 0.42, 0.54), (lado * 0.249, 0.036, -0.246), 0


def _coleta():
    yield from _casquete()
    yield (0.21, 0.17, 0.16), (0, 0.286, 0.048), 0
    yield (0.235, 0.19, 0.29), (0, 0.381, -0.041), 0
    yield (0.185, 0.15, 0.20), (0, 0.406, -0.217), 0


def _rizado():
    yield from _casquete()
    for fila in range(5):
        for columna in range(5):
            alterno = (fila + columna) % 2
            x = (columna - 2) * 0.111 + 0.012 * (fila % 2)
            y = (fila - 2) * 0.113
            z = 0.132 - 0.075 * (x*x + y*y) / 0.10 + 0.014 * alterno
            yield (0.144, 0.147, 0.136), (x, y, z), 0.22 * (2 * alterno - 1)


_MODELOS = {
    "afro": _afro, "calvo_viejo": _calvo_viejo, "flequillo": _flequillo,
    "largo_recto": _largo_recto, "coleta": _coleta, "rizado": _rizado,
}


def _llenar_malla(malla, bloques):
    bm = bmesh.new()
    try:
        for dimensiones, centro, giro in bloques:
            matriz = (Matrix.Translation(centro) @ Matrix.Rotation(giro, 4, "Z")
                      @ Matrix.Diagonal((*dimensiones, 1)))
            bmesh.ops.create_cube(bm, size=1, matrix=matriz)
        for cara in bm.faces:
            cara.smooth = True
        bm.to_mesh(malla)
    finally:
        bm.free()


def aplicar_pelo(personaje, tipo_pelo, color_pelo=None, es_nino=False):
    """Acepta la raíz de crear_nino o las partes de cargar_personaje. Devuelve Pelo_Base.

    Indica es_nino=True para menores con proporciones personalizadas. La cabeza
    a escala local 1.20 de crear_nino también se reconoce con cualquier nombre.
    Conserva la visibilidad del pelo (por ejemplo, cuando lleva gorra).
    """
    if tipo_pelo not in _MODELOS:
        raise ValueError(f"Peinado desconocido: {tipo_pelo}")
    raiz = personaje["root"] if isinstance(personaje, dict) else personaje
    partes = {obj.get("parte"): obj for obj in raiz.children_recursive}
    cabeza = partes.get("cabeza")
    pelo = partes.get("pelo")
    slot = partes.get("slot_cabeza")
    if cabeza is None or slot is None or slot.parent != cabeza or pelo is None or pelo.parent != slot:
        raise ValueError("Se necesita un personaje con la jerarquía cabeza / slot_cabeza / pelo.")
    if tipo_pelo in PEINADOS_SOLO_ADULTOS and (
        es_nino or all(isclose(s, 1.20, abs_tol=0.00001) for s in cabeza.scale)
    ):
        raise ValueError(f"El peinado '{tipo_pelo}' es exclusivo de adultos.")

    if color_pelo is None:
        color_pelo = "blanco_viejo" if tipo_pelo == "calvo_viejo" else "castano_oscuro"
    if color_pelo not in COLORES_PELO:
        raise ValueError(f"Color de pelo desconocido: {color_pelo}")
    rgba = (*COLORES_PELO[color_pelo], 1.0)
    anterior = pelo.data
    material_anterior = pelo.active_material
    nueva = bpy.data.meshes.new(f"Pelo_{tipo_pelo}")
    nombre_mat = f"mat_pelo_shared_{color_pelo}"
    material = bpy.data.materials.get(nombre_mat)
    creado = False
    try:
        _llenar_malla(nueva, _MODELOS[tipo_pelo]())
        if material is None:
            material = material_anterior.copy()
            material.name = nombre_mat
            material.diffuse_color = rgba
            shader = next(n for n in material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            shader.inputs["Base Color"].default_value = rgba
            material["pelo_modular"] = True
            material["_compartido"] = True
            creado = True
        nueva.materials.append(material)
        nueva["pelo_modular"] = True
        pelo.data = nueva
    except Exception:
        bpy.data.meshes.remove(nueva)
        if creado and material is not None and not material.users:
            bpy.data.materials.remove(material)
        raise

    if anterior.get("pelo_modular") and not anterior.users:
        bpy.data.meshes.remove(anterior)
    if material_anterior is not None and not material_anterior.users and not material_anterior.get("_protegido_escena"):
        if material_anterior.get("pelo_modular") or material_anterior.get("_compartido"):
            bpy.data.materials.remove(material_anterior)
    return pelo

"""
render_blender.py
Renderiza escenas modulares de Shorts 3D verticales (1080x1920, 24 FPS, EEVEE + AgX)
a partir de un guion JSON usando assets/personaje_base.blend.

Incluye:
- Animación facial expresiva por emoción ("feliz", "sorprendido", "enfadado", "neutral")
  integrada con el habla y parpadeo automático natural.
- Cielos con degradado vibrante en el World Shader y nubes low-poly animadas.
- Escenarios muy detallados y coloridos ("pueblo" y "tienda").
- Iluminación cálida con sombras nítidas/suaves y Color Management AgX Punchy.

Ejecución:
    blender --background --python render_blender.py -- --guion guion.json
"""

import glob
import json
import math
import os
import re
import sys
import time
import bpy
import bmesh
from mathutils import Euler, Matrix, Vector


DIR_PROYECTO = os.path.dirname(os.path.abspath(__file__))
if DIR_PROYECTO not in sys.path:
    sys.path.insert(0, DIR_PROYECTO)

from assets.accesorios import aplicar_accesorio, listar_accesorios, quitar_accesorios
from assets.generador_modelos import catalogo_modelos, crear_prop_generado, slug_valido, vincular_props
from assets.generador_animaciones import catalogo_animaciones
from assets.solicitudes import completar_fichas
from assets.eventos_visuales import OBJETIVO_ENTORNO, fotograma, materializar_eventos_visuales, preparar_eventos
from assets.efectos_visuales import coreografiar_eventos, terminar_eventos, tramo_evento
from assets.generador_expresiones import catalogo_expresiones
from assets.generador_escenarios import RESPALDOS, ambiente_escenario, catalogo_escenarios, receta_local
from assets.generador_ropa import ATUENDOS, aplicar_ropa, catalogo_ropa
from assets.generador_accesorios import (
    SLOTS, aplicar_accesorio_generado, catalogo_accesorios, seleccionar_accesorios,
)
from assets.escenarios.metadatos import PLANTA_MODULAR
from assets.animaciones import (
    ANIMACIONES_PERRO, animar_pino_perro, distancia_animacion, normalizar_animacion,
    aplicar_animacion, listar_animaciones, participantes_conversacion, resolver_colisiones_personajes,
    refinar_accion_clasica, suavizar_curvas,
)
from assets.sfx import HUSH, actores_hush, evento_escena
from assets.camara import (
    MAX_PLANOS_ALTOS, PLANOS_ALTOS, animar_trayectoria, colision_tramo_manual, dirigir_escenas,
    es_plano_alto, movimiento_escena, posicionar_camara_segura,
)
from assets.expresiones import aplicar_expresion, listar_expresiones
from assets.nino import crear_nino
from assets.pelos import aplicar_pelo, COLORES_PELO, PEINADOS_SOLO_ADULTOS
from assets.props import (
    PROPS_MANO_VALIDOS, acoplar_prop_mano, crear_prop, listar_props,
    normalizar_nombre_prop, poblar_escena_props,
)


COLORES_PREDEFINIDOS = {
    "rojo": "#E63946",
    "azul": "#1D4ED8",
    "verde": "#16A34A",
    "amarillo": "#FACC15",
    "naranja": "#FB8500",
    "negro": "#111827",
    "blanco": "#F8FAFC",
    "gris": "#64748B",
    "marron": "#5C3A21",
    "piel": "#F4C99E",
    "canela": "#D48C46",
    "crema": "#F5E6CA",
    "dorado": "#EAB308",
    "chocolate": "#4A2C11",
}


# ---------------------------------------------------------------------------
# Utilidades generales y materiales
# ---------------------------------------------------------------------------

def srgb_a_lineal(c):
    """Convierte un canal sRGB [0..1] a espacio lineal de Blender."""
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def parsear_color(valor):
    """Acepta nombre en español, código HEX (#RRGGBB) o lista RGB/RGBA."""
    if isinstance(valor, str):
        texto = valor.strip().lower()
        if texto in COLORES_PREDEFINIDOS:
            texto = COLORES_PREDEFINIDOS[texto]
        if texto.startswith("#"):
            hex_str = texto.lstrip("#")
            if len(hex_str) == 6:
                r = srgb_a_lineal(int(hex_str[0:2], 16) / 255.0)
                g = srgb_a_lineal(int(hex_str[2:4], 16) / 255.0)
                b = srgb_a_lineal(int(hex_str[4:6], 16) / 255.0)
                return (r, g, b, 1.0)
    elif isinstance(valor, (list, tuple)):
        if len(valor) == 3:
            return (float(valor[0]), float(valor[1]), float(valor[2]), 1.0)
        if len(valor) >= 4:
            return tuple(float(x) for x in valor[:4])
    return (0.8, 0.8, 0.8, 1.0)


def asegurar_nodos_material(mat):
    if mat.node_tree is None:
        mat.use_nodes = True
    return mat.node_tree


def aplicar_color_material(
    mat,
    color_rgba,
    roughness=None,
    metallic=None,
    emission_color=None,
    emission_strength=None,
):
    """Actualiza propiedades de un material Principled BSDF en Blender 4.x / 5.x."""
    if mat is None:
        return
    nt = asegurar_nodos_material(mat)
    bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        if roughness is not None and "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = roughness
        if metallic is not None and "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        if emission_strength is not None and emission_strength > 0.0:
            col_em = emission_color if emission_color is not None else color_rgba
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = col_em
            elif "Emission" in bsdf.inputs:
                bsdf.inputs["Emission"].default_value = col_em
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength
    mat.diffuse_color = color_rgba


def crear_material_solido(
    nombre,
    color_hex_o_rgba,
    roughness=0.60,
    metallic=0.0,
    emission_hex=None,
    emission_strength=0.0,
    reutilizar=True,
):
    rgba = parsear_color(color_hex_o_rgba)
    em_rgba = parsear_color(emission_hex) if emission_hex is not None else rgba
    if reutilizar:
        firma = (
            f"mat_shared_"
            f"{int(round(rgba[0] * 200))}_{int(round(rgba[1] * 200))}_{int(round(rgba[2] * 200))}_"
            f"r{int(round((roughness or 0.0) * 10))}_m{int(round((metallic or 0.0) * 10))}_"
            f"e{int(round((emission_strength or 0.0) * 20))}_"
            f"{int(round(em_rgba[0] * 50))}_{int(round(em_rgba[1] * 50))}_{int(round(em_rgba[2] * 50))}"
        )
        existente = bpy.data.materials.get(firma)
        if existente is not None:
            return existente
        nombre = firma

    mat = bpy.data.materials.new(name=nombre)
    if reutilizar:
        mat["_compartido"] = True
    aplicar_color_material(
        mat,
        rgba,
        roughness=roughness,
        metallic=metallic,
        emission_color=em_rgba,
        emission_strength=emission_strength,
    )
    return mat


def crear_material_damero(nombre, color_a, color_b, escala_xy=(1.5, 1.5, 1.5), roughness=0.75):
    """Crea un material procedural cuadriculado o de tablones usando nodos."""
    mat = bpy.data.materials.new(name=nombre)
    nt = asegurar_nodos_material(mat)
    nodes = nt.nodes
    links = nt.links

    bsdf = next((n for n in nodes if n.type == "BSDF_PRINCIPLED"), None)
    tex_coord = nodes.new(type="ShaderNodeTexCoord")
    mapping = nodes.new(type="ShaderNodeMapping")
    checker = nodes.new(type="ShaderNodeTexChecker")

    mapping.inputs["Scale"].default_value = escala_xy
    checker.inputs["Scale"].default_value = 1.0
    checker.inputs["Color1"].default_value = parsear_color(color_a)
    checker.inputs["Color2"].default_value = parsear_color(color_b)

    links.new(tex_coord.outputs["Object"], mapping.inputs["Vector"])
    links.new(mapping.outputs["Vector"], checker.inputs["Vector"])
    if bsdf:
        bsdf.inputs["Roughness"].default_value = roughness
        links.new(checker.outputs["Color"], bsdf.inputs["Base Color"])

    return mat


_CONSERVAR_MATERIALES_COMPARTIDOS = False


def limpiar_escena(conservar_materiales_compartidos=None):
    """Limpia completamente objetos, colecciones, acciones y bloques huérfanos.

    Cuando conservar_materiales_compartidos=True (entre escenas del mismo render),
    conserva los shaders compartidos inmutables ya compilados por EEVEE/llvmpipe.
    """
    if conservar_materiales_compartidos is None:
        conservar_materiales_compartidos = _CONSERVAR_MATERIALES_COMPARTIDOS
    scene = bpy.context.scene
    scene.camera = None

    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for action in list(bpy.data.actions):
        bpy.data.actions.remove(action)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for curve in list(bpy.data.curves):
        bpy.data.curves.remove(curve)
    for light in list(bpy.data.lights):
        bpy.data.lights.remove(light)
    for cam in list(bpy.data.cameras):
        bpy.data.cameras.remove(cam)
    for mat in list(bpy.data.materials):
        es_inmutable = (
            conservar_materiales_compartidos
            and bool(mat.get("_compartido"))
            and mat.animation_data is None
            and (mat.node_tree is None or mat.node_tree.animation_data is None)
        )
        if es_inmutable:
            mat.use_fake_user = True
            mat["_protegido_escena"] = True
        else:
            mat.use_fake_user = False
            bpy.data.materials.remove(mat)

    if hasattr(bpy.data, "orphans_purge"):
        try:
            bpy.data.orphans_purge(do_local_ids=True, do_linked_ids=True, do_recursive=True)
        except TypeError:
            bpy.data.orphans_purge()


# ---------------------------------------------------------------------------
# World Shader con degradados vibrantes (exterior e interior)
# ---------------------------------------------------------------------------

def configurar_cielo_gradiente(paradas_color, z_min=-0.08, z_max=0.52, intensidad=1.15):
    """
    Configura en el World de Blender un degradado vertical vibrante según la
    componente Z del rayo de visión (horizonte -> cénit), eliminando cualquier fondo gris.
    paradas_color: lista de tuplas (posicion_0_a_1, color_hex).
    """
    scene = bpy.context.scene
    if scene.world is None:
        scene.world = bpy.data.worlds.new("MundoEscena")
    world = scene.world
    if world.node_tree is None:
        world.use_nodes = True

    nt = world.node_tree
    nodes = nt.nodes
    links = nt.links
    nodes.clear()

    node_out = nodes.new(type="ShaderNodeOutputWorld")
    node_bg = nodes.new(type="ShaderNodeBackground")
    node_geom = nodes.new(type="ShaderNodeNewGeometry")
    node_sep = nodes.new(type="ShaderNodeSeparateXYZ")
    node_map = nodes.new(type="ShaderNodeMapRange")
    node_ramp = nodes.new(type="ShaderNodeValToRGB")

    node_map.clamp = True
    node_map.inputs["From Min"].default_value = z_min
    node_map.inputs["From Max"].default_value = z_max
    node_map.inputs["To Min"].default_value = 0.0
    node_map.inputs["To Max"].default_value = 1.0

    ramp = node_ramp.color_ramp
    ramp.interpolation = "EASE"

    # Configurar elementos del ColorRamp
    while len(ramp.elements) > 2:
        ramp.elements.remove(ramp.elements[-1])

    for idx, (pos, col_hex) in enumerate(paradas_color):
        if idx < len(ramp.elements):
            elem = ramp.elements[idx]
            elem.position = float(pos)
        else:
            elem = ramp.elements.new(float(pos))
        elem.color = parsear_color(col_hex)

    node_bg.inputs["Strength"].default_value = intensidad

    links.new(node_geom.outputs["Position"], node_sep.inputs["Vector"])
    links.new(node_sep.outputs["Z"], node_map.inputs["Value"])
    links.new(node_map.outputs["Result"], node_ramp.inputs["Fac"])
    links.new(node_ramp.outputs["Color"], node_bg.inputs["Color"])
    links.new(node_bg.outputs["Background"], node_out.inputs["Surface"])


# ---------------------------------------------------------------------------
# Constructores geométricos low-poly para escenarios ricos en detalle
# ---------------------------------------------------------------------------

def crear_bloque(
    nombre,
    dims,
    ubicacion,
    material,
    coleccion,
    bevel=0.02,
    segments=3,
    rotacion=(0.0, 0.0, 0.0),
    suavizar=True,
    sombra=True,
):
    mesh = bpy.data.meshes.new(f"{nombre}_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((*dims, 1.0)), verts=bm.verts)
    if suavizar and bevel > 0:
        for f in bm.faces:
            f.smooth = True
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(nombre, mesh)
    obj.location = ubicacion
    obj.rotation_euler = rotacion
    if not sombra and hasattr(obj, "visible_shadow"):
        obj.visible_shadow = False
    coleccion.objects.link(obj)
    if material:
        obj.data.materials.append(material)

    if bevel > 0:
        es_ci = os.environ.get("GITHUB_ACTIONS") == "true"
        mod = obj.modifiers.new(name="Bevel", type="BEVEL")
        mod.width = bevel
        mod.segments = 1 if es_ci else segments
        if hasattr(mod, "limit_method"):
            mod.limit_method = "ANGLE"
        if hasattr(mod, "clamp_overlap"):
            mod.clamp_overlap = True
        if suavizar and not es_ci:
            wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
            if hasattr(wn, "keep_sharp"):
                wn.keep_sharp = False
    return obj


def crear_cilindro_lowpoly(
    nombre,
    radio_inf,
    radio_sup,
    alto,
    ubicacion,
    material,
    coleccion,
    segmentos=12,
    bevel=0.012,
    rotacion=(0.0, 0.0, 0.0),
):
    mesh = bpy.data.meshes.new(f"{nombre}_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segmentos,
        radius1=radio_inf,
        radius2=radio_sup,
        depth=alto,
    )
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(nombre, mesh)
    obj.location = ubicacion
    obj.rotation_euler = rotacion
    coleccion.objects.link(obj)
    if material:
        obj.data.materials.append(material)

    if bevel > 0:
        es_ci = os.environ.get("GITHUB_ACTIONS") == "true"
        mod = obj.modifiers.new(name="Bevel", type="BEVEL")
        mod.width = bevel
        mod.segments = 1 if es_ci else 2
        if hasattr(mod, "limit_method"):
            mod.limit_method = "ANGLE"
        if hasattr(mod, "clamp_overlap"):
            mod.clamp_overlap = True
        if not es_ci:
            wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
            if hasattr(wn, "keep_sharp"):
                wn.keep_sharp = False
    return obj


def crear_tejado_prisma(nombre, ancho, fondo, alto, ubicacion, material, coleccion):
    """Crea un tejado triangular a dos aguas low-poly con bisel limpio."""
    hx, hy = ancho * 0.5, fondo * 0.5
    verts = [
        (-hx, -hy, 0.0),
        (hx, -hy, 0.0),
        (hx, hy, 0.0),
        (-hx, hy, 0.0),
        (0.0, -hy, alto),
        (0.0, hy, alto),
    ]
    faces = [
        (0, 1, 2, 3),
        (0, 1, 4),
        (2, 3, 5),
        (1, 2, 5, 4),
        (3, 0, 4, 5),
    ]
    mesh = bpy.data.meshes.new(f"{nombre}_Mesh")
    mesh.from_pydata(verts, [], faces)
    for poly in mesh.polygons:
        poly.use_smooth = True
    mesh.update()

    obj = bpy.data.objects.new(nombre, mesh)
    obj.location = ubicacion
    coleccion.objects.link(obj)
    if material:
        obj.data.materials.append(material)

    es_ci = os.environ.get("GITHUB_ACTIONS") == "true"
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = 0.03
    mod.segments = 1 if es_ci else 3
    if hasattr(mod, "limit_method"):
        mod.limit_method = "ANGLE"
    if not es_ci:
        wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
        if hasattr(wn, "keep_sharp"):
            wn.keep_sharp = False
    return obj


def construir_ventana_detallada(
    prefijo,
    x,
    y_frontal,
    z,
    ancho,
    alto,
    mat_marco,
    mat_cristal,
    mat_brillo,
    mat_alfeizar,
    coleccion,
    eje_pared="Y",
):
    """
    Construye una ventana con marco exterior en relieve, travesaños en cruz,
    alféizar inferior, cristal luminoso y franjas diagonales de brillo blanco.
    eje_pared="Y": ventana en pared que mira hacia -Y.
    eje_pared="X": ventana en pared lateral izquierda que mira hacia +X.
    """
    grosor_marco = 0.055
    prof = 0.075

    if eje_pared == "Y":
        # Fondo de cristal
        crear_bloque(
            f"{prefijo}_Cristal",
            dims=(ancho - 0.06, 0.04, alto - 0.06),
            ubicacion=(x, y_frontal - 0.01, z),
            material=mat_cristal,
            coleccion=coleccion,
            bevel=0.006,
        )
        # 4 listones del marco perimetral
        for signo, dz in (("Sup", alto * 0.5), ("Inf", -alto * 0.5)):
            crear_bloque(
                f"{prefijo}_Marco_{signo}",
                dims=(ancho + 0.04, prof, grosor_marco),
                ubicacion=(x, y_frontal - 0.025, z + dz),
                material=mat_marco,
                coleccion=coleccion,
                bevel=0.01,
            )
        for signo, dx in (("Izq", -ancho * 0.5), ("Der", ancho * 0.5)):
            crear_bloque(
                f"{prefijo}_Marco_{signo}",
                dims=(grosor_marco, prof, alto + 0.02),
                ubicacion=(x + dx, y_frontal - 0.025, z),
                material=mat_marco,
                coleccion=coleccion,
                bevel=0.01,
            )
        # Travesaños interiores en cruz
        crear_bloque(
            f"{prefijo}_Cruz_V",
            dims=(0.032, prof * 0.85, alto - 0.04),
            ubicacion=(x, y_frontal - 0.022, z),
            material=mat_marco,
            coleccion=coleccion,
            bevel=0.006,
        )
        crear_bloque(
            f"{prefijo}_Cruz_H",
            dims=(ancho - 0.04, prof * 0.85, 0.032),
            ubicacion=(x, y_frontal - 0.022, z + 0.02),
            material=mat_marco,
            coleccion=coleccion,
            bevel=0.006,
        )
        # Alféizar inferior sobresaliente
        crear_bloque(
            f"{prefijo}_Alfeizar",
            dims=(ancho + 0.14, prof + 0.05, 0.055),
            ubicacion=(x, y_frontal - 0.04, z - alto * 0.5 - 0.035),
            material=mat_alfeizar,
            coleccion=coleccion,
            bevel=0.012,
        )
        # Destellos diagonales de brillo sobre el cristal
        crear_bloque(
            f"{prefijo}_Brillo_1",
            dims=(0.038, 0.015, alto * 0.42),
            ubicacion=(x - ancho * 0.22, y_frontal - 0.034, z + alto * 0.14),
            material=mat_brillo,
            coleccion=coleccion,
            bevel=0.005,
            rotacion=(0.0, math.radians(-28.0), 0.0),
        )
        crear_bloque(
            f"{prefijo}_Brillo_2",
            dims=(0.022, 0.015, alto * 0.26),
            ubicacion=(x - ancho * 0.10, y_frontal - 0.034, z + alto * 0.18),
            material=mat_brillo,
            coleccion=coleccion,
            bevel=0.004,
            rotacion=(0.0, math.radians(-28.0), 0.0),
        )
    else:
        # Ventana en pared lateral que mira hacia +X
        crear_bloque(
            f"{prefijo}_Cristal",
            dims=(0.04, ancho - 0.06, alto - 0.06),
            ubicacion=(x + 0.01, y_frontal, z),
            material=mat_cristal,
            coleccion=coleccion,
            bevel=0.006,
        )
        for signo, dz in (("Sup", alto * 0.5), ("Inf", -alto * 0.5)):
            crear_bloque(
                f"{prefijo}_Marco_{signo}",
                dims=(prof, ancho + 0.04, grosor_marco),
                ubicacion=(x + 0.025, y_frontal, z + dz),
                material=mat_marco,
                coleccion=coleccion,
                bevel=0.01,
            )
        for signo, dy in (("A", -ancho * 0.5), ("B", ancho * 0.5)):
            crear_bloque(
                f"{prefijo}_Marco_{signo}",
                dims=(prof, grosor_marco, alto + 0.02),
                ubicacion=(x + 0.025, y_frontal + dy, z),
                material=mat_marco,
                coleccion=coleccion,
                bevel=0.01,
            )
        crear_bloque(
            f"{prefijo}_Alfeizar",
            dims=(prof + 0.05, ancho + 0.14, 0.055),
            ubicacion=(x + 0.04, y_frontal, z - alto * 0.5 - 0.035),
            material=mat_alfeizar,
            coleccion=coleccion,
            bevel=0.012,
        )


def construir_casa_detallada(
    prefijo,
    x,
    y,
    color_pared,
    color_tejado,
    color_puerta,
    coleccion,
    escala=1.0,
):
    """Casa colorida con zócalo, chimenea, puerta con marco/pomo/escalón/toldo y ventanas brillantes."""
    mat_pared = crear_material_solido(f"mat_pared_{prefijo}", color_pared, roughness=0.72)
    mat_zocalo = crear_material_solido(f"mat_zocalo_{prefijo}", "#CBD5E1", roughness=0.78)
    mat_tejado = crear_material_solido(f"mat_tejado_{prefijo}", color_tejado, roughness=0.48)
    mat_puerta = crear_material_solido(f"mat_puerta_{prefijo}", color_puerta, roughness=0.55)
    mat_marco = crear_material_solido(f"mat_marco_{prefijo}", "#FFFFFF", roughness=0.42)
    mat_pomo = crear_material_solido(
        f"mat_pomo_{prefijo}",
        "#FACC15",
        roughness=0.22,
        metallic=0.8,
    )
    mat_cristal = crear_material_solido(
        f"mat_cristal_{prefijo}",
        "#7DD3FC",
        roughness=0.10,
        emission_hex="#BAE6FD",
        emission_strength=0.35,
    )
    mat_brillo = crear_material_solido(
        f"mat_brillo_vent_{prefijo}",
        "#FFFFFF",
        roughness=0.08,
        emission_hex="#FFFFFF",
        emission_strength=0.75,
    )
    mat_chimenea = crear_material_solido(f"mat_chim_{prefijo}", "#B45309", roughness=0.75)

    ancho = 2.65 * escala
    fondo = 2.30 * escala
    alto = 2.35 * escala
    y_frente = y - fondo * 0.5

    # Cuerpo y zócalo de piedra
    crear_bloque(
        f"{prefijo}_Cuerpo",
        dims=(ancho, fondo, alto),
        ubicacion=(x, y, alto * 0.5),
        material=mat_pared,
        coleccion=coleccion,
        bevel=0.035,
    )
    crear_bloque(
        f"{prefijo}_Zocalo",
        dims=(ancho + 0.06, fondo + 0.06, 0.24 * escala),
        ubicacion=(x, y, 0.12 * escala),
        material=mat_zocalo,
        coleccion=coleccion,
        bevel=0.02,
    )

    # Tejado a dos aguas + chimenea
    crear_tejado_prisma(
        f"{prefijo}_Tejado",
        ancho=ancho + 0.42 * escala,
        fondo=fondo + 0.34 * escala,
        alto=1.22 * escala,
        ubicacion=(x, y, alto),
        material=mat_tejado,
        coleccion=coleccion,
    )
    crear_bloque(
        f"{prefijo}_Chimenea",
        dims=(0.34 * escala, 0.34 * escala, 0.75 * escala),
        ubicacion=(x + ancho * 0.26, y + 0.15 * escala, alto + 0.72 * escala),
        material=mat_chimenea,
        coleccion=coleccion,
        bevel=0.02,
    )
    crear_bloque(
        f"{prefijo}_Chimenea_Remate",
        dims=(0.42 * escala, 0.42 * escala, 0.10 * escala),
        ubicacion=(x + ancho * 0.26, y + 0.15 * escala, alto + 1.12 * escala),
        material=mat_zocalo,
        coleccion=coleccion,
        bevel=0.015,
    )

    # Puerta frontal con marco, paneles, pomo dorado, escalón y tejadillo
    ancho_p, alto_p = 0.58 * escala, 1.22 * escala
    crear_bloque(
        f"{prefijo}_Puerta_Marco",
        dims=(ancho_p + 0.12 * escala, 0.08, alto_p + 0.08 * escala),
        ubicacion=(x, y_frente - 0.02, (alto_p + 0.08 * escala) * 0.5),
        material=mat_marco,
        coleccion=coleccion,
        bevel=0.015,
    )
    crear_bloque(
        f"{prefijo}_Puerta_Hoja",
        dims=(ancho_p, 0.09, alto_p),
        ubicacion=(x, y_frente - 0.035, alto_p * 0.5),
        material=mat_puerta,
        coleccion=coleccion,
        bevel=0.018,
    )
    # Ventanita superior en la puerta
    crear_bloque(
        f"{prefijo}_Puerta_Cristal",
        dims=(ancho_p * 0.52, 0.03, 0.22 * escala),
        ubicacion=(x, y_frente - 0.075, alto_p * 0.74),
        material=mat_cristal,
        coleccion=coleccion,
        bevel=0.008,
    )
    # Pomo dorado
    crear_bloque(
        f"{prefijo}_Puerta_Pomo",
        dims=(0.055, 0.06, 0.055),
        ubicacion=(x + ancho_p * 0.34, y_frente - 0.09, alto_p * 0.48),
        material=mat_pomo,
        coleccion=coleccion,
        bevel=0.018,
    )
    # Escalón de entrada y marquesina
    crear_bloque(
        f"{prefijo}_Escalon",
        dims=(ancho_p + 0.30 * escala, 0.34 * escala, 0.10 * escala),
        ubicacion=(x, y_frente - 0.16 * escala, 0.05 * escala),
        material=mat_zocalo,
        coleccion=coleccion,
        bevel=0.018,
    )
    crear_bloque(
        f"{prefijo}_Marquesina",
        dims=(ancho_p + 0.34 * escala, 0.32 * escala, 0.08 * escala),
        ubicacion=(x, y_frente - 0.14 * escala, alto_p + 0.15 * escala),
        material=mat_tejado,
        coleccion=coleccion,
        bevel=0.018,
        rotacion=(math.radians(10.0), 0.0, 0.0),
    )

    # Dos ventanas frontales detalladas con marco y brillo + ventanuco en hastial
    for idx_v, dx in enumerate((-0.76 * escala, 0.76 * escala)):
        construir_ventana_detallada(
            prefijo=f"{prefijo}_Vent_{idx_v}",
            x=x + dx,
            y_frontal=y_frente,
            z=1.38 * escala,
            ancho=0.54 * escala,
            alto=0.56 * escala,
            mat_marco=mat_marco,
            mat_cristal=mat_cristal,
            mat_brillo=mat_brillo,
            mat_alfeizar=mat_zocalo,
            coleccion=coleccion,
            eje_pared="Y",
        )

    # Ventana superior de buhardilla en el triángulo del tejado
    construir_ventana_detallada(
        prefijo=f"{prefijo}_Vent_Atico",
        x=x,
        y_frontal=y_frente - 0.14 * escala,
        z=alto + 0.44 * escala,
        ancho=0.40 * escala,
        alto=0.38 * escala,
        mat_marco=mat_marco,
        mat_cristal=mat_cristal,
        mat_brillo=mat_brillo,
        mat_alfeizar=mat_zocalo,
        coleccion=coleccion,
        eje_pared="Y",
    )


def construir_arbol_lowpoly(
    prefijo,
    x,
    y,
    coleccion,
    escala=1.0,
    con_frutos=False,
):
    """Árbol low-poly frondoso con tronco biselado y copa multicapa en varios verdes."""
    mat_tronco = crear_material_solido(f"mat_tronco_{prefijo}", "#6D4C3D", roughness=0.78)
    mat_hoja_1 = crear_material_solido(f"mat_hoja1_{prefijo}", "#2ECC71", roughness=0.58)
    mat_hoja_2 = crear_material_solido(f"mat_hoja2_{prefijo}", "#22C55E", roughness=0.55)
    mat_hoja_3 = crear_material_solido(f"mat_hoja3_{prefijo}", "#84CC16", roughness=0.52)

    alto_tronco = 1.25 * escala
    crear_cilindro_lowpoly(
        f"{prefijo}_Tronco",
        radio_inf=0.20 * escala,
        radio_sup=0.14 * escala,
        alto=alto_tronco,
        ubicacion=(x, y, alto_tronco * 0.5),
        material=mat_tronco,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.02,
    )

    capas_hojas = [
        ((1.25 * escala, 1.20 * escala, 0.72 * escala), (0.0, 0.0, 1.38 * escala), mat_hoja_2, 0.16 * escala, 0.15),
        ((1.02 * escala, 1.00 * escala, 0.68 * escala), (0.08 * escala, -0.05 * escala, 1.92 * escala), mat_hoja_1, 0.15 * escala, 0.45),
        ((0.74 * escala, 0.74 * escala, 0.54 * escala), (-0.05 * escala, 0.04 * escala, 2.38 * escala), mat_hoja_3, 0.13 * escala, 0.8),
        ((0.58 * escala, 0.55 * escala, 0.48 * escala), (-0.42 * escala, -0.18 * escala, 1.55 * escala), mat_hoja_1, 0.11 * escala, 0.2),
        ((0.56 * escala, 0.54 * escala, 0.46 * escala), (0.42 * escala, 0.12 * escala, 1.62 * escala), mat_hoja_3, 0.11 * escala, -0.3),
    ]
    for idx_c, (dims, offset, mat_h, bev, rot_z) in enumerate(capas_hojas):
        crear_bloque(
            f"{prefijo}_Copa_{idx_c}",
            dims=dims,
            ubicacion=(x + offset[0], y + offset[1], offset[2]),
            material=mat_h,
            coleccion=coleccion,
            bevel=bev,
            segments=3,
            rotacion=(0.0, 0.0, rot_z),
        )

    if con_frutos:
        mat_fruto = crear_material_solido(f"mat_fruto_{prefijo}", "#FF4D6D", roughness=0.35)
        posiciones_frutos = [
            (-0.38, -0.56, 1.32),
            (0.32, -0.54, 1.48),
            (0.05, -0.48, 1.95),
            (-0.28, -0.40, 1.82),
        ]
        for idx_f, (fx, fy, fz) in enumerate(posiciones_frutos):
            crear_bloque(
                f"{prefijo}_Fruto_{idx_f}",
                dims=(0.11 * escala, 0.11 * escala, 0.11 * escala),
                ubicacion=(x + fx * escala, y + fy * escala, fz * escala),
                material=mat_fruto,
                coleccion=coleccion,
                bevel=0.035 * escala,
                segments=3,
            )


def construir_arbusto(prefijo, x, y, z_base, coleccion, escala=1.0, color_flor="#FFCA3A"):
    """Arbusto redondeado low-poly con pequeñas flores consolidado en una sola malla."""
    from assets.escenarios.constructores import construir_arbusto as _arbusto_mod

    return _arbusto_mod(prefijo, x, y, z_base, coleccion, escala=escala, color_flor=color_flor)


def construir_valla_tramo(prefijo, x_ini, x_fin, y, z_base, coleccion):
    """Construye una valla de madera blanca/crema consolidada en una sola malla."""
    from assets.escenarios.constructores import construir_valla_tramo as _valla_mod

    return _valla_mod(prefijo, x_ini, x_fin, y, coleccion, z_base=z_base)


def construir_farola(prefijo, x, y, z_base, coleccion, orientacion_brazo_y=-1.0):
    """Farola urbana low-poly consolidada."""
    from assets.escenarios.constructores import construir_farola as _farola_mod

    return _farola_mod(prefijo, x, y, z_base, coleccion, dir_brazo=(0.0, orientacion_brazo_y), con_luz=True)


def crear_nube_lowpoly(prefijo, x, y, z, escala, coleccion, frame_fin=72):
    """Crea una nube esponjosa low-poly blanca/luminosa con deriva suave en el cielo."""
    from assets.escenarios.constructores import crear_nube_lowpoly as _nube_mod

    return _nube_mod(prefijo, x, y, z, escala, coleccion, frame_fin=frame_fin)


# ---------------------------------------------------------------------------
# Escenario 1: PUEBLO
# ---------------------------------------------------------------------------

def construir_escenario_pueblo(frame_fin=72):
    """
    Escenario 'pueblo' (calle principal del pueblo muy amplia y larga para planos abiertos 9:16):
    - Cielo en degradado vibrante azul -> celeste cálido y nubes low-poly animadas.
    - Pradera extensa (100x95 m), colinas panorámicas al fondo y calle mucho más larga (64 m)
      y ancha (calzada de 5.0 m + aceras anchas norte y sur).
    - Hilera de 6 casas detalladas de colores + 2 casas de segunda línea al fondo.
    - Relleno urbano completo: farolas, bancos, papeleras, maceteros con flores, señales de calle,
      vallas de jardín, árboles variados, arbustos, buzones, cajas de madera y props reutilizados.
    """
    from assets.escenarios.constructores import (
        _ConstructorMalla,
        construir_arbol_lowpoly as _arbol_mod,
        construir_banco_urbano,
        construir_buzon_calle,
        construir_cajas_madera,
        construir_casa_orientable,
        construir_farola as _farola_mod,
        construir_macetero_urbano,
        construir_papelera_urbana,
        construir_senal_calle,
    )
    from assets.props import crear_prop

    col = bpy.data.collections.new("Escenario_Pueblo")
    bpy.context.scene.collection.children.link(col)

    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#FFF1C1"),  # horizonte cálido dorado-crema
            (0.24, "#99F6FF"),  # celeste luminoso bajo
            (0.58, "#38BDF8"),  # azul cielo vibrante
            (1.00, "#0284C7"),  # azul intenso superior
        ],
        z_min=-0.06,
        z_max=0.48,
        intensidad=1.15,
    )

    # Pradera de césped verde muy amplia para abarcar todo el pueblo en planos generales
    mat_cesped = crear_material_damero(
        "mat_cesped_pueblo",
        color_a="#52C447",
        color_b="#43B339",
        escala_xy=(0.8, 0.8, 0.8),
        roughness=0.82,
    )
    crear_bloque(
        "Terreno_Cesped",
        dims=(104.0, 96.0, 0.14),
        ubicacion=(1.0, 8.0, -0.09),
        material=mat_cesped,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )

    # Colinas suaves low-poly al fondo lejano y al sur para cerrar el horizonte 360°
    mat_colina_1 = crear_material_solido("mat_colina_1", "#4ADE80", roughness=0.85)
    mat_colina_2 = crear_material_solido("mat_colina_2", "#22C55E", roughness=0.85)
    for idx_col, (hx, hy, ancho_h, alto_h, mat_h) in enumerate([
        (-21.0, 26.5, 22.0, 3.8, mat_colina_1),
        (-5.5, 28.5, 24.0, 4.6, mat_colina_2),
        (10.5, 27.8, 24.0, 4.3, mat_colina_1),
        (24.0, 26.0, 20.0, 3.6, mat_colina_2),
        (-14.5, -24.5, 24.0, 3.9, mat_colina_2),
        (4.0, -25.5, 26.0, 4.2, mat_colina_1),
        (21.0, -24.0, 22.0, 3.7, mat_colina_2),
    ]):
        crear_bloque(
            f"Colina_Fondo_{idx_col}",
            dims=(ancho_h, 7.5, alto_h),
            ubicacion=(hx, hy, alto_h * 0.35),
            material=mat_h,
            coleccion=col,
            bevel=0.90,
            segments=2,
            sombra=False,
        )

    # Aceras (superficie superior exactamente en z = 0.0 para que los personajes pisen limpio)
    mat_acera = crear_material_damero(
        "mat_acera_losetas",
        color_a="#F1EFEA",
        color_b="#E2DFD7",
        escala_xy=(1.8, 1.8, 1.8),
        roughness=0.72,
    )
    mat_bordillo = crear_material_solido("mat_bordillo", "#CBD5E1", roughness=0.65)

    largo_calle = 64.0  # x desde -31.0 hasta +33.0
    # Acera Norte principal mucho más ancha (y de -1.85 a +3.55 -> 5.40 m de fondo)
    crear_bloque(
        "Acera_Norte",
        dims=(largo_calle, 5.40, 0.12),
        ubicacion=(1.0, 0.85, -0.06),
        material=mat_acera,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Bordillo_Norte",
        dims=(largo_calle, 0.20, 0.14),
        ubicacion=(1.0, -1.85, -0.05),
        material=mat_bordillo,
        coleccion=col,
        bevel=0.018,
        sombra=False,
    )

    # Acera Sur mucho más ancha al otro lado de la calzada (y de -10.85 a -6.85 -> 4.0 m)
    crear_bloque(
        "Acera_Sur",
        dims=(largo_calle, 4.00, 0.12),
        ubicacion=(1.0, -8.85, -0.06),
        material=mat_acera,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Bordillo_Sur",
        dims=(largo_calle, 0.20, 0.14),
        ubicacion=(1.0, -6.85, -0.05),
        material=mat_bordillo,
        coleccion=col,
        bevel=0.018,
        sombra=False,
    )

    # Calle asfaltada amplia de doble sentido (5.0 m de ancho: y de -6.85 a -1.85) + callejón al fondo
    mat_asfalto = crear_material_solido("mat_asfalto", "#293548", roughness=0.82)
    mat_pintura_vial = crear_material_solido("mat_pintura_vial", "#F8FAFC", roughness=0.45)

    crear_bloque(
        "Calle_Asfalto",
        dims=(largo_calle, 5.00, 0.08),
        ubicacion=(1.0, -4.35, -0.095),
        material=mat_asfalto,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )
    # Paseo peatonal central hacia la plaza trasera del pueblo (entre Casa_Izq y Casa_Der)
    crear_bloque(
        "Paseo_Plaza_Fondo",
        dims=(2.20, 9.50, 0.04),
        ubicacion=(0.85, 8.20, -0.015),
        material=mat_acera,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )

    # Pasos de cebra y líneas discontinuas consolidados en una malla plana sin sombras
    cm_vial = _ConstructorMalla("Pintura_Vial_Pueblo")
    for x_cebra in (0.85, -11.50):
        for y_z in (-6.25, -5.62, -4.99, -4.35, -3.71, -3.08, -2.45):
            cm_vial.bloque((1.75, 0.30, 0.014), (x_cebra, y_z, -0.050), mat_pintura_vial, suavizar=False)
    for x_lin in (-17.5, -14.5, -8.5, -5.8, -3.1, 3.6, 6.4, 9.2, 12.0, 14.8, 17.6):
        cm_vial.bloque((1.35, 0.15, 0.012), (x_lin, -4.35, -0.051), mat_pintura_vial, suavizar=False)
    cm_vial.construir(col, bevel=0.0, suavizar=False, sombra=False)

    # Hilera amplia de casas del pueblo de dos plantas a lo largo de la calle + segunda fila al fondo
    casas_norte = [
        ("Casa_Oeste_2", -14.20, 6.25, "#E0E7FF", "#4F46E5", "#F97316", 1.04),
        ("Casa_Oeste_1", -8.20, 6.10, "#FCE7F3", "#DB2777", "#0284C7", 1.02),
        ("Casa_Izq", -2.55, 6.05, "#FFE8CC", "#EF4444", "#0EA5E9", 1.05),
        ("Casa_Der", 4.25, 6.15, "#DCFCE7", "#F59E0B", "#E11D48", 1.05),
        ("Casa_Este_1", 10.25, 6.05, "#CCFBF1", "#0D9488", "#9333EA", 1.02),
        ("Casa_Este_2", 16.25, 6.25, "#FEF3C7", "#EA580C", "#2563EB", 1.04),
    ]
    for nom_c, cx, cy, c_par, c_tej, c_pue, esc_c in casas_norte:
        construir_casa_orientable(nom_c, cx, cy, c_par, c_tej, c_pue, col,
                                  escala=esc_c, pisos=2)
        crear_bloque(
            f"Camino_{nom_c}",
            dims=(1.05, 1.85, 0.04),
            ubicacion=(cx, 4.35, -0.015),
            material=mat_acera,
            coleccion=col,
            bevel=0.01,
            sombra=False,
        )

    # Casas de segunda línea al fondo para dar profundidad real de pueblo en planos abiertos
    construir_casa_orientable(
        prefijo="Casa_Fondo_Central",
        x=0.85,
        y=14.60,
        color_pared="#FEF08A",
        color_tejado="#6366F1",
        color_puerta="#F97316",
        coleccion=col,
        escala=1.06,
        rotacion_z_deg=0.0,
        pisos=2,
    )
    construir_casa_orientable(
        pisos=2, prefijo="Casa_Fondo_Oeste",
        x=-5.60,
        y=13.80,
        color_pared="#E0F2FE",
        color_tejado="#EF4444",
        color_puerta="#16A34A",
        coleccion=col,
        escala=0.96,
    )
    construir_casa_orientable(
        pisos=2, prefijo="Casa_Fondo_Este",
        x=7.40,
        y=13.90,
        color_pared="#F3E8FF",
        color_tejado="#D97706",
        color_puerta="#2563EB",
        coleccion=col,
        escala=0.96,
    )

    # Vallas blancas de jardín flanqueando toda la avenida del pueblo
    tramos_valla = [
        ("Valla_Oeste_Ext", -18.20, -15.05, 3.68),
        ("Valla_Oeste_Med", -13.35, -9.05, 3.68),
        ("Valla_Oeste_Int", -7.35, -3.40, 3.68),
        ("Valla_Centro_Izq", -1.70, -0.35, 3.68),
        ("Valla_Centro_Der", 2.05, 3.40, 3.68),
        ("Valla_Este_Int", 5.10, 9.40, 3.68),
        ("Valla_Este_Med", 11.10, 15.40, 3.68),
        ("Valla_Este_Ext", 17.10, 20.40, 3.68),
    ]
    for nombre_v, xi, xf, yv in tramos_valla:
        construir_valla_tramo(nombre_v, xi, xf, yv, z_base=-0.02, coleccion=col)

    # Farolas visibles a lo largo de ambas aceras (evitando extremos fuera de plano)
    es_ci_pueblo = os.environ.get("GITHUB_ACTIONS") == "true"
    for idx_fn, xf_n in enumerate((-15.5, -9.2, 11.2, 17.5)):
        _farola_mod(
            f"Farola_Norte_{idx_fn}",
            x=xf_n,
            y=-1.52,
            z_base=0.0,
            coleccion=col,
            dir_brazo=(0.0, -1.0),
            con_luz=(not es_ci_pueblo) and (idx_fn in (1, 2)),
        )
    for idx_fs, xf_s in enumerate((-16.8, 19.2)):
        _farola_mod(
            f"Farola_Sur_{idx_fs}",
            x=xf_s,
            y=-7.18,
            z_base=0.0,
            coleccion=col,
            dir_brazo=(0.0, 1.0),
            con_luz=(not es_ci_pueblo) and (idx_fs == 0),
        )

    # Mobiliario urbano: bancos, papeleras, maceteros, carteles de calle, buzones, cajas y props
    for nom_b, bx, by, rot_b in (
        ("Pueblo_Banco_Norte_Izq", -5.45, 2.95, 0.0),
        ("Pueblo_Banco_Norte_Der", 7.15, 2.95, 0.0),
        ("Pueblo_Banco_Norte_Ext", -11.30, 2.95, 0.0),
        ("Pueblo_Banco_Sur_Izq", -2.20, -9.65, 180.0),
        ("Pueblo_Banco_Sur_Der", 5.40, -9.65, 180.0),
    ):
        construir_banco_urbano(nom_b, x=bx, y=by, coleccion=col, rot_z_deg=rot_b)

    for idx_pap, (px, py, col_p) in enumerate((
        (-4.25, 2.95, "#15803D"),
        (5.95, 2.95, "#15803D"),
        (-2.25, -1.45, "#0369A1"),
        (2.45, -7.25, "#15803D"),
    )):
        construir_papelera_urbana(f"Pueblo_Papelera_{idx_pap}", x=px, y=py, coleccion=col, color_cuerpo=col_p)

    for idx_mac, (mx, my, col_fl) in enumerate((
        (-6.20, -1.42, "#F43F5E"),
        (2.55, -1.42, "#FACC15"),
        (8.60, -1.42, "#EC4899"),
        (-1.45, 3.15, "#38BDF8"),
        (2.75, 3.15, "#F97316"),
        (0.85, -7.25, "#F43F5E"),
    )):
        construir_macetero_urbano(
            f"Pueblo_Macetero_{idx_mac}",
            x=mx,
            y=my,
            coleccion=col,
            rot_z_deg=0.0,
            largo=1.24,
            color_flor=col_fl,
        )

    construir_senal_calle(
        "Pueblo_Senal_Calle_1",
        x=-17.5,
        y=-1.45,
        coleccion=col,
        texto="CALLE DEL PUEBLO",
        rot_z_deg=0.0,
        color_placa="#1D4ED8",
    )
    construir_senal_calle(
        "Pueblo_Senal_Calle_2",
        x=2.35,
        y=3.45,
        coleccion=col,
        texto="PLAZA CENTRAL",
        rot_z_deg=-35.0,
        color_placa="#15803D",
    )

    for idx_bz, (bzx, bzy, col_bz) in enumerate((
        (-3.30, 3.40, "#2563EB"),
        (3.50, 3.40, "#EF4444"),
        (-9.00, 3.40, "#0284C7"),
        (9.45, 3.40, "#2563EB"),
    )):
        construir_buzon_calle(f"Pueblo_Buzon_{idx_bz}", x=bzx, y=bzy, coleccion=col, rot_z_deg=0.0, color_buzon=col_bz)

    construir_cajas_madera("Pueblo_Cajas_Izq", x=-4.45, y=4.65, coleccion=col, rot_z_deg=15.0, cantidad=3)
    construir_cajas_madera("Pueblo_Cajas_Der", x=6.15, y=4.75, coleccion=col, rot_z_deg=-20.0, cantidad=2)
    construir_cajas_madera("Pueblo_Cajas_Oeste", x=-10.35, y=4.55, coleccion=col, rot_z_deg=10.0, cantidad=2)

    # Reutilizar props existentes para dar vida cotidiana a los jardines del pueblo
    crear_prop(
        "pelota",
        coleccion=col,
        ubicacion=(-1.15, 4.75, 0.0),
        escala=1.05,
        prefijo_nombre="Pueblo_Prop_Pelota",
    )
    crear_prop(
        "regalo",
        coleccion=col,
        ubicacion=(5.55, 4.85, 0.0),
        rotacion_z_deg=22.0,
        escala=0.92,
        prefijo_nombre="Pueblo_Prop_Regalo",
    )

    # Árboles low-poly variados (frondosos, cerezos, pinos y otoñales) en todo el pueblo
    arboles_pueblo = [
        ("Arbol_Oeste_Ext", -17.50, 5.40, 1.18, False, "pino_bloque"),
        ("Arbol_Oeste_Med", -11.25, 6.40, 1.12, True, "frondoso"),
        ("Arbol_Izq", -5.45, 6.20, 1.14, True, "frondoso"),
        ("Arbol_Centro_Izq", -0.65, 8.95, 1.16, False, "cerezo"),
        ("Arbol_Centro_Der", 2.40, 9.10, 1.20, False, "frondoso"),
        ("Arbol_Der", 7.25, 6.25, 1.12, True, "frondoso"),
        ("Arbol_Este_Med", 13.25, 6.40, 1.15, False, "otonal"),
        ("Arbol_Este_Ext", 19.40, 5.50, 1.20, False, "pino_bloque"),
        ("Arbol_Fondo_1", -9.20, 14.50, 1.28, False, "frondoso"),
        ("Arbol_Fondo_2", -2.65, 15.20, 1.26, True, "frondoso"),
        ("Arbol_Fondo_3", 4.35, 15.30, 1.25, False, "cerezo"),
        ("Arbol_Fondo_4", 11.10, 14.40, 1.30, False, "pino_bloque"),
    ]
    for nom_ar, ax, ay, esc_ar, fru_ar, var_ar in arboles_pueblo:
        _arbol_mod(nom_ar, x=ax, y=ay, coleccion=col, escala=esc_ar, con_frutos=fru_ar, variante=var_ar)

    # Arbustos coloridos con flores junto a vallas y fachadas
    arbustos_cfg = [
        ("Arbusto_1", -3.95, 3.35, 0.92, "#FF595E"),
        ("Arbusto_2", -1.25, 3.95, 0.88, "#FFCA3A"),
        ("Arbusto_3", 2.95, 3.95, 0.90, "#EC4899"),
        ("Arbusto_4", 5.65, 3.35, 0.94, "#38BDF8"),
        ("Arbusto_5", 0.85, 11.55, 1.05, "#F97316"),
        ("Arbusto_6", -7.85, 3.35, 0.90, "#A855F7"),
        ("Arbusto_7", 9.85, 3.35, 0.92, "#FFCA3A"),
        ("Arbusto_8", -13.85, 3.35, 0.92, "#38BDF8"),
        ("Arbusto_9", 15.85, 3.35, 0.92, "#FF595E"),
    ]
    for nom_a, ax, ay, esc_a, col_fl in arbustos_cfg:
        construir_arbusto(nom_a, ax, ay, z_base=-0.01, coleccion=col, escala=esc_a, color_flor=col_fl)

    # Nubes low-poly animadas en el cielo superior del formato 9:16
    nubes_cfg = [
        ("Nube_1", -7.5, 18.5, 6.6, 1.05),
        ("Nube_2", -1.8, 21.0, 7.6, 1.24),
        ("Nube_3", 4.5, 19.8, 6.8, 1.02),
        ("Nube_4", 10.2, 22.5, 8.2, 1.15),
        ("Nube_5", -3.8, 25.8, 9.2, 1.18),
        ("Nube_6", 3.6, 26.2, 9.5, 1.10),
    ]
    for nom_n, nx, ny, nz, esc_n in nubes_cfg:
        crear_nube_lowpoly(nom_n, nx, ny, nz, escala=esc_n, coleccion=col, frame_fin=frame_fin)


# ---------------------------------------------------------------------------
# Escenario 2: TIENDA
# ---------------------------------------------------------------------------

def construir_planta_maceta(prefijo, x, y, z_base, coleccion, escala=1.0, color_flor="#F43F5E"):
    """Planta decorativa en maceta de terracota con tierra, hojas verdes en abanico y flores."""
    mat_maceta = crear_material_solido(f"mat_maceta_{prefijo}", "#D97742", roughness=0.62)
    mat_tierra = crear_material_solido(f"mat_tierra_{prefijo}", "#4A2E1B", roughness=0.90)
    mat_hoja_a = crear_material_solido(f"mat_pl_hoja1_{prefijo}", "#16A34A", roughness=0.45)
    mat_hoja_b = crear_material_solido(f"mat_pl_hoja2_{prefijo}", "#4ADE80", roughness=0.42)
    mat_flor = crear_material_solido(f"mat_pl_flor_{prefijo}", color_flor, roughness=0.35)

    alto_m = 0.36 * escala
    crear_cilindro_lowpoly(
        f"{prefijo}_Cuerpo",
        radio_inf=0.15 * escala,
        radio_sup=0.21 * escala,
        alto=alto_m,
        ubicacion=(x, y, z_base + alto_m * 0.5),
        material=mat_maceta,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.014 * escala,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Borde",
        radio_inf=0.225 * escala,
        radio_sup=0.23 * escala,
        alto=0.07 * escala,
        ubicacion=(x, y, z_base + alto_m - 0.02 * escala),
        material=mat_maceta,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.012 * escala,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Tierra",
        radio_inf=0.19 * escala,
        radio_sup=0.19 * escala,
        alto=0.04 * escala,
        ubicacion=(x, y, z_base + alto_m + 0.01 * escala),
        material=mat_tierra,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.005 * escala,
    )

    # Hojas frondosas inclinadas radialmente
    num_hojas = 6
    for i in range(num_hojas):
        ang = (i / float(num_hojas)) * (2.0 * math.pi) + 0.3
        dx = math.cos(ang) * 0.11 * escala
        dy = math.sin(ang) * 0.11 * escala
        mat_h = mat_hoja_a if i % 2 == 0 else mat_hoja_b
        crear_bloque(
            f"{prefijo}_Hoja_{i}",
            dims=(0.14 * escala, 0.26 * escala, 0.07 * escala),
            ubicacion=(x + dx, y + dy, z_base + alto_m + 0.17 * escala),
            material=mat_h,
            coleccion=coleccion,
            bevel=0.025 * escala,
            rotacion=(math.radians(32.0), 0.0, ang - math.pi * 0.5),
        )

    # Brote central vertical + flores superiores
    crear_bloque(
        f"{prefijo}_Brote_Centro",
        dims=(0.18 * escala, 0.18 * escala, 0.28 * escala),
        ubicacion=(x, y, z_base + alto_m + 0.24 * escala),
        material=mat_hoja_b,
        coleccion=coleccion,
        bevel=0.05 * escala,
    )
    for idx_f, (fx, fy, fz) in enumerate(((-0.07, -0.07, 0.40), (0.08, -0.05, 0.38), (0.0, 0.06, 0.43))):
        crear_bloque(
            f"{prefijo}_Flor_{idx_f}",
            dims=(0.085 * escala, 0.085 * escala, 0.085 * escala),
            ubicacion=(x + fx * escala, y + fy * escala, z_base + alto_m + fz * escala),
            material=mat_flor,
            coleccion=coleccion,
            bevel=0.028 * escala,
        )


def construir_lampara_colgante(prefijo, x, y, z_techo, z_pantalla, color_pantalla, coleccion):
    """Lámpara colgante de techo con florón, cable, pantalla de color, bombilla emisiva y luz cálida."""
    mat_cable = crear_material_solido(f"mat_cable_{prefijo}", "#1E293B", roughness=0.5)
    mat_pantalla = crear_material_solido(f"mat_pant_{prefijo}", color_pantalla, roughness=0.35, metallic=0.15)
    mat_interior = crear_material_solido(
        f"mat_bombilla_{prefijo}",
        "#FEF9C3",
        roughness=0.10,
        emission_hex="#FDE047",
        emission_strength=4.5,
    )

    crear_cilindro_lowpoly(
        f"{prefijo}_Floron",
        radio_inf=0.10,
        radio_sup=0.08,
        alto=0.06,
        ubicacion=(x, y, z_techo - 0.03),
        material=mat_cable,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.01,
    )
    largo_cable = max(0.2, z_techo - z_pantalla)
    crear_cilindro_lowpoly(
        f"{prefijo}_Cable",
        radio_inf=0.014,
        radio_sup=0.014,
        alto=largo_cable,
        ubicacion=(x, y, z_pantalla + largo_cable * 0.5),
        material=mat_cable,
        coleccion=coleccion,
        segmentos=8,
        bevel=0.0,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Casquillo",
        radio_inf=0.055,
        radio_sup=0.045,
        alto=0.10,
        ubicacion=(x, y, z_pantalla + 0.16),
        material=mat_cable,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.01,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Pantalla",
        radio_inf=0.28,
        radio_sup=0.09,
        alto=0.22,
        ubicacion=(x, y, z_pantalla + 0.03),
        material=mat_pantalla,
        coleccion=coleccion,
        segmentos=14,
        bevel=0.018,
    )
    crear_bloque(
        f"{prefijo}_Bombilla",
        dims=(0.13, 0.13, 0.13),
        ubicacion=(x, y, z_pantalla - 0.05),
        material=mat_interior,
        coleccion=coleccion,
        bevel=0.045,
        segments=3,
    )

    ldata = bpy.data.lights.new(name=f"{prefijo}_Luz", type="POINT")
    ldata.energy = 42.0
    ldata.color = (1.0, 0.90, 0.72)
    ldata.shadow_soft_size = 0.28
    ldata.use_shadow = False
    lobj = bpy.data.objects.new(f"{prefijo}_Luz", ldata)
    lobj.location = (x, y, z_pantalla - 0.18)
    coleccion.objects.link(lobj)


def construir_estanteria_productos(prefijo, x_centro, y_pared, coleccion, semilla_offset=0):
    """
    Construye un mueble estantería de madera con paneles laterales, trasera de color
    y 3 baldas repletas de productos variados (cajas con etiqueta, botellas, botes y latas).
    """
    mat_madera_est = crear_material_solido(f"mat_est_mad_{prefijo}", "#B47B48", roughness=0.58)
    mat_trasera = crear_material_solido(f"mat_est_tras_{prefijo}", "#FEF3C7", roughness=0.72)
    mat_etiqueta = crear_material_solido(f"mat_etiq_{prefijo}", "#FFFFFF", roughness=0.4)
    mat_tapa = crear_material_solido(f"mat_tapa_{prefijo}", "#F8FAFC", roughness=0.3, metallic=0.25)

    ancho_m = 1.32
    alto_m = 2.25
    prof_m = 0.34

    # Trasera y montantes laterales
    crear_bloque(
        f"{prefijo}_Trasera",
        dims=(ancho_m, 0.04, alto_m),
        ubicacion=(x_centro, y_pared - 0.03, alto_m * 0.5 + 0.18),
        material=mat_trasera,
        coleccion=coleccion,
        bevel=0.01,
    )
    for signo, dx in (("Izq", -ancho_m * 0.5), ("Der", ancho_m * 0.5)):
        crear_bloque(
            f"{prefijo}_Lateral_{signo}",
            dims=(0.07, prof_m, alto_m + 0.06),
            ubicacion=(x_centro + dx, y_pared - prof_m * 0.5, alto_m * 0.5 + 0.18),
            material=mat_madera_est,
            coleccion=coleccion,
            bevel=0.014,
        )

    paleta_productos = [
        "#FF595E",
        "#1982C4",
        "#8AC926",
        "#FFCA3A",
        "#9B5DE5",
        "#F15BB5",
        "#00BBF9",
        "#FB8500",
    ]

    niveles_z = (0.78, 1.36, 1.94, 2.42)
    for idx_b, z_b in enumerate(niveles_z):
        crear_bloque(
            f"{prefijo}_Balda_{idx_b}",
            dims=(ancho_m + 0.04, prof_m, 0.06),
            ubicacion=(x_centro, y_pared - prof_m * 0.5, z_b),
            material=mat_madera_est,
            coleccion=coleccion,
            bevel=0.012,
        )
        # La última balda es la cornisa superior del mueble
        if idx_b == len(niveles_z) - 1:
            continue

        posiciones_x = (-0.42, -0.14, 0.14, 0.42)
        for j, dx_p in enumerate(posiciones_x):
            color_p = paleta_productos[(semilla_offset + idx_b * 3 + j) % len(paleta_productos)]
            mat_prod = crear_material_solido(
                f"mat_prod_{prefijo}_{idx_b}_{j}",
                color_p,
                roughness=0.36,
            )
            xp = x_centro + dx_p
            yp = y_pared - prof_m * 0.52
            z_base_prod = z_b + 0.03
            tipo_prod = (idx_b + j + semilla_offset) % 3

            if tipo_prod == 0:
                # Caja de cereales/snacks con franja blanca frontal
                alto_p = 0.31
                crear_bloque(
                    f"{prefijo}_Caja_{idx_b}_{j}",
                    dims=(0.21, 0.16, alto_p),
                    ubicacion=(xp, yp, z_base_prod + alto_p * 0.5),
                    material=mat_prod,
                    coleccion=coleccion,
                    bevel=0.018,
                )
                crear_bloque(
                    f"{prefijo}_CajaEtiq_{idx_b}_{j}",
                    dims=(0.15, 0.02, 0.09),
                    ubicacion=(xp, yp - 0.082, z_base_prod + alto_p * 0.58),
                    material=mat_etiqueta,
                    coleccion=coleccion,
                    bevel=0.004,
                )
            elif tipo_prod == 1:
                # Botella colorida con cuello y tapón
                crear_cilindro_lowpoly(
                    f"{prefijo}_Botella_{idx_b}_{j}",
                    radio_inf=0.078,
                    radio_sup=0.072,
                    alto=0.25,
                    ubicacion=(xp, yp, z_base_prod + 0.125),
                    material=mat_prod,
                    coleccion=coleccion,
                    segmentos=10,
                    bevel=0.014,
                )
                crear_cilindro_lowpoly(
                    f"{prefijo}_BotTapon_{idx_b}_{j}",
                    radio_inf=0.042,
                    radio_sup=0.042,
                    alto=0.08,
                    ubicacion=(xp, yp, z_base_prod + 0.28),
                    material=mat_tapa,
                    coleccion=coleccion,
                    segmentos=10,
                    bevel=0.008,
                )
            else:
                # Bote/tarro rechoncho con tapa metálica y etiqueta
                crear_cilindro_lowpoly(
                    f"{prefijo}_Tarro_{idx_b}_{j}",
                    radio_inf=0.088,
                    radio_sup=0.088,
                    alto=0.21,
                    ubicacion=(xp, yp, z_base_prod + 0.105),
                    material=mat_prod,
                    coleccion=coleccion,
                    segmentos=10,
                    bevel=0.015,
                )
                crear_cilindro_lowpoly(
                    f"{prefijo}_TarroTapa_{idx_b}_{j}",
                    radio_inf=0.092,
                    radio_sup=0.092,
                    alto=0.045,
                    ubicacion=(xp, yp, z_base_prod + 0.225),
                    material=mat_tapa,
                    coleccion=coleccion,
                    segmentos=10,
                    bevel=0.008,
                )

            # Pequeña etiqueta de precio en el canto frontal de la balda
            crear_bloque(
                f"{prefijo}_Precio_{idx_b}_{j}",
                dims=(0.10, 0.015, 0.036),
                ubicacion=(xp, y_pared - prof_m - 0.005, z_b),
                material=mat_etiqueta,
                coleccion=coleccion,
                bevel=0.003,
            )


def construir_cartel_tienda_detallado(x, y_pared, z, coleccion):
    """Cartel 3D multicapa con toldo a rayas, marco con remaches dorados, sombra y emblemas."""
    mat_marco = crear_material_solido("mat_cartel_marco", "#7C2D12", roughness=0.52)
    mat_borde_int = crear_material_solido("mat_cartel_borde_int", "#06B6D4", roughness=0.38)
    mat_fondo = crear_material_solido("mat_cartel_fondo", "#FB8500", roughness=0.40)
    mat_sombra_txt = crear_material_solido("mat_cartel_sombra_txt", "#9A3412", roughness=0.5)
    mat_texto = crear_material_solido(
        "mat_cartel_texto",
        "#FFFFFF",
        roughness=0.22,
        emission_hex="#FFFBEB",
        emission_strength=0.35,
    )
    mat_oro = crear_material_solido(
        "mat_cartel_oro",
        "#FACC15",
        roughness=0.22,
        metallic=0.75,
        emission_hex="#FEF08A",
        emission_strength=0.30,
    )
    mat_toldo_rojo = crear_material_solido("mat_toldo_rojo", "#EF4444", roughness=0.5)
    mat_toldo_crema = crear_material_solido("mat_toldo_crema", "#FFFBEB", roughness=0.5)

    # Marco exterior de madera + marco interior turquesa + placa naranja
    crear_bloque(
        "Cartel_Marco_Ext",
        dims=(2.56, 0.10, 0.78),
        ubicacion=(x, y_pared - 0.05, z),
        material=mat_marco,
        coleccion=coleccion,
        bevel=0.024,
    )
    crear_bloque(
        "Cartel_Marco_Turquesa",
        dims=(2.38, 0.12, 0.62),
        ubicacion=(x, y_pared - 0.065, z),
        material=mat_borde_int,
        coleccion=coleccion,
        bevel=0.018,
    )
    crear_bloque(
        "Cartel_Placa_Fondo",
        dims=(2.24, 0.14, 0.50),
        ubicacion=(x, y_pared - 0.08, z),
        material=mat_fondo,
        coleccion=coleccion,
        bevel=0.015,
    )

    # Remaches dorados en las 4 esquinas y emblemas laterales en rombo
    for idx_r, (rx, rz) in enumerate(((-1.16, 0.29), (1.16, 0.29), (-1.16, -0.29), (1.16, -0.29))):
        crear_bloque(
            f"Cartel_Remache_{idx_r}",
            dims=(0.075, 0.05, 0.075),
            ubicacion=(x + rx, y_pared - 0.10, z + rz),
            material=mat_oro,
            coleccion=coleccion,
            bevel=0.022,
        )

    for idx_e, ex in enumerate((-0.90, 0.90)):
        crear_bloque(
            f"Cartel_Emblema_{idx_e}",
            dims=(0.14, 0.05, 0.14),
            ubicacion=(x + ex, y_pared - 0.155, z),
            material=mat_oro,
            coleccion=coleccion,
            bevel=0.02,
            rotacion=(0.0, math.radians(45.0), 0.0),
        )

    # Texto 3D "TIENDA" con bisel y capa trasera de sombra para máxima legibilidad
    for suf, mat_t, offset_y, offset_z in (
        ("Sombra", mat_sombra_txt, -0.145, -0.022),
        ("Frente", mat_texto, -0.165, 0.0),
    ):
        font_curve = bpy.data.curves.new(name=f"Texto_Cartel_{suf}_Curve", type="FONT")
        font_curve.body = "TIENDA"
        font_curve.size = 0.35
        font_curve.extrude = 0.032
        font_curve.bevel_depth = 0.008
        font_curve.align_x = "CENTER"
        font_curve.align_y = "CENTER"

        obj_txt = bpy.data.objects.new(f"Cartel_Texto_{suf}", font_curve)
        obj_txt.location = (x, y_pared + offset_y, z + offset_z)
        obj_txt.rotation_euler = (math.radians(90.0), 0.0, 0.0)
        obj_txt.data.materials.append(mat_t)
        coleccion.objects.link(obj_txt)

    # Toldo comercial a rayas rojas y crema debajo del cartel (sobre la ventana central)
    num_franjas = 7
    ancho_franja = 0.22
    x_inicio_toldo = x - (num_franjas - 1) * ancho_franja * 0.5
    for i in range(num_franjas):
        mat_f = mat_toldo_rojo if i % 2 == 0 else mat_toldo_crema
        xf = x_inicio_toldo + i * ancho_franja
        crear_bloque(
            f"Toldo_Franja_{i}",
            dims=(ancho_franja + 0.005, 0.36, 0.07),
            ubicacion=(xf, y_pared - 0.19, z - 0.56),
            material=mat_f,
            coleccion=coleccion,
            bevel=0.016,
            rotacion=(math.radians(22.0), 0.0, 0.0),
        )


def construir_escenario_tienda():
    """
    Escenario 'tienda' notablemente más amplio y espacioso para planos generales 9:16:
    - Sala grande (14.4 m de ancho x 19.6 m de largo x 6.2 m de techo) con mucho aire alrededor del mostrador.
    - Cuatro estanterías de productos al fondo + estanterías laterales y expositores de madera.
    - Varias alfombras, cuadros/pósters comerciales en las paredes, lámparas colgantes y lámparas de pie,
      plantas en maceta, mesas auxiliares, perchero de entrada y props reutilizados (cajas misteriosas, regalos, pizza, trofeo).
    """
    from assets.escenarios.constructores import (
        construir_alfombra,
        construir_cajas_madera,
        construir_cuadro_pared,
        construir_estanteria_interior,
        construir_lampara_pie,
        construir_mesa_auxiliar,
        construir_perchero_pie,
        construir_puerta_interior,
        construir_ventana_detallada as _vent_mod,
    )
    from assets.props import crear_prop

    col = bpy.data.collections.new("Escenario_Tienda")
    bpy.context.scene.collection.children.link(col)

    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#FDBA74"),  # rebote cálido ámbar inferior
            (0.45, "#FEF3C7"),  # crema luminoso medio
            (1.00, "#FFFBEB"),  # marfil brillante superior
        ],
        z_min=-0.20,
        z_max=0.55,
        intensidad=1.05,
    )

    # Dimensiones interiores muy amplias: X de -6.60 a +7.60 (14.2m), Y de -14.20 a +5.40 (19.6m), Z techo = 6.20m
    x_izq, x_der = -6.60, 7.60
    y_pared_sur, y_pared_fondo = -14.20, 5.40
    z_techo = 6.20
    x_centro_sala = (x_izq + x_der) * 0.5  # 0.50
    y_centro_sala = (y_pared_sur + y_pared_fondo) * 0.5  # -4.40
    ancho_sala = x_der - x_izq + 0.40
    largo_sala = y_pared_fondo - y_pared_sur + 0.40

    # Suelo de madera cálida (superficie superior en z = 0.0)
    mat_madera = crear_material_damero(
        "mat_suelo_madera",
        color_a="#E6BE8A",
        color_b="#D4A56A",
        escala_xy=(0.65, 4.4, 1.0),
        roughness=0.50,
    )
    crear_bloque(
        "Suelo_Madera",
        dims=(30.0, 30.0, 0.12),
        ubicacion=(x_centro_sala, y_centro_sala, -0.06),
        material=mat_madera,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Alfombras decorativas que visten la amplitud del suelo sin estorbar
    construir_alfombra(
        "Tienda_Alfombra_Mostrador",
        x=1.50,
        y=-1.55,
        ancho=2.95,
        largo=1.65,
        coleccion=col,
        color_borde="#FEF3C7",
        color_centro="#FB7185",
    )
    construir_alfombra(
        "Tienda_Alfombra_Central",
        x=-1.65,
        y=-5.60,
        ancho=3.40,
        largo=4.60,
        coleccion=col,
        color_borde="#FDE68A",
        color_centro="#0EA5E9",
    )
    construir_alfombra(
        "Tienda_Alfombra_Entrada",
        x=0.50,
        y=-12.30,
        ancho=2.80,
        largo=1.70,
        coleccion=col,
        color_borde="#FEF3C7",
        color_centro="#F97316",
    )

    # Paredes cálidas (fondo + laterales + cierre sur) y techo alto con vigas de madera
    mat_pared = crear_material_solido("mat_pared_tienda", "#FFF7E6", roughness=0.76)
    mat_franja_sup = crear_material_solido("mat_franja_tienda", "#BAE6FD", roughness=0.70)
    mat_zocalo = crear_material_solido("mat_zocalo_tienda", "#F4A261", roughness=0.62)
    mat_viga = crear_material_solido("mat_viga_techo", "#9C6644", roughness=0.65)

    crear_bloque(
        "Pared_Fondo",
        dims=(ancho_sala, 0.26, z_techo + 0.4),
        ubicacion=(x_centro_sala, y_pared_fondo, (z_techo + 0.4) * 0.5),
        material=mat_pared,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Franja_Decorativa_Pared",
        dims=(ancho_sala, 0.28, 0.26),
        ubicacion=(x_centro_sala, y_pared_fondo - 0.01, 4.85),
        material=mat_franja_sup,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Zocalo_Fondo",
        dims=(ancho_sala, 0.30, 0.42),
        ubicacion=(x_centro_sala, y_pared_fondo - 0.02, 0.21),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
    )

    for nom_lat, x_lat, sig_int in (("Pared_Izq", x_izq, 1.0), ("Pared_Der", x_der, -1.0)):
        crear_bloque(
            nom_lat,
            dims=(0.26, largo_sala, z_techo + 0.4),
            ubicacion=(x_lat, y_centro_sala, (z_techo + 0.4) * 0.5),
            material=mat_pared,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"Franja_{nom_lat}",
            dims=(0.28, largo_sala, 0.26),
            ubicacion=(x_lat + sig_int * 0.01, y_centro_sala, 4.85),
            material=mat_franja_sup,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"Zocalo_{nom_lat}",
            dims=(0.30, largo_sala, 0.42),
            ubicacion=(x_lat + sig_int * 0.02, y_centro_sala, 0.21),
            material=mat_zocalo,
            coleccion=col,
            bevel=0.012,
        )

    # Cierre sur alejado (sombra=False para no bloquear luz principal y lucir en contraplano)
    crear_bloque(
        "Pared_Sur_Tienda",
        dims=(ancho_sala, 0.26, z_techo + 0.4),
        ubicacion=(x_centro_sala, y_pared_sur, (z_techo + 0.4) * 0.5),
        material=mat_pared,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Zocalo_Sur_Tienda",
        dims=(ancho_sala, 0.30, 0.42),
        ubicacion=(x_centro_sala, y_pared_sur + 0.02, 0.21),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
        sombra=False,
    )
    p_ent = construir_puerta_interior(
        prefijo="Tienda_Puerta_Entrada_Sur",
        x=0.50,
        y=y_pared_sur + 0.16,
        coleccion=col,
        color_hoja="#0284C7",
        color_marco="#FFFFFF",
        eje_pared="Y",
        signo_interior=-1.0,
        con_mirilla_cristal=True,
    )
    for hijo_p in p_ent.children:
        if hasattr(hijo_p, "visible_shadow"):
            hijo_p.visible_shadow = False

    # Techo alto (6.20 m) y vigas de madera a lo largo de toda la tienda
    crear_bloque(
        "Techo_Tienda",
        dims=(ancho_sala + 0.2, largo_sala, 0.20),
        ubicacion=(x_centro_sala, y_centro_sala, z_techo + 0.10),
        material=mat_pared,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )
    for idx_vg, y_vg in enumerate((3.6, 0.2, -3.2, -6.6, -10.0)):
        crear_bloque(
            f"Viga_Techo_{idx_vg}",
            dims=(ancho_sala - 0.3, 0.22, 0.22),
            ubicacion=(x_centro_sala, y_vg, z_techo - 0.09),
            material=mat_viga,
            coleccion=col,
            bevel=0.018,
            sombra=False,
        )

    # Cuatro estanterías grandes repletas de productos en la pared del fondo
    for idx_ep, (x_est, sem_e) in enumerate(((-4.35, 0), (-1.95, 2), (2.95, 4), (5.35, 6))):
        construir_estanteria_productos(
            prefijo=f"Estanteria_Fondo_{idx_ep}",
            x_centro=x_est,
            y_pared=y_pared_fondo - 0.14,
            coleccion=col,
            semilla_offset=sem_e,
        )

    # Estanterías laterales con libros y cajas en ambas paredes para vestir los planos abiertos
    for idx_el, (xel, yel, rot_el, sem_l) in enumerate((
        (x_izq + 0.35, 1.85, -90.0, 1),
        (x_izq + 0.35, -6.85, -90.0, 3),
        (x_der - 0.35, 1.85, 90.0, 5),
        (x_der - 0.35, -6.85, 90.0, 2),
    )):
        construir_estanteria_interior(
            prefijo=f"Tienda_Estanteria_Lat_{idx_el}",
            x=xel,
            y=yel,
            coleccion=col,
            rot_z_deg=rot_el,
            ancho=1.45,
            alto=2.28,
            color_madera="#B47B48",
            semilla=sem_l,
        )

    # Ventanas luminosas con vista exterior soleada (central al fondo + 4 laterales)
    mat_marco_v = crear_material_solido("mat_vent_tienda_marco", "#FFFFFF", roughness=0.40)
    mat_alfeizar_v = crear_material_solido("mat_vent_tienda_alf", "#C08552", roughness=0.55)
    mat_cristal_dia = crear_material_solido(
        "mat_vent_tienda_cristal",
        "#7DD3FC",
        roughness=0.08,
        emission_hex="#BAE6FD",
        emission_strength=0.95,
    )
    mat_brillo_v = crear_material_solido(
        "mat_vent_tienda_brillo",
        "#FFFFFF",
        roughness=0.05,
        emission_hex="#FFFFFF",
        emission_strength=1.25,
    )

    construir_ventana_detallada(
        prefijo="Ventana_Central_Tienda",
        x=0.50,
        y_frontal=y_pared_fondo - 0.13,
        z=1.95,
        ancho=1.55,
        alto=1.35,
        mat_marco=mat_marco_v,
        mat_cristal=mat_cristal_dia,
        mat_brillo=mat_brillo_v,
        mat_alfeizar=mat_alfeizar_v,
        coleccion=col,
        eje_pared="Y",
    )
    for idx_vl, y_vl in enumerate((-2.35, -10.40)):
        _vent_mod(
            prefijo=f"Ventana_Izq_Tienda_{idx_vl}",
            x=x_izq + 0.13,
            y_frontal=y_vl,
            z=2.20,
            ancho=1.55,
            alto=1.45,
            mat_marco=mat_marco_v,
            mat_cristal=mat_cristal_dia,
            mat_brillo=mat_brillo_v,
            mat_alfeizar=mat_alfeizar_v,
            coleccion=col,
            eje_pared="X",
            signo_interior=1.0,
        )
        _vent_mod(
            prefijo=f"Ventana_Der_Tienda_{idx_vl}",
            x=x_der - 0.13,
            y_frontal=y_vl,
            z=2.20,
            ancho=1.55,
            alto=1.45,
            mat_marco=mat_marco_v,
            mat_cristal=mat_cristal_dia,
            mat_brillo=mat_brillo_v,
            mat_alfeizar=mat_alfeizar_v,
            coleccion=col,
            eje_pared="X",
            signo_interior=-1.0,
        )

    # Cartel 3D detallado con toldo comercial en lo alto de la pared del fondo
    construir_cartel_tienda_detallado(
        x=0.50,
        y_pared=y_pared_fondo - 0.11,
        z=3.78,
        coleccion=col,
    )

    # Cuadros / pósters promocionales en las paredes laterales, fondo y sur
    for idx_cu, (cx_p, cy_p, cz_p, eje_p, sig_p, c_fon, c_ace, som_p) in enumerate((
        (-4.35, y_pared_fondo - 0.14, 3.65, "Y", 1.0, "#FB7185", "#FEF08A", True),
        (5.35, y_pared_fondo - 0.14, 3.65, "Y", 1.0, "#38BDF8", "#F97316", True),
        (x_izq + 0.14, -4.60, 2.35, "X", 1.0, "#A855F7", "#FACC15", True),
        (x_der - 0.14, -4.60, 2.35, "X", -1.0, "#10B981", "#FEF08A", True),
        (-2.60, y_pared_sur + 0.14, 2.40, "Y", -1.0, "#F97316", "#FFFFFF", False),
        (3.60, y_pared_sur + 0.14, 2.40, "Y", -1.0, "#06B6D4", "#FEF08A", False),
    )):
        construir_cuadro_pared(
            f"Tienda_Poster_{idx_cu}",
            x=cx_p,
            y=cy_p,
            z=cz_p,
            ancho=1.30,
            alto=0.92,
            coleccion=col,
            eje_pared=eje_p,
            signo_interior=sig_p,
            color_marco="#7C2D12",
            color_fondo=c_fon,
            color_acento=c_ace,
            sombra=som_p,
        )

    # Lámparas colgantes desde el techo alto + lámparas de pie en rincones
    construir_lampara_colgante(
        prefijo="Lampara_Izq",
        x=-2.25,
        y=0.20,
        z_techo=z_techo - 0.18,
        z_pantalla=4.15,
        color_pantalla="#F97316",
        coleccion=col,
    )
    construir_lampara_colgante(
        prefijo="Lampara_Der",
        x=3.25,
        y=0.20,
        z_techo=z_techo - 0.18,
        z_pantalla=4.15,
        color_pantalla="#06B6D4",
        coleccion=col,
    )
    from assets.escenarios.constructores import construir_lampara_colgante as _lamp_ligera
    _lamp_ligera("Lampara_Sur_Izq", -2.25, -6.60, z_techo - 0.18, 4.15, "#FACC15", col, con_luz=False)
    _lamp_ligera("Lampara_Sur_Der", 3.25, -6.60, z_techo - 0.18, 4.15, "#FB7185", col, con_luz=False)

    construir_lampara_pie("Tienda_Lampara_Pie_Izq", x=-5.85, y=4.35, coleccion=col, color_pantalla="#FDE68A")
    construir_lampara_pie("Tienda_Lampara_Pie_Der", x=6.85, y=-12.60, coleccion=col, color_pantalla="#BAE6FD")

    # Mostrador colorido detallado delante del tendero (mantenido en [1.50, -0.32] pero con enorme espacio alrededor)
    mat_mostrador_base = crear_material_solido("mat_mostrador_base", "#06B6D4", roughness=0.42)
    mat_mostrador_franja = crear_material_solido("mat_mostrador_franja", "#F97316", roughness=0.42)
    mat_encimera = crear_material_solido("mat_encimera", "#FFFBEB", roughness=0.32)
    mat_caja = crear_material_solido("mat_caja_reg", "#334155", roughness=0.38)
    mat_pantalla_caja = crear_material_solido(
        "mat_pantalla_caja",
        "#4ADE80",
        roughness=0.2,
        emission_hex="#4ADE80",
        emission_strength=0.9,
    )

    crear_bloque(
        "Mostrador_Cuerpo",
        dims=(2.25, 0.58, 0.90),
        ubicacion=(1.50, -0.32, 0.45),
        material=mat_mostrador_base,
        coleccion=col,
        bevel=0.03,
    )
    crear_bloque(
        "Mostrador_Franja",
        dims=(2.28, 0.04, 0.24),
        ubicacion=(1.50, -0.60, 0.50),
        material=mat_mostrador_franja,
        coleccion=col,
        bevel=0.012,
    )
    crear_bloque(
        "Mostrador_Encimera",
        dims=(2.38, 0.68, 0.08),
        ubicacion=(1.50, -0.32, 0.94),
        material=mat_encimera,
        coleccion=col,
        bevel=0.022,
    )
    crear_bloque(
        "Caja_Registradora",
        dims=(0.34, 0.30, 0.24),
        ubicacion=(2.18, -0.30, 1.10),
        material=mat_caja,
        coleccion=col,
        bevel=0.022,
    )
    crear_bloque(
        "Caja_Visor",
        dims=(0.20, 0.06, 0.11),
        ubicacion=(2.18, -0.38, 1.26),
        material=mat_pantalla_caja,
        coleccion=col,
        bevel=0.01,
    )

    # Mesas auxiliares / expositores laterales con props existentes reutilizados + perchero y cajas de almacén
    construir_mesa_auxiliar("Tienda_Mesa_Aux_Izq", x=-5.65, y=-0.45, coleccion=col, rot_z_deg=90.0, color_madera="#B47B48")
    construir_mesa_auxiliar("Tienda_Mesa_Aux_Der", x=6.65, y=-3.25, coleccion=col, rot_z_deg=-90.0, color_madera="#B47B48")
    construir_perchero_pie("Tienda_Perchero_Entrada", x=-5.75, y=-12.80, coleccion=col, color_prenda="#0EA5E9")
    construir_cajas_madera("Tienda_Cajas_Rincon", x=6.35, y=4.15, coleccion=col, rot_z_deg=-18.0, cantidad=3)

    # Props existentes reutilizados sobre expositores y mostrador
    crear_prop("caja_misteriosa", coleccion=col, ubicacion=(-5.65, -0.45, 0.75), rotacion_z_deg=90.0, escala=0.88, prefijo_nombre="Tienda_Prop_Misterio")
    crear_prop("regalo", coleccion=col, ubicacion=(6.65, -3.50, 0.75), rotacion_z_deg=-70.0, escala=0.85, prefijo_nombre="Tienda_Prop_Regalo")
    crear_prop("trofeo", coleccion=col, ubicacion=(6.65, -2.98, 0.75), rotacion_z_deg=-90.0, escala=0.90, prefijo_nombre="Tienda_Prop_Trofeo")
    crear_prop("pizza", coleccion=col, ubicacion=(1.35, -0.32, 0.98), escala=0.88, prefijo_nombre="Tienda_Prop_Pizza")
    crear_prop("silla", coleccion=col, ubicacion=(1.50, 0.85, 0.0), rotacion_z_deg=180.0, escala=1.0, prefijo_nombre="Tienda_Prop_Silla")

    # Plantas en maceta repartidas por las esquinas amplias y el mostrador
    construir_planta_maceta("Planta_Suelo_Izq", x=-5.75, y=3.65, z_base=0.0, coleccion=col, escala=1.18, color_flor="#F43F5E")
    construir_planta_maceta("Planta_Suelo_Der", x=6.75, y=-0.45, z_base=0.0, coleccion=col, escala=1.12, color_flor="#FACC15")
    construir_planta_maceta("Planta_Entrada_Izq", x=-1.45, y=-13.35, z_base=0.0, coleccion=col, escala=1.10, color_flor="#EC4899")
    construir_planta_maceta("Planta_Entrada_Der", x=2.45, y=-13.35, z_base=0.0, coleccion=col, escala=1.10, color_flor="#38BDF8")
    construir_planta_maceta("Planta_Mostrador", x=0.62, y=-0.32, z_base=0.98, coleccion=col, escala=0.46, color_flor="#EC4899")


CAMARAS_PUEBLO = {
    "plano_general": {
        "posicion": (0.45, -8.40, 1.68),
        "objetivo": (0.45, 1.40, 1.48),
        "lens": 25.0,
        "peso_enfoque": 0.42,
    },
    "entrada": {
        "posicion": (-2.45, -6.50, 1.72),
        "objetivo": (0.55, 1.45, 1.48),
        "lens": 28.0,
        "peso_enfoque": 0.45,
    },
    "paso_cebra": {
        "posicion": (2.95, -4.90, 1.48),
        "objetivo": (0.40, -0.45, 1.42),
        "lens": 30.0,
        "peso_enfoque": 0.48,
    },
    "contraplano": {
        "posicion": (0.65, 3.65, 1.88),
        "objetivo": (0.35, -2.10, 1.38),
        "lens": 27.0,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (5.20, -8.40, 4.95),
        "objetivo": (0.25, 1.70, 1.40),
        "lens": 23.5,
        "peso_enfoque": 0.30,
    },
    "lateral_bajo": {
        "posicion": (-2.75, -3.55, 0.86),
        "objetivo": (0.55, 1.35, 1.50),
        "lens": 28.5,
        "peso_enfoque": 0.52,
    },
}

LIMITES_CAMARA_TIENDA = {
    "x": (-2.68, 3.68),
    "y_min": -7.50,
    "y_max": 1.55,
    "z_max": 3.90,
}

CAMARAS_TIENDA = {
    "plano_general": {
        "posicion": (0.45, -6.65, 1.64),
        "objetivo": (0.50, 0.55, 1.46),
        "lens": 25.5,
        "peso_enfoque": 0.44,
    },
    "entrada": {
        "posicion": (-0.65, -7.15, 1.68),
        "objetivo": (0.55, 0.45, 1.48),
        "lens": 28.5,
        "peso_enfoque": 0.45,
    },
    "frontal_mostrador": {
        "posicion": (1.45, -4.15, 1.55),
        "objetivo": (1.48, -0.15, 1.38),
        "lens": 33.0,
        "peso_enfoque": 0.40,
    },
    "contraplano": {
        "posicion": (-0.45, 1.35, 1.76),
        "objetivo": (0.45, -2.50, 1.38),
        "lens": 27.5,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (3.50, -5.65, 3.68),
        "objetivo": (0.35, 0.25, 1.38),
        "lens": 25.5,
        "peso_enfoque": 0.35,
    },
    "lateral_bajo": {
        "posicion": (-2.35, -2.85, 0.86),
        "objetivo": (0.85, 0.20, 1.46),
        "lens": 30.0,
        "peso_enfoque": 0.50,
    },
}


def completar_barrio(calle):
    """Amplía también las casas modulares de gran_calle sin cambiar su constructor."""
    from assets.escenarios.constructores import _ConstructorMalla
    from assets.escenarios.modular import detallar_casa

    bpy.context.view_layer.update()
    for raiz in list(bpy.context.scene.objects):
        if not (raiz.name.startswith("Casa_") and raiz.name.endswith("_Root")):
            continue
        prefijo = raiz.name[:-5]
        cuerpo = bpy.data.objects.get(prefijo + "_Cuerpo")
        if cuerpo is None:
            continue
        escala = cuerpo.dimensions.x / 2.65
        if cuerpo.dimensions.z < 3 * escala:
            # Subir cubierta y chimenea, conservar la puerta y repetir las ventanas.
            extra = 1.10 * escala
            cuerpo.scale.z *= 3.45 / 2.35
            cuerpo.location.z += extra / 2
            for pieza in list(raiz.children):
                if pieza.name.endswith(("_Tejado", "_Chimenea")):
                    pieza.location.z += extra
                elif "_Vent_PB_" in pieza.name:
                    copia = pieza.copy()
                    copia.name = pieza.name.replace("_PB_", "_P1_")
                    copia.location.z += 1.26 * escala
                    raiz.users_collection[0].objects.link(copia)
        # Puertas de ~2.4 y fachadas de ~6.7 más la cubierta.
        detallar_casa(raiz, escala)
        raiz.scale = (1.55, 1.56, 1.94)

    col = bpy.data.collections.new("Barrio_Fondo")
    bpy.context.scene.collection.children.link(col)
    paredes = [crear_material_solido(f"Fachada_{i}", color) for i, color in
               enumerate(("#FFD6AC", "#BBDFD9", "#C3CCED", "#F8C7BD"))]
    borde = crear_material_solido("Cornisa_Barrio", "#58647F")
    vidrio = crear_material_solido("Vidrio_Barrio", "#598DAC")
    suelo = crear_material_solido("Suelo_Barrio", "#8EB879")
    crear_bloque("Terreno_Extendido", (220, 220, .2), (0, 0, -.38), suelo, col, bevel=0, suavizar=False, sombra=False)

    def fila(etiqueta, x, y, cantidad, giro):
        largo = Vector((math.cos(giro), math.sin(giro), 0))
        for i in range(cantidad):
            centro = Vector((x, y, 0)) + largo * (6 * (i - (cantidad-1)/2))
            alto = 7.3 + .7 * (i % 3)
            cm = _ConstructorMalla(
                f"Barrio_{etiqueta}_{i}",
                ubicacion=(centro.x, centro.y, 0.0),
                rotacion=(0.0, 0.0, giro),
            )
            cm.bloque((5.85, 5.0, alto), (0.0, 0.0, alto / 2), paredes[i % 4], suavizar=False)
            cm.bloque((6.0, 5.25, 0.3), (0.0, 0.0, alto), borde, suavizar=False)
            cm.bloque((1.5, 0.12, 2.5), (0.0, -2.5, 1.25), borde, suavizar=False)
            for dx in (-1.75, 1.75):
                for z in (1.7, alto * 0.81):
                    cm.bloque((1.2, 0.12, 1.45), (dx, -2.5, z), vidrio, suavizar=False)
            cm.construir(col, bevel=0.0, suavizar=False, sombra=False)

    ancho, fondo, sur = (18, 50, -36) if calle else (33, 23, -42)
    fila("Norte", 0, fondo, ancho // 3, 0)
    fila("Sur", 0, sur, ancho // 3, math.pi)
    for idx_l, lado in enumerate((-1, 1)):
        fila(f"Lat_{idx_l}", lado*ancho, (fondo+sur)/2, (fondo-sur)//6, -lado*math.pi/2)


def _construir_receta_escenario(receta):
    """Un intento incluye geometría, fondo y luces. Retirar solo lo creado si falla."""
    from assets.escenarios.modular import construir_modular

    bloques = (bpy.data.objects, bpy.data.collections, bpy.data.meshes, bpy.data.curves,
               bpy.data.lights, bpy.data.materials)
    previos = {dato for grupo in bloques for dato in grupo}
    try:
        construir_modular(receta)
        p = receta["paleta"]
        brillo = {"dia": .92, "atardecer": .9, "noche": .72}[receta["momento_dia"]]
        configurar_cielo_gradiente([(0, p["horizonte"]), (1, p["cielo"])], z_max=.63, intensidad=brillo)
        configurar_iluminacion(receta["tipo"], receta)
        bpy.context.view_layer.update()
    except Exception:
        bpy.data.batch_remove(ids=[dato for grupo in bloques for dato in grupo if dato not in previos])
        raise


def construir_escenario(nombre_escenario, frame_fin=72, lugares=None):
    """
    Prioriza escenarios del catálogo y sus alias. Una receta fallida conserva
    el tipo de la ficha al elegir el escenario de respaldo.
    Devuelve (modo_luz, nombre_canonico, info_escenario).
    """
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    if dir_proyecto not in sys.path:
        sys.path.insert(0, dir_proyecto)
    from assets.escenarios import (
        ALIAS_ESCENARIOS,
        CONSTRUCTORES_ESCENARIOS_NUEVOS,
        OBSTACULOS_2D_POR_ESCENARIO,
        WAYPOINTS_POR_ESCENARIO,
    )

    raw = slug_valido(nombre_escenario) or "pueblo"
    nombre_pedido = ALIAS_ESCENARIOS.get(raw, raw)
    respaldo_modular = False

    def _enriquecer_info(canon, dic_base):
        if canon in ("pueblo", "gran_calle"):
            completar_barrio(canon == "gran_calle")
        salida = dict(dic_base or {})
        if respaldo_modular:
            salida["respaldo_modular"] = True
        salida.setdefault("objetos", {})
        salida["waypoints"] = WAYPOINTS_POR_ESCENARIO.get(canon, {})
        obstaculos = list(OBSTACULOS_2D_POR_ESCENARIO.get(canon, []))
        if canon in ("pueblo", "gran_calle", "parque", "playa", "campo_futbol"):
            bpy.context.view_layer.update()
            # Proyectar el mobiliario hasta la altura de la cabeza, excluyendo el suelo.
            for obj in bpy.context.scene.objects:
                if obj.type != "MESH" or obj.hide_render:
                    continue
                xs, ys, zs = zip(*(obj.matrix_world @ Vector(v) for v in obj.bound_box))
                if min(zs) < 2.5 and max(zs) > .25:
                    obstaculos.append((min(xs), max(xs), min(ys), max(ys)))
        salida["obstaculos_2d"] = obstaculos
        return salida

    if nombre_pedido not in ("pueblo", "tienda") and nombre_pedido not in CONSTRUCTORES_ESCENARIOS_NUEVOS:
        lugares = lugares or catalogo_escenarios()
        datos = lugares.datos(nombre_pedido)
        if datos:
            tipo = datos["tipo"]
            tema = None

            def montar(receta):
                nonlocal tema
                tema = ambiente_escenario(receta, nombre_pedido, datos.get("descripcion", ""))
                if "descripcion" in datos and tema != ambiente_escenario(receta, nombre_pedido):
                    # Conservar en la caché un tema deducido únicamente de la descripción.
                    receta["ambiente"] = tema
                _construir_receta_escenario(dict(receta, ambiente=tema))

            construido = lugares.aplicar(nombre_pedido, montar)
            if not construido and "descripcion" in datos:
                local = receta_local(datos)
                if local:
                    try:
                        montar(local)
                        construido = True
                        print(f"[escenarios] Receta local de {tema} para {nombre_pedido}")
                    except (ValueError, RuntimeError) as exc:
                        print(f"[escenarios] Fallo de la receta local: {exc}")
            if construido:
                return tipo, nombre_pedido, _enriquecer_info(PLANTA_MODULAR, {
                    "planta": PLANTA_MODULAR,
                    "ambiente": tema,
                    "modo_luz": tipo,
                    "camaras": {k: v for k, v in CAMARAS_PUEBLO.items() if k != "paso_cebra"},
                    "limites_camara": {"x": (-6, 6), "y_min": -13, "y_max": 5, "z_max": 6},
                })
            nombre_pedido = RESPALDOS[tipo]
        elif raw in lugares.respaldos:
            nombre_pedido = lugares.respaldos[raw]
        if nombre_pedido in ("pueblo", "tienda"):
            print(f"[escenarios] Respaldo de {raw}: {nombre_pedido}")
            respaldo_modular = True

    if nombre_pedido == "pueblo":
        construir_escenario_pueblo(frame_fin=frame_fin)
        return "exterior", "pueblo", _enriquecer_info("pueblo", {
            "objetos": {},
            "camaras": CAMARAS_PUEBLO,
            "limites_camara": None,
        })

    if nombre_pedido == "tienda":
        construir_escenario_tienda()
        return "interior", "tienda", _enriquecer_info("tienda", {
            "objetos": {},
            "camaras": CAMARAS_TIENDA,
            "limites_camara": LIMITES_CAMARA_TIENDA,
        })

    if nombre_pedido in CONSTRUCTORES_ESCENARIOS_NUEVOS:
        info = CONSTRUCTORES_ESCENARIOS_NUEVOS[nombre_pedido](frame_fin=frame_fin) or {}
        modo = info.get("modo_luz", "exterior")
        return modo, nombre_pedido, _enriquecer_info(nombre_pedido, info)

    print(
        f"[WARN] El escenario '{nombre_escenario}' no existe; "
        "usando 'pueblo' automáticamente como respaldo."
    )
    construir_escenario_pueblo(frame_fin=frame_fin)
    return "exterior", "pueblo", _enriquecer_info("pueblo", {
        "objetos": {},
        "camaras": CAMARAS_PUEBLO,
        "limites_camara": None,
    })


# ---------------------------------------------------------------------------
# Carga, personalización y animación corporal + facial de personajes
# ---------------------------------------------------------------------------

def asegurar_modelo_base(ruta_blend):
    """
    Si assets/personaje_base.blend no existe o pertenece a una versión anterior
    sin cejas/pupilas expresivas, lo regenera automáticamente con crear_modelo_base.py.
    """
    necesita_generar = not os.path.exists(ruta_blend)
    if not necesita_generar:
        try:
            with bpy.data.libraries.load(ruta_blend, link=False) as (data_from, _):
                objetos_en_blend = set(data_from.objects)
            if not {"Ceja_Izq", "Ceja_Der", "Pupila_Izq", "Comisura_Izq"}.issubset(objetos_en_blend):
                print("[INFO] personaje_base.blend desactualizado; regenerando versión expresiva...")
                necesita_generar = True
        except Exception:
            necesita_generar = True

    if not necesita_generar:
        return

    print(f"[INFO] Generando modelo base expresivo en {ruta_blend}...")
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    if dir_proyecto not in sys.path:
        sys.path.insert(0, dir_proyecto)
    import crear_modelo_base
    crear_modelo_base.construir_personaje_base()
    limpiar_escena()


def nombre_material_base(nombre_mat):
    """Elimina sufijos .001, .002 añadidos por Blender al importar."""
    return re.sub(r"\.\d+$", "", nombre_mat)


def _material_compartido_desde_base(mat_orig, rgba_override=None):
    """Obtiene o crea un shader compartido conservando los parámetros del material base."""
    rgba = tuple(mat_orig.diffuse_color[:4])
    roughness = 0.50
    metallic = 0.0
    em_rgba = rgba
    em_str = 0.0
    if mat_orig.node_tree is not None:
        bsdf = next((n for n in mat_orig.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if bsdf is not None:
            rgba = tuple(bsdf.inputs["Base Color"].default_value[:4])
            if "Roughness" in bsdf.inputs:
                roughness = float(bsdf.inputs["Roughness"].default_value)
            if "Metallic" in bsdf.inputs:
                metallic = float(bsdf.inputs["Metallic"].default_value)
            if "Emission Strength" in bsdf.inputs:
                em_str = float(bsdf.inputs["Emission Strength"].default_value)
            if "Emission Color" in bsdf.inputs:
                em_rgba = tuple(bsdf.inputs["Emission Color"].default_value[:4])
            elif "Emission" in bsdf.inputs:
                em_rgba = tuple(bsdf.inputs["Emission"].default_value[:4])
    if rgba_override is not None:
        rgba = rgba_override
        if em_str <= 0.0:
            em_rgba = rgba
    return crear_material_solido(
        nombre_material_base(mat_orig.name),
        rgba,
        roughness=roughness,
        metallic=metallic,
        emission_hex=em_rgba if em_str > 0.0 else None,
        emission_strength=em_str,
        reutilizar=True,
    )


def cargar_personaje(ruta_blend, cfg, indice, esc_canonico="pueblo", modelos=None, *, ropa=None, vestibles=None):
    """
    Importa una instancia independiente de PersonajeBase, clona sus materiales
    para no interferir con otros personajes y aplica colores, accesorios
    ('gorra', 'gafas', 'corona', 'auriculares'), props de mano/mochila y waypoint inicial.
    """
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    if dir_proyecto not in sys.path:
        sys.path.insert(0, dir_proyecto)
    from assets.escenarios.metadatos import resolver_waypoint_escenario
    from assets.props import (
        adjuntar_accesorio_extra,
        adjuntar_prop_a_personaje,
        normalizar_nombre_accesorio,
    )

    nombre_rol = cfg.get("nombre") or cfg.get("rol") or f"personaje_{indice}"

    es_nino = cfg.get("tipo") == "nino"
    if es_nino:
        raiz = crear_nino(nombre=f"{nombre_rol}_{indice}")
        col_instancia = raiz.users_collection[0]
        objetos_importados = list(col_instancia.objects)
    else:
        with bpy.data.libraries.load(ruta_blend, link=False) as (data_from, data_to):
            if "PersonajeBase" in data_from.collections:
                data_to.collections = ["PersonajeBase"]
            else:
                data_to.objects = list(data_from.objects)

        col_instancia = bpy.data.collections.new(f"Instancia_{indice}_{nombre_rol}")
        bpy.context.scene.collection.children.link(col_instancia)

        objetos_importados = []
        if hasattr(data_to, "collections") and data_to.collections:
            col_cargada = data_to.collections[0]
            objetos_importados = list(col_cargada.objects)
            for obj in objetos_importados:
                col_instancia.objects.link(obj)
                col_cargada.objects.unlink(obj)
            bpy.data.collections.remove(col_cargada)
        else:
            objetos_importados = [o for o in data_to.objects if o is not None]
            for obj in objetos_importados:
                col_instancia.objects.link(obj)

    # Reutilizar shaders compartidos por color/acabado y purgar duplicados importados del .blend
    colores_cfg = cfg.get("materiales") or cfg.get("colores") or {}
    colores_norm = {
        (k if k.startswith("mat_") else f"mat_{k}"): parsear_color(v)
        for k, v in colores_cfg.items()
    }
    es_ci_char = os.environ.get("GITHUB_ACTIONS") == "true"
    mapa_materiales = {}
    mallas_importadas = set()
    mats_importados = set()
    for obj in objetos_importados:
        if obj.type == "MESH" and obj.data:
            malla_orig = obj.data
            mallas_importadas.add(malla_orig)
            obj.data = malla_orig.copy()
            for slot in obj.material_slots:
                if slot.material is None:
                    continue
                mat_imp = slot.material
                mats_importados.add(mat_imp)
                base = nombre_material_base(mat_imp.name)
                if base not in mapa_materiales:
                    mapa_materiales[base] = _material_compartido_desde_base(
                        mat_imp, rgba_override=colores_norm.get(base)
                    )
                slot.material = mapa_materiales[base]
            if es_ci_char:
                for mod in list(obj.modifiers):
                    if mod.type == "BEVEL":
                        mod.segments = 1 if indice > 1 else min(mod.segments, 2)
                    elif mod.type == "WEIGHTED_NORMAL" and indice > 1:
                        obj.modifiers.remove(mod)

    for m_old in mallas_importadas:
        if not m_old.users:
            bpy.data.meshes.remove(m_old)
    for mat_old in mats_importados:
        if not mat_old.users and not mat_old.get("_protegido_escena"):
            bpy.data.materials.remove(mat_old)

    # Mapear partes articuladas mediante la propiedad personalizada "parte"
    partes = {"coleccion": col_instancia}
    for obj in objetos_importados:
        etiqueta = obj.get("parte")
        if etiqueta:
            partes[etiqueta] = obj

    peinado = cfg.get("pelo")
    if isinstance(peinado, str):
        if es_nino and peinado in PEINADOS_SOLO_ADULTOS:
            peinado = "flequillo"
        color = cfg.get("color_pelo")
        aplicar_pelo(partes, peinado, color if color in COLORES_PELO else None, es_nino=es_nino)

    # Normalizar accesorios ('gorra', 'gafas', 'corona', 'auriculares' o lista de ellos)
    accesorios_pedidos = []
    acc_raw = None if "accesorios" in cfg else cfg.get("accesorio")
    if isinstance(acc_raw, (list, tuple)):
        for item_a in acc_raw:
            norm_a = normalizar_nombre_accesorio(str(item_a))
            if norm_a and norm_a not in accesorios_pedidos:
                accesorios_pedidos.append(norm_a)
    elif isinstance(acc_raw, str):
        norm_a = normalizar_nombre_accesorio(acc_raw)
        if norm_a:
            accesorios_pedidos.append(norm_a)
    elif acc_raw is True:
        accesorios_pedidos.append("gorra")

    if (cfg.get("usar_gorra") or cfg.get("usar_accesorio") or cfg.get("gorra")) and "gorra" not in accesorios_pedidos:
        if not accesorios_pedidos:
            accesorios_pedidos.append("gorra")

    lleva_gorra = "gorra" in accesorios_pedidos
    if "pelo" in cfg:
        mostrar_pelo = bool(cfg["pelo"])
    elif "usar_pelo" in cfg:
        mostrar_pelo = bool(cfg["usar_pelo"])
    else:
        mostrar_pelo = True

    if "pelo" in partes:
        partes["pelo"].hide_render = not mostrar_pelo
        partes["pelo"].hide_viewport = not mostrar_pelo
    if "accesorio" in partes:
        if lleva_gorra:
            from assets.accesorios import ajustar_gorra_base
            ajustar_gorra_base(partes["accesorio"], partes.get("pelo"))
        partes["accesorio"].hide_render = not lleva_gorra
        partes["accesorio"].hide_viewport = not lleva_gorra

    color_acc_hex = colores_cfg.get("mat_accesorio") or colores_cfg.get("accesorio")
    for acc_extra in accesorios_pedidos:
        if acc_extra != "gorra":
            adjuntar_accesorio_extra(
                partes=partes,
                tipo_accesorio=acc_extra,
                coleccion=col_instancia,
                color_hex=color_acc_hex,
                mostrar_pelo=mostrar_pelo,
                prefijo=f"Acc_{nombre_rol}_{indice}",
            )

    atuendo = slug_valido(cfg.get("atuendo") or cfg.get("ropa"))
    if atuendo and atuendo not in ATUENDOS:
        aplicar_ropa(partes, atuendo, ropa or catalogo_ropa())

    if "accesorios" in cfg or atuendo in ATUENDOS:
        quitar_accesorios(partes)
        vestibles = vestibles or catalogo_accesorios()
        prendas = seleccionar_accesorios(cfg.get("accesorios"), vestibles)
        if atuendo in ATUENDOS:
            prendas.setdefault("torso", {"nombre": atuendo})
        for item in prendas.values():
            nombre = item["nombre"]
            if nombre in SLOTS:
                aplicar_accesorio(partes, nombre, color=item.get("color"), es_nino=es_nino)
            else:
                aplicar_accesorio_generado(partes, nombre, vestibles)

    # Prop opcional en mano o mochila a la espalda
    prop_raw = cfg.get("prop_mano") or cfg.get("objeto_mano") or cfg.get("prop")
    if prop_raw:
        if isinstance(prop_raw, dict):
            tipo_p = prop_raw.get("tipo") or prop_raw.get("nombre")
            mano_p = prop_raw.get("mano", "der")
            en_mano_p = bool(prop_raw.get("en_mano", False))
            texto_p = prop_raw.get("texto") or cfg.get("texto_cartel")
            color_p = prop_raw.get("color")
        else:
            tipo_p = str(prop_raw)
            mano_p = cfg.get("mano_prop", "der")
            en_mano_p = bool(cfg.get("en_mano", False))
            texto_p = cfg.get("texto_cartel") or cfg.get("texto_prop")
            color_p = None
        ficha = (modelos or {}).get(slug_valido(tipo_p))
        tipo_p = normalizar_nombre_prop(tipo_p)
        mochila_antigua = tipo_p == "mochila" and not en_mano_p and "tipo" not in cfg
        if ficha and tipo_p not in PROPS_MANO_VALIDOS:
            # Mismo pivote de palma que en acoplar_prop_mano, que solo acepta el catálogo fijo.
            lado = "izq" if str(mano_p).lower() in ("izq", "izquierda", "izquierdo", "left") else "der"
            prop_inst = crear_prop_generado(col_instancia, ficha)
            prop_inst.parent = partes["brazo_" + lado]
            prop_inst.rotation_euler.x = math.radians(62)
            agarre = Vector((0, prop_inst["max_local"][1] * 0.62, 0))
            prop_inst.location = Vector((0, -0.164, -0.59)) - prop_inst.rotation_euler.to_matrix() @ agarre
            partes["lleva_prop_mano"] = lado
            partes["prop_objeto"] = prop_inst
        elif tipo_p in PROPS_MANO_VALIDOS and not mochila_antigua:
            prop_inst = crear_prop(
                tipo_p, coleccion=col_instancia, texto=texto_p, color_hex=color_p,
                abierto=cfg.get("_leer_libro", False),
                prefijo_nombre=f"Prop_{nombre_rol}_{indice}",
            )
            acoplar_prop_mano(partes, prop_inst, mano=mano_p)
        else:
            prop_inst = adjuntar_prop_a_personaje(
                partes=partes,
                tipo_prop=tipo_p,
                coleccion=col_instancia,
                mano=mano_p,
                en_mano=en_mano_p,
                texto=texto_p,
                color_hex=color_p,
                prefijo=f"Prop_{nombre_rol}_{indice}",
            )
            if prop_inst is not None:
                partes["prop_objeto"] = prop_inst

    # Posicionar y orientar el root del personaje (acepta waypoint por nombre o coordenadas [x, y, z])
    wp_ini = cfg.get("waypoint") or cfg.get("inicio")
    pos_raw = cfg.get("posicion")
    if wp_ini:
        pos = resolver_waypoint_escenario(esc_canonico, wp_ini)
    elif isinstance(pos_raw, str):
        pos = resolver_waypoint_escenario(esc_canonico, pos_raw)
    elif isinstance(pos_raw, (list, tuple)) and len(pos_raw) >= 2:
        pos = [float(pos_raw[0]), float(pos_raw[1]), float(pos_raw[2]) if len(pos_raw) > 2 else 0.0]
    else:
        pos = [0.0, 0.0, 0.0]

    rot_z_deg = float(cfg.get("rotacion_z", 0.0))
    root = partes.get("root")
    if root is not None:
        root.location = Vector((float(pos[0]), float(pos[1]), 0.0))
        root.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))

    return partes


def calcular_factor_parpadeo(frame, offset_semilla):
    """
    Devuelve un factor de apertura vertical del ojo [0.08 .. 1.0].
    Produce un parpadeo rápido y natural (~4 frames) cada ~42 frames,
    desfasado según el personaje para evitar parpadeos robóticos sincronizados.
    """
    periodo = 42
    fase = (frame + offset_semilla * 17) % periodo
    if fase == 18:
        return 0.42
    if fase == 19:
        return 0.08
    if fase == 20:
        return 0.35
    if fase == 21:
        return 0.82
    return 1.0


def animar_expresion_facial(partes, emocion, accion, frame_inicio, frame_fin, indice_personaje=1):
    """
    Anima cejas, ojos, pupilas, boca, comisuras y parpadeo automático según
    la emoción ("feliz", "sorprendido", "enfadado", "neutral") y si está hablando.
    Nota geométrica (personaje mirando a -Y): rotar +theta en Y mueve local +X hacia -Z
    y local -X hacia +Z (z' = -local_x * sin(theta)).
    """
    emocion_norm = (emocion or "neutral").strip().lower()
    accion_norm = (accion or "").strip().lower()
    es_hablar = accion_norm in ("hablar", "gesticular", "senalar", "senalar_lado")

    ojo_izq = partes.get("ojo_izq")
    ojo_der = partes.get("ojo_der")
    pupila_izq = partes.get("pupila_izq")
    pupila_der = partes.get("pupila_der")
    ceja_izq = partes.get("ceja_izq")
    ceja_der = partes.get("ceja_der")
    boca = partes.get("boca")
    comisura_izq = partes.get("comisura_izq")
    comisura_der = partes.get("comisura_der")

    # Coordenadas base definidas en crear_modelo_base.py
    z_ceja_base = 0.352
    x_ceja = 0.105
    y_ceja = -0.255

    z_boca_base = 0.148
    y_boca = -0.253
    x_comisura_base = 0.058

    # Parámetros expresivos según emoción
    if emocion_norm == "feliz":
        ceja_dz = 0.016
        ceja_rot_izq = math.radians(-11.0)  # interior ligeramente arriba, arco alegre
        ceja_rot_der = math.radians(11.0)
        ceja_escala = (1.0, 1.0, 1.0)
        ojo_sx, ojo_sz = 1.06, 0.90
        pupila_escala = (1.06, 1.0, 1.06)
        boca_dz = -0.004
        boca_sx, boca_sz = 1.14, 1.16
        com_x = 0.062
        com_dz = 0.019
        com_rot_izq = math.radians(24.0)    # punta exterior (-X) sube -> sonrisa en U
        com_rot_der = math.radians(-24.0)   # punta exterior (+X) sube -> sonrisa en U
        com_escala = (1.05, 1.0, 1.02)

    elif emocion_norm == "sorprendido":
        ceja_dz = 0.030
        ceja_rot_izq = math.radians(-13.0)
        ceja_rot_der = math.radians(13.0)
        ceja_escala = (1.04, 1.0, 1.05)
        ojo_sx, ojo_sz = 1.14, 1.22
        pupila_escala = (0.82, 1.0, 0.82)   # pupila contraída para resaltar asombro
        boca_dz = -0.006
        boca_sx, boca_sz = 0.68, 2.25       # boca abierta en "O"
        com_x = 0.022
        com_dz = -0.006
        com_rot_izq = 0.0
        com_rot_der = 0.0
        com_escala = (0.45, 0.9, 0.80)

    elif emocion_norm == "enfadado":
        ceja_dz = -0.017
        ceja_rot_izq = math.radians(22.0)   # interior (+X local) baja en V furiosa
        ceja_rot_der = math.radians(-22.0)  # interior (-X local) baja en V furiosa
        ceja_escala = (1.10, 1.05, 1.12)
        ojo_sx, ojo_sz = 1.04, 0.76
        pupila_escala = (0.94, 1.0, 1.05)
        boca_dz = 0.004
        boca_sx, boca_sz = 1.04, 0.88
        com_x = 0.058
        com_dz = -0.015
        com_rot_izq = math.radians(-22.0)   # punta exterior (-X) baja -> ceño/mueca
        com_rot_der = math.radians(22.0)    # punta exterior (+X) baja -> ceño/mueca
        com_escala = (1.02, 1.0, 0.95)

    else:  # "neutral"
        ceja_dz = 0.002
        ceja_rot_izq = math.radians(-3.0)
        ceja_rot_der = math.radians(3.0)
        ceja_escala = (1.0, 1.0, 1.0)
        ojo_sx, ojo_sz = 1.0, 1.0
        pupila_escala = (1.0, 1.0, 1.0)
        boca_dz = 0.0
        boca_sx, boca_sz = 1.0, 0.94
        com_x = x_comisura_base
        com_dz = 0.004
        com_rot_izq = math.radians(6.0)
        com_rot_der = math.radians(-6.0)
        com_escala = (1.0, 1.0, 0.96)

    if pupila_izq and pupila_der:
        pupila_izq.scale = pupila_escala
        pupila_der.scale = pupila_escala

    # Keyframear frame a frame para capturar parpadeos rápidos de 4 frames con nitidez
    for f in range(frame_inicio, frame_fin + 1):
        t = f - frame_inicio
        parpadeo = calcular_factor_parpadeo(f, indice_personaje)

        # Micro-movimiento vivo en las cejas + acompañamiento al parpadear
        onda_ceja = 0.0035 * math.sin(t * 0.24 + indice_personaje)
        bajada_parpadeo = -0.007 * (1.0 - parpadeo)
        temblor_ang = (
            math.radians(2.0) * math.sin(t * 0.55)
            if emocion_norm == "enfadado"
            else math.radians(1.5) * math.sin(t * 0.22)
        )

        if ceja_izq and ceja_der:
            z_c = z_ceja_base + ceja_dz + onda_ceja + bajada_parpadeo
            ceja_izq.location = (-x_ceja, y_ceja, z_c)
            ceja_der.location = (x_ceja, y_ceja, z_c)
            ceja_izq.rotation_euler = (0.0, ceja_rot_izq + temblor_ang, 0.0)
            ceja_der.rotation_euler = (0.0, ceja_rot_der - temblor_ang, 0.0)
            ceja_izq.scale = ceja_escala
            ceja_der.scale = ceja_escala

            ceja_izq.keyframe_insert(data_path="location", frame=f)
            ceja_der.keyframe_insert(data_path="location", frame=f)
            ceja_izq.keyframe_insert(data_path="rotation_euler", frame=f)
            ceja_der.keyframe_insert(data_path="rotation_euler", frame=f)

        # Ojos: parpadeo suave con ligero ensanchamiento horizontal al cerrar
        if ojo_izq and ojo_der:
            ensanche_parpadeo = 1.0 + 0.07 * (1.0 - parpadeo)
            sz_actual = max(0.07, ojo_sz * parpadeo)
            sx_actual = ojo_sx * ensanche_parpadeo
            ojo_izq.scale = (sx_actual, 1.0, sz_actual)
            ojo_der.scale = (sx_actual, 1.0, sz_actual)
            ojo_izq.keyframe_insert(data_path="scale", frame=f)
            ojo_der.keyframe_insert(data_path="scale", frame=f)

        # Micro-mirada viva en pupilas
        if pupila_izq and pupila_der and f % 2 == 0:
            mirada_x = 0.004 * math.sin(t * 0.14 + indice_personaje * 1.3)
            mirada_z = 0.002 * math.cos(t * 0.18)
            pupila_izq.location = (0.004 + mirada_x, -0.006, -0.003 + mirada_z)
            pupila_der.location = (-0.004 + mirada_x, -0.006, -0.003 + mirada_z)
            pupila_izq.keyframe_insert(data_path="location", frame=f)
            pupila_der.keyframe_insert(data_path="location", frame=f)

        # Boca y comisuras: combina emoción base con sílabas si la acción es "hablar"
        if es_hablar:
            pulso = 0.5 * (1.0 + math.sin(t * 0.95)) * (0.65 + 0.35 * math.cos(t * 0.40))
            sx_b = boca_sx * (0.95 + 0.16 * pulso)
            sz_b = max(0.65, boca_sz * 0.75 + 1.85 * pulso)
            dz_com_extra = -0.004 * pulso
        else:
            respiracion = 0.06 * math.sin(t * 0.25 + indice_personaje)
            sx_b = boca_sx * (1.0 + 0.02 * math.sin(t * 0.20))
            sz_b = boca_sz * (1.0 + respiracion)
            dz_com_extra = 0.0015 * math.sin(t * 0.25)

        if boca:
            boca.location = (0.0, y_boca, z_boca_base + boca_dz)
            boca.scale = (sx_b, 1.0, sz_b)
            boca.keyframe_insert(data_path="location", frame=f)
            boca.keyframe_insert(data_path="scale", frame=f)

        if comisura_izq and comisura_der:
            zc = z_boca_base + com_dz + dz_com_extra
            comisura_izq.location = (-com_x, y_boca, zc)
            comisura_der.location = (com_x, y_boca, zc)
            comisura_izq.rotation_euler = (0.0, com_rot_izq, 0.0)
            comisura_der.rotation_euler = (0.0, com_rot_der, 0.0)
            comisura_izq.scale = com_escala
            comisura_der.scale = com_escala

            comisura_izq.keyframe_insert(data_path="location", frame=f)
            comisura_der.keyframe_insert(data_path="location", frame=f)
            comisura_izq.keyframe_insert(data_path="rotation_euler", frame=f)
            comisura_der.keyframe_insert(data_path="rotation_euler", frame=f)
            comisura_izq.keyframe_insert(data_path="scale", frame=f)
            comisura_der.keyframe_insert(data_path="scale", frame=f)


def _desenvolver_angulo_z(ang_previo, ang_objetivo):
    """Ajusta ang_objetivo al múltiplo de 2*pi más cercano a ang_previo para evitar giros de 350°."""
    delta = (ang_objetivo - ang_previo + math.pi) % (2.0 * math.pi) - math.pi
    return ang_previo + delta


def _evaluar_polilinea(puntos, u_norm):
    """Devuelve (pos_vec, dir_xy_vec) a lo largo de una polilínea de puntos [x, y, z] para u en [0..1]."""
    vecs = [Vector((float(p[0]), float(p[1]), float(p[2]))) for p in puntos]
    if len(vecs) < 2:
        return vecs[0], Vector((0.0, -1.0, 0.0))

    tramos = []
    largo_total = 0.0
    for i in range(len(vecs) - 1):
        d = (vecs[i + 1] - vecs[i]).length
        tramos.append(d)
        largo_total += d

    if largo_total < 1e-5:
        return vecs[-1], Vector((0.0, -1.0, 0.0))

    dist_obj = max(0.0, min(1.0, float(u_norm))) * largo_total
    acum = 0.0
    for i, d_tramo in enumerate(tramos):
        if acum + d_tramo >= dist_obj or i == len(tramos) - 1:
            t_loc = (dist_obj - acum) / max(1e-6, d_tramo)
            t_loc = max(0.0, min(1.0, t_loc))
            pos = vecs[i].lerp(vecs[i + 1], t_loc)
            tang = Vector((vecs[i + 1].x - vecs[i].x, vecs[i + 1].y - vecs[i].y, 0.0))
            if tang.length > 1e-5:
                tang.normalize()
            else:
                tang = Vector((0.0, -1.0, 0.0))
            return pos, tang
        acum += d_tramo

    tang_fin = Vector((vecs[-1].x - vecs[-2].x, vecs[-1].y - vecs[-2].y, 0.0))
    if tang_fin.length > 1e-5:
        tang_fin.normalize()
    return vecs[-1], tang_fin


def _resolver_destino_personaje(cfg_p, esc_canonico, objetivos_enfoque, pos_actual, parar_antes_actor=False):
    """
    Resuelve el destino de un personaje ('destino', 'hacia', 'objetivo', 'waypoint_destino'):
    puede ser otro personaje/mascota/objeto, 'camara', un nombre de waypoint o [x, y, z].
    Devuelve (Vector_destino, info_entidad_si_existe).
    """
    if not isinstance(cfg_p, dict):
        return None, None
    raw_dest = (
        cfg_p.get("destino")
        or cfg_p.get("hacia")
        or cfg_p.get("objetivo")
        or cfg_p.get("waypoint_destino")
    )
    if raw_dest is None or raw_dest == "":
        return None, None

    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    if dir_proyecto not in sys.path:
        sys.path.insert(0, dir_proyecto)
    from assets.escenarios.metadatos import resolver_waypoint_escenario

    if isinstance(raw_dest, str):
        clave = raw_dest.strip().lower().replace(" ", "_")
        if clave in ("camara", "frente"):
            return Vector((pos_actual.x, pos_actual.y - 2.5, pos_actual.z)), None
        if objetivos_enfoque and clave in objetivos_enfoque:
            ent = objetivos_enfoque[clave]
            eval_ent = _evaluar_entidad_foco(ent, es_primer_plano=False)
            if eval_ent is not None:
                p_ent = eval_ent[0].copy()
                if parar_antes_actor:
                    vec_d = Vector((p_ent.x - pos_actual.x, p_ent.y - pos_actual.y, 0.0))
                    if vec_d.length > 0.82:
                        p_ent = pos_actual + vec_d.normalized() * (vec_d.length - 0.78)
                        p_ent.z = eval_ent[0].z
                return p_ent, ent

    wp_coords = resolver_waypoint_escenario(esc_canonico, raw_dest)
    return Vector((float(wp_coords[0]), float(wp_coords[1]), float(wp_coords[2]))), None


def _aplicar_pose_brazos(
    brazo_izq,
    brazo_der,
    lado_prop,
    rx_izq,
    rx_der,
    ry_izq=0.0,
    ry_der=0.0,
    rz_izq=0.0,
    rz_der=0.0,
    osc=0.0,
):
    """Aplica rotación de brazos manteniendo firme y visible el brazo que sostiene un prop."""
    if lado_prop == "der":
        rx_der = math.radians(-62.0) + osc * 0.18
        ry_der = math.radians(6.0)
        rz_der = 0.0
    elif lado_prop == "izq":
        rx_izq = math.radians(-62.0) + osc * 0.18
        ry_izq = math.radians(-6.0)
        rz_izq = 0.0

    if brazo_izq:
        brazo_izq.rotation_euler = (rx_izq, ry_izq, rz_izq)
    if brazo_der:
        brazo_der.rotation_euler = (rx_der, ry_der, rz_der)


def animar_personaje(
    partes,
    accion,
    frame_inicio,
    frame_fin,
    fps=24,
    cfg_personaje=None,
    esc_canonico="pueblo",
    objetivos_enfoque=None,
):
    """
    Inserta keyframes corporales a 24 FPS para:
    - Locomoción por waypoints: 'caminar_a', 'correr_a', 'girar_hacia', 'perseguir' y 'saltar' (con o sin destino).
    - Acciones expresivas clásicas: 'hablar', 'caminar', 'saludar', 'patear'.
    - Gestos y poses expresivas: 'gesticular', 'senalar', 'senalar_lado', 'asustarse',
      'celebrar', 'pensar', 'cruzar_brazos', 'mirar_lados' y 'idle' (fallback suave).
    Adapta automáticamente la postura del brazo si el personaje sostiene un prop en la mano.
    """
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    if dir_proyecto not in sys.path:
        sys.path.insert(0, dir_proyecto)
    from assets.escenarios.metadatos import calcular_ruta_segura_2d

    accion_norm = (accion or "").strip().lower()
    root = partes.get("root")
    torso = partes.get("torso")
    cabeza = partes.get("cabeza")
    brazo_izq = partes.get("brazo_izq")
    brazo_der = partes.get("brazo_der")
    pierna_izq = partes.get("pierna_izq")
    pierna_der = partes.get("pierna_der")
    lado_prop = partes.get("lleva_prop_mano")

    if torso is None or root is None:
        return

    z_torso_base = 0.85
    pos_inicial = root.location.copy()
    rot_z_actual = root.rotation_euler.z
    dir_frente = Vector((math.sin(rot_z_actual), -math.cos(rot_z_actual), 0.0))
    total_frames = max(1, frame_fin - frame_inicio)

    pos_destino, ent_destino = _resolver_destino_personaje(
        cfg_personaje,
        esc_canonico,
        objetivos_enfoque,
        pos_inicial,
        parar_antes_actor=(accion_norm in ("caminar_a", "correr_a", "caminar", "correr")),
    )

    # Normalizar alias de acciones para máxima compatibilidad
    if accion_norm == "caminar" and pos_destino is not None:
        accion_norm = "caminar_a"
    elif accion_norm == "correr":
        accion_norm = "correr_a"
    elif accion_norm in ("girar", "mirar_a", "mirar_hacia"):
        accion_norm = "girar_hacia"
    elif accion_norm in ("sorprenderse", "susto", "espantarse"):
        accion_norm = "asustarse"
    elif accion_norm in ("alegrarse", "festejar"):
        accion_norm = "celebrar"
    elif accion_norm in ("dudar", "reflexionar"):
        accion_norm = "pensar"
    elif accion_norm in ("enfadarse", "serio", "brazos_cruzados"):
        accion_norm = "cruzar_brazos"
    elif accion_norm in ("buscar", "sospechar", "mirar_alrededor"):
        accion_norm = "mirar_lados"
    elif accion_norm in ("apuntar", "señalar"):
        accion_norm = "senalar"
    elif accion_norm in ("apuntar_lado", "señalar_lado"):
        accion_norm = "senalar_lado"
    elif accion_norm in ("quieto", "esperar", "respirar", ""):
        accion_norm = "idle"

    # Postura base inicial si sostiene prop en acciones estáticas
    if lado_prop:
        _aplicar_pose_brazos(brazo_izq, brazo_der, lado_prop, 0.0, 0.0)

    if accion_norm in ("caminar_a", "correr_a"):
        es_correr = accion_norm == "correr_a"
        if pos_destino is None:
            avance_def = 1.85 if es_correr else 0.95
            pos_destino = pos_inicial + dir_frente * avance_def

        ruta = calcular_ruta_segura_2d(
            esc_canonico,
            (pos_inicial.x, pos_inicial.y, pos_inicial.z),
            (pos_destino.x, pos_destino.y, pos_destino.z),
        )
        dist_ruta = sum(
            math.hypot(ruta[k + 1][0] - ruta[k][0], ruta[k + 1][1] - ruta[k][1])
            for k in range(len(ruta) - 1)
        )

        periodo = 9.5 if es_correr else 15.0
        amp_pierna = 55.0 if es_correr else 36.0
        amp_brazo = 50.0 if es_correr else 30.0
        amp_bote = 0.082 if es_correr else 0.046
        inc_torso = 12.5 if es_correr else 3.5

        frames_eval = list(range(frame_inicio, frame_fin + 1, 2))
        if frames_eval[-1] != frame_fin:
            frames_eval.append(frame_fin)

        for f in frames_eval:
            u_lin = (f - frame_inicio) / float(total_frames)
            # Aceleración y frenada suaves (smoothstep)
            u_mov = u_lin * u_lin * (3.0 - 2.0 * u_lin)
            # Factor de envolvente de zancada (0 al parar, 1 en plena marcha)
            env_vel = min(1.0, 4.2 * u_lin * (1.0 - u_lin) + 0.18) if dist_ruta > 0.10 else 0.0
            if u_lin > 0.94:
                env_vel *= max(0.0, (1.0 - u_lin) / 0.06)

            pos_f, tang_xy = _evaluar_polilinea(ruta, u_mov)
            root.location = pos_f
            root.keyframe_insert(data_path="location", frame=f)

            if dist_ruta > 0.08 and tang_xy.length > 1e-4:
                ang_obj = math.atan2(tang_xy.x, -tang_xy.y)
                rot_z_obj = _desenvolver_angulo_z(rot_z_actual, ang_obj)
                rot_z_actual = rot_z_actual + (rot_z_obj - rot_z_actual) * 0.42
            root.rotation_euler = (0.0, 0.0, rot_z_actual)
            root.keyframe_insert(data_path="rotation_euler", frame=f)

            fase = ((f - frame_inicio) / periodo) * (2.0 * math.pi)
            seno = math.sin(fase)

            torso.location.z = z_torso_base + amp_bote * abs(seno) * env_vel
            torso.rotation_euler = (
                math.radians(inc_torso * env_vel),
                0.0,
                math.radians(5.0 * seno * env_vel),
            )
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(-inc_torso * 0.45 * env_vel + 2.5 * math.cos(fase * 2.0) * env_vel),
                    0.0,
                    math.radians(-3.2 * seno * env_vel),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            if pierna_izq and pierna_der:
                ang_p = math.radians(amp_pierna) * seno * env_vel
                pierna_izq.rotation_euler = (ang_p, 0.0, 0.0)
                pierna_der.rotation_euler = (-ang_p, 0.0, 0.0)
                pierna_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                pierna_der.keyframe_insert(data_path="rotation_euler", frame=f)

            ang_b = math.radians(amp_brazo) * seno * env_vel
            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                rx_izq=-ang_b, rx_der=ang_b, osc=seno * env_vel,
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "perseguir":
        scene = bpy.context.scene
        vel_por_frame = 2.95 / float(max(1, fps))
        pos_cursor = pos_inicial.copy()

        for f in range(frame_inicio, frame_fin + 1, 2):
            scene.frame_set(f)
            bpy.context.view_layer.update()

            if ent_destino is not None:
                eval_d = _evaluar_entidad_foco(ent_destino, es_primer_plano=False)
                p_meta = eval_d[0].copy() if eval_d is not None else (pos_destino or pos_cursor)
            elif pos_destino is not None:
                p_meta = pos_destino.copy()
            else:
                p_meta = pos_cursor + dir_frente * 0.25

            vec_hacia = Vector((p_meta.x - pos_cursor.x, p_meta.y - pos_cursor.y, 0.0))
            dist_rest = vec_hacia.length
            en_marcha = 1.0 if dist_rest > 0.80 else max(0.0, (dist_rest - 0.68) / 0.12)

            if dist_rest > 0.05:
                dir_paso = vec_hacia.normalized()
                paso_real = min(vel_por_frame * 2.0, max(0.0, dist_rest - 0.75)) if f > frame_inicio else 0.0
                ruta_corta = calcular_ruta_segura_2d(
                    esc_canonico,
                    (pos_cursor.x, pos_cursor.y, pos_cursor.z),
                    (pos_cursor.x + dir_paso.x * paso_real, pos_cursor.y + dir_paso.y * paso_real, p_meta.z),
                )
                pos_cursor = Vector(tuple(float(v) for v in ruta_corta[-1]))
                ang_obj = math.atan2(dir_paso.x, -dir_paso.y)
                rot_z_obj = _desenvolver_angulo_z(rot_z_actual, ang_obj)
                rot_z_actual = rot_z_actual + (rot_z_obj - rot_z_actual) * 0.45

            root.location = pos_cursor
            root.rotation_euler = (0.0, 0.0, rot_z_actual)
            root.keyframe_insert(data_path="location", frame=f)
            root.keyframe_insert(data_path="rotation_euler", frame=f)

            fase = ((f - frame_inicio) / 9.0) * (2.0 * math.pi)
            seno = math.sin(fase)
            torso.location.z = z_torso_base + 0.082 * abs(seno) * en_marcha
            torso.rotation_euler = (math.radians(14.0 * en_marcha), 0.0, math.radians(5.5 * seno * en_marcha))
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

            if pierna_izq and pierna_der:
                ang_p = math.radians(56.0) * seno * en_marcha
                pierna_izq.rotation_euler = (ang_p, 0.0, 0.0)
                pierna_der.rotation_euler = (-ang_p, 0.0, 0.0)
                pierna_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                pierna_der.keyframe_insert(data_path="rotation_euler", frame=f)

            # Brazos extendidos hacia delante en persecución cómica/intensa
            rx_i = math.radians(-74.0 + 22.0 * seno * en_marcha)
            rx_d = math.radians(-74.0 - 22.0 * seno * en_marcha)
            _aplicar_pose_brazos(brazo_izq, brazo_der, lado_prop, rx_i, rx_d, osc=seno * en_marcha)
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

        scene.frame_set(frame_inicio)

    elif accion_norm == "girar_hacia":
        if pos_destino is not None:
            dx = pos_destino.x - pos_inicial.x
            dy = pos_destino.y - pos_inicial.y
            ang_final = math.atan2(dx, -dy) if math.hypot(dx, dy) > 1e-4 else rot_z_actual
        else:
            ang_final = rot_z_actual + math.radians(90.0)
        ang_final = _desenvolver_angulo_z(rot_z_actual, ang_final)
        frames_giro = max(10, min(22, int(total_frames * 0.45)))

        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            u_g = min(1.0, t / float(frames_giro))
            s_g = u_g * u_g * (3.0 - 2.0 * u_g)
            en_giro = 1.0 - s_g if u_g < 1.0 else 0.0

            z_cur = rot_z_actual + (ang_final - rot_z_actual) * s_g
            root.rotation_euler = (0.0, 0.0, z_cur)
            root.keyframe_insert(data_path="rotation_euler", frame=f)

            # La cabeza anticipa ligeramente el giro y luego asiente al hablar
            if cabeza:
                anticipo = (ang_final - z_cur) * 0.28
                cabeza.rotation_euler = (
                    math.radians(4.5) * math.sin(t * 0.28),
                    0.0,
                    max(math.radians(-22.0), min(math.radians(22.0), anticipo)),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            if pierna_izq and pierna_der:
                paso_giro = math.radians(16.0) * math.sin(u_g * math.pi * 2.0) * en_giro
                pierna_izq.rotation_euler = (paso_giro, 0.0, 0.0)
                pierna_der.rotation_euler = (-paso_giro, 0.0, 0.0)
                pierna_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                pierna_der.keyframe_insert(data_path="rotation_euler", frame=f)

            gesto_i = math.radians(-34.0 - 18.0 * (0.5 + 0.5 * math.sin(t * 0.26)))
            gesto_d = math.radians(-32.0 - 20.0 * (0.5 + 0.5 * math.cos(t * 0.22)))
            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                gesto_i, gesto_d, math.radians(-6.0), math.radians(6.0), osc=math.sin(t * 0.25),
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "caminar":
        distancia_avance = 0.85
        periodo = 16.0
        for f in range(frame_inicio, frame_fin + 1, 2):
            progreso = (f - frame_inicio) / float(total_frames)
            fase = ((f - frame_inicio) / periodo) * (2.0 * math.pi)
            seno = math.sin(fase)

            root.location = pos_inicial + dir_frente * (distancia_avance * progreso)
            root.keyframe_insert(data_path="location", frame=f)

            torso.location.z = z_torso_base + 0.045 * abs(seno)
            torso.rotation_euler = (math.radians(3.0), 0.0, math.radians(4.5) * seno)
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(2.5) * math.cos(fase * 2.0),
                    0.0,
                    math.radians(-3.0) * seno,
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            if pierna_izq and pierna_der:
                pierna_izq.rotation_euler = (math.radians(34.0) * seno, 0.0, 0.0)
                pierna_der.rotation_euler = (-math.radians(34.0) * seno, 0.0, 0.0)
                pierna_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                pierna_der.keyframe_insert(data_path="rotation_euler", frame=f)

            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                -math.radians(28.0) * seno, math.radians(28.0) * seno, osc=seno,
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "saludar":
        t_subida = min(frame_inicio + 8, frame_fin)
        saluda_con_izq = lado_prop == "der"
        for f in range(frame_inicio, frame_fin + 1, 2):
            if f <= t_subida:
                k = (f - frame_inicio) / float(max(1, t_subida - frame_inicio))
                ang_x = math.radians(-152.0 * k)
                ang_y = math.radians(16.0 * k)
            else:
                fase = ((f - t_subida) / 10.0) * (2.0 * math.pi)
                ang_x = math.radians(-152.0)
                ang_y = math.radians(18.0) + math.radians(18.0) * math.sin(fase)

            ang_reposo = math.radians(6.0) * math.sin((f - frame_inicio) * 0.15)
            if saluda_con_izq:
                _aplicar_pose_brazos(brazo_izq, brazo_der, lado_prop, ang_x, ang_reposo, -ang_y, 0.0)
            else:
                _aplicar_pose_brazos(brazo_izq, brazo_der, lado_prop, ang_reposo, ang_x, math.radians(-4.0), ang_y)

            if brazo_der:
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)
            if brazo_izq:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(5.0) * math.sin((f - frame_inicio) * 0.25),
                    math.radians(4.0) * math.sin((f - frame_inicio) * 0.2),
                    0.0,
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            torso.location.z = z_torso_base + 0.015 * abs(math.sin((f - frame_inicio) * 0.2))
            torso.keyframe_insert(data_path="location", frame=f)

    elif accion_norm == "saltar":
        ciclo = max(18, fps)
        con_despl = pos_destino is not None and (pos_destino - pos_inicial).length > 0.10
        if con_despl:
            dx = pos_destino.x - pos_inicial.x
            dy = pos_destino.y - pos_inicial.y
            if math.hypot(dx, dy) > 1e-4:
                rot_z_actual = _desenvolver_angulo_z(rot_z_actual, math.atan2(dx, -dy))

        for f in range(frame_inicio, frame_fin + 1, 2):
            u_glob = (f - frame_inicio) / float(total_frames)
            u = ((f - frame_inicio) % ciclo) / float(ciclo)
            if u < 0.16:
                k = u / 0.16
                altura = 0.0
                inclinacion = math.radians(10.0 * k)
                ang_brazos = math.radians(22.0 * k)
                ang_piernas = 0.0
            elif u < 0.78:
                p = (u - 0.16) / 0.62
                parabola = 4.0 * p * (1.0 - p)
                altura = 0.58 * parabola
                inclinacion = math.radians(-6.0 * parabola)
                ang_brazos = math.radians(-148.0 * parabola)
                ang_piernas = math.radians(18.0 * parabola)
            else:
                k = 1.0 - ((u - 0.78) / 0.22)
                altura = 0.0
                inclinacion = math.radians(6.0 * k)
                ang_brazos = math.radians(10.0 * k)
                ang_piernas = 0.0

            if con_despl:
                s_salto = u_glob * u_glob * (3.0 - 2.0 * u_glob)
                root.location = pos_inicial.lerp(pos_destino, s_salto)
                root.rotation_euler = (0.0, 0.0, rot_z_actual)
                root.keyframe_insert(data_path="location", frame=f)
                root.keyframe_insert(data_path="rotation_euler", frame=f)

            torso.location.z = z_torso_base + altura
            torso.rotation_euler = (inclinacion, 0.0, 0.0)
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

            abertura = math.radians(16.0) if altura > 0.05 else 0.0
            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                ang_brazos, ang_brazos, -abertura, abertura,
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

            if pierna_izq and pierna_der:
                pierna_izq.rotation_euler = (ang_piernas, 0.0, 0.0)
                pierna_der.rotation_euler = (-ang_piernas * 0.8, 0.0, 0.0)
                pierna_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                pierna_der.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "hablar":
        # La apertura de boca se anima coordinada con la emoción en animar_expresion_facial
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(6.0) * math.sin(t * 0.32),
                    math.radians(4.0) * math.cos(t * 0.21),
                    math.radians(8.0) * math.sin(t * 0.19),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            gesto_izq = math.radians(-42.0 - 24.0 * (0.5 + 0.5 * math.sin(t * 0.28)))
            gesto_der = math.radians(-38.0 - 26.0 * (0.5 + 0.5 * math.cos(t * 0.24)))
            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                gesto_izq, gesto_der, math.radians(-8.0), math.radians(8.0), osc=math.sin(t * 0.26),
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

            torso.rotation_euler = (0.0, 0.0, math.radians(3.5) * math.sin(t * 0.18))
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm in ("patear", "chutar"):
        # Carrera corta de aproximación y disparo potente con la pierna derecha
        f_impacto = frame_inicio + max(6, int(total_frames * 0.28))
        for f in range(frame_inicio, frame_fin + 1, 2):
            if f <= f_impacto:
                k = (f - frame_inicio) / float(max(1, f_impacto - frame_inicio))
                root.location = pos_inicial + dir_frente * (0.32 * k)
                # Armado de pierna hacia atrás y disparo hacia delante en el impacto
                if k < 0.65:
                    u = k / 0.65
                    ang_p_der = math.radians(-42.0 * u)
                    ang_brazos = math.radians(28.0 * u)
                else:
                    u = (k - 0.65) / 0.35
                    ang_p_der = math.radians(-42.0 + 104.0 * u)
                    ang_brazos = math.radians(28.0 - 76.0 * u)
                ang_p_izq = math.radians(-12.0 * k)
                torso.location.z = z_torso_base + 0.04 * math.sin(k * math.pi)
                torso.rotation_euler = (math.radians(-8.0 * k), 0.0, math.radians(-10.0 * k))
            else:
                k = (f - f_impacto) / float(max(1, frame_fin - f_impacto))
                amort = math.exp(-3.2 * k)
                osc = math.cos(k * math.pi * 2.5)
                root.location = pos_inicial + dir_frente * (0.32 + 0.10 * (1.0 - amort))
                ang_p_der = math.radians(62.0) * amort * osc
                ang_p_izq = 0.0
                ang_brazos = math.radians(-48.0) * amort
                torso.location.z = z_torso_base + 0.02 * abs(math.sin(k * 6.0))
                torso.rotation_euler = (math.radians(-8.0 * amort), 0.0, 0.0)

            root.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)
            if pierna_der and pierna_izq:
                pierna_der.rotation_euler = (ang_p_der, 0.0, 0.0)
                pierna_izq.rotation_euler = (ang_p_izq, 0.0, 0.0)
                pierna_der.keyframe_insert(data_path="rotation_euler", frame=f)
                pierna_izq.keyframe_insert(data_path="rotation_euler", frame=f)
            if brazo_izq and brazo_der:
                brazo_izq.rotation_euler = (ang_brazos, math.radians(-14.0), 0.0)
                brazo_der.rotation_euler = (-ang_brazos * 0.7, math.radians(14.0), 0.0)
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "gesticular":
        # Hablar con mayor energía: amplios gestos alternos de brazos, cabeza expresiva y balanceo suave
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            onda_i = math.sin(t * 0.34)
            onda_d = math.cos(t * 0.29)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(8.0) * math.sin(t * 0.38),
                    math.radians(6.5) * math.cos(t * 0.24),
                    math.radians(12.0) * math.sin(t * 0.22),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            gesto_izq = math.radians(-58.0 - 34.0 * (0.5 + 0.5 * onda_i))
            gesto_der = math.radians(-52.0 - 36.0 * (0.5 + 0.5 * onda_d))
            rz_i = math.radians(-12.0 - 10.0 * onda_i)
            rz_d = math.radians(12.0 + 10.0 * onda_d)
            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                gesto_izq, gesto_der,
                rz_izq=rz_i, rz_der=rz_d,
                osc=onda_i,
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

            torso.location.z = z_torso_base + 0.018 * abs(math.sin(t * 0.28))
            torso.rotation_euler = (
                math.radians(3.0) * math.sin(t * 0.20),
                math.radians(2.0) * math.cos(t * 0.16),
                math.radians(6.5) * math.sin(t * 0.20),
            )
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "senalar":
        # Señala hacia delante con un brazo extendido (cambia de brazo si sostiene un prop)
        t_subida = min(frame_inicio + 8, frame_fin)
        senala_con_izq = lado_prop == "der"
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            if f <= t_subida:
                u = t / float(max(1, t_subida - frame_inicio))
                k = u * u * (3.0 - 2.0 * u)
            else:
                k = 1.0
            pulso = math.sin((f - frame_inicio) * 0.30)

            rx_sen = math.radians(-92.0 * k + 5.0 * pulso * k)
            rz_sen = math.radians((-6.0 if senala_con_izq else 6.0) * k)
            rx_otro = math.radians(-12.0 + 4.0 * math.sin(t * 0.18))
            rz_otro = math.radians(-5.0 if not senala_con_izq else 5.0)

            if senala_con_izq:
                _aplicar_pose_brazos(
                    brazo_izq, brazo_der, lado_prop,
                    rx_sen, rx_otro,
                    rz_izq=rz_sen, rz_der=rz_otro,
                    osc=pulso,
                )
            else:
                _aplicar_pose_brazos(
                    brazo_izq, brazo_der, lado_prop,
                    rx_otro, rx_sen,
                    rz_izq=rz_otro, rz_der=rz_sen,
                    osc=pulso,
                )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(3.5 * pulso * k),
                    0.0,
                    math.radians((-6.0 if senala_con_izq else 6.0) * k),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            torso.location.z = z_torso_base + 0.010 * math.sin(t * 0.18)
            torso.rotation_euler = (
                math.radians(5.5 * k),
                0.0,
                math.radians((-8.0 if senala_con_izq else 8.0) * k),
            )
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "senalar_lado":
        # Señala hacia un lateral girando ligeramente el torso y la cabeza en esa dirección
        t_subida = min(frame_inicio + 9, frame_fin)
        senala_con_izq = lado_prop == "der"
        signo_lado = -1.0 if senala_con_izq else 1.0
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            if f <= t_subida:
                u = t / float(max(1, t_subida - frame_inicio))
                k = u * u * (3.0 - 2.0 * u)
            else:
                k = 1.0
            pulso = math.sin(t * 0.28)

            rx_sen = math.radians(-88.0 * k + 4.0 * pulso * k)
            rz_sen = math.radians(signo_lado * (62.0 * k + 5.0 * pulso * k))
            rx_otro = math.radians(-16.0 + 4.0 * math.cos(t * 0.16))

            if senala_con_izq:
                _aplicar_pose_brazos(
                    brazo_izq, brazo_der, lado_prop,
                    rx_sen, rx_otro,
                    rz_izq=rz_sen, rz_der=math.radians(4.0),
                    osc=pulso,
                )
            else:
                _aplicar_pose_brazos(
                    brazo_izq, brazo_der, lado_prop,
                    rx_otro, rx_sen,
                    rz_izq=math.radians(-4.0), rz_der=rz_sen,
                    osc=pulso,
                )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(2.5 * pulso * k),
                    math.radians(signo_lado * 4.0 * k),
                    math.radians(signo_lado * 28.0 * k),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            torso.location.z = z_torso_base + 0.010 * math.sin(t * 0.18)
            torso.rotation_euler = (
                math.radians(2.5 * k),
                0.0,
                math.radians(signo_lado * 18.0 * k),
            )
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "asustarse":
        # Respingo rápido, paso atrás, torso inclinado atrás y brazos en alto defensivos con leve temblor
        f_pico = min(frame_inicio + 7, frame_fin)
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            if f <= f_pico:
                u = t / float(max(1, f_pico - frame_inicio))
                env = u * u * (3.0 - 2.0 * u)
                salto_susto = 0.24 * math.sin(u * math.pi)
                temblor = 0.0
            else:
                u_post = (f - f_pico) / float(max(1, frame_fin - f_pico))
                env = max(0.55, 1.0 - 0.35 * u_post)
                salto_susto = 0.0
                temblor = math.sin(t * 1.45)

            root.location = pos_inicial - dir_frente * (0.26 * env)
            root.keyframe_insert(data_path="location", frame=f)

            torso.location.z = z_torso_base + salto_susto + 0.010 * temblor
            torso.rotation_euler = (
                math.radians(-14.0 * env),
                math.radians(2.5 * temblor),
                math.radians(3.0 * temblor),
            )
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

            rx_brazo = math.radians(-136.0 * env + 8.0 * temblor)
            rz_abertura = math.radians(26.0 * env)
            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                rx_brazo, rx_brazo,
                rz_izq=-rz_abertura, rz_der=rz_abertura,
                osc=temblor,
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(-10.0 * env),
                    math.radians(3.0 * temblor),
                    math.radians(5.0 * temblor),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            if pierna_izq and pierna_der:
                pierna_izq.rotation_euler = (math.radians(-10.0 * env), 0.0, 0.0)
                pierna_der.rotation_euler = (math.radians(10.0 * env), 0.0, 0.0)
                pierna_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                pierna_der.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "celebrar":
        # Saltitos alegres con brazos arriba en V bombeando al ritmo de la celebración
        ciclo = max(12, int(fps * 0.55))
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            u = (t % ciclo) / float(ciclo)
            bote = max(0.0, math.sin(u * math.pi))
            onda = math.sin(t * 0.36)

            torso.location.z = z_torso_base + 0.24 * bote
            torso.rotation_euler = (
                math.radians(-4.0 * bote),
                math.radians(3.5 * onda),
                math.radians(8.0 * onda),
            )
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

            rx_i = math.radians(-156.0 + 18.0 * math.sin(t * 0.45))
            rx_d = math.radians(-156.0 + 18.0 * math.cos(t * 0.45))
            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                rx_i, rx_d,
                rz_izq=math.radians(-24.0), rz_der=math.radians(24.0),
                osc=onda,
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(-6.0 * bote + 4.0 * math.sin(t * 0.30)),
                    math.radians(5.0 * onda),
                    math.radians(-6.0 * onda),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            if pierna_izq and pierna_der:
                ang_p = math.radians(14.0) * bote
                pierna_izq.rotation_euler = (ang_p, 0.0, 0.0)
                pierna_der.rotation_euler = (-ang_p * 0.6, 0.0, 0.0)
                pierna_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                pierna_der.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "pensar":
        # Una mano cerca de la barbilla/cabeza, cabeza inclinada con duda y leve balanceo
        t_subida = min(frame_inicio + 10, frame_fin)
        piensa_con_izq = lado_prop == "der"
        signo_p = -1.0 if piensa_con_izq else 1.0
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            if f <= t_subida:
                u = t / float(max(1, t_subida - frame_inicio))
                k = u * u * (3.0 - 2.0 * u)
            else:
                k = 1.0
            suave = math.sin(t * 0.16)

            rx_mano = math.radians(-128.0 * k + 3.5 * suave * k)
            # Mano hacia el centro de la cara (barbilla/sien)
            rz_mano = math.radians(-signo_p * 30.0 * k)
            rx_otro = math.radians(-42.0 * k)
            rz_otro = math.radians(signo_p * 26.0 * k)

            if piensa_con_izq:
                _aplicar_pose_brazos(
                    brazo_izq, brazo_der, lado_prop,
                    rx_mano, rx_otro,
                    rz_izq=rz_mano, rz_der=rz_otro,
                    osc=suave * 0.4,
                )
            else:
                _aplicar_pose_brazos(
                    brazo_izq, brazo_der, lado_prop,
                    rx_otro, rx_mano,
                    rz_izq=rz_otro, rz_der=rz_mano,
                    osc=suave * 0.4,
                )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(6.0 * k + 3.0 * suave),
                    math.radians(signo_p * 13.0 * k),
                    math.radians(-signo_p * 8.0 * k + 5.0 * math.cos(t * 0.12)),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            torso.location.z = z_torso_base + 0.010 * math.sin(t * 0.14)
            torso.rotation_euler = (
                math.radians(2.0 * k),
                math.radians(signo_p * 2.5 * k),
                math.radians(2.5 * math.sin(t * 0.12)),
            )
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "cruzar_brazos":
        # Postura firme/seria o de enfado: ambos brazos cruzados sobre el pecho y respiración contenida
        t_subida = min(frame_inicio + 9, frame_fin)
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            if f <= t_subida:
                u = t / float(max(1, t_subida - frame_inicio))
                k = u * u * (3.0 - 2.0 * u)
            else:
                k = 1.0
            resp = math.sin(t * 0.22)

            rx_c = math.radians(-62.0 * k + 2.0 * resp * k)
            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                rx_c, rx_c,
                rz_izq=math.radians(50.0 * k),
                rz_der=math.radians(-50.0 * k),
                osc=resp * 0.2,
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(5.0 * k + 2.0 * resp),
                    0.0,
                    math.radians(6.0 * math.sin(t * 0.20) * k),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            torso.location.z = z_torso_base + 0.012 * resp
            torso.rotation_euler = (
                math.radians(-3.5 * k),
                0.0,
                math.radians(2.0 * math.sin(t * 0.14)),
            )
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "mirar_lados":
        # Gira cabeza y ligeramente el torso a izquierda y derecha buscando o sospechando
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            barrido = math.sin(t * 0.18)
            curioso = math.sin(t * 0.36)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(4.0 + 3.5 * curioso),
                    math.radians(4.0 * barrido),
                    math.radians(40.0 * barrido),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            torso.location.z = z_torso_base + 0.012 * math.sin(t * 0.16)
            torso.rotation_euler = (
                math.radians(3.0),
                math.radians(1.5 * barrido),
                math.radians(14.0 * barrido),
            )
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                math.radians(-22.0 + 6.0 * barrido),
                math.radians(-22.0 - 6.0 * barrido),
                rz_izq=math.radians(-6.0),
                rz_der=math.radians(6.0),
                osc=barrido * 0.3,
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

    else:
        # 'idle' (respiración y balanceo natural) — también actúa como fallback seguro
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            resp = math.sin(t * 0.16)
            sway = math.sin(t * 0.10)

            torso.location.z = z_torso_base + 0.016 * resp
            torso.rotation_euler = (
                math.radians(1.6 * resp),
                math.radians(1.8 * sway),
                math.radians(2.2 * sway),
            )
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(2.4 * math.sin(t * 0.14 + 0.6)),
                    math.radians(2.2 * sway),
                    math.radians(4.5 * math.sin(t * 0.09 + 0.4)),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            _aplicar_pose_brazos(
                brazo_izq, brazo_der, lado_prop,
                math.radians(-6.0 + 4.5 * resp),
                math.radians(-6.0 - 4.5 * resp),
                rz_izq=math.radians(-3.5),
                rz_der=math.radians(3.5),
                osc=resp * 0.25,
            )
            if brazo_izq and brazo_der:
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)


    refinar_accion_clasica(partes, frame_inicio, frame_fin, fps,
                           accion_norm in ("asustarse", "celebrar", "patear", "saltar", "senalar"))


# ---------------------------------------------------------------------------
# Carga, personalización y animación de mascotas (assets/perro_base.blend)
# y objetos dinámicos de escenario (pelota_futbol, vecinos)
# ---------------------------------------------------------------------------

def asegurar_perro_base(ruta_perro_blend):
    """Genera assets/perro_base.blend automáticamente si no existe o está incompleto."""
    necesita_generar = not os.path.exists(ruta_perro_blend)
    if not necesita_generar:
        try:
            with bpy.data.libraries.load(ruta_perro_blend, link=False) as (data_from, _):
                objs = set(data_from.objects)
            if not {"Perro_Root", "Perro_Cabeza", "Perro_Cola", "Perro_Pata_Del_Izq"}.issubset(objs):
                necesita_generar = True
        except Exception:
            necesita_generar = True

    if not necesita_generar:
        return

    print(f"[INFO] Generando modelo base de perro en {ruta_perro_blend}...")
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    if dir_proyecto not in sys.path:
        sys.path.insert(0, dir_proyecto)
    import crear_perro_base
    crear_perro_base.construir_perro_base()
    limpiar_escena()


def cargar_perro(ruta_perro_blend, cfg, indice):
    """
    Importa una instancia independiente de PerroBase, aplica posición, rotación,
    escala y color de pelaje personalizado (derivando tono claro armónico para hocico/pecho/patas).
    """
    nombre_mascota = cfg.get("nombre") or f"perro_{indice}"

    with bpy.data.libraries.load(ruta_perro_blend, link=False) as (data_from, data_to):
        if "PerroBase" in data_from.collections:
            data_to.collections = ["PerroBase"]
        else:
            data_to.objects = list(data_from.objects)

    col_instancia = bpy.data.collections.new(f"Mascota_{indice}_{nombre_mascota}")
    bpy.context.scene.collection.children.link(col_instancia)

    objetos_importados = []
    if hasattr(data_to, "collections") and data_to.collections:
        col_cargada = data_to.collections[0]
        objetos_importados = list(col_cargada.objects)
        for obj in objetos_importados:
            col_instancia.objects.link(obj)
            col_cargada.objects.unlink(obj)
        bpy.data.collections.remove(col_cargada)
    else:
        objetos_importados = [o for o in data_to.objects if o is not None]
        for obj in objetos_importados:
            col_instancia.objects.link(obj)

    colores_perro = {}
    color_pelaje = cfg.get("color_pelaje") or cfg.get("pelaje") or cfg.get("color")
    if color_pelaje is not None:
        rgba_p = parsear_color(color_pelaje)
        colores_perro["mat_pelaje"] = rgba_p
        colores_perro["mat_pelaje_claro"] = (
            min(1.0, rgba_p[0] * 0.45 + 0.52),
            min(1.0, rgba_p[1] * 0.45 + 0.48),
            min(1.0, rgba_p[2] * 0.45 + 0.42),
            1.0,
        )
    if cfg.get("color_collar"):
        colores_perro["mat_collar"] = parsear_color(cfg["color_collar"])
    for clave_mat, valor_color in (cfg.get("materiales") or {}).items():
        clave_norm = clave_mat if clave_mat.startswith("mat_") else f"mat_{clave_mat}"
        colores_perro[clave_norm] = parsear_color(valor_color)

    mapa_materiales = {}
    mallas_perro_imp = set()
    mats_perro_imp = set()
    for obj in objetos_importados:
        if obj.type == "MESH" and obj.data:
            m_orig = obj.data
            mallas_perro_imp.add(m_orig)
            obj.data = m_orig.copy()
            for slot in obj.material_slots:
                if slot.material is None:
                    continue
                mat_imp = slot.material
                mats_perro_imp.add(mat_imp)
                base = nombre_material_base(mat_imp.name)
                if base not in mapa_materiales:
                    mapa_materiales[base] = _material_compartido_desde_base(
                        mat_imp, rgba_override=colores_perro.get(base)
                    )
                slot.material = mapa_materiales[base]

    for m_old in mallas_perro_imp:
        if not m_old.users:
            bpy.data.meshes.remove(m_old)
    for mat_old in mats_perro_imp:
        if not mat_old.users and not mat_old.get("_protegido_escena"):
            bpy.data.materials.remove(mat_old)

    partes = {}
    for obj in objetos_importados:
        etiqueta = obj.get("parte")
        if etiqueta:
            partes[etiqueta] = obj

    # Posición, rotación y escala
    pos = cfg.get("posicion", [0.0, 0.0, 0.0])
    rot_cfg = cfg.get("rotacion_z", cfg.get("rotacion", 0.0))
    if isinstance(rot_cfg, (list, tuple)) and len(rot_cfg) >= 3:
        rot_euler = (
            math.radians(float(rot_cfg[0])),
            math.radians(float(rot_cfg[1])),
            math.radians(float(rot_cfg[2])),
        )
    else:
        rot_euler = (0.0, 0.0, math.radians(float(rot_cfg)))

    esc_cfg = cfg.get("escala", 1.0)
    if isinstance(esc_cfg, (list, tuple)) and len(esc_cfg) >= 3:
        escala_vec = (float(esc_cfg[0]), float(esc_cfg[1]), float(esc_cfg[2]))
    else:
        s_val = float(esc_cfg)
        escala_vec = (s_val, s_val, s_val)

    root = partes.get("root")
    if root is not None:
        root.location = Vector((float(pos[0]), float(pos[1]), float(pos[2])))
        root.rotation_euler = rot_euler
        root.scale = escala_vec

    return partes


def animar_perro(partes, animacion, frame_inicio, frame_fin, fps=24, indice_mascota=1):
    """
    Anima el perro estilizado según el catálogo canino,
    incluyendo parpadeo natural automático, movimiento de orejas, cabeza y cola.
    """
    modo = (animacion or "quieto").strip().lower()
    if modo not in ANIMACIONES_PERRO:
        modo = "quieto"
    root = partes.get("root")
    cuerpo = partes.get("cuerpo")
    cabeza = partes.get("cabeza")
    cola = partes.get("cola")
    lengua = partes.get("lengua")
    oreja_izq = partes.get("oreja_izq")
    oreja_der = partes.get("oreja_der")
    ojo_izq = partes.get("ojo_izq")
    ojo_der = partes.get("ojo_der")
    p_di = partes.get("pata_del_izq")
    p_dd = partes.get("pata_del_der")
    p_ti = partes.get("pata_tras_izq")
    p_td = partes.get("pata_tras_der")

    if root is None or cuerpo is None:
        return

    z_cuerpo_base = 0.44
    pos_inicial = root.location.copy()
    rot_z = root.rotation_euler.z
    escala_media = (root.scale.x + root.scale.y + root.scale.z) / 3.0
    dir_frente = Vector((math.sin(rot_z), -math.cos(rot_z), 0.0))
    total_frames = max(1, frame_fin - frame_inicio)

    # Parpadeo expresivo frame a frame
    for f in range(frame_inicio, frame_fin + 1):
        parp = calcular_factor_parpadeo(f, indice_mascota + 5)
        if ojo_izq and ojo_der:
            sz = max(0.08, parp)
            sx = 1.0 + 0.06 * (1.0 - parp)
            ojo_izq.scale = (sx, 1.0, sz)
            ojo_der.scale = (sx, 1.0, sz)
            ojo_izq.keyframe_insert(data_path="scale", frame=f)
            ojo_der.keyframe_insert(data_path="scale", frame=f)

    if modo in ("hacer_el_pino_perro", "andar_haciendo_el_pino_perro"):
        animar_pino_perro(partes, modo, frame_inicio, frame_fin, fps)
    elif modo == "caminar":
        distancia = 1.05 * escala_media
        periodo = 12.0
        for f in range(frame_inicio, frame_fin + 1, 2):
            progreso = (f - frame_inicio) / float(total_frames)
            fase = ((f - frame_inicio) / periodo) * (2.0 * math.pi)
            seno = math.sin(fase)
            coseno = math.cos(fase)

            root.location = pos_inicial + dir_frente * (distancia * progreso)
            root.keyframe_insert(data_path="location", frame=f)

            cuerpo.location.z = z_cuerpo_base + 0.028 * abs(seno)
            cuerpo.rotation_euler = (math.radians(2.5) * coseno, 0.0, math.radians(2.2) * seno)
            cuerpo.keyframe_insert(data_path="location", frame=f)
            cuerpo.keyframe_insert(data_path="rotation_euler", frame=f)

            # Trote diagonal natural de 4 patas
            amp_pata = math.radians(32.0)
            if p_di and p_td and p_dd and p_ti:
                p_di.rotation_euler = (amp_pata * seno, 0.0, 0.0)
                p_td.rotation_euler = (amp_pata * seno * 0.92, 0.0, 0.0)
                p_dd.rotation_euler = (-amp_pata * seno, 0.0, 0.0)
                p_ti.rotation_euler = (-amp_pata * seno * 0.92, 0.0, 0.0)
                for p_obj in (p_di, p_td, p_dd, p_ti):
                    p_obj.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (math.radians(-4.0 + 3.5 * abs(seno)), 0.0, math.radians(-3.0) * seno)
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            if oreja_izq and oreja_der:
                rebote = math.radians(8.0) * abs(coseno)
                oreja_izq.rotation_euler = (math.radians(6.0), math.radians(18.0) + rebote, 0.0)
                oreja_der.rotation_euler = (math.radians(6.0), math.radians(-18.0) - rebote, 0.0)
                oreja_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                oreja_der.keyframe_insert(data_path="rotation_euler", frame=f)

            if cola:
                cola.rotation_euler = (
                    math.radians(-40.0 + 5.0 * coseno),
                    math.radians(24.0) * math.sin(fase * 1.5),
                    math.radians(18.0) * math.sin(fase * 1.5),
                )
                cola.keyframe_insert(data_path="rotation_euler", frame=f)

    elif modo == "mover_cola":
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            meneo = math.sin(t * 0.85)
            pulso = math.sin(t * 0.35)

            cuerpo.location.z = z_cuerpo_base + 0.018 * abs(math.sin(t * 0.42))
            cuerpo.rotation_euler = (math.radians(-3.0), 0.0, math.radians(3.5) * meneo * 0.4)
            cuerpo.keyframe_insert(data_path="location", frame=f)
            cuerpo.keyframe_insert(data_path="rotation_euler", frame=f)

            if cola:
                cola.rotation_euler = (
                    math.radians(-46.0 + 6.0 * abs(meneo)),
                    math.radians(38.0) * meneo,
                    math.radians(26.0) * meneo,
                )
                cola.keyframe_insert(data_path="rotation_euler", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(-6.0 + 3.0 * pulso),
                    math.radians(8.0) * math.sin(t * 0.22),
                    math.radians(5.0) * pulso,
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            if lengua:
                lengua.scale = (1.0, 1.0 + 0.22 * abs(math.sin(t * 0.75)), 1.0)
                lengua.keyframe_insert(data_path="scale", frame=f)

            if oreja_izq and oreja_der:
                aleteo = math.radians(7.0) * abs(meneo)
                oreja_izq.rotation_euler = (math.radians(5.0), math.radians(18.0) + aleteo, 0.0)
                oreja_der.rotation_euler = (math.radians(5.0), math.radians(-18.0) - aleteo, 0.0)
                oreja_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                oreja_der.keyframe_insert(data_path="rotation_euler", frame=f)

    else:  # "quieto"
        for f in range(frame_inicio, frame_fin + 1, 2):
            t = f - frame_inicio
            resp = math.sin(t * 0.22 + indice_mascota)

            cuerpo.location.z = z_cuerpo_base + 0.010 * resp
            cuerpo.keyframe_insert(data_path="location", frame=f)

            if cabeza:
                cabeza.rotation_euler = (
                    math.radians(-2.5 + 2.5 * resp),
                    math.radians(4.5) * math.sin(t * 0.14),
                    math.radians(3.5) * math.cos(t * 0.12),
                )
                cabeza.keyframe_insert(data_path="rotation_euler", frame=f)

            if cola:
                suave = math.sin(t * 0.28)
                cola.rotation_euler = (
                    math.radians(-42.0),
                    math.radians(11.0) * suave,
                    math.radians(8.0) * suave,
                )
                cola.keyframe_insert(data_path="rotation_euler", frame=f)


    suavizar_curvas([root, *root.children_recursive], frame_inicio, frame_fin)


def animar_pelota_futbol(pelota_obj, cfg_pelota, frame_inicio, frame_fin):
    """
    Anima posición y rotación del objeto independiente 'pelota_futbol' desde el guion.
    Soporta:
    - 'keyframes' / 'trayectoria': lista de puntos {'t': 0..1 (o 'frame'), 'posicion': [x,y,z], 'rotacion': [rx,ry,rz]}
    - 'posicion_inicial' (o 'posicion') -> 'posicion_final', con 'altura_arco', 'frame_inicio_mov',
      'rotacion' / 'rotacion_inicial' / 'rotacion_final' (o giro de rodadura automático).
    """
    if pelota_obj is None or not isinstance(cfg_pelota, dict):
        return

    radio = float(pelota_obj.get("radio", 0.17))
    total_frames = max(1, frame_fin - frame_inicio)

    trayectoria = cfg_pelota.get("keyframes") or cfg_pelota.get("trayectoria")
    if isinstance(trayectoria, list) and trayectoria:
        pos_prev = None
        rot_acum = Vector((0.0, 0.0, 0.0))
        for idx_k, nodo in enumerate(trayectoria):
            if "frame" in nodo:
                f_k = max(frame_inicio, min(frame_fin, int(nodo["frame"])))
            else:
                t_norm = float(nodo.get("t", idx_k / float(max(1, len(trayectoria) - 1))))
                f_k = int(round(frame_inicio + t_norm * total_frames))

            p_raw = nodo.get("posicion", [0.0, 0.35, radio])
            pos_v = Vector((float(p_raw[0]), float(p_raw[1]), max(radio, float(p_raw[2]))))
            pelota_obj.location = pos_v
            pelota_obj.keyframe_insert(data_path="location", frame=f_k)

            if "rotacion" in nodo:
                r_raw = nodo["rotacion"]
                pelota_obj.rotation_euler = (
                    math.radians(float(r_raw[0])),
                    math.radians(float(r_raw[1])),
                    math.radians(float(r_raw[2])),
                )
            elif pos_prev is not None:
                despl = pos_v - pos_prev
                dist_xy = math.hypot(despl.x, despl.y)
                if dist_xy > 1e-4:
                    giro = dist_xy / radio
                    rot_acum.x -= (despl.y / dist_xy) * giro
                    rot_acum.y += (despl.x / dist_xy) * giro
                pelota_obj.rotation_euler = (rot_acum.x, rot_acum.y, rot_acum.z)
            pelota_obj.keyframe_insert(data_path="rotation_euler", frame=f_k)
            pos_prev = pos_v
        return

    pos_ini_raw = cfg_pelota.get("posicion_inicial") or cfg_pelota.get("posicion") or [0.0, 0.35, radio]
    pos_ini = Vector((float(pos_ini_raw[0]), float(pos_ini_raw[1]), max(radio, float(pos_ini_raw[2]))))

    if "posicion_final" not in cfg_pelota:
        pelota_obj.location = pos_ini
        if "rotacion" in cfg_pelota:
            r = cfg_pelota["rotacion"]
            pelota_obj.rotation_euler = (
                math.radians(float(r[0])),
                math.radians(float(r[1])),
                math.radians(float(r[2])),
            )
        return

    pos_fin_raw = cfg_pelota["posicion_final"]
    pos_fin = Vector((float(pos_fin_raw[0]), float(pos_fin_raw[1]), max(radio, float(pos_fin_raw[2]))))
    altura_arco = float(cfg_pelota.get("altura_arco", 0.0))
    f_arranque = int(cfg_pelota.get("frame_disparo", frame_inicio))
    f_arranque = max(frame_inicio, min(frame_fin - 1, f_arranque))

    rot_ini_deg = cfg_pelota.get("rotacion_inicial") or cfg_pelota.get("rotacion") or [0.0, 0.0, 0.0]
    rot_ini = Vector((
        math.radians(float(rot_ini_deg[0])),
        math.radians(float(rot_ini_deg[1])),
        math.radians(float(rot_ini_deg[2])),
    ))

    if "rotacion_final" in cfg_pelota:
        rf = cfg_pelota["rotacion_final"]
        rot_fin = Vector((
            math.radians(float(rf[0])),
            math.radians(float(rf[1])),
            math.radians(float(rf[2])),
        ))
    else:
        despl = pos_fin - pos_ini
        dist_xy = math.hypot(despl.x, despl.y)
        giro_total = dist_xy / radio if dist_xy > 1e-4 else 0.0
        eje_x = -(despl.y / dist_xy) if dist_xy > 1e-4 else 1.0
        eje_y = (despl.x / dist_xy) if dist_xy > 1e-4 else 0.0
        rot_fin = Vector((
            rot_ini.x + eje_x * giro_total,
            rot_ini.y + eje_y * giro_total,
            rot_ini.z + giro_total * 0.25,
        ))

    for f in range(frame_inicio, frame_fin + 1, 2):
        if f <= f_arranque:
            u = 0.0
        else:
            u = (f - f_arranque) / float(max(1, frame_fin - f_arranque))
        u_suave = 1.0 - (1.0 - u) ** 1.65  # desaceleración realista del disparo
        pos_actual = pos_ini.lerp(pos_fin, u_suave)
        if altura_arco > 0.0 and u > 0.0:
            pos_actual.z += altura_arco * (4.0 * u * (1.0 - u))

        rot_actual = rot_ini.lerp(rot_fin, u_suave)
        pelota_obj.location = pos_actual
        pelota_obj.rotation_euler = (rot_actual.x, rot_actual.y, rot_actual.z)
        pelota_obj.keyframe_insert(data_path="location", frame=f)
        pelota_obj.keyframe_insert(data_path="rotation_euler", frame=f)


PUNTOS_VECINOS_POR_ESCENARIO_DEFECTO = {
    "pueblo": [
        {"nombre": "vecino_plaza_1", "posicion": [-4.20, 0.25, 0.0], "rotacion_z": -55.0, "accion": "mirar_lados", "emocion": "sorprendido", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#F4C99E", "mat_camiseta": "#EC4899", "mat_pantalon": "#1E3A8A", "mat_pelo": "#7C2D12"}},
        {"nombre": "vecino_plaza_2", "posicion": [4.35, 0.45, 0.0], "rotacion_z": 55.0, "accion": "hablar", "emocion": "feliz", "pelo": False, "accesorio": "gorra", "materiales": {"mat_piel": "#E0AC69", "mat_camiseta": "#0EA5E9", "mat_pantalon": "#334155", "mat_accesorio": "#F59E0B"}},
        {"nombre": "vecino_plaza_3", "posicion": [-2.95, 2.35, 0.0], "rotacion_z": -25.0, "accion": "saludar", "emocion": "feliz", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#F1C27D", "mat_camiseta": "#10B981", "mat_pantalon": "#1F2937", "mat_pelo": "#111827"}},
        {"nombre": "vecino_plaza_4", "posicion": [3.10, 2.45, 0.0], "rotacion_z": 30.0, "accion": "gesticular", "emocion": "sorprendido", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#FFDBAC", "mat_camiseta": "#8B5CF6", "mat_pantalon": "#0F172A", "mat_pelo": "#B45309"}},
        {"nombre": "vecino_plaza_5", "posicion": [-5.40, 1.95, 0.0], "rotacion_z": -65.0, "accion": "caminar", "emocion": "neutral", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#D2996C", "mat_camiseta": "#F97316", "mat_pantalon": "#1E293B", "mat_pelo": "#292524"}},
        {"nombre": "vecino_plaza_6", "posicion": [5.35, 1.85, 0.0], "rotacion_z": 65.0, "accion": "cruzar_brazos", "emocion": "neutral", "pelo": False, "accesorio": "gorra", "materiales": {"mat_piel": "#F4C99E", "mat_camiseta": "#EAB308", "mat_pantalon": "#1E3A8A", "mat_accesorio": "#DC2626"}},
    ],
    "parque": [
        {"nombre": "vecino_parque_1", "posicion": [-2.75, 0.95, 0.0], "rotacion_z": -60.0, "accion": "hablar", "emocion": "feliz", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#F4C99E", "mat_camiseta": "#EC4899", "mat_pantalon": "#1E3A8A", "mat_pelo": "#7C2D12"}},
        {"nombre": "vecino_parque_2", "posicion": [2.75, 1.05, 0.0], "rotacion_z": 60.0, "accion": "mirar_lados", "emocion": "sorprendido", "pelo": False, "accesorio": "gorra", "materiales": {"mat_piel": "#E0AC69", "mat_camiseta": "#0EA5E9", "mat_pantalon": "#334155", "mat_accesorio": "#F59E0B"}},
        {"nombre": "vecino_parque_3", "posicion": [-2.95, 3.30, 0.0], "rotacion_z": -35.0, "accion": "saludar", "emocion": "feliz", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#F1C27D", "mat_camiseta": "#10B981", "mat_pantalon": "#1F2937", "mat_pelo": "#111827"}},
        {"nombre": "vecino_parque_4", "posicion": [2.85, 3.45, 0.0], "rotacion_z": 35.0, "accion": "gesticular", "emocion": "sorprendido", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#FFDBAC", "mat_camiseta": "#8B5CF6", "mat_pantalon": "#0F172A", "mat_pelo": "#B45309"}},
        {"nombre": "vecino_parque_5", "posicion": [-1.85, -2.40, 0.0], "rotacion_z": -25.0, "accion": "caminar", "emocion": "neutral", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#D2996C", "mat_camiseta": "#F97316", "mat_pantalon": "#1E293B", "mat_pelo": "#292524"}},
        {"nombre": "vecino_parque_6", "posicion": [2.10, 6.95, 0.0], "rotacion_z": 15.0, "accion": "celebrar", "emocion": "feliz", "pelo": False, "accesorio": "gorra", "materiales": {"mat_piel": "#F4C99E", "mat_camiseta": "#EAB308", "mat_pantalon": "#1E3A8A", "mat_accesorio": "#DC2626"}},
    ],
    "playa": [
        {"nombre": "banista_1", "posicion": [2.45, 1.55, 0.0], "rotacion_z": 45.0, "accion": "saludar", "emocion": "feliz", "pelo": True, "accesorio": "gafas", "materiales": {"mat_piel": "#F4C99E", "mat_camiseta": "#EC4899", "mat_pantalon": "#1E3A8A", "mat_pelo": "#7C2D12", "mat_accesorio": "#111827"}},
        {"nombre": "banista_2", "posicion": [-2.35, -0.45, 0.0], "rotacion_z": -50.0, "accion": "hablar", "emocion": "feliz", "pelo": False, "accesorio": "gorra", "materiales": {"mat_piel": "#E0AC69", "mat_camiseta": "#0EA5E9", "mat_pantalon": "#334155", "mat_accesorio": "#F59E0B"}},
        {"nombre": "banista_3", "posicion": [2.75, 3.65, 0.0], "rotacion_z": 25.0, "accion": "mirar_lados", "emocion": "sorprendido", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#F1C27D", "mat_camiseta": "#10B981", "mat_pantalon": "#1F2937", "mat_pelo": "#111827"}},
        {"nombre": "banista_4", "posicion": [-1.25, 3.85, 0.0], "rotacion_z": -20.0, "accion": "celebrar", "emocion": "feliz", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#FFDBAC", "mat_camiseta": "#8B5CF6", "mat_pantalon": "#0F172A", "mat_pelo": "#B45309"}},
        {"nombre": "banista_5", "posicion": [3.55, -1.35, 0.0], "rotacion_z": 60.0, "accion": "caminar", "emocion": "neutral", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#D2996C", "mat_camiseta": "#F97316", "mat_pantalon": "#1E293B", "mat_pelo": "#292524"}},
        {"nombre": "banista_6", "posicion": [4.35, 2.75, 0.0], "rotacion_z": 40.0, "accion": "gesticular", "emocion": "sorprendido", "pelo": False, "accesorio": "gorra", "materiales": {"mat_piel": "#F4C99E", "mat_camiseta": "#EAB308", "mat_pantalon": "#1E3A8A", "mat_accesorio": "#DC2626"}},
    ],
    "campo_futbol": [
        {"nombre": "hincha_1", "posicion": [-2.95, 0.45, 0.0], "rotacion_z": -80.0, "accion": "celebrar", "emocion": "feliz", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#F4C99E", "mat_camiseta": "#EC4899", "mat_pantalon": "#1E3A8A", "mat_pelo": "#7C2D12"}},
        {"nombre": "hincha_2", "posicion": [-2.95, 2.45, 0.0], "rotacion_z": -80.0, "accion": "gesticular", "emocion": "sorprendido", "pelo": False, "accesorio": "gorra", "materiales": {"mat_piel": "#E0AC69", "mat_camiseta": "#0EA5E9", "mat_pantalon": "#334155", "mat_accesorio": "#F59E0B"}},
        {"nombre": "hincha_3", "posicion": [2.85, 0.85, 0.0], "rotacion_z": 80.0, "accion": "saludar", "emocion": "feliz", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#F1C27D", "mat_camiseta": "#10B981", "mat_pantalon": "#1F2937", "mat_pelo": "#111827"}},
        {"nombre": "hincha_4", "posicion": [2.85, 3.15, 0.0], "rotacion_z": 80.0, "accion": "celebrar", "emocion": "sorprendido", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#FFDBAC", "mat_camiseta": "#8B5CF6", "mat_pantalon": "#0F172A", "mat_pelo": "#B45309"}},
        {"nombre": "hincha_5", "posicion": [-2.85, 4.55, 0.0], "rotacion_z": -75.0, "accion": "mirar_lados", "emocion": "sorprendido", "pelo": True, "accesorio": None, "materiales": {"mat_piel": "#D2996C", "mat_camiseta": "#F97316", "mat_pantalon": "#1E293B", "mat_pelo": "#292524"}},
        {"nombre": "hincha_6", "posicion": [2.75, 5.15, 0.0], "rotacion_z": 75.0, "accion": "hablar", "emocion": "feliz", "pelo": False, "accesorio": "gorra", "materiales": {"mat_piel": "#F4C99E", "mat_camiseta": "#EAB308", "mat_pantalon": "#1E3A8A", "mat_accesorio": "#DC2626"}},
    ],
}


def resolver_vecinos_escena(escena_cfg, info_escenario, esc_canonico="pueblo"):
    from assets.vecinos import planificar_vecinos
    plantillas = (info_escenario.get("puntos_vecinos")
                  or PUNTOS_VECINOS_POR_ESCENARIO_DEFECTO.get(esc_canonico) or [])
    alto = es_plano_alto(escena_cfg.get("tipo_plano")) or bool(escena_cfg.get("_plano_alto_unico"))
    return planificar_vecinos(escena_cfg, info_escenario, esc_canonico, plantillas, alto)


def _inicio_reaccion(evento, escena, inicio, fin, fps, indice):
    if not evento:
        return inicio
    marca = fotograma(evento, escena, inicio, fin, fps)
    return min(fin, marca + round(fps*(.045 + .035*(indice%4))))


def orientar_testigos(instancias, objetivos, inicio, fin, fps):
    """Seguir el foco ya animado, incluso si se eleva o cambia de lugar."""
    miradas = []
    for _, cfg, partes in instancias:
        info = objetivos.get(cfg.get("_mirar_evento"))
        if not info:
            continue
        blanco = info["partes"]["cabeza"] if info.get("partes") else info["objeto"]
        if blanco != partes["cabeza"]:
            miradas.append((partes["root"], partes["cabeza"], blanco))
    if not miradas:
        return
    escena = bpy.context.scene
    previo = {}
    paso = math.radians(155)/fps
    for f in range(inicio, fin+1):
        escena.frame_set(f)
        for raiz, cabeza, blanco in miradas:
            centro = blanco.matrix_world.translation
            if "max_local" in blanco and "min_local" in blanco:
                centro = blanco.matrix_world @ ((Vector(blanco["max_local"])+Vector(blanco["min_local"]))* .5)
            delta = centro - cabeza.matrix_world.translation
            rumbo, inclinacion = previo.get(raiz, (raiz.rotation_euler.z, 0.))
            distancia = max(.25, delta.xy.length)
            deseado = math.atan2(delta.x, -delta.y)
            giro = (deseado-rumbo+math.pi) % math.tau - math.pi
            rumbo += max(-paso, min(paso, giro))
            objetivo = max(-.36, min(.36, -math.atan2(delta.z, distancia)))
            inclinacion += max(-paso/2, min(paso/2, objetivo-inclinacion))
            previo[raiz] = rumbo, inclinacion
            raiz.rotation_euler.z = rumbo
            raiz.keyframe_insert(data_path="rotation_euler", index=2, frame=f)
            cabeza.rotation_euler.x += inclinacion
            cabeza.keyframe_insert(data_path="rotation_euler", index=0, frame=f)
    suavizar_curvas([o for raiz, cabeza, _ in miradas for o in (raiz, cabeza)], inicio, fin)
    escena.frame_set(inicio)


def planificar_desplazamientos(instancias, objetivos, escenario, info, duracion, fps, principales, gestos=None):
    """Reserva segmentos completos antes de hornear las poses y el apoyo vertical."""
    from assets.escenarios.metadatos import LIMITES_SUELO_POR_ESCENARIO

    xmin, xmax, ymin, ymax = LIMITES_SUELO_POR_ESCENARIO[escenario]
    origenes = {i: partes["root"].location.xy.copy() for i, _, partes in instancias}
    reservas = []
    for entidad in objetivos.values():
        if entidad["tipo"] == "mascota":
            reservas.append(entidad["partes"]["root"].location.xy.copy())
        elif entidad["tipo"] == "objeto" and not entidad["objeto"].parent:
            reservas.append(entidad["objeto"].location.xy.copy())
    destinos = {}
    for i, cfg, partes in instancias:
        root = partes["root"]
        nombre = normalizar_animacion(cfg.get("animacion") or cfg.get("accion"))
        ficha = gestos.datos(nombre) if gestos else None
        avance = distancia_animacion(nombre, duracion, fps, root.scale.x, ficha)
        if not avance:
            continue
        cfg["animacion"] = nombre
        origen = origenes[i]
        destino, _ = _resolver_destino_personaje(cfg, escenario, objetivos, root.location)
        rumbo = root.rotation_euler.z + (math.pi if avance < 0 else 0)
        largo = abs(avance)
        if destino is not None and (destino.xy-origen).length > .1:
            delta = destino.xy-origen
            rumbo = math.atan2(delta.x, -delta.y)
            largo = min(delta.length, largo)
        otros = [p for j, p in origenes.items() if i != j] + reservas
        distancias = [(q, min(1.65, (origen-q).length)) for q in otros]
        pasos = max(1, math.ceil(largo/.2))
        # Si el origen ya roza un obstáculo, permitir alejarse de él.
        cajas = [(a-.55, b+.55, c-.55, d+.55) for a,b,c,d in info.get("obstaculos_2d", ())
                 if not (a-.55 < origen.x < b+.55 and c-.55 < origen.y < d+.55)]
        rutas = []
        for grados in (0, 30, -30, 60, -60, 90, -90, 120, -120, 150, -150, 180):
            angulo = rumbo + math.radians(grados)
            paso = Vector((math.sin(angulo), -math.cos(angulo))) * (largo/pasos)
            tramo = []
            for n in range(1, pasos+1):
                punto = origen + paso*n
                x, y = punto
                if not (xmin <= x <= xmax and ymin <= y <= ymax):
                    break
                if any(a < x < b and c < y < d for a,b,c,d in cajas):
                    break
                if any((punto-q).length < minimo for q, minimo in distancias):
                    break
                if i > principales and any(y < q.y and abs(x-q.x) < min(1.5, abs(origen.x-q.x))
                                            for j,q in origenes.items() if j <= principales):
                    break
                tramo.append(punto)
            if tramo:
                rutas.append((len(tramo)/pasos - abs(grados)/720, tramo))
                if len(tramo) == pasos:
                    break
        if not rutas:
            if ficha or escenario == PLANTA_MODULAR or info.get("respaldo_modular"):
                print(f"[Animaciones] Sin espacio para {nombre}. Se ejecutará en el sitio.")
                destinos[i] = origen
                continue
            raise ValueError(f"No hay recorrido libre para {cfg.get('nombre', i)} en {escenario}")
        _, ruta = max(rutas, key=lambda r: r[0])
        destinos[i] = ruta[-1]
        reservas.extend(ruta)
    return destinos


def personalizar_reparto(personajes):
    camisetas = ("#C24150", "#278477", "#477AC1", "#E0AA36", "#8556A0", "#D76D3F", "#57905F", "#DB799A")
    pantalones = ("#233650", "#514039", "#444955", "#364D41", "#615466", "#967956")
    estilos = ("flequillo", "coleta", "afro", "largo_recto", "rizado")
    usados = set()
    for i, p in enumerate(personajes):
        semilla = _hash_estable(p.get("nombre") or p.get("rol") or i)
        mats = dict(p.get("materiales") or p.get("colores") or {})
        camisa = mats.get("mat_camiseta", mats.get("camiseta", camisetas[semilla % len(camisetas)]))
        pantalon = mats.get("mat_pantalon", mats.get("pantalon", pantalones[semilla % len(pantalones)]))
        for intento in range(len(camisetas) * len(pantalones) + 1):
            clave = (parsear_color(camisa), parsear_color(pantalon))
            if clave not in usados:
                usados.add(clave)
                break
            k = semilla + intento
            camisa = camisetas[k % len(camisetas)]
            pantalon = pantalones[(k // len(camisetas)) % len(pantalones)]
        p["materiales"] = dict(mats, mat_camiseta=camisa, mat_pantalon=pantalon)
        if p.get("pelo", p.get("usar_pelo", True)) is not False and p.get("pelo") not in (*estilos, "calvo_viejo"):
            p["pelo"] = estilos[semilla % len(estilos)]
            p["color_pelo"] = tuple(COLORES_PELO)[semilla % len(COLORES_PELO)]


# ---------------------------------------------------------------------------
# Iluminación, Cámara y Configuración EEVEE + AgX 1080x1920
# ---------------------------------------------------------------------------

def configurar_iluminacion(modo="exterior", receta=None):
    """
    Iluminación cuidada de 3 puntos adaptada al tipo de ambiente:
    - 'exterior': sol cálido vibrante + relleno celeste + contraluz dorado.
    - 'interior': luz interior cálida y acogedora (tienda, colegio).
    - 'dormitorio': ambiente cálido íntimo con contraste nocturno azulado.
    - 'hospital': luz clínica blanca/azulada suave y limpia.
    """
    col_luces = bpy.data.collections.new("Iluminacion")
    bpy.context.scene.collection.children.link(col_luces)

    es_interior = modo in ("interior", "dormitorio", "hospital")

    if modo == "dormitorio":
        sun_energy = 2.15
        sun_color = (1.0, 0.92, 0.80)
        fill_energy = 250.0
        fill_color = (1.0, 0.90, 0.74)
        rim_energy = 155.0
        rim_color = (0.55, 0.78, 1.0)
    elif modo == "hospital":
        sun_energy = 1.95
        sun_color = (0.94, 0.98, 1.0)
        fill_energy = 235.0
        fill_color = (0.85, 0.95, 1.0)
        rim_energy = 155.0
        rim_color = (0.78, 0.92, 1.0)
    elif es_interior:
        sun_energy = 2.35
        sun_color = (1.0, 0.94, 0.83)
        fill_energy = 245.0
        fill_color = (1.0, 0.95, 0.86)
        rim_energy = 140.0
        rim_color = (0.85, 0.95, 1.0)
    else:
        sun_energy = 3.45
        sun_color = (1.0, 0.94, 0.83)
        fill_energy = 230.0
        fill_color = (0.76, 0.90, 1.0)
        rim_energy = 175.0
        rim_color = (1.0, 0.93, 0.78)

    inclinacion = 50.0 if not es_interior else 56.0
    if receta:
        momento = receta["momento_dia"]
        sun_energy = receta["iluminacion"]["intensidad"]
        sun_color = parsear_color(receta["iluminacion"]["color"])[:3]
        inclinacion = {"dia": 32, "atardecer": 55, "noche": 28}[momento]
        if momento == "noche":
            fill_energy, fill_color = 370, (1, .68, .47)
            rim_energy, rim_color = 320, (.36, .55, 1)
            if receta.get("ambiente") in ("bosque", "mistico"):
                # Sin farolas urbanas, conservar la lectura de las caras en entornos mágicos.
                fill_energy, fill_color = 760, (1, .84, .74)
                rim_energy, rim_color = 720, (.45, .68, 1)
        elif momento == "atardecer":
            fill_energy, fill_color = 310, (1, .85, .72)
            rim_energy, rim_color = 370, (1, .48, .19)

    es_ci_luz = os.environ.get("GITHUB_ACTIONS") == "true"
    sun_data = bpy.data.lights.new(name="Sol_Principal", type="SUN")
    sun_data.energy = sun_energy
    sun_data.color = sun_color
    sun_data.use_shadow = True
    if hasattr(sun_data, "angle"):
        # Con las muestras ligeras de Actions una penumbra muy grande genera ruido.
        sun_data.angle = math.radians(3.2 if receta else (11.0 if es_interior else 8.5))
    if hasattr(sun_data, "shadow_filter_radius"):
        sun_data.shadow_filter_radius = 1.25
    if hasattr(sun_data, "shadow_cascade_max_distance"):
        sun_data.shadow_cascade_max_distance = 26.0 if es_ci_luz else 45.0

    sun_obj = bpy.data.objects.new("Sol_Principal", sun_data)
    sun_obj.location = (4.5, -5.5, 9.0)
    sun_obj.rotation_euler = (
        math.radians(inclinacion),
        math.radians(14.0),
        math.radians(30.0),
    )
    col_luces.objects.link(sun_obj)

    fill_data = bpy.data.lights.new(name="Luz_Relleno", type="AREA")
    fill_data.energy = fill_energy
    fill_data.color = fill_color
    fill_data.size = 8.5
    fill_data.use_shadow = not es_ci_luz
    fill_obj = bpy.data.objects.new("Luz_Relleno", fill_data)
    fill_obj.location = (-4.0, -5.6, 3.8)
    fill_obj.rotation_euler = (math.radians(64.0), 0.0, math.radians(-30.0))
    col_luces.objects.link(fill_obj)

    rim_data = bpy.data.lights.new(name="Luz_Contraluz", type="AREA")
    rim_data.energy = rim_energy
    rim_data.color = rim_color
    rim_data.size = 6.5
    rim_data.use_shadow = False
    rim_obj = bpy.data.objects.new("Luz_Contraluz", rim_data)
    rim_obj.location = (1.0, 3.6 if es_interior else 4.5, 4.2 if es_interior else 4.8)
    rim_obj.rotation_euler = (math.radians(-125.0), 0.0, 0.0)
    col_luces.objects.link(rim_obj)


# ---------------------------------------------------------------------------
# Sistema de cámaras dinámicas por escenario (4 presets + Track To + zoom)
# ---------------------------------------------------------------------------

# Cada escenario define sus 4 presets obligatorios:
#   "general"      : plano abierto mostrando arquitectura/entorno completo
#   "medio"        : plano de conversación (por defecto)
#   "primer_plano" : reacción enfocada a la cara / expresiones
#   "espalda"      : sobre el hombro / contrapicado dramático de tensión
PRESETS_CAMARA_POR_ESCENARIO = {
    "pueblo": {
        "limites": None,
        "general": {"offset": (0.45, -8.4, 1.66), "lens": 25.5, "z_mirada": 1.50},
        "medio": {"offset": (-0.25, -5.6, 1.54), "lens": 34.0, "z_mirada": 1.54},
        "primer_plano": {"dist_cara": 2.35, "z_extra": 0.02, "lens": 48.0},
        "espalda": {"offset": (0.78, -3.05, 0.92), "lens": 31.5, "z_mirada": 1.66},
    },
    "tienda": {
        "limites": {"x": (-2.65, 3.65), "y_min": -7.40, "y_max": 1.55, "z_max": 3.90},
        "general": {"offset": (-0.20, -6.65, 1.62), "lens": 25.0, "z_mirada": 1.50},
        "medio": {"offset": (0.22, -5.35, 1.52), "lens": 33.0, "z_mirada": 1.54},
        "primer_plano": {"dist_cara": 2.28, "z_extra": 0.02, "lens": 48.0},
        "espalda": {"offset": (-0.88, -2.95, 0.88), "lens": 31.5, "z_mirada": 1.64},
    },
    "dormitorio": {
        "limites": {"x": (-2.15, 2.35), "y_min": -6.75, "y_max": 1.95, "z_max": 3.75},
        "general": {"offset": (0.15, -6.10, 1.58), "lens": 24.0, "z_mirada": 1.46},
        "medio": {"offset": (-0.18, -4.90, 1.48), "lens": 33.0, "z_mirada": 1.50},
        "primer_plano": {"dist_cara": 2.24, "z_extra": 0.02, "lens": 47.0},
        "espalda": {"offset": (0.82, -2.80, 0.86), "lens": 31.5, "z_mirada": 1.62},
    },
    "colegio": {
        "limites": {"x": (-2.62, 2.75), "y_min": -7.35, "y_max": 2.35, "z_max": 3.85},
        "general": {"offset": (-0.25, -6.75, 1.64), "lens": 25.0, "z_mirada": 1.50},
        "medio": {"offset": (0.20, -5.10, 1.54), "lens": 33.5, "z_mirada": 1.54},
        "primer_plano": {"dist_cara": 2.28, "z_extra": 0.02, "lens": 48.0},
        "espalda": {"offset": (-0.80, -2.90, 0.90), "lens": 32.0, "z_mirada": 1.66},
    },
    "parque": {
        "limites": None,
        "general": {"offset": (-0.55, -8.5, 1.66), "lens": 25.5, "z_mirada": 1.46},
        "medio": {"offset": (0.30, -5.55, 1.52), "lens": 34.0, "z_mirada": 1.48},
        "primer_plano": {"dist_cara": 2.32, "z_extra": 0.02, "lens": 48.0},
        "espalda": {"offset": (0.80, -3.00, 0.88), "lens": 31.5, "z_mirada": 1.62},
    },
    "hospital": {
        "limites": {"x": (-2.45, 2.55), "y_min": -6.95, "y_max": 2.15, "z_max": 3.80},
        "general": {"offset": (0.18, -6.45, 1.60), "lens": 24.5, "z_mirada": 1.46},
        "medio": {"offset": (0.22, -5.35, 1.52), "lens": 31.0, "z_mirada": 1.50},
        "primer_plano": {"dist_cara": 2.24, "z_extra": 0.02, "lens": 47.0},
        "espalda": {"offset": (-0.82, -2.85, 0.88), "lens": 31.5, "z_mirada": 1.64},
    },
    "campo_futbol": {
        "limites": None,
        "general": {"offset": (2.20, -8.8, 1.72), "lens": 25.0, "z_mirada": 1.38},
        "medio": {"offset": (-0.35, -5.75, 1.52), "lens": 34.0, "z_mirada": 1.40},
        "primer_plano": {"dist_cara": 2.36, "z_extra": 0.02, "lens": 48.0},
        "espalda": {"offset": (0.75, -3.15, 0.94), "lens": 31.5, "z_mirada": 1.52},
    },
    "gran_calle": {
        "limites": None,
        "general": {"offset": (0.45, -9.2, 1.70), "lens": 25.0, "z_mirada": 1.56},
        "medio": {"offset": (-0.32, -5.75, 1.56), "lens": 33.5, "z_mirada": 1.54},
        "primer_plano": {"dist_cara": 2.36, "z_extra": 0.02, "lens": 48.0},
        "espalda": {"offset": (0.82, -3.10, 0.90), "lens": 31.5, "z_mirada": 1.66},
    },
    "banco": {
        "limites": {"x": (-4.35, 4.35), "y_min": -7.85, "y_max": 8.65, "z_max": 5.65},
        "general": {"offset": (-0.35, -7.2, 1.68), "lens": 24.5, "z_mirada": 1.54},
        "medio": {"offset": (0.28, -5.45, 1.56), "lens": 33.0, "z_mirada": 1.54},
        "primer_plano": {"dist_cara": 2.30, "z_extra": 0.02, "lens": 48.0},
        "espalda": {"offset": (0.82, -2.95, 0.90), "lens": 31.5, "z_mirada": 1.66},
    },
    "prision": {
        "limites": {"x": (-3.15, 4.15), "y_min": -7.55, "y_max": 12.50, "z_max": 5.45},
        "general": {"offset": (0.30, -6.9, 1.66), "lens": 24.5, "z_mirada": 1.52},
        "medio": {"offset": (-0.25, -5.25, 1.54), "lens": 33.0, "z_mirada": 1.52},
        "primer_plano": {"dist_cara": 2.28, "z_extra": 0.02, "lens": 48.0},
        "espalda": {"offset": (0.78, -2.90, 0.88), "lens": 31.5, "z_mirada": 1.64},
    },
    "playa": {
        "limites": None,
        "general": {"offset": (0.55, -8.4, 1.66), "lens": 25.0, "z_mirada": 1.46},
        "medio": {"offset": (-0.28, -5.65, 1.52), "lens": 34.0, "z_mirada": 1.48},
        "primer_plano": {"dist_cara": 2.34, "z_extra": 0.02, "lens": 48.0},
        "espalda": {"offset": (0.80, -3.05, 0.90), "lens": 31.5, "z_mirada": 1.62},
    },
    "mansion": {
        "limites": {"x": (-5.80, 5.80), "y_min": -7.85, "y_max": 8.65, "z_max": 6.45},
        "general": {"offset": (-0.35, -7.3, 1.70), "lens": 24.5, "z_mirada": 1.60},
        "medio": {"offset": (0.30, -5.45, 1.56), "lens": 33.0, "z_mirada": 1.54},
        "primer_plano": {"dist_cara": 2.30, "z_extra": 0.02, "lens": 48.0},
        "espalda": {"offset": (-0.84, -2.95, 0.90), "lens": 31.5, "z_mirada": 1.66},
    },
}


def obtener_puntos_vista_por_escenario():
    """Devuelve el registro completo de puntos de vista precalculados de los 12 escenarios."""
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    if dir_proyecto not in sys.path:
        sys.path.insert(0, dir_proyecto)
    from assets.escenarios import CAMARAS_ESCENARIOS_MODULARES

    registro = {
        "pueblo": CAMARAS_PUEBLO,
        "tienda": CAMARAS_TIENDA,
    }
    registro.update(CAMARAS_ESCENARIOS_MODULARES)
    return registro


def normalizar_preset_camara(nombre_camara):
    """Normaliza los 4 presets dinámicos clásicos ('general', 'medio', 'primer_plano', 'espalda')."""
    raw = (nombre_camara or "medio").strip().lower()
    alias = {
        "plano_general": "general",
        "abierto": "general",
        "general": "general",
        "plano_medio": "medio",
        "conversacion": "medio",
        "medio": "medio",
        "primer_plano": "primer_plano",
        "close_up": "primer_plano",
        "cara": "primer_plano",
        "espalda": "espalda",
        "contrapicado": "espalda",
        "tension": "espalda",
    }
    return alias.get(raw, "medio")


def _resolver_modo_camara(nombre_camara, camaras_esc):
    """
    Determina si 'nombre_camara' corresponde a un punto de vista precalculado del escenario
    o a uno de los 4 presets dinámicos relativos al personaje.
    Devuelve ('punto_vista', dict_punto_vista) o ('preset', nombre_preset).
    """
    raw = (nombre_camara or "medio").strip().lower()
    camaras_esc = camaras_esc or {}

    if raw in camaras_esc:
        return "punto_vista", camaras_esc[raw]

    # Presets dinámicos relativos al personaje tienen prioridad si se piden por su nombre clásico
    presets_clasicos = {
        "general": "general",
        "abierto": "general",
        "medio": "medio",
        "plano_medio": "medio",
        "conversacion": "medio",
        "primer_plano": "primer_plano",
        "close_up": "primer_plano",
        "cara": "primer_plano",
        "espalda": "espalda",
        "contrapicado": "espalda",
        "tension": "espalda",
    }
    if raw in presets_clasicos:
        return "preset", presets_clasicos[raw]

    alias_puntos_vista = {
        "angulo_alto": "esquina_alta",
        "cenital": "esquina_alta",
        "alta": "esquina_alta",
        "angulo_bajo": "lateral_bajo",
        "bajo": "lateral_bajo",
        "lateral": "lateral_bajo",
        "inverso": "contraplano",
        "reverso": "contraplano",
        "puerta": "entrada",
        "mostrador": "frontal_mostrador",
        "frontal_mostrador": "frontal_mostrador",
    }
    candidato = alias_puntos_vista.get(raw, raw)
    if candidato in camaras_esc:
        return "punto_vista", camaras_esc[candidato]

    # Si piden 'frontal_mostrador' en un escenario cuyo hito central tiene nombre propio
    if candidato == "frontal_mostrador":
        for alternativo in ("fuente", "chiringuito", "cama", "camilla", "salon_sofa", "pizarra", "porteria", "acera", "paso_cebra"):
            if alternativo in camaras_esc:
                return "punto_vista", camaras_esc[alternativo]

    if "plano_general" in camaras_esc and raw in ("panoramica", "establecimiento"):
        return "punto_vista", camaras_esc["plano_general"]

    return "preset", "medio"


def _aplicar_limites_sala(pos_vec, limites):
    if not limites:
        return pos_vec
    x = max(limites["x"][0], min(limites["x"][1], pos_vec.x))
    y = pos_vec.y
    if "y_min" in limites:
        y = max(limites["y_min"], y)
    if "y_max" in limites:
        y = min(limites["y_max"], y)
    z = max(0.35, min(limites["z_max"], pos_vec.z))
    return Vector((x, y, z))


def _obtener_fcurves_animdata(anim_data):
    """Obtiene todas las F-Curves tanto en Blender 4.x como en Slotted Actions de Blender 5.x."""
    if anim_data is None or anim_data.action is None:
        return []
    action = anim_data.action
    if hasattr(action, "fcurves") and len(action.fcurves) > 0:
        return list(action.fcurves)
    curvas = []
    if hasattr(action, "layers"):
        for layer in action.layers:
            for strip in getattr(layer, "strips", ()):
                for bag in getattr(strip, "channelbags", ()):
                    curvas.extend(getattr(bag, "fcurves", ()))
    return curvas


def _forzar_cortes_constantes(objetos_animados, frames_previos_corte):
    """Asegura interpolación CONSTANT en el frame inmediatamente anterior a cada corte limpio."""
    if not frames_previos_corte:
        return
    objetivos_f = set(int(f) for f in frames_previos_corte)
    for datablock in objetos_animados:
        if datablock is None:
            continue
        for fcurve in _obtener_fcurves_animdata(getattr(datablock, "animation_data", None)):
            for kp in fcurve.keyframe_points:
                if int(round(kp.co.x)) in objetivos_f:
                    kp.interpolation = "CONSTANT"


def _evaluar_entidad_foco(info_foco, es_primer_plano=False):
    """Devuelve (pos_base_suelo, pos_mirada_mundo, rot_z_rad, escala_media) en el frame actual."""
    if info_foco is None:
        return None
    tipo = info_foco["tipo"]
    if tipo == "objeto":
        obj = info_foco["objeto"]
        p = obj.matrix_world.translation.copy()
        return p, p, 0.0, 1.0
    if tipo == "mascota":
        partes_m = info_foco["partes"]
        root_m = partes_m["root"]
        p_base = root_m.matrix_world.translation.copy()
        rot_z = root_m.rotation_euler.z
        esc = (root_m.scale.x + root_m.scale.y + root_m.scale.z) / 3.0
        if es_primer_plano and "cabeza" in partes_m:
            p_mirada = partes_m["cabeza"].matrix_world @ Vector((0.0, -0.12, 0.17))
        else:
            ancla = partes_m.get("cuerpo", root_m)
            p_mirada = ancla.matrix_world @ Vector((0.0, -0.14, 0.16))
        return p_base, p_mirada, rot_z, esc

    partes_p = info_foco["partes"]
    root_p = partes_p["root"]
    p_base = root_p.matrix_world.translation.copy()
    rot_z = root_p.rotation_euler.z
    if es_primer_plano and "cabeza" in partes_p:
        p_mirada = partes_p["cabeza"].matrix_world @ Vector((0.0, -0.10, 0.23))
    else:
        ancla = partes_p.get("torso", root_p)
        p_mirada = ancla.matrix_world @ Vector((0.0, 0.0, 0.66))
    return p_base, p_mirada, rot_z, 1.0


def _variacion_dinamica_escena(indice_escena, semilla_plano=0):
    """
    Genera pequeñas variaciones deterministas de ángulo, altura, distancia y
    movimiento suave según el índice de escena/plano para evitar tomas idénticas.
    """
    patrones_angulo = (-0.42, 0.34, -0.18, 0.48, 0.0, -0.32, 0.24, -0.46)
    patrones_altura = (0.08, -0.10, 0.16, -0.06, 0.12, -0.14, 0.04, 0.18)
    patrones_dist = (1.06, 0.96, 1.12, 0.94, 1.04, 1.10, 0.98, 1.02)
    patrones_mov = ("zoom_in_suave", "paneo_der_suave", "zoom_out_suave", "paneo_izq_suave")
    idx = abs(int(indice_escena) + int(semilla_plano) * 3)
    return {
        "dx": patrones_angulo[idx % len(patrones_angulo)],
        "dz": patrones_altura[(idx * 3) % len(patrones_altura)],
        "escala_dist": patrones_dist[(idx * 5) % len(patrones_dist)],
        "mov_suave": patrones_mov[idx % len(patrones_mov)],
    }


def _ajustar_encuadre_vertical_9_16(
    cam_pos,
    target_pos,
    lens_val,
    limites,
    personajes_cfg,
    mascotas_cfg,
    es_primer_plano=False,
    es_general=False,
):
    """
    Verifica que los personajes/entorno encajen holgadamente en el encuadre vertical 9:16
    (sensor horizontal efectivo = 20.25mm con sensor_fit='AUTO' y sensor_width=36mm).
    Si el encuadre queda demasiado estrecho, primero aleja la cámara respetando los
    límites de paredes/techo y, si hace falta en interiores, abre ligeramente la focal.
    """
    sensor_h_9_16 = 36.0 * (9.0 / 16.0)
    dist_vec = cam_pos - target_pos
    dist = dist_vec.length
    if dist < 0.25:
        return cam_pos, lens_val

    dir_atras = dist_vec / dist
    puntos_actores = [p.get("posicion", [0.0, 0.0, 0.0]) for p in (personajes_cfg or [])]
    if not puntos_actores:
        puntos_actores = [m.get("posicion", [0.0, 0.0, 0.0]) for m in (mascotas_cfg or [])]

    if es_primer_plano:
        ancho_necesario = 1.65
        lens_min = 38.0
        dist_min = 2.15
    elif es_general:
        ancho_necesario = 5.40
        lens_min = 20.5 if limites is not None else 21.0
        dist_min = 6.60 if limites is not None else 8.80
    else:
        ancho_necesario = 2.75
        lens_min = 22.0 if limites is not None else 23.0
        dist_min = 3.80

    # Si hay varios personajes activos, ampliar el ancho horizontal requerido en 9:16
    if not es_primer_plano and len(puntos_actores) >= 2:
        xs = [float(p[0]) for p in puntos_actores]
        ys = [float(p[1]) for p in puntos_actores]
        spread = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
        ancho_necesario = max(ancho_necesario, min(8.2, spread + 2.10))

    # Calcular distancia mínima para que ancho_necesario quepa en el FOV horizontal 9:16
    ancho_visible = dist * (sensor_h_9_16 / max(10.0, lens_val))
    dist_requerida = max(dist_min, ancho_necesario * (max(10.0, lens_val) / sensor_h_9_16))

    if ancho_visible < ancho_necesario or dist < dist_min:
        cam_ajustada = _aplicar_limites_sala(target_pos + dir_atras * dist_requerida, limites)
        dist_real = (cam_ajustada - target_pos).length
        # Si los límites de la sala impiden alejar más, abrir la focal suavemente
        if dist_real * (sensor_h_9_16 / max(10.0, lens_val)) < ancho_necesario:
            lens_ideal = (dist_real * sensor_h_9_16) / max(0.5, ancho_necesario)
            lens_val = max(lens_min, min(lens_val, lens_ideal))
        cam_pos = cam_ajustada

    return cam_pos, lens_val


def _calcular_estado_plano(
    nombre_escenario,
    camaras_esc,
    limites,
    nombre_camara,
    nombre_enfoque,
    movimiento,
    progreso_mov,
    objetivos_enfoque,
    personajes_cfg,
    mascotas_cfg,
    indice_escena=0,
    semilla_plano=0,
    permitir_deriva_fijo=True,
):
    """
    Calcula (cam_pos, target_pos, lens) en coordenadas de mundo para un plano concreto
    (sea un punto de vista precalculado del escenario o un preset dinámico clásico).
    """
    modo_cam, datos_cam = _resolver_modo_camara(nombre_camara, camaras_esc)
    tabla_esc = PRESETS_CAMARA_POR_ESCENARIO.get(
        nombre_escenario,
        PRESETS_CAMARA_POR_ESCENARIO["pueblo"],
    )
    if limites is None:
        limites = tabla_esc.get("limites")

    variacion = _variacion_dinamica_escena(indice_escena, semilla_plano)

    actores_pos = [p.get("posicion", [0.0, 0.0, 0.0]) for p in personajes_cfg]
    if not actores_pos:
        actores_pos = [m.get("posicion", [0.0, 0.0, 0.0]) for m in mascotas_cfg]
    if not actores_pos:
        actores_pos = [[0.0, 0.0, 0.0]]
    cx = sum(float(p[0]) for p in actores_pos) / len(actores_pos)
    cy = sum(float(p[1]) for p in actores_pos) / len(actores_pos)

    clave_enfoque = (nombre_enfoque or "").strip().lower()
    info_foco = objetivos_enfoque.get(clave_enfoque) if clave_enfoque else None
    es_pp = modo_cam == "preset" and datos_cam == "primer_plano"
    es_general = (
        (modo_cam == "preset" and datos_cam == "general")
        or (modo_cam == "punto_vista" and str(nombre_camara or "").strip().lower() in ("plano_general", "esquina_alta", "patio", "gradas"))
    )

    if info_foco is None and modo_cam == "preset" and datos_cam in ("primer_plano", "espalda"):
        if personajes_cfg:
            primero = (personajes_cfg[0].get("nombre") or "").strip().lower()
            info_foco = objetivos_enfoque.get(primero)
        elif mascotas_cfg:
            primero_m = (mascotas_cfg[0].get("nombre") or "perro").strip().lower()
            info_foco = objetivos_enfoque.get(primero_m)

    eval_foco = _evaluar_entidad_foco(info_foco, es_primer_plano=es_pp)

    if modo_cam == "punto_vista":
        cam_pos = Vector(tuple(float(v) for v in datos_cam["posicion"]))
        obj_base = Vector(tuple(float(v) for v in datos_cam["objetivo"]))
        lens_base = float(datos_cam.get("lens", 28.0))
        peso_foco = float(datos_cam.get("peso_enfoque", 0.40))

        # Sutil variación de ángulo y altura para que no se repitan planos idénticos
        factor_var = 0.55 if limites is not None else 1.0
        cam_pos = cam_pos + Vector((variacion["dx"] * 0.65 * factor_var, 0.0, variacion["dz"] * 0.70 * factor_var))

        if eval_foco is not None and clave_enfoque not in ("", "escenario", "ambiente", "fondo"):
            _, p_mirada, _, _ = eval_foco
            # Si el personaje está muy apartado del eje del plano fijo, aumentamos el peso para mantenerlo en encuadre
            v_base = (obj_base - cam_pos).normalized()
            v_act = (p_mirada - cam_pos).normalized()
            cos_ang = max(-1.0, min(1.0, v_base.dot(v_act)))
            ang_deg = math.degrees(math.acos(cos_ang))
            if ang_deg > 12.0:
                peso_foco = max(peso_foco, min(0.90, peso_foco + (ang_deg - 12.0) / 32.0))
            target_pos = obj_base.lerp(p_mirada, peso_foco)
        else:
            target_pos = obj_base
    else:
        preset = datos_cam
        cfg_p = tabla_esc[preset]
        lens_base = float(cfg_p["lens"])

        if eval_foco is not None:
            foco_pos, target_pos, rot_z_foco, escala_foco = eval_foco
        else:
            foco_pos = Vector((cx, cy, 0.0))
            rot_z_foco = 0.0
            escala_foco = 1.0
            z_m = cfg_p.get("z_mirada", 1.52)
            target_pos = Vector((cx, cy + (0.45 if preset == "general" else 0.20), z_m))

        factor_var = 0.55 if limites is not None else 1.0

        if preset == "primer_plano":
            es_perro = info_foco is not None and info_foco["tipo"] == "mascota"
            es_pelota = info_foco is not None and info_foco["tipo"] == "objeto"
            if es_pelota:
                cam_pos = Vector((foco_pos.x + 0.35, foco_pos.y - 1.95, foco_pos.z + 0.58))
            else:
                dist_base = (1.85 * escala_foco) if es_perro else cfg_p["dist_cara"]
                dist = dist_base * (0.96 + 0.08 * ((variacion["escala_dist"] - 0.94) / 0.18))
                z_ojos = (0.86 * escala_foco) if es_perro else (1.88 + cfg_p["z_extra"] + variacion["dz"] * 0.40)
                dir_cara = Vector((math.sin(rot_z_foco), -math.cos(rot_z_foco), 0.0))
                if limites is not None and dir_cara.y > -0.25:
                    dir_cara = Vector((0.35 if dir_cara.x >= 0 else -0.35, -0.94, 0.0)).normalized()
                # Pequeño desplazamiento lateral de 3/4 en primeros planos
                lateral = Vector((-dir_cara.y, dir_cara.x, 0.0)) * (variacion["dx"] * 0.45)
                cam_pos = Vector((
                    foco_pos.x + dir_cara.x * dist + lateral.x,
                    foco_pos.y + dir_cara.y * dist + lateral.y,
                    foco_pos.z + z_ojos,
                ))
        elif preset == "espalda":
            ox, oy, oz = cfg_p["offset"]
            mira_al_fondo = math.cos(rot_z_foco) < -0.15
            if mira_al_fondo:
                cam_pos = Vector((
                    foco_pos.x + ox * 0.78 + variacion["dx"] * 0.4 * factor_var,
                    foco_pos.y - 2.80 * variacion["escala_dist"],
                    foco_pos.z + 1.48 + variacion["dz"] * 0.5,
                ))
            else:
                cam_pos = Vector((
                    foco_pos.x + ox + variacion["dx"] * 0.45 * factor_var,
                    foco_pos.y + oy * variacion["escala_dist"],
                    foco_pos.z + oz + variacion["dz"] * 0.5,
                ))
        elif preset == "general":
            ox, oy, oz = cfg_p["offset"]
            base_x = cx if nombre_escenario not in ("gran_calle", "campo_futbol", "banco", "mansion", "prision") else cx * 0.40
            cam_pos = Vector((
                base_x + ox + variacion["dx"] * 1.10 * factor_var,
                cy + oy * variacion["escala_dist"],
                oz + variacion["dz"] * 1.15 * factor_var,
            ))
        else:
            ox, oy, oz = cfg_p["offset"]
            ancla_x = foco_pos.x if eval_foco is not None else cx
            ancla_y = foco_pos.y if eval_foco is not None else cy
            if info_foco is not None and info_foco["tipo"] == "mascota":
                cam_pos = Vector((
                    ancla_x + ox + variacion["dx"] * 0.5 * factor_var,
                    ancla_y - 4.05 * variacion["escala_dist"],
                    1.14 + variacion["dz"] * 0.5,
                ))
            else:
                cam_pos = Vector((
                    ancla_x + ox + variacion["dx"] * 0.85 * factor_var,
                    ancla_y + oy * variacion["escala_dist"],
                    oz + variacion["dz"] * 0.85 * factor_var,
                ))

    cam_pos = _aplicar_limites_sala(cam_pos, limites)
    cam_pos, lens_base = _ajustar_encuadre_vertical_9_16(
        cam_pos=cam_pos,
        target_pos=target_pos,
        lens_val=lens_base,
        limites=limites,
        personajes_cfg=personajes_cfg,
        mascotas_cfg=mascotas_cfg,
        es_primer_plano=es_pp,
        es_general=es_general,
    )

    # Aplicar movimiento dinámico del plano:
    # 'fijo', 'zoom_in', 'zoom_out', 'paneo_izq', 'paneo_der', 'follow', 'zoom_dramatico', 'paneo_rapido', 'shake'
    mov_norm = (movimiento or "fijo").strip().lower()
    if mov_norm == "fijo" and permitir_deriva_fijo:
        mov_norm = variacion["mov_suave"]

    u = max(0.0, min(1.0, float(progreso_mov)))
    u = u*u*(3-2*u)
    if eval_foco is not None and mov_norm in ("zoom_dramatico", "zoom_rapido", "punch_in", "follow", "seguimiento", "seguir"):
        target_pos = target_pos.lerp(eval_foco[1], 0.85)
    punto_hacia = Vector((target_pos.x, target_pos.y, cam_pos.z))
    lens_final = lens_base

    if mov_norm in ("dolly_in", "dolly_out"):
        avance = u if mov_norm == "dolly_in" else (1.0 - u)
        lens_final = lens_base * (1.0 + 0.16 * avance)
        cam_pos = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.28 * avance), limites)
    elif mov_norm == "zoom_in":
        lens_final = lens_base * (1.0 + 0.36 * u)
        cam_pos = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.22 * u), limites)
    elif mov_norm == "zoom_in_suave":
        lens_final = lens_base * (1.0 + 0.20 * u)
        cam_pos = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.12 * u), limites)
    elif mov_norm == "zoom_out":
        lens_final = lens_base * (1.34 - 0.34 * u)
        pos_cerca = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.22), limites)
        cam_pos = _aplicar_limites_sala(pos_cerca.lerp(cam_pos, u), limites)
    elif mov_norm == "zoom_out_suave":
        lens_final = lens_base * (1.18 - 0.18 * u)
        pos_cerca = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.12), limites)
        cam_pos = _aplicar_limites_sala(pos_cerca.lerp(cam_pos, u), limites)
    elif mov_norm in ("zoom_dramatico", "zoom_rapido", "punch_in"):
        subida = min(1., max(0., (u - .24) / .20))
        rebote = min(1., max(0., (u - .46) / .16))
        snap = subida*subida*(3 - 2*subida)
        settle = rebote*rebote*(3 - 2*rebote)
        lens_final = lens_base * (1.0 + 0.34 * snap - 0.05 * settle)
        cam_pos = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.18 * snap), limites)
    elif mov_norm == "orbita_suave":
        radio_xy = Vector((cam_pos.x - target_pos.x, cam_pos.y - target_pos.y, 0.0))
        if radio_xy.length > 0.25:
            giro_orb = math.radians(24.0) * (2.0 * u - 1.0) * (1.0 if indice_escena % 2 else -1.0)
            rot_z = Matrix.Rotation(giro_orb, 3, "Z") @ radio_xy
            cam_pos = _aplicar_limites_sala(
                Vector((target_pos.x + rot_z.x, target_pos.y + rot_z.y, cam_pos.z)),
                limites,
            )
            cam_pos = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.14 * u), limites)
            lens_final = lens_base * (1.0 + 0.08 * u)
    elif mov_norm == "dutch_angle":
        lens_final = lens_base * (1.0 + 0.14 * u)
        cam_pos = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.18 * u), limites)
    elif mov_norm in ("paneo_rapido", "whip_pan", "barrido"):
        dir_vista = Vector((target_pos.x - cam_pos.x, target_pos.y - cam_pos.y, 0.0))
        if dir_vista.length > 1e-4:
            dir_vista.normalize()
            derecha = Vector((dir_vista.y, -dir_vista.x, 0.0))
            s_whip = u * u * (3.0 - 2.0 * u)
            s_whip = s_whip * s_whip * (3.0 - 2.0 * s_whip)
            despl = derecha * (2.15 * (s_whip - 0.5))
            cam_pos = _aplicar_limites_sala(cam_pos + despl, limites)
            lens_final = lens_base * (1.0 + 0.10 * math.sin(math.pi * s_whip))
    elif mov_norm in ("paneo_der", "paneo_izq", "paneo_revelacion", "paneo_der_suave", "paneo_izq_suave"):
        dir_vista = Vector((target_pos.x - cam_pos.x, target_pos.y - cam_pos.y, 0.0))
        if dir_vista.length > 1e-4:
            dir_vista.normalize()
            derecha = Vector((dir_vista.y, -dir_vista.x, 0.0))
            signo_pan = -1.0 if "izq" in mov_norm else 1.0
            amplitud = 0.58 if mov_norm.endswith("_suave") else 1.05
            s_pan = u * u * (3.0 - 2.0 * u)
            despl = derecha * (signo_pan * amplitud * (s_pan - 0.5))
            cam_pos = _aplicar_limites_sala(cam_pos + despl, limites)
    elif mov_norm in ("camera_shake", "shake", "temblor", "impacto"):
        lens_final = lens_base * (1.0 + 0.20 * u)
        cam_pos = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.14 * u), limites)

    return cam_pos, target_pos, lens_final


def _normalizar_secuencia_planos(escena_cfg, frame_inicio, frame_fin, fps):
    """
    Extrae y normaliza la secuencia de puntos de vista de cámara de una escena.
    Soporta:
    - Escena simple: {"camara": "plano_general", "enfoque": ..., "movimiento": ...}
    - Escena multicámara: "planos_camara" / "secuencia_camaras" / "cortes_camara" / "camaras"
      o "camara" como lista, con cortes limpios por frame/segundo ("transicion": "corte")
      o transiciones suaves ("transicion": "suave", "duracion_transicion": 0.5).
    """
    raw_seq = (
        escena_cfg.get("planos_camara")
        or escena_cfg.get("secuencia_camaras")
        or escena_cfg.get("cortes_camara")
        or escena_cfg.get("camaras")
    )
    if raw_seq is None and isinstance(escena_cfg.get("camara"), list):
        raw_seq = escena_cfg["camara"]

    enfoque_def = escena_cfg.get("enfoque")
    mov_def = escena_cfg.get("movimiento", "fijo")

    if not isinstance(raw_seq, list) or len(raw_seq) == 0:
        cam_unica = escena_cfg.get("camara", "medio")
        if isinstance(cam_unica, list):
            cam_unica = "medio"
        return [
            {
                "camara": str(cam_unica or "medio"),
                "enfoque": enfoque_def,
                "movimiento": mov_def,
                "f_inicio": frame_inicio,
                "f_fin": frame_fin,
                "transicion": "corte",
                "frames_trans": 0,
            }
        ]

    total_frames = max(1, frame_fin - frame_inicio + 1)
    n_planos = len(raw_seq)
    cursor_seg_acum = 0.0
    planos = []

    for idx, item in enumerate(raw_seq):
        if isinstance(item, str):
            item_dict = {"camara": item}
        elif isinstance(item, dict):
            item_dict = item
        else:
            continue

        nom_cam = (
            item_dict.get("camara")
            or item_dict.get("punto_vista")
            or item_dict.get("angulo")
            or "plano_general"
        )
        enf = item_dict.get("enfoque", enfoque_def)
        mov = item_dict.get("movimiento", mov_def if n_planos == 1 else "fijo")

        if idx == 0:
            f_ini_p = frame_inicio
        elif "frame" in item_dict or "frame_inicio" in item_dict:
            f_raw = item_dict.get("frame", item_dict.get("frame_inicio", frame_inicio))
            f_ini_p = int(round(float(f_raw)))
        elif any(k in item_dict for k in ("segundo", "tiempo", "inicio_seg")):
            s_raw = item_dict.get(
                "segundo",
                item_dict.get("tiempo", item_dict.get("inicio_seg", 0.0)),
            )
            f_ini_p = frame_inicio + int(round(float(s_raw) * fps))
        elif "t" in item_dict or "progreso" in item_dict:
            t_raw = float(item_dict.get("t", item_dict.get("progreso", 0.0)))
            f_ini_p = frame_inicio + int(round(t_raw * (total_frames - 1)))
        elif cursor_seg_acum > 0.0:
            f_ini_p = frame_inicio + int(round(cursor_seg_acum * fps))
        else:
            f_ini_p = frame_inicio + int(round((idx / float(n_planos)) * total_frames))

        if "duracion" in item_dict:
            try:
                cursor_seg_acum += max(0.1, float(item_dict["duracion"]))
            except (TypeError, ValueError):
                pass

        trans_raw = str(item_dict.get("transicion") or "suave").strip().lower()
        es_suave = trans_raw != "corte"
        if es_suave and idx > 0:
            if "frames_transicion" in item_dict:
                f_trans = max(2, int(round(float(item_dict["frames_transicion"]))))
            else:
                dur_t = float(item_dict.get("duracion_transicion", 0.50))
                f_trans = max(2, int(round(dur_t * fps)))
        else:
            f_trans = 0

        planos.append(
            {
                "camara": str(nom_cam),
                "enfoque": enf,
                "movimiento": str(mov),
                "f_inicio": max(frame_inicio, min(frame_fin, f_ini_p)),
                "transicion": "suave" if (es_suave and idx > 0) else "corte",
                "frames_trans": f_trans,
            }
        )

    planos.sort(key=lambda p: p["f_inicio"])
    planos[0]["f_inicio"] = frame_inicio
    for i in range(1, len(planos)):
        if planos[i]["f_inicio"] <= planos[i - 1]["f_inicio"]:
            planos[i]["f_inicio"] = min(frame_fin, planos[i - 1]["f_inicio"] + 1)

    for i in range(len(planos)):
        f_fin_seg = (planos[i + 1]["f_inicio"] - 1) if (i + 1 < len(planos)) else frame_fin
        planos[i]["f_fin"] = max(planos[i]["f_inicio"], f_fin_seg)

    return planos


def configurar_camara_dinamica(
    nombre_escenario,
    preset_camara,
    nombre_enfoque,
    movimiento,
    objetivos_enfoque,
    personajes_cfg,
    mascotas_cfg,
    frame_inicio,
    frame_fin,
    info_escenario=None,
    escena_cfg=None,
    fps=24,
    indice_escena=0,
):
    """
    Configura la cámara vertical 1080x1920 soportando:
    1. Todos los puntos de vista precalculados del diccionario del escenario
       (ej. 'plano_general', 'entrada', 'contraplano', 'esquina_alta', 'frontal_mostrador', 'lateral_bajo', etc.)
       y los 4 presets dinámicos clásicos ('general', 'medio', 'primer_plano', 'espalda').
    2. Secuencias multicámara dentro de una misma escena con cortes limpios por frame/segundo
       ('transicion': 'corte') o transiciones suaves interpoladas ('transicion': 'suave').
    """
    scene = bpy.context.scene
    info_escenario = info_escenario or {}
    camaras_esc = info_escenario.get("camaras") or obtener_puntos_vista_por_escenario().get(nombre_escenario, {})
    limites = info_escenario.get("limites_camara")

    cfg_efectiva = escena_cfg if isinstance(escena_cfg, dict) else {
        "camara": preset_camara,
        "enfoque": nombre_enfoque,
        "movimiento": movimiento,
    }
    planos = _normalizar_secuencia_planos(cfg_efectiva, frame_inicio, frame_fin, fps)

    cam_data = bpy.data.cameras.new(name="Camara_Short")
    cam_obj = bpy.data.objects.new("Camara_Short", cam_data)
    scene.collection.objects.link(cam_obj)

    # Registrar marcadores de línea de tiempo informativos en cada cambio de plano
    scene.timeline_markers.clear()
    for idx_pl, pl in enumerate(planos):
        etiqueta = f"P{idx_pl + 1}_{pl['camara']}"
        marker = scene.timeline_markers.new(name=etiqueta, frame=pl["f_inicio"])
        marker.camera = cam_obj

    frames_previos_corte = []
    for i in range(1, len(planos)):
        if planos[i]["transicion"] == "corte" and planos[i]["f_inicio"] > frame_inicio:
            frames_previos_corte.append(planos[i]["f_inicio"] - 1)

    # Evaluar frame a frame para seguir actores en movimiento y ejecutar cortes limpios o transiciones suaves
    es_unico_estatico = (
        len(planos) == 1
        and planos[0]["movimiento"].strip().lower() == "fijo"
        and frame_fin == frame_inicio
    )


    estado_follow = {}
    ruta = []

    for f in range(frame_inicio, frame_fin + 1):
        scene.frame_set(f)
        bpy.context.view_layer.update()

        idx_act = 0
        for k in range(len(planos)):
            if f >= planos[k]["f_inicio"]:
                idx_act = k
            else:
                break

        pl_act = planos[idx_act]
        dur_pl = max(1, pl_act["f_fin"] - pl_act["f_inicio"])
        u_act = (f - pl_act["f_inicio"]) / float(dur_pl)
        mov_pl = pl_act["movimiento"].strip().lower()

        c_pos, t_pos, l_val = _calcular_estado_plano(
            nombre_escenario=nombre_escenario,
            camaras_esc=camaras_esc,
            limites=limites,
            nombre_camara=pl_act["camara"],
            nombre_enfoque=pl_act["enfoque"],
            movimiento=pl_act["movimiento"],
            progreso_mov=u_act,
            objetivos_enfoque=objetivos_enfoque,
            personajes_cfg=personajes_cfg,
            mascotas_cfg=mascotas_cfg,
            indice_escena=indice_escena,
            semilla_plano=idx_act,
            permitir_deriva_fijo=not es_unico_estatico,
        )

        # Modo 'follow' (seguimiento suave acompañando el desplazamiento del personaje desde el ángulo elegido)
        if mov_pl in ("follow", "seguimiento", "seguir", "seguimiento_suave"):
            clave_f = (pl_act["enfoque"] or "").strip().lower()
            info_f = objetivos_enfoque.get(clave_f)
            if info_f is None and personajes_cfg:
                prim = (personajes_cfg[0].get("nombre") or "").strip().lower()
                info_f = objetivos_enfoque.get(prim)
            eval_f = _evaluar_entidad_foco(info_f, es_primer_plano=False)
            if eval_f is not None:
                p_actor = eval_f[0]
                if idx_act not in estado_follow:
                    estado_follow[idx_act] = {
                        "actor_ini": p_actor.copy(),
                        "cam_ini": c_pos.copy(),
                        "cam_suave": c_pos.copy(),
                    }
                st = estado_follow[idx_act]
                despl_actor = p_actor - st["actor_ini"]
                cam_ideal = _aplicar_limites_sala(
                    st["cam_ini"] + Vector((despl_actor.x * 0.85, despl_actor.y * 0.85, despl_actor.z * 0.50)),
                    limites,
                )
                st["cam_suave"] = _aplicar_limites_sala(st["cam_suave"].lerp(cam_ideal, 0.22), limites)
                c_pos = st["cam_suave"].copy()
                t_pos = eval_f[1].copy()

        roll_extra = 0.0
        if mov_pl == "dutch_angle":
            signo_roll = 1.0 if (indice_escena + idx_act) % 2 else -1.0
            s_roll = u_act * u_act * (3.0 - 2.0 * u_act)
            roll_extra += math.radians(12.5) * signo_roll * (0.45 + 0.55 * s_roll)
        elif mov_pl in ("paneo_rapido", "whip_pan", "barrido"):
            s_roll = u_act * u_act * (3.0 - 2.0 * u_act)
            roll_extra += math.radians(2.8) * math.sin(math.pi * s_roll)

        if mov_pl in ("camera_shake", "shake", "temblor", "impacto") or cfg_efectiva.get("shake"):
            t_abs = (f - pl_act["f_inicio"]) / fps
            temblor_cont = Vector((
                0.022 * math.sin(9.5 * t_abs) + 0.012 * math.cos(17.1 * t_abs),
                0.010 * math.cos(8.3 * t_abs),
                0.018 * math.sin(12.4 * t_abs + 0.6),
            ))
            c_pos = _aplicar_limites_sala(c_pos + temblor_cont, limites)
            roll_extra += math.radians(1.9 * math.sin(8.9 * t_abs) + 0.9 * math.cos(15.4 * t_abs))
            t = (f - pl_act["f_inicio"] - dur_pl // 2) / fps
            if 0 <= t < .55:
                golpe = .048 * math.exp(-6.5 * t) * Vector((math.cos(34 * t), 0, -.8 * math.cos(41 * t)))
                c_pos = _aplicar_limites_sala(c_pos + golpe, limites)
                t_pos += golpe * 0.65
                roll_extra += math.radians(2.6) * math.exp(-6.5 * t) * math.cos(33 * t)

        # Si estamos dentro de la ventana de transición suave desde el plano anterior, interpolar con smoothstep
        if ruta and idx_act > 0 and pl_act["transicion"] == "suave" and pl_act["frames_trans"] > 0:
            offset_t = f - pl_act["f_inicio"]
            if 0 <= offset_t < pl_act["frames_trans"]:
                u_t = min(1., (offset_t + 1) / min(pl_act["frames_trans"], dur_pl+1))
                s_t = u_t * u_t * (3.0 - 2.0 * u_t)
                # Partir del último encuadre real, incluida la inercia del follow.
                c_prev, rot_prev, l_prev, d_prev = ruta[-1-offset_t]
                t_prev = c_prev - rot_prev.to_matrix().col[2]*d_prev
                c_pos = _aplicar_limites_sala(c_prev.lerp(c_pos, s_t), limites)
                t_pos = t_prev.lerp(t_pos, s_t)
                l_val = l_prev + (l_val - l_prev) * s_t

        direccion = t_pos-c_pos
        continuo = bool(ruta) and f-1 not in frames_previos_corte
        previo = ruta[-1][0] if continuo else c_pos
        lente = min(l_val, ruta[-1][2]) if continuo else l_val
        if colision_tramo_manual(scene, cam_data, previo, c_pos, lente):
            # Si el volumen de la cámara toca geometría, sustituir la toma
            # completa por un recorrido medido, sin saltar al otro lado.
            partes = []
            for plano in planos:
                info = objetivos_enfoque.get(plano["enfoque"], {})
                if "partes" in info and info["partes"] not in partes:
                    partes.append(info["partes"])
            if not partes:
                partes = [v["partes"] for v in objetivos_enfoque.values() if "partes" in v][:1]
            if partes or cfg_efectiva.get("objetivo_camara") in objetivos_enfoque:
                scene.timeline_markers.clear()
                bpy.data.objects.remove(cam_obj, do_unlink=True)
                configurar_plano_seguro(cfg_efectiva, partes, objetivos_enfoque, frame_inicio, frame_fin,
                                        limites, indice_escena)
                return scene.camera
            # Vista de establecimiento sin reparto ni objetivo nombrado.
            cx_lim = 0.5 * (limites["x"][0] + limites["x"][1]) if limites else 0.0
            cy_lim = 0.5 * (limites.get("y_min", -6.0) + limites.get("y_max", 2.0)) if limites else -4.0
            cz_lim = min(1.65, limites["z_max"] - 0.2) if limites else 1.5
            for cand_alt in (
                Vector((0, -4, 1.5)),
                Vector((-2, -4, 1.5)),
                Vector((2, -4, 1.5)),
                Vector((cx_lim, cy_lim, cz_lim)),
                Vector((cx_lim, cy_lim, min(2.3, limites["z_max"] - 0.2) if limites else 2.2)),
            ):
                alternativa = _aplicar_limites_sala(cand_alt, limites)
                if not colision_tramo_manual(scene, cam_data, previo if continuo else alternativa,
                                             alternativa, lente):
                    c_pos = alternativa
                    direccion = t_pos-c_pos
                    break
            else:
                c_pos = _aplicar_limites_sala(Vector((cx_lim, cy_lim, cz_lim)), limites)
                direccion = t_pos - c_pos
                if direccion.length < 1e-4:
                    direccion = Vector((0.0, 1.0, 0.0))
        mat_rot = direccion.to_track_quat("-Z", "Y").to_matrix()
        if abs(roll_extra) > 1e-6:
            mat_rot @= Matrix.Rotation(roll_extra, 3, "Z")
        rot = mat_rot.to_euler()
        ruta.append((c_pos, rot, l_val, direccion.length))

    animar_trayectoria(cam_obj, range(frame_inicio, frame_fin+1), ruta)
    _forzar_cortes_constantes((cam_obj, cam_data), frames_previos_corte)
    scene.frame_set(frame_inicio)
    scene.camera = cam_obj
    return cam_obj


# Perfil optimizado para GitHub Actions (CPU llvmpipe, ~2-4 s/frame con escenarios completos y cámara fluida)
PERFIL_CI_MUESTRAS_TAA = 2
PERFIL_CI_FPS = 24
PERFIL_CI_RESOLUCION_PCT = 60


def configurar_render_eevee(duracion_segundos, ruta_temporal_prefijo):
    """
    Configura EEVEE para Blender 5.3.1 (1080x1920, 24 FPS):
    - En local: 100% resolución, 24 TAA samples, sombras máximas, Fast GI, Raytracing y overscan activos.
    - En CI (CPU, GITHUB_ACTIONS=='true'): 24 FPS fluidos, 60% resolución (648x1152 -> reescalado
      Lanczos a 1080x1920 en unir_clips.py), 4 TAA samples, iluminación de 3 puntos + sombras básicas
      limpias (pool 512, 1x4, scale 0.5), y desactiva por defecto Raytracing (salvo BLENDER_RAYTRACING=1),
      Fast GI y overscan para renderizar ~115 s con multitudes en ~2,5-3,6 h (siempre < 5 h).
    - Color Management en AgX con look alegre/saturado ('AgX - Punchy').
    """
    scene = bpy.context.scene
    es_ci = os.environ.get("GITHUB_ACTIONS") == "true"

    motores = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    if "BLENDER_EEVEE_NEXT" in motores:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in motores:
        scene.render.engine = "BLENDER_EEVEE"

    if hasattr(scene, "eevee"):
        eevee = scene.eevee
        muestras_defecto = PERFIL_CI_MUESTRAS_TAA if es_ci else 24
        try:
            muestras_taa = max(1, int(os.environ.get("BLENDER_TAA_SAMPLES", str(muestras_defecto))))
        except ValueError:
            muestras_taa = muestras_defecto

        rt_env = os.environ.get("BLENDER_RAYTRACING", "").strip().lower()
        if rt_env in ("0", "false", "no"):
            usar_raytracing = False
        elif rt_env in ("1", "true", "yes"):
            usar_raytracing = True
        else:
            # En CI desactivado por defecto para ahorrar CPU en llvmpipe; en local activo por defecto
            usar_raytracing = not es_ci

        if hasattr(eevee, "taa_render_samples"):
            eevee.taa_render_samples = muestras_taa
        if hasattr(eevee, "use_shadows"):
            eevee.use_shadows = True
        if es_ci:
            # Perfil CPU rápido y nítido para Shorts de ~115 s (<5 h con margen holgado en GitHub Actions)
            for attr, valor in (
                ("shadow_pool_size", "512"),
                ("shadow_ray_count", 1),
                ("shadow_step_count", 2),
                ("shadow_resolution_scale", 0.5),
                ("use_volumetric_lights", False),
                ("use_volumetric_shadows", False),
                ("use_fast_gi", False),
                ("use_bokeh_jittered", False),
                ("bokeh_max_size", 4.0),
                ("ray_tracing_method", "SCREEN"),
            ):
                if hasattr(eevee, attr):
                    try:
                        setattr(eevee, attr, valor)
                    except Exception:
                        pass

            # Si alguien reactiva explícitamente BLENDER_RAYTRACING=1 en CI, mantener opciones ligeras
            if usar_raytracing:
                rt_opts = getattr(eevee, "ray_tracing_options", None)
                if rt_opts is not None:
                    for attr, valor in (
                        ("resolution_scale", "4"),
                        ("screen_trace_quality", 0.15),
                        ("trace_max_roughness", 0.35),
                        ("use_denoise", True),
                        ("denoise_spatial", True),
                        ("denoise_temporal", True),
                        ("denoise_bilateral", False),
                    ):
                        if hasattr(rt_opts, attr):
                            try:
                                setattr(rt_opts, attr, valor)
                            except Exception:
                                pass
        else:
            if hasattr(eevee, "shadow_pool_size"):
                eevee.shadow_pool_size = "1024"
            if hasattr(eevee, "shadow_ray_count"):
                eevee.shadow_ray_count = 2
            if hasattr(eevee, "shadow_step_count"):
                eevee.shadow_step_count = 6
            if hasattr(eevee, "shadow_resolution_scale"):
                eevee.shadow_resolution_scale = 1.0
        if hasattr(eevee, "use_raytracing"):
            eevee.use_raytracing = usar_raytracing
        if hasattr(eevee, "use_overscan"):
            eevee.use_overscan = not es_ci
        if not es_ci and hasattr(eevee, "overscan_size"):
            eevee.overscan_size = 5.0

    # En runners CPU sin GPU (CI) desactivar motion_blur por defecto salvo BLENDER_MOTION_BLUR=1 explícito.
    mb_defecto = "0" if es_ci else "1"
    scene.render.use_motion_blur = os.getenv("BLENDER_MOTION_BLUR", mb_defecto).strip().lower() not in ("0", "no", "false")
    scene.render.motion_blur_shutter = .38

    # Color Management AgX vibrante y alegre
    if hasattr(scene, "view_settings"):
        vs = scene.view_settings
        try:
            vs.view_transform = "AgX"
        except Exception:
            pass

        for look_preferido in (
            "AgX - Punchy",
            "AgX - Medium High Contrast",
            "Medium High Contrast",
        ):
            try:
                vs.look = look_preferido
                break
            except Exception:
                continue

        if hasattr(vs, "exposure"):
            vs.exposure = 0.12

    try:
        fps_ci_eff = max(12, int(os.environ.get("BLENDER_CI_FPS", str(PERFIL_CI_FPS))))
    except ValueError:
        fps_ci_eff = PERFIL_CI_FPS
    try:
        res_ci_eff = max(35, min(100, int(os.environ.get("BLENDER_CI_RES_PCT", str(PERFIL_CI_RESOLUCION_PCT)))))
    except ValueError:
        res_ci_eff = PERFIL_CI_RESOLUCION_PCT

    fps = fps_ci_eff if es_ci else 24
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    res_pct = res_ci_eff if es_ci else 100
    # Salvaguarda: H.264/FFmpeg exige ancho y alto efectivos divisibles por 2
    ancho_eff = (scene.render.resolution_x * res_pct) // 100
    alto_eff = (scene.render.resolution_y * res_pct) // 100
    if ancho_eff % 2 != 0 or alto_eff % 2 != 0:
        scene.render.resolution_x = max(2, ancho_eff - (ancho_eff % 2))
        scene.render.resolution_y = max(2, alto_eff - (alto_eff % 2))
        scene.render.resolution_percentage = 100
    else:
        scene.render.resolution_percentage = res_pct

    scene.frame_start = 1
    if es_ci:
        # ceil con margen de 1e-4 para absorber el redondeo de 6 decimales de generar_voces.py a 24 fps
        scene.frame_end = max(1, int(math.ceil(float(duracion_segundos) * fps - 1e-4)))
        # Todos los hilos de CPU y datos persistentes entre frames de la animación
        scene.render.threads_mode = "AUTO"
        if hasattr(scene.render, "use_persistent_data"):
            scene.render.use_persistent_data = True
    else:
        scene.frame_end = max(1, int(round(float(duracion_segundos) * fps)))

    # Salida MP4 H.264 de alta calidad
    img_settings = scene.render.image_settings
    if hasattr(img_settings, "media_type"):
        tipos_media = img_settings.bl_rna.properties["media_type"].enum_items.keys()
        if "VIDEO" in tipos_media:
            img_settings.media_type = "VIDEO"

    formatos = img_settings.bl_rna.properties["file_format"].enum_items.keys()
    if "FFMPEG" in formatos:
        img_settings.file_format = "FFMPEG"

    scene.render.ffmpeg.format = "MPEG4"
    scene.render.ffmpeg.codec = "H264"
    scene.render.ffmpeg.constant_rate_factor = "HIGH"
    scene.render.ffmpeg.ffmpeg_preset = "GOOD"
    if hasattr(scene.render.ffmpeg, "audio_codec"):
        scene.render.ffmpeg.audio_codec = "NONE"

    scene.render.filepath = ruta_temporal_prefijo
    return scene.frame_start, scene.frame_end, fps


# ---------------------------------------------------------------------------
# Flujo principal de render por escenas
# ---------------------------------------------------------------------------

def parsear_argumentos_cli():
    """Lee --guion, --frame-unico <N> y --salida-dir <carpeta> desde la línea de comandos."""
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    ruta_def = "guion.json" if os.path.exists(os.path.join(dir_proyecto, "guion.json")) else "guion_prueba.json"
    opts = {
        "guion": ruta_def,
        "frame_unico": None,
        "salida_dir": None,
    }
    argv = sys.argv
    if "--" in argv:
        args_usuario = argv[argv.index("--") + 1:]
        idx = 0
        while idx < len(args_usuario):
            arg = args_usuario[idx]
            if arg in ("--guion", "-g") and idx + 1 < len(args_usuario):
                opts["guion"] = args_usuario[idx + 1]
                idx += 2
                continue
            if arg.startswith("--guion="):
                opts["guion"] = arg.split("=", 1)[1]
                idx += 1
                continue
            if arg in ("--frame-unico", "--solo-frame") and idx + 1 < len(args_usuario):
                opts["frame_unico"] = int(args_usuario[idx + 1])
                idx += 2
                continue
            if arg.startswith("--frame-unico="):
                opts["frame_unico"] = int(arg.split("=", 1)[1])
                idx += 1
                continue
            if arg == "--salida-dir" and idx + 1 < len(args_usuario):
                opts["salida_dir"] = args_usuario[idx + 1]
                idx += 2
                continue
            if not arg.startswith("-"):
                opts["guion"] = arg
            idx += 1
    return opts


def obtener_ruta_guion():
    return parsear_argumentos_cli()["guion"]


def despejar_props_guion(props, actores, escenario, inicio, fin):
    """Reubica los objetos de suelo que invaden el recorrido de los actores."""
    from assets.escenarios.metadatos import WAYPOINTS_POR_ESCENARIO

    if not props or not actores:
        return
    escena = bpy.context.scene
    recorrido = []
    for frame in range(inicio, fin + 1):
        escena.frame_set(frame)
        recorrido.extend(p["root"].location.xy.copy() for p in actores)
    escena.frame_set(inicio)
    sitios = list(WAYPOINTS_POR_ESCENARIO[escenario].values())
    ocupados = []
    for objeto in props:
        origen = objeto.location.xy.copy()
        radio = max(
            (((h.matrix_world @ Vector(v)).xy - origen).length
             for h in objeto.children_recursive if h.type == "MESH" for v in h.bound_box),
            default=0.3,
        )
        candidatos = [origen] + sorted(
            (Vector(pos[:2]) for pos in sitios), key=lambda punto: (punto - origen).length
        )
        for punto in candidatos:
            if any((punto - pos).length < radio + 1.0 for pos in recorrido):
                continue
            if any((punto - pos).length < radio + otro for pos, otro in ocupados):
                continue
            objeto.location.xy = punto
            ocupados.append((punto, radio))
            break
        else:
            if objeto.get("generado"):
                # Priorizar separación incluso cuando el radio de una criatura excede el decorado.
                def holgura(punto):
                    personas = min((punto - p).length - 1 for p in recorrido)
                    return min([personas, *((punto - p).length - r for p, r in ocupados)])
                mejor = max(candidatos, key=holgura)
                objeto.location.xy = mejor
                ocupados.append((mejor, radio))
                print(f"[Props] {objeto.name} se conserva en el punto de mayor separación.")
                continue
            print(f"[Props] Sin waypoint libre para {objeto.name}, se omite del plano.")
            for pieza in objeto.children_recursive:
                pieza.hide_render = True


def colocar_conversacion(grupo):
    """Conserva el centro de los waypoints y abre la formación hacia la cámara (-Y)."""
    cantidad = len(grupo)
    centro = sum((p["root"].location for p in grupo), Vector((0, 0, 0))) / cantidad
    radio = .85 if cantidad == 2 else min(2.2, 1.65 + .45*(cantidad-3))
    for i, partes in enumerate(grupo):
        angulo = math.pi * (i/(cantidad-1) - .5)
        dx, dy = radio*math.sin(angulo), radio*math.cos(angulo)
        root = partes["root"]
        root.location = (centro.x + dx, centro.y + dy, 0)
        # El frente local es -Y. Girarlo hacia el vector (-dx, -dy).
        root.rotation_euler = (0, 0, math.atan2(-dx, dy))
    bpy.context.view_layer.update()


def _obturador_eventos(escena, cfg, inicio, fin, fps):
    """En un encogimiento de 9 frames la cabeza puede recorrer 150 px por frame."""
    if not escena.render.use_motion_blur:
        return
    base = escena.render.motion_blur_shutter
    valores = {}
    for e in cfg.get("eventos_visuales", []):
        centro = fotograma(e, cfg, inicio, fin, fps)
        if e["tipo"] == "interactuar_prop":
            a, b, minimo = centro, centro+round(.36*fps), .11
        elif e["tipo"] in ("aparecer", "desaparecer", "teletransportar"):
            a, b = tramo_evento(e, centro, inicio, fin, fps)
            minimo = .035
        else:
            continue
        for f in range(max(inicio, a-3), min(fin, b+3)+1):
            peso = max(0, a-f, f-b)/3
            valor = minimo+(base-minimo)*peso*peso*(3-2*peso)
            valores[f] = min(valores.get(f, base), valor)
    for f, valor in sorted(valores.items()):
        escena.render.motion_blur_shutter = valor
        escena.keyframe_insert(data_path="render.motion_blur_shutter", frame=f)


def _accion_camara(cfg, objetivos, inicio, fin, fps):
    """Usar los mismos IDs, marcas de voz y tramos recortados de efectos_visuales."""
    actores, props, acentos, impactos, gestos = [], [], set(), set(), set()
    for e in cfg.get("eventos_visuales", []):
        if e.get("objetivo") == OBJETIVO_ENTORNO:
            f = fotograma(e, cfg, inicio, fin, fps)
            if e["tipo"] in ("temblar", "brillar"):
                impactos.add(f)
            acentos.add(f)
            continue
        info = objetivos.get(e["objetivo"])
        if not info:
            continue
        actor = info.get("partes")
        if actor and actor not in actores:
            actores.append(actor)
        if "objeto" in info:
            props.append(info["objeto"])
        tipo = e["tipo"]
        f = fotograma(e, cfg, inicio, fin, fps)
        if tipo == "interactuar_prop" and actor:
            prop = actor.get("prop_objeto")
            if not prop or prop.get("tipo_prop") != e["prop"]:
                prop = objetivos.get(e["prop"], {}).get("objeto")
            if prop:
                props.append(prop)
            gestos.add(min(fin, f + round(.36*fps)) if e.get("accion") != "soltar" else f)
            continue
        if tipo in ("desaparecer", "aparecer", "teletransportar", "caer"):
            a, b = tramo_evento(e, f, inicio, fin, fps)
            f = b if tipo == "caer" else (a+b)//2
            impactos.add(f)
        elif tipo == "temblar":
            impactos.add(f)
        acentos.add(f)
    if cfg.get("sfx") in ("bonk", "door_slam", "suspense_hit", "crowd_gasp"):
        impactos.add(min(fin, max(inicio, inicio+round(float(cfg.get("inicio_sfx") or 0)*fps))))
    elif not impactos and re.search(r"\b(golpe|golpeó|explosión|explotó|susto|portazo)\b", str(cfg.get("texto", "")), re.I):
        impactos.add(min(acentos) if acentos else (inicio+fin)//2)
    return actores, list(dict.fromkeys(props)), sorted(acentos or gestos), sorted(impactos)


def _punto_foco_emergencia(sujeto, grafo):
    if "cabeza" in sujeto and sujeto["cabeza"] is not None:
        obj_c = sujeto["cabeza"].evaluated_get(grafo)
        return obj_c.matrix_world @ Vector((0.0, -0.05, 0.16))
    if "torso" in sujeto and sujeto["torso"] is not None:
        obj_t = sujeto["torso"].evaluated_get(grafo)
        return obj_t.matrix_world @ Vector((0.0, 0.0, 0.58))
    raiz_orig = sujeto["root"]
    esquinas = []
    for orig in (raiz_orig, *raiz_orig.children_recursive):
        ev = orig.evaluated_get(grafo)
        if ev.type == "MESH" and not ev.hide_render:
            esquinas.extend(ev.matrix_world @ Vector(v) for v in ev.bound_box)
    if esquinas:
        z_min = min(p.z for p in esquinas)
        z_max = max(p.z for p in esquinas)
        cx = sum(p.x for p in esquinas) / len(esquinas)
        cy = sum(p.y for p in esquinas) / len(esquinas)
        return Vector((cx, cy, z_min + 0.68 * (z_max - z_min)))
    return raiz_orig.evaluated_get(grafo).matrix_world.translation + Vector((0.0, 0.0, 1.30))


def _camara_emergencia_centrada(escena, camara, sujeto, inicio, fin, limites=None):
    """Último recurso seguro: coloca la cámara centrada dentro de límites mirando al protagonista."""
    datos = camara.data
    camara.animation_data_clear()
    datos.animation_data_clear()
    lente_em = 26.0
    datos.lens = lente_em

    capa = bpy.context.view_layer
    escena.frame_set((inicio + fin) // 2)
    capa.update()
    grafo = capa.depsgraph
    foco_medio = _punto_foco_emergencia(sujeto, grafo)
    raiz_sujeto = sujeto["root"]
    familia_sujeto = {raiz_sujeto, *raiz_sujeto.children_recursive}

    if limites:
        x0, x1 = float(limites["x"][0]), float(limites["x"][1])
        y0 = float(limites.get("y_min", foco_medio.y - 6.0))
        y1 = float(limites.get("y_max", foco_medio.y + 3.0))
        z0 = max(0.75, float(limites.get("z_min", 0.35)) + 0.20)
        z1 = max(z0 + 0.15, float(limites["z_max"]) - 0.18)
    else:
        x0, x1 = foco_medio.x - 3.2, foco_medio.x + 3.2
        y0, y1 = foco_medio.y - 4.8, foco_medio.y + 4.8
        z0, z1 = 1.10, 2.55

    cx, cy = 0.5 * (x0 + x1), 0.5 * (y0 + y1)
    mx = min(0.32, max(0.05, (x1 - x0) * 0.12))
    my = min(0.40, max(0.05, (y1 - y0) * 0.10))
    xs = (
        cx,
        max(x0 + mx, min(x1 - mx, foco_medio.x)),
        x0 + 0.28 * (x1 - x0),
        x0 + 0.72 * (x1 - x0),
        x0 + mx,
        x1 - mx,
    )
    ys = (
        cy,
        max(y0 + my, min(y1 - my, foco_medio.y - 2.7)),
        max(y0 + my, min(y1 - my, foco_medio.y + 2.7)),
        y0 + 0.32 * (y1 - y0),
        y0 + 0.68 * (y1 - y0),
        y0 + my,
        y1 - my,
    )
    zs = (
        min(z1, max(z0, 1.62)),
        min(z1, max(z0, 2.12)),
        min(z1, max(z0, 1.24)),
        z1,
    )

    mejor_pos = Vector((cx, cy, min(z1, max(z0, 1.62))))
    mejor_nota = None
    for pz in zs:
        for py in ys:
            for px in xs:
                dist_xy = math.hypot(px - foco_medio.x, py - foco_medio.y)
                if dist_xy < 0.65:
                    continue
                cand = Vector((px, py, pz))
                libre_col = not colision_tramo_manual(escena, datos, cand, cand, lente_em)
                rayo = foco_medio - cand
                hit, _, _, _, pieza, _ = escena.ray_cast(
                    grafo, cand, rayo.normalized(), distance=max(0.1, rayo.length - 0.08)
                )
                visible = (not hit) or (getattr(pieza, "original", pieza) in familia_sujeto)
                nota = (
                    1 if libre_col else 0,
                    1 if visible else 0,
                    -abs(dist_xy - 2.75) - 0.35 * math.hypot(px - cx, py - cy) - 0.25 * abs(pz - 1.62),
                )
                if mejor_nota is None or nota > mejor_nota:
                    mejor_nota = nota
                    mejor_pos = cand

    ruta = []
    for f in range(inicio, fin + 1):
        escena.frame_set(f)
        foco_f = _punto_foco_emergencia(sujeto, capa.depsgraph)
        vec = foco_f - mejor_pos
        if vec.length < 1e-4:
            vec = Vector((0.0, 1.0, 0.0))
        rot = vec.to_track_quat("-Z", "Y").to_euler()
        ruta.append((mejor_pos.copy(), rot, lente_em, max(datos.clip_start, vec.length)))

    animar_trayectoria(camara, range(inicio, fin + 1), ruta)
    camara.data.dof.aperture_fstop = 4.0
    escena.camera = camara
    escena.frame_set(inicio)
    print(
        f"[Cámara] AVISO: usando posición segura centrada de emergencia en "
        f"({mejor_pos.x:.2f}, {mejor_pos.y:.2f}, {mejor_pos.z:.2f}) mirando al protagonista."
    )
    return {
        "tipo_plano": "emergencia_centrada",
        "plano_usado": "emergencia_centrada",
        "uso_fallback": True,
        "posicion": tuple(mejor_pos),
        "posicion_final": tuple(mejor_pos),
        "lens": lente_em,
        "angulo_relativo": 0,
        "coseno_frontal_minimo": 0.0,
        "obstaculo_evitado": True,
        "obstaculos_evitados": [],
        "frames_verificados": len(ruta),
        "trayectoria_despejada": bool(mejor_nota and mejor_nota[:2] == (1, 1)),
        "movimiento_usado": "estatico",
    }


def configurar_plano_seguro(cfg, actores, objetivos, inicio, fin, limites=None, indice=1):
    escena = bpy.context.scene
    datos = bpy.data.cameras.new("CamaraShort")
    camara = bpy.data.objects.new("CamaraShort", datos)
    escena.collection.objects.link(camara)
    escena.camera = camara
    if not cfg.get("tipo_plano") or not cfg.get("objetivo_camara"):
        dirigir_escenas([cfg])
    plano = cfg["tipo_plano"]
    es_alto_unico = bool(cfg.get("_plano_alto_unico")) and es_plano_alto(plano)
    if es_plano_alto(plano) and not es_alto_unico:
        plano = "contrapicado" if indice % 2 == 0 else "plano_accion_3_4"
    datos.clip_end = 350
    if es_alto_unico and len(actores) >= 6:
        datos.lens = 24
    foco = objetivos.get(cfg["objetivo_camara"], {})
    sujeto = foco.get("partes") or ({"root": foco["objeto"]} if "objeto" in foco else actores[0])
    conversacion = bool(cfg.get("conversacion_entre") or (cfg.get("tipo_voz") == "personaje" and len(actores) >= 2))
    fps = escena.render.fps / escena.render.fps_base
    protagonistas, props, acentos, impactos = _accion_camara(cfg, objetivos, inicio, fin, fps)
    for entidad in objetivos.values():
        objeto = entidad.get("objeto")
        if objeto and objeto.get("generado") and objeto not in props:
            props.append(objeto)
    if "objeto" in foco and foco["objeto"] not in props and not acentos:
        props.append(foco["objeto"])
    # Incorporar también props importantes de historia cercanos al sujeto (no el mobiliario de relleno)
    if not es_alto_unico and not conversacion and "partes" in foco:
        pos_sujeto = foco["partes"]["root"].location.xy
        if foco["partes"].get("prop_objeto") is not None and foco["partes"]["prop_objeto"] not in props:
            props.append(foco["partes"]["prop_objeto"])
        for info_obj in objetivos.values():
            if info_obj.get("tipo") != "objeto":
                continue
            obj_cand = info_obj["objeto"]
            if obj_cand.get("_fallback") or not obj_cand.get("tipo_prop") or obj_cand in props:
                continue
            if (obj_cand.matrix_world.translation.xy - pos_sujeto).length <= 3.6:
                props.append(obj_cand)
                break
    # En la mano el objeto ya pertenece al árbol del actor. En el suelo o tras
    # soltarlo se mide como otra familia, incluso si cambia de padre por constraint.
    for actor in actores:
        if actor.get("prop_objeto") in props and actor not in protagonistas:
            protagonistas.append(actor)
    if props and (acentos or any(o.get("clase") == "criatura" for o in props)) and not protagonistas and actores:
        protagonistas.append(sujeto if "partes" in foco else actores[0])
    if protagonistas:
        actores = protagonistas
        sujeto = actores[0]
        if plano not in ("espalda", "contrapicado", "plano_contrapicado"):
            plano = "interaccion" if props else ("plano_americano" if plano == "plano_americano" else "plano_entero")
    elif es_alto_unico:
        # En el único plano alto permitido, encuadrar el núcleo poblado alrededor del protagonista
        # para mostrar personajes, vecinos y decoración sin abrir a descampados lejanos.
        pos_base = sujeto["root"].location.xy
        cercanos = [a for a in actores if (a["root"].location.xy - pos_base).length <= 7.8]
        actores = cercanos if len(cercanos) >= 4 else actores[:10]
    elif (plano in ("primer_plano", "detalle", "plano_entero", "espalda", "contrapicado",
                    "plano_contrapicado", "plano_accion_3_4", "plano_americano", "plano_medio_amplio")
          or foco.get("tipo") in ("objeto", "mascota")):
        actores = [sujeto]
    elif plano == "plano_medio":
        actores = [sujeto] + [a for a in actores if a is not sujeto][:1]
        if conversacion and len(actores) >= 2:
            plano = "dialogo"
    multitud = es_alto_unico and len(actores) >= 6
    if multitud and plano == "plano_general":
        plano = "multitud"
    movimiento = movimiento_escena(cfg)
    lado = -1 if (conversacion and indice % 2 == 0) or cfg.get("movimiento") == "paneo_izq" else 1
    if plano == "interaccion":
        datos.lens = 60
        lado = -1
    # Mantener el encuadre también al buscar una solución estática.
    resultado = posicionar_camara_segura(
        camara, actores, tipo_plano=plano, frame_inicio=inicio, frame_fin=fin,
        escena=escena, movimiento=movimiento, props=props, acentos=acentos, impactos=impactos,
        limites=limites, lado=lado, orden_respaldo=(),
    )

    def _limpiar_anim_camara():
        camara.animation_data_clear()
        datos.animation_data_clear()

    # Si 'interaccion' no encuentra posición física libre (p. ej. puerta_hospital u obstáculo en interior),
    # probar automáticamente alternativas más compactas dentro de limites_camara antes de rendirse.
    if plano == "interaccion" and (
        resultado["plano_usado"] == "camara_actual" or not resultado.get("trayectoria_despejada")
    ):
        pos_suj_xy = sujeto["root"].location.xy
        props_cercanos = [
            pr for pr in props
            if pr is sujeto.get("prop_objeto") or (pr.matrix_world.translation.xy - pos_suj_xy).length <= 1.85
        ]
        intentos_compactos = [
            ("interaccion", ("plano_medio", "medio_elevado"), [sujeto] if len(actores) == 1 else actores, props, -lado, 35.0),
            ("plano_medio", ("medio_elevado", "primer_plano", "espalda"), [sujeto], props_cercanos, -lado, 34.0),
            ("plano_medio", ("medio_elevado", "primer_plano", "espalda"), [sujeto], (), lado, 34.0),
            ("plano_medio", ("medio_elevado", "primer_plano", "espalda"), [sujeto], (), -lado, 34.0),
            ("primer_plano", (), [sujeto], (), -lado, 40.0),
            ("primer_plano", (), [sujeto], (), lado, 40.0),
        ]
        mejor_alt = None
        if resultado["plano_usado"] != "camara_actual":
            mejor_alt = (
                (not resultado.get("trayectoria_despejada"), resultado.get("rayos_obstruidos", 999999)),
                None,
                resultado,
            )
        for pl_alt, resp_alt, act_alt, pr_alt, lado_alt, lens_alt in intentos_compactos:
            _limpiar_anim_camara()
            datos.lens = lens_alt
            cand_res = posicionar_camara_segura(
                camara, act_alt, tipo_plano=pl_alt, frame_inicio=inicio, frame_fin=fin,
                escena=escena, movimiento=movimiento, props=pr_alt, acentos=acentos, impactos=impactos,
                limites=limites, lado=lado_alt, orden_respaldo=resp_alt,
            )
            if cand_res["plano_usado"] == "camara_actual":
                continue
            if cand_res.get("trayectoria_despejada"):
                resultado = cand_res
                mejor_alt = None
                break
            clave_alt = (not cand_res.get("trayectoria_despejada"), cand_res.get("rayos_obstruidos", 999999))
            if mejor_alt is None or clave_alt < mejor_alt[0]:
                mejor_alt = (clave_alt, (pl_alt, resp_alt, act_alt, pr_alt, lado_alt, lens_alt), cand_res)
        else:
            if mejor_alt is not None:
                if mejor_alt[1] is not None:
                    pl_alt, resp_alt, act_alt, pr_alt, lado_alt, lens_alt = mejor_alt[1]
                    _limpiar_anim_camara()
                    datos.lens = lens_alt
                    resultado = posicionar_camara_segura(
                        camara, act_alt, tipo_plano=pl_alt, frame_inicio=inicio, frame_fin=fin,
                        escena=escena, movimiento=movimiento, props=pr_alt, acentos=acentos, impactos=impactos,
                        limites=limites, lado=lado_alt, orden_respaldo=resp_alt,
                    )
                else:
                    _limpiar_anim_camara()
                    datos.lens = 60.0
                    resultado = posicionar_camara_segura(
                        camara, actores, tipo_plano=plano, frame_inicio=inicio, frame_fin=fin,
                        escena=escena, movimiento=movimiento, props=props, acentos=acentos, impactos=impactos,
                        limites=limites, lado=lado, orden_respaldo=(),
                    )

    # El estático ya minimiza las oclusiones del grupo en TODOS los frames.
    # Reducir el reparto solo si no existe espacio físico para la cámara.
    if resultado["plano_usado"] == "camara_actual" and len(actores) > 1 and not conversacion and not acentos:
        # Si todo el grupo queda oculto, buscar un encuadre libre del protagonista
        # manteniendo el mismo tipo de plano / distancia similar (sin forzar primer_plano).
        _limpiar_anim_camara()
        plano_sujeto = plano if plano != "primer_plano" else "plano_medio_amplio"
        resultado = posicionar_camara_segura(
            camara, [sujeto], tipo_plano=plano_sujeto, frame_inicio=inicio, frame_fin=fin,
            escena=escena, orden_respaldo=(), limites=limites, props=props,
        )
    if resultado["plano_usado"] == "camara_actual":
        # Intentar encuadres compactos del protagonista sin props lejanos antes del respaldo centrado.
        for lado_em in (lado, -lado):
            _limpiar_anim_camara()
            datos.lens = 32.0
            resultado = posicionar_camara_segura(
                camara, [sujeto], tipo_plano="plano_medio", frame_inicio=inicio, frame_fin=fin,
                escena=escena, movimiento=movimiento, orden_respaldo=("medio_elevado", "primer_plano", "espalda"),
                limites=limites, lado=lado_em, props=(),
            )
            if resultado["plano_usado"] != "camara_actual":
                break
    if resultado["plano_usado"] == "camara_actual":
        # Último recurso: posición segura centrada dentro de límites mirando al protagonista sin abortar el render.
        resultado = _camara_emergencia_centrada(escena, camara, sujeto, inicio, fin, limites)
    print(f"[Cámara] {plano} -> {resultado['plano_usado']}, libre={resultado['trayectoria_despejada']}, "
          f"{resultado['movimiento_usado']}, ángulo={resultado['angulo_relativo']}, "
          f"acentos={acentos}, impactos={impactos}")
    escena.frame_set(inicio)
    return resultado


_ACCIONES_CON_DESTINO_FALLBACK = ("perseguir", "caminar_a", "correr_a", "girar_hacia", "patear")

_EXPRESIONES_FALLBACK_EMOCION = {
    "feliz": ("sonrisa_suave", "feliz_abierta", "emocionado", "risa_carcajada", "guino"),
    "sorprendido": ("sorprendido", "shock", "confundido", "nervioso", "asustado"),
    "enfadado": ("enfadado", "furioso", "sospecha", "preocupado", "nervioso"),
    "neutral": ("pensativo", "sospecha", "sonrisa_suave", "confundido", "preocupado", "aburrido"),
}

_EXPRESIONES_FALLBACK_ACCION = {
    "asustarse": ("asustado", "aterrorizado", "shock", "nervioso"),
    "celebrar": ("emocionado", "feliz_abierta", "risa_carcajada"),
    "pensar": ("pensativo", "confundido", "sospecha"),
    "cruzar_brazos": ("enfadado", "sospecha", "aburrido", "furioso"),
    "mirar_lados": ("sospecha", "nervioso", "sorprendido", "confundido"),
    "senalar": ("emocionado", "sorprendido", "enfadado", "sospecha"),
    "senalar_lado": ("sorprendido", "emocionado", "sospecha"),
    "saludar": ("sonrisa_suave", "feliz_abierta", "guino"),
}

CATALOGO_ANIMACIONES = dict(listar_animaciones())
_SIN_BUCLE = {HUSH, "desmayarse", "caer_suelo", "reverencia", "mirar_atras_asustado", "congelarse"}

_ANIMACIONES_FALLBACK_ACCION = {
    "hablar": ("hablar_alterado", "asentir", "encogerse_hombros", "senalar_frente", "hablar_normal"),
    "gesticular": ("hablar_alterado", "encogerse_hombros", "llamar_mano", "negar_cabeza"),
    "senalar": ("senalar_frente", "senalar_arriba", "llamar_mano"),
    "senalar_lado": ("senalar_frente", "mirar_lados", "llamar_mano"),
    "asustarse": ("susto_salto", "temblar_miedo", "retroceder_miedo", "taparse_cara",
                  "mirar_atras_asustado", "taparse_ojos", "congelarse"),
    "celebrar": ("celebrar_brazos_arriba", "saltar_alegria", "aplaudir", "reirse_fuerte", "celebrar_saltando"),
    "pensar": ("pensar_barbilla", "encogerse_hombros", "mirar_lados", "rascarse_cabeza"),
    "cruzar_brazos": ("enfadarse_puno", "negar_cabeza", "mirar_lados"),
    "mirar_lados": ("mirar_lados", "espiar_sigilo", "pensar_barbilla"),
    "saludar": ("saludar", "llamar_mano", "asentir", "reverencia"),
    "saltar": ("saltar", "saltar_alegria", "susto_salto", "saltar_en_un_pie"),
    "caminar": ("caminar", "espiar_sigilo", "caminar_agachado"),
    "idle": ("pensar_barbilla", "mirar_lados", "asentir", "encogerse_hombros", "idle_respirar"),
}

_ANIMACIONES_FALLBACK_EMOCION = {
    "feliz": ("celebrar_brazos_arriba", "aplaudir", "reirse_fuerte", "saludar", "asentir"),
    "sorprendido": ("susto_salto", "mirar_lados", "encogerse_hombros", "hablar_alterado"),
    "enfadado": ("enfadarse_puno", "negar_cabeza", "senalar_frente", "hablar_alterado"),
    "neutral": ("pensar_barbilla", "asentir", "mirar_lados", "encogerse_hombros", "saludar"),
}

_COLORES_ACCESORIOS_FALLBACK = ("#2563EB", "#DC2626", "#0EA5E9", "#16A34A", "#F59E0B", "#7C3AED", "#1F2937")

_PROPS_ESCENA_POR_ESCENARIO = {
    "pueblo": ("banco_urbano", "maceta", "buzon", "caja_madera", "cono_trafico", "papelera"),
    "gran_calle": ("cono_trafico", "buzon", "papelera", "macetero_urbano", "barril", "caja_madera"),
    "parque": ("banco_parque", "papelera_parque", "carrito_helados", "maceta", "caja_misteriosa"),
    "playa": ("sombrilla", "castillo_arena", "tabla_surf", "tumbona", "toalla", "coco"),
    "campo_futbol": ("cono_trafico", "trofeo", "banco_espera", "botella", "caja_madera"),
    "tienda": ("caja_organizadora", "bolsa_compra", "caja_cereales", "tarro", "radio", "maceta"),
    "aula": ("cuaderno", "libro", "caja_organizadora", "papelera", "reloj_pared"),
    "hospital": ("silla_acompanante", "maceta", "papelera", "cuaderno"),
    "mansion": ("pedestal", "anfora", "maceta_lujo", "caja_misteriosa", "trofeo"),
    "banco": ("macetero_banco", "cordon_vip", "lingote", "caja_misteriosa", "papelera"),
    "prision": ("barril", "caja_madera", "cubo_basura", "bandeja", "linterna"),
    "cuarto": ("caja_misteriosa", "libro", "radio", "lampara_mesa", "mochila", "regalo"),
}

_PROPS_ESCENA_GLOBAL_FALLBACK = (
    "caja_misteriosa", "maceta", "caja_madera", "regalo", "papelera", "cono_trafico", "mochila", "trofeo",
)


def _hash_estable(*partes):
    texto = "|".join(str(p or "").strip().lower() for p in partes)
    return sum((i + 1) * ord(ch) for i, ch in enumerate(texto))


def _elegir_accesorios_fallback(nombre_p, es_nino, idx_p, semilla_base):
    catalogo = listar_accesorios()
    slot_por_acc = {acc: slot for slot, nombres in catalogo.items() for acc in nombres}
    nom = str(nombre_p or "").strip().lower()

    candidatos_rol = []
    if es_nino or any(k in nom for k in ("nino", "niño", "chico", "escolar", "kid")):
        candidatos_rol = [("mochila_espalda", "gorra_atras"), ("gorro_lana", "mochila_espalda"), ("auriculares", "mochila_espalda")]
    elif any(k in nom for k in ("vendedor", "tend", "cajero", "oficin", "profesor", "doctor", "medico", "alcalde")):
        candidatos_rol = [("gafas_normales", "chaleco"), ("corbata", "gafas_normales"), ("chaqueta_abierta", "gafas_normales")]
    elif any(k in nom for k in ("abuel", "ancian", "viejo", "vieja", "dona", "doña")):
        candidatos_rol = [("sombrero_elegante", "bufanda"), ("gafas_normales", "bufanda"), ("sombrero_elegante", "gafas_normales")]
    else:
        candidatos_rol = [
            ("gafas_sol", "chaqueta_abierta"),
            ("gorra_atras", "mochila_espalda"),
            ("sombrero_elegante", "bufanda"),
            ("auriculares", "chaleco"),
            ("gafas_normales", "corbata"),
            ("gorro_lana", "bufanda"),
        ]

    h = _hash_estable(nom, "acc") if nom else (_hash_estable("acc", semilla_base) + idx_p)
    par = candidatos_rol[h % len(candidatos_rol)]
    seleccion = []
    slots_usados = set()
    for offset, acc_nom in enumerate(par):
        slot = slot_por_acc.get(acc_nom)
        if slot and slot not in slots_usados:
            slots_usados.add(slot)
            color = _COLORES_ACCESORIOS_FALLBACK[(h + offset * 2) % len(_COLORES_ACCESORIOS_FALLBACK)]
            seleccion.append({"nombre": acc_nom, "color": color})
    return seleccion


def aplicar_fallback_variedad_escena(escena_cfg, esc_canonico, indice_escena, gestos=None, caras=None):
    """
    Fallback de variedad suave para guiones incompletos: rellena expresion,
    animacion (sin pisar acciones con destino como 'perseguir'), accesorios
    (respetando es_nino frente a PEINADOS_SOLO_ADULTOS) y props_escena usando
    exclusivamente los catálogos de assets/.
    """
    copia_escena = dict(escena_cfg)
    expresiones_validas = set(listar_expresiones())
    animaciones_validas = set(CATALOGO_ANIMACIONES)
    if gestos:
        animaciones_validas.update(gestos.nombres)
    if caras:
        expresiones_validas.update(caras.nombres)
    props_catalogo = listar_props()
    props_escena_validos = {
        n for n, ficha in props_catalogo.items() if ficha.get("categoria") != "accesorio"
    }

    personajes_in = list(copia_escena.get("personajes") or [])
    personajes_out = []
    detalles = {"expresiones": [], "animaciones": [], "accesorios": [], "props_escena": []}
    usadas_exp = set()
    usadas_anim = set()

    for p_idx, p_raw in enumerate(personajes_in):
        if not isinstance(p_raw, dict):
            continue
        p = dict(p_raw)
        nombre_p = str(p.get("nombre") or p.get("rol") or f"personaje_{p_idx + 1}").strip().lower()
        es_nino = p.get("tipo") == "nino"
        accion = str(p.get("accion") or "").strip().lower()
        emocion = str(p.get("emocion") or "neutral").strip().lower()
        if emocion not in _EXPRESIONES_FALLBACK_EMOCION:
            emocion = "neutral"

        # Respetar es_nino para calvo_viejo y cualquier peinado solo de adultos
        if isinstance(p.get("pelo"), str) and es_nino and p["pelo"] in PEINADOS_SOLO_ADULTOS:
            p["pelo"] = "flequillo"
            if p.get("color_pelo") in ("gris_canoso", "blanco_viejo"):
                p["color_pelo"] = "castano_oscuro"

        # Fallback de accesorios si no se indicaron ni en 'accesorios' ni en 'accesorio' legado
        acc_lista = p.get("accesorios")
        sin_acc_modular = (not isinstance(acc_lista, list)) or len(acc_lista) == 0
        sin_acc_legado = not p.get("accesorio") and not p.get("usar_gorra") and not p.get("gorra")
        if sin_acc_modular and sin_acc_legado and not (p.get("atuendo") or p.get("ropa")):
            p["accesorios"] = _elegir_accesorios_fallback(nombre_p, es_nino, 0, _hash_estable(nombre_p))
            detalles["accesorios"].append((nombre_p, [a["nombre"] for a in p["accesorios"]]))

        # Fallback de expresion suave y variada
        exp_actual = p.get("expresion")
        if exp_actual not in expresiones_validas:
            pool_exp = list(_EXPRESIONES_FALLBACK_ACCION.get(accion, ()))
            for cand in _EXPRESIONES_FALLBACK_EMOCION[emocion]:
                if cand not in pool_exp:
                    pool_exp.append(cand)
            pool_exp = [e for e in pool_exp if e in expresiones_validas] or sorted(expresiones_validas)
            no_usadas = [e for e in pool_exp if e not in usadas_exp]
            elegibles = no_usadas or pool_exp
            elegida = elegibles[(indice_escena + p_idx + _hash_estable(nombre_p)) % len(elegibles)]
            p["expresion"] = elegida
            usadas_exp.add(elegida)
            detalles["expresiones"].append((nombre_p, elegida))
        else:
            usadas_exp.add(exp_actual)

        # Fallback de animacion solo si no es una acción con destino (para no perder perseguir/caminar_a/etc.)
        anim_actual = normalizar_animacion(p.get("animacion") or accion)
        if anim_actual in animaciones_validas:
            p["animacion"] = anim_actual
        tiene_destino = accion in _ACCIONES_CON_DESTINO_FALLBACK or bool(p.get("destino"))
        if anim_actual not in animaciones_validas and not tiene_destino:
            pool_anim = list(_ANIMACIONES_FALLBACK_ACCION.get(accion, ()))
            for cand in _ANIMACIONES_FALLBACK_EMOCION[emocion]:
                if cand not in pool_anim:
                    pool_anim.append(cand)
            pool_anim = [a for a in pool_anim if a in animaciones_validas] or sorted(animaciones_validas)
            no_usadas = [a for a in pool_anim if a not in usadas_anim]
            elegibles = no_usadas or pool_anim
            elegida = elegibles[(indice_escena + p_idx + _hash_estable(nombre_p, accion)) % len(elegibles)]
            p["animacion"] = elegida
            usadas_anim.add(elegida)
            detalles["animaciones"].append((nombre_p, elegida))
        elif anim_actual in animaciones_validas:
            usadas_anim.add(anim_actual)

        personajes_out.append(p)

    copia_escena["personajes"] = personajes_out

    # Fallback de props_escena cuando el guion omite o deja vacía la lista
    props_existentes = (
        copia_escena.get("props_escena")
        or copia_escena.get("objetos_escena")
        or copia_escena.get("props")
    )
    if (esc_canonico not in (PLANTA_MODULAR, "pueblo", "gran_calle", "parque", "playa", "campo_futbol")
            and not copia_escena.get("eventos_visuales")
            and not any(p.get("prop_mano") for p in personajes_out)
            and not (isinstance(props_existentes, list) and props_existentes)):
        from assets.escenarios.metadatos import WAYPOINTS_POR_ESCENARIO

        pool_props = [
            pr for pr in _PROPS_ESCENA_POR_ESCENARIO.get(esc_canonico, _PROPS_ESCENA_GLOBAL_FALLBACK)
            if pr in props_escena_validos
        ]
        if not pool_props:
            pool_props = [pr for pr in _PROPS_ESCENA_GLOBAL_FALLBACK if pr in props_escena_validos]
        wps_esc = list((WAYPOINTS_POR_ESCENARIO.get(esc_canonico) or {}).keys())
        wps_usados_actores = {
            str(p.get("waypoint") or "").strip().lower() for p in personajes_out if p.get("waypoint")
        }
        wps_libres = [w for w in wps_esc if w not in wps_usados_actores and w != "centro"] or wps_esc or ["derecha", "izquierda"]
        cantidad = min(2 if len(wps_libres) >= 2 else 1, len(pool_props))
        props_generados = []
        for k in range(cantidad):
            tipo_pr = pool_props[(indice_escena + k) % len(pool_props)]
            wp_pr = wps_libres[(indice_escena + k) % len(wps_libres)]
            rot_pr = float(((indice_escena * 17 + k * 45) % 90) - 45)
            props_generados.append({"tipo": tipo_pr, "waypoint": wp_pr, "rotacion_z": rot_pr, "_fallback": True})
        if props_generados:
            copia_escena["props_escena"] = props_generados
            detalles["props_escena"] = props_generados

    if any(detalles.values()):
        print(
            f"[Fallback variedad] Escena {indice_escena} ({esc_canonico}): "
            f"exp={detalles['expresiones']}, anim={detalles['animaciones']}, "
            f"acc={detalles['accesorios']}, props={detalles['props_escena']}"
        )

    return copia_escena


def renderizar_guion():
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    cli_opts = parsear_argumentos_cli()
    ruta_guion_arg = cli_opts["guion"]
    frame_unico = cli_opts["frame_unico"]
    ruta_guion = (
        ruta_guion_arg
        if os.path.isabs(ruta_guion_arg)
        else os.path.join(dir_proyecto, ruta_guion_arg)
    )

    if not os.path.exists(ruta_guion):
        raise FileNotFoundError(f"No se encontró el archivo de guion: {ruta_guion}")

    with open(ruta_guion, "r", encoding="utf-8") as f:
        guion = json.load(f)
    cabecera = guion if isinstance(guion, dict) else {}
    escenas = cabecera.get("escenas", guion)
    cabecera = completar_fichas(escenas, cabecera)
    gestos = catalogo_animaciones(escenas, cabecera)
    caras = catalogo_expresiones(escenas, cabecera)
    lugares = catalogo_escenarios(escenas, cabecera)
    ropa = catalogo_ropa(escenas, cabecera)
    vestibles = catalogo_accesorios(escenas, cabecera)
    modelos = catalogo_modelos(escenas, cabecera)
    from assets.escenarios.metadatos import resolver_nombre_escenario
    for escena in escenas:
        if not escena.get("eventos_visuales") and isinstance(escena.get("evento_visual"), dict):
            escena["eventos_visuales"] = [escena["evento_visual"]]
        if isinstance(escena.get("eventos_visuales"), list) and escena["eventos_visuales"]:
            slug_esc = slug_valido(escena.get("escenario"))
            esc_ev = PLANTA_MODULAR if lugares.datos(slug_esc) else resolver_nombre_escenario(
                escena.get("escenario"), respaldo=lugares.respaldos.get(slug_esc, "pueblo")
            )
            escena["eventos_visuales"] = materializar_eventos_visuales(
                escena["eventos_visuales"], escena, esc_ev, modelos=modelos
            )
        vincular_props(escena)
    dirigir_escenas(escenas)

    ruta_modelo_base = os.path.join(dir_proyecto, "assets", "personaje_base.blend")
    ruta_perro_base = os.path.join(dir_proyecto, "assets", "perro_base.blend")
    asegurar_modelo_base(ruta_modelo_base)
    asegurar_perro_base(ruta_perro_base)

    if cli_opts["salida_dir"]:
        output_dir = (
            cli_opts["salida_dir"]
            if os.path.isabs(cli_opts["salida_dir"])
            else os.path.join(dir_proyecto, cli_opts["salida_dir"])
        )
    else:
        output_dir = os.path.join(dir_proyecto, "output")
    os.makedirs(output_dir, exist_ok=True)

    if not escenas:
        raise RuntimeError("Guion sin escenas para renderizar")

    # Limpiar clips previos solo en modo vídeo completo
    if frame_unico is None:
        for clip_viejo in glob.glob(os.path.join(output_dir, "escena_*.mp4")):
            os.remove(clip_viejo)
        for tmp_viejo in glob.glob(os.path.join(output_dir, "_tmp_escena_*.mp4")):
            os.remove(tmp_viejo)

    planos_altos_usados = 0
    for idx, escena_cfg in enumerate(escenas, start=1):
        # Salvaguarda global en producción: nunca permitir más de MAX_PLANOS_ALTOS (1) plano alto por vídeo
        pide_alto_esc = (
            es_plano_alto(escena_cfg.get("tipo_plano"))
            or es_plano_alto(escena_cfg.get("camara"))
            or bool(escena_cfg.get("_plano_alto_unico"))
            or any(
                isinstance(pl, dict) and es_plano_alto(pl.get("camara") or pl.get("punto_vista") or pl.get("angulo"))
                for pl in (escena_cfg.get("planos_camara") or escena_cfg.get("secuencia_camaras") or ())
            )
        )
        if pide_alto_esc:
            if planos_altos_usados < MAX_PLANOS_ALTOS and not escena_cfg.get("eventos_visuales"):
                planos_altos_usados += 1
                escena_cfg["_plano_alto_unico"] = True
            else:
                escena_cfg.pop("_plano_alto_unico", None)
                reemplazo_calle = "contrapicado" if idx % 2 == 0 else "plano_accion_3_4"
                if es_plano_alto(escena_cfg.get("tipo_plano")):
                    escena_cfg["tipo_plano"] = reemplazo_calle
                    escena_cfg["plano"] = reemplazo_calle
                if es_plano_alto(escena_cfg.get("camara")):
                    escena_cfg["camara"] = "lateral_bajo"
                for clave_seq in ("planos_camara", "secuencia_camaras", "cortes_camara"):
                    for pl in (escena_cfg.get(clave_seq) or ()):
                        if isinstance(pl, dict) and es_plano_alto(pl.get("camara") or pl.get("punto_vista") or pl.get("angulo")):
                            pl["camara"] = "lateral_bajo"
        nombre_escena = escena_cfg.get("id") if frame_unico is not None and escena_cfg.get("id") else f"escena_{idx}"
        ruta_mp4_final = os.path.join(output_dir, f"{nombre_escena}.mp4")
        prefijo_tmp = os.path.join(output_dir, f"_tmp_{nombre_escena}_")

        resumen_cam = escena_cfg.get("plano") or escena_cfg.get("planos_camara") or escena_cfg.get("camara", "medio")
        print(
            f"\n=== Preparando {nombre_escena} "
            f"(escenario={escena_cfg.get('escenario')}, camara={resumen_cam}) ==="
        )

        # 1. Limpiar escena antes de cada plano conservando shaders compartidos ya compilados
        global _CONSERVAR_MATERIALES_COMPARTIDOS
        _CONSERVAR_MATERIALES_COMPARTIDOS = idx > 1
        try:
            limpiar_escena()
        finally:
            _CONSERVAR_MATERIALES_COMPARTIDOS = False

        # 2. Configurar tiempos y parámetros EEVEE + AgX
        duracion = float(escena_cfg.get("duracion", 3))
        evento = evento_escena(escena_cfg)
        if evento:
            duracion = max(duracion, evento.inicio + evento.duracion)
        f_ini, f_fin, fps = configurar_render_eevee(duracion, prefijo_tmp)

        # 3. Las recetas incluyen la iluminación en el intento que se valida y guarda.
        modo_luz, esc_canonico, info_esc = construir_escenario(
            escena_cfg.get("escenario", "pueblo"),
            frame_fin=f_fin,
            lugares=lugares,
        )
        if "planta" in info_esc:
            esc_canonico = info_esc["planta"]
        else:
            configurar_iluminacion(modo=modo_luz)
        eventos = preparar_eventos(escena_cfg, esc_canonico, modelos)
        interacciones = [e for e in eventos if e["tipo"] == "interactuar_prop"]
        manipulados = {e["prop"] for e in interacciones}
        objetivos_eventos = {e["objetivo"] for e in eventos}
        escena_cfg = aplicar_fallback_variedad_escena(escena_cfg, esc_canonico, idx, gestos, caras)
        if info_esc.get("respaldo_modular"):
            # El guion ya resolvió los waypoints a coordenadas de la planta modular.
            # Ajustarlas al suelo y los obstáculos del escenario sustituto.
            from assets.escenarios.metadatos import resolver_waypoint_escenario
            for actor in escena_cfg["personajes"]:
                if "posicion" in actor:
                    actor["posicion"] = resolver_waypoint_escenario(esc_canonico, actor["posicion"])

        # Registro unificado de entidades enfocables por nombre
        objetivos_enfoque = {}
        for nom_obj, obj_esc in (info_esc.get("objetos") or {}).items():
            if obj_esc is not None:
                objetivos_enfoque[nom_obj.strip().lower()] = {
                    "tipo": "objeto",
                    "objeto": obj_esc,
                }

        # Animar pelota_futbol si el guion incluye configuración de movimiento/posición
        pelota_obj = (info_esc.get("objetos") or {}).get("pelota_futbol")
        if pelota_obj is not None and "pelota_futbol" in escena_cfg:
            animar_pelota_futbol(
                pelota_obj=pelota_obj,
                cfg_pelota=escena_cfg["pelota_futbol"],
                frame_inicio=f_ini,
                frame_fin=f_fin,
            )

        # 3b. Instanciar props opcionales de ambiente en el escenario ('props_escena' / 'props')
        props_suelo = []
        props_esc_raw = escena_cfg.get("props_escena") or escena_cfg.get("objetos_escena") or escena_cfg.get("props")
        if isinstance(props_esc_raw, list) and props_esc_raw:
            from assets.escenarios.metadatos import resolver_waypoint_escenario

            col_props = bpy.data.collections.new("Props_Escena")
            bpy.context.scene.collection.children.link(col_props)
            for idx_pr, pr_cfg in enumerate(props_esc_raw, start=1):
                if isinstance(pr_cfg, str):
                    pr_cfg = {"tipo": pr_cfg, "waypoint": "centro"}
                if not isinstance(pr_cfg, dict):
                    continue
                tipo_pr = pr_cfg.get("tipo") or pr_cfg.get("prop") or pr_cfg.get("nombre")
                pos_pr_in = pr_cfg.get("posicion") or pr_cfg.get("waypoint") or pr_cfg.get("ubicacion") or "centro"
                if (
                    isinstance(pos_pr_in, (list, tuple))
                    and len(pos_pr_in) >= 3
                    and float(pos_pr_in[2]) > 0.02
                ):
                    coords_pr = [float(pos_pr_in[0]), float(pos_pr_in[1]), float(pos_pr_in[2])]
                else:
                    coords_pr = resolver_waypoint_escenario(esc_canonico, pos_pr_in)
                ficha = modelos.get(slug_valido(tipo_pr))
                if ficha and not normalizar_nombre_prop(tipo_pr):
                    obj_pr = crear_prop_generado(col_props, ficha, instancia=pr_cfg)
                    obj_pr.location = coords_pr
                    obj_pr.rotation_euler.z = math.radians(float(pr_cfg.get("rotacion_z", 0.0)))
                    obj_pr.scale = (float(pr_cfg.get("escala", 1.0)),) * 3
                else:
                    obj_pr = crear_prop(
                        tipo=tipo_pr,
                        coleccion=col_props,
                        ubicacion=coords_pr,
                        rotacion_z_deg=float(pr_cfg.get("rotacion_z", 0.0)),
                        escala=float(pr_cfg.get("escala", 1.0)),
                        texto=pr_cfg.get("texto"),
                        color_hex=pr_cfg.get("color"),
                        prefijo_nombre=f"PropEsc_{idx_pr}",
                        abierto=tipo_pr == "libro" and bool({tipo_pr, pr_cfg.get("id")} & manipulados),
                    )
                if obj_pr is not None:
                    if pr_cfg.get("_fallback"):
                        obj_pr["_fallback"] = True
                    clave_pr = "_".join((pr_cfg.get("id") or obj_pr["tipo_prop"]).lower().split())
                    if obj_pr.location.z <= 0.02 and not {tipo_pr, clave_pr} & (manipulados | objetivos_eventos):
                        props_suelo.append(obj_pr)
                    objetivos_enfoque[clave_pr] = {"tipo": "objeto", "objeto": obj_pr}
                    objetivos_enfoque.setdefault(obj_pr["tipo_prop"], objetivos_enfoque[clave_pr])

        # 4. Instanciar todos los personajes y mascotas antes de animar para que puedan referenciarse entre sí
        personajes_principales = list(escena_cfg.get("personajes") or [])
        indices = participantes_conversacion(escena_cfg.get("conversacion_entre"), personajes_principales)
        if len(personajes_principales) > 4:
            # Guiones externos con todos los figurantes en personajes[].
            protegidos = {0, *indices}
            protegidos.update(i for i, p in enumerate(personajes_principales)
                              if p.get("nombre") and p["nombre"] in (escena_cfg.get("objetivo_camara"), escena_cfg.get("hablante")))
            resto = [p for i, p in enumerate(personajes_principales) if i not in protegidos]
            personajes_principales = [p for i, p in enumerate(personajes_principales) if i in protegidos]
            indices = participantes_conversacion(escena_cfg.get("conversacion_entre"), personajes_principales)
            vecinos = escena_cfg.get("vecinos", escena_cfg.get("cantidad_vecinos"))
            if isinstance(vecinos, list):
                resto.extend(vecinos)
            elif isinstance(vecinos, int):
                resto.extend({} for _ in range(min(18, vecinos)))
            escena_cfg = dict(escena_cfg, personajes=personajes_principales, vecinos=resto)
        vecinos_extra = resolver_vecinos_escena(escena_cfg, info_esc, esc_canonico=esc_canonico)
        todos_personajes = personajes_principales + vecinos_extra
        personalizar_reparto(todos_personajes)
        if not indices and evento and evento.ruta.stem == HUSH and not actores_hush(todos_personajes):
            todos_personajes = [dict(p, animacion=HUSH) for p in personajes_principales] + vecinos_extra

        instancias_personajes = []
        for p_idx, p_cfg in enumerate(todos_personajes, start=1):
            nom_p = (p_cfg.get("nombre") or p_cfg.get("rol") or f"personaje_{p_idx}").strip().lower()
            referencias = {"_".join(nom_p.split()), "_".join(str(p_cfg.get("id") or "").lower().split())}
            p_cfg["_leer_libro"] = any(e["objetivo"] in referencias and e["prop"] == "libro"
                                         for e in interacciones)
            partes = cargar_personaje(ruta_modelo_base, p_cfg, p_idx, esc_canonico=esc_canonico,
                                      modelos=modelos, ropa=ropa, vestibles=vestibles)
            if (info_esc.get("limites_camara") and
                    any(e["objetivo"] in referencias for e in interacciones)):
                # Los waypoints reservan el pivote, pero un brazo con un prop
                # necesita holgura frente a mesas y mostradores.
                pos = partes["root"].location
                margen = .85*partes["root"].scale.x
                for x0, x1, y0, y1 in info_esc.get("obstaculos_2d", ()):
                    if x0-margen < pos.x < x1+margen and y0-margen < pos.y < y1+margen:
                        opciones = ((x0-margen, pos.y), (x1+margen, pos.y),
                                    (pos.x, y0-margen), (pos.x, y1+margen))
                        pos.xy = min(opciones, key=lambda p: math.dist(p, pos.xy))
            objetivos_enfoque[nom_p] = {"tipo": "personaje", "partes": partes}
            for ref in referencias - {""}:
                objetivos_enfoque[ref] = objetivos_enfoque[nom_p]
            if partes.get("prop_objeto") is not None:
                obj = partes["prop_objeto"]
                objetivos_enfoque.setdefault(obj["tipo_prop"], {"tipo": "objeto", "objeto": obj})
            instancias_personajes.append((p_idx, p_cfg, partes))

        grupo = [instancias_personajes[i][2] for i in indices]
        if grupo:
            colocar_conversacion(grupo)

        # 5. Instanciar y animar mascotas opcionales (perro_base.blend)
        mascotas_cfg = list(escena_cfg.get("mascotas") or [])
        for m_idx, m_cfg in enumerate(mascotas_cfg, start=1):
            partes_m = cargar_perro(ruta_perro_base, m_cfg, m_idx)
            anim_m = m_cfg.get("animacion") or m_cfg.get("accion") or "quieto"
            animar_perro(
                partes=partes_m,
                animacion=anim_m,
                frame_inicio=f_ini,
                frame_fin=f_fin,
                fps=fps,
                indice_mascota=m_idx,
            )
            nom_m = (m_cfg.get("nombre") or f"perro_{m_idx}").strip().lower()
            objetivos_enfoque[nom_m] = {"tipo": "mascota", "partes": partes_m}
            if " " in nom_m:
                objetivos_enfoque["_".join(nom_m.split())] = objetivos_enfoque[nom_m]
            if "perro" not in objetivos_enfoque:
                objetivos_enfoque["perro"] = {"tipo": "mascota", "partes": partes_m}

        bpy.context.scene.frame_set(f_ini)
        destinos_xy = planificar_desplazamientos(instancias_personajes, objetivos_enfoque, esc_canonico,
                                                 info_esc, f_fin-f_ini, fps, len(personajes_principales), gestos)
        # 5b. Animar personajes en dos pasadas: primero movimientos autónomos y luego 'perseguir'
        for es_pasada_perseguir in (False, True):
            for p_idx, p_cfg, partes in instancias_personajes:
                accion = (p_cfg.get("accion") or "").strip().lower()
                if (accion == "perseguir") != es_pasada_perseguir:
                    continue
                emocion = p_cfg.get("emocion", "neutral")
                animacion = p_cfg.get("animacion")
                if animacion in gestos.nombres:
                    destino = destinos_xy.get(p_idx)
                    aplicado = gestos.aplicar(animacion, lambda receta: aplicar_animacion(
                        partes, animacion, f_ini, f_fin, destino_xy=destino, receta=receta))
                    if not aplicado:
                        respaldo = "caminar" if destino is not None else (
                            "hablar_normal" if accion == "hablar" else "idle_respirar")
                        aplicar_animacion(partes, respaldo, f_ini, f_fin, destino_xy=destino)
                elif animacion in CATALOGO_ANIMACIONES:
                    reaccion = _inicio_reaccion(p_cfg.get("_reaccion"), escena_cfg, f_ini, f_fin, fps, p_idx)
                    if reaccion > f_ini:
                        aplicar_animacion(partes, "idle_respirar", f_ini, reaccion)
                    if reaccion < f_fin or reaccion == f_ini:
                        aplicar_animacion(partes, animacion, reaccion, f_fin,
                                          bucle=animacion not in _SIN_BUCLE and animacion != "susto_salto",
                                          destino_xy=destinos_xy.get(p_idx))
                else:
                    animar_personaje(
                        partes=partes,
                        accion=accion,
                        frame_inicio=f_ini,
                        frame_fin=f_fin,
                        fps=fps,
                        cfg_personaje=p_cfg,
                        esc_canonico=esc_canonico,
                        objetivos_enfoque=objetivos_enfoque,
                    )
                expresion = p_cfg.get("expresion")
                if expresion in caras.nombres:
                    aplicado = caras.aplicar(expresion, lambda receta: aplicar_expresion(
                        partes, expresion, frame=f_ini, duracion_transicion=0, receta=receta))
                    if not aplicado:
                        aplicar_expresion(partes, "neutral", frame=f_ini, duracion_transicion=0)
                elif expresion in listar_expresiones():
                    reaccion = _inicio_reaccion(p_cfg.get("_reaccion_cara"), escena_cfg, f_ini, f_fin, fps, p_idx)
                    if reaccion > f_ini:
                        aplicar_expresion(partes, "neutral", frame=f_ini, duracion_transicion=0)
                    aplicar_expresion(partes, expresion, frame=reaccion,
                                      duracion_transicion=min(3, f_fin-reaccion) if reaccion > f_ini else 0)
                elif animacion != "congelarse":
                    animar_expresion_facial(
                        partes=partes,
                        emocion=emocion,
                        accion=accion,
                        frame_inicio=f_ini,
                        frame_fin=f_fin,
                        indice_personaje=p_idx,
                    )

        actores = [partes for _, _, partes in instancias_personajes]
        fijos = [p for i, _, p in instancias_personajes if i-1 in indices and i not in destinos_xy]
        resolver_colisiones_personajes(actores, frame_inicio=f_ini, frame_fin=f_fin, fijos=fijos)
        visibilidad = coreografiar_eventos(escena_cfg, objetivos_enfoque, f_ini, f_fin, fps)
        orientar_testigos(instancias_personajes[len(personajes_principales):], objetivos_enfoque, f_ini, f_fin, fps)
        principales = actores[:len(personajes_principales)] or actores
        cortes = any(escena_cfg.get(k) for k in ("planos_camara", "secuencia_camaras", "cortes_camara", "camaras"))
        cortes = cortes or isinstance(escena_cfg.get("camara"), list)
        foco_disponible = escena_cfg.get("objetivo_camara") in objetivos_enfoque
        es_alto_esc = bool(escena_cfg.get("_plano_alto_unico"))
        if (actores or foco_disponible) and (eventos or not cortes):
            despejar_props_guion(props_suelo, actores, esc_canonico, f_ini, f_fin)
            if es_alto_esc:
                objetivos_plano = actores
            elif escena_cfg["tipo_plano"] == "plano_general" and escena_cfg.get("enfoque") in ("multitud", "escenario"):
                centro_p = sum((p["root"].location.xy for p in principales), Vector((0.0, 0.0))) / max(1, len(principales))
                # Encuadrar la primera pareja del fondo. La perspectiva ya incorpora
                # a los demás por los laterales del encuadre vertical.
                cercanos = sorted(
                    (a for a in actores if a not in principales and (a["root"].location.xy - centro_p).length <= 5.0),
                    key=lambda a: (a["root"].location.y < centro_p.y+.8, (a["root"].location.xy - centro_p).length),
                )[:2]
                objetivos_plano = list(principales) + cercanos
            else:
                objetivos_plano = grupo or principales
            configurar_plano_seguro(escena_cfg, objetivos_plano,
                                    objetivos_enfoque, f_ini, f_fin, info_esc.get("limites_camara"), idx)
        else:
            # 6. Configurar cámara dinámica o secuencia multicámara
            configurar_camara_dinamica(
                nombre_escenario=esc_canonico,
                preset_camara=escena_cfg.get("camara", "medio"),
                nombre_enfoque=escena_cfg.get("enfoque"),
                movimiento=escena_cfg.get("movimiento") or escena_cfg.get("_movimiento_dinamico", "dolly_in"),
                objetivos_enfoque=objetivos_enfoque,
                personajes_cfg=personajes_principales or todos_personajes,
                mascotas_cfg=mascotas_cfg,
                frame_inicio=f_ini,
                frame_fin=f_fin,
                info_escenario=info_esc,
                escena_cfg=escena_cfg,
                fps=fps,
                indice_escena=idx,
            )

        # El poblador mide la geometría animada y el pasillo de cámara en todos los frames.
        if esc_canonico != PLANTA_MODULAR:  # La decoración modular ya ocupa el perímetro.
            # En el único plano alto permitido poblar con más decoración para evitar zonas vacías;
            # en interacciones con props dejar espacio negativo limpio alrededor del objeto del guion.
            cant_ambiente = 12 if es_alto_esc else (3 if interacciones else 7 if modo_luz == "exterior" else 5)
            poblar_escena_props(bpy.context.scene, esc_canonico, cantidad=cant_ambiente, semilla=idx)

        terminar_eventos(visibilidad, f_ini, f_fin, fps)
        _obturador_eventos(bpy.context.scene, escena_cfg, f_ini, f_fin, fps)

        num_mats = len(bpy.data.materials)
        num_objs = len(bpy.data.objects)
        print(f"[STATS] Objetos en escena: {num_objs} | Materiales únicos (shaders): {num_mats}")

        if frame_unico is not None:
            scene = bpy.context.scene
            f_eval = max(f_ini, min(f_fin, int(frame_unico)))
            scene.frame_set(f_eval)
            img_settings = scene.render.image_settings
            if hasattr(img_settings, "media_type"):
                img_settings.media_type = "IMAGE"
            img_settings.file_format = "PNG"
            ruta_png = os.path.join(output_dir, f"{nombre_escena}.png")
            scene.render.filepath = ruta_png
            t0 = time.perf_counter()
            bpy.ops.render.render(animation=False, write_still=True)
            dt = time.perf_counter() - t0
            print(f"[OK] Frame {f_eval} renderizado en {dt:.2f}s -> {ruta_png}")
            continue

        # Limpiar posibles temporales previos
        for viejo in glob.glob(f"{prefijo_tmp}*.mp4"):
            os.remove(viejo)

        # 7. Renderizar animación y renombrar al archivo final exacto
        print(f"[RENDER] Renderizando frames {f_ini}..{f_fin} -> {ruta_mp4_final}")
        t0 = time.perf_counter()
        estado = bpy.ops.render.render(animation=True)
        if "FINISHED" not in estado:
            raise RuntimeError(f"Render incompleto de {nombre_escena}: {estado}")
        dt = time.perf_counter() - t0

        generados = sorted(glob.glob(f"{prefijo_tmp}*.mp4"))
        if len(generados) != 1 or not os.path.getsize(generados[0]):
            raise RuntimeError(f"Se esperaba un único MP4 nuevo y no vacío para {nombre_escena}")

        os.replace(generados[-1], ruta_mp4_final)
        n_frames = max(1, f_fin - f_ini + 1)
        print(f"[OK] Clip guardado en: {ruta_mp4_final} ({dt:.2f}s total, {dt / n_frames:.2f}s/frame)")


if __name__ == "__main__":
    renderizar_guion()

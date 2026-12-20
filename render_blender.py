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
import bpy
import bmesh
from mathutils import Matrix, Vector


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
):
    rgba = parsear_color(color_hex_o_rgba)
    em_rgba = parsear_color(emission_hex) if emission_hex is not None else rgba
    mat = bpy.data.materials.new(name=nombre)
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


def limpiar_escena():
    """Limpia completamente objetos, colecciones, acciones y bloques huérfanos."""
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
    coleccion.objects.link(obj)
    if material:
        obj.data.materials.append(material)

    if bevel > 0:
        mod = obj.modifiers.new(name="Bevel", type="BEVEL")
        mod.width = bevel
        mod.segments = segments
        if hasattr(mod, "limit_method"):
            mod.limit_method = "ANGLE"
        if hasattr(mod, "clamp_overlap"):
            mod.clamp_overlap = True
        if suavizar:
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
        mod = obj.modifiers.new(name="Bevel", type="BEVEL")
        mod.width = bevel
        mod.segments = 2
        if hasattr(mod, "limit_method"):
            mod.limit_method = "ANGLE"
        if hasattr(mod, "clamp_overlap"):
            mod.clamp_overlap = True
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

    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = 0.03
    mod.segments = 3
    if hasattr(mod, "limit_method"):
        mod.limit_method = "ANGLE"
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
    """Arbusto redondeado low-poly con pequeñas flores de colores."""
    mat_v1 = crear_material_solido(f"mat_arb1_{prefijo}", "#22C55E", roughness=0.58)
    mat_v2 = crear_material_solido(f"mat_arb2_{prefijo}", "#4ADE80", roughness=0.55)
    mat_flor = crear_material_solido(f"mat_flor_{prefijo}", color_flor, roughness=0.40)

    bolas = [
        ((0.62 * escala, 0.50 * escala, 0.42 * escala), (0.0, 0.0, 0.20 * escala), mat_v1),
        ((0.44 * escala, 0.42 * escala, 0.34 * escala), (-0.22 * escala, -0.04 * escala, 0.16 * escala), mat_v2),
        ((0.44 * escala, 0.40 * escala, 0.36 * escala), (0.22 * escala, 0.03 * escala, 0.17 * escala), mat_v2),
    ]
    for idx_b, (dims, off, mat_b) in enumerate(bolas):
        crear_bloque(
            f"{prefijo}_Hoja_{idx_b}",
            dims=dims,
            ubicacion=(x + off[0], y + off[1], z_base + off[2]),
            material=mat_b,
            coleccion=coleccion,
            bevel=0.10 * escala,
            segments=3,
        )

    for idx_fl, (fx, fy, fz) in enumerate(((-0.14, -0.22, 0.30), (0.15, -0.21, 0.28), (0.0, -0.24, 0.36))):
        crear_bloque(
            f"{prefijo}_Flor_{idx_fl}",
            dims=(0.075 * escala, 0.075 * escala, 0.075 * escala),
            ubicacion=(x + fx * escala, y + fy * escala, z_base + fz * escala),
            material=mat_flor,
            coleccion=coleccion,
            bevel=0.024 * escala,
            segments=2,
        )


def construir_valla_tramo(prefijo, x_ini, x_fin, y, z_base, coleccion):
    """Construye una valla de madera blanca/crema con postes y tablillas verticales."""
    mat_valla = crear_material_solido(f"mat_valla_{prefijo}", "#FFFBEB", roughness=0.52)
    largo = abs(x_fin - x_ini)
    if largo < 0.15:
        return
    x_centro = (x_ini + x_fin) * 0.5

    # Dos travesaños horizontales
    for idx_r, z_r in enumerate((0.22, 0.48)):
        crear_bloque(
            f"{prefijo}_Travesano_{idx_r}",
            dims=(largo, 0.05, 0.06),
            ubicacion=(x_centro, y, z_base + z_r),
            material=mat_valla,
            coleccion=coleccion,
            bevel=0.01,
        )

    # Tablillas verticales espaciadas cada 22 cm
    paso = 0.22
    num_tablas = max(2, int(round(largo / paso)) + 1)
    for i in range(num_tablas):
        t = i / float(max(1, num_tablas - 1))
        xt = x_ini + (x_fin - x_ini) * t
        es_poste = i in (0, num_tablas - 1)
        alto_t = 0.68 if es_poste else 0.60
        ancho_t = 0.10 if es_poste else 0.075
        crear_bloque(
            f"{prefijo}_Tabla_{i}",
            dims=(ancho_t, 0.07 if es_poste else 0.045, alto_t),
            ubicacion=(xt, y, z_base + alto_t * 0.5),
            material=mat_valla,
            coleccion=coleccion,
            bevel=0.014,
        )


def construir_farola(prefijo, x, y, z_base, coleccion, orientacion_brazo_y=-1.0):
    """Farola urbana low-poly con poste metálico, brazo, farol y bombilla cálida luminosa."""
    mat_metal = crear_material_solido(f"mat_farola_metal_{prefijo}", "#1E293B", roughness=0.38, metallic=0.65)
    mat_luz = crear_material_solido(
        f"mat_farola_luz_{prefijo}",
        "#FEF08A",
        roughness=0.15,
        emission_hex="#FDE047",
        emission_strength=3.2,
    )

    crear_cilindro_lowpoly(
        f"{prefijo}_Base",
        radio_inf=0.16,
        radio_sup=0.11,
        alto=0.32,
        ubicacion=(x, y, z_base + 0.16),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.015,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Poste",
        radio_inf=0.055,
        radio_sup=0.045,
        alto=2.45,
        ubicacion=(x, y, z_base + 1.50),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.008,
    )
    # Brazo horizontal hacia la calzada
    dy_brazo = 0.24 * orientacion_brazo_y
    crear_bloque(
        f"{prefijo}_Brazo",
        dims=(0.07, 0.54, 0.07),
        ubicacion=(x, y + dy_brazo, z_base + 2.72),
        material=mat_metal,
        coleccion=coleccion,
        bevel=0.012,
    )
    y_farol = y + 0.46 * orientacion_brazo_y
    crear_bloque(
        f"{prefijo}_Sombrero",
        dims=(0.28, 0.28, 0.08),
        ubicacion=(x, y_farol, z_base + 2.66),
        material=mat_metal,
        coleccion=coleccion,
        bevel=0.018,
    )
    crear_bloque(
        f"{prefijo}_Cristal_Luz",
        dims=(0.20, 0.20, 0.22),
        ubicacion=(x, y_farol, z_base + 2.52),
        material=mat_luz,
        coleccion=coleccion,
        bevel=0.025,
    )

    # Luz puntual cálida suave bajo la farola
    ldata = bpy.data.lights.new(name=f"{prefijo}_PointLight", type="POINT")
    ldata.energy = 28.0
    ldata.color = (1.0, 0.88, 0.62)
    ldata.shadow_soft_size = 0.25
    lobj = bpy.data.objects.new(f"{prefijo}_PointLight", ldata)
    lobj.location = (x, y_farol, z_base + 2.36)
    coleccion.objects.link(lobj)


def crear_nube_lowpoly(prefijo, x, y, z, escala, coleccion, frame_fin=72):
    """Crea una nube esponjosa low-poly blanca/luminosa con deriva suave en el cielo."""
    mat_nube = crear_material_solido(
        f"mat_nube_{prefijo}",
        "#FFFFFF",
        roughness=0.85,
        emission_hex="#F0F9FF",
        emission_strength=0.22,
    )

    raiz_nube = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz_nube.location = (x, y, z)
    coleccion.objects.link(raiz_nube)

    puffs = [
        ((1.35 * escala, 0.72 * escala, 0.56 * escala), (0.0, 0.0, 0.0)),
        ((0.88 * escala, 0.64 * escala, 0.46 * escala), (-0.56 * escala, -0.05 * escala, -0.06 * escala)),
        ((0.92 * escala, 0.62 * escala, 0.48 * escala), (0.56 * escala, 0.04 * escala, -0.05 * escala)),
        ((0.76 * escala, 0.58 * escala, 0.44 * escala), (0.16 * escala, -0.04 * escala, 0.24 * escala)),
    ]
    for idx_p, (dims, off) in enumerate(puffs):
        obj_p = crear_bloque(
            f"{prefijo}_Puff_{idx_p}",
            dims=dims,
            ubicacion=off,
            material=mat_nube,
            coleccion=coleccion,
            bevel=0.14 * escala,
            segments=3,
        )
        obj_p.parent = raiz_nube

    # Animación sutil de deriva para dar vida al cielo
    raiz_nube.location = (x, y, z)
    raiz_nube.keyframe_insert(data_path="location", frame=1)
    raiz_nube.location = (x + 0.28 * escala, y, z + 0.04 * escala)
    raiz_nube.keyframe_insert(data_path="location", frame=max(2, frame_fin))
    return raiz_nube


# ---------------------------------------------------------------------------
# Escenario 1: PUEBLO
# ---------------------------------------------------------------------------

def construir_escenario_pueblo(frame_fin=72):
    """
    Escenario 'pueblo' muy colorido:
    - Cielo en degradado vibrante azul -> celeste cálido y nubes low-poly.
    - Césped verde vivo, colinas al fondo, aceras con bordillo, calle con paso de cebra.
    - Casas con puertas detalladas, ventanas con marco y brillo, chimeneas y vallas.
    - Farolas luminosas, árboles low-poly con hojas/frutos y arbustos con flores.
    """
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

    # Pradera de césped verde colorido en dos tonos frescos
    mat_cesped = crear_material_damero(
        "mat_cesped_pueblo",
        color_a="#52C447",
        color_b="#43B339",
        escala_xy=(0.8, 0.8, 0.8),
        roughness=0.82,
    )
    crear_bloque(
        "Terreno_Cesped",
        dims=(52.0, 52.0, 0.14),
        ubicacion=(1.0, 6.0, -0.09),
        material=mat_cesped,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Colinas suaves low-poly al fondo para cerrar el horizonte con color
    mat_colina_1 = crear_material_solido("mat_colina_1", "#4ADE80", roughness=0.85)
    mat_colina_2 = crear_material_solido("mat_colina_2", "#22C55E", roughness=0.85)
    for idx_col, (hx, hy, ancho_h, alto_h, mat_h) in enumerate([
        (-5.0, 15.5, 13.0, 2.6, mat_colina_1),
        (3.8, 16.5, 15.0, 3.1, mat_colina_2),
        (11.0, 15.0, 11.0, 2.3, mat_colina_1),
    ]):
        crear_bloque(
            f"Colina_Fondo_{idx_col}",
            dims=(ancho_h, 5.5, alto_h),
            ubicacion=(hx, hy, alto_h * 0.35),
            material=mat_h,
            coleccion=col,
            bevel=0.85,
            segments=4,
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

    # Acera Norte principal (donde caminan protagonista y policía: y de -1.25 a +2.35)
    crear_bloque(
        "Acera_Norte",
        dims=(30.0, 3.60, 0.12),
        ubicacion=(1.0, 0.55, -0.06),
        material=mat_acera,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Bordillo_Norte",
        dims=(30.0, 0.18, 0.14),
        ubicacion=(1.0, -1.25, -0.05),
        material=mat_bordillo,
        coleccion=col,
        bevel=0.018,
    )

    # Caminos de entrada desde la acera hasta las puertas de las casas
    for idx_cam, x_cam in enumerate((-1.45, 2.75)):
        crear_bloque(
            f"Camino_Casa_{idx_cam}",
            dims=(0.95, 1.65, 0.04),
            ubicacion=(x_cam, 2.35, -0.015),
            material=mat_acera,
            coleccion=col,
            bevel=0.01,
        )

    # Acera Sur (al otro lado de la calzada, en primer plano)
    crear_bloque(
        "Acera_Sur",
        dims=(30.0, 2.40, 0.12),
        ubicacion=(1.0, -4.85, -0.06),
        material=mat_acera,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Bordillo_Sur",
        dims=(30.0, 0.18, 0.14),
        ubicacion=(1.0, -3.65, -0.05),
        material=mat_bordillo,
        coleccion=col,
        bevel=0.018,
    )

    # Calle asfaltada rebajada respecto a las aceras (top en z = -0.055)
    mat_asfalto = crear_material_solido("mat_asfalto", "#293548", roughness=0.82)
    mat_pintura_vial = crear_material_solido("mat_pintura_vial", "#F8FAFC", roughness=0.45)

    crear_bloque(
        "Calle_Asfalto",
        dims=(30.0, 2.30, 0.08),
        ubicacion=(1.0, -2.45, -0.095),
        material=mat_asfalto,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Paso de cebra protagonista en el centro-izquierda de la escena (x = 0.85)
    x_cebra = 0.85
    for idx_z, y_z in enumerate((-3.28, -2.95, -2.62, -2.29, -1.96, -1.63)):
        crear_bloque(
            f"Paso_Cebra_{idx_z}",
            dims=(1.35, 0.20, 0.014),
            ubicacion=(x_cebra, y_z, -0.050),
            material=mat_pintura_vial,
            coleccion=col,
            bevel=0.004,
        )

    # Líneas discontinuas de carril a ambos lados del paso de cebra
    for x_lin in (-7.5, -5.5, -3.5, -1.6, 3.3, 5.3, 7.3, 9.3):
        crear_bloque(
            f"Linea_Carril_{x_lin}",
            dims=(1.05, 0.13, 0.012),
            ubicacion=(x_lin, -2.45, -0.051),
            material=mat_pintura_vial,
            coleccion=col,
            bevel=0.003,
        )

    # Casas coloridas detalladas con puertas, ventanas con marco/brillo y chimeneas
    construir_casa_detallada(
        prefijo="Casa_Izq",
        x=-1.45,
        y=4.30,
        color_pared="#FFE8CC",
        color_tejado="#EF4444",
        color_puerta="#0EA5E9",
        coleccion=col,
        escala=1.0,
    )
    construir_casa_detallada(
        prefijo="Casa_Der",
        x=2.75,
        y=4.40,
        color_pared="#DCFCE7",
        color_tejado="#F59E0B",
        color_puerta="#E11D48",
        coleccion=col,
        escala=1.0,
    )
    construir_casa_detallada(
        prefijo="Casa_Fondo",
        x=0.65,
        y=8.20,
        color_pared="#FEF08A",
        color_tejado="#6366F1",
        color_puerta="#F97316",
        coleccion=col,
        escala=0.92,
    )

    # Vallas blancas de jardín flanqueando los caminos de las casas
    tramos_valla = [
        ("Valla_Izq_Ext", -4.60, -2.05, 2.42),
        ("Valla_Centro", -0.85, 2.15, 2.42),
        ("Valla_Der_Ext", 3.35, 5.95, 2.42),
    ]
    for nombre_v, xi, xf, yv in tramos_valla:
        construir_valla_tramo(nombre_v, xi, xf, yv, z_base=-0.02, coleccion=col)

    # Farolas junto a las aceras
    construir_farola("Farola_Izq", x=-1.95, y=-1.04, z_base=0.0, coleccion=col, orientacion_brazo_y=-1.0)
    construir_farola("Farola_Der", x=3.85, y=-1.04, z_base=0.0, coleccion=col, orientacion_brazo_y=-1.0)
    construir_farola("Farola_Sur", x=-3.30, y=-3.85, z_base=0.0, coleccion=col, orientacion_brazo_y=1.0)

    # Árboles low-poly frondosos con hojas y frutos
    construir_arbol_lowpoly("Arbol_Izq", x=-3.55, y=3.55, coleccion=col, escala=1.08, con_frutos=True)
    construir_arbol_lowpoly("Arbol_Centro", x=0.65, y=5.15, coleccion=col, escala=1.18, con_frutos=False)
    construir_arbol_lowpoly("Arbol_Der", x=4.85, y=3.70, coleccion=col, escala=1.05, con_frutos=True)
    construir_arbol_lowpoly("Arbol_Fondo_Izq", x=-2.75, y=7.60, coleccion=col, escala=1.22, con_frutos=False)
    construir_arbol_lowpoly("Arbol_Fondo_Der", x=4.10, y=7.85, coleccion=col, escala=1.15, con_frutos=True)

    # Arbustos coloridos con flores junto a vallas y fachadas
    arbustos_cfg = [
        ("Arbusto_1", -2.35, 2.15, 0.90, "#FF595E"),
        ("Arbusto_2", -0.45, 2.15, 0.85, "#FFCA3A"),
        ("Arbusto_3", 1.75, 2.15, 0.88, "#EC4899"),
        ("Arbusto_4", 3.65, 2.15, 0.92, "#38BDF8"),
        ("Arbusto_5", 0.65, 3.35, 1.05, "#F97316"),
    ]
    for nom_a, ax, ay, esc_a, col_fl in arbustos_cfg:
        construir_arbusto(nom_a, ax, ay, z_base=-0.01, coleccion=col, escala=esc_a, color_flor=col_fl)

    # Nubes low-poly animadas en el cielo superior del formato 9:16
    nubes_cfg = [
        ("Nube_1", -2.3, 11.5, 5.4, 0.95),
        ("Nube_2", 1.2, 13.0, 6.4, 1.18),
        ("Nube_3", 4.1, 11.8, 5.6, 0.90),
        ("Nube_4", -0.8, 14.5, 7.6, 1.05),
        ("Nube_5", 3.1, 14.8, 7.9, 0.98),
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
    Escenario 'tienda' cálido y repleto de color:
    - Ambiente interior luminoso en el World Shader + suelo de madera con alfombra.
    - Estanterías dobles con productos variados de colores y etiquetas.
    - Ventanas con luz diurna, marco y brillo.
    - Plantas en maceta, lámparas colgantes con luz propia y cartel 3D con toldo.
    """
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
        dims=(22.0, 20.0, 0.12),
        ubicacion=(0.5, 1.0, -0.06),
        material=mat_madera,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Alfombra colorida delante del mostrador (muy fina para no tapar los pies)
    mat_alfombra_borde = crear_material_solido("mat_alfombra_borde", "#FEF3C7", roughness=0.82)
    mat_alfombra_centro = crear_material_solido("mat_alfombra_centro", "#FB7185", roughness=0.82)
    crear_bloque(
        "Alfombra_Borde",
        dims=(2.20, 1.15, 0.010),
        ubicacion=(1.05, -1.25, 0.005),
        material=mat_alfombra_borde,
        coleccion=col,
        bevel=0.004,
    )
    crear_bloque(
        "Alfombra_Centro",
        dims=(1.94, 0.92, 0.012),
        ubicacion=(1.05, -1.25, 0.007),
        material=mat_alfombra_centro,
        coleccion=col,
        bevel=0.004,
    )

    # Paredes cálidas (fondo + laterales) y techo con vigas de madera
    mat_pared = crear_material_solido("mat_pared_tienda", "#FFF7E6", roughness=0.76)
    mat_franja_sup = crear_material_solido("mat_franja_tienda", "#BAE6FD", roughness=0.70)
    mat_zocalo = crear_material_solido("mat_zocalo_tienda", "#F4A261", roughness=0.62)
    mat_viga = crear_material_solido("mat_viga_techo", "#9C6644", roughness=0.65)

    y_pared_fondo = 2.10
    crear_bloque(
        "Pared_Fondo",
        dims=(9.0, 0.25, 5.2),
        ubicacion=(0.5, y_pared_fondo, 2.6),
        material=mat_pared,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Franja_Decorativa_Pared",
        dims=(9.0, 0.27, 0.22),
        ubicacion=(0.5, y_pared_fondo - 0.01, 3.78),
        material=mat_franja_sup,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Zocalo_Fondo",
        dims=(9.0, 0.29, 0.36),
        ubicacion=(0.5, y_pared_fondo - 0.02, 0.18),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
    )

    # Paredes laterales para envolver el plano con color cálido
    for nom_lat, x_lat in (("Pared_Izq", -3.15), ("Pared_Der", 4.15)):
        crear_bloque(
            nom_lat,
            dims=(0.25, 10.0, 5.2),
            ubicacion=(x_lat, -1.5, 2.6),
            material=mat_pared,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"Zocalo_{nom_lat}",
            dims=(0.29, 10.0, 0.36),
            ubicacion=(x_lat + (0.02 if x_lat < 0 else -0.02), -1.5, 0.18),
            material=mat_zocalo,
            coleccion=col,
            bevel=0.012,
        )

    # Techo y vigas decorativas desde donde cuelgan las lámparas
    z_techo = 4.35
    crear_bloque(
        "Techo_Tienda",
        dims=(9.2, 10.0, 0.18),
        ubicacion=(0.5, -1.5, z_techo + 0.09),
        material=mat_pared,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )
    for idx_vg, y_vg in enumerate((1.65, 0.35, -1.05)):
        crear_bloque(
            f"Viga_Techo_{idx_vg}",
            dims=(8.8, 0.20, 0.18),
            ubicacion=(0.5, y_vg, z_techo - 0.07),
            material=mat_viga,
            coleccion=col,
            bevel=0.018,
        )

    # Dos estanterías grandes repletas de productos de colores a izquierda y derecha
    construir_estanteria_productos(
        prefijo="Estanteria_Izq",
        x_centro=-1.02,
        y_pared=y_pared_fondo - 0.12,
        coleccion=col,
        semilla_offset=0,
    )
    construir_estanteria_productos(
        prefijo="Estanteria_Der",
        x_centro=2.02,
        y_pared=y_pared_fondo - 0.12,
        coleccion=col,
        semilla_offset=3,
    )

    # Ventanas luminosas con vista exterior soleada (una central entre estanterías y una lateral)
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
        y_frontal=y_pared_fondo - 0.12,
        z=1.68,
        ancho=1.02,
        alto=1.06,
        mat_marco=mat_marco_v,
        mat_cristal=mat_cristal_dia,
        mat_brillo=mat_brillo_v,
        mat_alfeizar=mat_alfeizar_v,
        coleccion=col,
        eje_pared="Y",
    )
    construir_ventana_detallada(
        prefijo="Ventana_Lateral_Tienda",
        x=-3.02,
        y_frontal=0.25,
        z=1.80,
        ancho=1.25,
        alto=1.15,
        mat_marco=mat_marco_v,
        mat_cristal=mat_cristal_dia,
        mat_brillo=mat_brillo_v,
        mat_alfeizar=mat_alfeizar_v,
        coleccion=col,
        eje_pared="X",
    )

    # Cartel 3D detallado con toldo comercial
    construir_cartel_tienda_detallado(
        x=0.50,
        y_pared=y_pared_fondo - 0.10,
        z=3.16,
        coleccion=col,
    )

    # Lámparas colgantes flanqueando el cartel para no taparlo en el plano medio
    construir_lampara_colgante(
        prefijo="Lampara_Izq",
        x=-0.95,
        y=0.35,
        z_techo=z_techo - 0.14,
        z_pantalla=2.84,
        color_pantalla="#F97316",
        coleccion=col,
    )
    construir_lampara_colgante(
        prefijo="Lampara_Der",
        x=1.95,
        y=0.35,
        z_techo=z_techo - 0.14,
        z_pantalla=2.84,
        color_pantalla="#06B6D4",
        coleccion=col,
    )

    # Mostrador colorido detallado delante del tendero ([1.5, 0.5, 0])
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
        dims=(1.92, 0.54, 0.88),
        ubicacion=(1.50, -0.32, 0.44),
        material=mat_mostrador_base,
        coleccion=col,
        bevel=0.03,
    )
    crear_bloque(
        "Mostrador_Franja",
        dims=(1.95, 0.04, 0.24),
        ubicacion=(1.50, -0.58, 0.50),
        material=mat_mostrador_franja,
        coleccion=col,
        bevel=0.012,
    )
    crear_bloque(
        "Mostrador_Encimera",
        dims=(2.04, 0.64, 0.08),
        ubicacion=(1.50, -0.32, 0.92),
        material=mat_encimera,
        coleccion=col,
        bevel=0.022,
    )
    # Caja registradora con visor luminoso
    crear_bloque(
        "Caja_Registradora",
        dims=(0.34, 0.30, 0.24),
        ubicacion=(2.06, -0.30, 1.08),
        material=mat_caja,
        coleccion=col,
        bevel=0.022,
    )
    crear_bloque(
        "Caja_Visor",
        dims=(0.20, 0.06, 0.11),
        ubicacion=(2.06, -0.38, 1.24),
        material=mat_pantalla_caja,
        coleccion=col,
        bevel=0.01,
    )

    # Plantas en maceta (en el suelo a ambos lados y una pequeña sobre el mostrador)
    construir_planta_maceta(
        "Planta_Suelo_Izq",
        x=-1.82,
        y=1.42,
        z_base=0.0,
        coleccion=col,
        escala=1.08,
        color_flor="#F43F5E",
    )
    construir_planta_maceta(
        "Planta_Suelo_Der",
        x=2.66,
        y=0.25,
        z_base=0.0,
        coleccion=col,
        escala=0.96,
        color_flor="#FACC15",
    )
    construir_planta_maceta(
        "Planta_Mostrador",
        x=0.72,
        y=-0.32,
        z_base=0.96,
        coleccion=col,
        escala=0.46,
        color_flor="#EC4899",
    )


def construir_escenario(nombre_escenario, frame_fin=72):
    """
    Construye el escenario solicitado manteniendo intactos 'pueblo' y 'tienda',
    e integrando los 6 escenarios modulares de assets/escenarios/.
    Si el escenario pedido no existe, usa 'pueblo' automáticamente como respaldo.
    Devuelve (modo_luz, nombre_canonico, info_escenario).
    """
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    if dir_proyecto not in sys.path:
        sys.path.insert(0, dir_proyecto)
    from assets.escenarios import CONSTRUCTORES_ESCENARIOS_NUEVOS

    nombre_pedido = (nombre_escenario or "pueblo").strip().lower()

    if nombre_pedido == "pueblo":
        construir_escenario_pueblo(frame_fin=frame_fin)
        return "exterior", "pueblo", {"objetos": {}}

    if nombre_pedido == "tienda":
        construir_escenario_tienda()
        return "interior", "tienda", {"objetos": {}}

    if nombre_pedido in CONSTRUCTORES_ESCENARIOS_NUEVOS:
        info = CONSTRUCTORES_ESCENARIOS_NUEVOS[nombre_pedido](frame_fin=frame_fin) or {}
        modo = info.get("modo_luz", "exterior")
        return modo, nombre_pedido, info

    print(
        f"[WARN] El escenario '{nombre_escenario}' no existe; "
        "usando 'pueblo' automáticamente como respaldo."
    )
    construir_escenario_pueblo(frame_fin=frame_fin)
    return "exterior", "pueblo", {"objetos": {}}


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


def cargar_personaje(ruta_blend, cfg, indice):
    """
    Importa una instancia independiente de PersonajeBase, clona sus materiales
    para no interferir con otros personajes y aplica colores/accesorios.
    """
    nombre_rol = cfg.get("nombre") or cfg.get("rol") or f"personaje_{indice}"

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

    # Aislar materiales por instancia para colorear cada personaje libremente
    mapa_materiales = {}
    for obj in objetos_importados:
        if obj.type == "MESH" and obj.data:
            obj.data = obj.data.copy()
            for slot in obj.material_slots:
                if slot.material is None:
                    continue
                base = nombre_material_base(slot.material.name)
                if base not in mapa_materiales:
                    copia_mat = slot.material.copy()
                    copia_mat.name = f"{base}_{nombre_rol}_{indice}"
                    mapa_materiales[base] = copia_mat
                slot.material = mapa_materiales[base]

    # Mapear partes articuladas mediante la propiedad personalizada "parte"
    partes = {}
    for obj in objetos_importados:
        etiqueta = obj.get("parte")
        if etiqueta:
            partes[etiqueta] = obj

    # Aplicar colores definidos en el JSON ("materiales" o "colores")
    colores_cfg = cfg.get("materiales") or cfg.get("colores") or {}
    for clave_mat, valor_color in colores_cfg.items():
        clave_norm = clave_mat if clave_mat.startswith("mat_") else f"mat_{clave_mat}"
        if clave_norm in mapa_materiales:
            aplicar_color_material(mapa_materiales[clave_norm], parsear_color(valor_color))

    # Configurar visibilidad de pelo y accesorio (gorra/sombrero)
    tiene_accesorio = bool(cfg.get("accesorio") or cfg.get("usar_accesorio") or cfg.get("gorra"))
    if "pelo" in cfg:
        mostrar_pelo = bool(cfg["pelo"])
    elif "usar_pelo" in cfg:
        mostrar_pelo = bool(cfg["usar_pelo"])
    else:
        mostrar_pelo = not tiene_accesorio

    if "pelo" in partes:
        partes["pelo"].hide_render = not mostrar_pelo
        partes["pelo"].hide_viewport = not mostrar_pelo
    if "accesorio" in partes:
        partes["accesorio"].hide_render = not tiene_accesorio
        partes["accesorio"].hide_viewport = not tiene_accesorio

    # Posicionar y orientar el root del personaje
    pos = cfg.get("posicion", [0.0, 0.0, 0.0])
    rot_z_deg = float(cfg.get("rotacion_z", 0.0))
    root = partes.get("root")
    if root is not None:
        root.location = Vector((float(pos[0]), float(pos[1]), float(pos[2])))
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
    es_hablar = (accion or "").strip().lower() == "hablar"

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


def animar_personaje(partes, accion, frame_inicio, frame_fin, fps=24):
    """Inserta keyframes corporales para las acciones: caminar, saludar, saltar y hablar."""
    accion_norm = (accion or "").strip().lower()
    root = partes.get("root")
    torso = partes.get("torso")
    cabeza = partes.get("cabeza")
    brazo_izq = partes.get("brazo_izq")
    brazo_der = partes.get("brazo_der")
    pierna_izq = partes.get("pierna_izq")
    pierna_der = partes.get("pierna_der")

    if torso is None or root is None:
        return

    z_torso_base = 0.85
    pos_inicial = root.location.copy()
    rot_z = root.rotation_euler.z
    dir_frente = Vector((math.sin(rot_z), -math.cos(rot_z), 0.0))
    total_frames = max(1, frame_fin - frame_inicio)

    if accion_norm == "caminar":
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

            if brazo_izq and brazo_der:
                brazo_izq.rotation_euler = (-math.radians(28.0) * seno, 0.0, 0.0)
                brazo_der.rotation_euler = (math.radians(28.0) * seno, 0.0, 0.0)
                brazo_izq.keyframe_insert(data_path="rotation_euler", frame=f)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

    elif accion_norm == "saludar":
        t_subida = min(frame_inicio + 8, frame_fin)
        for f in range(frame_inicio, frame_fin + 1, 2):
            if f <= t_subida:
                k = (f - frame_inicio) / float(max(1, t_subida - frame_inicio))
                ang_x = math.radians(-152.0 * k)
                ang_y = math.radians(16.0 * k)
            else:
                fase = ((f - t_subida) / 10.0) * (2.0 * math.pi)
                ang_x = math.radians(-152.0)
                ang_y = math.radians(18.0) + math.radians(18.0) * math.sin(fase)

            if brazo_der:
                brazo_der.rotation_euler = (ang_x, ang_y, 0.0)
                brazo_der.keyframe_insert(data_path="rotation_euler", frame=f)

            if brazo_izq:
                brazo_izq.rotation_euler = (
                    math.radians(6.0) * math.sin((f - frame_inicio) * 0.15),
                    math.radians(-4.0),
                    0.0,
                )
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
        for f in range(frame_inicio, frame_fin + 1, 2):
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

            torso.location.z = z_torso_base + altura
            torso.rotation_euler = (inclinacion, 0.0, 0.0)
            torso.keyframe_insert(data_path="location", frame=f)
            torso.keyframe_insert(data_path="rotation_euler", frame=f)

            if brazo_izq and brazo_der:
                abertura = math.radians(16.0) if altura > 0.05 else 0.0
                brazo_izq.rotation_euler = (ang_brazos, -abertura, 0.0)
                brazo_der.rotation_euler = (ang_brazos, abertura, 0.0)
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

            if brazo_izq and brazo_der:
                gesto_izq = math.radians(-42.0 - 24.0 * (0.5 + 0.5 * math.sin(t * 0.28)))
                gesto_der = math.radians(-38.0 - 26.0 * (0.5 + 0.5 * math.cos(t * 0.24)))
                brazo_izq.rotation_euler = (gesto_izq, math.radians(-8.0), 0.0)
                brazo_der.rotation_euler = (gesto_der, math.radians(8.0), 0.0)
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

    mapa_materiales = {}
    for obj in objetos_importados:
        if obj.type == "MESH" and obj.data:
            obj.data = obj.data.copy()
            for slot in obj.material_slots:
                if slot.material is None:
                    continue
                base = nombre_material_base(slot.material.name)
                if base not in mapa_materiales:
                    copia_mat = slot.material.copy()
                    copia_mat.name = f"{base}_{nombre_mascota}_{indice}"
                    mapa_materiales[base] = copia_mat
                slot.material = mapa_materiales[base]

    partes = {}
    for obj in objetos_importados:
        etiqueta = obj.get("parte")
        if etiqueta:
            partes[etiqueta] = obj

    # Color de pelaje directo o diccionario de materiales
    color_pelaje = (
        cfg.get("color_pelaje")
        or cfg.get("pelaje")
        or cfg.get("color")
    )
    if color_pelaje is not None and "mat_pelaje" in mapa_materiales:
        rgba_p = parsear_color(color_pelaje)
        aplicar_color_material(mapa_materiales["mat_pelaje"], rgba_p)
        if "mat_pelaje_claro" in mapa_materiales:
            rgba_claro = (
                min(1.0, rgba_p[0] * 0.45 + 0.52),
                min(1.0, rgba_p[1] * 0.45 + 0.48),
                min(1.0, rgba_p[2] * 0.45 + 0.42),
                1.0,
            )
            aplicar_color_material(mapa_materiales["mat_pelaje_claro"], rgba_claro)

    if cfg.get("color_collar") and "mat_collar" in mapa_materiales:
        aplicar_color_material(mapa_materiales["mat_collar"], parsear_color(cfg["color_collar"]))

    colores_cfg = cfg.get("materiales") or {}
    for clave_mat, valor_color in colores_cfg.items():
        clave_norm = clave_mat if clave_mat.startswith("mat_") else f"mat_{clave_mat}"
        if clave_norm in mapa_materiales:
            aplicar_color_material(mapa_materiales[clave_norm], parsear_color(valor_color))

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
    Anima el perro estilizado para los modos 'quieto', 'caminar' y 'mover_cola',
    incluyendo parpadeo natural automático, movimiento de orejas, cabeza y cola.
    """
    modo = (animacion or "quieto").strip().lower()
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

    if modo == "caminar":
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


def resolver_vecinos_escena(escena_cfg, info_escenario):
    """
    Construye la lista de personajes secundarios ('vecinos') a partir del guion
    combinándola con los puntos de acera/puerta predefinidos del escenario (ej. gran_calle).
    """
    vecinos_raw = escena_cfg.get("vecinos")
    if not vecinos_raw:
        return []

    plantillas = info_escenario.get("puntos_vecinos") or []
    resultado = []

    if vecinos_raw is True:
        cantidad = min(4, len(plantillas))
        return [dict(plantillas[i]) for i in range(cantidad)]

    if isinstance(vecinos_raw, int):
        cantidad = max(0, min(vecinos_raw, len(plantillas)))
        return [dict(plantillas[i]) for i in range(cantidad)]

    if isinstance(vecinos_raw, list):
        for idx, item in enumerate(vecinos_raw):
            base = dict(plantillas[idx % len(plantillas)]) if plantillas else {
                "nombre": f"vecino_{idx + 1}",
                "posicion": [(-2.8 if idx % 2 == 0 else 2.8), 1.5 + idx * 2.0, 0.0],
                "rotacion_z": -60.0 if idx % 2 == 0 else 60.0,
                "accion": "saludar",
                "emocion": "feliz",
            }
            if isinstance(item, dict):
                mezclado = dict(base)
                if "materiales" in base and "materiales" in item:
                    mats = dict(base["materiales"])
                    mats.update(item["materiales"])
                    mezclado.update(item)
                    mezclado["materiales"] = mats
                else:
                    mezclado.update(item)
                resultado.append(mezclado)
    return resultado


# ---------------------------------------------------------------------------
# Iluminación, Cámara y Configuración EEVEE + AgX 1080x1920
# ---------------------------------------------------------------------------

def configurar_iluminacion(modo="exterior"):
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

    sun_data = bpy.data.lights.new(name="Sol_Principal", type="SUN")
    sun_data.energy = sun_energy
    sun_data.color = sun_color
    sun_data.use_shadow = True
    if hasattr(sun_data, "angle"):
        sun_data.angle = math.radians(11.0 if es_interior else 8.5)
    if hasattr(sun_data, "shadow_filter_radius"):
        sun_data.shadow_filter_radius = 1.25
    if hasattr(sun_data, "shadow_cascade_max_distance"):
        sun_data.shadow_cascade_max_distance = 45.0

    sun_obj = bpy.data.objects.new("Sol_Principal", sun_data)
    sun_obj.location = (4.5, -5.5, 9.0)
    sun_obj.rotation_euler = (
        math.radians(50.0 if not es_interior else 56.0),
        math.radians(14.0),
        math.radians(30.0),
    )
    col_luces.objects.link(sun_obj)

    fill_data = bpy.data.lights.new(name="Luz_Relleno", type="AREA")
    fill_data.energy = fill_energy
    fill_data.color = fill_color
    fill_data.size = 8.5
    fill_data.use_shadow = True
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
        "general": {"offset": (0.0, -8.5, 2.38), "lens": 29.0, "z_mirada": 1.48},
        "medio": {"offset": (0.0, -5.8, 1.62), "lens": 35.0, "z_mirada": 1.56},
        "primer_plano": {"dist_cara": 2.35, "z_extra": 0.02, "lens": 50.0},
        "espalda": {"offset": (0.68, -2.95, 1.05), "lens": 33.0, "z_mirada": 1.68},
    },
    "tienda": {
        "limites": {"x": (-2.65, 3.65), "y_max": 1.55, "z_max": 3.90},
        "general": {"offset": (0.0, -7.2, 2.12), "lens": 27.0, "z_mirada": 1.52},
        "medio": {"offset": (0.0, -5.4, 1.60), "lens": 34.0, "z_mirada": 1.56},
        "primer_plano": {"dist_cara": 2.25, "z_extra": 0.02, "lens": 50.0},
        "espalda": {"offset": (-0.85, -2.85, 0.96), "lens": 32.0, "z_mirada": 1.66},
    },
    "dormitorio": {
        "limites": {"x": (-2.15, 2.35), "y_max": 1.95, "z_max": 3.75},
        "general": {"offset": (0.05, -7.2, 2.04), "lens": 24.5, "z_mirada": 1.44},
        "medio": {"offset": (0.0, -4.9, 1.56), "lens": 34.0, "z_mirada": 1.52},
        "primer_plano": {"dist_cara": 2.20, "z_extra": 0.02, "lens": 50.0},
        "espalda": {"offset": (0.78, -2.75, 0.94), "lens": 32.0, "z_mirada": 1.64},
    },
    "colegio": {
        "limites": {"x": (-2.62, 2.75), "y_max": 2.35, "z_max": 3.85},
        "general": {"offset": (0.0, -7.4, 2.28), "lens": 27.0, "z_mirada": 1.52},
        "medio": {"offset": (0.0, -5.1, 1.62), "lens": 35.0, "z_mirada": 1.56},
        "primer_plano": {"dist_cara": 2.25, "z_extra": 0.02, "lens": 50.0},
        "espalda": {"offset": (-0.76, -2.85, 1.02), "lens": 33.0, "z_mirada": 1.68},
    },
    "parque": {
        "limites": None,
        "general": {"offset": (0.0, -8.8, 2.45), "lens": 28.0, "z_mirada": 1.42},
        "medio": {"offset": (0.0, -5.6, 1.58), "lens": 35.0, "z_mirada": 1.48},
        "primer_plano": {"dist_cara": 2.25, "z_extra": 0.02, "lens": 50.0},
        "espalda": {"offset": (0.72, -2.90, 0.98), "lens": 33.0, "z_mirada": 1.62},
    },
    "hospital": {
        "limites": {"x": (-2.45, 2.55), "y_max": 2.15, "z_max": 3.80},
        "general": {"offset": (0.0, -7.3, 2.10), "lens": 25.5, "z_mirada": 1.46},
        "medio": {"offset": (0.12, -5.6, 1.62), "lens": 30.0, "z_mirada": 1.52},
        "primer_plano": {"dist_cara": 2.20, "z_extra": 0.02, "lens": 50.0},
        "espalda": {"offset": (-0.78, -2.75, 0.96), "lens": 32.0, "z_mirada": 1.64},
    },
    "campo_futbol": {
        "limites": None,
        "general": {"offset": (2.55, -8.8, 3.25), "lens": 24.5, "z_mirada": 1.25},
        "medio": {"offset": (0.0, -5.8, 1.60), "lens": 35.0, "z_mirada": 1.38},
        "primer_plano": {"dist_cara": 2.30, "z_extra": 0.02, "lens": 50.0},
        "espalda": {"offset": (0.65, -3.10, 1.18), "lens": 33.0, "z_mirada": 1.45},
    },
    "gran_calle": {
        "limites": None,
        "general": {"offset": (0.0, -10.5, 3.05), "lens": 23.5, "z_mirada": 1.60},
        "medio": {"offset": (0.0, -5.8, 1.64), "lens": 35.0, "z_mirada": 1.56},
        "primer_plano": {"dist_cara": 2.30, "z_extra": 0.02, "lens": 50.0},
        "espalda": {"offset": (0.72, -3.05, 1.04), "lens": 33.0, "z_mirada": 1.66},
    },
}


def normalizar_preset_camara(nombre_camara):
    """Normaliza el nombre del preset de cámara (por defecto 'medio')."""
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


def _aplicar_limites_sala(pos_vec, limites):
    if not limites:
        return pos_vec
    x = max(limites["x"][0], min(limites["x"][1], pos_vec.x))
    y = min(limites["y_max"], pos_vec.y)
    z = max(0.35, min(limites["z_max"], pos_vec.z))
    return Vector((x, y, z))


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
):
    """
    Configura la cámara vertical 1080x1920 según los 4 presets del escenario,
    añade un constraint Track To en Blender hacia el personaje, mascota o 'pelota_futbol'
    indicado en 'enfoque', y anima 'movimiento' ('fijo', 'zoom_in', 'zoom_out').
    """
    preset = normalizar_preset_camara(preset_camara)
    tabla_esc = PRESETS_CAMARA_POR_ESCENARIO.get(
        nombre_escenario,
        PRESETS_CAMARA_POR_ESCENARIO["pueblo"],
    )
    limites = tabla_esc.get("limites")
    cfg_p = tabla_esc[preset]

    # Centroide base de los actores principales para planos generales o sin enfoque explícito
    actores_pos = [p.get("posicion", [0.0, 0.0, 0.0]) for p in personajes_cfg]
    if not actores_pos:
        actores_pos = [m.get("posicion", [0.0, 0.0, 0.0]) for m in mascotas_cfg]
    if not actores_pos:
        actores_pos = [[0.0, 0.0, 0.0]]

    cx = sum(float(p[0]) for p in actores_pos) / len(actores_pos)
    cy = sum(float(p[1]) for p in actores_pos) / len(actores_pos)

    cam_data = bpy.data.cameras.new(name="Camara_Short")
    cam_obj = bpy.data.objects.new("Camara_Short", cam_data)
    bpy.context.scene.collection.objects.link(cam_obj)

    # Resolver entidad de enfoque ('personaje', 'mascota' o 'pelota_futbol')
    clave_enfoque = (nombre_enfoque or "").strip().lower()
    info_foco = objetivos_enfoque.get(clave_enfoque) if clave_enfoque else None

    # Si es primer_plano o espalda y no se especificó enfoque, enfocar al primer personaje/mascota
    if info_foco is None and preset in ("primer_plano", "espalda"):
        if personajes_cfg:
            primero = (personajes_cfg[0].get("nombre") or "").strip().lower()
            info_foco = objetivos_enfoque.get(primero)
        elif mascotas_cfg:
            primero_m = (mascotas_cfg[0].get("nombre") or "perro").strip().lower()
            info_foco = objetivos_enfoque.get(primero_m)

    target_track = None

    if info_foco is not None:
        tipo_entidad = info_foco["tipo"]
        if tipo_entidad == "objeto":
            # Ej: "pelota_futbol" -> Track To directo al objeto en movimiento
            obj_real = info_foco["objeto"]
            target_track = obj_real
            foco_pos = obj_real.location.copy()
            rot_z_foco = 0.0
            escala_foco = 1.0
        elif tipo_entidad == "mascota":
            partes_m = info_foco["partes"]
            root_m = partes_m["root"]
            foco_pos = root_m.location.copy()
            rot_z_foco = root_m.rotation_euler.z
            escala_foco = (root_m.scale.x + root_m.scale.y + root_m.scale.z) / 3.0

            target_track = bpy.data.objects.new("Camara_Target_Enfoque", None)
            bpy.context.scene.collection.objects.link(target_track)
            if preset == "primer_plano" and "cabeza" in partes_m:
                target_track.parent = partes_m["cabeza"]
                target_track.location = (0.0, -0.12, 0.17)
            else:
                target_track.parent = partes_m.get("cuerpo", root_m)
                target_track.location = (0.0, -0.14, 0.16)
        else:
            # Personaje humano
            partes_p = info_foco["partes"]
            root_p = partes_p["root"]
            foco_pos = root_p.location.copy()
            rot_z_foco = root_p.rotation_euler.z
            escala_foco = 1.0

            target_track = bpy.data.objects.new("Camara_Target_Enfoque", None)
            bpy.context.scene.collection.objects.link(target_track)
            if preset == "primer_plano" and "cabeza" in partes_p:
                target_track.parent = partes_p["cabeza"]
                target_track.location = (0.0, -0.10, 0.23)
            else:
                target_track.parent = partes_p.get("torso", root_p)
                target_track.location = (0.0, 0.0, 0.66)
    else:
        foco_pos = Vector((cx, cy, 0.0))
        rot_z_foco = 0.0
        escala_foco = 1.0
        target_track = bpy.data.objects.new("Camara_Target_Enfoque", None)
        bpy.context.scene.collection.objects.link(target_track)
        z_m = cfg_p.get("z_mirada", 1.52)
        target_track.location = (cx, cy + (0.45 if preset == "general" else 0.20), z_m)

    # Calcular ubicación de cámara según preset
    if preset == "primer_plano":
        lens_base = cfg_p["lens"]
        es_perro = info_foco is not None and info_foco["tipo"] == "mascota"
        es_pelota = info_foco is not None and info_foco["tipo"] == "objeto"

        if es_pelota:
            dist = 1.85
            cam_pos = Vector((foco_pos.x + 0.35, foco_pos.y - dist, foco_pos.z + 0.55))
        else:
            dist = (1.75 * escala_foco) if es_perro else cfg_p["dist_cara"]
            z_ojos = (0.84 * escala_foco) if es_perro else (1.88 + cfg_p["z_extra"])
            dir_cara = Vector((math.sin(rot_z_foco), -math.cos(rot_z_foco), 0.0))
            # En interiores de 3 paredes mantenemos la cámara del lado frontal (-Y) para no ver fuera del set
            if limites is not None and dir_cara.y > -0.25:
                dir_cara = Vector((0.35 if dir_cara.x >= 0 else -0.35, -0.94, 0.0)).normalized()
            cam_pos = Vector((
                foco_pos.x + dir_cara.x * dist,
                foco_pos.y + dir_cara.y * dist,
                foco_pos.z + z_ojos,
            ))

    elif preset == "espalda":
        lens_base = cfg_p["lens"]
        ox, oy, oz = cfg_p["offset"]
        # Si el personaje mira hacia el fondo del escenario (+Y), cámara tras su hombro;
        # si mira hacia cámara (-Y), contrapicado dramático lateral de tensión
        mira_al_fondo = math.cos(rot_z_foco) < -0.15
        if mira_al_fondo:
            cam_pos = Vector((foco_pos.x + ox * 0.78, foco_pos.y - 2.65, foco_pos.z + 1.48))
        else:
            cam_pos = Vector((foco_pos.x + ox, foco_pos.y + oy, foco_pos.z + oz))

    elif preset == "general":
        lens_base = cfg_p["lens"]
        ox, oy, oz = cfg_p["offset"]
        base_x = cx if nombre_escenario not in ("gran_calle", "campo_futbol") else cx * 0.45
        cam_pos = Vector((base_x + ox, cy + oy, oz))

    else:  # "medio" (por defecto)
        lens_base = cfg_p["lens"]
        ox, oy, oz = cfg_p["offset"]
        ancla_x = foco_pos.x if info_foco is not None else cx
        ancla_y = foco_pos.y if info_foco is not None else cy
        if info_foco is not None and info_foco["tipo"] == "mascota":
            cam_pos = Vector((ancla_x + ox, ancla_y - 3.85, 1.12))
        else:
            cam_pos = Vector((ancla_x + ox, ancla_y + oy, oz))

    cam_pos = _aplicar_limites_sala(cam_pos, limites)
    cam_obj.location = cam_pos
    cam_data.lens = lens_base

    # Constraint Track To nativo de Blender apuntando al objetivo de enfoque
    track = cam_obj.constraints.new(type="TRACK_TO")
    track.target = target_track
    track.track_axis = "TRACK_NEGATIVE_Z"
    track.up_axis = "UP_Y"

    # Movimiento dinámico de cámara ('fijo', 'zoom_in', 'zoom_out')
    mov_norm = (movimiento or "fijo").strip().lower()
    punto_hacia = Vector((foco_pos.x, foco_pos.y, cam_pos.z))

    if mov_norm == "zoom_in":
        cam_data.lens = lens_base
        cam_data.keyframe_insert(data_path="lens", frame=frame_inicio)
        cam_data.lens = lens_base * 1.32
        cam_data.keyframe_insert(data_path="lens", frame=frame_fin)

        cam_obj.location = cam_pos
        cam_obj.keyframe_insert(data_path="location", frame=frame_inicio)
        cam_obj.location = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.14), limites)
        cam_obj.keyframe_insert(data_path="location", frame=frame_fin)

    elif mov_norm == "zoom_out":
        cam_data.lens = lens_base * 1.28
        cam_data.keyframe_insert(data_path="lens", frame=frame_inicio)
        cam_data.lens = lens_base * 0.94
        cam_data.keyframe_insert(data_path="lens", frame=frame_fin)

        pos_cerca = _aplicar_limites_sala(cam_pos.lerp(punto_hacia, 0.12), limites)
        cam_obj.location = pos_cerca
        cam_obj.keyframe_insert(data_path="location", frame=frame_inicio)
        cam_obj.location = cam_pos
        cam_obj.keyframe_insert(data_path="location", frame=frame_fin)

    bpy.context.scene.camera = cam_obj
    return cam_obj


# Perfil de alta calidad para GitHub Actions (CPU, repo público: ~4,5-5 h para ~55 s @ 24 fps)
PERFIL_CI_MUESTRAS_TAA = 6
PERFIL_CI_FPS = 24
PERFIL_CI_RESOLUCION_PCT = 70


def configurar_render_eevee(duracion_segundos, ruta_temporal_prefijo):
    """
    Configura EEVEE en alta calidad para Blender 5.3.1 (1080x1920, 24 FPS):
    - En local: 100% resolución, 24 TAA samples, sombras máximas, Fast GI y Raytracing.
    - En CI (CPU): 24 FPS, 70% resolución (756x1344), 6 TAA samples, sombras suaves (2x5),
      oclusión ambiental ligera (Fast GI AO 1/4) y reflejos ligeros selectivos (RT Screen 1/4).
    - Color Management en AgX con look alegre/saturado ('AgX - Punchy').
    """
    scene = bpy.context.scene

    motores = bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items.keys()
    if "BLENDER_EEVEE_NEXT" in motores:
        scene.render.engine = "BLENDER_EEVEE_NEXT"
    elif "BLENDER_EEVEE" in motores:
        scene.render.engine = "BLENDER_EEVEE"

    if hasattr(scene, "eevee"):
        eevee = scene.eevee
        es_ci = os.environ.get("GITHUB_ACTIONS") == "true"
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
            usar_raytracing = True

        if hasattr(eevee, "taa_render_samples"):
            eevee.taa_render_samples = muestras_taa
        if hasattr(eevee, "use_shadows"):
            eevee.use_shadows = True
        if es_ci:
            # Perfil CPU optimizado (4,5-5 h en Shorts de ~55 s): sombras suaves + AO 1/4 + reflejos ligeros
            for attr, valor in (
                ("shadow_pool_size", "1024"),
                ("shadow_ray_count", 2),
                ("shadow_step_count", 5),
                ("shadow_resolution_scale", 0.8),
                ("use_volumetric_lights", False),
                ("use_volumetric_shadows", False),
                ("use_fast_gi", True),
                ("fast_gi_method", "AMBIENT_OCCLUSION_ONLY"),
                ("fast_gi_resolution", "4"),
                ("fast_gi_ray_count", 1),
                ("fast_gi_step_count", 4),
                ("ray_tracing_method", "SCREEN"),
            ):
                if hasattr(eevee, attr):
                    try:
                        setattr(eevee, attr, valor)
                    except Exception:
                        pass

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
            eevee.use_overscan = True
        if hasattr(eevee, "overscan_size"):
            eevee.overscan_size = 5.0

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

    es_ci = os.environ.get("GITHUB_ACTIONS") == "true"
    fps = PERFIL_CI_FPS if es_ci else 24
    scene.render.fps = fps
    scene.render.fps_base = 1.0
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = PERFIL_CI_RESOLUCION_PCT if es_ci else 100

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

def obtener_ruta_guion():
    argv = sys.argv
    if "--" in argv:
        args_usuario = argv[argv.index("--") + 1:]
        idx = 0
        while idx < len(args_usuario):
            arg = args_usuario[idx]
            if arg in ("--guion", "-g") and idx + 1 < len(args_usuario):
                return args_usuario[idx + 1]
            if arg.startswith("--guion="):
                return arg.split("=", 1)[1]
            if not arg.startswith("-"):
                return arg
            idx += 1

    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    if os.path.exists(os.path.join(dir_proyecto, "guion.json")):
        return "guion.json"
    return "guion_prueba.json"


def renderizar_guion():
    dir_proyecto = os.path.dirname(os.path.abspath(__file__))
    ruta_guion_arg = obtener_ruta_guion()
    ruta_guion = (
        ruta_guion_arg
        if os.path.isabs(ruta_guion_arg)
        else os.path.join(dir_proyecto, ruta_guion_arg)
    )

    if not os.path.exists(ruta_guion):
        raise FileNotFoundError(f"No se encontró el archivo de guion: {ruta_guion}")

    with open(ruta_guion, "r", encoding="utf-8") as f:
        escenas = json.load(f)

    ruta_modelo_base = os.path.join(dir_proyecto, "assets", "personaje_base.blend")
    ruta_perro_base = os.path.join(dir_proyecto, "assets", "perro_base.blend")
    asegurar_modelo_base(ruta_modelo_base)
    asegurar_perro_base(ruta_perro_base)

    output_dir = os.path.join(dir_proyecto, "output")
    os.makedirs(output_dir, exist_ok=True)

    # Limpiar clips previos para no mezclar ejecuciones con distinto número de escenas
    for clip_viejo in glob.glob(os.path.join(output_dir, "escena_*.mp4")):
        os.remove(clip_viejo)
    for tmp_viejo in glob.glob(os.path.join(output_dir, "_tmp_escena_*.mp4")):
        os.remove(tmp_viejo)

    for idx, escena_cfg in enumerate(escenas, start=1):
        nombre_escena = f"escena_{idx}"
        ruta_mp4_final = os.path.join(output_dir, f"{nombre_escena}.mp4")
        prefijo_tmp = os.path.join(output_dir, f"_tmp_{nombre_escena}_")

        print(
            f"\n=== Preparando {nombre_escena} "
            f"(escenario={escena_cfg.get('escenario')}, camara={escena_cfg.get('camara', 'medio')}) ==="
        )

        # 1. Limpiar escena antes de cada plano
        limpiar_escena()

        # 2. Configurar tiempos y parámetros EEVEE + AgX
        duracion = float(escena_cfg.get("duracion", 3))
        f_ini, f_fin, fps = configurar_render_eevee(duracion, prefijo_tmp)

        # 3. Construir escenario (con respaldo automático a 'pueblo') e iluminación acorde
        modo_luz, esc_canonico, info_esc = construir_escenario(
            escena_cfg.get("escenario", "pueblo"),
            frame_fin=f_fin,
        )
        configurar_iluminacion(modo=modo_luz)

        # Registro unificado de entidades enfocables por nombre para el constraint Track To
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

        # 4. Instanciar personajes principales + vecinos secundarios (si existen)
        personajes_principales = list(escena_cfg.get("personajes") or [])
        vecinos_extra = resolver_vecinos_escena(escena_cfg, info_esc)
        todos_personajes = personajes_principales + vecinos_extra

        for p_idx, p_cfg in enumerate(todos_personajes, start=1):
            partes = cargar_personaje(ruta_modelo_base, p_cfg, p_idx)
            accion = p_cfg.get("accion", "")
            emocion = p_cfg.get("emocion", "neutral")

            animar_personaje(
                partes=partes,
                accion=accion,
                frame_inicio=f_ini,
                frame_fin=f_fin,
                fps=fps,
            )
            animar_expresion_facial(
                partes=partes,
                emocion=emocion,
                accion=accion,
                frame_inicio=f_ini,
                frame_fin=f_fin,
                indice_personaje=p_idx,
            )

            nom_p = (p_cfg.get("nombre") or p_cfg.get("rol") or f"personaje_{p_idx}").strip().lower()
            objetivos_enfoque[nom_p] = {"tipo": "personaje", "partes": partes}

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
            if "perro" not in objetivos_enfoque:
                objetivos_enfoque["perro"] = {"tipo": "mascota", "partes": partes_m}

        # 6. Configurar cámara dinámica (preset por defecto 'medio' + Track To + movimiento)
        configurar_camara_dinamica(
            nombre_escenario=esc_canonico,
            preset_camara=escena_cfg.get("camara", "medio"),
            nombre_enfoque=escena_cfg.get("enfoque"),
            movimiento=escena_cfg.get("movimiento", "fijo"),
            objetivos_enfoque=objetivos_enfoque,
            personajes_cfg=personajes_principales or todos_personajes,
            mascotas_cfg=mascotas_cfg,
            frame_inicio=f_ini,
            frame_fin=f_fin,
        )

        # Limpiar posibles temporales previos
        for viejo in glob.glob(f"{prefijo_tmp}*.mp4"):
            os.remove(viejo)

        # 5. Renderizar animación y renombrar al archivo final exacto
        print(f"[RENDER] Renderizando frames {f_ini}..{f_fin} -> {ruta_mp4_final}")
        bpy.ops.render.render(animation=True)

        generados = sorted(glob.glob(f"{prefijo_tmp}*.mp4"))
        if not generados:
            raise RuntimeError(f"Blender no generó el archivo MP4 esperado para {nombre_escena}")

        os.replace(generados[-1], ruta_mp4_final)
        print(f"[OK] Clip guardado en: {ruta_mp4_final}")


if __name__ == "__main__":
    renderizar_guion()

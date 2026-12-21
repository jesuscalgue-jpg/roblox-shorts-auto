"""
constructores.py
Primitivas geométricas low-poly con modificadores Bevel + WeightedNormal,
materiales Principled BSDF y elementos reutilizables (ventanas, puertas,
árboles, farolas, nubes, casas orientables y textos 3D) para los escenarios modulares.
"""

import math
import bpy
import bmesh
from mathutils import Matrix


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


def srgb_a_lineal(c):
    if c <= 0.04045:
        return c / 12.92
    return ((c + 0.055) / 1.055) ** 2.4


def parsear_color(valor):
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
    roughness=0.58,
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
            f"{int(round(rgba[0] * 1000))}_{int(round(rgba[1] * 1000))}_{int(round(rgba[2] * 1000))}_"
            f"r{int(round((roughness or 0.0) * 100))}_m{int(round((metallic or 0.0) * 100))}_"
            f"e{int(round((emission_strength or 0.0) * 100))}_"
            f"{int(round(em_rgba[0] * 100))}_{int(round(em_rgba[1] * 100))}_{int(round(em_rgba[2] * 100))}"
        )
        existente = bpy.data.materials.get(firma)
        if existente is not None:
            return existente
        nombre = firma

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


def crear_material_damero(nombre, color_a, color_b, escala_xy=(1.5, 1.5, 1.5), roughness=0.72):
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


def configurar_cielo_gradiente(paradas_color, z_min=-0.08, z_max=0.52, intensidad=1.15):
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
    padre=None,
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
    if padre is not None:
        obj.parent = padre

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
    padre=None,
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
    if padre is not None:
        obj.parent = padre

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


def crear_tejado_prisma(nombre, ancho, fondo, alto, ubicacion, material, coleccion, padre=None):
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
    if padre is not None:
        obj.parent = padre

    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = 0.03
    mod.segments = 3
    if hasattr(mod, "limit_method"):
        mod.limit_method = "ANGLE"
    wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
    if hasattr(wn, "keep_sharp"):
        wn.keep_sharp = False
    return obj


def crear_texto_3d(
    nombre,
    texto,
    tamano,
    ubicacion,
    material,
    coleccion,
    rotacion=(math.radians(90.0), 0.0, 0.0),
    extrude=0.025,
    bevel_depth=0.006,
    padre=None,
):
    font_curve = bpy.data.curves.new(name=f"{nombre}_Curve", type="FONT")
    font_curve.body = texto
    font_curve.size = tamano
    font_curve.extrude = extrude
    font_curve.bevel_depth = bevel_depth
    font_curve.align_x = "CENTER"
    font_curve.align_y = "CENTER"

    obj_txt = bpy.data.objects.new(nombre, font_curve)
    obj_txt.location = ubicacion
    obj_txt.rotation_euler = rotacion
    if material:
        obj_txt.data.materials.append(material)
    coleccion.objects.link(obj_txt)
    if padre is not None:
        obj_txt.parent = padre
    return obj_txt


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
    signo_interior=1.0,
    padre=None,
):
    """
    Ventana low-poly con marco biselado, travesaños en cruz, alféizar y brillos.
    eje_pared="Y": pared perpendicular a Y (por defecto mira hacia -Y).
    eje_pared="X": pared perpendicular a X (signo_interior=+1 mira a +X, -1 mira a -X).
    """
    grosor_marco = 0.055
    prof = 0.075

    if eje_pared == "Y":
        s = -1.0 if signo_interior >= 0 else 1.0
        crear_bloque(
            f"{prefijo}_Cristal",
            dims=(ancho - 0.06, 0.04, alto - 0.06),
            ubicacion=(x, y_frontal + 0.01 * s, z),
            material=mat_cristal,
            coleccion=coleccion,
            bevel=0.006,
            padre=padre,
        )
        for signo, dz in (("Sup", alto * 0.5), ("Inf", -alto * 0.5)):
            crear_bloque(
                f"{prefijo}_Marco_{signo}",
                dims=(ancho + 0.04, prof, grosor_marco),
                ubicacion=(x, y_frontal + 0.025 * s, z + dz),
                material=mat_marco,
                coleccion=coleccion,
                bevel=0.01,
                padre=padre,
            )
        for signo, dx in (("Izq", -ancho * 0.5), ("Der", ancho * 0.5)):
            crear_bloque(
                f"{prefijo}_Marco_{signo}",
                dims=(grosor_marco, prof, alto + 0.02),
                ubicacion=(x + dx, y_frontal + 0.025 * s, z),
                material=mat_marco,
                coleccion=coleccion,
                bevel=0.01,
                padre=padre,
            )
        crear_bloque(
            f"{prefijo}_Cruz_V",
            dims=(0.032, prof * 0.85, alto - 0.04),
            ubicacion=(x, y_frontal + 0.022 * s, z),
            material=mat_marco,
            coleccion=coleccion,
            bevel=0.006,
            padre=padre,
        )
        crear_bloque(
            f"{prefijo}_Cruz_H",
            dims=(ancho - 0.04, prof * 0.85, 0.032),
            ubicacion=(x, y_frontal + 0.022 * s, z + 0.02),
            material=mat_marco,
            coleccion=coleccion,
            bevel=0.006,
            padre=padre,
        )
        crear_bloque(
            f"{prefijo}_Alfeizar",
            dims=(ancho + 0.14, prof + 0.05, 0.055),
            ubicacion=(x, y_frontal + 0.04 * s, z - alto * 0.5 - 0.035),
            material=mat_alfeizar,
            coleccion=coleccion,
            bevel=0.012,
            padre=padre,
        )
        crear_bloque(
            f"{prefijo}_Brillo_1",
            dims=(0.038, 0.015, alto * 0.42),
            ubicacion=(x - ancho * 0.22, y_frontal + 0.034 * s, z + alto * 0.14),
            material=mat_brillo,
            coleccion=coleccion,
            bevel=0.005,
            rotacion=(0.0, math.radians(-28.0), 0.0),
            padre=padre,
        )
        crear_bloque(
            f"{prefijo}_Brillo_2",
            dims=(0.022, 0.015, alto * 0.26),
            ubicacion=(x - ancho * 0.10, y_frontal + 0.034 * s, z + alto * 0.18),
            material=mat_brillo,
            coleccion=coleccion,
            bevel=0.004,
            rotacion=(0.0, math.radians(-28.0), 0.0),
            padre=padre,
        )
    else:
        s = 1.0 if signo_interior >= 0 else -1.0
        crear_bloque(
            f"{prefijo}_Cristal",
            dims=(0.04, ancho - 0.06, alto - 0.06),
            ubicacion=(x + 0.01 * s, y_frontal, z),
            material=mat_cristal,
            coleccion=coleccion,
            bevel=0.006,
            padre=padre,
        )
        for signo, dz in (("Sup", alto * 0.5), ("Inf", -alto * 0.5)):
            crear_bloque(
                f"{prefijo}_Marco_{signo}",
                dims=(prof, ancho + 0.04, grosor_marco),
                ubicacion=(x + 0.025 * s, y_frontal, z + dz),
                material=mat_marco,
                coleccion=coleccion,
                bevel=0.01,
                padre=padre,
            )
        for signo, dy in (("A", -ancho * 0.5), ("B", ancho * 0.5)):
            crear_bloque(
                f"{prefijo}_Marco_{signo}",
                dims=(prof, grosor_marco, alto + 0.02),
                ubicacion=(x + 0.025 * s, y_frontal + dy, z),
                material=mat_marco,
                coleccion=coleccion,
                bevel=0.01,
                padre=padre,
            )
        crear_bloque(
            f"{prefijo}_Cruz_V",
            dims=(prof * 0.85, 0.032, alto - 0.04),
            ubicacion=(x + 0.022 * s, y_frontal, z),
            material=mat_marco,
            coleccion=coleccion,
            bevel=0.006,
            padre=padre,
        )
        crear_bloque(
            f"{prefijo}_Cruz_H",
            dims=(prof * 0.85, ancho - 0.04, 0.032),
            ubicacion=(x + 0.022 * s, y_frontal, z + 0.02),
            material=mat_marco,
            coleccion=coleccion,
            bevel=0.006,
            padre=padre,
        )
        crear_bloque(
            f"{prefijo}_Alfeizar",
            dims=(prof + 0.05, ancho + 0.14, 0.055),
            ubicacion=(x + 0.04 * s, y_frontal, z - alto * 0.5 - 0.035),
            material=mat_alfeizar,
            coleccion=coleccion,
            bevel=0.012,
            padre=padre,
        )
        crear_bloque(
            f"{prefijo}_Brillo_1",
            dims=(0.015, 0.038, alto * 0.40),
            ubicacion=(x + 0.034 * s, y_frontal - ancho * 0.20, z + alto * 0.14),
            material=mat_brillo,
            coleccion=coleccion,
            bevel=0.005,
            rotacion=(math.radians(26.0), 0.0, 0.0),
            padre=padre,
        )


def construir_puerta_interior(
    prefijo,
    x,
    y,
    coleccion,
    color_hoja="#C27D38",
    color_marco="#FFFFFF",
    eje_pared="Y",
    signo_interior=1.0,
    con_mirilla_cristal=False,
):
    """Construye una puerta interior detallada con marco biselado, paneles y pomo."""
    mat_marco = crear_material_solido(f"mat_pmarco_{prefijo}", color_marco, roughness=0.42)
    mat_hoja = crear_material_solido(f"mat_phoja_{prefijo}", color_hoja, roughness=0.52)
    mat_pomo = crear_material_solido(f"mat_ppomo_{prefijo}", "#FACC15", roughness=0.22, metallic=0.80)

    ancho_p, alto_p = 0.96, 2.12
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    if eje_pared == "Y":
        rot_z = 0.0 if signo_interior >= 0 else math.pi
    else:
        rot_z = math.pi * 0.5 if signo_interior >= 0 else -math.pi * 0.5
    raiz.rotation_euler = (0.0, 0.0, rot_z)
    coleccion.objects.link(raiz)

    # Marco y hoja mirando hacia -Y local
    crear_bloque(
        f"{prefijo}_Marco",
        dims=(ancho_p + 0.14, 0.08, alto_p + 0.07),
        ubicacion=(0.0, -0.02, (alto_p + 0.07) * 0.5),
        material=mat_marco,
        coleccion=coleccion,
        bevel=0.014,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Hoja",
        dims=(ancho_p, 0.07, alto_p),
        ubicacion=(0.0, -0.04, alto_p * 0.5),
        material=mat_hoja,
        coleccion=coleccion,
        bevel=0.016,
        padre=raiz,
    )
    if con_mirilla_cristal:
        mat_vidrio = crear_material_solido(
            f"mat_pvid_{prefijo}",
            "#BAE6FD",
            roughness=0.10,
            emission_hex="#E0F2FE",
            emission_strength=0.45,
        )
        crear_bloque(
            f"{prefijo}_Ventanilla",
            dims=(0.24, 0.03, 0.62),
            ubicacion=(0.0, -0.07, 1.48),
            material=mat_vidrio,
            coleccion=coleccion,
            bevel=0.008,
            padre=raiz,
        )
    else:
        for idx_pan, z_pan in enumerate((0.58, 1.50)):
            crear_bloque(
                f"{prefijo}_Panel_{idx_pan}",
                dims=(ancho_p * 0.68, 0.025, 0.62),
                ubicacion=(0.0, -0.072, z_pan),
                material=mat_marco,
                coleccion=coleccion,
                bevel=0.008,
                padre=raiz,
            )

    crear_bloque(
        f"{prefijo}_Pomo",
        dims=(0.06, 0.07, 0.06),
        ubicacion=(ancho_p * 0.36, -0.09, 1.02),
        material=mat_pomo,
        coleccion=coleccion,
        bevel=0.018,
        padre=raiz,
    )
    return raiz


def construir_arbol_lowpoly(
    prefijo,
    x,
    y,
    coleccion,
    escala=1.0,
    con_frutos=False,
    variante="frondoso",
):
    """Árbol estilo low-poly/bloque en variantes: 'frondoso', 'pino_bloque', 'cerezo' u 'otonal'."""
    mat_tronco = crear_material_solido(f"mat_tronco_{prefijo}", "#6D4C3D", roughness=0.78)
    if variante == "cerezo":
        mat_hoja_1 = crear_material_solido(f"mat_hoja1_{prefijo}", "#F472B6", roughness=0.56)
        mat_hoja_2 = crear_material_solido(f"mat_hoja2_{prefijo}", "#EC4899", roughness=0.54)
        mat_hoja_3 = crear_material_solido(f"mat_hoja3_{prefijo}", "#FBCFE8", roughness=0.52)
    elif variante == "otonal":
        mat_hoja_1 = crear_material_solido(f"mat_hoja1_{prefijo}", "#F97316", roughness=0.56)
        mat_hoja_2 = crear_material_solido(f"mat_hoja2_{prefijo}", "#EA580C", roughness=0.54)
        mat_hoja_3 = crear_material_solido(f"mat_hoja3_{prefijo}", "#FACC15", roughness=0.52)
    else:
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

    if variante == "pino_bloque":
        pisos = [
            ((1.35 * escala, 1.35 * escala, 0.58 * escala), 1.28 * escala, mat_hoja_2, 0.08),
            ((1.05 * escala, 1.05 * escala, 0.54 * escala), 1.78 * escala, mat_hoja_1, 0.35),
            ((0.76 * escala, 0.76 * escala, 0.50 * escala), 2.24 * escala, mat_hoja_2, 0.12),
            ((0.46 * escala, 0.46 * escala, 0.44 * escala), 2.64 * escala, mat_hoja_3, 0.48),
        ]
        for idx_p, (dims, z_p, mat_h, rz) in enumerate(pisos):
            crear_bloque(
                f"{prefijo}_Piso_{idx_p}",
                dims=dims,
                ubicacion=(x, y, z_p),
                material=mat_h,
                coleccion=coleccion,
                bevel=0.10 * escala,
                segments=3,
                rotacion=(0.0, 0.0, rz),
            )
        return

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
        for idx_f, (fx, fy, fz) in enumerate([
            (-0.38, -0.56, 1.32),
            (0.32, -0.54, 1.48),
            (0.05, -0.48, 1.95),
            (-0.28, -0.40, 1.82),
        ]):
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


def construir_farola(prefijo, x, y, z_base, coleccion, dir_brazo=(0.0, -1.0), con_luz=True):
    """Farola urbana low-poly con brazo orientable en cualquier dirección XY."""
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

    dx_n, dy_n = float(dir_brazo[0]), float(dir_brazo[1])
    norm = math.hypot(dx_n, dy_n) or 1.0
    dx_n /= norm
    dy_n /= norm
    ang_z = math.atan2(dy_n, dx_n) - math.pi * 0.5

    crear_bloque(
        f"{prefijo}_Brazo",
        dims=(0.07, 0.54, 0.07),
        ubicacion=(x + dx_n * 0.24, y + dy_n * 0.24, z_base + 2.72),
        material=mat_metal,
        coleccion=coleccion,
        bevel=0.012,
        rotacion=(0.0, 0.0, ang_z),
    )
    xf = x + dx_n * 0.46
    yf = y + dy_n * 0.46
    crear_bloque(
        f"{prefijo}_Sombrero",
        dims=(0.28, 0.28, 0.08),
        ubicacion=(xf, yf, z_base + 2.66),
        material=mat_metal,
        coleccion=coleccion,
        bevel=0.018,
    )
    crear_bloque(
        f"{prefijo}_Cristal_Luz",
        dims=(0.20, 0.20, 0.22),
        ubicacion=(xf, yf, z_base + 2.52),
        material=mat_luz,
        coleccion=coleccion,
        bevel=0.025,
    )

    if con_luz:
        ldata = bpy.data.lights.new(name=f"{prefijo}_PointLight", type="POINT")
        ldata.energy = 26.0
        ldata.color = (1.0, 0.88, 0.62)
        ldata.shadow_soft_size = 0.25
        lobj = bpy.data.objects.new(f"{prefijo}_PointLight", ldata)
        lobj.location = (xf, yf, z_base + 2.36)
        coleccion.objects.link(lobj)


def crear_nube_lowpoly(prefijo, x, y, z, escala, coleccion, frame_fin=72):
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
        crear_bloque(
            f"{prefijo}_Puff_{idx_p}",
            dims=dims,
            ubicacion=off,
            material=mat_nube,
            coleccion=coleccion,
            bevel=0.14 * escala,
            segments=3,
            padre=raiz_nube,
        )

    raiz_nube.location = (x, y, z)
    raiz_nube.keyframe_insert(data_path="location", frame=1)
    raiz_nube.location = (x + 0.28 * escala, y, z + 0.04 * escala)
    raiz_nube.keyframe_insert(data_path="location", frame=max(2, frame_fin))
    return raiz_nube


def construir_casa_orientable(
    prefijo,
    x,
    y,
    color_pared,
    color_tejado,
    color_puerta,
    coleccion,
    escala=1.0,
    rotacion_z_deg=0.0,
    pisos=1,
):
    """
    Casa colorida detallada emparentada a un nodo raíz para poder orientar su fachada
    libremente (hacia la acera izquierda, derecha o frontal) y variar entre 1 o 2 plantas.
    En coordenadas locales de la casa, la puerta mira hacia -Y.
    """
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rotacion_z_deg))
    coleccion.objects.link(raiz)

    mat_pared = crear_material_solido(f"mat_pared_{prefijo}", color_pared, roughness=0.72)
    mat_zocalo = crear_material_solido(f"mat_zocalo_{prefijo}", "#CBD5E1", roughness=0.78)
    mat_tejado = crear_material_solido(f"mat_tejado_{prefijo}", color_tejado, roughness=0.48)
    mat_puerta = crear_material_solido(f"mat_puerta_{prefijo}", color_puerta, roughness=0.55)
    mat_marco = crear_material_solido(f"mat_marco_{prefijo}", "#FFFFFF", roughness=0.42)
    mat_pomo = crear_material_solido(f"mat_pomo_{prefijo}", "#FACC15", roughness=0.22, metallic=0.8)
    mat_cristal = crear_material_solido(
        f"mat_cristal_{prefijo}",
        "#7DD3FC",
        roughness=0.10,
        emission_hex="#BAE6FD",
        emission_strength=0.38,
    )
    mat_brillo = crear_material_solido(
        f"mat_brillo_vent_{prefijo}",
        "#FFFFFF",
        roughness=0.08,
        emission_hex="#FFFFFF",
        emission_strength=0.78,
    )
    mat_chimenea = crear_material_solido(f"mat_chim_{prefijo}", "#B45309", roughness=0.75)

    ancho = 2.65 * escala
    fondo = 2.30 * escala
    alto = (2.35 if pisos == 1 else 3.45) * escala
    y_frente = -fondo * 0.5

    crear_bloque(
        f"{prefijo}_Cuerpo",
        dims=(ancho, fondo, alto),
        ubicacion=(0.0, 0.0, alto * 0.5),
        material=mat_pared,
        coleccion=coleccion,
        bevel=0.035,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Zocalo",
        dims=(ancho + 0.06, fondo + 0.06, 0.24 * escala),
        ubicacion=(0.0, 0.0, 0.12 * escala),
        material=mat_zocalo,
        coleccion=coleccion,
        bevel=0.02,
        padre=raiz,
    )
    crear_tejado_prisma(
        f"{prefijo}_Tejado",
        ancho=ancho + 0.42 * escala,
        fondo=fondo + 0.34 * escala,
        alto=1.18 * escala,
        ubicacion=(0.0, 0.0, alto),
        material=mat_tejado,
        coleccion=coleccion,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Chimenea",
        dims=(0.32 * escala, 0.32 * escala, 0.72 * escala),
        ubicacion=(ancho * 0.26, 0.15 * escala, alto + 0.70 * escala),
        material=mat_chimenea,
        coleccion=coleccion,
        bevel=0.02,
        padre=raiz,
    )

    ancho_p, alto_p = 0.58 * escala, 1.22 * escala
    crear_bloque(
        f"{prefijo}_Puerta_Marco",
        dims=(ancho_p + 0.12 * escala, 0.08, alto_p + 0.08 * escala),
        ubicacion=(0.0, y_frente - 0.02, (alto_p + 0.08 * escala) * 0.5),
        material=mat_marco,
        coleccion=coleccion,
        bevel=0.015,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Puerta_Hoja",
        dims=(ancho_p, 0.09, alto_p),
        ubicacion=(0.0, y_frente - 0.035, alto_p * 0.5),
        material=mat_puerta,
        coleccion=coleccion,
        bevel=0.018,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Puerta_Cristal",
        dims=(ancho_p * 0.52, 0.03, 0.22 * escala),
        ubicacion=(0.0, y_frente - 0.075, alto_p * 0.74),
        material=mat_cristal,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Puerta_Pomo",
        dims=(0.055, 0.06, 0.055),
        ubicacion=(ancho_p * 0.34, y_frente - 0.09, alto_p * 0.48),
        material=mat_pomo,
        coleccion=coleccion,
        bevel=0.018,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Escalon",
        dims=(ancho_p + 0.30 * escala, 0.34 * escala, 0.09 * escala),
        ubicacion=(0.0, y_frente - 0.16 * escala, 0.045 * escala),
        material=mat_zocalo,
        coleccion=coleccion,
        bevel=0.016,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Marquesina",
        dims=(ancho_p + 0.34 * escala, 0.30 * escala, 0.08 * escala),
        ubicacion=(0.0, y_frente - 0.14 * escala, alto_p + 0.15 * escala),
        material=mat_tejado,
        coleccion=coleccion,
        bevel=0.018,
        rotacion=(math.radians(10.0), 0.0, 0.0),
        padre=raiz,
    )

    for idx_v, dx in enumerate((-0.76 * escala, 0.76 * escala)):
        construir_ventana_detallada(
            prefijo=f"{prefijo}_Vent_PB_{idx_v}",
            x=dx,
            y_frontal=y_frente,
            z=1.36 * escala,
            ancho=0.52 * escala,
            alto=0.54 * escala,
            mat_marco=mat_marco,
            mat_cristal=mat_cristal,
            mat_brillo=mat_brillo,
            mat_alfeizar=mat_zocalo,
            coleccion=coleccion,
            eje_pared="Y",
            padre=raiz,
        )

    if pisos >= 2:
        for idx_v2, dx in enumerate((-0.76 * escala, 0.0, 0.76 * escala)):
            construir_ventana_detallada(
                prefijo=f"{prefijo}_Vent_P1_{idx_v2}",
                x=dx,
                y_frontal=y_frente,
                z=2.62 * escala,
                ancho=0.48 * escala,
                alto=0.52 * escala,
                mat_marco=mat_marco,
                mat_cristal=mat_cristal,
                mat_brillo=mat_brillo,
                mat_alfeizar=mat_zocalo,
                coleccion=coleccion,
                eje_pared="Y",
                padre=raiz,
            )

    return raiz


# ---------------------------------------------------------------------------
# Mobiliario urbano y decoración interior reutilizable (low-poly + materiales compartidos)
# ---------------------------------------------------------------------------

def construir_valla_tramo(
    prefijo,
    x_ini,
    x_fin,
    y_ini,
    coleccion,
    y_fin=None,
    z_base=0.0,
    color_hex="#FFFBEB",
):
    """Valla de jardín low-poly entre (x_ini, y_ini) y (x_fin, y_fin) en cualquier orientación."""
    if y_fin is None:
        y_fin = y_ini
    dx = float(x_fin) - float(x_ini)
    dy = float(y_fin) - float(y_ini)
    largo = math.hypot(dx, dy)
    if largo < 0.15:
        return None

    mat_valla = crear_material_solido(f"mat_valla_{prefijo}", color_hex, roughness=0.52)
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = ((x_ini + x_fin) * 0.5, (y_ini + y_fin) * 0.5, z_base)
    raiz.rotation_euler = (0.0, 0.0, math.atan2(dy, dx))
    coleccion.objects.link(raiz)

    for idx_r, z_r in enumerate((0.22, 0.48)):
        crear_bloque(
            f"{prefijo}_Travesano_{idx_r}",
            dims=(largo, 0.05, 0.06),
            ubicacion=(0.0, 0.0, z_r),
            material=mat_valla,
            coleccion=coleccion,
            bevel=0.01,
            padre=raiz,
        )

    paso = 0.24
    num_tablas = max(2, int(round(largo / paso)) + 1)
    for i in range(num_tablas):
        t = i / float(max(1, num_tablas - 1)) - 0.5
        xt = largo * t
        es_poste = i in (0, num_tablas - 1)
        alto_t = 0.68 if es_poste else 0.60
        ancho_t = 0.10 if es_poste else 0.075
        crear_bloque(
            f"{prefijo}_Tabla_{i}",
            dims=(ancho_t, 0.07 if es_poste else 0.045, alto_t),
            ubicacion=(xt, 0.0, alto_t * 0.5),
            material=mat_valla,
            coleccion=coleccion,
            bevel=0.014,
            padre=raiz,
        )
    return raiz


def construir_banco_urbano(prefijo, x, y, coleccion, rot_z_deg=0.0, color_madera="#B46934"):
    """Banco de calle o parque con listones de madera cálida y patas de hierro forjado."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_madera = crear_material_solido(f"mat_banco_mad_{prefijo}", color_madera, roughness=0.52)
    mat_hierro = crear_material_solido(f"mat_banco_fe_{prefijo}", "#1E293B", roughness=0.42, metallic=0.65)

    ancho_b = 1.54
    for idx_s, dy_s in enumerate((-0.16, 0.0, 0.16)):
        crear_bloque(
            f"{prefijo}_Asiento_{idx_s}",
            dims=(ancho_b, 0.13, 0.045),
            ubicacion=(0.0, dy_s, 0.44),
            material=mat_madera,
            coleccion=coleccion,
            bevel=0.012,
            padre=raiz,
        )
    for idx_r, (zr, yr) in enumerate(((0.66, 0.24), (0.82, 0.27))):
        crear_bloque(
            f"{prefijo}_Respaldo_{idx_r}",
            dims=(ancho_b, 0.045, 0.13),
            ubicacion=(0.0, yr, zr),
            material=mat_madera,
            coleccion=coleccion,
            bevel=0.012,
            rotacion=(math.radians(-12.0), 0.0, 0.0),
            padre=raiz,
        )
    for idx_l, dx_l in enumerate((-0.62, 0.62)):
        crear_bloque(
            f"{prefijo}_PataDel_{idx_l}",
            dims=(0.065, 0.075, 0.44),
            ubicacion=(dx_l, -0.17, 0.22),
            material=mat_hierro,
            coleccion=coleccion,
            bevel=0.014,
            padre=raiz,
        )
        crear_bloque(
            f"{prefijo}_PataTras_{idx_l}",
            dims=(0.065, 0.075, 0.88),
            ubicacion=(dx_l, 0.23, 0.44),
            material=mat_hierro,
            coleccion=coleccion,
            bevel=0.014,
            rotacion=(math.radians(-6.0), 0.0, 0.0),
            padre=raiz,
        )
        crear_bloque(
            f"{prefijo}_Brazo_{idx_l}",
            dims=(0.07, 0.44, 0.055),
            ubicacion=(dx_l, 0.03, 0.60),
            material=mat_hierro,
            coleccion=coleccion,
            bevel=0.014,
            padre=raiz,
        )
    return raiz


def construir_papelera_urbana(prefijo, x, y, coleccion, color_cuerpo="#15803D", z_base=0.0):
    """Papelera urbana cilíndrica con aro superior metálico y caperuza."""
    mat_cuerpo = crear_material_solido(f"mat_pap_cuerpo_{prefijo}", color_cuerpo, roughness=0.46)
    mat_metal = crear_material_solido(f"mat_pap_met_{prefijo}", "#334155", roughness=0.38, metallic=0.65)

    crear_cilindro_lowpoly(
        f"{prefijo}_Base",
        radio_inf=0.17,
        radio_sup=0.21,
        alto=0.64,
        ubicacion=(x, y, z_base + 0.32),
        material=mat_cuerpo,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.015,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Aro",
        radio_inf=0.225,
        radio_sup=0.225,
        alto=0.06,
        ubicacion=(x, y, z_base + 0.64),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.01,
    )
    crear_bloque(
        f"{prefijo}_SoporteTapa",
        dims=(0.05, 0.05, 0.18),
        ubicacion=(x, y + 0.19, z_base + 0.74),
        material=mat_metal,
        coleccion=coleccion,
        bevel=0.008,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Caperuza",
        radio_inf=0.24,
        radio_sup=0.10,
        alto=0.08,
        ubicacion=(x, y, z_base + 0.84),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.012,
    )


def construir_macetero_urbano(prefijo, x, y, coleccion, rot_z_deg=0.0, largo=1.30, color_flor="#F43F5E"):
    """Jardinera / macetero rectangular de madera o piedra con tierra, arbustos y flores."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_caja = crear_material_solido(f"mat_mac_caja_{prefijo}", "#9C6644", roughness=0.58)
    mat_borde = crear_material_solido(f"mat_mac_borde_{prefijo}", "#E2E8F0", roughness=0.55)
    mat_tierra = crear_material_solido(f"mat_mac_tierra_{prefijo}", "#4A2E1B", roughness=0.88)
    mat_verde_a = crear_material_solido(f"mat_mac_va_{prefijo}", "#22C55E", roughness=0.54)
    mat_verde_b = crear_material_solido(f"mat_mac_vb_{prefijo}", "#4ADE80", roughness=0.52)
    mat_flor = crear_material_solido(f"mat_mac_fl_{prefijo}", color_flor, roughness=0.38)

    crear_bloque(
        f"{prefijo}_Cuerpo",
        dims=(largo, 0.54, 0.46),
        ubicacion=(0.0, 0.0, 0.23),
        material=mat_caja,
        coleccion=coleccion,
        bevel=0.022,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Reborde",
        dims=(largo + 0.08, 0.62, 0.07),
        ubicacion=(0.0, 0.0, 0.45),
        material=mat_borde,
        coleccion=coleccion,
        bevel=0.015,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Tierra",
        dims=(largo - 0.08, 0.44, 0.05),
        ubicacion=(0.0, 0.0, 0.46),
        material=mat_tierra,
        coleccion=coleccion,
        bevel=0.006,
        padre=raiz,
    )
    for idx_m, dx_m in enumerate((-largo * 0.28, 0.0, largo * 0.28)):
        crear_bloque(
            f"{prefijo}_Mata_{idx_m}",
            dims=(0.42, 0.38, 0.36),
            ubicacion=(dx_m, 0.0, 0.62),
            material=mat_verde_a if idx_m % 2 == 0 else mat_verde_b,
            coleccion=coleccion,
            bevel=0.09,
            padre=raiz,
        )
        crear_bloque(
            f"{prefijo}_Flor_{idx_m}",
            dims=(0.10, 0.10, 0.10),
            ubicacion=(dx_m, -0.10 if idx_m % 2 == 0 else 0.08, 0.80),
            material=mat_flor,
            coleccion=coleccion,
            bevel=0.03,
            padre=raiz,
        )
    return raiz


def construir_buzon_calle(prefijo, x, y, coleccion, rot_z_deg=0.0, color_buzon="#2563EB"):
    """Buzón clásico de barrio con poste, cuerpo abovedado, ranura y banderín rojo."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_poste = crear_material_solido(f"mat_buz_poste_{prefijo}", "#F8FAFC", roughness=0.48)
    mat_cuerpo = crear_material_solido(f"mat_buz_cuerpo_{prefijo}", color_buzon, roughness=0.38, metallic=0.25)
    mat_bandera = crear_material_solido(f"mat_buz_band_{prefijo}", "#EF4444", roughness=0.38)
    mat_ranura = crear_material_solido(f"mat_buz_ran_{prefijo}", "#0F172A", roughness=0.50)

    crear_bloque(
        f"{prefijo}_Poste",
        dims=(0.11, 0.11, 0.96),
        ubicacion=(0.0, 0.0, 0.48),
        material=mat_poste,
        coleccion=coleccion,
        bevel=0.015,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Caja",
        dims=(0.28, 0.46, 0.30),
        ubicacion=(0.0, -0.04, 1.08),
        material=mat_cuerpo,
        coleccion=coleccion,
        bevel=0.055,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Ranura",
        dims=(0.18, 0.03, 0.035),
        ubicacion=(0.0, -0.265, 1.13),
        material=mat_ranura,
        coleccion=coleccion,
        bevel=0.005,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Bandera_Asta",
        dims=(0.025, 0.03, 0.22),
        ubicacion=(0.155, -0.10, 1.18),
        material=mat_bandera,
        coleccion=coleccion,
        bevel=0.005,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Bandera",
        dims=(0.025, 0.11, 0.07),
        ubicacion=(0.155, -0.055, 1.26),
        material=mat_bandera,
        coleccion=coleccion,
        bevel=0.006,
        padre=raiz,
    )
    return raiz


def construir_senal_calle(prefijo, x, y, coleccion, texto="CALLE MAYOR", rot_z_deg=0.0, color_placa="#1D4ED8"):
    """Poste urbano con placa indicadora de calle y texto 3D legible."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_metal = crear_material_solido(f"mat_sen_met_{prefijo}", "#334155", roughness=0.38, metallic=0.68)
    mat_placa = crear_material_solido(f"mat_sen_pl_{prefijo}", color_placa, roughness=0.38)
    mat_borde = crear_material_solido(f"mat_sen_bd_{prefijo}", "#F8FAFC", roughness=0.35)

    crear_cilindro_lowpoly(
        f"{prefijo}_Poste",
        radio_inf=0.045,
        radio_sup=0.040,
        alto=2.45,
        ubicacion=(0.0, 0.0, 1.225),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.006,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Borde",
        dims=(1.12, 0.06, 0.30),
        ubicacion=(0.36, 0.0, 2.24),
        material=mat_borde,
        coleccion=coleccion,
        bevel=0.014,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Placa",
        dims=(1.04, 0.075, 0.23),
        ubicacion=(0.36, 0.0, 2.24),
        material=mat_placa,
        coleccion=coleccion,
        bevel=0.010,
        padre=raiz,
    )
    txt_limpio = (str(texto or "CALLE").strip()[:16]) or "CALLE"
    tam = max(0.085, min(0.135, 1.10 / max(5, len(txt_limpio))))
    crear_texto_3d(
        f"{prefijo}_Texto_Frente",
        txt_limpio,
        tamano=tam,
        ubicacion=(0.36, -0.045, 2.24),
        material=mat_borde,
        coleccion=coleccion,
        extrude=0.012,
        bevel_depth=0.003,
        padre=raiz,
    )
    crear_texto_3d(
        f"{prefijo}_Texto_Dorso",
        txt_limpio,
        tamano=tam,
        ubicacion=(0.36, 0.045, 2.24),
        material=mat_borde,
        coleccion=coleccion,
        rotacion=(math.radians(90.0), 0.0, math.pi),
        extrude=0.012,
        bevel_depth=0.003,
        padre=raiz,
    )
    return raiz


def construir_cajas_madera(prefijo, x, y, coleccion, rot_z_deg=0.0, cantidad=2, z_base=0.0):
    """Grupo de cajas de madera rústica con listones esquineros (1, 2 o 3 apiladas)."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, z_base)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_caja = crear_material_solido(f"mat_caj_mad_{prefijo}", "#C08552", roughness=0.60)
    mat_marco = crear_material_solido(f"mat_caj_mar_{prefijo}", "#8D5B3C", roughness=0.62)

    configs = [
        (0.0, 0.0, 0.52, 0.0),
        (0.56, 0.06, 0.46, 14.0),
        (0.24, 0.02, 0.42, -8.0),
    ]
    for idx in range(max(1, min(3, int(cantidad)))):
        ox, oy, tam, rz = configs[idx]
        cz = (0.52 + tam * 0.5) if idx == 2 else (tam * 0.5)
        crear_bloque(
            f"{prefijo}_Cubo_{idx}",
            dims=(tam, tam, tam),
            ubicacion=(ox, oy, cz),
            material=mat_caja,
            coleccion=coleccion,
            bevel=0.018,
            rotacion=(0.0, 0.0, math.radians(rz)),
            padre=raiz,
        )
        crear_bloque(
            f"{prefijo}_FajaSup_{idx}",
            dims=(tam + 0.03, tam + 0.03, 0.06),
            ubicacion=(ox, oy, cz + tam * 0.38),
            material=mat_marco,
            coleccion=coleccion,
            bevel=0.01,
            rotacion=(0.0, 0.0, math.radians(rz)),
            padre=raiz,
        )
        crear_bloque(
            f"{prefijo}_FajaInf_{idx}",
            dims=(tam + 0.03, tam + 0.03, 0.06),
            ubicacion=(ox, oy, cz - tam * 0.38),
            material=mat_marco,
            coleccion=coleccion,
            bevel=0.01,
            rotacion=(0.0, 0.0, math.radians(rz)),
            padre=raiz,
        )
    return raiz


def construir_planta_maceta(prefijo, x, y, z_base, coleccion, escala=1.0, color_flor="#F43F5E"):
    """Planta ornamental de interior en maceta de terracota con hojas en abanico y flores."""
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


def construir_cuadro_pared(
    prefijo,
    x,
    y,
    z,
    ancho,
    alto,
    coleccion,
    eje_pared="Y",
    signo_interior=1.0,
    color_marco="#8D5B3C",
    color_fondo="#38BDF8",
    color_acento="#FACC15",
    sombra=True,
):
    """Cuadro o póster enmarcado para paredes en eje Y o X con motivos geométricos alegres."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, z)
    if eje_pared == "Y":
        rot_z = 0.0 if signo_interior >= 0 else math.pi
    else:
        rot_z = -math.pi * 0.5 if signo_interior >= 0 else math.pi * 0.5
    raiz.rotation_euler = (0.0, 0.0, rot_z)
    coleccion.objects.link(raiz)

    mat_marco = crear_material_solido(f"mat_cua_mar_{prefijo}", color_marco, roughness=0.45)
    mat_paspartu = crear_material_solido(f"mat_cua_pas_{prefijo}", "#F8FAFC", roughness=0.55)
    mat_lienzo = crear_material_solido(f"mat_cua_fon_{prefijo}", color_fondo, roughness=0.50)
    mat_acento = crear_material_solido(f"mat_cua_ace_{prefijo}", color_acento, roughness=0.42)

    crear_bloque(
        f"{prefijo}_Marco",
        dims=(ancho + 0.14, 0.06, alto + 0.14),
        ubicacion=(0.0, -0.02, 0.0),
        material=mat_marco,
        coleccion=coleccion,
        bevel=0.018,
        padre=raiz,
        sombra=sombra,
    )
    crear_bloque(
        f"{prefijo}_Paspartu",
        dims=(ancho + 0.02, 0.05, alto + 0.02),
        ubicacion=(0.0, -0.032, 0.0),
        material=mat_paspartu,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
        sombra=sombra,
    )
    crear_bloque(
        f"{prefijo}_Lienzo",
        dims=(max(0.18, ancho - 0.10), 0.04, max(0.18, alto - 0.10)),
        ubicacion=(0.0, -0.045, 0.0),
        material=mat_lienzo,
        coleccion=coleccion,
        bevel=0.006,
        padre=raiz,
        sombra=sombra,
    )
    crear_bloque(
        f"{prefijo}_Motivo_Sol",
        dims=(min(ancho, alto) * 0.28, 0.03, min(ancho, alto) * 0.28),
        ubicacion=(ancho * 0.16, -0.06, alto * 0.14),
        material=mat_acento,
        coleccion=coleccion,
        bevel=0.03,
        padre=raiz,
        sombra=sombra,
    )
    crear_bloque(
        f"{prefijo}_Motivo_Colina",
        dims=(ancho * 0.48, 0.03, alto * 0.28),
        ubicacion=(-ancho * 0.10, -0.06, -alto * 0.18),
        material=mat_marco,
        coleccion=coleccion,
        bevel=0.02,
        padre=raiz,
        sombra=sombra,
    )
    return raiz


def construir_estanteria_interior(
    prefijo,
    x,
    y,
    coleccion,
    rot_z_deg=0.0,
    ancho=1.28,
    alto=2.10,
    color_madera="#8D5B3C",
    semilla=0,
):
    """Estantería interior con baldas repletas de libros de colores y cajas organizadoras."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_mad = crear_material_solido(f"mat_est_mad_{prefijo}", color_madera, roughness=0.52)
    mat_tras = crear_material_solido(f"mat_est_tr_{prefijo}", "#FEF3C7", roughness=0.70)
    paleta = ("#EF4444", "#2563EB", "#10B981", "#F59E0B", "#8B5CF6", "#06B6D4", "#EC4899")

    prof = 0.36
    crear_bloque(
        f"{prefijo}_Trasera",
        dims=(ancho - 0.04, 0.04, alto),
        ubicacion=(0.0, prof * 0.5 - 0.02, alto * 0.5),
        material=mat_tras,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )
    for signo, dx in (("Izq", -ancho * 0.5 + 0.035), ("Der", ancho * 0.5 - 0.035)):
        crear_bloque(
            f"{prefijo}_Lateral_{signo}",
            dims=(0.07, prof, alto + 0.04),
            ubicacion=(dx, 0.0, alto * 0.5),
            material=mat_mad,
            coleccion=coleccion,
            bevel=0.014,
            padre=raiz,
        )

    alturas_b = (0.10, alto * 0.36, alto * 0.66, alto * 0.98)
    for idx_b, zb in enumerate(alturas_b):
        crear_bloque(
            f"{prefijo}_Balda_{idx_b}",
            dims=(ancho, prof, 0.055),
            ubicacion=(0.0, 0.0, zb),
            material=mat_mad,
            coleccion=coleccion,
            bevel=0.012,
            padre=raiz,
        )
        if idx_b == len(alturas_b) - 1:
            continue

        if idx_b == 0:
            # Cajas organizadoras en la balda inferior
            for j, dx_c in enumerate((-ancho * 0.24, ancho * 0.24)):
                mat_c = crear_material_solido(
                    f"mat_est_caj_{prefijo}_{j}",
                    paleta[(semilla + j * 2) % len(paleta)],
                    roughness=0.55,
                )
                crear_bloque(
                    f"{prefijo}_CajaOrg_{j}",
                    dims=(ancho * 0.36, prof * 0.76, 0.28),
                    ubicacion=(dx_c, -0.02, zb + 0.17),
                    material=mat_c,
                    coleccion=coleccion,
                    bevel=0.018,
                    padre=raiz,
                )
        else:
            # Libros verticales variados
            for j, frac_x in enumerate((-0.34, -0.24, -0.14, 0.10, 0.21, 0.31)):
                h_lib = 0.26 + ((j + idx_b) % 3) * 0.04
                mat_l = crear_material_solido(
                    f"mat_est_lib_{prefijo}_{idx_b}_{j}",
                    paleta[(semilla + idx_b * 3 + j) % len(paleta)],
                    roughness=0.45,
                )
                crear_bloque(
                    f"{prefijo}_Libro_{idx_b}_{j}",
                    dims=(0.075, 0.22, h_lib),
                    ubicacion=(ancho * frac_x, -0.02, zb + 0.028 + h_lib * 0.5),
                    material=mat_l,
                    coleccion=coleccion,
                    bevel=0.01,
                    padre=raiz,
                )
    return raiz


def construir_lampara_pie(prefijo, x, y, coleccion, color_pantalla="#FDE68A", con_luz=False):
    """Lámpara de pie elegante con base pesada, mástil estilizado y pantalla cálida emisiva."""
    mat_metal = crear_material_solido(f"mat_lpie_met_{prefijo}", "#334155", roughness=0.36, metallic=0.70)
    mat_pantalla = crear_material_solido(
        f"mat_lpie_pant_{prefijo}",
        color_pantalla,
        roughness=0.25,
        emission_hex="#FBBF24",
        emission_strength=2.6,
    )

    crear_cilindro_lowpoly(
        f"{prefijo}_Base",
        radio_inf=0.22,
        radio_sup=0.18,
        alto=0.06,
        ubicacion=(x, y, 0.03),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.012,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Mastil",
        radio_inf=0.026,
        radio_sup=0.022,
        alto=1.52,
        ubicacion=(x, y, 0.80),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.004,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Pantalla",
        radio_inf=0.26,
        radio_sup=0.16,
        alto=0.34,
        ubicacion=(x, y, 1.66),
        material=mat_pantalla,
        coleccion=coleccion,
        segmentos=14,
        bevel=0.016,
    )
    if con_luz:
        ldata = bpy.data.lights.new(name=f"{prefijo}_Luz", type="POINT")
        ldata.energy = 38.0
        ldata.color = (1.0, 0.86, 0.58)
        ldata.use_shadow = False
        lobj = bpy.data.objects.new(f"{prefijo}_Luz", ldata)
        lobj.location = (x, y, 1.56)
        coleccion.objects.link(lobj)


def construir_lampara_colgante(prefijo, x, y, z_techo, z_pantalla, color_pantalla, coleccion, con_luz=False):
    """Lámpara colgante de techo con florón, cable, pantalla de color y bombilla cálida."""
    mat_cable = crear_material_solido(f"mat_cable_{prefijo}", "#1E293B", roughness=0.50)
    mat_pantalla = crear_material_solido(f"mat_pant_{prefijo}", color_pantalla, roughness=0.35, metallic=0.15)
    mat_interior = crear_material_solido(
        f"mat_bombilla_{prefijo}",
        "#FEF9C3",
        roughness=0.10,
        emission_hex="#FDE047",
        emission_strength=4.2,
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
    if con_luz:
        ldata = bpy.data.lights.new(name=f"{prefijo}_Luz", type="POINT")
        ldata.energy = 40.0
        ldata.color = (1.0, 0.90, 0.72)
        ldata.use_shadow = False
        lobj = bpy.data.objects.new(f"{prefijo}_Luz", ldata)
        lobj.location = (x, y, z_pantalla - 0.18)
        coleccion.objects.link(lobj)


def construir_perchero_pie(prefijo, x, y, coleccion, color_madera="#8D5B3C", color_prenda="#EF4444"):
    """Perchero de pie clásico con cruceta de base, brazos superiores y gorro/abrigo colgado."""
    mat_mad = crear_material_solido(f"mat_per_mad_{prefijo}", color_madera, roughness=0.52)
    mat_tela = crear_material_solido(f"mat_per_tela_{prefijo}", color_prenda, roughness=0.62)
    mat_gorro = crear_material_solido(f"mat_per_gor_{prefijo}", "#FACC15", roughness=0.50)

    for idx_p, rz in enumerate((0.0, 90.0)):
        crear_bloque(
            f"{prefijo}_Base_{idx_p}",
            dims=(0.56, 0.08, 0.06),
            ubicacion=(x, y, 0.03),
            material=mat_mad,
            coleccion=coleccion,
            bevel=0.015,
            rotacion=(0.0, 0.0, math.radians(rz)),
        )
    crear_cilindro_lowpoly(
        f"{prefijo}_Mastil",
        radio_inf=0.038,
        radio_sup=0.032,
        alto=1.74,
        ubicacion=(x, y, 0.90),
        material=mat_mad,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.008,
    )
    for k in range(4):
        ang = (k / 4.0) * 2.0 * math.pi + 0.4
        crear_bloque(
            f"{prefijo}_Gancho_{k}",
            dims=(0.04, 0.22, 0.04),
            ubicacion=(x + math.cos(ang) * 0.10, y + math.sin(ang) * 0.10, 1.64),
            material=mat_mad,
            coleccion=coleccion,
            bevel=0.01,
            rotacion=(math.radians(-28.0), 0.0, ang - math.pi * 0.5),
        )
    # Prenda decorativa y gorra colgadas para darle vida
    crear_bloque(
        f"{prefijo}_Abrigo",
        dims=(0.24, 0.16, 0.56),
        ubicacion=(x + 0.11, y - 0.08, 1.32),
        material=mat_tela,
        coleccion=coleccion,
        bevel=0.04,
        rotacion=(0.0, 0.0, math.radians(-20.0)),
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Sombrero",
        radio_inf=0.15,
        radio_sup=0.11,
        alto=0.11,
        ubicacion=(x - 0.10, y + 0.08, 1.74),
        material=mat_gorro,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.02,
        rotacion=(math.radians(18.0), math.radians(-14.0), 0.0),
    )


def construir_mesa_auxiliar(prefijo, x, y, coleccion, rot_z_deg=0.0, color_madera="#A46B46"):
    """Mesa auxiliar / consola decorativa con tablero biselado, balda inferior y 4 patas."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_mad = crear_material_solido(f"mat_maux_mad_{prefijo}", color_madera, roughness=0.48)
    mat_metal = crear_material_solido(f"mat_maux_met_{prefijo}", "#334155", roughness=0.38, metallic=0.65)

    crear_bloque(
        f"{prefijo}_Tablero",
        dims=(0.96, 0.48, 0.06),
        ubicacion=(0.0, 0.0, 0.72),
        material=mat_mad,
        coleccion=coleccion,
        bevel=0.016,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_BaldaInf",
        dims=(0.84, 0.38, 0.04),
        ubicacion=(0.0, 0.0, 0.24),
        material=mat_mad,
        coleccion=coleccion,
        bevel=0.012,
        padre=raiz,
    )
    for idx_p, (dx, dy) in enumerate(((-0.41, -0.18), (0.41, -0.18), (-0.41, 0.18), (0.41, 0.18))):
        crear_cilindro_lowpoly(
            f"{prefijo}_Pata_{idx_p}",
            radio_inf=0.025,
            radio_sup=0.028,
            alto=0.70,
            ubicacion=(dx, dy, 0.35),
            material=mat_metal,
            coleccion=coleccion,
            segmentos=8,
            bevel=0.004,
            padre=raiz,
        )
    return raiz


def construir_alfombra(
    prefijo,
    x,
    y,
    ancho,
    largo,
    coleccion,
    color_borde="#FEF3C7",
    color_centro="#EF4444",
    rot_z_deg=0.0,
):
    """Alfombra rectangular bicolor ultrafina para enmarcar zonas interiores sin cubrir los pies."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_borde = crear_material_solido(f"mat_alf_bd_{prefijo}", color_borde, roughness=0.82)
    mat_centro = crear_material_solido(f"mat_alf_ct_{prefijo}", color_centro, roughness=0.82)

    crear_bloque(
        f"{prefijo}_Borde",
        dims=(ancho, largo, 0.009),
        ubicacion=(0.0, 0.0, 0.0045),
        material=mat_borde,
        coleccion=coleccion,
        bevel=0.003,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Centro",
        dims=(max(0.2, ancho - 0.30), max(0.2, largo - 0.30), 0.011),
        ubicacion=(0.0, 0.0, 0.006),
        material=mat_centro,
        coleccion=coleccion,
        bevel=0.003,
        padre=raiz,
    )
    return raiz

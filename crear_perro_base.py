"""
crear_perro_base.py
Genera un modelo 3D estilizado de un perro low-poly estilo Roblox expresivo
en assets/perro_base.blend, manteniendo la misma estética de bordes biselados
suaves (Bevel + WeightedNormal) que assets/personaje_base.blend.

Incluye:
- Cuerpo redondeado con mancha pectoral y collar con placa dorada.
- Cabeza articulada, hocico con trufa brillante y lengua móvil.
- Orejas articuladas independientes.
- Ojos expresivos multicapa (esclerótica blanca, pupila oscura y doble brillo).
- 4 patas articuladas con zarpas que apoyan exactamente en z = 0.0.
- Cola móvil con pivote en la base para animación de meneo.

Ejecución:
    blender --background --python crear_perro_base.py
"""

import math
import os
import bpy
import bmesh
from mathutils import Matrix, Vector


def limpiar_escena_completa():
    """Elimina todos los objetos, colecciones extra y bloques de datos huérfanos."""
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    for col in list(bpy.data.collections):
        bpy.data.collections.remove(col)
    for mesh in list(bpy.data.meshes):
        bpy.data.meshes.remove(mesh)
    for mat in list(bpy.data.materials):
        bpy.data.materials.remove(mat)


def crear_material(
    nombre,
    color_rgba,
    roughness=0.50,
    metallic=0.0,
    emission_color=None,
    emission_strength=0.0,
):
    """Crea un material Principled BSDF compatible con Blender 4.x y 5.x."""
    mat = bpy.data.materials.new(name=nombre)
    if mat.node_tree is None:
        mat.use_nodes = True

    bsdf = next(
        (n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"),
        None,
    )
    if bsdf:
        bsdf.inputs["Base Color"].default_value = color_rgba
        bsdf.inputs["Roughness"].default_value = roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = metallic
        if emission_strength > 0.0:
            col_em = emission_color if emission_color is not None else color_rgba
            if "Emission Color" in bsdf.inputs:
                bsdf.inputs["Emission Color"].default_value = col_em
            elif "Emission" in bsdf.inputs:
                bsdf.inputs["Emission"].default_value = col_em
            if "Emission Strength" in bsdf.inputs:
                bsdf.inputs["Emission Strength"].default_value = emission_strength

    mat.diffuse_color = color_rgba
    return mat


def agregar_bevel_suave(obj, width=0.035, segments=4, usar_weighted_normal=True):
    """Añade un modificador Bevel suave + Weighted Normal para bordes redondeados limpios."""
    mod = obj.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = width
    mod.segments = segments
    if hasattr(mod, "limit_method"):
        mod.limit_method = "ANGLE"
    if hasattr(mod, "clamp_overlap"):
        mod.clamp_overlap = True

    if usar_weighted_normal:
        wn = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
        if hasattr(wn, "keep_sharp"):
            wn.keep_sharp = False
    return mod


def crear_caja_mesh(
    nombre,
    dimensiones,
    offset_pivote=(0.0, 0.0, 0.0),
    ubicacion=(0.0, 0.0, 0.0),
    rotacion=(0.0, 0.0, 0.0),
    material=None,
    padre=None,
    coleccion=None,
    bevel_width=0.03,
    bevel_segments=4,
    suavizar=True,
    etiqueta_parte="",
):
    """
    Crea un bloque con dimensiones exactas, sombreado suave y desplazamiento interno
    respecto a su pivote manteniendo scale=(1,1,1).
    """
    mesh = bpy.data.meshes.new(f"{nombre}_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    mat_escala = Matrix.Diagonal((dimensiones[0], dimensiones[1], dimensiones[2], 1.0))
    bmesh.ops.transform(bm, matrix=mat_escala, verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(offset_pivote), verts=bm.verts)

    if suavizar:
        for face in bm.faces:
            face.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(nombre, mesh)
    obj.location = ubicacion
    obj.rotation_euler = rotacion

    if coleccion is not None:
        coleccion.objects.link(obj)
    else:
        bpy.context.scene.collection.objects.link(obj)

    if material is not None:
        obj.data.materials.append(material)

    if padre is not None:
        obj.parent = padre

    if bevel_width > 0:
        agregar_bevel_suave(
            obj,
            width=bevel_width,
            segments=bevel_segments,
            usar_weighted_normal=suavizar,
        )

    if etiqueta_parte:
        obj["parte"] = etiqueta_parte

    return obj


def crear_brillos_ojo_perro(nombre, padre_pupila, mat_brillo, coleccion, etiqueta_parte):
    """Crea dos puntos de brillo blanco (principal + secundario) en una sola malla."""
    mesh = bpy.data.meshes.new(f"{nombre}_Mesh")
    bm = bmesh.new()

    puntos = [
        ((0.020, 0.010, 0.020), (-0.011, -0.006, 0.016)),
        ((0.010, 0.010, 0.010), (0.011, -0.006, -0.014)),
    ]
    for dims, centro in puntos:
        verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        bmesh.ops.transform(bm, matrix=Matrix.Diagonal((*dims, 1.0)), verts=verts)
        bmesh.ops.translate(bm, vec=Vector(centro), verts=verts)

    for face in bm.faces:
        face.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(nombre, mesh)
    obj.location = (0.0, 0.0, 0.0)
    coleccion.objects.link(obj)
    obj.data.materials.append(mat_brillo)
    obj.parent = padre_pupila
    agregar_bevel_suave(obj, width=0.004, segments=2, usar_weighted_normal=True)
    obj["parte"] = etiqueta_parte
    return obj


def crear_ojo_perro(
    sufijo,
    x_pos,
    offset_pupila_x,
    cabeza,
    coleccion,
    mat_blanco,
    mat_pupila,
    mat_brillo,
):
    """Construye un ojo expresivo con esclerótica, pupila y doble brillo blanco."""
    etiqueta_base = sufijo.lower()
    ojo = crear_caja_mesh(
        nombre=f"Perro_Ojo_{sufijo}",
        dimensiones=(0.084, 0.022, 0.094),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(x_pos, -0.242, 0.215),
        material=mat_blanco,
        padre=cabeza,
        coleccion=coleccion,
        bevel_width=0.016,
        bevel_segments=3,
        etiqueta_parte=f"ojo_{etiqueta_base}",
    )

    pupila = crear_caja_mesh(
        nombre=f"Perro_Pupila_{sufijo}",
        dimensiones=(0.056, 0.018, 0.068),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(offset_pupila_x, -0.006, -0.002),
        material=mat_pupila,
        padre=ojo,
        coleccion=coleccion,
        bevel_width=0.013,
        bevel_segments=3,
        etiqueta_parte=f"pupila_{etiqueta_base}",
    )

    crear_brillos_ojo_perro(
        nombre=f"Perro_Brillo_Ojo_{sufijo}",
        padre_pupila=pupila,
        mat_brillo=mat_brillo,
        coleccion=coleccion,
        etiqueta_parte=f"brillo_{etiqueta_base}",
    )
    return ojo


def crear_pata_articulada(
    nombre,
    ubicacion,
    mat_pelaje,
    mat_claro,
    cuerpo,
    coleccion,
    etiqueta_parte,
):
    """
    Crea una pata articulada con pivote en hombro/cadera (z local = -0.08 respecto al cuerpo
    en z=0.44 -> pivote en z=0.36 global) y zarpa inferior que apoya exactamente en z = 0.0.
    """
    pata = crear_caja_mesh(
        nombre=nombre,
        dimensiones=(0.125, 0.135, 0.34),
        offset_pivote=(0.0, 0.0, -0.17),
        ubicacion=ubicacion,
        material=mat_pelaje,
        padre=cuerpo,
        coleccion=coleccion,
        bevel_width=0.032,
        bevel_segments=4,
        etiqueta_parte=etiqueta_parte,
    )

    crear_caja_mesh(
        nombre=f"{nombre}_Zarpa",
        dimensiones=(0.134, 0.168, 0.070),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.0, -0.022, -0.325),
        material=mat_claro,
        padre=pata,
        coleccion=coleccion,
        bevel_width=0.024,
        bevel_segments=3,
        etiqueta_parte=f"zarpa_{etiqueta_parte}",
    )
    return pata


def construir_perro_base():
    limpiar_escena_completa()

    col = bpy.data.collections.new("PerroBase")
    bpy.context.scene.collection.children.link(col)

    # Materiales base cálidos y expresivos
    mat_pelaje = crear_material("mat_pelaje", (0.82, 0.52, 0.22, 1.0), roughness=0.54)
    mat_pelaje_claro = crear_material("mat_pelaje_claro", (0.96, 0.87, 0.72, 1.0), roughness=0.55)
    mat_trufa = crear_material("mat_trufa", (0.04, 0.04, 0.05, 1.0), roughness=0.18)
    mat_lengua = crear_material("mat_lengua", (0.92, 0.35, 0.43, 1.0), roughness=0.38)
    mat_collar = crear_material("mat_collar", (0.90, 0.18, 0.22, 1.0), roughness=0.40)
    mat_placa = crear_material(
        "mat_placa",
        (0.98, 0.80, 0.16, 1.0),
        roughness=0.22,
        metallic=0.80,
    )

    mat_ojo_blanco = crear_material("mat_ojo_blanco", (0.98, 0.99, 1.0, 1.0), roughness=0.16)
    mat_ojos = crear_material("mat_ojos", (0.025, 0.03, 0.045, 1.0), roughness=0.10)
    mat_brillo_ojo = crear_material(
        "mat_brillo_ojo",
        (1.0, 1.0, 1.0, 1.0),
        roughness=0.05,
        emission_strength=0.48,
    )

    # Root en el suelo (z = 0.0), el perro mira hacia -Y (igual que Personaje_Root)
    root = bpy.data.objects.new("Perro_Root", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.4
    root.location = (0.0, 0.0, 0.0)
    root["parte"] = "root"
    col.objects.link(root)

    # Cuerpo principal con bordes muy suaves
    cuerpo = crear_caja_mesh(
        nombre="Perro_Cuerpo",
        dimensiones=(0.40, 0.72, 0.34),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.0, 0.0, 0.44),
        material=mat_pelaje,
        padre=root,
        coleccion=col,
        bevel_width=0.065,
        bevel_segments=4,
        etiqueta_parte="cuerpo",
    )

    # Mancha frontal clara en el pecho
    crear_caja_mesh(
        nombre="Perro_Pecho",
        dimensiones=(0.24, 0.06, 0.21),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.0, -0.345, -0.02),
        material=mat_pelaje_claro,
        padre=cuerpo,
        coleccion=col,
        bevel_width=0.025,
        bevel_segments=3,
        etiqueta_parte="pecho",
    )

    # Collar colorido con chapita dorada
    crear_caja_mesh(
        nombre="Perro_Collar",
        dimensiones=(0.35, 0.22, 0.075),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.0, -0.28, 0.16),
        rotacion=(math.radians(16.0), 0.0, 0.0),
        material=mat_collar,
        padre=cuerpo,
        coleccion=col,
        bevel_width=0.022,
        bevel_segments=3,
        etiqueta_parte="collar",
    )
    crear_caja_mesh(
        nombre="Perro_Placa",
        dimensiones=(0.072, 0.028, 0.072),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.0, -0.395, 0.105),
        material=mat_placa,
        padre=cuerpo,
        coleccion=col,
        bevel_width=0.020,
        bevel_segments=3,
        etiqueta_parte="placa",
    )

    # Cabeza expresiva con pivote en el cuello
    cabeza = crear_caja_mesh(
        nombre="Perro_Cabeza",
        dimensiones=(0.40, 0.38, 0.36),
        offset_pivote=(0.0, -0.05, 0.16),
        ubicacion=(0.0, -0.30, 0.18),
        material=mat_pelaje,
        padre=cuerpo,
        coleccion=col,
        bevel_width=0.072,
        bevel_segments=4,
        etiqueta_parte="cabeza",
    )

    # Hocico prominente hacia -Y con trufa oscura brillante y lengua simpática
    hocico = crear_caja_mesh(
        nombre="Perro_Hocico",
        dimensiones=(0.22, 0.18, 0.15),
        offset_pivote=(0.0, -0.07, 0.0),
        ubicacion=(0.0, -0.235, 0.088),
        material=mat_pelaje_claro,
        padre=cabeza,
        coleccion=col,
        bevel_width=0.042,
        bevel_segments=4,
        etiqueta_parte="hocico",
    )
    crear_caja_mesh(
        nombre="Perro_Trufa",
        dimensiones=(0.095, 0.055, 0.062),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.0, -0.155, 0.044),
        material=mat_trufa,
        padre=hocico,
        coleccion=col,
        bevel_width=0.022,
        bevel_segments=3,
        etiqueta_parte="trufa",
    )
    crear_caja_mesh(
        nombre="Perro_Lengua",
        dimensiones=(0.076, 0.075, 0.026),
        offset_pivote=(0.0, -0.02, 0.0),
        ubicacion=(0.0, -0.125, -0.062),
        rotacion=(math.radians(14.0), 0.0, 0.0),
        material=mat_lengua,
        padre=hocico,
        coleccion=col,
        bevel_width=0.010,
        bevel_segments=3,
        etiqueta_parte="lengua",
    )

    # Ojos con esclerótica, pupila y doble reflejo blanco + cejitas expresivas
    crear_ojo_perro(
        sufijo="Izq",
        x_pos=-0.105,
        offset_pupila_x=0.004,
        cabeza=cabeza,
        coleccion=col,
        mat_blanco=mat_ojo_blanco,
        mat_pupila=mat_ojos,
        mat_brillo=mat_brillo_ojo,
    )
    crear_ojo_perro(
        sufijo="Der",
        x_pos=0.105,
        offset_pupila_x=-0.004,
        cabeza=cabeza,
        coleccion=col,
        mat_blanco=mat_ojo_blanco,
        mat_pupila=mat_ojos,
        mat_brillo=mat_brillo_ojo,
    )
    crear_caja_mesh(
        nombre="Perro_Ceja_Izq",
        dimensiones=(0.076, 0.022, 0.025),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(-0.105, -0.244, 0.285),
        rotacion=(0.0, math.radians(-8.0), 0.0),
        material=mat_pelaje_claro,
        padre=cabeza,
        coleccion=col,
        bevel_width=0.008,
        bevel_segments=2,
        etiqueta_parte="ceja_izq",
    )
    crear_caja_mesh(
        nombre="Perro_Ceja_Der",
        dimensiones=(0.076, 0.022, 0.025),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.105, -0.244, 0.285),
        rotacion=(0.0, math.radians(8.0), 0.0),
        material=mat_pelaje_claro,
        padre=cabeza,
        coleccion=col,
        bevel_width=0.008,
        bevel_segments=2,
        etiqueta_parte="ceja_der",
    )

    # Orejas articuladas caídas con gracia a ambos lados de la cabeza
    crear_caja_mesh(
        nombre="Perro_Oreja_Izq",
        dimensiones=(0.088, 0.145, 0.235),
        offset_pivote=(-0.025, 0.0, -0.10),
        ubicacion=(-0.188, -0.03, 0.295),
        rotacion=(math.radians(6.0), math.radians(18.0), 0.0),
        material=mat_pelaje,
        padre=cabeza,
        coleccion=col,
        bevel_width=0.032,
        bevel_segments=3,
        etiqueta_parte="oreja_izq",
    )
    crear_caja_mesh(
        nombre="Perro_Oreja_Der",
        dimensiones=(0.088, 0.145, 0.235),
        offset_pivote=(0.025, 0.0, -0.10),
        ubicacion=(0.188, -0.03, 0.295),
        rotacion=(math.radians(6.0), math.radians(-18.0), 0.0),
        material=mat_pelaje,
        padre=cabeza,
        coleccion=col,
        bevel_width=0.032,
        bevel_segments=3,
        etiqueta_parte="oreja_der",
    )

    # 4 patas articuladas desde hombros y caderas (tocan z = 0.0)
    crear_pata_articulada(
        nombre="Perro_Pata_Del_Izq",
        ubicacion=(-0.13, -0.22, -0.08),
        mat_pelaje=mat_pelaje,
        mat_claro=mat_pelaje_claro,
        cuerpo=cuerpo,
        coleccion=col,
        etiqueta_parte="pata_del_izq",
    )
    crear_pata_articulada(
        nombre="Perro_Pata_Del_Der",
        ubicacion=(0.13, -0.22, -0.08),
        mat_pelaje=mat_pelaje,
        mat_claro=mat_pelaje_claro,
        cuerpo=cuerpo,
        coleccion=col,
        etiqueta_parte="pata_del_der",
    )
    crear_pata_articulada(
        nombre="Perro_Pata_Tras_Izq",
        ubicacion=(-0.13, 0.23, -0.08),
        mat_pelaje=mat_pelaje,
        mat_claro=mat_pelaje_claro,
        cuerpo=cuerpo,
        coleccion=col,
        etiqueta_parte="pata_tras_izq",
    )
    crear_pata_articulada(
        nombre="Perro_Pata_Tras_Der",
        ubicacion=(0.13, 0.23, -0.08),
        mat_pelaje=mat_pelaje,
        mat_claro=mat_pelaje_claro,
        cuerpo=cuerpo,
        coleccion=col,
        etiqueta_parte="pata_tras_der",
    )

    # Cola móvil con pivote en la base trasera del cuerpo y punta clara
    cola = crear_caja_mesh(
        nombre="Perro_Cola",
        dimensiones=(0.092, 0.092, 0.28),
        offset_pivote=(0.0, 0.0, 0.13),
        ubicacion=(0.0, 0.35, 0.11),
        rotacion=(math.radians(-42.0), 0.0, 0.0),
        material=mat_pelaje,
        padre=cuerpo,
        coleccion=col,
        bevel_width=0.032,
        bevel_segments=3,
        etiqueta_parte="cola",
    )
    crear_caja_mesh(
        nombre="Perro_Cola_Punta",
        dimensiones=(0.086, 0.086, 0.095),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.0, 0.0, 0.26),
        material=mat_pelaje_claro,
        padre=cola,
        coleccion=col,
        bevel_width=0.028,
        bevel_segments=3,
        etiqueta_parte="cola_punta",
    )

    # Limpiar rutas locales del sistema operativo en espacios File Browser antes de guardar
    for screen in bpy.data.screens:
        for area in screen.areas:
            for space in area.spaces:
                params = getattr(space, "params", None)
                if params is not None and hasattr(params, "directory"):
                    params.directory = b"/" * 240
                    params.directory = b"//"
    for scene in bpy.data.scenes:
        scene.render.filepath = "//"

    base_dir = os.path.dirname(os.path.abspath(__file__))
    assets_dir = os.path.join(base_dir, "assets")
    os.makedirs(assets_dir, exist_ok=True)
    ruta_salida = os.path.join(assets_dir, "perro_base.blend")

    bpy.ops.wm.save_as_mainfile(filepath=ruta_salida, compress=True)
    print(f"[OK] Modelo de perro base guardado en: {ruta_salida}")


if __name__ == "__main__":
    construir_perro_base()

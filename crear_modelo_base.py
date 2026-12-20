"""
crear_modelo_base.py
Genera un personaje base low-poly estilo Roblox expresivo en assets/personaje_base.blend.
Incluye ojos multicapa (esclerótica, pupila y brillos blancos), cejas móviles,
boca articulada con comisuras y lengua, y modificadores Bevel suaves en todo el cuerpo.

Ejecución:
    blender --background --python crear_modelo_base.py
"""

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


def agregar_bevel_suave(obj, width=0.045, segments=4, usar_weighted_normal=True):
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
    material=None,
    padre=None,
    coleccion=None,
    bevel_width=0.04,
    bevel_segments=4,
    suavizar=True,
    etiqueta_parte="",
):
    """
    Crea un bloque con dimensiones exactas, sombreado suave y desplazamiento interno
    respecto a su pivote manteniendo scale=(1,1,1) para que animaciones y biseles sean limpios.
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


def crear_brillos_ojo(nombre, padre_pupila, mat_brillo, coleccion, etiqueta_parte):
    """Crea dos puntos de brillo blanco (principal + secundario) en una sola malla ligera."""
    mesh = bpy.data.meshes.new(f"{nombre}_Mesh")
    bm = bmesh.new()

    puntos = [
        # Brillo superior izquierdo principal
        ((0.022, 0.010, 0.022), (-0.013, -0.006, 0.019)),
        # Brillo inferior derecho secundario
        ((0.011, 0.010, 0.011), (0.013, -0.006, -0.017)),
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


def crear_ojo_expresivo(
    sufijo,
    x_pos,
    offset_pupila_x,
    cabeza,
    coleccion,
    mat_blanco,
    mat_pupila,
    mat_brillo,
):
    """
    Construye un ojo expresivo con esclerótica blanca, pupila oscura brillante y
    doble reflejo de luz blanco. La jerarquía permite parpadear escalando el ojo raíz.
    """
    etiqueta_base = sufijo.lower()  # "izq" o "der"
    ojo = crear_caja_mesh(
        nombre=f"Ojo_{sufijo}",
        dimensiones=(0.094, 0.022, 0.108),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(x_pos, -0.251, 0.265),
        material=mat_blanco,
        padre=cabeza,
        coleccion=coleccion,
        bevel_width=0.018,
        bevel_segments=3,
        etiqueta_parte=f"ojo_{etiqueta_base}",
    )

    pupila = crear_caja_mesh(
        nombre=f"Pupila_{sufijo}",
        dimensiones=(0.062, 0.018, 0.078),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(offset_pupila_x, -0.006, -0.003),
        material=mat_pupila,
        padre=ojo,
        coleccion=coleccion,
        bevel_width=0.014,
        bevel_segments=3,
        etiqueta_parte=f"pupila_{etiqueta_base}",
    )

    crear_brillos_ojo(
        nombre=f"Brillo_Ojo_{sufijo}",
        padre_pupila=pupila,
        mat_brillo=mat_brillo,
        coleccion=coleccion,
        etiqueta_parte=f"brillo_{etiqueta_base}",
    )
    return ojo


def crear_brazo_bicolor(
    nombre,
    ubicacion,
    mat_camiseta,
    mat_piel,
    padre,
    coleccion,
    etiqueta_parte,
):
    """
    Crea un brazo estilo Roblox redondeado con pivote en el hombro:
    - Parte superior (manga): mat_camiseta
    - Parte inferior (mano): mat_piel
    """
    ancho, fondo, alto = 0.34, 0.34, 0.78
    z_top = 0.08
    z_bottom = z_top - alto
    z_corte_mano = z_bottom + 0.22

    mesh = bpy.data.meshes.new(f"{nombre}_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)

    mat_escala = Matrix.Diagonal((ancho, fondo, alto, 1.0))
    bmesh.ops.transform(bm, matrix=mat_escala, verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector((0.0, 0.0, (z_top + z_bottom) * 0.5)), verts=bm.verts)

    geom = list(bm.verts) + list(bm.edges) + list(bm.faces)
    bmesh.ops.bisect_plane(
        bm,
        geom=geom,
        plane_co=Vector((0.0, 0.0, z_corte_mano)),
        plane_no=Vector((0.0, 0.0, 1.0)),
    )

    for face in bm.faces:
        face.smooth = True
        centro = face.calc_center_median()
        face.material_index = 0 if centro.z >= z_corte_mano else 1

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(nombre, mesh)
    obj.location = ubicacion
    coleccion.objects.link(obj)

    obj.data.materials.append(mat_camiseta)  # slot 0: manga
    obj.data.materials.append(mat_piel)      # slot 1: mano

    obj.parent = padre
    agregar_bevel_suave(obj, width=0.048, segments=4, usar_weighted_normal=True)
    obj["parte"] = etiqueta_parte
    return obj


def crear_pelo_lowpoly(mat_pelo, padre, coleccion):
    """Crea un peinado blocky low-poly con mechones redondeados que deja libres las cejas."""
    mesh = bpy.data.meshes.new("Pelo_Base_Mesh")
    bm = bmesh.new()

    piezas = [
        # Casco superior con volumen
        ((0.56, 0.56, 0.17), (0.0, 0.0, 0.05)),
        # Mechón superior extra para dar silueta divertida
        ((0.40, 0.36, 0.08), (-0.03, -0.04, 0.15)),
        # Parte trasera
        ((0.56, 0.15, 0.35), (0.0, 0.22, -0.09)),
        # Flequillo frontal hacia -Y (queda por encima de z=0.44 en cabeza)
        ((0.53, 0.12, 0.11), (0.0, -0.24, 0.02)),
        # Patillas laterales
        ((0.10, 0.44, 0.25), (-0.25, 0.04, -0.07)),
        ((0.10, 0.44, 0.25), (0.25, 0.04, -0.07)),
    ]

    for dims, centro in piezas:
        res = bmesh.ops.create_cube(bm, size=1.0)
        verts = res["verts"]
        bmesh.ops.transform(bm, matrix=Matrix.Diagonal((*dims, 1.0)), verts=verts)
        bmesh.ops.translate(bm, vec=Vector(centro), verts=verts)

    for face in bm.faces:
        face.smooth = True

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Pelo_Base", mesh)
    obj.location = (0.0, 0.0, 0.0)
    coleccion.objects.link(obj)
    obj.data.materials.append(mat_pelo)
    obj.parent = padre
    agregar_bevel_suave(obj, width=0.024, segments=3, usar_weighted_normal=True)
    obj["parte"] = "pelo"
    return obj


def crear_gorra_lowpoly(mat_accesorio, mat_insignia, padre, coleccion):
    """Crea una gorra estilo policía/urbana con copa biselada, visera e insignia dorada."""
    mesh = bpy.data.meshes.new("Accesorio_Gorra_Mesh")
    bm = bmesh.new()

    # Copa de la gorra (material 0)
    copa = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((0.56, 0.56, 0.21, 1.0)), verts=copa)
    bmesh.ops.translate(bm, vec=Vector((0.0, 0.0, 0.08)), verts=copa)

    # Visera frontal hacia -Y (material 0)
    visera = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((0.52, 0.25, 0.06, 1.0)), verts=visera)
    bmesh.ops.translate(bm, vec=Vector((0.0, -0.34, 0.00)), verts=visera)

    # Insignia frontal dorada (material 1)
    caras_gorra = set(bm.faces)
    insignia = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    bmesh.ops.transform(bm, matrix=Matrix.Diagonal((0.10, 0.03, 0.10, 1.0)), verts=insignia)
    bmesh.ops.translate(bm, vec=Vector((0.0, -0.285, 0.09)), verts=insignia)

    for face in bm.faces:
        face.smooth = True
        face.material_index = 0 if face in caras_gorra else 1

    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("Accesorio_Gorra", mesh)
    obj.location = (0.0, 0.0, 0.0)
    coleccion.objects.link(obj)
    obj.data.materials.append(mat_accesorio)
    obj.data.materials.append(mat_insignia)
    obj.parent = padre
    agregar_bevel_suave(obj, width=0.022, segments=3, usar_weighted_normal=True)
    obj["parte"] = "accesorio"
    return obj


def construir_personaje_base():
    limpiar_escena_completa()

    # Colección principal que se importará desde render_blender.py
    col = bpy.data.collections.new("PersonajeBase")
    bpy.context.scene.collection.children.link(col)

    # Materiales base ricos y vibrantes
    mat_piel = crear_material("mat_piel", (0.96, 0.80, 0.62, 1.0), roughness=0.46)
    mat_camiseta = crear_material("mat_camiseta", (0.88, 0.18, 0.22, 1.0), roughness=0.52)
    mat_pantalon = crear_material("mat_pantalon", (0.15, 0.21, 0.36, 1.0), roughness=0.58)
    mat_pelo = crear_material("mat_pelo", (0.22, 0.13, 0.06, 1.0), roughness=0.62)
    mat_accesorio = crear_material("mat_accesorio", (0.10, 0.22, 0.58, 1.0), roughness=0.42)
    mat_insignia = crear_material(
        "mat_insignia",
        (0.98, 0.78, 0.15, 1.0),
        roughness=0.25,
        metallic=0.75,
    )

    # Materiales faciales expresivos
    mat_ojo_blanco = crear_material("mat_ojo_blanco", (0.98, 0.99, 1.0, 1.0), roughness=0.18)
    mat_ojos = crear_material("mat_ojos", (0.025, 0.03, 0.045, 1.0), roughness=0.10)
    mat_brillo_ojo = crear_material(
        "mat_brillo_ojo",
        (1.0, 1.0, 1.0, 1.0),
        roughness=0.05,
        emission_strength=0.45,
    )
    mat_boca = crear_material("mat_boca", (0.15, 0.03, 0.045, 1.0), roughness=0.35)
    mat_lengua = crear_material("mat_lengua", (0.90, 0.32, 0.38, 1.0), roughness=0.40)

    # Root en el suelo (z = 0.0), el personaje mira hacia -Y
    root = bpy.data.objects.new("Personaje_Root", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.5
    root.location = (0.0, 0.0, 0.0)
    root["parte"] = "root"
    col.objects.link(root)

    # Torso con Bevel suave generoso
    torso = crear_caja_mesh(
        nombre="Torso",
        dimensiones=(0.78, 0.38, 0.80),
        offset_pivote=(0.0, 0.0, 0.40),
        ubicacion=(0.0, 0.0, 0.85),
        material=mat_camiseta,
        padre=root,
        coleccion=col,
        bevel_width=0.058,
        bevel_segments=4,
        etiqueta_parte="torso",
    )

    # Cabeza con bordes redondeados tipo juguete/Roblox moderno
    cabeza = crear_caja_mesh(
        nombre="Cabeza",
        dimensiones=(0.50, 0.50, 0.50),
        offset_pivote=(0.0, 0.0, 0.25),
        ubicacion=(0.0, 0.0, 0.82),
        material=mat_piel,
        padre=torso,
        coleccion=col,
        bevel_width=0.095,
        bevel_segments=4,
        etiqueta_parte="cabeza",
    )

    # Ojos expresivos (esclerótica + pupila + doble brillo blanco)
    crear_ojo_expresivo(
        sufijo="Izq",
        x_pos=-0.105,
        offset_pupila_x=0.004,
        cabeza=cabeza,
        coleccion=col,
        mat_blanco=mat_ojo_blanco,
        mat_pupila=mat_ojos,
        mat_brillo=mat_brillo_ojo,
    )
    crear_ojo_expresivo(
        sufijo="Der",
        x_pos=0.105,
        offset_pupila_x=-0.004,
        cabeza=cabeza,
        coleccion=col,
        mat_blanco=mat_ojo_blanco,
        mat_pupila=mat_ojos,
        mat_brillo=mat_brillo_ojo,
    )

    # Cejas móviles articuladas sobre los ojos
    crear_caja_mesh(
        nombre="Ceja_Izq",
        dimensiones=(0.106, 0.026, 0.028),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(-0.105, -0.255, 0.352),
        material=mat_pelo,
        padre=cabeza,
        coleccion=col,
        bevel_width=0.008,
        bevel_segments=3,
        etiqueta_parte="ceja_izq",
    )
    crear_caja_mesh(
        nombre="Ceja_Der",
        dimensiones=(0.106, 0.026, 0.028),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.105, -0.255, 0.352),
        material=mat_pelo,
        padre=cabeza,
        coleccion=col,
        bevel_width=0.008,
        bevel_segments=3,
        etiqueta_parte="ceja_der",
    )

    # Boca expresiva compuesta por tramo central + comisuras independientes + lengua
    boca = crear_caja_mesh(
        nombre="Boca",
        dimensiones=(0.105, 0.024, 0.042),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.0, -0.253, 0.148),
        material=mat_boca,
        padre=cabeza,
        coleccion=col,
        bevel_width=0.012,
        bevel_segments=3,
        etiqueta_parte="boca",
    )
    crear_caja_mesh(
        nombre="Comisura_Izq",
        dimensiones=(0.046, 0.024, 0.038),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(-0.058, -0.253, 0.148),
        material=mat_boca,
        padre=cabeza,
        coleccion=col,
        bevel_width=0.011,
        bevel_segments=3,
        etiqueta_parte="comisura_izq",
    )
    crear_caja_mesh(
        nombre="Comisura_Der",
        dimensiones=(0.046, 0.024, 0.038),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.058, -0.253, 0.148),
        material=mat_boca,
        padre=cabeza,
        coleccion=col,
        bevel_width=0.011,
        bevel_segments=3,
        etiqueta_parte="comisura_der",
    )
    crear_caja_mesh(
        nombre="Lengua",
        dimensiones=(0.060, 0.016, 0.016),
        offset_pivote=(0.0, 0.0, 0.0),
        ubicacion=(0.0, -0.005, -0.010),
        material=mat_lengua,
        padre=boca,
        coleccion=col,
        bevel_width=0.006,
        bevel_segments=2,
        etiqueta_parte="lengua",
    )

    # Slot en la parte superior de la cabeza para pelo o gorra
    slot_cabeza = bpy.data.objects.new("Slot_Cabeza", None)
    slot_cabeza.empty_display_type = "CIRCLE"
    slot_cabeza.empty_display_size = 0.3
    slot_cabeza.location = (0.0, 0.0, 0.50)
    slot_cabeza.parent = cabeza
    slot_cabeza["parte"] = "slot_cabeza"
    col.objects.link(slot_cabeza)

    crear_pelo_lowpoly(mat_pelo, padre=slot_cabeza, coleccion=col)
    gorra = crear_gorra_lowpoly(mat_accesorio, mat_insignia, padre=slot_cabeza, coleccion=col)
    gorra.hide_render = True
    gorra.hide_viewport = True

    # Brazos articulados desde los hombros con Bevel suave
    crear_brazo_bicolor(
        nombre="Brazo_Izq",
        ubicacion=(-0.58, 0.0, 0.72),
        mat_camiseta=mat_camiseta,
        mat_piel=mat_piel,
        padre=torso,
        coleccion=col,
        etiqueta_parte="brazo_izq",
    )
    crear_brazo_bicolor(
        nombre="Brazo_Der",
        ubicacion=(0.58, 0.0, 0.72),
        mat_camiseta=mat_camiseta,
        mat_piel=mat_piel,
        padre=torso,
        coleccion=col,
        etiqueta_parte="brazo_der",
    )

    # Piernas articuladas desde la cadera con Bevel suave (tocan z = 0.0)
    crear_caja_mesh(
        nombre="Pierna_Izq",
        dimensiones=(0.36, 0.38, 0.85),
        offset_pivote=(0.0, 0.0, -0.425),
        ubicacion=(-0.20, 0.0, 0.0),
        material=mat_pantalon,
        padre=torso,
        coleccion=col,
        bevel_width=0.048,
        bevel_segments=4,
        etiqueta_parte="pierna_izq",
    )
    crear_caja_mesh(
        nombre="Pierna_Der",
        dimensiones=(0.36, 0.38, 0.85),
        offset_pivote=(0.0, 0.0, -0.425),
        ubicacion=(0.20, 0.0, 0.0),
        material=mat_pantalon,
        padre=torso,
        coleccion=col,
        bevel_width=0.048,
        bevel_segments=4,
        etiqueta_parte="pierna_der",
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

    # Guardar en assets/personaje_base.blend relativo a la raíz del proyecto
    base_dir = os.path.dirname(os.path.abspath(__file__))
    assets_dir = os.path.join(base_dir, "assets")
    os.makedirs(assets_dir, exist_ok=True)
    ruta_salida = os.path.join(assets_dir, "personaje_base.blend")

    bpy.ops.wm.save_as_mainfile(filepath=ruta_salida, compress=True)
    print(f"[OK] Personaje base expresivo guardado en: {ruta_salida}")


if __name__ == "__main__":
    construir_personaje_base()

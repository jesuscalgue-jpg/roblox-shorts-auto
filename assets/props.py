"""
assets/props.py
Librería modular de props 3D low-poly y accesorios de personaje estilo Roblox.
Reutiliza materiales compartidos (constructores.crear_material_solido) para no
disparar la compilación de shaders LLVM ni el raytracing selectivo en CPU.

Props incluidos (17):
    dinero, movil, mochila, trofeo, caja_misteriosa, pizza, hamburguesa,
    linterna, llave, portatil, regalo, pelota, silla, sofa, camara,
    diamante, cartel_texto

Accesorios de personaje incluidos (4):
    gorra, gafas, corona, auriculares
"""

import math

try:
    import bpy
    import bmesh
    from mathutils import Vector
    from .escenarios.constructores import (
        crear_bloque,
        crear_cilindro_lowpoly,
        crear_material_solido,
        crear_texto_3d,
    )
except ImportError:  # Permite importar catálogos y validadores desde generar_guion.py sin bpy
    bpy = None
    bmesh = None
    Vector = None

PROPS_VALIDOS = (
    "dinero",
    "movil",
    "mochila",
    "trofeo",
    "caja_misteriosa",
    "pizza",
    "hamburguesa",
    "linterna",
    "llave",
    "portatil",
    "regalo",
    "pelota",
    "silla",
    "sofa",
    "camara",
    "diamante",
    "cartel_texto",
)

PROPS_MANO_VALIDOS = (
    "dinero",
    "movil",
    "mochila",
    "trofeo",
    "caja_misteriosa",
    "pizza",
    "hamburguesa",
    "linterna",
    "llave",
    "portatil",
    "regalo",
    "pelota",
    "camara",
    "diamante",
    "cartel_texto",
)

ACCESORIOS_VALIDOS = (
    "gorra",
    "gafas",
    "corona",
    "auriculares",
)

ALIAS_PROPS = {
    "billetes": "dinero",
    "fajo": "dinero",
    "efectivo": "dinero",
    "telefono": "movil",
    "celular": "movil",
    "smartphone": "movil",
    "bolso": "mochila",
    "copa": "trofeo",
    "premio": "trofeo",
    "caja": "caja_misteriosa",
    "misterio": "caja_misteriosa",
    "burger": "hamburguesa",
    "comida": "hamburguesa",
    "antorcha": "linterna",
    "laptop": "portatil",
    "ordenador": "portatil",
    "computadora": "portatil",
    "obsequio": "regalo",
    "paquete": "regalo",
    "balon": "pelota",
    "bola": "pelota",
    "sillon": "sofa",
    "foto": "camara",
    "camara_fotos": "camara",
    "gema": "diamante",
    "joya": "diamante",
    "cartel": "cartel_texto",
    "letrero": "cartel_texto",
    "pancarta": "cartel_texto",
}

ALIAS_ACCESORIOS = {
    "gorro": "gorra",
    "sombrero": "gorra",
    "casco": "gorra",
    "lentes": "gafas",
    "gafas_de_sol": "gafas",
    "anteojos": "gafas",
    "rey": "corona",
    "tiara": "corona",
    "cascos": "auriculares",
    "headphones": "auriculares",
}


def normalizar_nombre_prop(nombre):
    """Normaliza un nombre de prop; devuelve None si no existe o está vacío."""
    if not nombre or not isinstance(nombre, str):
        return None
    limpio = nombre.strip().lower().replace(" ", "_")
    if limpio in ("ninguno", "none", "null", ""):
        return None
    if limpio in PROPS_VALIDOS:
        return limpio
    return ALIAS_PROPS.get(limpio)


def normalizar_nombre_accesorio(nombre):
    """Normaliza un nombre de accesorio; devuelve None si no aplica."""
    if not nombre or not isinstance(nombre, str):
        return None
    limpio = nombre.strip().lower().replace(" ", "_")
    if limpio in ("ninguno", "none", "null", "false", ""):
        return None
    if limpio in ACCESORIOS_VALIDOS:
        return limpio
    return ALIAS_ACCESORIOS.get(limpio)


# ---------------------------------------------------------------------------
# Constructores individuales de los 17 props low-poly (origen en base z = 0.0)
# ---------------------------------------------------------------------------

def _prop_dinero(prefijo, raiz, coleccion):
    mat_verde = crear_material_solido("mat_prop_billete", "#16A34A", roughness=0.55)
    mat_verde_cl = crear_material_solido("mat_prop_billete_cl", "#4ADE80", roughness=0.55)
    mat_faja = crear_material_solido("mat_prop_faja", "#FEF3C7", roughness=0.50)
    mat_oro = crear_material_solido("mat_prop_oro", "#FACC15", roughness=0.30, metallic=0.82)

    for i, dz in enumerate((0.03, 0.085)):
        crear_bloque(
            f"{prefijo}_Fajo_{i}",
            dims=(0.25, 0.14, 0.05),
            ubicacion=(0.0, 0.0, dz),
            material=mat_verde if i == 0 else mat_verde_cl,
            coleccion=coleccion,
            bevel=0.008,
            rotacion=(0.0, 0.0, math.radians(5.0 * i)),
            padre=raiz,
        )
    crear_bloque(
        f"{prefijo}_Banda",
        dims=(0.06, 0.148, 0.112),
        ubicacion=(0.0, 0.0, 0.058),
        material=mat_faja,
        coleccion=coleccion,
        bevel=0.005,
        padre=raiz,
    )
    for idx_m, (mx, my, mz) in enumerate(((0.08, -0.03, 0.125), (0.05, 0.03, 0.125))):
        crear_cilindro_lowpoly(
            f"{prefijo}_Moneda_{idx_m}",
            radio_inf=0.032,
            radio_sup=0.032,
            alto=0.018,
            ubicacion=(mx, my, mz),
            material=mat_oro,
            coleccion=coleccion,
            segmentos=10,
            bevel=0.003,
            padre=raiz,
        )


def _prop_movil(prefijo, raiz, coleccion):
    mat_cuerpo = crear_material_solido("mat_prop_movil_body", "#1E293B", roughness=0.38, metallic=0.65)
    mat_pantalla = crear_material_solido(
        "mat_prop_movil_scr",
        "#38BDF8",
        roughness=0.15,
        emission_hex="#38BDF8",
        emission_strength=1.5,
    )
    crear_bloque(
        f"{prefijo}_Carcasa",
        dims=(0.14, 0.026, 0.25),
        ubicacion=(0.0, 0.0, 0.125),
        material=mat_cuerpo,
        coleccion=coleccion,
        bevel=0.014,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Pantalla",
        dims=(0.118, 0.008, 0.215),
        ubicacion=(0.0, -0.012, 0.125),
        material=mat_pantalla,
        coleccion=coleccion,
        bevel=0.004,
        padre=raiz,
    )


def _prop_mochila(prefijo, raiz, coleccion, color_hex=None):
    mat_tela = crear_material_solido("mat_prop_mochila", color_hex or "#EF4444", roughness=0.60)
    mat_bolsillo = crear_material_solido("mat_prop_mochila_bol", "#1E293B", roughness=0.55)
    mat_crem = crear_material_solido("mat_prop_oro", "#FACC15", roughness=0.30, metallic=0.82)

    crear_bloque(
        f"{prefijo}_Cuerpo",
        dims=(0.48, 0.22, 0.54),
        ubicacion=(0.0, 0.0, 0.27),
        material=mat_tela,
        coleccion=coleccion,
        bevel=0.055,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Bolsillo",
        dims=(0.36, 0.08, 0.24),
        ubicacion=(0.0, 0.13, 0.17),
        material=mat_bolsillo,
        coleccion=coleccion,
        bevel=0.025,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Cremallera",
        dims=(0.30, 0.02, 0.025),
        ubicacion=(0.0, 0.172, 0.24),
        material=mat_crem,
        coleccion=coleccion,
        bevel=0.005,
        padre=raiz,
    )
    for signo, dx in (("Izq", -0.15), ("Der", 0.15)):
        crear_bloque(
            f"{prefijo}_Correa_{signo}",
            dims=(0.075, 0.06, 0.46),
            ubicacion=(dx, -0.11, 0.27),
            material=mat_bolsillo,
            coleccion=coleccion,
            bevel=0.015,
            padre=raiz,
        )


def _prop_trofeo(prefijo, raiz, coleccion):
    mat_base = crear_material_solido("mat_prop_pedestal", "#1E293B", roughness=0.45)
    mat_oro = crear_material_solido(
        "mat_prop_trofeo_oro",
        "#FACC15",
        roughness=0.25,
        metallic=0.88,
        emission_hex="#FEF08A",
        emission_strength=0.25,
    )
    crear_bloque(
        f"{prefijo}_Pedestal",
        dims=(0.18, 0.18, 0.10),
        ubicacion=(0.0, 0.0, 0.05),
        material=mat_base,
        coleccion=coleccion,
        bevel=0.015,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Tallo",
        radio_inf=0.055,
        radio_sup=0.035,
        alto=0.12,
        ubicacion=(0.0, 0.0, 0.16),
        material=mat_oro,
        coleccion=coleccion,
        segmentos=10,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Copa",
        radio_inf=0.065,
        radio_sup=0.145,
        alto=0.22,
        ubicacion=(0.0, 0.0, 0.32),
        material=mat_oro,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.014,
        padre=raiz,
    )
    for signo, dx in (("Izq", -0.145), ("Der", 0.145)):
        crear_bloque(
            f"{prefijo}_Asa_{signo}",
            dims=(0.065, 0.032, 0.14),
            ubicacion=(dx, 0.0, 0.33),
            material=mat_oro,
            coleccion=coleccion,
            bevel=0.016,
            padre=raiz,
        )


def _prop_caja_misteriosa(prefijo, raiz, coleccion):
    mat_caja = crear_material_solido("mat_prop_misterio", "#7C3AED", roughness=0.45)
    mat_borde = crear_material_solido("mat_prop_oro", "#FACC15", roughness=0.30, metallic=0.82)
    mat_txt = crear_material_solido(
        "mat_prop_interrogacion",
        "#FEF08A",
        roughness=0.20,
        emission_hex="#FACC15",
        emission_strength=1.2,
    )
    crear_bloque(
        f"{prefijo}_Cubo",
        dims=(0.44, 0.44, 0.44),
        ubicacion=(0.0, 0.0, 0.22),
        material=mat_caja,
        coleccion=coleccion,
        bevel=0.035,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Faja_H",
        dims=(0.455, 0.455, 0.07),
        ubicacion=(0.0, 0.0, 0.22),
        material=mat_borde,
        coleccion=coleccion,
        bevel=0.012,
        padre=raiz,
    )
    for nom_c, oy, rz in (("Frente", -0.23, 0.0), ("Atras", 0.23, math.pi)):
        crear_texto_3d(
            f"{prefijo}_Signo_{nom_c}",
            "?",
            tamano=0.28,
            ubicacion=(0.0, oy, 0.22),
            material=mat_txt,
            coleccion=coleccion,
            rotacion=(math.radians(90.0), 0.0, rz),
            extrude=0.018,
            padre=raiz,
        )


def _prop_pizza(prefijo, raiz, coleccion):
    mat_masa = crear_material_solido("mat_prop_masa", "#D97706", roughness=0.65)
    mat_queso = crear_material_solido("mat_prop_queso", "#FACC15", roughness=0.48)
    mat_pep = crear_material_solido("mat_prop_pepperoni", "#DC2626", roughness=0.45)

    crear_cilindro_lowpoly(
        f"{prefijo}_Borde_Masa",
        radio_inf=0.19,
        radio_sup=0.20,
        alto=0.042,
        ubicacion=(0.0, 0.0, 0.021),
        material=mat_masa,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.012,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Queso",
        radio_inf=0.165,
        radio_sup=0.165,
        alto=0.018,
        ubicacion=(0.0, 0.0, 0.044),
        material=mat_queso,
        coleccion=coleccion,
        segmentos=12,
        padre=raiz,
    )
    for idx_p, (px, py) in enumerate(((0.0, 0.0), (-0.075, -0.055), (0.075, -0.05), (-0.055, 0.075), (0.07, 0.065))):
        crear_cilindro_lowpoly(
            f"{prefijo}_Pepperoni_{idx_p}",
            radio_inf=0.028,
            radio_sup=0.028,
            alto=0.010,
            ubicacion=(px, py, 0.055),
            material=mat_pep,
            coleccion=coleccion,
            segmentos=8,
            padre=raiz,
        )


def _prop_hamburguesa(prefijo, raiz, coleccion):
    mat_pan = crear_material_solido("mat_prop_masa", "#D97706", roughness=0.65)
    mat_carne = crear_material_solido("mat_prop_carne", "#5C2D16", roughness=0.72)
    mat_queso = crear_material_solido("mat_prop_queso", "#FACC15", roughness=0.48)
    mat_lechuga = crear_material_solido("mat_prop_lechuga", "#22C55E", roughness=0.55)
    mat_tomate = crear_material_solido("mat_prop_pepperoni", "#DC2626", roughness=0.45)

    crear_cilindro_lowpoly(
        f"{prefijo}_Pan_Inf",
        radio_inf=0.135,
        radio_sup=0.145,
        alto=0.05,
        ubicacion=(0.0, 0.0, 0.025),
        material=mat_pan,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.014,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Carne",
        radio_inf=0.148,
        radio_sup=0.148,
        alto=0.045,
        ubicacion=(0.0, 0.0, 0.072),
        material=mat_carne,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.012,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Queso",
        dims=(0.23, 0.23, 0.014),
        ubicacion=(0.0, 0.0, 0.10),
        material=mat_queso,
        coleccion=coleccion,
        bevel=0.004,
        rotacion=(0.0, 0.0, math.radians(45.0)),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Lechuga",
        radio_inf=0.155,
        radio_sup=0.150,
        alto=0.020,
        ubicacion=(0.0, 0.0, 0.115),
        material=mat_lechuga,
        coleccion=coleccion,
        segmentos=10,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Tomate",
        radio_inf=0.125,
        radio_sup=0.125,
        alto=0.018,
        ubicacion=(0.0, 0.0, 0.132),
        material=mat_tomate,
        coleccion=coleccion,
        segmentos=10,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Pan_Sup",
        radio_inf=0.148,
        radio_sup=0.095,
        alto=0.075,
        ubicacion=(0.0, 0.0, 0.175),
        material=mat_pan,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.022,
        padre=raiz,
    )


def _prop_linterna(prefijo, raiz, coleccion):
    mat_metal = crear_material_solido("mat_prop_movil_body", "#1E293B", roughness=0.38, metallic=0.65)
    mat_boton = crear_material_solido("mat_prop_pepperoni", "#DC2626", roughness=0.45)
    mat_foco = crear_material_solido(
        "mat_prop_linterna_luz",
        "#FEF9C3",
        roughness=0.10,
        emission_hex="#FEF08A",
        emission_strength=3.6,
    )
    # Orientada apuntando su haz hacia -Y
    crear_cilindro_lowpoly(
        f"{prefijo}_Mango",
        radio_inf=0.042,
        radio_sup=0.042,
        alto=0.22,
        ubicacion=(0.0, 0.03, 0.06),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=10,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Cabezal",
        radio_inf=0.068,
        radio_sup=0.046,
        alto=0.085,
        ubicacion=(0.0, -0.115, 0.06),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.01,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Lente",
        radio_inf=0.056,
        radio_sup=0.056,
        alto=0.018,
        ubicacion=(0.0, -0.158, 0.06),
        material=mat_foco,
        coleccion=coleccion,
        segmentos=12,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Boton",
        dims=(0.025, 0.038, 0.018),
        ubicacion=(0.0, -0.02, 0.105),
        material=mat_boton,
        coleccion=coleccion,
        bevel=0.005,
        padre=raiz,
    )


def _prop_llave(prefijo, raiz, coleccion):
    mat_oro = crear_material_solido(
        "mat_prop_trofeo_oro",
        "#FACC15",
        roughness=0.25,
        metallic=0.88,
        emission_hex="#FEF08A",
        emission_strength=0.25,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Cabeza_Aro",
        radio_inf=0.085,
        radio_sup=0.085,
        alto=0.034,
        ubicacion=(0.0, 0.11, 0.085),
        material=mat_oro,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.008,
        rotacion=(0.0, math.radians(90.0), 0.0),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Tija",
        radio_inf=0.022,
        radio_sup=0.022,
        alto=0.24,
        ubicacion=(0.0, -0.05, 0.085),
        material=mat_oro,
        coleccion=coleccion,
        segmentos=8,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    for idx_d, yd in enumerate((-0.11, -0.155)):
        crear_bloque(
            f"{prefijo}_Diente_{idx_d}",
            dims=(0.028, 0.026, 0.065 - idx_d * 0.015),
            ubicacion=(0.0, yd, 0.048),
            material=mat_oro,
            coleccion=coleccion,
            bevel=0.005,
            padre=raiz,
        )


def _prop_portatil(prefijo, raiz, coleccion):
    mat_aluminio = crear_material_solido("mat_prop_aluminio", "#CBD5E1", roughness=0.36, metallic=0.65)
    mat_teclado = crear_material_solido("mat_prop_movil_body", "#1E293B", roughness=0.38, metallic=0.65)
    mat_pantalla = crear_material_solido(
        "mat_prop_movil_scr",
        "#38BDF8",
        roughness=0.15,
        emission_hex="#38BDF8",
        emission_strength=1.5,
    )
    crear_bloque(
        f"{prefijo}_Base",
        dims=(0.42, 0.29, 0.024),
        ubicacion=(0.0, 0.0, 0.012),
        material=mat_aluminio,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Teclado",
        dims=(0.36, 0.16, 0.008),
        ubicacion=(0.0, 0.03, 0.025),
        material=mat_teclado,
        coleccion=coleccion,
        bevel=0.003,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Tapa",
        dims=(0.42, 0.020, 0.27),
        ubicacion=(0.0, 0.165, 0.145),
        material=mat_aluminio,
        coleccion=coleccion,
        bevel=0.008,
        rotacion=(math.radians(-16.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Pantalla",
        dims=(0.38, 0.008, 0.225),
        ubicacion=(0.0, 0.153, 0.145),
        material=mat_pantalla,
        coleccion=coleccion,
        bevel=0.004,
        rotacion=(math.radians(-16.0), 0.0, 0.0),
        padre=raiz,
    )


def _prop_regalo(prefijo, raiz, coleccion):
    mat_caja = crear_material_solido("mat_prop_regalo_rojo", "#E11D48", roughness=0.48)
    mat_lazo = crear_material_solido("mat_prop_oro", "#FACC15", roughness=0.30, metallic=0.82)

    crear_bloque(
        f"{prefijo}_Caja",
        dims=(0.38, 0.38, 0.34),
        ubicacion=(0.0, 0.0, 0.17),
        material=mat_caja,
        coleccion=coleccion,
        bevel=0.022,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Tapa",
        dims=(0.405, 0.405, 0.075),
        ubicacion=(0.0, 0.0, 0.335),
        material=mat_caja,
        coleccion=coleccion,
        bevel=0.018,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Cinta_X",
        dims=(0.07, 0.415, 0.38),
        ubicacion=(0.0, 0.0, 0.19),
        material=mat_lazo,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Cinta_Y",
        dims=(0.415, 0.07, 0.38),
        ubicacion=(0.0, 0.0, 0.19),
        material=mat_lazo,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )
    for idx_m, rz in enumerate((25.0, -25.0)):
        crear_bloque(
            f"{prefijo}_Mono_{idx_m}",
            dims=(0.18, 0.06, 0.09),
            ubicacion=(0.0, 0.0, 0.41),
            material=mat_lazo,
            coleccion=coleccion,
            bevel=0.025,
            rotacion=(0.0, math.radians(18.0 if idx_m == 0 else -18.0), math.radians(rz)),
            padre=raiz,
        )


def _prop_pelota(prefijo, raiz, coleccion):
    mat_a = crear_material_solido("mat_prop_pelota_a", "#F97316", roughness=0.40)
    mat_b = crear_material_solido("mat_prop_faja", "#FEF3C7", roughness=0.50)
    radio = 0.17

    mesh = bpy.data.meshes.new(f"{prefijo}_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radio)
    for idx_f, face in enumerate(bm.faces):
        face.smooth = True
        face.material_index = 0 if (face.calc_center_median().x * face.calc_center_median().z >= 0) else 1
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(f"{prefijo}_Esfera", mesh)
    obj.location = (0.0, 0.0, radio)
    obj.parent = raiz
    coleccion.objects.link(obj)
    obj.data.materials.append(mat_a)
    obj.data.materials.append(mat_b)


def _prop_silla(prefijo, raiz, coleccion):
    mat_madera = crear_material_solido("mat_prop_silla_mad", "#B46934", roughness=0.52)
    mat_metal = crear_material_solido("mat_prop_movil_body", "#1E293B", roughness=0.38, metallic=0.65)

    crear_bloque(
        f"{prefijo}_Asiento",
        dims=(0.50, 0.48, 0.06),
        ubicacion=(0.0, 0.0, 0.45),
        material=mat_madera,
        coleccion=coleccion,
        bevel=0.016,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Respaldo",
        dims=(0.50, 0.06, 0.44),
        ubicacion=(0.0, 0.21, 0.72),
        material=mat_madera,
        coleccion=coleccion,
        bevel=0.016,
        rotacion=(math.radians(-6.0), 0.0, 0.0),
        padre=raiz,
    )
    for idx_p, (dx, dy) in enumerate(((-0.20, -0.19), (0.20, -0.19), (-0.20, 0.19), (0.20, 0.19))):
        crear_cilindro_lowpoly(
            f"{prefijo}_Pata_{idx_p}",
            radio_inf=0.025,
            radio_sup=0.025,
            alto=0.44,
            ubicacion=(dx, dy, 0.22),
            material=mat_metal,
            coleccion=coleccion,
            segmentos=8,
            padre=raiz,
        )


def _prop_sofa(prefijo, raiz, coleccion):
    mat_tapiz = crear_material_solido("mat_prop_sofa_azul", "#2563EB", roughness=0.62)
    mat_cojin = crear_material_solido("mat_prop_queso", "#FACC15", roughness=0.48)
    mat_patas = crear_material_solido("mat_prop_carne", "#5C2D16", roughness=0.72)

    crear_bloque(
        f"{prefijo}_Base",
        dims=(1.78, 0.82, 0.34),
        ubicacion=(0.0, 0.0, 0.25),
        material=mat_tapiz,
        coleccion=coleccion,
        bevel=0.04,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Respaldo",
        dims=(1.78, 0.22, 0.52),
        ubicacion=(0.0, 0.30, 0.62),
        material=mat_tapiz,
        coleccion=coleccion,
        bevel=0.04,
        padre=raiz,
    )
    for signo, dx in (("Izq", -0.80), ("Der", 0.80)):
        crear_bloque(
            f"{prefijo}_Brazo_{signo}",
            dims=(0.20, 0.82, 0.48),
            ubicacion=(dx, 0.0, 0.36),
            material=mat_tapiz,
            coleccion=coleccion,
            bevel=0.035,
            padre=raiz,
        )
    for idx_c, xc in enumerate((-0.45, 0.45)):
        crear_bloque(
            f"{prefijo}_Cojin_{idx_c}",
            dims=(0.30, 0.14, 0.28),
            ubicacion=(xc, 0.14, 0.55),
            material=mat_cojin,
            coleccion=coleccion,
            bevel=0.03,
            rotacion=(math.radians(-12.0), 0.0, 0.0),
            padre=raiz,
        )
    for idx_pt, (px, py) in enumerate(((-0.76, -0.32), (0.76, -0.32), (-0.76, 0.32), (0.76, 0.32))):
        crear_bloque(
            f"{prefijo}_Pata_{idx_pt}",
            dims=(0.09, 0.09, 0.10),
            ubicacion=(px, py, 0.05),
            material=mat_patas,
            coleccion=coleccion,
            bevel=0.012,
            padre=raiz,
        )


def _prop_camara(prefijo, raiz, coleccion):
    mat_cuerpo = crear_material_solido("mat_prop_movil_body", "#1E293B", roughness=0.38, metallic=0.65)
    mat_plata = crear_material_solido("mat_prop_aluminio", "#CBD5E1", roughness=0.36, metallic=0.65)
    mat_lente = crear_material_solido(
        "mat_prop_movil_scr",
        "#38BDF8",
        roughness=0.15,
        emission_hex="#38BDF8",
        emission_strength=1.5,
    )
    mat_rojo = crear_material_solido("mat_prop_pepperoni", "#DC2626", roughness=0.45)

    crear_bloque(
        f"{prefijo}_Cuerpo",
        dims=(0.24, 0.10, 0.15),
        ubicacion=(0.0, 0.0, 0.075),
        material=mat_cuerpo,
        coleccion=coleccion,
        bevel=0.018,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Top",
        dims=(0.23, 0.095, 0.032),
        ubicacion=(0.0, 0.0, 0.158),
        material=mat_plata,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Objetivo",
        radio_inf=0.058,
        radio_sup=0.054,
        alto=0.075,
        ubicacion=(0.0, -0.075, 0.078),
        material=mat_plata,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.008,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Cristal",
        radio_inf=0.044,
        radio_sup=0.044,
        alto=0.012,
        ubicacion=(0.0, -0.112, 0.078),
        material=mat_lente,
        coleccion=coleccion,
        segmentos=12,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Disparador",
        radio_inf=0.018,
        radio_sup=0.018,
        alto=0.02,
        ubicacion=(0.075, 0.0, 0.178),
        material=mat_rojo,
        coleccion=coleccion,
        segmentos=8,
        padre=raiz,
    )


def _prop_diamante(prefijo, raiz, coleccion):
    mat_diam = crear_material_solido(
        "mat_prop_diamante",
        "#38BDF8",
        roughness=0.12,
        metallic=0.15,
        emission_hex="#7DD3FC",
        emission_strength=0.85,
    )
    # Talla brillante low-poly (punta inferior en z=0.02, cintura en z=0.22, tabla superior en z=0.31)
    n = 8
    r_cintura = 0.155
    r_tabla = 0.095
    verts = [(0.0, 0.0, 0.02)]  # idx 0: punta inferior
    for i in range(n):
        ang = (i / float(n)) * 2.0 * math.pi
        verts.append((math.cos(ang) * r_cintura, math.sin(ang) * r_cintura, 0.22))
    for i in range(n):
        ang = (i / float(n)) * 2.0 * math.pi
        verts.append((math.cos(ang) * r_tabla, math.sin(ang) * r_tabla, 0.31))

    faces = []
    for i in range(n):
        i_sig = (i + 1) % n
        faces.append((0, 1 + i_sig, 1 + i))
        faces.append((1 + i, 1 + i_sig, 1 + n + i_sig, 1 + n + i))
    faces.append(tuple(1 + n + i for i in range(n)))

    mesh = bpy.data.meshes.new(f"{prefijo}_Mesh")
    mesh.from_pydata(verts, [], faces)
    for poly in mesh.polygons:
        poly.use_smooth = False  # Facetas planas nítidas tipo cristal tallado
    mesh.update()

    obj = bpy.data.objects.new(f"{prefijo}_Gema", mesh)
    obj.parent = raiz
    coleccion.objects.link(obj)
    obj.data.materials.append(mat_diam)


def _prop_cartel_texto(prefijo, raiz, coleccion, texto="¡VIP!"):
    mat_palo = crear_material_solido("mat_prop_silla_mad", "#B46934", roughness=0.52)
    mat_panel = crear_material_solido("mat_prop_faja", "#FEF3C7", roughness=0.50)
    mat_marco = crear_material_solido("mat_prop_carne", "#5C2D16", roughness=0.72)
    mat_letra = crear_material_solido("mat_prop_regalo_rojo", "#E11D48", roughness=0.48)

    texto_limpio = (str(texto or "VIP").strip()[:16]) or "VIP"
    crear_cilindro_lowpoly(
        f"{prefijo}_Palo",
        radio_inf=0.024,
        radio_sup=0.024,
        alto=0.52,
        ubicacion=(0.0, 0.0, 0.26),
        material=mat_palo,
        coleccion=coleccion,
        segmentos=8,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Marco",
        dims=(0.66, 0.055, 0.36),
        ubicacion=(0.0, 0.0, 0.66),
        material=mat_marco,
        coleccion=coleccion,
        bevel=0.015,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Tabla",
        dims=(0.60, 0.065, 0.30),
        ubicacion=(0.0, 0.0, 0.66),
        material=mat_panel,
        coleccion=coleccion,
        bevel=0.01,
        padre=raiz,
    )
    tam_fuente = max(0.085, min(0.16, 0.78 / max(4, len(texto_limpio))))
    crear_texto_3d(
        f"{prefijo}_Texto",
        texto_limpio,
        tamano=tam_fuente,
        ubicacion=(0.0, -0.04, 0.66),
        material=mat_letra,
        coleccion=coleccion,
        extrude=0.014,
        bevel_depth=0.003,
        padre=raiz,
    )


# ---------------------------------------------------------------------------
# API pública para instanciar props en el escenario o en manos/espalda
# ---------------------------------------------------------------------------

def crear_prop(
    tipo,
    coleccion=None,
    ubicacion=(0.0, 0.0, 0.0),
    rotacion_z_deg=0.0,
    escala=1.0,
    texto=None,
    color_hex=None,
    prefijo_nombre=None,
):
    """
    Construye cualquiera de los 17 props low-poly reutilizables y devuelve su Empty raíz.
    Si el tipo no es válido, devuelve None de forma segura sin lanzar excepción.
    """
    tipo_norm = normalizar_nombre_prop(tipo)
    if tipo_norm is None:
        return None

    if coleccion is None:
        coleccion = bpy.context.scene.collection

    prefijo = prefijo_nombre or f"Prop_{tipo_norm}"
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (float(ubicacion[0]), float(ubicacion[1]), float(ubicacion[2]))
    raiz.rotation_euler = (0.0, 0.0, math.radians(float(rotacion_z_deg)))
    s = float(escala)
    raiz.scale = (s, s, s)
    coleccion.objects.link(raiz)

    constructores_map = {
        "dinero": lambda: _prop_dinero(prefijo, raiz, coleccion),
        "movil": lambda: _prop_movil(prefijo, raiz, coleccion),
        "mochila": lambda: _prop_mochila(prefijo, raiz, coleccion, color_hex=color_hex),
        "trofeo": lambda: _prop_trofeo(prefijo, raiz, coleccion),
        "caja_misteriosa": lambda: _prop_caja_misteriosa(prefijo, raiz, coleccion),
        "pizza": lambda: _prop_pizza(prefijo, raiz, coleccion),
        "hamburguesa": lambda: _prop_hamburguesa(prefijo, raiz, coleccion),
        "linterna": lambda: _prop_linterna(prefijo, raiz, coleccion),
        "llave": lambda: _prop_llave(prefijo, raiz, coleccion),
        "portatil": lambda: _prop_portatil(prefijo, raiz, coleccion),
        "regalo": lambda: _prop_regalo(prefijo, raiz, coleccion),
        "pelota": lambda: _prop_pelota(prefijo, raiz, coleccion),
        "silla": lambda: _prop_silla(prefijo, raiz, coleccion),
        "sofa": lambda: _prop_sofa(prefijo, raiz, coleccion),
        "camara": lambda: _prop_camara(prefijo, raiz, coleccion),
        "diamante": lambda: _prop_diamante(prefijo, raiz, coleccion),
        "cartel_texto": lambda: _prop_cartel_texto(prefijo, raiz, coleccion, texto=texto or "¡VIP!"),
    }
    constructores_map[tipo_norm]()
    raiz["tipo_prop"] = tipo_norm
    return raiz


# Ajustes ergonómicos cuando el personaje sostiene el prop con el brazo adelantado (-62° en X)
_AJUSTES_PROP_MANO = {
    "dinero": {"escala": 0.92, "pos": (0.0, -0.20, -0.60), "rot": (62.0, 0.0, 0.0)},
    "movil": {"escala": 0.95, "pos": (0.0, -0.19, -0.60), "rot": (42.0, 0.0, 0.0)},
    "trofeo": {"escala": 0.85, "pos": (0.0, -0.22, -0.64), "rot": (62.0, 0.0, 0.0)},
    "caja_misteriosa": {"escala": 0.62, "pos": (-0.12, -0.26, -0.58), "rot": (62.0, 0.0, 0.0)},
    "pizza": {"escala": 0.90, "pos": (0.0, -0.24, -0.58), "rot": (62.0, 0.0, 0.0)},
    "hamburguesa": {"escala": 0.92, "pos": (0.0, -0.21, -0.60), "rot": (62.0, 0.0, 0.0)},
    "linterna": {"escala": 0.95, "pos": (0.0, -0.19, -0.60), "rot": (62.0, 0.0, 0.0)},
    "llave": {"escala": 0.95, "pos": (0.0, -0.21, -0.60), "rot": (62.0, 0.0, 0.0)},
    "portatil": {"escala": 0.78, "pos": (-0.08, -0.26, -0.58), "rot": (62.0, 0.0, 0.0)},
    "regalo": {"escala": 0.68, "pos": (-0.10, -0.25, -0.58), "rot": (62.0, 0.0, 0.0)},
    "pelota": {"escala": 0.82, "pos": (-0.06, -0.24, -0.62), "rot": (62.0, 0.0, 0.0)},
    "silla": {"escala": 0.55, "pos": (-0.10, -0.28, -0.64), "rot": (62.0, 0.0, 0.0)},
    "sofa": {"escala": 0.30, "pos": (-0.12, -0.30, -0.62), "rot": (62.0, 0.0, 0.0)},
    "camara": {"escala": 0.92, "pos": (-0.06, -0.21, -0.58), "rot": (62.0, 0.0, 0.0)},
    "diamante": {"escala": 0.90, "pos": (0.0, -0.21, -0.62), "rot": (62.0, 0.0, 0.0)},
    "cartel_texto": {"escala": 0.88, "pos": (0.0, -0.18, -0.64), "rot": (62.0, 0.0, 0.0)},
}


def adjuntar_prop_a_personaje(
    partes,
    tipo_prop,
    coleccion,
    mano="der",
    en_mano=False,
    texto=None,
    color_hex=None,
    prefijo="PropMano",
):
    """
    Acopla un prop a un personaje:
    - Si es 'mochila' y en_mano=False, se coloca automáticamente en la espalda ('torso').
    - El resto de props se acoplan a la mano derecha ('brazo_der') o izquierda ('brazo_izq')
      marcando partes['lleva_prop_mano'] = 'der' | 'izq' para que la animación mantenga el brazo alzado.
    """
    tipo_norm = normalizar_nombre_prop(tipo_prop)
    if tipo_norm is None or not isinstance(partes, dict):
        return None

    if tipo_norm == "mochila" and not en_mano:
        torso = partes.get("torso")
        if torso is None:
            return None
        prop_obj = crear_prop(
            tipo_norm,
            coleccion=coleccion,
            escala=0.95,
            color_hex=color_hex,
            prefijo_nombre=f"{prefijo}_Mochila",
        )
        prop_obj.parent = torso
        prop_obj.location = (0.0, 0.30, 0.16)
        prop_obj.rotation_euler = (0.0, 0.0, 0.0)
        return prop_obj

    lado = "izq" if str(mano).strip().lower().startswith("izq") else "der"
    brazo = partes.get(f"brazo_{lado}")
    if brazo is None:
        return None

    ajuste = _AJUSTES_PROP_MANO.get(
        tipo_norm,
        {"escala": 0.85, "pos": (0.0, -0.20, -0.60), "rot": (62.0, 0.0, 0.0)},
    )
    prop_obj = crear_prop(
        tipo_norm,
        coleccion=coleccion,
        escala=ajuste["escala"],
        texto=texto,
        color_hex=color_hex,
        prefijo_nombre=f"{prefijo}_{tipo_norm}",
    )
    px, py, pz = ajuste["pos"]
    if lado == "izq":
        px = -px
    rx, ry, rz = ajuste["rot"]
    prop_obj.parent = brazo
    prop_obj.location = (px, py, pz)
    prop_obj.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    partes["lleva_prop_mano"] = lado
    return prop_obj


# ---------------------------------------------------------------------------
# Accesorios adicionales de personaje ('gafas', 'corona', 'auriculares')
# ('gorra' ya viene integrada en personaje_base.blend sobre slot_cabeza)
# ---------------------------------------------------------------------------

def adjuntar_accesorio_extra(partes, tipo_accesorio, coleccion, color_hex=None, mostrar_pelo=True, prefijo="Acc"):
    """
    Construye y emparenta proceduralmente 'gafas', 'corona' o 'auriculares' a la cabeza
    del personaje respetando si lleva pelo o no.
    """
    acc_norm = normalizar_nombre_accesorio(tipo_accesorio)
    if acc_norm in (None, "gorra") or not isinstance(partes, dict):
        return None

    cabeza = partes.get("cabeza")
    slot_cabeza = partes.get("slot_cabeza")
    if cabeza is None:
        return None

    if acc_norm == "gafas":
        raiz = bpy.data.objects.new(f"{prefijo}_Gafas_Root", None)
        raiz.parent = cabeza
        raiz.location = (0.0, 0.0, 0.0)
        coleccion.objects.link(raiz)

        mat_montura = crear_material_solido("mat_acc_gafas_mont", color_hex or "#111827", roughness=0.32)
        mat_cristal = crear_material_solido("mat_acc_gafas_lente", "#0F172A", roughness=0.12, metallic=0.35)

        for signo, dx in (("Izq", -0.118), ("Der", 0.118)):
            crear_bloque(
                f"{prefijo}_Montura_{signo}",
                dims=(0.165, 0.028, 0.118),
                ubicacion=(dx, -0.264, 0.266),
                material=mat_montura,
                coleccion=coleccion,
                bevel=0.016,
                padre=raiz,
            )
            crear_bloque(
                f"{prefijo}_Cristal_{signo}",
                dims=(0.128, 0.018, 0.084),
                ubicacion=(dx, -0.273, 0.266),
                material=mat_cristal,
                coleccion=coleccion,
                bevel=0.010,
                padre=raiz,
            )
            crear_bloque(
                f"{prefijo}_Patilla_{signo}",
                dims=(0.024, 0.30, 0.026),
                ubicacion=(-0.262 if dx < 0 else 0.262, -0.12, 0.282),
                material=mat_montura,
                coleccion=coleccion,
                bevel=0.006,
                padre=raiz,
            )
        crear_bloque(
            f"{prefijo}_Puente_Gafas",
            dims=(0.085, 0.026, 0.026),
            ubicacion=(0.0, -0.265, 0.286),
            material=mat_montura,
            coleccion=coleccion,
            bevel=0.006,
            padre=raiz,
        )
        return raiz

    if acc_norm == "corona":
        ancla = slot_cabeza if slot_cabeza is not None else cabeza
        z_base = (0.145 if mostrar_pelo else 0.015) if slot_cabeza is not None else (0.645 if mostrar_pelo else 0.515)
        raiz = bpy.data.objects.new(f"{prefijo}_Corona_Root", None)
        raiz.parent = ancla
        raiz.location = (0.0, 0.0, z_base)
        coleccion.objects.link(raiz)

        mat_oro = crear_material_solido(
            "mat_acc_corona_oro",
            "#FACC15",
            roughness=0.24,
            metallic=0.88,
            emission_hex="#FEF08A",
            emission_strength=0.22,
        )
        mat_joya = crear_material_solido(
            "mat_acc_corona_rubi",
            color_hex or "#EF4444",
            roughness=0.16,
            emission_hex=color_hex or "#EF4444",
            emission_strength=0.65,
        )

        crear_cilindro_lowpoly(
            f"{prefijo}_Corona_Aro",
            radio_inf=0.21,
            radio_sup=0.23,
            alto=0.10,
            ubicacion=(0.0, 0.0, 0.05),
            material=mat_oro,
            coleccion=coleccion,
            segmentos=10,
            bevel=0.012,
            padre=raiz,
        )
        for k in range(6):
            ang = (k / 6.0) * 2.0 * math.pi
            rx = math.cos(ang) * 0.205
            ry = math.sin(ang) * 0.205
            crear_cilindro_lowpoly(
                f"{prefijo}_Corona_Punta_{k}",
                radio_inf=0.048,
                radio_sup=0.008,
                alto=0.11,
                ubicacion=(rx, ry, 0.145),
                material=mat_oro,
                coleccion=coleccion,
                segmentos=6,
                padre=raiz,
            )
            crear_bloque(
                f"{prefijo}_Corona_Joya_{k}",
                dims=(0.036, 0.036, 0.036),
                ubicacion=(math.cos(ang) * 0.225, math.sin(ang) * 0.225, 0.055),
                material=mat_joya,
                coleccion=coleccion,
                bevel=0.010,
                padre=raiz,
            )
        return raiz

    if acc_norm == "auriculares":
        raiz = bpy.data.objects.new(f"{prefijo}_Auriculares_Root", None)
        raiz.parent = cabeza
        raiz.location = (0.0, 0.0, 0.0)
        coleccion.objects.link(raiz)

        mat_acento = crear_material_solido("mat_acc_auri_col", color_hex or "#EF4444", roughness=0.36)
        mat_almohadilla = crear_material_solido("mat_acc_auri_negro", "#1E293B", roughness=0.55)

        z_arco = 0.645 if mostrar_pelo else 0.545
        for signo, dx in (("Izq", -0.292), ("Der", 0.292)):
            crear_cilindro_lowpoly(
                f"{prefijo}_Almohadilla_{signo}",
                radio_inf=0.115,
                radio_sup=0.115,
                alto=0.055,
                ubicacion=(dx, 0.0, 0.255),
                material=mat_almohadilla,
                coleccion=coleccion,
                segmentos=12,
                bevel=0.015,
                rotacion=(0.0, math.radians(90.0), 0.0),
                padre=raiz,
            )
            crear_cilindro_lowpoly(
                f"{prefijo}_CopaAuri_{signo}",
                radio_inf=0.098,
                radio_sup=0.088,
                alto=0.045,
                ubicacion=(dx + (-0.035 if dx < 0 else 0.035), 0.0, 0.255),
                material=mat_acento,
                coleccion=coleccion,
                segmentos=12,
                bevel=0.012,
                rotacion=(0.0, math.radians(90.0), 0.0),
                padre=raiz,
            )
            alto_brazo = z_arco - 0.255
            crear_bloque(
                f"{prefijo}_BrazoAuri_{signo}",
                dims=(0.032, 0.058, alto_brazo),
                ubicacion=(dx, 0.0, 0.255 + alto_brazo * 0.5),
                material=mat_acento,
                coleccion=coleccion,
                bevel=0.008,
                padre=raiz,
            )
        crear_bloque(
            f"{prefijo}_Diadema_Sup",
            dims=(0.615, 0.068, 0.045),
            ubicacion=(0.0, 0.0, z_arco),
            material=mat_acento,
            coleccion=coleccion,
            bevel=0.014,
            padre=raiz,
        )
        return raiz

    return None

"""
gran_calle.py
Escenario exterior 'gran_calle' (calle principal del pueblo muy amplia y larga):
- Gran avenida en perspectiva (72 m de largo, calzada ancha de doble sentido + aceras de 3.8 m).
- Dos pasos de cebra transversales y marcas viales completas.
- 12 casas variadas (1 y 2 plantas) a ambos lados y plaza/casas de cierre al fondo con colinas lejanas.
- Mobiliario urbano abundante: farolas, bancos, papeleras, maceteros con flores, señales de calle,
  vallas de jardín, buzones, cajas de madera, árboles variados y arbustos.
- Puntos de anclaje predefinidos en aceras y puertas para colocar personajes secundarios ("vecinos").
"""

import bpy
from ..props import crear_prop
from .constructores import (
    configurar_cielo_gradiente,
    construir_arbol_lowpoly,
    construir_arbusto,
    construir_banco_urbano,
    construir_buzon_calle,
    construir_cajas_madera,
    construir_casa_orientable,
    construir_farola,
    construir_macetero_urbano,
    construir_papelera_urbana,
    construir_senal_calle,
    construir_valla_tramo,
    crear_bloque,
    crear_material_damero,
    crear_material_solido,
    crear_nube_lowpoly,
)

CAMARAS_GRAN_CALLE = {
    "plano_general": {
        "posicion": (0.0, -8.80, 2.95),
        "objetivo": (0.0, 4.20, 1.55),
        "lens": 24.0,
        "peso_enfoque": 0.35,
    },
    "entrada": {
        "posicion": (-1.35, -6.40, 1.68),
        "objetivo": (0.15, 3.80, 1.48),
        "lens": 28.0,
        "peso_enfoque": 0.45,
    },
    "acera": {
        "posicion": (-2.55, -2.20, 1.56),
        "objetivo": (-1.20, 4.50, 1.48),
        "lens": 30.0,
        "peso_enfoque": 0.45,
    },
    "contraplano": {
        "posicion": (0.65, 8.20, 1.92),
        "objetivo": (0.0, 0.50, 1.45),
        "lens": 27.5,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (3.35, -5.80, 4.55),
        "objetivo": (-0.35, 3.80, 1.42),
        "lens": 25.0,
        "peso_enfoque": 0.35,
    },
    "lateral_bajo": {
        "posicion": (-1.55, -2.85, 0.82),
        "objetivo": (0.25, 3.60, 1.50),
        "lens": 29.5,
        "peso_enfoque": 0.50,
    },
}


PUNTOS_VECINOS_GRAN_CALLE = [
    {
        "nombre": "vecina_puerta_izq",
        "posicion": [-5.20, 1.15, 0.0],
        "rotacion_z": -70.0,
        "accion": "saludar",
        "emocion": "feliz",
        "pelo": True,
        "accesorio": None,
        "materiales": {
            "mat_piel": "#F4C99E",
            "mat_camiseta": "#EC4899",
            "mat_pantalon": "#1E3A8A",
            "mat_pelo": "#7C2D12",
        },
    },
    {
        "nombre": "vecino_acera_der",
        "posicion": [4.65, 2.35, 0.0],
        "rotacion_z": 45.0,
        "accion": "hablar",
        "emocion": "feliz",
        "pelo": False,
        "accesorio": "gorra",
        "materiales": {
            "mat_piel": "#E0AC69",
            "mat_camiseta": "#0EA5E9",
            "mat_pantalon": "#334155",
            "mat_accesorio": "#F59E0B",
        },
    },
    {
        "nombre": "vecino_paseante_izq",
        "posicion": [-3.75, 5.40, 0.0],
        "rotacion_z": 0.0,
        "accion": "caminar",
        "emocion": "neutral",
        "pelo": True,
        "accesorio": None,
        "materiales": {
            "mat_piel": "#F1C27D",
            "mat_camiseta": "#10B981",
            "mat_pantalon": "#1F2937",
            "mat_pelo": "#111827",
        },
    },
    {
        "nombre": "vecina_puerta_der",
        "posicion": [5.25, 6.20, 0.0],
        "rotacion_z": 75.0,
        "accion": "saludar",
        "emocion": "sorprendido",
        "pelo": True,
        "accesorio": None,
        "materiales": {
            "mat_piel": "#FFDBAC",
            "mat_camiseta": "#8B5CF6",
            "mat_pantalon": "#0F172A",
            "mat_pelo": "#B45309",
        },
    },
    {
        "nombre": "vecino_fondo_izq",
        "posicion": [-4.95, 11.40, 0.0],
        "rotacion_z": -65.0,
        "accion": "hablar",
        "emocion": "feliz",
        "pelo": True,
        "accesorio": None,
        "materiales": {
            "mat_piel": "#D2996C",
            "mat_camiseta": "#F97316",
            "mat_pantalon": "#1E293B",
            "mat_pelo": "#292524",
        },
    },
    {
        "nombre": "vecino_fondo_der",
        "posicion": [3.95, 12.10, 0.0],
        "rotacion_z": 15.0,
        "accion": "caminar",
        "emocion": "feliz",
        "pelo": False,
        "accesorio": "gorra",
        "materiales": {
            "mat_piel": "#F4C99E",
            "mat_camiseta": "#EAB308",
            "mat_pantalon": "#1E3A8A",
            "mat_accesorio": "#DC2626",
        },
    },
]


def construir_escenario_gran_calle(frame_fin=72):
    col = bpy.data.collections.new("Escenario_Gran_Calle")
    bpy.context.scene.collection.children.link(col)

    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#FFF1C1"),
            (0.24, "#99F6FF"),
            (0.58, "#38BDF8"),
            (1.00, "#0284C7"),
        ],
        z_min=-0.06,
        z_max=0.48,
        intensidad=1.15,
    )

    # Terreno muy amplio de césped para jardines laterales y planos generales lejanos
    mat_cesped = crear_material_damero(
        "mat_gcalle_cesped",
        color_a="#52C447",
        color_b="#43B339",
        escala_xy=(0.85, 0.85, 0.85),
        roughness=0.82,
    )
    crear_bloque(
        "GCalle_Terreno",
        dims=(110.0, 115.0, 0.16),
        ubicacion=(0.0, 12.0, -0.15),
        material=mat_cesped,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Colinas verdes panorámicas al fondo norte y al sur (para contraplanos abiertos)
    mat_col_1 = crear_material_solido("mat_gcalle_col1", "#4ADE80", roughness=0.85)
    mat_col_2 = crear_material_solido("mat_gcalle_col2", "#22C55E", roughness=0.85)
    for idx_c, (hx, hy, aw, ah, mh) in enumerate([
        (-16.5, 44.0, 24.0, 4.4, mat_col_1),
        (0.0, 46.5, 28.0, 5.2, mat_col_2),
        (17.5, 44.2, 24.0, 4.2, mat_col_1),
        (-15.0, -28.5, 25.0, 4.0, mat_col_2),
        (14.5, -29.0, 26.0, 4.3, mat_col_1),
    ]):
        crear_bloque(
            f"GCalle_Colina_{idx_c}",
            dims=(aw, 8.5, ah),
            ubicacion=(hx, hy, ah * 0.34),
            material=mh,
            coleccion=col,
            bevel=0.95,
            segments=4,
        )

    # 1. GRAN AVENIDA MUY LARGA Y ANCHA + ACERAS GENEROSAS (superficie de acera en z = 0.0)
    mat_asfalto = crear_material_solido("mat_gcalle_asfalto", "#293548", roughness=0.82)
    mat_pintura = crear_material_solido("mat_gcalle_pintura", "#F8FAFC", roughness=0.42)
    mat_acera = crear_material_damero(
        "mat_gcalle_acera",
        color_a="#F1EFEA",
        color_b="#DFDCD2",
        escala_xy=(1.7, 1.7, 1.7),
        roughness=0.70,
    )
    mat_bordillo = crear_material_solido("mat_gcalle_bordillo", "#CBD5E1", roughness=0.65)

    largo_av = 72.0       # y desde -22.0 hasta +50.0
    y_centro_av = 14.0
    ancho_calzada = 6.20  # x de -3.10 a +3.10
    ancho_acera = 3.80    # aceras de x=[-6.90..-3.10] y x=[+3.10..+6.90]

    crear_bloque(
        "GCalle_Calzada",
        dims=(ancho_calzada, largo_av, 0.08),
        ubicacion=(0.0, y_centro_av, -0.065),
        material=mat_asfalto,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Calle transversal al fondo (y = 33.5) para dar sensación de entramado urbano de pueblo
    crear_bloque(
        "GCalle_Cruce_Fondo",
        dims=(34.0, 5.40, 0.08),
        ubicacion=(0.0, 33.5, -0.066),
        material=mat_asfalto,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    for nom_ac, x_ac, x_bor in (
        ("Izq", -(ancho_calzada * 0.5 + ancho_acera * 0.5), -ancho_calzada * 0.5),
        ("Der", (ancho_calzada * 0.5 + ancho_acera * 0.5), ancho_calzada * 0.5),
    ):
        crear_bloque(
            f"GCalle_Acera_{nom_ac}",
            dims=(ancho_acera, largo_av, 0.12),
            ubicacion=(x_ac, y_centro_av, -0.06),
            material=mat_acera,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"GCalle_Bordillo_{nom_ac}",
            dims=(0.18, largo_av, 0.13),
            ubicacion=(x_bor, y_centro_av, -0.055),
            material=mat_bordillo,
            coleccion=col,
            bevel=0.018,
        )

    # 2. PASOS DE CEBRA (uno en primer término y otro al fondo junto al cruce) + marcas de carril
    for nom_pc, y_cebra in (("Principal", 0.35), ("Fondo", 29.8)):
        for idx_z, xz in enumerate((-2.40, -1.80, -1.20, -0.60, 0.0, 0.60, 1.20, 1.80, 2.40)):
            crear_bloque(
                f"GCalle_Paso_Cebra_{nom_pc}_{idx_z}",
                dims=(0.34, 1.75, 0.022),
                ubicacion=(xz, y_cebra, -0.018),
                material=mat_pintura,
                coleccion=col,
                bevel=0.005,
            )

    posiciones_lineas_y = [
        -18.5, -15.5, -12.5, -9.5, -6.5, -3.5,
        3.2, 6.2, 9.2, 12.2, 15.2, 18.2, 21.2, 24.2, 27.0,
        37.2, 40.2, 43.2, 46.2,
    ]
    for idx_l, yl in enumerate(posiciones_lineas_y):
        crear_bloque(
            f"GCalle_Linea_Central_{idx_l}",
            dims=(0.15, 1.45, 0.014),
            ubicacion=(0.0, yl, -0.020),
            material=mat_pintura,
            coleccion=col,
            bevel=0.003,
        )

    # 3. CASAS DEL PUEBLO A AMBOS LADOS (6 por banda + 3 casas al fondo cerrando la perspectiva)
    casas_cfg = [
        # Lado izquierdo (miran hacia +X -> rotacion_z_deg = 90)
        ("Casa_Izq_0", -8.85, -5.20, "#FDE68A", "#DC2626", "#2563EB", 1.00, 90.0, 1),
        ("Casa_Izq_1", -8.75, 1.15, "#FFE8CC", "#EF4444", "#0EA5E9", 1.02, 90.0, 1),
        ("Casa_Izq_2", -8.95, 6.30, "#E0E7FF", "#4F46E5", "#F97316", 1.00, 90.0, 2),
        ("Casa_Izq_3", -8.75, 11.45, "#FEF08A", "#D97706", "#10B981", 1.04, 90.0, 1),
        ("Casa_Izq_4", -8.90, 17.20, "#FCE7F3", "#E11D48", "#0284C7", 1.02, 90.0, 2),
        ("Casa_Izq_5", -8.80, 23.20, "#DCFCE7", "#16A34A", "#9333EA", 1.00, 90.0, 1),
        # Lado derecho (miran hacia -X -> rotacion_z_deg = -90)
        ("Casa_Der_0", 8.85, -5.20, "#E0F2FE", "#0284C7", "#F97316", 1.00, -90.0, 2),
        ("Casa_Der_1", 8.75, 1.15, "#DCFCE7", "#F59E0B", "#E11D48", 1.02, -90.0, 2),
        ("Casa_Der_2", 8.95, 6.30, "#FCE7F3", "#DB2777", "#2563EB", 1.00, -90.0, 1),
        ("Casa_Der_3", 8.75, 11.45, "#CCFBF1", "#0D9488", "#9333EA", 1.04, -90.0, 2),
        ("Casa_Der_4", 8.90, 17.20, "#FEF3C7", "#EA580C", "#16A34A", 1.02, -90.0, 1),
        ("Casa_Der_5", 8.80, 23.20, "#EDE9FE", "#7C3AED", "#EF4444", 1.00, -90.0, 2),
    ]
    for nom_c, cx, cy, col_par, col_tej, col_pue, esc_c, rot_c, n_pisos in casas_cfg:
        construir_casa_orientable(
            prefijo=nom_c,
            x=cx,
            y=cy,
            color_pared=col_par,
            color_tejado=col_tej,
            color_puerta=col_pue,
            coleccion=col,
            escala=esc_c,
            rotacion_z_deg=rot_c,
            pisos=n_pisos,
        )
        # Camino de entrada desde la puerta hasta la acera
        x_cam = -7.25 if cx < 0 else 7.25
        crear_bloque(
            f"Camino_{nom_c}",
            dims=(1.35, 0.96, 0.04),
            ubicacion=(x_cam, cy, -0.015),
            material=mat_acera,
            coleccion=col,
            bevel=0.01,
        )

    # Casas pintorescas al fondo tras el cruce transversal (miran hacia -Y -> rotacion_z_deg = 0)
    for nom_cf, fx, fy, c_par, c_tej, c_pue, pisos_f in (
        ("Casa_Fondo_Izq", -6.20, 39.20, "#FEF08A", "#EF4444", "#2563EB", 2),
        ("Casa_Fondo_Centro", 0.0, 40.40, "#FFE8CC", "#6366F1", "#E11D48", 2),
        ("Casa_Fondo_Der", 6.20, 39.20, "#DCFCE7", "#F59E0B", "#0EA5E9", 1),
    ):
        construir_casa_orientable(
            prefijo=nom_cf,
            x=fx,
            y=fy,
            color_pared=c_par,
            color_tejado=c_tej,
            color_puerta=c_pue,
            coleccion=col,
            escala=1.08,
            rotacion_z_deg=0.0,
            pisos=pisos_f,
        )

    # Vallas blancas de jardín entre los caminos de las casas en ambos laterales
    tramos_valla_y = [
        (-8.60, -6.10),
        (-4.30, 0.20),
        (2.10, 5.35),
        (7.25, 10.50),
        (12.40, 16.25),
        (18.15, 22.25),
        (24.15, 27.50),
    ]
    for idx_v, (yi_v, yf_v) in enumerate(tramos_valla_y):
        construir_valla_tramo(
            f"GCalle_Valla_Izq_{idx_v}",
            x_ini=-7.02,
            x_fin=-7.02,
            y_ini=yi_v,
            y_fin=yf_v,
            z_base=-0.01,
            coleccion=col,
        )
        construir_valla_tramo(
            f"GCalle_Valla_Der_{idx_v}",
            x_ini=7.02,
            x_fin=7.02,
            y_ini=yi_v,
            y_fin=yf_v,
            z_base=-0.01,
            coleccion=col,
        )

    # 4. MOBILIARIO URBANO Y DECORACIÓN DE CALLE
    # Farolas alineadas junto al bordillo en toda la avenida (solo las 2 primeras con PointLight)
    for idx_f, yf in enumerate((-8.2, -2.0, 4.0, 10.0, 16.0, 22.0, 28.0)):
        con_luz_puntual = idx_f in (1, 2)
        construir_farola(
            f"GCalle_Farola_Izq_{idx_f}",
            x=-3.42,
            y=yf,
            z_base=0.0,
            coleccion=col,
            dir_brazo=(1.0, 0.0),
            con_luz=con_luz_puntual,
        )
        construir_farola(
            f"GCalle_Farola_Der_{idx_f}",
            x=3.42,
            y=yf,
            z_base=0.0,
            coleccion=col,
            dir_brazo=(-1.0, 0.0),
            con_luz=con_luz_puntual,
        )

    # Bancos urbanos en las aceras mirando hacia el paseo
    bancos_calle = [
        ("GCalle_Banco_Izq_1", -6.10, -2.10, 90.0),
        ("GCalle_Banco_Der_1", 6.10, -2.10, -90.0),
        ("GCalle_Banco_Izq_2", -6.10, 8.85, 90.0),
        ("GCalle_Banco_Der_2", 6.10, 8.85, -90.0),
        ("GCalle_Banco_Izq_3", -6.10, 20.10, 90.0),
        ("GCalle_Banco_Der_3", 6.10, 20.10, -90.0),
    ]
    for nom_b, bx, by, brot in bancos_calle:
        construir_banco_urbano(nom_b, x=bx, y=by, coleccion=col, rot_z_deg=brot)

    # Papeleras junto a pasos de cebra y bancos
    for idx_p, (px, py, c_pap) in enumerate([
        (-3.55, -0.95, "#15803D"),
        (3.55, 1.65, "#0369A1"),
        (-6.20, 9.95, "#15803D"),
        (6.20, 9.95, "#15803D"),
        (-3.55, 28.60, "#0369A1"),
    ]):
        construir_papelera_urbana(f"GCalle_Papelera_{idx_p}", x=px, y=py, coleccion=col, color_cuerpo=c_pap)

    # Maceteros urbanos rectangulares con flores vivas a lo largo del bulevar
    for idx_m, (mx, my, rot_m, col_fl) in enumerate([
        (-3.62, 1.85, 90.0, "#F43F5E"),
        (3.62, -0.85, 90.0, "#FACC15"),
        (-3.62, 13.00, 90.0, "#EC4899"),
        (3.62, 13.00, 90.0, "#38BDF8"),
        (-3.62, 25.00, 90.0, "#F97316"),
        (3.62, 25.00, 90.0, "#A855F7"),
    ]):
        construir_macetero_urbano(
            f"GCalle_Macetero_{idx_m}",
            x=mx,
            y=my,
            coleccion=col,
            rot_z_deg=rot_m,
            largo=1.28,
            color_flor=col_fl,
        )

    # Señales / carteles de nombre de calle en las esquinas
    construir_senal_calle(
        "GCalle_Senal_Sur_Izq",
        x=-3.50,
        y=-0.55,
        coleccion=col,
        texto="AV. ROBLOX",
        rot_z_deg=0.0,
        color_placa="#1D4ED8",
    )
    construir_senal_calle(
        "GCalle_Senal_Norte_Der",
        x=3.50,
        y=29.10,
        coleccion=col,
        texto="PLAZA MAYOR",
        rot_z_deg=180.0,
        color_placa="#0F766E",
    )

    # Buzones coloridos junto a las entradas de las casas
    for idx_bz, (bzx, bzy, rot_bz, col_bz) in enumerate([
        (-6.75, 0.35, 90.0, "#2563EB"),
        (6.75, 2.00, -90.0, "#EF4444"),
        (-6.75, 10.65, 90.0, "#0284C7"),
        (6.75, 12.25, -90.0, "#2563EB"),
    ]):
        construir_buzon_calle(
            f"GCalle_Buzon_{idx_bz}",
            x=bzx,
            y=bzy,
            coleccion=col,
            rot_z_deg=rot_bz,
            color_buzon=col_bz,
        )

    # Cajas de madera apiladas y props reutilizados (cartel y regalo/pelota junto a porches)
    construir_cajas_madera("GCalle_Cajas_1", x=-6.45, y=4.65, coleccion=col, rot_z_deg=18.0, cantidad=3)
    construir_cajas_madera("GCalle_Cajas_2", x=6.35, y=15.40, coleccion=col, rot_z_deg=-24.0, cantidad=2)
    construir_cajas_madera("GCalle_Cajas_3", x=-6.40, y=-6.40, coleccion=col, rot_z_deg=8.0, cantidad=2)

    crear_prop(
        "pelota",
        coleccion=col,
        ubicacion=(-7.35, 3.10, 0.0),
        escala=1.05,
        prefijo_nombre="GCalle_Prop_Pelota",
    )
    crear_prop(
        "cartel_texto",
        coleccion=col,
        ubicacion=(6.55, 5.20, 0.0),
        rotacion_z_deg=-35.0,
        escala=1.15,
        texto="BIENVENIDOS",
        prefijo_nombre="GCalle_Prop_Cartel",
    )

    # 5. ÁRBOLES VARIADOS Y ARBUSTOS FLORIDOS a lo largo de toda la avenida y el fondo
    variantes_arbol = ("frondoso", "cerezo", "frondoso", "otonal", "pino_bloque", "frondoso")
    for idx_a, ya in enumerate((-6.8, 3.7, 8.9, 14.4, 20.2, 26.8, 36.2)):
        var_izq = variantes_arbol[idx_a % len(variantes_arbol)]
        var_der = variantes_arbol[(idx_a + 2) % len(variantes_arbol)]
        construir_arbol_lowpoly(
            f"GCalle_Arbol_Izq_{idx_a}",
            x=-6.55 if idx_a < 6 else -10.8,
            y=ya,
            coleccion=col,
            escala=1.02,
            con_frutos=(idx_a % 2 == 0),
            variante=var_izq,
        )
        construir_arbol_lowpoly(
            f"GCalle_Arbol_Der_{idx_a}",
            x=6.55 if idx_a < 6 else 10.8,
            y=ya,
            coleccion=col,
            escala=1.02,
            con_frutos=(idx_a % 2 == 1),
            variante=var_der,
        )

    for idx_ab, (abx, aby, col_fl) in enumerate([
        (-7.35, -1.2, "#FF595E"),
        (7.35, -1.2, "#FFCA3A"),
        (-7.35, 3.85, "#38BDF8"),
        (7.35, 3.85, "#EC4899"),
        (-7.35, 13.8, "#F97316"),
        (7.35, 13.8, "#A855F7"),
        (-3.20, 37.5, "#FFCA3A"),
        (3.20, 37.5, "#FF595E"),
    ]):
        construir_arbusto(
            f"GCalle_Arbusto_{idx_ab}",
            x=abx,
            y=aby,
            z_base=0.0,
            coleccion=col,
            escala=0.94,
            color_flor=col_fl,
        )

    # Nubes low-poly animadas cubriendo el cielo amplio
    for nom_n, nx, ny, nz, esc_n in [
        ("GCalle_Nube_1", -5.5, 22.5, 7.2, 1.12),
        ("GCalle_Nube_2", 1.5, 28.5, 8.6, 1.30),
        ("GCalle_Nube_3", 6.8, 24.0, 7.4, 1.05),
        ("GCalle_Nube_4", -1.8, 36.5, 9.8, 1.24),
        ("GCalle_Nube_5", 4.4, 39.0, 10.2, 1.16),
    ]:
        crear_nube_lowpoly(nom_n, nx, ny, nz, escala=esc_n, coleccion=col, frame_fin=frame_fin)

    return {
        "modo_luz": "exterior",
        "objetos": {},
        "puntos_vecinos": PUNTOS_VECINOS_GRAN_CALLE,
        "camaras": CAMARAS_GRAN_CALLE,
        "limites_camara": None,
    }

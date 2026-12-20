"""
gran_calle.py
Escenario exterior 'gran_calle':
- Avenida amplia en perspectiva con aceras anchas y bordillos a ambos lados.
- Paso de cebra transversal y marcas viales de doble carril.
- Farolas y árboles urbanos alineados en ambas aceras.
- 6 casas variadas (1 y 2 plantas) con fachadas, tejados y puertas de distintos colores.
- Puntos de anclaje predefinidos en aceras y puertas para colocar personajes secundarios ("vecinos").
"""

import bpy
from .constructores import (
    configurar_cielo_gradiente,
    construir_arbol_lowpoly,
    construir_arbusto,
    construir_casa_orientable,
    construir_farola,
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
        "posicion": [-3.05, 1.15, 0.0],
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
        "posicion": [2.45, 1.75, 0.0],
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
        "posicion": [-2.35, 4.40, 0.0],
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
        "posicion": [3.05, 5.10, 0.0],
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
        "posicion": [-2.95, 8.40, 0.0],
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
        "posicion": [2.45, 8.70, 0.0],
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

    # Césped de jardines laterales y fondo
    mat_cesped = crear_material_damero(
        "mat_gcalle_cesped",
        color_a="#52C447",
        color_b="#43B339",
        escala_xy=(0.85, 0.85, 0.85),
        roughness=0.82,
    )
    crear_bloque(
        "GCalle_Terreno",
        dims=(60.0, 60.0, 0.14),
        ubicacion=(0.0, 7.0, -0.14),
        material=mat_cesped,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Colinas verdes al final de la avenida
    mat_col_1 = crear_material_solido("mat_gcalle_col1", "#4ADE80", roughness=0.85)
    mat_col_2 = crear_material_solido("mat_gcalle_col2", "#22C55E", roughness=0.85)
    for idx_c, (hx, hy, aw, ah, mh) in enumerate([
        (-5.5, 22.0, 15.0, 3.0, mat_col_1),
        (1.0, 23.5, 17.0, 3.6, mat_col_2),
        (7.5, 22.2, 14.0, 2.8, mat_col_1),
        (-5.0, -14.5, 16.0, 2.8, mat_col_2),
        (5.5, -15.0, 16.0, 3.0, mat_col_1),
    ]):
        crear_bloque(
            f"GCalle_Colina_{idx_c}",
            dims=(aw, 6.0, ah),
            ubicacion=(hx, hy, ah * 0.34),
            material=mh,
            coleccion=col,
            bevel=0.90,
            segments=4,
        )

    # 1. AVENIDA AMPLIA + ACERAS A AMBOS LADOS (superficie de acera en z = 0.0)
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

    largo_av = 34.0
    y_centro_av = 6.0
    ancho_calzada = 3.50  # x de -1.75 a +1.75

    crear_bloque(
        "GCalle_Calzada",
        dims=(ancho_calzada, largo_av, 0.08),
        ubicacion=(0.0, y_centro_av, -0.065),
        material=mat_asfalto,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    for nom_ac, x_ac, x_bor in (
        ("Izq", -2.80, -1.75),
        ("Der", 2.80, 1.75),
    ):
        crear_bloque(
            f"GCalle_Acera_{nom_ac}",
            dims=(2.10, largo_av, 0.12),
            ubicacion=(x_ac, y_centro_av, -0.06),
            material=mat_acera,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"GCalle_Bordillo_{nom_ac}",
            dims=(0.16, largo_av, 0.13),
            ubicacion=(x_bor, y_centro_av, -0.055),
            material=mat_bordillo,
            coleccion=col,
            bevel=0.018,
        )

    # 2. PASO DE CEBRA ancho en primer término (y = 0.35) y líneas centrales discontinuas
    y_cebra = 0.35
    for idx_z, xz in enumerate((-1.32, -0.88, -0.44, 0.0, 0.44, 0.88, 1.32)):
        crear_bloque(
            f"GCalle_Paso_Cebra_{idx_z}",
            dims=(0.26, 1.50, 0.022),
            ubicacion=(xz, y_cebra, -0.018),
            material=mat_pintura,
            coleccion=col,
            bevel=0.005,
        )

    for idx_l, yl in enumerate([-5.5, -3.3, 2.6, 4.8, 7.0, 9.2, 11.4, 13.6, 15.8, 18.0]):
        crear_bloque(
            f"GCalle_Linea_Central_{idx_l}",
            dims=(0.13, 1.15, 0.014),
            ubicacion=(0.0, yl, -0.020),
            material=mat_pintura,
            coleccion=col,
            bevel=0.003,
        )

    # 3. SEIS CASAS VARIADAS (3 a cada lado con distintos colores de pared, tejado, puerta y altura)
    casas_cfg = [
        # Lado izquierdo (miran hacia +X -> rotacion_z_deg = 90)
        ("Casa_Izq_1", -4.75, 1.10, "#FFE8CC", "#EF4444", "#0EA5E9", 0.94, 90.0, 1),
        ("Casa_Izq_2", -4.85, 5.10, "#E0E7FF", "#4F46E5", "#F97316", 0.92, 90.0, 2),
        ("Casa_Izq_3", -4.75, 9.10, "#FEF08A", "#D97706", "#10B981", 0.96, 90.0, 1),
        # Lado derecho (miran hacia -X -> rotacion_z_deg = -90)
        ("Casa_Der_1", 4.75, 1.10, "#DCFCE7", "#F59E0B", "#E11D48", 0.94, -90.0, 2),
        ("Casa_Der_2", 4.85, 5.10, "#FCE7F3", "#DB2777", "#2563EB", 0.92, -90.0, 1),
        ("Casa_Der_3", 4.75, 9.10, "#CCFBF1", "#0D9488", "#9333EA", 0.96, -90.0, 2),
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
        x_cam = -3.65 if cx < 0 else 3.65
        crear_bloque(
            f"Camino_{nom_c}",
            dims=(0.95, 0.88, 0.04),
            ubicacion=(x_cam, cy, -0.015),
            material=mat_acera,
            coleccion=col,
            bevel=0.01,
        )

    # 4. FAROLAS Y ÁRBOLES URBANOS alineados en ambas aceras
    for idx_f, yf in enumerate((-1.2, 3.1, 7.2, 11.4)):
        con_luz_puntual = idx_f < 2
        construir_farola(
            f"GCalle_Farola_Izq_{idx_f}",
            x=-1.96,
            y=yf,
            z_base=0.0,
            coleccion=col,
            dir_brazo=(1.0, 0.0),
            con_luz=con_luz_puntual,
        )
        construir_farola(
            f"GCalle_Farola_Der_{idx_f}",
            x=1.96,
            y=yf,
            z_base=0.0,
            coleccion=col,
            dir_brazo=(-1.0, 0.0),
            con_luz=con_luz_puntual,
        )

    for idx_a, ya in enumerate((3.15, 7.15, 11.25, 14.6)):
        construir_arbol_lowpoly(
            f"GCalle_Arbol_Izq_{idx_a}",
            x=-3.55,
            y=ya,
            coleccion=col,
            escala=0.92,
            con_frutos=(idx_a % 2 == 0),
        )
        construir_arbol_lowpoly(
            f"GCalle_Arbol_Der_{idx_a}",
            x=3.55,
            y=ya,
            coleccion=col,
            escala=0.92,
            con_frutos=(idx_a % 2 == 1),
        )

    for idx_ab, (abx, aby, col_fl) in enumerate([
        (-4.45, -0.1, "#FF595E"),
        (4.45, -0.1, "#FFCA3A"),
        (-4.45, 2.25, "#38BDF8"),
        (4.45, 2.25, "#EC4899"),
    ]):
        construir_arbusto(
            f"GCalle_Arbusto_{idx_ab}",
            x=abx,
            y=aby,
            z_base=0.0,
            coleccion=col,
            escala=0.86,
            color_flor=col_fl,
        )

    # Nubes low-poly animadas en lo alto de la avenida
    for nom_n, nx, ny, nz, esc_n in [
        ("GCalle_Nube_1", -2.5, 15.5, 6.2, 1.02),
        ("GCalle_Nube_2", 1.1, 17.5, 7.3, 1.20),
        ("GCalle_Nube_3", 3.8, 16.0, 6.4, 0.96),
        ("GCalle_Nube_4", -0.4, 19.5, 8.2, 1.08),
    ]:
        crear_nube_lowpoly(nom_n, nx, ny, nz, escala=esc_n, coleccion=col, frame_fin=frame_fin)

    return {
        "modo_luz": "exterior",
        "objetos": {},
        "puntos_vecinos": PUNTOS_VECINOS_GRAN_CALLE,
        "camaras": CAMARAS_GRAN_CALLE,
        "limites_camara": None,
    }

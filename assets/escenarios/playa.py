"""
playa.py
Escenario exterior amplio 'playa' estilo Roblox low-poly:
- Primer plano: paseo marítimo de madera al sur (para contraplano), castillo de arena, tablas de surf y toallas laterales.
- Plano medio: explanada de arena dorada despejada en el centro, chiringuito tropical de madera y cañizo con barra, taburetes, bebidas y letrero 3D a la izquierda, y sombrillas a rayas con tumbonas a la derecha, flanqueados por palmeras curvadas con cocos.
- Fondo: orilla húmeda con espuma blanca, mar turquesa y azul profundo en capas, muelle de madera con salvavidas, islote con palmera, velero low-poly y nubes animadas.
Reutiliza materiales compartidos para máximo rendimiento en CPU/EEVEE.
"""

import math
import bpy
from .constructores import (
    configurar_cielo_gradiente,
    crear_bloque,
    crear_cilindro_lowpoly,
    crear_material_damero,
    crear_material_solido,
    crear_nube_lowpoly,
    crear_tejado_prisma,
    crear_texto_3d,
)

CAMARAS_PLAYA = {
    "plano_general": {
        "posicion": (0.20, -7.85, 2.48),
        "objetivo": (-0.10, 4.10, 1.42),
        "lens": 24.5,
        "peso_enfoque": 0.35,
    },
    "entrada": {
        "posicion": (0.85, -8.85, 1.72),
        "objetivo": (-0.15, 3.10, 1.42),
        "lens": 28.0,
        "peso_enfoque": 0.45,
    },
    "frontal_mostrador": {
        "posicion": (0.15, -1.65, 1.54),
        "objetivo": (-3.25, 2.35, 1.42),
        "lens": 30.0,
        "peso_enfoque": 0.40,
    },
    "chiringuito": {
        "posicion": (0.15, -1.65, 1.54),
        "objetivo": (-3.25, 2.35, 1.42),
        "lens": 30.0,
        "peso_enfoque": 0.40,
    },
    "orilla_mar": {
        "posicion": (-1.75, 0.45, 1.52),
        "objetivo": (0.65, 8.80, 1.28),
        "lens": 28.0,
        "peso_enfoque": 0.35,
    },
    "contraplano": {
        "posicion": (0.45, 4.55, 1.68),
        "objetivo": (-0.25, -2.10, 1.38),
        "lens": 27.0,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (4.85, -6.15, 4.45),
        "objetivo": (-0.55, 2.75, 1.30),
        "lens": 25.0,
        "peso_enfoque": 0.35,
    },
    "lateral_bajo": {
        "posicion": (-3.10, -2.45, 0.84),
        "objetivo": (0.65, 3.45, 1.42),
        "lens": 29.0,
        "peso_enfoque": 0.50,
    },
}


def _construir_palmera(prefijo, x, y, escala, inclinacion_x_deg, rot_z_deg, mats, coleccion):
    """Palmera tropical estilizada con tronco curvado por tramos, penacho de hojas y cocos."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    cx_loc, cz_loc = 0.0, 0.0
    ang_acum = 0.0
    paso_ang = math.radians(inclinacion_x_deg) / 5.0
    largo_seg = 0.68 * escala

    for s in range(5):
        ang_acum += paso_ang
        nx = cx_loc + math.sin(ang_acum) * largo_seg * 0.5
        nz = cz_loc + math.cos(ang_acum) * largo_seg * 0.5
        r_inf = (0.20 - s * 0.022) * escala
        r_sup = (0.18 - s * 0.022) * escala
        crear_cilindro_lowpoly(
            f"{prefijo}_Tronco_{s}",
            radio_inf=r_inf,
            radio_sup=r_sup,
            alto=largo_seg * 1.06,
            ubicacion=(nx, 0.0, nz),
            material=mats["tronco_palma"],
            coleccion=coleccion,
            segmentos=9,
            bevel=0.015,
            rotacion=(0.0, ang_acum, 0.0),
            padre=raiz,
        )
        cx_loc += math.sin(ang_acum) * largo_seg
        cz_loc += math.cos(ang_acum) * largo_seg

    # Cocos en la corona
    for idx_co, ang_c in enumerate((0.4, 2.5, 4.6)):
        crear_bloque(
            f"{prefijo}_Coco_{idx_co}",
            dims=(0.18 * escala, 0.18 * escala, 0.18 * escala),
            ubicacion=(
                cx_loc + math.cos(ang_c) * 0.16 * escala,
                math.sin(ang_c) * 0.16 * escala,
                cz_loc - 0.10 * escala,
            ),
            material=mats["coco"],
            coleccion=coleccion,
            bevel=0.05 * escala,
            padre=raiz,
        )

    # Hojas radiales arqueadas
    num_hojas = 7
    for h in range(num_hojas):
        az = (h / float(num_hojas)) * 2.0 * math.pi
        dx = math.cos(az) * 0.72 * escala
        dy = math.sin(az) * 0.72 * escala
        mat_h = mats["hoja_palma_1"] if h % 2 == 0 else mats["hoja_palma_2"]
        crear_bloque(
            f"{prefijo}_Hoja_{h}",
            dims=(0.34 * escala, 1.45 * escala, 0.08 * escala),
            ubicacion=(cx_loc + dx, dy, cz_loc + 0.04 * escala),
            material=mat_h,
            coleccion=coleccion,
            bevel=0.03 * escala,
            rotacion=(math.radians(24.0), 0.0, az - math.pi * 0.5),
            padre=raiz,
        )


def _construir_sombrilla_y_tumbona(prefijo, x, y, mat_color, rot_z_deg, mats, coleccion):
    """Sombrilla playera a gajos bicolor con mástil inclinado, tumbona y toalla."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    crear_cilindro_lowpoly(
        f"{prefijo}_Mastil",
        radio_inf=0.04,
        radio_sup=0.038,
        alto=2.25,
        ubicacion=(0.0, 0.0, 1.12),
        material=mats["blanco"],
        coleccion=coleccion,
        segmentos=8,
        rotacion=(math.radians(-6.0), 0.0, 0.0),
        padre=raiz,
    )
    # Gajos alternos de la sombrilla
    for g in range(8):
        ang = (g / 8.0) * 2.0 * math.pi
        mat_g = mat_color if g % 2 == 0 else mats["blanco"]
        crear_bloque(
            f"{prefijo}_Gajo_{g}",
            dims=(0.48, 0.96, 0.07),
            ubicacion=(math.cos(ang) * 0.52, math.sin(ang) * 0.52 - 0.11, 2.12),
            material=mat_g,
            coleccion=coleccion,
            bevel=0.018,
            rotacion=(math.radians(20.0), 0.0, ang - math.pi * 0.5),
            padre=raiz,
        )

    # Tumbona y toalla al pie de la sombrilla
    crear_bloque(
        f"{prefijo}_Tumbona_Base",
        dims=(0.68, 1.48, 0.12),
        ubicacion=(0.55, 0.10, 0.22),
        material=mats["madera_clara"],
        coleccion=coleccion,
        bevel=0.02,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Tumbona_Respaldo",
        dims=(0.66, 0.58, 0.10),
        ubicacion=(0.55, -0.52, 0.44),
        material=mat_color,
        coleccion=coleccion,
        bevel=0.02,
        rotacion=(math.radians(34.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Toalla",
        dims=(0.74, 1.42, 0.018),
        ubicacion=(-0.62, 0.12, 0.010),
        material=mat_color,
        coleccion=coleccion,
        bevel=0.005,
        padre=raiz,
    )


def _construir_chiringuito(x, y, rot_z_deg, mats, coleccion):
    """Chiringuito de madera con techo de paja escalonado, barra, taburetes, bebidas y letrero 3D."""
    raiz = bpy.data.objects.new("Chiringuito_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    # Tarima de madera
    crear_bloque(
        "Chiringuito_Tarima",
        dims=(3.55, 2.75, 0.10),
        ubicacion=(0.0, 0.0, 0.05),
        material=mats["madera_clara"],
        coleccion=coleccion,
        bevel=0.02,
        padre=raiz,
    )
    # 4 postes de bambú/madera
    for idx_p, (px, py) in enumerate(((-1.55, -1.15), (1.55, -1.15), (-1.55, 1.15), (1.55, 1.15))):
        crear_cilindro_lowpoly(
            f"Chiringuito_Poste_{idx_p}",
            radio_inf=0.09,
            radio_sup=0.08,
            alto=2.55,
            ubicacion=(px, py, 1.32),
            material=mats["madera_oscura"],
            coleccion=coleccion,
            segmentos=8,
            bevel=0.01,
            padre=raiz,
        )

    # Trasera baja y estantería de botellas tropicales
    crear_bloque(
        "Chiringuito_Trasera",
        dims=(3.20, 0.14, 1.55),
        ubicacion=(0.0, 1.15, 0.85),
        material=mats["madera_oscura"],
        coleccion=coleccion,
        bevel=0.02,
        padre=raiz,
    )
    # Barra frontal mirando hacia -Y local (orientada hacia el centro de la playa)
    crear_bloque(
        "Chiringuito_Barra_Cuerpo",
        dims=(2.95, 0.54, 0.96),
        ubicacion=(0.0, -0.82, 0.56),
        material=mats["madera_clara"],
        coleccion=coleccion,
        bevel=0.025,
        padre=raiz,
    )
    crear_bloque(
        "Chiringuito_Barra_Encimera",
        dims=(3.12, 0.68, 0.08),
        ubicacion=(0.0, -0.82, 1.06),
        material=mats["blanco"],
        coleccion=coleccion,
        bevel=0.02,
        padre=raiz,
    )

    # Taburetes y refrescos sobre la barra
    for idx_t, xt in enumerate((-0.95, 0.0, 0.95)):
        crear_cilindro_lowpoly(
            f"Chiringuito_Taburete_Pie_{idx_t}",
            radio_inf=0.04,
            radio_sup=0.04,
            alto=0.64,
            ubicacion=(xt, -1.52, 0.32),
            material=mats["madera_oscura"],
            coleccion=coleccion,
            segmentos=8,
            padre=raiz,
        )
        crear_cilindro_lowpoly(
            f"Chiringuito_Taburete_Asiento_{idx_t}",
            radio_inf=0.19,
            radio_sup=0.20,
            alto=0.07,
            ubicacion=(xt, -1.52, 0.66),
            material=mats["coral"] if idx_t % 2 == 0 else mats["turquesa"],
            coleccion=coleccion,
            segmentos=10,
            bevel=0.015,
            padre=raiz,
        )
        crear_cilindro_lowpoly(
            f"Chiringuito_Vaso_{idx_t}",
            radio_inf=0.055,
            radio_sup=0.075,
            alto=0.18,
            ubicacion=(xt + 0.15, -0.80, 1.19),
            material=mats["amarillo"] if idx_t == 1 else mats["coral"],
            coleccion=coleccion,
            segmentos=8,
            padre=raiz,
        )

    # Techo de paja/cañizo escalonado + cartel 3D 'CHIRINGUITO' y bombillas cálidas
    crear_tejado_prisma(
        "Chiringuito_Techo_Paja_Inf",
        ancho=4.15,
        fondo=3.35,
        alto=0.95,
        ubicacion=(0.0, 0.0, 2.52),
        material=mats["paja"],
        coleccion=coleccion,
        padre=raiz,
    )
    crear_tejado_prisma(
        "Chiringuito_Techo_Paja_Sup",
        ancho=3.10,
        fondo=2.55,
        alto=0.72,
        ubicacion=(0.0, 0.0, 2.96),
        material=mats["paja_clara"],
        coleccion=coleccion,
        padre=raiz,
    )
    crear_bloque(
        "Chiringuito_Cartel_Tabla",
        dims=(2.45, 0.10, 0.46),
        ubicacion=(0.0, -1.32, 2.42),
        material=mats["madera_oscura"],
        coleccion=coleccion,
        bevel=0.02,
        padre=raiz,
    )
    crear_texto_3d(
        "Chiringuito_Cartel_Texto",
        "CHIRINGUITO",
        tamano=0.25,
        ubicacion=(0.0, -1.39, 2.42),
        material=mats["luz_guirnalda"],
        coleccion=coleccion,
        extrude=0.022,
        bevel_depth=0.004,
        padre=raiz,
    )
    for idx_b, xb_g in enumerate((-1.25, -0.62, 0.0, 0.62, 1.25)):
        crear_bloque(
            f"Chiringuito_Bombilla_{idx_b}",
            dims=(0.10, 0.10, 0.12),
            ubicacion=(xb_g, -1.25, 2.14),
            material=mats["luz_guirnalda"],
            coleccion=coleccion,
            bevel=0.035,
            padre=raiz,
        )


def construir_escenario_playa(frame_fin=72):
    col = bpy.data.collections.new("Escenario_Playa")
    bpy.context.scene.collection.children.link(col)

    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#FEF3C7"),
            (0.22, "#7DD3FC"),
            (0.58, "#38BDF8"),
            (1.00, "#0284C7"),
        ],
        z_min=-0.05,
        z_max=0.50,
        intensidad=1.18,
    )

    mats = {
        "arena": crear_material_damero(
            "mat_playa_arena",
            color_a="#F6DC9F",
            color_b="#F1D494",
            escala_xy=(1.4, 1.4, 1.4),
            roughness=0.82,
        ),
        "arena_humeda": crear_material_solido("mat_playa_arena_hum", "#D4A86A", roughness=0.52),
        "espuma": crear_material_solido(
            "mat_playa_espuma",
            "#F8FAFC",
            roughness=0.45,
            emission_hex="#E0F2FE",
            emission_strength=0.22,
        ),
        "mar_turquesa": crear_material_solido("mat_playa_turq", "#22D3EE", roughness=0.20),
        "mar_profundo": crear_material_solido("mat_playa_mar", "#0284C7", roughness=0.24),
        "madera_clara": crear_material_solido("mat_playa_mad_cl", "#C68B59", roughness=0.56),
        "madera_oscura": crear_material_solido("mat_playa_mad_osc", "#6D4428", roughness=0.62),
        "tronco_palma": crear_material_solido("mat_playa_tronco", "#8B5A3C", roughness=0.74),
        "coco": crear_material_solido("mat_playa_coco", "#4A2C11", roughness=0.68),
        "hoja_palma_1": crear_material_solido("mat_playa_hoja1", "#22C55E", roughness=0.52),
        "hoja_palma_2": crear_material_solido("mat_playa_hoja2", "#84CC16", roughness=0.52),
        "paja": crear_material_solido("mat_playa_paja", "#D9A05B", roughness=0.76),
        "paja_clara": crear_material_solido("mat_playa_paja_cl", "#F3C677", roughness=0.74),
        "blanco": crear_material_solido("mat_playa_blanco", "#FFFFFF", roughness=0.45),
        "coral": crear_material_solido("mat_playa_coral", "#F43F5E", roughness=0.46),
        "azul_vivo": crear_material_solido("mat_playa_azul", "#2563EB", roughness=0.46),
        "amarillo": crear_material_solido("mat_playa_amarillo", "#FACC15", roughness=0.46),
        "turquesa": crear_material_solido("mat_playa_turq_sol", "#06B6D4", roughness=0.46),
        "luz_guirnalda": crear_material_solido(
            "mat_playa_luz",
            "#FEF08A",
            roughness=0.15,
            emission_hex="#FACC15",
            emission_strength=2.6,
        ),
    }

    # 1. ARENA AMPLIA (superficie superior exactamente en z = 0.0)
    crear_bloque(
        "Playa_Arena_Principal",
        dims=(78.0, 22.0, 0.16),
        ubicacion=(0.0, -6.0, -0.08),
        material=mats["arena"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Orilla húmeda, línea de espuma y capas de mar hacia el horizonte
    crear_bloque(
        "Playa_Orilla_Humeda",
        dims=(78.0, 1.50, 0.12),
        ubicacion=(0.0, 5.45, -0.065),
        material=mats["arena_humeda"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )
    crear_bloque(
        "Playa_Espuma_Orilla",
        dims=(78.0, 0.42, 0.05),
        ubicacion=(0.0, 6.22, -0.020),
        material=mats["espuma"],
        coleccion=col,
        bevel=0.015,
    )
    crear_bloque(
        "Playa_Mar_Turquesa",
        dims=(84.0, 9.5, 0.10),
        ubicacion=(0.0, 10.9, -0.065),
        material=mats["mar_turquesa"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )
    crear_bloque(
        "Playa_Mar_Profundo",
        dims=(90.0, 32.0, 0.10),
        ubicacion=(0.0, 31.5, -0.070),
        material=mats["mar_profundo"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )
    # Crestas de olas blancas low-poly sobre el mar
    for idx_ola, (ox, oy, ancho_o) in enumerate((
        (-4.2, 8.4, 4.5), (2.8, 9.6, 5.2), (-1.5, 13.2, 6.0), (5.5, 16.5, 5.0),
    )):
        crear_bloque(
            f"Playa_Ola_{idx_ola}",
            dims=(ancho_o, 0.24, 0.06),
            ubicacion=(ox, oy, -0.005),
            material=mats["espuma"],
            coleccion=col,
            bevel=0.025,
        )

    # ZONA SUR / PRIMER PLANO: Paseo marítimo de madera (ideal para contraplano) y props playeros
    crear_bloque(
        "Playa_Paseo_Madera",
        dims=(36.0, 3.2, 0.10),
        ubicacion=(0.0, -11.4, -0.03),
        material=mats["madera_clara"],
        coleccion=col,
        bevel=0.015,
    )
    for idx_bp in range(-6, 7):
        crear_bloque(
            f"Paseo_Poste_Sur_{idx_bp}",
            dims=(0.12, 0.12, 0.85),
            ubicacion=(idx_bp * 2.4, -9.85, 0.42),
            material=mats["blanco"],
            coleccion=col,
            bevel=0.015,
        )
    crear_bloque(
        "Paseo_Barandilla_Sur",
        dims=(29.0, 0.09, 0.08),
        ubicacion=(0.0, -9.85, 0.78),
        material=mats["blanco"],
        coleccion=col,
        bevel=0.015,
    )

    # Castillo de arena y tablas de surf en los flancos de primer plano (sin bloquear el centro)
    cx_cas, cy_cas = 2.45, -2.55
    crear_bloque(
        "Castillo_Base",
        dims=(0.66, 0.66, 0.24),
        ubicacion=(cx_cas, cy_cas, 0.12),
        material=mats["paja_clara"],
        coleccion=col,
        bevel=0.03,
    )
    for idx_tc, (dx_c, dy_c) in enumerate(((-0.24, -0.24), (0.24, -0.24), (-0.24, 0.24), (0.24, 0.24))):
        crear_cilindro_lowpoly(
            f"Castillo_Torre_{idx_tc}",
            radio_inf=0.11,
            radio_sup=0.10,
            alto=0.38,
            ubicacion=(cx_cas + dx_c, cy_cas + dy_c, 0.19),
            material=mats["paja"],
            coleccion=col,
            segmentos=8,
            bevel=0.015,
        )
    crear_cilindro_lowpoly(
        "Castillo_Torreon_Central",
        radio_inf=0.14,
        radio_sup=0.11,
        alto=0.52,
        ubicacion=(cx_cas, cy_cas, 0.26),
        material=mats["paja"],
        coleccion=col,
        segmentos=10,
    )
    crear_bloque(
        "Castillo_Banderin",
        dims=(0.16, 0.02, 0.10),
        ubicacion=(cx_cas + 0.08, cy_cas, 0.62),
        material=mats["coral"],
        coleccion=col,
        bevel=0.005,
    )

    # Tablas de surf clavadas en la arena a la izquierda del primer plano
    for idx_sf, (sx_f, col_sf, rot_sf) in enumerate((
        (-3.15, mats["turquesa"], -16.0),
        (-3.55, mats["amarillo"], 12.0),
    )):
        crear_bloque(
            f"Tabla_Surf_{idx_sf}",
            dims=(0.38, 0.08, 1.65),
            ubicacion=(sx_f, -2.95, 0.78),
            material=col_sf,
            coleccion=col,
            bevel=0.08,
            rotacion=(math.radians(8.0), 0.0, math.radians(rot_sf)),
        )

    # ZONA PLANO MEDIO: Chiringuito a la izquierda + Sombrillas con tumbonas a la derecha
    _construir_chiringuito(x=-3.25, y=2.45, rot_z_deg=32.0, mats=mats, coleccion=col)

    _construir_sombrilla_y_tumbona("Sombrilla_1", 3.25, 1.45, mats["coral"], -22.0, mats, col)
    _construir_sombrilla_y_tumbona("Sombrilla_2", 5.45, 3.10, mats["azul_vivo"], -12.0, mats, col)
    _construir_sombrilla_y_tumbona("Sombrilla_3", 4.85, -1.35, mats["turquesa"], -35.0, mats, col)
    _construir_sombrilla_y_tumbona("Sombrilla_FG_Izq", -5.85, -2.25, mats["amarillo"], 25.0, mats, col)

    # Palmeras curvadas repartidas en flancos y paseo sur
    palmeras_cfg = [
        ("Palmera_Izq_1", -6.65, 3.90, 1.12, 18.0, -25.0),
        ("Palmera_Izq_2", -2.95, 4.45, 0.96, 15.0, 15.0),
        ("Palmera_Der_1", 3.65, 4.35, 1.08, -17.0, 20.0),
        ("Palmera_Der_2", 6.95, 2.20, 1.18, -20.0, -15.0),
        ("Palmera_Sur_Izq", -4.80, -9.20, 1.05, 16.0, 40.0),
        ("Palmera_Sur_Der", 4.80, -9.20, 1.08, -16.0, -40.0),
    ]
    for nom_p, px, py, esc_p, inc_p, rz_p in palmeras_cfg:
        _construir_palmera(nom_p, px, py, esc_p, inc_p, rz_p, mats, col)

    # ZONA FONDO: Muelle de madera en el mar, islote tropical, velero y nubes
    crear_bloque(
        "Muelle_Pasarela",
        dims=(1.65, 8.8, 0.14),
        ubicacion=(5.65, 9.2, 0.42),
        material=mats["madera_clara"],
        coleccion=col,
        bevel=0.02,
    )
    for idx_pm, ym_p in enumerate((5.4, 7.8, 10.2, 12.6)):
        for dx_m in (-0.72, 0.72):
            crear_cilindro_lowpoly(
                f"Muelle_Pilote_{idx_pm}_{dx_m}",
                radio_inf=0.10,
                radio_sup=0.10,
                alto=0.85,
                ubicacion=(5.65 + dx_m, ym_p, 0.25),
                material=mats["madera_oscura"],
                coleccion=col,
                segmentos=8,
            )

    # Islote lejano con palmera + velero colorido sobre el mar
    crear_cilindro_lowpoly(
        "Islote_Arena",
        radio_inf=3.4,
        radio_sup=2.2,
        alto=0.75,
        ubicacion=(-5.4, 21.5, 0.22),
        material=mats["paja_clara"],
        coleccion=col,
        segmentos=12,
        bevel=0.12,
    )
    _construir_palmera("Palmera_Islote", -5.4, 21.5, 0.92, 18.0, 10.0, mats, col)

    # Velero low-poly en el horizonte marino
    vx_b, vy_b = 1.85, 17.8
    crear_bloque(
        "Velero_Casco",
        dims=(2.25, 0.78, 0.38),
        ubicacion=(vx_b, vy_b, 0.14),
        material=mats["blanco"],
        coleccion=col,
        bevel=0.08,
    )
    crear_bloque(
        "Velero_Franja",
        dims=(2.28, 0.80, 0.10),
        ubicacion=(vx_b, vy_b, 0.24),
        material=mats["coral"],
        coleccion=col,
        bevel=0.02,
    )
    crear_cilindro_lowpoly(
        "Velero_Mastil",
        radio_inf=0.04,
        radio_sup=0.03,
        alto=2.45,
        ubicacion=(vx_b, vy_b, 1.45),
        material=mats["madera_oscura"],
        coleccion=col,
        segmentos=8,
    )
    crear_tejado_prisma(
        "Velero_Vela",
        ancho=1.45,
        fondo=0.08,
        alto=1.85,
        ubicacion=(vx_b + 0.12, vy_b, 0.65),
        material=mats["blanco"],
        coleccion=col,
    )

    for nom_n, nx, ny, nz, esc_n in [
        ("Playa_Nube_1", -3.2, 18.5, 6.2, 1.10),
        ("Playa_Nube_2", 1.8, 21.0, 7.2, 1.25),
        ("Playa_Nube_3", 5.2, 17.5, 5.9, 0.96),
    ]:
        crear_nube_lowpoly(nom_n, nx, ny, nz, escala=esc_n, coleccion=col, frame_fin=frame_fin)

    return {
        "modo_luz": "exterior",
        "objetos": {},
        "camaras": CAMARAS_PLAYA,
        "limites_camara": None,
    }

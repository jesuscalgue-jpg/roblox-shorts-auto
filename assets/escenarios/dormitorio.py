"""
dormitorio.py
Escenario interior 'dormitorio':
- Cama con cabecero de madera, colchón, edredón vivo y almohadas mullidas.
- Mesita de noche con lámpara cálida encendida (emisión + PointLight cálido).
- Armario de dos puertas con tiradores y moldura superior.
- Puerta interior con marco, paneles y pomo dorado.
- Ventana con cortinas y luz nocturna azul fría (contraste cálido/frío cinematográfico).
"""

import math
import bpy
from .constructores import (
    configurar_cielo_gradiente,
    construir_puerta_interior,
    construir_ventana_detallada,
    crear_bloque,
    crear_cilindro_lowpoly,
    crear_material_damero,
    crear_material_solido,
)

LIMITES_CAMARA_DORMITORIO = {
    "x": (-2.15, 2.35),
    "y_min": -6.85,
    "y_max": 2.05,
    "z_max": 3.75,
}

CAMARAS_DORMITORIO = {
    "plano_general": {
        "posicion": (0.15, -6.20, 2.02),
        "objetivo": (0.10, 0.85, 1.38),
        "lens": 25.0,
        "peso_enfoque": 0.35,
    },
    "entrada": {
        "posicion": (2.15, -0.55, 1.58),
        "objetivo": (-0.85, 1.15, 1.28),
        "lens": 28.0,
        "peso_enfoque": 0.45,
    },
    "cama": {
        "posicion": (1.45, -2.40, 1.52),
        "objetivo": (-1.35, 1.25, 1.05),
        "lens": 31.0,
        "peso_enfoque": 0.40,
    },
    "contraplano": {
        "posicion": (0.45, 1.65, 1.68),
        "objetivo": (0.15, -2.60, 1.32),
        "lens": 28.0,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (2.20, -4.85, 3.55),
        "objetivo": (-0.35, 0.85, 1.20),
        "lens": 25.5,
        "peso_enfoque": 0.35,
    },
    "lateral_bajo": {
        "posicion": (-1.95, -2.65, 0.84),
        "objetivo": (0.35, 0.85, 1.38),
        "lens": 29.5,
        "peso_enfoque": 0.50,
    },
}


def construir_escenario_dormitorio(frame_fin=72):
    col = bpy.data.collections.new("Escenario_Dormitorio")
    bpy.context.scene.collection.children.link(col)

    # Ambiente interior acogedor con contraste cálido interior / ventana azul nocturna
    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#FDBA74"),
            (0.50, "#FDE68A"),
            (1.00, "#BFDBFE"),
        ],
        z_min=-0.25,
        z_max=0.60,
        intensidad=0.92,
    )

    # Suelo de parquet cálido en z = 0.0
    mat_suelo = crear_material_damero(
        "mat_suelo_dormitorio",
        color_a="#C89666",
        color_b="#B07D4F",
        escala_xy=(0.75, 3.8, 1.0),
        roughness=0.48,
    )
    crear_bloque(
        "Dorm_Suelo",
        dims=(18.0, 18.0, 0.12),
        ubicacion=(0.1, 0.5, -0.06),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Alfombra mullida en el centro libre de la habitación
    mat_alf_ext = crear_material_solido("mat_dorm_alf_ext", "#4F46E5", roughness=0.84)
    mat_alf_int = crear_material_solido("mat_dorm_alf_int", "#818CF8", roughness=0.84)
    crear_bloque(
        "Dorm_Alfombra_Ext",
        dims=(2.30, 1.65, 0.012),
        ubicacion=(0.35, -0.35, 0.006),
        material=mat_alf_ext,
        coleccion=col,
        bevel=0.005,
    )
    crear_bloque(
        "Dorm_Alfombra_Int",
        dims=(1.95, 1.32, 0.014),
        ubicacion=(0.35, -0.35, 0.008),
        material=mat_alf_int,
        coleccion=col,
        bevel=0.005,
    )

    # Paredes acogedoras y techo
    mat_pared = crear_material_solido("mat_dorm_pared", "#FEF3C7", roughness=0.78)
    mat_pared_acento = crear_material_solido("mat_dorm_pared_acento", "#E0E7FF", roughness=0.76)
    mat_zocalo = crear_material_solido("mat_dorm_zocalo", "#8D5B3C", roughness=0.60)

    y_fondo = 2.55
    x_izq = -2.55
    x_der = 2.78
    z_techo = 4.20

    crear_bloque(
        "Dorm_Pared_Fondo",
        dims=(6.2, 0.24, 4.6),
        ubicacion=(0.10, y_fondo, 2.3),
        material=mat_pared_acento,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Dorm_Zocalo_Fondo",
        dims=(6.2, 0.28, 0.26),
        ubicacion=(0.10, y_fondo - 0.02, 0.13),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
    )

    for nom_p, xp, sx in (("Dorm_Pared_Izq", x_izq, 0.02), ("Dorm_Pared_Der", x_der, -0.02)):
        crear_bloque(
            nom_p,
            dims=(0.24, 11.0, 4.6),
            ubicacion=(xp, -1.8, 2.3),
            material=mat_pared,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"{nom_p}_Zocalo",
            dims=(0.28, 11.0, 0.26),
            ubicacion=(xp + sx, -1.8, 0.13),
            material=mat_zocalo,
            coleccion=col,
            bevel=0.012,
        )

    crear_bloque(
        "Dorm_Techo",
        dims=(6.4, 11.0, 0.18),
        ubicacion=(0.10, -1.8, z_techo + 0.09),
        material=mat_pared,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # 1. CAMA estilizada con cabecero, colchón, edredón coral y almohadas
    mat_madera_cama = crear_material_solido("mat_dorm_cama_mad", "#8D5B3C", roughness=0.52)
    mat_colchon = crear_material_solido("mat_dorm_colchon", "#F8FAFC", roughness=0.68)
    mat_edredon = crear_material_solido("mat_dorm_edredon", "#F43F5E", roughness=0.64)
    mat_embozo = crear_material_solido("mat_dorm_embozo", "#FFE4E6", roughness=0.66)
    mat_almohada = crear_material_solido("mat_dorm_almohada", "#FFFFFF", roughness=0.62)
    mat_cojin = crear_material_solido("mat_dorm_cojin", "#FACC15", roughness=0.58)

    bx, by = -1.50, 1.34
    crear_bloque(
        "Cama_Base",
        dims=(1.28, 1.98, 0.24),
        ubicacion=(bx, by, 0.28),
        material=mat_madera_cama,
        coleccion=col,
        bevel=0.028,
    )
    for idx_p, (dx_p, dy_p) in enumerate(((-0.56, -0.90), (0.56, -0.90), (-0.56, 0.90), (0.56, 0.90))):
        crear_bloque(
            f"Cama_Pata_{idx_p}",
            dims=(0.11, 0.11, 0.20),
            ubicacion=(bx + dx_p, by + dy_p, 0.10),
            material=mat_madera_cama,
            coleccion=col,
            bevel=0.018,
        )
    crear_bloque(
        "Cama_Cabecero",
        dims=(1.34, 0.12, 1.12),
        ubicacion=(bx, by + 0.97, 0.64),
        material=mat_madera_cama,
        coleccion=col,
        bevel=0.035,
    )
    crear_bloque(
        "Cama_Pie",
        dims=(1.32, 0.10, 0.56),
        ubicacion=(bx, by - 0.97, 0.34),
        material=mat_madera_cama,
        coleccion=col,
        bevel=0.028,
    )
    crear_bloque(
        "Cama_Colchon",
        dims=(1.20, 1.86, 0.22),
        ubicacion=(bx, by, 0.49),
        material=mat_colchon,
        coleccion=col,
        bevel=0.045,
    )
    crear_bloque(
        "Cama_Edredon",
        dims=(1.24, 1.32, 0.24),
        ubicacion=(bx, by - 0.24, 0.52),
        material=mat_edredon,
        coleccion=col,
        bevel=0.055,
    )
    crear_bloque(
        "Cama_Embozo",
        dims=(1.25, 0.26, 0.25),
        ubicacion=(bx, by + 0.36, 0.53),
        material=mat_embozo,
        coleccion=col,
        bevel=0.04,
    )
    for idx_alm, dx_a in enumerate((-0.30, 0.30)):
        crear_bloque(
            f"Cama_Almohada_{idx_alm}",
            dims=(0.50, 0.34, 0.14),
            ubicacion=(bx + dx_a, by + 0.68, 0.66),
            material=mat_almohada,
            coleccion=col,
            bevel=0.045,
            rotacion=(math.radians(-10.0), 0.0, 0.0),
        )
    crear_bloque(
        "Cama_Cojin",
        dims=(0.32, 0.24, 0.16),
        ubicacion=(bx, by + 0.46, 0.68),
        material=mat_cojin,
        coleccion=col,
        bevel=0.045,
        rotacion=(math.radians(-18.0), 0.0, 0.0),
    )

    # 2. MESITA DE NOCHE con lámpara cálida luminosa
    mat_mesita = crear_material_solido("mat_dorm_mesita", "#9A633E", roughness=0.52)
    mat_tirador = crear_material_solido("mat_dorm_tirador", "#FACC15", roughness=0.25, metallic=0.78)
    mat_base_lamp = crear_material_solido("mat_dorm_lamp_base", "#FB923C", roughness=0.35)
    mat_pantalla_lamp = crear_material_solido(
        "mat_dorm_lamp_pant",
        "#FEF3C7",
        roughness=0.25,
        emission_hex="#FBBF24",
        emission_strength=3.6,
    )

    mx, my = -0.50, 2.12
    crear_bloque(
        "Mesita_Cuerpo",
        dims=(0.54, 0.46, 0.56),
        ubicacion=(mx, my, 0.32),
        material=mat_mesita,
        coleccion=col,
        bevel=0.024,
    )
    for idx_caj, z_caj in enumerate((0.22, 0.44)):
        crear_bloque(
            f"Mesita_Cajon_{idx_caj}",
            dims=(0.44, 0.04, 0.17),
            ubicacion=(mx, my - 0.23, z_caj),
            material=mat_zocalo,
            coleccion=col,
            bevel=0.012,
        )
        crear_bloque(
            f"Mesita_Pomo_{idx_caj}",
            dims=(0.05, 0.04, 0.05),
            ubicacion=(mx, my - 0.26, z_caj),
            material=mat_tirador,
            coleccion=col,
            bevel=0.016,
        )

    # Lámpara de mesita cálida + PointLight cálida potente
    crear_cilindro_lowpoly(
        "Lampara_Mesita_Base",
        radio_inf=0.11,
        radio_sup=0.07,
        alto=0.16,
        ubicacion=(mx, my, 0.68),
        material=mat_base_lamp,
        coleccion=col,
        segmentos=12,
        bevel=0.015,
    )
    crear_cilindro_lowpoly(
        "Lampara_Mesita_Tallo",
        radio_inf=0.024,
        radio_sup=0.024,
        alto=0.18,
        ubicacion=(mx, my, 0.84),
        material=mat_tirador,
        coleccion=col,
        segmentos=10,
        bevel=0.005,
    )
    crear_cilindro_lowpoly(
        "Lampara_Mesita_Pantalla",
        radio_inf=0.18,
        radio_sup=0.11,
        alto=0.22,
        ubicacion=(mx, my, 1.00),
        material=mat_pantalla_lamp,
        coleccion=col,
        segmentos=14,
        bevel=0.016,
    )

    luz_lampara_data = bpy.data.lights.new(name="Luz_Lampara_Calida", type="POINT")
    luz_lampara_data.energy = 85.0
    luz_lampara_data.color = (1.0, 0.72, 0.36)
    luz_lampara_data.shadow_soft_size = 0.26
    luz_lampara_obj = bpy.data.objects.new("Luz_Lampara_Calida", luz_lampara_data)
    luz_lampara_obj.location = (mx, my - 0.12, 1.06)
    col.objects.link(luz_lampara_obj)

    # 3. VENTANA CON LUZ AZUL FRÍA (contraste nocturno cinematográfico)
    mat_marco_v = crear_material_solido("mat_dorm_vmarco", "#F8FAFC", roughness=0.40)
    mat_cristal_frio = crear_material_solido(
        "mat_dorm_vcristal_azul",
        "#38BDF8",
        roughness=0.08,
        emission_hex="#60A5FA",
        emission_strength=2.25,
    )
    mat_brillo_frio = crear_material_solido(
        "mat_dorm_vbrillo_azul",
        "#E0F2FE",
        roughness=0.05,
        emission_hex="#BAE6FD",
        emission_strength=2.8,
    )
    mat_cortina = crear_material_solido("mat_dorm_cortina", "#2563EB", roughness=0.72)

    vx, vz = 0.68, 1.82
    construir_ventana_detallada(
        prefijo="Dorm_Ventana_Azul",
        x=vx,
        y_frontal=y_fondo - 0.12,
        z=vz,
        ancho=1.20,
        alto=1.22,
        mat_marco=mat_marco_v,
        mat_cristal=mat_cristal_frio,
        mat_brillo=mat_brillo_frio,
        mat_alfeizar=mat_marco_v,
        coleccion=col,
        eje_pared="Y",
    )
    # Barra y cortinas laterales azules
    crear_bloque(
        "Dorm_Barra_Cortina",
        dims=(1.62, 0.05, 0.05),
        ubicacion=(vx, y_fondo - 0.20, vz + 0.72),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
    )
    for idx_ct, dx_ct in enumerate((-0.66, 0.66)):
        crear_bloque(
            f"Dorm_Cortina_{idx_ct}",
            dims=(0.24, 0.10, 1.46),
            ubicacion=(vx + dx_ct, y_fondo - 0.21, vz - 0.02),
            material=mat_cortina,
            coleccion=col,
            bevel=0.03,
        )

    # Haz de luz azul fría entrando por la ventana
    luz_ventana_data = bpy.data.lights.new(name="Luz_Ventana_Azul_Fria", type="AREA")
    luz_ventana_data.energy = 195.0
    luz_ventana_data.color = (0.34, 0.66, 1.0)
    luz_ventana_data.size = 1.35
    luz_ventana_data.use_shadow = True
    luz_ventana_obj = bpy.data.objects.new("Luz_Ventana_Azul_Fria", luz_ventana_data)
    luz_ventana_obj.location = (vx, y_fondo - 0.30, vz + 0.10)
    luz_ventana_obj.rotation_euler = (math.radians(-62.0), 0.0, math.radians(10.0))
    col.objects.link(luz_ventana_obj)

    # 4. ARMARIO de madera de dos puertas
    mat_armario = crear_material_solido("mat_dorm_armario", "#8C583A", roughness=0.52)
    mat_armario_puerta = crear_material_solido("mat_dorm_arm_puerta", "#A46B46", roughness=0.48)

    ax, ay = 2.08, 2.08
    crear_bloque(
        "Armario_Cuerpo",
        dims=(1.22, 0.56, 2.28),
        ubicacion=(ax, ay, 1.14),
        material=mat_armario,
        coleccion=col,
        bevel=0.028,
    )
    crear_bloque(
        "Armario_Cornisa",
        dims=(1.30, 0.62, 0.10),
        ubicacion=(ax, ay, 2.31),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.02,
    )
    for idx_ap, dx_ap in enumerate((-0.29, 0.29)):
        crear_bloque(
            f"Armario_Puerta_{idx_ap}",
            dims=(0.54, 0.05, 1.72),
            ubicacion=(ax + dx_ap, ay - 0.29, 1.34),
            material=mat_armario_puerta,
            coleccion=col,
            bevel=0.016,
        )
        sig = 1.0 if idx_ap == 0 else -1.0
        crear_bloque(
            f"Armario_Tirador_{idx_ap}",
            dims=(0.04, 0.05, 0.18),
            ubicacion=(ax + dx_ap + sig * 0.19, ay - 0.33, 1.30),
            material=mat_tirador,
            coleccion=col,
            bevel=0.012,
        )
    crear_bloque(
        "Armario_Cajon_Inf",
        dims=(1.12, 0.05, 0.34),
        ubicacion=(ax, ay - 0.29, 0.25),
        material=mat_armario_puerta,
        coleccion=col,
        bevel=0.016,
    )

    # 5. PUERTA en la pared lateral derecha (plenamente visible en el encuadre 9:16) + estante con libros
    construir_puerta_interior(
        prefijo="Dorm_Puerta",
        x=x_der - 0.12,
        y=0.35,
        coleccion=col,
        color_hoja="#B45309",
        color_marco="#FFFFFF",
        eje_pared="X",
        signo_interior=-1.0,
    )

    # Estante flotante sobre la cama con libros coloridos
    crear_bloque(
        "Dorm_Estante",
        dims=(1.05, 0.22, 0.05),
        ubicacion=(bx, y_fondo - 0.22, 1.88),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
    )
    for idx_lib, (dx_l, col_l, h_l) in enumerate((
        (-0.32, "#EF4444", 0.24),
        (-0.23, "#10B981", 0.27),
        (-0.14, "#F59E0B", 0.22),
        (0.24, "#38BDF8", 0.20),
    )):
        mat_l = crear_material_solido(f"mat_dorm_libro_{idx_lib}", col_l, roughness=0.45)
        crear_bloque(
            f"Dorm_Libro_{idx_lib}",
            dims=(0.07, 0.16, h_l),
            ubicacion=(bx + dx_l, y_fondo - 0.22, 1.905 + h_l * 0.5),
            material=mat_l,
            coleccion=col,
            bevel=0.010,
        )

    # Cierre sur con escritorio/póster (sombra=False para no bloquear luz principal y lucir en contraplano)
    y_sur = -7.25
    crear_bloque(
        "Dorm_Pared_Sur",
        dims=(6.2, 0.24, 4.6),
        ubicacion=(0.10, y_sur, 2.3),
        material=mat_pared,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Dorm_Zocalo_Sur",
        dims=(6.2, 0.28, 0.26),
        ubicacion=(0.10, y_sur + 0.02, 0.13),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
        sombra=False,
    )
    crear_bloque(
        "Dorm_Poster_Sur",
        dims=(1.35, 0.05, 0.95),
        ubicacion=(0.15, y_sur + 0.15, 1.95),
        material=mat_alf_ext,
        coleccion=col,
        bevel=0.015,
        sombra=False,
    )

    return {
        "modo_luz": "dormitorio",
        "objetos": {},
        "camaras": CAMARAS_DORMITORIO,
        "limites_camara": LIMITES_CAMARA_DORMITORIO,
    }

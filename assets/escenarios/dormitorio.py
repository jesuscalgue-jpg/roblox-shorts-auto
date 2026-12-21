"""
dormitorio.py
Escenario interior amplio 'dormitorio':
- Habitación juvenil muy espaciosa (11.2 m de ancho x 16.5 m de largo x 5.6 m de techo) con abundante aire
  alrededor de la cama y del centro para retroceder la cámara sin chocar con paredes.
- Cama con cabecero de madera, colchón, edredón vivo, almohadas y mesita con lámpara cálida.
- Zona de estudio lateral (escritorio, portátil, silla y estanterías con libros/cajas) y rincón de descanso con sofá,
  alfombras, lámparas de pie y de techo, cuadros/pósters en las paredes, plantas en maceta, mesa auxiliar y perchero.
- Ventanas con cortinas y luz nocturna azul fría (contraste cálido/frío cinematográfico).
"""

import math
import bpy
from ..props import crear_prop
from .constructores import (
    configurar_cielo_gradiente,
    construir_alfombra,
    construir_cuadro_pared,
    construir_estanteria_interior,
    construir_lampara_colgante,
    construir_lampara_pie,
    construir_mesa_auxiliar,
    construir_perchero_pie,
    construir_planta_maceta,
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

    # Dimensiones amplias: X de -5.40 a +5.80 (11.2m), Y de -11.60 a +4.90 (16.5m), Z techo = 5.60m
    x_izq, x_der = -5.40, 5.80
    y_sur, y_fondo = -11.60, 4.90
    z_techo = 5.60
    x_centro_sala = (x_izq + x_der) * 0.5  # 0.20
    y_centro_sala = (y_sur + y_fondo) * 0.5  # -3.35
    ancho_sala = x_der - x_izq + 0.40
    largo_sala = y_fondo - y_sur + 0.40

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
        dims=(26.0, 28.0, 0.12),
        ubicacion=(x_centro_sala, y_centro_sala, -0.06),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Alfombras decorativas amplias (centro de la habitación y rincón de lectura/sofá)
    construir_alfombra(
        "Dorm_Alfombra_Central",
        x=0.35,
        y=-0.65,
        ancho=3.40,
        largo=2.60,
        coleccion=col,
        color_borde="#4F46E5",
        color_centro="#818CF8",
    )
    construir_alfombra(
        "Dorm_Alfombra_Salon",
        x=-3.10,
        y=-6.20,
        ancho=2.60,
        largo=3.20,
        coleccion=col,
        color_borde="#FEF3C7",
        color_centro="#F43F5E",
    )

    # Paredes acogedoras y techo alto (5.60 m)
    mat_pared = crear_material_solido("mat_dorm_pared", "#FEF3C7", roughness=0.78)
    mat_pared_acento = crear_material_solido("mat_dorm_pared_acento", "#E0E7FF", roughness=0.76)
    mat_zocalo = crear_material_solido("mat_dorm_zocalo", "#8D5B3C", roughness=0.60)

    crear_bloque(
        "Dorm_Pared_Fondo",
        dims=(ancho_sala, 0.24, z_techo + 0.4),
        ubicacion=(x_centro_sala, y_fondo, (z_techo + 0.4) * 0.5),
        material=mat_pared_acento,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Dorm_Zocalo_Fondo",
        dims=(ancho_sala, 0.28, 0.30),
        ubicacion=(x_centro_sala, y_fondo - 0.02, 0.15),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
    )

    for nom_p, xp, sx in (("Dorm_Pared_Izq", x_izq, 0.02), ("Dorm_Pared_Der", x_der, -0.02)):
        crear_bloque(
            nom_p,
            dims=(0.24, largo_sala, z_techo + 0.4),
            ubicacion=(xp, y_centro_sala, (z_techo + 0.4) * 0.5),
            material=mat_pared,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"{nom_p}_Zocalo",
            dims=(0.28, largo_sala, 0.30),
            ubicacion=(xp + sx, y_centro_sala, 0.15),
            material=mat_zocalo,
            coleccion=col,
            bevel=0.012,
        )

    crear_bloque(
        "Dorm_Techo",
        dims=(ancho_sala + 0.2, largo_sala, 0.18),
        ubicacion=(x_centro_sala, y_centro_sala, z_techo + 0.09),
        material=mat_pared,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )

    # 1. CAMA estilizada con cabecero, colchón, edredón coral y almohadas (rodeada de amplio espacio)
    mat_madera_cama = crear_material_solido("mat_dorm_cama_mad", "#8D5B3C", roughness=0.52)
    mat_colchon = crear_material_solido("mat_dorm_colchon", "#F8FAFC", roughness=0.68)
    mat_edredon = crear_material_solido("mat_dorm_edredon", "#F43F5E", roughness=0.64)
    mat_embozo = crear_material_solido("mat_dorm_embozo", "#FFE4E6", roughness=0.66)
    mat_almohada = crear_material_solido("mat_dorm_almohada", "#FFFFFF", roughness=0.62)
    mat_cojin = crear_material_solido("mat_dorm_cojin", "#FACC15", roughness=0.58)

    bx, by = -1.65, 2.35
    crear_bloque(
        "Cama_Base",
        dims=(1.42, 2.12, 0.24),
        ubicacion=(bx, by, 0.28),
        material=mat_madera_cama,
        coleccion=col,
        bevel=0.028,
    )
    for idx_p, (dx_p, dy_p) in enumerate(((-0.62, -0.96), (0.62, -0.96), (-0.62, 0.96), (0.62, 0.96))):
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
        dims=(1.48, 0.12, 1.18),
        ubicacion=(bx, by + 1.04, 0.66),
        material=mat_madera_cama,
        coleccion=col,
        bevel=0.035,
    )
    crear_bloque(
        "Cama_Pie",
        dims=(1.46, 0.10, 0.56),
        ubicacion=(bx, by - 1.04, 0.34),
        material=mat_madera_cama,
        coleccion=col,
        bevel=0.028,
    )
    crear_bloque(
        "Cama_Colchon",
        dims=(1.34, 1.98, 0.22),
        ubicacion=(bx, by, 0.49),
        material=mat_colchon,
        coleccion=col,
        bevel=0.045,
    )
    crear_bloque(
        "Cama_Edredon",
        dims=(1.38, 1.40, 0.24),
        ubicacion=(bx, by - 0.26, 0.52),
        material=mat_edredon,
        coleccion=col,
        bevel=0.055,
    )
    crear_bloque(
        "Cama_Embozo",
        dims=(1.39, 0.28, 0.25),
        ubicacion=(bx, by + 0.40, 0.53),
        material=mat_embozo,
        coleccion=col,
        bevel=0.04,
    )
    for idx_alm, dx_a in enumerate((-0.34, 0.34)):
        crear_bloque(
            f"Cama_Almohada_{idx_alm}",
            dims=(0.54, 0.36, 0.14),
            ubicacion=(bx + dx_a, by + 0.74, 0.66),
            material=mat_almohada,
            coleccion=col,
            bevel=0.045,
            rotacion=(math.radians(-10.0), 0.0, 0.0),
        )
    crear_bloque(
        "Cama_Cojin",
        dims=(0.34, 0.24, 0.16),
        ubicacion=(bx, by + 0.50, 0.68),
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

    mx, my = -0.45, 3.10
    crear_bloque(
        "Mesita_Cuerpo",
        dims=(0.58, 0.48, 0.58),
        ubicacion=(mx, my, 0.33),
        material=mat_mesita,
        coleccion=col,
        bevel=0.024,
    )
    for idx_caj, z_caj in enumerate((0.22, 0.44)):
        crear_bloque(
            f"Mesita_Cajon_{idx_caj}",
            dims=(0.46, 0.04, 0.17),
            ubicacion=(mx, my - 0.24, z_caj),
            material=mat_zocalo,
            coleccion=col,
            bevel=0.012,
        )
        crear_bloque(
            f"Mesita_Pomo_{idx_caj}",
            dims=(0.05, 0.04, 0.05),
            ubicacion=(mx, my - 0.27, z_caj),
            material=mat_tirador,
            coleccion=col,
            bevel=0.016,
        )

    crear_cilindro_lowpoly(
        "Lampara_Mesita_Base",
        radio_inf=0.11,
        radio_sup=0.07,
        alto=0.16,
        ubicacion=(mx, my, 0.70),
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
        ubicacion=(mx, my, 0.86),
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
        ubicacion=(mx, my, 1.02),
        material=mat_pantalla_lamp,
        coleccion=col,
        segmentos=14,
        bevel=0.016,
    )

    luz_lampara_data = bpy.data.lights.new(name="Luz_Lampara_Calida", type="POINT")
    luz_lampara_data.energy = 95.0
    luz_lampara_data.color = (1.0, 0.72, 0.36)
    luz_lampara_data.shadow_soft_size = 0.28
    luz_lampara_obj = bpy.data.objects.new("Luz_Lampara_Calida", luz_lampara_data)
    luz_lampara_obj.location = (mx, my - 0.14, 1.12)
    col.objects.link(luz_lampara_obj)

    # 3. VENTANAS CON LUZ AZUL FRÍA (una principal al fondo y otra lateral izquierda)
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

    vx, vz = 0.95, 2.25
    construir_ventana_detallada(
        prefijo="Dorm_Ventana_Azul",
        x=vx,
        y_frontal=y_fondo - 0.12,
        z=vz,
        ancho=1.55,
        alto=1.50,
        mat_marco=mat_marco_v,
        mat_cristal=mat_cristal_frio,
        mat_brillo=mat_brillo_frio,
        mat_alfeizar=mat_marco_v,
        coleccion=col,
        eje_pared="Y",
    )
    crear_bloque(
        "Dorm_Barra_Cortina",
        dims=(2.02, 0.05, 0.05),
        ubicacion=(vx, y_fondo - 0.20, vz + 0.86),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
    )
    for idx_ct, dx_ct in enumerate((-0.86, 0.86)):
        crear_bloque(
            f"Dorm_Cortina_{idx_ct}",
            dims=(0.28, 0.12, 1.78),
            ubicacion=(vx + dx_ct, y_fondo - 0.21, vz - 0.02),
            material=mat_cortina,
            coleccion=col,
            bevel=0.03,
        )

    # Ventana lateral izquierda secundaria
    construir_ventana_detallada(
        prefijo="Dorm_Ventana_Lat_Izq",
        x=x_izq + 0.12,
        y_frontal=-2.40,
        z=2.25,
        ancho=1.45,
        alto=1.45,
        mat_marco=mat_marco_v,
        mat_cristal=mat_cristal_frio,
        mat_brillo=mat_brillo_frio,
        mat_alfeizar=mat_marco_v,
        coleccion=col,
        eje_pared="X",
        signo_interior=1.0,
    )

    luz_ventana_data = bpy.data.lights.new(name="Luz_Ventana_Azul_Fria", type="AREA")
    luz_ventana_data.energy = 230.0
    luz_ventana_data.color = (0.34, 0.66, 1.0)
    luz_ventana_data.size = 1.65
    luz_ventana_data.use_shadow = True
    luz_ventana_obj = bpy.data.objects.new("Luz_Ventana_Azul_Fria", luz_ventana_data)
    luz_ventana_obj.location = (vx, y_fondo - 0.34, vz + 0.15)
    luz_ventana_obj.rotation_euler = (math.radians(-62.0), 0.0, math.radians(10.0))
    col.objects.link(luz_ventana_obj)

    # 4. ARMARIO grande de madera de dos puertas al fondo-derecha
    mat_armario = crear_material_solido("mat_dorm_armario", "#8C583A", roughness=0.52)
    mat_armario_puerta = crear_material_solido("mat_dorm_arm_puerta", "#A46B46", roughness=0.48)

    ax, ay = 3.55, y_fondo - 0.48
    crear_bloque(
        "Armario_Cuerpo",
        dims=(1.48, 0.62, 2.48),
        ubicacion=(ax, ay, 1.24),
        material=mat_armario,
        coleccion=col,
        bevel=0.028,
    )
    crear_bloque(
        "Armario_Cornisa",
        dims=(1.58, 0.68, 0.10),
        ubicacion=(ax, ay, 2.52),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.02,
    )
    for idx_ap, dx_ap in enumerate((-0.35, 0.35)):
        crear_bloque(
            f"Armario_Puerta_{idx_ap}",
            dims=(0.66, 0.05, 1.88),
            ubicacion=(ax + dx_ap, ay - 0.32, 1.44),
            material=mat_armario_puerta,
            coleccion=col,
            bevel=0.016,
        )
        sig = 1.0 if idx_ap == 0 else -1.0
        crear_bloque(
            f"Armario_Tirador_{idx_ap}",
            dims=(0.04, 0.05, 0.20),
            ubicacion=(ax + dx_ap + sig * 0.23, ay - 0.36, 1.38),
            material=mat_tirador,
            coleccion=col,
            bevel=0.012,
        )
    crear_bloque(
        "Armario_Cajon_Inf",
        dims=(1.36, 0.05, 0.38),
        ubicacion=(ax, ay - 0.32, 0.26),
        material=mat_armario_puerta,
        coleccion=col,
        bevel=0.016,
    )

    # 5. PUERTA en la pared lateral derecha + DECORACIÓN RICA PARA PLANOS ABIERTOS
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

    # Estanterías altas con libros y cajas organizadoras (rot_z_deg=0 mira al interior -Y; 90 a +X; -90 a -X)
    construir_estanteria_interior(
        "Dorm_Estanteria_Fondo_Izq",
        x=-3.95,
        y=y_fondo - 0.34,
        coleccion=col,
        rot_z_deg=0.0,
        ancho=1.35,
        alto=2.20,
        color_madera="#8D5B3C",
        semilla=0,
    )
    construir_estanteria_interior(
        "Dorm_Estanteria_Der",
        x=x_der - 0.34,
        y=-5.60,
        coleccion=col,
        rot_z_deg=90.0,
        ancho=1.45,
        alto=2.20,
        color_madera="#8D5B3C",
        semilla=3,
    )

    # Escritorio juvenil en la pared derecha con props reutilizados (portátil, silla, mochila, trofeo)
    crear_bloque(
        "Dorm_Escritorio_Tablero",
        dims=(0.74, 1.75, 0.07),
        ubicacion=(x_der - 0.52, -2.55, 0.76),
        material=mat_mesita,
        coleccion=col,
        bevel=0.018,
    )
    crear_bloque(
        "Dorm_Escritorio_Cajonera",
        dims=(0.68, 0.52, 0.72),
        ubicacion=(x_der - 0.52, -3.12, 0.36),
        material=mat_armario,
        coleccion=col,
        bevel=0.018,
    )
    crear_bloque(
        "Dorm_Escritorio_PataNorte",
        dims=(0.68, 0.08, 0.72),
        ubicacion=(x_der - 0.52, -1.75, 0.36),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
    )
    crear_prop("portatil", coleccion=col, ubicacion=(x_der - 0.52, -2.45, 0.80), rotacion_z_deg=-90.0, escala=0.95, prefijo_nombre="Dorm_Prop_Portatil")
    crear_prop("silla", coleccion=col, ubicacion=(x_der - 1.25, -2.45, 0.0), rotacion_z_deg=72.0, escala=1.0, prefijo_nombre="Dorm_Prop_Silla")
    crear_prop("mochila", coleccion=col, ubicacion=(x_der - 0.60, -1.45, 0.0), rotacion_z_deg=-55.0, escala=0.95, color_hex="#EF4444", prefijo_nombre="Dorm_Prop_Mochila")
    crear_prop("trofeo", coleccion=col, ubicacion=(x_der - 0.48, -3.12, 0.80), rotacion_z_deg=-90.0, escala=0.85, prefijo_nombre="Dorm_Prop_Trofeo")

    # Rincón de lectura / descanso en el lateral izquierdo con sofá reutilizado, mesa auxiliar y pelota
    crear_prop("sofa", coleccion=col, ubicacion=(x_izq + 0.72, -6.20, 0.0), rotacion_z_deg=-90.0, escala=1.02, prefijo_nombre="Dorm_Prop_Sofa")
    construir_mesa_auxiliar("Dorm_Mesa_Aux_Izq", x=-3.35, y=-6.20, coleccion=col, rot_z_deg=90.0, color_madera="#9A633E")
    crear_prop("pelota", coleccion=col, ubicacion=(-4.15, 0.45, 0.0), escala=1.0, prefijo_nombre="Dorm_Prop_Pelota")

    # Perchero de pie, plantas en macetas y lámparas (colgante de techo + lámpara de pie)
    construir_perchero_pie("Dorm_Perchero", x=x_der - 0.65, y=2.10, coleccion=col, color_prenda="#2563EB")
    construir_lampara_colgante("Dorm_Lampara_Techo", x=0.20, y=-1.60, z_techo=z_techo, z_pantalla=4.05, color_pantalla="#6366F1", coleccion=col, con_luz=False)
    construir_lampara_pie("Dorm_Lampara_Pie_Izq", x=x_izq + 0.65, y=-4.45, coleccion=col, color_pantalla="#FDE68A")

    construir_planta_maceta("Dorm_Planta_1", x=-4.55, y=2.10, z_base=0.0, coleccion=col, escala=1.08, color_flor="#F43F5E")
    construir_planta_maceta("Dorm_Planta_2", x=4.85, y=-8.80, z_base=0.0, coleccion=col, escala=1.12, color_flor="#FACC15")
    construir_planta_maceta("Dorm_Planta_3", x=x_izq + 0.68, y=-8.15, z_base=0.0, coleccion=col, escala=1.04, color_flor="#EC4899")

    # Cuadros y pósters enmarcados en todas las paredes
    for idx_cp, (px_c, py_c, pz_c, w_c, h_c, eje_c, sig_c, col_f, col_a) in enumerate((
        (bx, y_fondo - 0.14, 2.55, 1.35, 0.92, "Y", 1.0, "#4F46E5", "#FACC15"),
        (x_izq + 0.14, 1.25, 2.35, 1.25, 0.95, "X", 1.0, "#F43F5E", "#FEF08A"),
        (x_izq + 0.14, -6.20, 2.45, 1.55, 1.05, "X", 1.0, "#0EA5E9", "#F97316"),
        (x_der - 0.14, -2.55, 2.38, 1.35, 0.90, "X", -1.0, "#10B981", "#FEF08A"),
    )):
        construir_cuadro_pared(
            f"Dorm_Cuadro_{idx_cp}",
            x=px_c,
            y=py_c,
            z=pz_c,
            ancho=w_c,
            alto=h_c,
            coleccion=col,
            eje_pared=eje_c,
            signo_interior=sig_c,
            color_marco="#8D5B3C",
            color_fondo=col_f,
            color_acento=col_a,
        )

    # Cierre sur alejado con pósters (sombra=False para no bloquear luz principal y lucir en contraplano)
    crear_bloque(
        "Dorm_Pared_Sur",
        dims=(ancho_sala, 0.24, z_techo + 0.4),
        ubicacion=(x_centro_sala, y_sur, (z_techo + 0.4) * 0.5),
        material=mat_pared,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Dorm_Zocalo_Sur",
        dims=(ancho_sala, 0.28, 0.30),
        ubicacion=(x_centro_sala, y_sur + 0.02, 0.15),
        material=mat_zocalo,
        coleccion=col,
        bevel=0.012,
        sombra=False,
    )
    for idx_ps, x_ps in enumerate((-1.85, 2.15)):
        construir_cuadro_pared(
            f"Dorm_Poster_Sur_{idx_ps}",
            x=x_ps,
            y=y_sur + 0.14,
            z=2.35,
            ancho=1.50,
            alto=1.05,
            coleccion=col,
            eje_pared="Y",
            signo_interior=-1.0,
            color_marco="#4F46E5",
            color_fondo="#38BDF8" if idx_ps == 0 else "#FB7185",
            color_acento="#FACC15",
            sombra=False,
        )

    return {
        "modo_luz": "dormitorio",
        "objetos": {},
        "camaras": CAMARAS_DORMITORIO,
        "limites_camara": LIMITES_CAMARA_DORMITORIO,
    }

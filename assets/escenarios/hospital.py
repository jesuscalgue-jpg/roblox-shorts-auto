"""
hospital.py
Escenario interior amplio 'hospital':
- Sala clínica muy espaciosa (12.6 m de ancho x 18.2 m de largo x 5.8 m de techo) con amplio margen
  alrededor de la camilla principal para planos abiertos 9:16 sin chocar con paredes.
- Camilla de hospital con ruedas, barandillas, gotero y monitor médico con curva ECG luminosa.
- Cortina divisoria plisada, segunda zona de consulta/espera con sofá, sillas, mesas auxiliares,
  estanterías clínicas con cajas y manuales, pósters/cuadros anatómicos, alfombras sanitarias,
  plantas en maceta, lámparas de techo/pie, perchero y puerta con cruz clínica.
"""

import math
import os
import bpy
from ..props import crear_prop
from .constructores import (
    configurar_cielo_gradiente,
    construir_alfombra,
    construir_cuadro_pared,
    construir_estanteria_interior,
    construir_lampara_pie,
    construir_mesa_auxiliar,
    construir_papelera_urbana,
    construir_perchero_pie,
    construir_planta_maceta,
    construir_puerta_interior,
    construir_ventana_detallada,
    crear_bloque,
    crear_cilindro_lowpoly,
    crear_material_damero,
    crear_material_solido,
    crear_texto_3d,
)

LIMITES_CAMARA_HOSPITAL = {
    "x": (-2.48, 2.55),
    "y_min": -7.05,
    "y_max": 2.25,
    "z_max": 3.80,
}

CAMARAS_HOSPITAL = {
    "plano_general": {
        "posicion": (0.0, -6.65, 2.12),
        "objetivo": (0.10, 1.10, 1.42),
        "lens": 26.0,
        "peso_enfoque": 0.35,
    },
    "entrada": {
        "posicion": (-1.85, 2.10, 1.66),
        "objetivo": (0.25, 0.35, 1.28),
        "lens": 28.0,
        "peso_enfoque": 0.45,
    },
    "camilla": {
        "posicion": (-1.65, -2.15, 1.54),
        "objetivo": (0.35, 1.48, 1.18),
        "lens": 32.0,
        "peso_enfoque": 0.40,
    },
    "contraplano": {
        "posicion": (-1.55, 2.05, 1.75),
        "objetivo": (0.15, -2.20, 1.32),
        "lens": 27.5,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (2.35, -5.25, 3.65),
        "objetivo": (-0.15, 1.05, 1.25),
        "lens": 25.5,
        "peso_enfoque": 0.35,
    },
    "lateral_bajo": {
        "posicion": (-2.30, -1.85, 0.86),
        "objetivo": (0.35, 1.25, 1.32),
        "lens": 29.5,
        "peso_enfoque": 0.50,
    },
}


def construir_escenario_hospital(frame_fin=72):
    col = bpy.data.collections.new("Escenario_Hospital")
    bpy.context.scene.collection.children.link(col)

    # Ambiente clínico limpio blanco-azulado suave
    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#BAE6FD"),
            (0.45, "#E0F2FE"),
            (1.00, "#FFFFFF"),
        ],
        z_min=-0.20,
        z_max=0.58,
        intensidad=1.06,
    )

    # Dimensiones muy amplias: X de -6.10 a +6.30 (12.4m), Y de -12.80 a +5.40 (18.2m), Z techo = 5.80m
    x_izq, x_der = -6.10, 6.30
    y_sur, y_fondo = -12.80, 5.40
    z_techo = 5.80
    x_centro_sala = (x_izq + x_der) * 0.5  # 0.10
    y_centro_sala = (y_sur + y_fondo) * 0.5  # -3.70
    ancho_sala = x_der - x_izq + 0.40
    largo_sala = y_fondo - y_sur + 0.40

    # Suelo sanitario brillante con franjas guía azules
    mat_suelo = crear_material_damero(
        "mat_hosp_suelo",
        color_a="#F8FAFC",
        color_b="#E2E8F0",
        escala_xy=(1.4, 1.4, 1.4),
        roughness=0.28,
    )
    crear_bloque(
        "Hosp_Suelo",
        dims=(28.0, 28.0, 0.12),
        ubicacion=(x_centro_sala, y_centro_sala, -0.06),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )
    mat_franja_guia = crear_material_solido("mat_hosp_guia", "#38BDF8", roughness=0.32)
    crear_bloque(
        "Hosp_Franja_Guia_H",
        dims=(11.6, 0.18, 0.008),
        ubicacion=(x_centro_sala, -1.05, 0.004),
        material=mat_franja_guia,
        coleccion=col,
        bevel=0.003,
    )
    crear_bloque(
        "Hosp_Franja_Guia_V",
        dims=(0.18, 11.2, 0.008),
        ubicacion=(-2.60, -4.20, 0.004),
        material=mat_franja_guia,
        coleccion=col,
        bevel=0.003,
    )

    # Alfombras higiénicas/zonas de espera acolchadas
    construir_alfombra(
        "Hosp_Alfombra_Espera",
        x=-4.10,
        y=-6.40,
        ancho=2.60,
        largo=3.40,
        coleccion=col,
        color_borde="#BAE6FD",
        color_centro="#0284C7",
    )
    construir_alfombra(
        "Hosp_Alfombra_Entrada",
        x=-2.60,
        y=3.95,
        ancho=2.10,
        largo=1.35,
        coleccion=col,
        color_borde="#E0F2FE",
        color_centro="#0EA5E9",
    )

    # Paredes clínicas blancas con zócalo celeste suave y techo alto (5.80 m)
    mat_pared_sup = crear_material_solido("mat_hosp_pared_sup", "#F8FAFC", roughness=0.62)
    mat_pared_inf = crear_material_solido("mat_hosp_pared_inf", "#BAE6FD", roughness=0.58)
    mat_banda = crear_material_solido("mat_hosp_banda", "#0284C7", roughness=0.45)

    crear_bloque(
        "Hosp_Pared_Fondo",
        dims=(ancho_sala, 0.24, z_techo + 0.4),
        ubicacion=(x_centro_sala, y_fondo, (z_techo + 0.4) * 0.5),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Hosp_Zocalo_Fondo",
        dims=(ancho_sala, 0.27, 1.15),
        ubicacion=(x_centro_sala, y_fondo - 0.015, 0.575),
        material=mat_pared_inf,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Hosp_Banda_Fondo",
        dims=(ancho_sala, 0.29, 0.07),
        ubicacion=(x_centro_sala, y_fondo - 0.025, 1.16),
        material=mat_banda,
        coleccion=col,
        bevel=0.008,
    )

    for nom_p, xp, sx in (("Hosp_Pared_Izq", x_izq, 0.02), ("Hosp_Pared_Der", x_der, -0.02)):
        crear_bloque(
            nom_p,
            dims=(0.24, largo_sala, z_techo + 0.4),
            ubicacion=(xp, y_centro_sala, (z_techo + 0.4) * 0.5),
            material=mat_pared_sup,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"{nom_p}_Inf",
            dims=(0.27, largo_sala, 1.15),
            ubicacion=(xp + sx, y_centro_sala, 0.575),
            material=mat_pared_inf,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"{nom_p}_Banda",
            dims=(0.29, largo_sala, 0.07),
            ubicacion=(xp + sx * 1.4, y_centro_sala, 1.16),
            material=mat_banda,
            coleccion=col,
            bevel=0.008,
        )

    crear_bloque(
        "Hosp_Techo",
        dims=(ancho_sala + 0.2, largo_sala, 0.18),
        ubicacion=(x_centro_sala, y_centro_sala, z_techo + 0.09),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )

    # Paneles de techo clínicos blanco-azulados luminosos (3x3) + luz cenital suave
    mat_panel_luz = crear_material_solido(
        "mat_hosp_led",
        "#E0F2FE",
        roughness=0.12,
        emission_hex="#E0F2FE",
        emission_strength=3.5,
    )
    idx_pl = 0
    for ly in (2.4, -3.2, -8.8):
        for lx in (-3.3, 0.1, 3.5):
            crear_bloque(
                f"Hosp_Panel_Techo_{idx_pl}",
                dims=(1.25, 0.65, 0.05),
                ubicacion=(lx, ly, z_techo - 0.02),
                material=mat_panel_luz,
                coleccion=col,
                bevel=0.01,
                sombra=False,
            )
            idx_pl += 1

    luz_clinica_data = bpy.data.lights.new(name="Luz_Clinica_Azulada", type="AREA")
    luz_clinica_data.energy = 225.0
    luz_clinica_data.color = (0.82, 0.93, 1.0)
    luz_clinica_data.size = 5.4
    luz_clinica_data.use_shadow = os.environ.get("GITHUB_ACTIONS") != "true"
    luz_clinica_obj = bpy.data.objects.new("Luz_Clinica_Azulada", luz_clinica_data)
    luz_clinica_obj.location = (0.2, 0.2, z_techo - 0.25)
    luz_clinica_obj.rotation_euler = (0.0, 0.0, 0.0)
    col.objects.link(luz_clinica_obj)

    # Ventanas clínicas luminosas en ambas paredes laterales
    mat_vmarco = crear_material_solido("mat_hosp_vmarco", "#FFFFFF", roughness=0.38)
    mat_vcristal = crear_material_solido(
        "mat_hosp_vcristal",
        "#BAE6FD",
        roughness=0.08,
        emission_hex="#E0F2FE",
        emission_strength=1.15,
    )
    for idx_vh, y_vh in enumerate((1.85, -3.20, -8.60)):
        construir_ventana_detallada(
            prefijo=f"Hosp_Ventana_Izq_{idx_vh}",
            x=x_izq + 0.12,
            y_frontal=y_vh,
            z=2.30,
            ancho=1.45,
            alto=1.50,
            mat_marco=mat_vmarco,
            mat_cristal=mat_vcristal,
            mat_brillo=mat_panel_luz,
            mat_alfeizar=mat_vmarco,
            coleccion=col,
            eje_pared="X",
            signo_interior=1.0,
        )

    # 1. CAMILLA / CAMA DE HOSPITAL con ruedas, barandillas y gotero (con enorme aire alrededor)
    mat_metal_cama = crear_material_solido("mat_hosp_metal", "#CBD5E1", roughness=0.30, metallic=0.72)
    mat_cabecero = crear_material_solido("mat_hosp_cabecero", "#0EA5E9", roughness=0.40)
    mat_sabana = crear_material_solido("mat_hosp_sabana", "#F8FAFC", roughness=0.60)
    mat_manta = crear_material_solido("mat_hosp_manta", "#38BDF8", roughness=0.58)
    mat_rueda = crear_material_solido("mat_hosp_rueda", "#334155", roughness=0.55)

    cx, cy = 0.35, 1.85
    crear_bloque(
        "Camilla_Bastidor",
        dims=(1.04, 1.96, 0.12),
        ubicacion=(cx, cy, 0.54),
        material=mat_metal_cama,
        coleccion=col,
        bevel=0.02,
    )
    for idx_pt, (dx, dy) in enumerate(((-0.44, -0.86), (0.44, -0.86), (-0.44, 0.86), (0.44, 0.86))):
        crear_cilindro_lowpoly(
            f"Camilla_Pata_{idx_pt}",
            radio_inf=0.032,
            radio_sup=0.032,
            alto=0.44,
            ubicacion=(cx + dx, cy + dy, 0.28),
            material=mat_metal_cama,
            coleccion=col,
            segmentos=10,
            bevel=0.005,
        )
        crear_cilindro_lowpoly(
            f"Camilla_Rueda_{idx_pt}",
            radio_inf=0.055,
            radio_sup=0.055,
            alto=0.04,
            ubicacion=(cx + dx, cy + dy, 0.055),
            material=mat_rueda,
            coleccion=col,
            segmentos=12,
            bevel=0.008,
            rotacion=(0.0, math.radians(90.0), 0.0),
        )

    crear_bloque(
        "Camilla_Cabecero",
        dims=(1.08, 0.08, 0.58),
        ubicacion=(cx, cy + 0.98, 0.82),
        material=mat_cabecero,
        coleccion=col,
        bevel=0.024,
    )
    crear_bloque(
        "Camilla_Piecero",
        dims=(1.08, 0.08, 0.42),
        ubicacion=(cx, cy - 0.98, 0.72),
        material=mat_cabecero,
        coleccion=col,
        bevel=0.024,
    )
    crear_bloque(
        "Camilla_Colchon",
        dims=(0.98, 1.88, 0.16),
        ubicacion=(cx, cy, 0.68),
        material=mat_sabana,
        coleccion=col,
        bevel=0.038,
    )
    crear_bloque(
        "Camilla_Manta",
        dims=(1.00, 1.24, 0.17),
        ubicacion=(cx, cy - 0.26, 0.70),
        material=mat_manta,
        coleccion=col,
        bevel=0.04,
    )
    crear_bloque(
        "Camilla_Almohada",
        dims=(0.68, 0.36, 0.12),
        ubicacion=(cx, cy + 0.68, 0.81),
        material=mat_sabana,
        coleccion=col,
        bevel=0.038,
        rotacion=(math.radians(-12.0), 0.0, 0.0),
    )
    for signo_b, dx_b in (("Izq", -0.52), ("Der", 0.52)):
        crear_bloque(
            f"Camilla_Barandilla_{signo_b}",
            dims=(0.035, 1.16, 0.04),
            ubicacion=(cx + dx_b, cy + 0.05, 0.92),
            material=mat_metal_cama,
            coleccion=col,
            bevel=0.010,
        )
        for idx_bar, dy_bar in enumerate((-0.44, 0.05, 0.54)):
            crear_cilindro_lowpoly(
                f"Camilla_PosteBar_{signo_b}_{idx_bar}",
                radio_inf=0.016,
                radio_sup=0.016,
                alto=0.34,
                ubicacion=(cx + dx_b, cy + dy_bar, 0.74),
                material=mat_metal_cama,
                coleccion=col,
                segmentos=8,
                bevel=0.003,
            )

    # Soporte de suero / gotero junto al cabecero
    gx, gy = cx + 0.74, cy + 0.75
    crear_cilindro_lowpoly(
        "Gotero_Base",
        radio_inf=0.16,
        radio_sup=0.05,
        alto=0.08,
        ubicacion=(gx, gy, 0.04),
        material=mat_metal_cama,
        coleccion=col,
        segmentos=10,
        bevel=0.01,
    )
    crear_cilindro_lowpoly(
        "Gotero_Mastil",
        radio_inf=0.018,
        radio_sup=0.016,
        alto=1.82,
        ubicacion=(gx, gy, 0.96),
        material=mat_metal_cama,
        coleccion=col,
        segmentos=8,
        bevel=0.003,
    )
    mat_bolsa_suero = crear_material_solido(
        "mat_hosp_suero",
        "#7DD3FC",
        roughness=0.12,
        emission_hex="#BAE6FD",
        emission_strength=0.65,
    )
    crear_bloque(
        "Gotero_Bolsa",
        dims=(0.12, 0.05, 0.22),
        ubicacion=(gx - 0.08, gy, 1.72),
        material=mat_bolsa_suero,
        coleccion=col,
        bevel=0.02,
    )

    # 2. MONITOR CON PANTALLA BRILLANTE y trazado de constantes vitales
    mat_mon_carcasa = crear_material_solido("mat_hosp_mon_carc", "#E2E8F0", roughness=0.35)
    mat_mon_pantalla = crear_material_solido("mat_hosp_mon_scr", "#0F172A", roughness=0.15)
    mat_ecg_verde = crear_material_solido(
        "mat_hosp_ecg_v",
        "#4ADE80",
        roughness=0.10,
        emission_hex="#22C55E",
        emission_strength=4.5,
    )
    mat_ecg_cian = crear_material_solido(
        "mat_hosp_ecg_c",
        "#38BDF8",
        roughness=0.10,
        emission_hex="#38BDF8",
        emission_strength=4.0,
    )

    mx, my = 1.48, 2.05
    crear_bloque(
        "Monitor_Mesa",
        dims=(0.52, 0.44, 1.12),
        ubicacion=(mx, my, 0.56),
        material=mat_mon_carcasa,
        coleccion=col,
        bevel=0.022,
    )
    crear_bloque(
        "Monitor_Cuerpo",
        dims=(0.54, 0.14, 0.42),
        ubicacion=(mx, my, 1.38),
        material=mat_mon_carcasa,
        coleccion=col,
        bevel=0.022,
        rotacion=(0.0, 0.0, math.radians(-14.0)),
    )
    crear_bloque(
        "Monitor_Pantalla",
        dims=(0.46, 0.03, 0.33),
        ubicacion=(mx - 0.015, my - 0.065, 1.38),
        material=mat_mon_pantalla,
        coleccion=col,
        bevel=0.008,
        rotacion=(0.0, 0.0, math.radians(-14.0)),
    )
    tramos_ecg = [
        (-0.13, 0.04, 0.10, 0.020, 0.0),
        (-0.04, 0.07, 0.07, 0.022, 58.0),
        (0.01, 0.04, 0.11, 0.022, -62.0),
        (0.08, 0.05, 0.12, 0.020, 12.0),
    ]
    for idx_e, (dx_e, dz_e, largo_e, alto_e, ang_e) in enumerate(tramos_ecg):
        crear_bloque(
            f"Monitor_ECG_{idx_e}",
            dims=(largo_e, 0.018, alto_e),
            ubicacion=(mx + dx_e - 0.02, my - 0.082 + dx_e * 0.24, 1.38 + dz_e),
            material=mat_ecg_verde,
            coleccion=col,
            bevel=0.004,
            rotacion=(0.0, math.radians(ang_e), math.radians(-14.0)),
        )
    crear_bloque(
        "Monitor_Linea_Inf",
        dims=(0.34, 0.018, 0.022),
        ubicacion=(mx - 0.02, my - 0.082, 1.30),
        material=mat_ecg_cian,
        coleccion=col,
        bevel=0.004,
        rotacion=(0.0, 0.0, math.radians(-14.0)),
    )

    # 3. CORTINA DIVISORIA clínica colgando de riel superior (separada a la derecha para dar amplitud)
    mat_cortina = crear_material_solido("mat_hosp_cortina", "#99F6E4", roughness=0.68)
    mat_cortina_b = crear_material_solido("mat_hosp_cortina_b", "#5EEAD4", roughness=0.68)

    x_cort = 2.65
    crear_bloque(
        "Cortina_Riel_Techo",
        dims=(0.05, 2.35, 0.05),
        ubicacion=(x_cort, 2.00, 3.05),
        material=mat_metal_cama,
        coleccion=col,
        bevel=0.01,
    )
    for idx_s, ys in enumerate((0.90, 3.10)):
        crear_cilindro_lowpoly(
            f"Cortina_Tirante_{idx_s}",
            radio_inf=0.015,
            radio_sup=0.015,
            alto=z_techo - 3.05,
            ubicacion=(x_cort, ys, (z_techo + 3.05) * 0.5),
            material=mat_metal_cama,
            coleccion=col,
            segmentos=8,
            bevel=0.002,
        )
    for idx_plg in range(10):
        yp = 0.95 + idx_plg * 0.22
        dx_onda = 0.035 if idx_plg % 2 == 0 else -0.035
        mat_c = mat_cortina if idx_plg % 2 == 0 else mat_cortina_b
        crear_bloque(
            f"Cortina_Pliegue_{idx_plg}",
            dims=(0.08, 0.24, 2.55),
            ubicacion=(x_cort + dx_onda, yp, 1.70),
            material=mat_c,
            coleccion=col,
            bevel=0.022,
            rotacion=(0.0, 0.0, math.radians(18.0 if idx_plg % 2 == 0 else -18.0)),
        )

    # 4. SILLA DE ACOMPAÑANTE acolchada junto a la camilla
    mat_silla = crear_material_solido("mat_hosp_silla", "#0284C7", roughness=0.48)
    sx, sy = -0.82, 1.88
    raiz_silla = bpy.data.objects.new("Silla_Acompanante_Root", None)
    raiz_silla.location = (sx, sy, 0.0)
    raiz_silla.rotation_euler = (0.0, 0.0, math.radians(24.0))
    col.objects.link(raiz_silla)

    crear_bloque(
        "Silla_Asiento",
        dims=(0.54, 0.50, 0.10),
        ubicacion=(0.0, 0.0, 0.45),
        material=mat_silla,
        coleccion=col,
        bevel=0.025,
        padre=raiz_silla,
    )
    crear_bloque(
        "Silla_Respaldo",
        dims=(0.54, 0.10, 0.52),
        ubicacion=(0.0, 0.21, 0.74),
        material=mat_silla,
        coleccion=col,
        bevel=0.025,
        rotacion=(math.radians(-8.0), 0.0, 0.0),
        padre=raiz_silla,
    )
    for idx_ps, (dx, dy) in enumerate(((-0.22, -0.20), (0.22, -0.20), (-0.22, 0.20), (0.22, 0.20))):
        crear_cilindro_lowpoly(
            f"Silla_Pata_{idx_ps}",
            radio_inf=0.022,
            radio_sup=0.022,
            alto=0.44,
            ubicacion=(dx, dy, 0.22),
            material=mat_metal_cama,
            coleccion=col,
            segmentos=8,
            bevel=0.004,
            padre=raiz_silla,
        )

    # 5. PUERTA CON CARTEL y emblema de cruz sanitaria
    px_puerta = -2.60
    construir_puerta_interior(
        prefijo="Hosp_Puerta",
        x=px_puerta,
        y=y_fondo - 0.12,
        coleccion=col,
        color_hoja="#7DD3FC",
        color_marco="#FFFFFF",
        eje_pared="Y",
        signo_interior=1.0,
        con_mirilla_cristal=True,
    )

    mat_cartel_placa = crear_material_solido("mat_hosp_cartel_bg", "#FFFFFF", roughness=0.30)
    mat_cruz = crear_material_solido(
        "mat_hosp_cruz",
        "#EF4444",
        roughness=0.28,
        emission_hex="#EF4444",
        emission_strength=0.45,
    )
    mat_txt_cartel = crear_material_solido("mat_hosp_txt", "#0369A1", roughness=0.35)

    crear_bloque(
        "Hosp_Cartel_Placa",
        dims=(1.42, 0.06, 0.36),
        ubicacion=(px_puerta, y_fondo - 0.15, 2.60),
        material=mat_cartel_placa,
        coleccion=col,
        bevel=0.014,
    )
    crear_bloque(
        "Hosp_Cruz_H",
        dims=(0.18, 0.03, 0.06),
        ubicacion=(px_puerta - 0.48, y_fondo - 0.185, 2.60),
        material=mat_cruz,
        coleccion=col,
        bevel=0.006,
    )
    crear_bloque(
        "Hosp_Cruz_V",
        dims=(0.06, 0.03, 0.18),
        ubicacion=(px_puerta - 0.48, y_fondo - 0.185, 2.60),
        material=mat_cruz,
        coleccion=col,
        bevel=0.006,
    )
    crear_texto_3d(
        "Hosp_Cartel_Texto",
        "HOSPITAL",
        tamano=0.18,
        ubicacion=(px_puerta + 0.12, y_fondo - 0.188, 2.60),
        material=mat_txt_cartel,
        coleccion=col,
        extrude=0.016,
        bevel_depth=0.004,
    )

    # 6. DECORACIÓN Y MOBILIARIO MÉDICO ADICIONAL PARA VESTIR LA GRAN SALA
    # Escritorio de consulta médica en el ala derecha con portátil y silla reutilizados
    crear_bloque(
        "Hosp_Mesa_Consulta",
        dims=(1.65, 0.78, 0.76),
        ubicacion=(4.45, -1.85, 0.38),
        material=mat_vmarco,
        coleccion=col,
        bevel=0.024,
    )
    crear_prop("portatil", coleccion=col, ubicacion=(4.35, -1.80, 0.76), rotacion_z_deg=20.0, escala=0.95, prefijo_nombre="Hosp_Prop_Portatil")
    crear_prop("silla", coleccion=col, ubicacion=(4.45, -1.00, 0.0), rotacion_z_deg=180.0, escala=1.0, prefijo_nombre="Hosp_Prop_SillaDoc")

    # Zona de espera en el lateral izquierdo con sofá reutilizado, mesa auxiliar y lámpara de pie
    crear_prop("sofa", coleccion=col, ubicacion=(x_izq + 0.78, -6.40, 0.0), rotacion_z_deg=-90.0, escala=1.04, prefijo_nombre="Hosp_Prop_SofaEspera")
    construir_mesa_auxiliar("Hosp_Mesa_Aux_Espera", x=-4.05, y=-6.40, coleccion=col, rot_z_deg=90.0, color_madera="#CBD5E1")
    construir_mesa_auxiliar("Hosp_Mesa_Aux_Instrumental", x=4.65, y=3.10, coleccion=col, rot_z_deg=0.0, color_madera="#CBD5E1")
    crear_prop("linterna", coleccion=col, ubicacion=(4.55, 3.10, 0.75), rotacion_z_deg=35.0, escala=0.95, prefijo_nombre="Hosp_Prop_Linterna")

    # Estanterías clínicas con historiales, libros y cajas de suministros
    construir_estanteria_interior("Hosp_Estanteria_Fondo_Der", x=4.35, y=y_fondo - 0.36, coleccion=col, rot_z_deg=0.0, ancho=1.55, alto=2.22, color_madera="#E2E8F0", semilla=2)
    construir_estanteria_interior("Hosp_Estanteria_Lat_Der", x=x_der - 0.36, y=-6.40, coleccion=col, rot_z_deg=90.0, ancho=1.55, alto=2.22, color_madera="#E2E8F0", semilla=5)

    # Perchero para batas, papelera sanitaria, lámparas de pie y plantas en maceta
    construir_perchero_pie("Hosp_Perchero_Bata", x=-4.85, y=4.15, coleccion=col, color_madera="#94A3B8", color_prenda="#38BDF8")
    construir_papelera_urbana("Hosp_Papelera_1", x=2.25, y=4.35, coleccion=col, color_cuerpo="#0284C7")
    construir_lampara_pie("Hosp_Lampara_Pie_1", x=x_izq + 0.70, y=-4.40, coleccion=col, color_pantalla="#E0F2FE")
    construir_lampara_pie("Hosp_Lampara_Pie_2", x=x_der - 0.75, y=-9.80, coleccion=col, color_pantalla="#E0F2FE")

    construir_planta_maceta("Hosp_Planta_1", x=-5.15, y=0.35, z_base=0.0, coleccion=col, escala=1.10, color_flor="#38BDF8")
    construir_planta_maceta("Hosp_Planta_2", x=5.35, y=0.65, z_base=0.0, coleccion=col, escala=1.12, color_flor="#F43F5E")
    construir_planta_maceta("Hosp_Planta_3", x=-5.15, y=-11.20, z_base=0.0, coleccion=col, escala=1.15, color_flor="#FACC15")

    # Cuadros y pósters sanitarios enmarcados en las paredes
    for idx_ch, (xh_c, yh_c, zh_c, eje_h, sig_h, cf_h, ca_h) in enumerate((
        (0.35, y_fondo - 0.14, 2.75, "Y", 1.0, "#0284C7", "#BAE6FD"),
        (x_der - 0.14, 1.45, 2.45, "X", -1.0, "#14B8A6", "#F8FAFC"),
        (x_der - 0.14, -3.55, 2.45, "X", -1.0, "#38BDF8", "#FEF08A"),
        (x_izq + 0.14, -5.90, 2.45, "X", 1.0, "#0EA5E9", "#FFFFFF"),
    )):
        construir_cuadro_pared(
            f"Hosp_Poster_{idx_ch}",
            x=xh_c,
            y=yh_c,
            z=zh_c,
            ancho=1.45,
            alto=1.00,
            coleccion=col,
            eje_pared=eje_h,
            signo_interior=sig_h,
            color_marco="#94A3B8",
            color_fondo=cf_h,
            color_acento=ca_h,
        )

    # Cierre clínico sur alejado (sombra=False) para que los planos en contraplano tengan pared decorada
    crear_bloque(
        "Hosp_Pared_Sur",
        dims=(ancho_sala, 0.24, z_techo + 0.4),
        ubicacion=(x_centro_sala, y_sur, (z_techo + 0.4) * 0.5),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Hosp_Zocalo_Sur",
        dims=(ancho_sala, 0.27, 1.15),
        ubicacion=(x_centro_sala, y_sur + 0.015, 0.575),
        material=mat_pared_inf,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Hosp_Banda_Sur",
        dims=(ancho_sala, 0.29, 0.07),
        ubicacion=(x_centro_sala, y_sur + 0.025, 1.16),
        material=mat_banda,
        coleccion=col,
        bevel=0.008,
        sombra=False,
    )
    for idx_ps, x_ps in enumerate((-2.85, 3.05)):
        construir_cuadro_pared(
            f"Hosp_Poster_Sur_{idx_ps}",
            x=x_ps,
            y=y_sur + 0.14,
            z=2.40,
            ancho=1.55,
            alto=1.05,
            coleccion=col,
            eje_pared="Y",
            signo_interior=-1.0,
            color_marco="#94A3B8",
            color_fondo="#0284C7" if idx_ps == 0 else "#14B8A6",
            color_acento="#FFFFFF",
            sombra=False,
        )

    return {
        "modo_luz": "hospital",
        "objetos": {},
        "camaras": CAMARAS_HOSPITAL,
        "limites_camara": LIMITES_CAMARA_HOSPITAL,
    }

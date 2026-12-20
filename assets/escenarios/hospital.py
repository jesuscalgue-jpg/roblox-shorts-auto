"""
hospital.py
Escenario interior 'hospital':
- Habitación/sala clínica con camilla de hospital con ruedas, barandillas y gotero.
- Monitor médico con pantalla brillante y curva ECG luminosa.
- Cortina divisoria plisada colgando de riel metálico superior.
- Silla de acompañante acolchada.
- Puerta sanitaria con ventanilla y cartel 3D con cruz clínica.
- Iluminación blanca/azulada suave y limpia.
"""

import math
import bpy
from .constructores import (
    configurar_cielo_gradiente,
    construir_puerta_interior,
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

    # Suelo sanitario brillante con franja guía azul
    mat_suelo = crear_material_damero(
        "mat_hosp_suelo",
        color_a="#F8FAFC",
        color_b="#E2E8F0",
        escala_xy=(1.4, 1.4, 1.4),
        roughness=0.28,
    )
    crear_bloque(
        "Hosp_Suelo",
        dims=(18.0, 18.0, 0.12),
        ubicacion=(0.0, 0.5, -0.06),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )
    mat_franja_guia = crear_material_solido("mat_hosp_guia", "#38BDF8", roughness=0.32)
    crear_bloque(
        "Hosp_Franja_Guia",
        dims=(5.8, 0.18, 0.008),
        ubicacion=(0.05, -0.55, 0.004),
        material=mat_franja_guia,
        coleccion=col,
        bevel=0.003,
    )

    # Paredes clínicas blancas con zócalo celeste suave
    mat_pared_sup = crear_material_solido("mat_hosp_pared_sup", "#F8FAFC", roughness=0.62)
    mat_pared_inf = crear_material_solido("mat_hosp_pared_inf", "#BAE6FD", roughness=0.58)
    mat_banda = crear_material_solido("mat_hosp_banda", "#0284C7", roughness=0.45)

    y_fondo = 2.75
    x_izq = -2.92
    x_der = 3.05
    z_techo = 4.25

    crear_bloque(
        "Hosp_Pared_Fondo",
        dims=(6.5, 0.24, 4.6),
        ubicacion=(0.06, y_fondo, 2.3),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Hosp_Zocalo_Fondo",
        dims=(6.5, 0.27, 1.05),
        ubicacion=(0.06, y_fondo - 0.015, 0.525),
        material=mat_pared_inf,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Hosp_Banda_Fondo",
        dims=(6.5, 0.29, 0.07),
        ubicacion=(0.06, y_fondo - 0.025, 1.06),
        material=mat_banda,
        coleccion=col,
        bevel=0.008,
    )

    for nom_p, xp, sx in (("Hosp_Pared_Izq", x_izq, 0.02), ("Hosp_Pared_Der", x_der, -0.02)):
        crear_bloque(
            nom_p,
            dims=(0.24, 11.5, 4.6),
            ubicacion=(xp, -1.8, 2.3),
            material=mat_pared_sup,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"{nom_p}_Inf",
            dims=(0.27, 11.5, 1.05),
            ubicacion=(xp + sx, -1.8, 0.525),
            material=mat_pared_inf,
            coleccion=col,
            bevel=0.01,
        )

    crear_bloque(
        "Hosp_Techo",
        dims=(6.7, 11.5, 0.18),
        ubicacion=(0.06, -1.8, z_techo + 0.09),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Paneles de techo clínicos blanco-azulados luminosos + luz cenital suave
    mat_panel_luz = crear_material_solido(
        "mat_hosp_led",
        "#E0F2FE",
        roughness=0.12,
        emission_hex="#E0F2FE",
        emission_strength=3.5,
    )
    for idx_pl, (lx, ly) in enumerate(((-0.95, 1.15), (1.05, 1.15), (-0.95, -0.85), (1.05, -0.85))):
        crear_bloque(
            f"Hosp_Panel_Techo_{idx_pl}",
            dims=(0.95, 0.55, 0.05),
            ubicacion=(lx, ly, z_techo - 0.02),
            material=mat_panel_luz,
            coleccion=col,
            bevel=0.01,
        )

    luz_clinica_data = bpy.data.lights.new(name="Luz_Clinica_Azulada", type="AREA")
    luz_clinica_data.energy = 165.0
    luz_clinica_data.color = (0.82, 0.93, 1.0)
    luz_clinica_data.size = 3.6
    luz_clinica_data.use_shadow = True
    luz_clinica_obj = bpy.data.objects.new("Luz_Clinica_Azulada", luz_clinica_data)
    luz_clinica_obj.location = (0.2, 0.4, z_techo - 0.18)
    luz_clinica_obj.rotation_euler = (0.0, 0.0, 0.0)
    col.objects.link(luz_clinica_obj)

    # 1. CAMILLA / CAMA DE HOSPITAL con ruedas, barandillas y gotero
    mat_metal_cama = crear_material_solido("mat_hosp_metal", "#CBD5E1", roughness=0.30, metallic=0.72)
    mat_cabecero = crear_material_solido("mat_hosp_cabecero", "#0EA5E9", roughness=0.40)
    mat_sabana = crear_material_solido("mat_hosp_sabana", "#F8FAFC", roughness=0.60)
    mat_manta = crear_material_solido("mat_hosp_manta", "#38BDF8", roughness=0.58)
    mat_rueda = crear_material_solido("mat_hosp_rueda", "#334155", roughness=0.55)

    cx, cy = 0.25, 1.48
    crear_bloque(
        "Camilla_Bastidor",
        dims=(0.98, 1.88, 0.12),
        ubicacion=(cx, cy, 0.54),
        material=mat_metal_cama,
        coleccion=col,
        bevel=0.02,
    )
    for idx_pt, (dx, dy) in enumerate(((-0.42, -0.82), (0.42, -0.82), (-0.42, 0.82), (0.42, 0.82))):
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
        dims=(1.02, 0.08, 0.56),
        ubicacion=(cx, cy + 0.94, 0.82),
        material=mat_cabecero,
        coleccion=col,
        bevel=0.024,
    )
    crear_bloque(
        "Camilla_Piecero",
        dims=(1.02, 0.08, 0.40),
        ubicacion=(cx, cy - 0.94, 0.72),
        material=mat_cabecero,
        coleccion=col,
        bevel=0.024,
    )
    crear_bloque(
        "Camilla_Colchon",
        dims=(0.92, 1.80, 0.16),
        ubicacion=(cx, cy, 0.68),
        material=mat_sabana,
        coleccion=col,
        bevel=0.038,
    )
    crear_bloque(
        "Camilla_Manta",
        dims=(0.95, 1.18, 0.17),
        ubicacion=(cx, cy - 0.24, 0.70),
        material=mat_manta,
        coleccion=col,
        bevel=0.04,
    )
    crear_bloque(
        "Camilla_Almohada",
        dims=(0.64, 0.34, 0.12),
        ubicacion=(cx, cy + 0.64, 0.81),
        material=mat_sabana,
        coleccion=col,
        bevel=0.038,
        rotacion=(math.radians(-12.0), 0.0, 0.0),
    )
    # Barandillas laterales metálicas
    for signo_b, dx_b in (("Izq", -0.49), ("Der", 0.49)):
        crear_bloque(
            f"Camilla_Barandilla_{signo_b}",
            dims=(0.035, 1.12, 0.04),
            ubicacion=(cx + dx_b, cy + 0.05, 0.92),
            material=mat_metal_cama,
            coleccion=col,
            bevel=0.010,
        )
        for idx_bar, dy_bar in enumerate((-0.42, 0.05, 0.52)):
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
    gx, gy = cx + 0.68, cy + 0.72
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

    mx, my = 1.24, 1.66
    crear_bloque(
        "Monitor_Mesa",
        dims=(0.50, 0.42, 1.12),
        ubicacion=(mx, my, 0.56),
        material=mat_mon_carcasa,
        coleccion=col,
        bevel=0.022,
    )
    crear_bloque(
        "Monitor_Cuerpo",
        dims=(0.52, 0.14, 0.40),
        ubicacion=(mx, my, 1.38),
        material=mat_mon_carcasa,
        coleccion=col,
        bevel=0.022,
        rotacion=(0.0, 0.0, math.radians(-14.0)),
    )
    crear_bloque(
        "Monitor_Pantalla",
        dims=(0.45, 0.03, 0.32),
        ubicacion=(mx - 0.015, my - 0.065, 1.38),
        material=mat_mon_pantalla,
        coleccion=col,
        bevel=0.008,
        rotacion=(0.0, 0.0, math.radians(-14.0)),
    )
    # Picos luminosos de la onda ECG sobre la pantalla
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

    # 3. CORTINA DIVISORIA clínica colgando de riel superior
    mat_cortina = crear_material_solido("mat_hosp_cortina", "#99F6E4", roughness=0.68)
    mat_cortina_b = crear_material_solido("mat_hosp_cortina_b", "#5EEAD4", roughness=0.68)

    crear_bloque(
        "Cortina_Riel_Techo",
        dims=(0.05, 1.95, 0.05),
        ubicacion=(1.94, 1.35, 2.75),
        material=mat_metal_cama,
        coleccion=col,
        bevel=0.01,
    )
    for idx_s, ys in enumerate((0.45, 2.25)):
        crear_cilindro_lowpoly(
            f"Cortina_Tirante_{idx_s}",
            radio_inf=0.015,
            radio_sup=0.015,
            alto=1.50,
            ubicacion=(1.94, ys, 3.50),
            material=mat_metal_cama,
            coleccion=col,
            segmentos=8,
            bevel=0.002,
        )
    for idx_plg in range(9):
        yp = 0.55 + idx_plg * 0.19
        dx_onda = 0.035 if idx_plg % 2 == 0 else -0.035
        mat_c = mat_cortina if idx_plg % 2 == 0 else mat_cortina_b
        crear_bloque(
            f"Cortina_Pliegue_{idx_plg}",
            dims=(0.08, 0.21, 2.28),
            ubicacion=(1.94 + dx_onda, yp, 1.56),
            material=mat_c,
            coleccion=col,
            bevel=0.022,
            rotacion=(0.0, 0.0, math.radians(18.0 if idx_plg % 2 == 0 else -18.0)),
        )

    # 4. SILLA DE ACOMPAÑANTE acolchada junto a la camilla
    mat_silla = crear_material_solido("mat_hosp_silla", "#0284C7", roughness=0.48)
    sx, sy = -0.68, 1.52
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
    px_puerta = -1.82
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
        dims=(1.28, 0.06, 0.34),
        ubicacion=(px_puerta, y_fondo - 0.15, 2.52),
        material=mat_cartel_placa,
        coleccion=col,
        bevel=0.014,
    )
    crear_bloque(
        "Hosp_Cruz_H",
        dims=(0.18, 0.03, 0.06),
        ubicacion=(px_puerta - 0.44, y_fondo - 0.185, 2.52),
        material=mat_cruz,
        coleccion=col,
        bevel=0.006,
    )
    crear_bloque(
        "Hosp_Cruz_V",
        dims=(0.06, 0.03, 0.18),
        ubicacion=(px_puerta - 0.44, y_fondo - 0.185, 2.52),
        material=mat_cruz,
        coleccion=col,
        bevel=0.006,
    )
    crear_texto_3d(
        "Hosp_Cartel_Texto",
        "HOSPITAL",
        tamano=0.17,
        ubicacion=(px_puerta + 0.12, y_fondo - 0.188, 2.52),
        material=mat_txt_cartel,
        coleccion=col,
        extrude=0.016,
        bevel_depth=0.004,
    )

    # Cierre clínico sur (sombra=False) para que los planos en contraplano tengan pared real
    y_sur = -7.45
    crear_bloque(
        "Hosp_Pared_Sur",
        dims=(6.5, 0.24, 4.6),
        ubicacion=(0.06, y_sur, 2.3),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Hosp_Zocalo_Sur",
        dims=(6.5, 0.27, 1.05),
        ubicacion=(0.06, y_sur + 0.015, 0.525),
        material=mat_pared_inf,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Hosp_Banda_Sur",
        dims=(6.5, 0.29, 0.07),
        ubicacion=(0.06, y_sur + 0.025, 1.06),
        material=mat_banda,
        coleccion=col,
        bevel=0.008,
        sombra=False,
    )

    return {
        "modo_luz": "hospital",
        "objetos": {},
        "camaras": CAMARAS_HOSPITAL,
        "limites_camara": LIMITES_CAMARA_HOSPITAL,
    }

"""
mansion.py
Escenario interior amplio 'mansion' (salón señorial de doble altura) estilo Roblox low-poly:
- Primer plano: pedestales de mármol con ánforas doradas, palmeras interiores y consola señorial.
- Plano medio: gran alfombra imperial roja y dorada, sofá grande en L con cojines, mesa de centro de mármol, chimenea clásica con brasas y gran lámpara de araña en el techo de doble altura.
- Fondo: escalera monumental con alfombra roja y barandilla dorada subiendo a la galería/balcón del segundo piso, cuadros grandes enmarcados en oro y ventanales altos con cortinajes.
Reutiliza materiales compartidos para máximo rendimiento en CPU/EEVEE.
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

LIMITES_CAMARA_MANSION = {
    "x": (-5.80, 5.80),
    "y_min": -7.85,
    "y_max": 8.65,
    "z_max": 6.45,
}

CAMARAS_MANSION = {
    "plano_general": {
        "posicion": (0.0, -7.15, 2.58),
        "objetivo": (0.0, 3.20, 1.82),
        "lens": 23.5,
        "peso_enfoque": 0.35,
    },
    "entrada": {
        "posicion": (-1.25, -7.55, 1.72),
        "objetivo": (0.20, 2.85, 1.62),
        "lens": 27.0,
        "peso_enfoque": 0.45,
    },
    "escalera": {
        "posicion": (-1.95, -1.35, 1.56),
        "objetivo": (2.35, 5.80, 2.05),
        "lens": 28.0,
        "peso_enfoque": 0.35,
    },
    "salon_sofa": {
        "posicion": (2.55, -2.35, 1.58),
        "objetivo": (-2.45, 1.05, 1.25),
        "lens": 29.5,
        "peso_enfoque": 0.45,
    },
    "contraplano": {
        "posicion": (0.55, 5.15, 1.92),
        "objetivo": (-0.15, -2.10, 1.45),
        "lens": 26.5,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (4.65, -5.85, 4.85),
        "objetivo": (-0.45, 2.55, 1.55),
        "lens": 24.0,
        "peso_enfoque": 0.35,
    },
    "galeria_alta": {
        "posicion": (-2.65, 5.85, 4.95),
        "objetivo": (0.15, 0.45, 1.30),
        "lens": 25.5,
        "peso_enfoque": 0.45,
    },
    "lateral_bajo": {
        "posicion": (-3.75, -2.25, 0.86),
        "objetivo": (0.55, 3.45, 1.72),
        "lens": 28.5,
        "peso_enfoque": 0.50,
    },
}


def _construir_cuadro_monumental(prefijo, x, y, z, ancho, alto, mats, coleccion):
    """Cuadro señorial con marco dorado biselado y composición artística low-poly (montañas, sol y lago)."""
    crear_bloque(
        f"{prefijo}_Marco",
        dims=(ancho + 0.24, 0.10, alto + 0.24),
        ubicacion=(x, y, z),
        material=mats["oro"],
        coleccion=coleccion,
        bevel=0.028,
    )
    crear_bloque(
        f"{prefijo}_Paspartu",
        dims=(ancho + 0.06, 0.08, alto + 0.06),
        ubicacion=(x, y - 0.02, z),
        material=mats["marmol"],
        coleccion=coleccion,
        bevel=0.01,
    )
    crear_bloque(
        f"{prefijo}_Lienzo_Cielo",
        dims=(ancho - 0.04, 0.06, alto - 0.04),
        ubicacion=(x, y - 0.04, z),
        material=mats["terciopelo_azul"],
        coleccion=coleccion,
        bevel=0.006,
    )
    # Sol dorado y montañas estilizadas sobre el lienzo
    crear_cilindro_lowpoly(
        f"{prefijo}_Sol_Arte",
        radio_inf=alto * 0.18,
        radio_sup=alto * 0.18,
        alto=0.03,
        ubicacion=(x + ancho * 0.20, y - 0.075, z + alto * 0.18),
        material=mats["luz_vela"],
        coleccion=coleccion,
        segmentos=14,
        rotacion=(math.radians(90.0), 0.0, 0.0),
    )
    crear_bloque(
        f"{prefijo}_Montana_1",
        dims=(ancho * 0.42, 0.03, alto * 0.42),
        ubicacion=(x - ancho * 0.16, y - 0.075, z - alto * 0.14),
        material=mats["burdeos"],
        coleccion=coleccion,
        bevel=0.015,
        rotacion=(0.0, math.radians(45.0), 0.0),
    )
    crear_bloque(
        f"{prefijo}_Franja_Horizonte",
        dims=(ancho - 0.08, 0.035, alto * 0.24),
        ubicacion=(x, y - 0.078, z - alto * 0.35),
        material=mats["oro"],
        coleccion=coleccion,
        bevel=0.008,
    )


def _construir_sofa_grande_lujo(mats, coleccion):
    """Sofá grande en L de terciopelo azul real con cojines dorados/crema y mesa de centro de mármol."""
    # Ubicado en x = -3.45, y = 0.85 mirando hacia el centro de la alfombra (+X)
    sx, sy = -3.55, 0.85
    # Asiento principal largo (3 plazas)
    crear_bloque(
        "Sofa_Base_Larga",
        dims=(0.98, 2.95, 0.36),
        ubicacion=(sx, sy, 0.26),
        material=mats["terciopelo_azul"],
        coleccion=col if (col := coleccion) else coleccion,
        bevel=0.045,
    )
    crear_bloque(
        "Sofa_Respaldo_Largo",
        dims=(0.24, 2.95, 0.62),
        ubicacion=(sx - 0.38, sy, 0.68),
        material=mats["terciopelo_azul"],
        coleccion=coleccion,
        bevel=0.045,
    )
    # Módulo chaise-longue en L hacia el norte (y = 2.15)
    crear_bloque(
        "Sofa_Chaise_Base",
        dims=(1.75, 0.94, 0.36),
        ubicacion=(sx + 0.42, sy + 1.15, 0.26),
        material=mats["terciopelo_azul"],
        coleccion=coleccion,
        bevel=0.045,
    )
    crear_bloque(
        "Sofa_Brazo_Sur",
        dims=(0.98, 0.22, 0.54),
        ubicacion=(sx, sy - 1.46, 0.38),
        material=mats["terciopelo_azul"],
        coleccion=coleccion,
        bevel=0.04,
    )
    crear_bloque(
        "Sofa_Zocalo_Oro",
        dims=(0.92, 2.90, 0.08),
        ubicacion=(sx, sy, 0.06),
        material=mats["oro"],
        coleccion=coleccion,
        bevel=0.012,
    )
    # Cojines mullidos
    for idx_c, yc in enumerate((sy - 0.92, sy - 0.15, sy + 0.62)):
        crear_bloque(
            f"Sofa_Cojin_{idx_c}",
            dims=(0.18, 0.44, 0.36),
            ubicacion=(sx - 0.18, yc, 0.62),
            material=mats["oro"] if idx_c == 1 else mats["marmol"],
            coleccion=coleccion,
            bevel=0.04,
            rotacion=(0.0, math.radians(14.0), 0.0),
        )

    # Mesa de centro de mármol y oro delante del sofá
    mx, my = -1.95, 0.65
    crear_bloque(
        "Mesa_Centro_Marmol",
        dims=(0.86, 1.58, 0.07),
        ubicacion=(mx, my, 0.44),
        material=mats["marmol"],
        coleccion=coleccion,
        bevel=0.02,
    )
    crear_bloque(
        "Mesa_Centro_Bastidor",
        dims=(0.78, 1.48, 0.38),
        ubicacion=(mx, my, 0.22),
        material=mats["oro"],
        coleccion=coleccion,
        bevel=0.015,
    )


def _construir_escalera_y_galeria(y_fondo, mats, coleccion):
    """Escalera señorial con alfombra roja hacia una galería superior de doble altura."""
    z_gal = 3.35
    y_gal = y_fondo - 1.25  # galería de y=7.15 a y=9.60

    # Losa de la galería del segundo piso
    crear_bloque(
        "Galeria_Losa",
        dims=(13.8, 2.45, 0.24),
        ubicacion=(0.0, y_gal, z_gal - 0.12),
        material=mats["marmol"],
        coleccion=coleccion,
        bevel=0.02,
    )
    crear_bloque(
        "Galeria_Moldura_Oro",
        dims=(13.8, 0.10, 0.14),
        ubicacion=(0.0, y_gal - 1.22, z_gal - 0.12),
        material=mats["oro"],
        coleccion=coleccion,
        bevel=0.015,
    )

    # Balaustrada de la galería dejando libre el desembarco de la escalera (x de 1.75 a 3.55)
    for nom_tr, xi, xf in (("Izq", -6.5, 1.65), ("Der", 3.65, 6.5)):
        largo = xf - xi
        xc = (xi + xf) * 0.5
        crear_bloque(
            f"Galeria_Pasamanos_{nom_tr}",
            dims=(largo, 0.12, 0.09),
            ubicacion=(xc, y_gal - 1.15, z_gal + 0.96),
            material=mats["caoba"],
            coleccion=coleccion,
            bevel=0.018,
        )
        num_b = max(3, int(round(largo / 0.36)))
        for k in range(num_b + 1):
            xb = xi + (largo * k) / float(num_b)
            crear_cilindro_lowpoly(
                f"Galeria_Balaustre_{nom_tr}_{k}",
                radio_inf=0.04,
                radio_sup=0.035,
                alto=0.92,
                ubicacion=(xb, y_gal - 1.15, z_gal + 0.46),
                material=mats["oro"],
                coleccion=coleccion,
                segmentos=8,
                bevel=0.005,
            )

    # Tramo de escalera monumental subiendo de (x=2.65, y=3.35, z=0) a (x=2.65, y=7.15, z=3.35)
    num_peldanos = 13
    x_esc = 2.65
    ancho_esc = 1.95
    y_ini_esc = 3.35
    y_fin_esc = y_gal - 1.15
    dy_p = (y_fin_esc - y_ini_esc) / float(num_peldanos)
    dz_p = z_gal / float(num_peldanos)

    for i in range(num_peldanos):
        yp = y_ini_esc + (i + 0.5) * dy_p
        alto_bloque = (i + 1) * dz_p
        crear_bloque(
            f"Escalera_Peldano_{i}",
            dims=(ancho_esc, dy_p + 0.04, alto_bloque),
            ubicacion=(x_esc, yp, alto_bloque * 0.5),
            material=mats["marmol"],
            coleccion=coleccion,
            bevel=0.015,
        )
        crear_bloque(
            f"Escalera_Alfombra_{i}",
            dims=(ancho_esc * 0.58, dy_p + 0.05, 0.025),
            ubicacion=(x_esc, yp, alto_bloque + 0.012),
            material=mats["burdeos"],
            coleccion=coleccion,
            bevel=0.006,
        )

    # Zancas laterales y pasamanos inclinados de la escalera
    ang_inc = math.atan2(z_gal, y_fin_esc - y_ini_esc)
    largo_rampa = math.hypot(y_fin_esc - y_ini_esc, z_gal)
    for signo, dx_b in (("Izq", -ancho_esc * 0.5 - 0.06), ("Der", ancho_esc * 0.5 + 0.06)):
        crear_bloque(
            f"Escalera_Pasamanos_{signo}",
            dims=(0.10, largo_rampa + 0.25, 0.09),
            ubicacion=(x_esc + dx_b, (y_ini_esc + y_fin_esc) * 0.5, z_gal * 0.5 + 0.90),
            material=mats["caoba"],
            coleccion=coleccion,
            bevel=0.016,
            rotacion=(ang_inc, 0.0, 0.0),
        )
        crear_bloque(
            f"Escalera_PilarBase_{signo}",
            dims=(0.22, 0.22, 1.08),
            ubicacion=(x_esc + dx_b, y_ini_esc - 0.05, 0.54),
            material=mats["oro"],
            coleccion=coleccion,
            bevel=0.02,
        )


def _construir_lampara_arana(x, y, z_techo, mats, coleccion):
    """Lámpara de araña dorada de brazos radiales en la doble altura (no bloquea ninguna cámara)."""
    z_base = 5.55
    crear_cilindro_lowpoly(
        "Arana_Cadena",
        radio_inf=0.035,
        radio_sup=0.035,
        alto=z_techo - z_base,
        ubicacion=(x, y, (z_techo + z_base) * 0.5),
        material=mats["oro"],
        coleccion=coleccion,
        segmentos=8,
    )
    crear_cilindro_lowpoly(
        "Arana_Nucleo",
        radio_inf=0.16,
        radio_sup=0.22,
        alto=0.32,
        ubicacion=(x, y, z_base + 0.14),
        material=mats["oro"],
        coleccion=coleccion,
        segmentos=10,
        bevel=0.02,
    )
    for k in range(8):
        ang = (k / 8.0) * 2.0 * math.pi
        vx = x + math.cos(ang) * 0.98
        vy = y + math.sin(ang) * 0.98
        crear_bloque(
            f"Arana_Brazo_{k}",
            dims=(0.06, 0.96, 0.06),
            ubicacion=(x + math.cos(ang) * 0.49, y + math.sin(ang) * 0.49, z_base + 0.12),
            material=mats["oro"],
            coleccion=coleccion,
            bevel=0.012,
            rotacion=(0.0, 0.0, ang - math.pi * 0.5),
        )
        crear_cilindro_lowpoly(
            f"Arana_Platillo_{k}",
            radio_inf=0.09,
            radio_sup=0.11,
            alto=0.04,
            ubicacion=(vx, vy, z_base + 0.16),
            material=mats["oro"],
            coleccion=coleccion,
            segmentos=8,
        )
        crear_cilindro_lowpoly(
            f"Arana_Vela_{k}",
            radio_inf=0.045,
            radio_sup=0.040,
            alto=0.24,
            ubicacion=(vx, vy, z_base + 0.30),
            material=mats["luz_vela"],
            coleccion=coleccion,
            segmentos=8,
        )


def construir_escenario_mansion(frame_fin=72):
    col = bpy.data.collections.new("Escenario_Mansion")
    bpy.context.scene.collection.children.link(col)

    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#FDBA74"),
            (0.48, "#FEF3C7"),
            (1.00, "#FFFBEB"),
        ],
        z_min=-0.22,
        z_max=0.60,
        intensidad=1.08,
    )

    mats = {
        "pared_crema": crear_material_solido("mat_man_pared", "#FFF8EC", roughness=0.66),
        "marmol": crear_material_solido("mat_man_marmol", "#F8FAFC", roughness=0.40),
        "caoba": crear_material_solido("mat_man_caoba", "#5C2D16", roughness=0.46),
        "oro": crear_material_solido("mat_man_oro", "#EAB308", roughness=0.32, metallic=0.80),
        "burdeos": crear_material_solido("mat_man_burdeos", "#9F1239", roughness=0.74),
        "terciopelo_azul": crear_material_solido("mat_man_azul", "#1E3A8A", roughness=0.62),
        "hoja_verde": crear_material_solido("mat_man_planta", "#15803D", roughness=0.52),
        "piedra_gris": crear_material_solido("mat_man_piedra", "#CBD5E1", roughness=0.56),
        "cristal_sol": crear_material_solido(
            "mat_man_cristal",
            "#BAE6FD",
            roughness=0.12,
            emission_hex="#FEF3C7",
            emission_strength=1.15,
        ),
        "luz_vela": crear_material_solido(
            "mat_man_vela",
            "#FEF08A",
            roughness=0.15,
            emission_hex="#FACC15",
            emission_strength=3.4,
        ),
        "brasa": crear_material_solido(
            "mat_man_brasa",
            "#F97316",
            roughness=0.25,
            emission_hex="#EF4444",
            emission_strength=3.0,
        ),
    }

    # Suelo noble de madera cálida y mármol (z = 0.0)
    mat_suelo = crear_material_damero(
        "mat_man_suelo",
        color_a="#D4A373",
        color_b="#BC8A5F",
        escala_xy=(0.9, 2.8, 1.0),
        roughness=0.44,
    )
    crear_bloque(
        "Mansion_Suelo",
        dims=(16.0, 20.0, 0.14),
        ubicacion=(0.0, 0.8, -0.07),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # ALFOMBRA GRANDE señorial en el centro del salón
    crear_bloque(
        "Mansion_Alfombra_Oro",
        dims=(4.90, 3.60, 0.008),
        ubicacion=(0.0, 0.75, 0.004),
        material=mats["oro"],
        coleccion=col,
        bevel=0.003,
    )
    crear_bloque(
        "Mansion_Alfombra_Burdeos",
        dims=(4.56, 3.26, 0.011),
        ubicacion=(0.0, 0.75, 0.006),
        material=mats["burdeos"],
        coleccion=col,
        bevel=0.003,
    )
    crear_bloque(
        "Mansion_Alfombra_Centro",
        dims=(2.60, 1.75, 0.013),
        ubicacion=(0.0, 0.75, 0.007),
        material=mats["pared_crema"],
        coleccion=col,
        bevel=0.003,
    )

    x_izq, x_der = -7.00, 7.00
    y_sur, y_norte = -8.40, 9.60
    z_techo = 7.20

    # Paredes perimetrales de doble altura con zócalos de caoba y cornisas doradas
    crear_bloque(
        "Mansion_Pared_Fondo",
        dims=(14.4, 0.28, 7.4),
        ubicacion=(0.0, y_norte, 3.7),
        material=mats["pared_crema"],
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Mansion_Zocalo_Fondo",
        dims=(14.4, 0.32, 0.95),
        ubicacion=(0.0, y_norte - 0.02, 0.475),
        material=mats["caoba"],
        coleccion=col,
        bevel=0.012,
    )

    for nom_lat, xp, sig in (("Izq", x_izq, 1.0), ("Der", x_der, -1.0)):
        crear_bloque(
            f"Mansion_Pared_{nom_lat}",
            dims=(0.28, 18.4, 7.4),
            ubicacion=(xp, 0.6, 3.7),
            material=mats["pared_crema"],
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"Mansion_Zocalo_{nom_lat}",
            dims=(0.32, 18.4, 0.95),
            ubicacion=(xp + sig * 0.02, 0.6, 0.475),
            material=mats["caoba"],
            coleccion=col,
            bevel=0.012,
        )

    # Ventanales altos de doble altura en la pared izquierda con cortinajes burdeos
    for idx_v, yv in enumerate((-2.2, 2.8)):
        construir_ventana_detallada(
            prefijo=f"Mansion_Ventanal_{idx_v}",
            x=x_izq + 0.14,
            y_frontal=yv,
            z=3.65,
            ancho=2.05,
            alto=3.95,
            mat_marco=mats["oro"],
            mat_cristal=mats["cristal_sol"],
            mat_brillo=mats["luz_vela"],
            mat_alfeizar=mats["marmol"],
            coleccion=col,
            eje_pared="X",
            signo_interior=1.0,
        )
        for idx_ct, dy_ct in enumerate((-1.18, 1.18)):
            crear_bloque(
                f"Mansion_Cortina_{idx_v}_{idx_ct}",
                dims=(0.22, 0.36, 4.35),
                ubicacion=(x_izq + 0.28, yv + dy_ct, 3.55),
                material=mats["burdeos"],
                coleccion=col,
                bevel=0.035,
            )

    # Pared sur señorial de entrada (sombra=False, visible en contraplano y desde la galería alta)
    crear_bloque(
        "Mansion_Pared_Sur",
        dims=(14.4, 0.26, 7.4),
        ubicacion=(0.0, y_sur, 3.7),
        material=mats["pared_crema"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    p_izq = construir_puerta_interior(
        prefijo="Mansion_Puerta_Principal_Izq",
        x=-0.50,
        y=y_sur + 0.16,
        coleccion=col,
        color_hoja="#5C2D16",
        color_marco="#EAB308",
        eje_pared="Y",
        signo_interior=-1.0,
    )
    p_der = construir_puerta_interior(
        prefijo="Mansion_Puerta_Principal_Der",
        x=0.50,
        y=y_sur + 0.16,
        coleccion=col,
        color_hoja="#5C2D16",
        color_marco="#EAB308",
        eje_pared="Y",
        signo_interior=-1.0,
    )
    for raiz_p in (p_izq, p_der):
        for hijo in raiz_p.children:
            if hasattr(hijo, "visible_shadow"):
                hijo.visible_shadow = False

    # Techo de doble altura + gran lámpara de araña
    crear_bloque(
        "Mansion_Techo",
        dims=(14.6, 18.4, 0.22),
        ubicacion=(0.0, 0.6, z_techo + 0.11),
        material=mats["pared_crema"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )
    _construir_lampara_arana(0.0, 1.1, z_techo, mats, col)

    # ZONA 1 (PRIMER PLANO): Pedestales de mármol con ánforas doradas y plantas en los flancos
    for signo, xp_ped in (("Izq", -5.25), ("Der", 5.25)):
        crear_bloque(
            f"Mansion_Pedestal_{signo}",
            dims=(0.62, 0.62, 1.05),
            ubicacion=(xp_ped, -4.4, 0.525),
            material=mats["marmol"],
            coleccion=col,
            bevel=0.025,
        )
        crear_cilindro_lowpoly(
            f"Mansion_Anfora_{signo}",
            radio_inf=0.14,
            radio_sup=0.22,
            alto=0.52,
            ubicacion=(xp_ped, -4.4, 1.31),
            material=mats["oro"],
            coleccion=col,
            segmentos=12,
            bevel=0.02,
        )
        crear_bloque(
            f"Mansion_Maceta_FG_{signo}",
            dims=(0.58, 0.58, 0.52),
            ubicacion=(xp_ped, -1.9, 0.26),
            material=mats["caoba"],
            coleccion=col,
            bevel=0.02,
        )
        crear_bloque(
            f"Mansion_Planta_FG_{signo}",
            dims=(0.86, 0.86, 1.05),
            ubicacion=(xp_ped, -1.9, 0.98),
            material=mats["hoja_verde"],
            coleccion=col,
            bevel=0.20,
        )

    # ZONA 2 (PLANO MEDIO): Sofá grande en L, mesa de centro y chimenea señorial derecha
    _construir_sofa_grande_lujo(mats, col)

    # Chimenea monumental en la pared derecha
    cx_ch, cy_ch = x_der - 0.45, 1.15
    crear_bloque(
        "Chimenea_Marmol_Cuerpo",
        dims=(0.75, 2.35, 1.65),
        ubicacion=(cx_ch, cy_ch, 0.825),
        material=mats["marmol"],
        coleccion=col,
        bevel=0.03,
    )
    crear_bloque(
        "Chimenea_Repisa_Oro",
        dims=(0.90, 2.60, 0.14),
        ubicacion=(cx_ch - 0.04, cy_ch, 1.70),
        material=mats["oro"],
        coleccion=col,
        bevel=0.02,
    )
    crear_bloque(
        "Chimenea_Hogar",
        dims=(0.45, 1.25, 0.95),
        ubicacion=(cx_ch - 0.22, cy_ch, 0.48),
        material=mats["caoba"],
        coleccion=col,
        bevel=0.015,
    )
    crear_bloque(
        "Chimenea_Brasas",
        dims=(0.28, 0.85, 0.22),
        ubicacion=(cx_ch - 0.24, cy_ch, 0.18),
        material=mats["brasa"],
        coleccion=col,
        bevel=0.04,
    )

    # ZONA 3 (FONDO): Escalera imperial, galería de doble altura y Cuadros monumentales
    _construir_escalera_y_galeria(y_norte, mats, col)

    # Cuadro grande monumental en la doble altura sobre la galería + cuadro noble bajo la galería
    _construir_cuadro_monumental(
        "Cuadro_Principal_DobleAltura",
        x=-1.35,
        y=y_norte - 0.16,
        z=5.55,
        ancho=3.35,
        alto=1.95,
        mats=mats,
        coleccion=col,
    )
    _construir_cuadro_monumental(
        "Cuadro_Salon_PB",
        x=-1.75,
        y=y_norte - 0.16,
        z=1.82,
        ancho=2.35,
        alto=1.36,
        mats=mats,
        coleccion=col,
    )
    construir_puerta_interior(
        prefijo="Galeria_Puerta_Sup",
        x=3.95,
        y=y_norte - 0.14,
        coleccion=col,
        color_hoja="#5C2D16",
        color_marco="#EAB308",
        eje_pared="Y",
        signo_interior=1.0,
    )
    bpy.data.objects["Galeria_Puerta_Sup_Root"].location.z = 3.35

    # Luz cálida amplia de salón de doble altura (sin sombras adicionales en CPU)
    luz_salon = bpy.data.lights.new(name="Luz_Salon_Mansion", type="AREA")
    luz_salon.energy = 285.0
    luz_salon.color = (1.0, 0.94, 0.82)
    luz_salon.size = 7.2
    luz_salon.use_shadow = False
    luz_obj = bpy.data.objects.new("Luz_Salon_Mansion", luz_salon)
    luz_obj.location = (0.0, 1.0, z_techo - 0.45)
    col.objects.link(luz_obj)

    return {
        "modo_luz": "interior",
        "objetos": {},
        "camaras": CAMARAS_MANSION,
        "limites_camara": LIMITES_CAMARA_MANSION,
    }

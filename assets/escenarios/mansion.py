"""
mansion.py
Escenario interior monumental 'mansion' (gran salón señorial de doble altura muy ampliado):
- Salón palaciego (21.6 m de ancho x 26.8 m de largo x 9.2 m de techo) con abundante margen alrededor
  del sofá, la chimenea y la escalera para planos generales lejanos en 9:16.
- Primer plano: recibidor imperial con alfombra de bienvenida, pedestales de mármol con ánforas doradas,
  percheros nobles, consolas/mesas auxiliares con trofeos, regalos y cajas misteriosas, y plantas en maceta.
- Plano medio: gran alfombra imperial roja y dorada, sofá grande en L, segundo salón de lectura frente a la
  chimenea clásica con brasas, librerías señoriales de caoba, lámparas de pie y dos lámparas de araña.
- Fondo: escalera monumental hacia la galería superior de 21.6 m, grandes cuadros enmarcados en oro
  y ventanales altos con cortinajes burdeos.
Reutiliza materiales compartidos para máximo rendimiento en CPU/EEVEE.
"""

import math
import bpy
from ..props import crear_prop
from .constructores import (
    configurar_cielo_gradiente,
    construir_alfombra,
    construir_cuadro_pared,
    construir_estanteria_interior,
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
    # Ubicado con holgura en x = -4.25, y = 0.85 dejando libre el centro y amplio pasillo trasero a la pared izquierda
    sx, sy = -4.25, 0.85
    crear_bloque(
        "Sofa_Base_Larga",
        dims=(1.04, 3.20, 0.36),
        ubicacion=(sx, sy, 0.26),
        material=mats["terciopelo_azul"],
        coleccion=coleccion,
        bevel=0.045,
    )
    crear_bloque(
        "Sofa_Respaldo_Largo",
        dims=(0.24, 3.20, 0.64),
        ubicacion=(sx - 0.40, sy, 0.68),
        material=mats["terciopelo_azul"],
        coleccion=coleccion,
        bevel=0.045,
    )
    crear_bloque(
        "Sofa_Chaise_Base",
        dims=(1.85, 0.98, 0.36),
        ubicacion=(sx + 0.45, sy + 1.25, 0.26),
        material=mats["terciopelo_azul"],
        coleccion=coleccion,
        bevel=0.045,
    )
    crear_bloque(
        "Sofa_Brazo_Sur",
        dims=(1.04, 0.22, 0.54),
        ubicacion=(sx, sy - 1.58, 0.38),
        material=mats["terciopelo_azul"],
        coleccion=coleccion,
        bevel=0.04,
    )
    crear_bloque(
        "Sofa_Zocalo_Oro",
        dims=(0.98, 3.14, 0.08),
        ubicacion=(sx, sy, 0.06),
        material=mats["oro"],
        coleccion=coleccion,
        bevel=0.012,
    )
    for idx_c, yc in enumerate((sy - 1.00, sy - 0.15, sy + 0.70)):
        crear_bloque(
            f"Sofa_Cojin_{idx_c}",
            dims=(0.18, 0.46, 0.36),
            ubicacion=(sx - 0.18, yc, 0.62),
            material=mats["oro"] if idx_c == 1 else mats["marmol"],
            coleccion=coleccion,
            bevel=0.04,
            rotacion=(0.0, math.radians(14.0), 0.0),
        )

    # Mesa de centro de mármol y oro delante del sofá con bandeja de diamante/trofeo
    mx, my = -2.45, 0.65
    crear_bloque(
        "Mesa_Centro_Marmol",
        dims=(0.92, 1.72, 0.07),
        ubicacion=(mx, my, 0.44),
        material=mats["marmol"],
        coleccion=coleccion,
        bevel=0.02,
    )
    crear_bloque(
        "Mesa_Centro_Bastidor",
        dims=(0.82, 1.60, 0.38),
        ubicacion=(mx, my, 0.22),
        material=mats["oro"],
        coleccion=coleccion,
        bevel=0.015,
    )


def _construir_escalera_y_galeria(y_fondo, ancho_total_x, mats, coleccion):
    """Escalera señorial con alfombra roja hacia una galería superior de doble altura a todo lo ancho."""
    z_gal = 3.85
    prof_gal = 3.10
    y_gal = y_fondo - prof_gal * 0.5

    # Losa de la galería del segundo piso cubriendo el ancho completo del salón
    crear_bloque(
        "Galeria_Losa",
        dims=(ancho_total_x, prof_gal, 0.26),
        ubicacion=(0.0, y_gal, z_gal - 0.13),
        material=mats["marmol"],
        coleccion=coleccion,
        bevel=0.02,
    )
    crear_bloque(
        "Galeria_Moldura_Oro",
        dims=(ancho_total_x, 0.12, 0.16),
        ubicacion=(0.0, y_gal - prof_gal * 0.5, z_gal - 0.13),
        material=mats["oro"],
        coleccion=coleccion,
        bevel=0.015,
    )

    # Balaustrada de la galería dejando libre el desembarco de la escalera (x de 2.15 a 4.35)
    x_lim = ancho_total_x * 0.5 - 0.35
    y_baranda = y_gal - prof_gal * 0.5 + 0.10
    for nom_tr, xi, xf in (("Izq", -x_lim, 2.05), ("Der", 4.45, x_lim)):
        largo = xf - xi
        xc = (xi + xf) * 0.5
        crear_bloque(
            f"Galeria_Pasamanos_{nom_tr}",
            dims=(largo, 0.12, 0.09),
            ubicacion=(xc, y_baranda, z_gal + 0.98),
            material=mats["caoba"],
            coleccion=coleccion,
            bevel=0.018,
        )
        num_b = max(3, int(round(largo / 0.38)))
        for k in range(num_b + 1):
            xb = xi + (largo * k) / float(num_b)
            crear_cilindro_lowpoly(
                f"Galeria_Balaustre_{nom_tr}_{k}",
                radio_inf=0.04,
                radio_sup=0.035,
                alto=0.94,
                ubicacion=(xb, y_baranda, z_gal + 0.47),
                material=mats["oro"],
                coleccion=coleccion,
                segmentos=8,
                bevel=0.005,
            )

    # Tramo de escalera monumental subiendo de y=4.60 a la galería
    num_peldanos = 15
    x_esc = 3.25
    ancho_esc = 2.20
    y_ini_esc = 4.60
    y_fin_esc = y_baranda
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
            dims=(ancho_esc * 0.60, dy_p + 0.05, 0.025),
            ubicacion=(x_esc, yp, alto_bloque + 0.012),
            material=mats["burdeos"],
            coleccion=coleccion,
            bevel=0.006,
        )

    ang_inc = math.atan2(z_gal, y_fin_esc - y_ini_esc)
    largo_rampa = math.hypot(y_fin_esc - y_ini_esc, z_gal)
    for signo, dx_b in (("Izq", -ancho_esc * 0.5 - 0.06), ("Der", ancho_esc * 0.5 + 0.06)):
        crear_bloque(
            f"Escalera_Pasamanos_{signo}",
            dims=(0.10, largo_rampa + 0.25, 0.09),
            ubicacion=(x_esc + dx_b, (y_ini_esc + y_fin_esc) * 0.5, z_gal * 0.5 + 0.92),
            material=mats["caoba"],
            coleccion=coleccion,
            bevel=0.016,
            rotacion=(ang_inc, 0.0, 0.0),
        )
        crear_bloque(
            f"Escalera_PilarBase_{signo}",
            dims=(0.24, 0.24, 1.12),
            ubicacion=(x_esc + dx_b, y_ini_esc - 0.05, 0.56),
            material=mats["oro"],
            coleccion=coleccion,
            bevel=0.02,
        )


def _construir_lampara_arana(prefijo, x, y, z_techo, mats, coleccion):
    """Lámpara de araña dorada de brazos radiales en la doble altura alta (no bloquea cámaras)."""
    z_base = z_techo - 1.75
    crear_cilindro_lowpoly(
        f"{prefijo}_Cadena",
        radio_inf=0.035,
        radio_sup=0.035,
        alto=z_techo - z_base,
        ubicacion=(x, y, (z_techo + z_base) * 0.5),
        material=mats["oro"],
        coleccion=coleccion,
        segmentos=8,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Nucleo",
        radio_inf=0.18,
        radio_sup=0.24,
        alto=0.34,
        ubicacion=(x, y, z_base + 0.14),
        material=mats["oro"],
        coleccion=coleccion,
        segmentos=10,
        bevel=0.02,
    )
    for k in range(8):
        ang = (k / 8.0) * 2.0 * math.pi
        vx = x + math.cos(ang) * 1.12
        vy = y + math.sin(ang) * 1.12
        crear_bloque(
            f"{prefijo}_Brazo_{k}",
            dims=(0.06, 1.10, 0.06),
            ubicacion=(x + math.cos(ang) * 0.56, y + math.sin(ang) * 0.56, z_base + 0.12),
            material=mats["oro"],
            coleccion=coleccion,
            bevel=0.012,
            rotacion=(0.0, 0.0, ang - math.pi * 0.5),
        )
        crear_cilindro_lowpoly(
            f"{prefijo}_Platillo_{k}",
            radio_inf=0.09,
            radio_sup=0.11,
            alto=0.04,
            ubicacion=(vx, vy, z_base + 0.16),
            material=mats["oro"],
            coleccion=coleccion,
            segmentos=8,
        )
        crear_cilindro_lowpoly(
            f"{prefijo}_Vela_{k}",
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

    # Dimensiones palaciegas muy amplias: X de -10.80 a +10.80 (21.6m), Y de -14.20 a +12.60 (26.8m), Z = 9.20m
    x_izq, x_der = -10.80, 10.80
    y_sur, y_norte = -14.20, 12.60
    z_techo = 9.20
    y_centro_sala = (y_sur + y_norte) * 0.5  # -0.80
    ancho_sala = x_der - x_izq + 0.40
    largo_sala = y_norte - y_sur + 0.40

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
        dims=(34.0, 36.0, 0.14),
        ubicacion=(0.0, y_centro_sala, -0.07),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # ALFOMBRA GRANDE señorial en el centro del salón + pasillo de alfombra roja de bienvenida + alfombra junto a chimenea
    crear_bloque(
        "Mansion_Alfombra_Oro",
        dims=(6.80, 4.90, 0.008),
        ubicacion=(-0.35, 0.85, 0.004),
        material=mats["oro"],
        coleccion=col,
        bevel=0.003,
    )
    crear_bloque(
        "Mansion_Alfombra_Burdeos",
        dims=(6.40, 4.50, 0.011),
        ubicacion=(-0.35, 0.85, 0.006),
        material=mats["burdeos"],
        coleccion=col,
        bevel=0.003,
    )
    crear_bloque(
        "Mansion_Alfombra_Centro",
        dims=(3.80, 2.40, 0.013),
        ubicacion=(-0.35, 0.85, 0.007),
        material=mats["pared_crema"],
        coleccion=col,
        bevel=0.003,
    )
    construir_alfombra(
        "Mansion_Alfombra_Entrada",
        x=0.0,
        y=-7.90,
        ancho=3.10,
        largo=9.80,
        coleccion=col,
        color_borde="#EAB308",
        color_centro="#9F1239",
    )
    construir_alfombra(
        "Mansion_Alfombra_Chimenea",
        x=7.25,
        y=1.15,
        ancho=3.20,
        largo=3.80,
        coleccion=col,
        color_borde="#EAB308",
        color_centro="#1E3A8A",
    )

    # Paredes perimetrales de doble altura con zócalos de caoba y cornisas doradas
    crear_bloque(
        "Mansion_Pared_Fondo",
        dims=(ancho_sala, 0.30, z_techo + 0.4),
        ubicacion=(0.0, y_norte, (z_techo + 0.4) * 0.5),
        material=mats["pared_crema"],
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Mansion_Zocalo_Fondo",
        dims=(ancho_sala, 0.34, 1.10),
        ubicacion=(0.0, y_norte - 0.02, 0.55),
        material=mats["caoba"],
        coleccion=col,
        bevel=0.012,
    )

    for nom_lat, xp, sig in (("Izq", x_izq, 1.0), ("Der", x_der, -1.0)):
        crear_bloque(
            f"Mansion_Pared_{nom_lat}",
            dims=(0.30, largo_sala, z_techo + 0.4),
            ubicacion=(xp, y_centro_sala, (z_techo + 0.4) * 0.5),
            material=mats["pared_crema"],
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"Mansion_Zocalo_{nom_lat}",
            dims=(0.34, largo_sala, 1.10),
            ubicacion=(xp + sig * 0.02, y_centro_sala, 0.55),
            material=mats["caoba"],
            coleccion=col,
            bevel=0.012,
        )

    # 4 Ventanales altos de doble altura en la pared izquierda con cortinajes burdeos
    for idx_v, yv in enumerate((-9.2, -3.2, 2.8, 8.2)):
        construir_ventana_detallada(
            prefijo=f"Mansion_Ventanal_{idx_v}",
            x=x_izq + 0.15,
            y_frontal=yv,
            z=4.35,
            ancho=2.25,
            alto=4.85,
            mat_marco=mats["oro"],
            mat_cristal=mats["cristal_sol"],
            mat_brillo=mats["luz_vela"],
            mat_alfeizar=mats["marmol"],
            coleccion=col,
            eje_pared="X",
            signo_interior=1.0,
        )
        for idx_ct, dy_ct in enumerate((-1.32, 1.32)):
            crear_bloque(
                f"Mansion_Cortina_{idx_v}_{idx_ct}",
                dims=(0.24, 0.40, 5.25),
                ubicacion=(x_izq + 0.30, yv + dy_ct, 4.25),
                material=mats["burdeos"],
                coleccion=col,
                bevel=0.035,
            )

    # Pared sur señorial de entrada muy alejada (sombra=False, visible en contraplano y desde la galería alta)
    crear_bloque(
        "Mansion_Pared_Sur",
        dims=(ancho_sala, 0.28, z_techo + 0.4),
        ubicacion=(0.0, y_sur, (z_techo + 0.4) * 0.5),
        material=mats["pared_crema"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Mansion_Zocalo_Sur",
        dims=(ancho_sala, 0.32, 1.10),
        ubicacion=(0.0, y_sur + 0.02, 0.55),
        material=mats["caoba"],
        coleccion=col,
        bevel=0.012,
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

    # Techo de doble altura (9.20 m) + dos grandes lámparas de araña
    crear_bloque(
        "Mansion_Techo",
        dims=(ancho_sala + 0.2, largo_sala, 0.24),
        ubicacion=(0.0, y_centro_sala, z_techo + 0.12),
        material=mats["pared_crema"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )
    _construir_lampara_arana("Arana_Salon", 0.0, 1.5, z_techo, mats, col)
    _construir_lampara_arana("Arana_Recibidor", 0.0, -7.2, z_techo, mats, col)

    # ZONA 1 (PRIMER PLANO Y RECIBIDOR): Pedestales de mármol con ánforas doradas, plantas, consolas, percheros y props de lujo
    for signo, xp_ped in (("Izq", -7.85), ("Der", 7.85)):
        for idx_pd, yp_ped in enumerate((-9.4, -4.2)):
            crear_bloque(
                f"Mansion_Pedestal_{signo}_{idx_pd}",
                dims=(0.66, 0.66, 1.10),
                ubicacion=(xp_ped, yp_ped, 0.55),
                material=mats["marmol"],
                coleccion=col,
                bevel=0.025,
            )
            crear_cilindro_lowpoly(
                f"Mansion_Anfora_{signo}_{idx_pd}",
                radio_inf=0.15,
                radio_sup=0.24,
                alto=0.56,
                ubicacion=(xp_ped, yp_ped, 1.38),
                material=mats["oro"],
                coleccion=col,
                segmentos=12,
                bevel=0.02,
            )
        crear_bloque(
            f"Mansion_Maceta_FG_{signo}",
            dims=(0.64, 0.64, 0.56),
            ubicacion=(xp_ped, -6.8, 0.28),
            material=mats["caoba"],
            coleccion=col,
            bevel=0.02,
        )
        crear_bloque(
            f"Mansion_Planta_FG_{signo}",
            dims=(0.94, 0.94, 1.15),
            ubicacion=(xp_ped, -6.8, 1.06),
            material=mats["hoja_verde"],
            coleccion=col,
            bevel=0.20,
        )

    # Mesas auxiliares / consolas señoriales con props existentes reutilizados (trofeo, caja misteriosa, regalo, diamante)
    construir_mesa_auxiliar("Mansion_Consola_Izq", x=-9.55, y=-6.20, coleccion=col, rot_z_deg=90.0, color_madera="#5C2D16")
    construir_mesa_auxiliar("Mansion_Consola_Der", x=9.55, y=-6.20, coleccion=col, rot_z_deg=-90.0, color_madera="#5C2D16")
    crear_prop("trofeo", coleccion=col, ubicacion=(-9.55, -6.20, 0.75), rotacion_z_deg=90.0, escala=1.05, prefijo_nombre="Mansion_Prop_Trofeo")
    crear_prop("caja_misteriosa", coleccion=col, ubicacion=(9.55, -6.45, 0.75), rotacion_z_deg=-75.0, escala=0.88, prefijo_nombre="Mansion_Prop_Misterio")
    crear_prop("regalo", coleccion=col, ubicacion=(9.55, -5.92, 0.75), rotacion_z_deg=-105.0, escala=0.85, prefijo_nombre="Mansion_Prop_Regalo")

    construir_perchero_pie("Mansion_Perchero_Entrada_Izq", x=-3.65, y=y_sur + 0.95, coleccion=col, color_madera="#5C2D16", color_prenda="#9F1239")
    construir_perchero_pie("Mansion_Perchero_Entrada_Der", x=3.65, y=y_sur + 0.95, coleccion=col, color_madera="#5C2D16", color_prenda="#1E3A8A")
    construir_planta_maceta("Mansion_Planta_Sur_Izq", x=-2.20, y=y_sur + 0.85, z_base=0.0, coleccion=col, escala=1.24, color_flor="#F43F5E")
    construir_planta_maceta("Mansion_Planta_Sur_Der", x=2.20, y=y_sur + 0.85, z_base=0.0, coleccion=col, escala=1.24, color_flor="#FACC15")

    # ZONA 2 (PLANO MEDIO): Sofá grande en L, mesa de centro con diamante, chimenea señorial derecha y salón secundario
    _construir_sofa_grande_lujo(mats, col)
    crear_prop("diamante", coleccion=col, ubicacion=(-2.45, 0.65, 0.48), escala=1.0, prefijo_nombre="Mansion_Prop_Diamante")

    # Chimenea monumental en la pared derecha + sofá secundario mirando al fuego + librerías señoriales
    cx_ch, cy_ch = x_der - 0.50, 1.15
    crear_bloque(
        "Chimenea_Marmol_Cuerpo",
        dims=(0.88, 2.85, 1.95),
        ubicacion=(cx_ch, cy_ch, 0.975),
        material=mats["marmol"],
        coleccion=col,
        bevel=0.03,
    )
    crear_bloque(
        "Chimenea_Repisa_Oro",
        dims=(1.04, 3.15, 0.16),
        ubicacion=(cx_ch - 0.04, cy_ch, 2.02),
        material=mats["oro"],
        coleccion=col,
        bevel=0.02,
    )
    crear_bloque(
        "Chimenea_Hogar",
        dims=(0.52, 1.50, 1.12),
        ubicacion=(cx_ch - 0.24, cy_ch, 0.56),
        material=mats["caoba"],
        coleccion=col,
        bevel=0.015,
    )
    crear_bloque(
        "Chimenea_Brasas",
        dims=(0.32, 1.05, 0.24),
        ubicacion=(cx_ch - 0.26, cy_ch, 0.20),
        material=mats["brasa"],
        coleccion=col,
        bevel=0.04,
    )

    # Segundo conjunto de sofá, mesa auxiliar y lámparas de pie frente a la chimenea
    crear_prop("sofa", coleccion=col, ubicacion=(6.25, 1.15, 0.0), rotacion_z_deg=-90.0, escala=1.12, prefijo_nombre="Mansion_Prop_SofaChimenea")
    construir_mesa_auxiliar("Mansion_Mesa_Chimenea", x=7.65, y=1.15, coleccion=col, rot_z_deg=90.0, color_madera="#5C2D16")
    construir_lampara_pie("Mansion_Lampara_Pie_Sofa", x=-4.45, y=2.95, coleccion=col, color_pantalla="#FEF08A")
    construir_lampara_pie("Mansion_Lampara_Pie_Chimenea", x=9.55, y=3.35, coleccion=col, color_pantalla="#FEF08A")

    # Librerías señoriales altas de caoba flanqueando la pared derecha y bajo la galería
    construir_estanteria_interior("Mansion_Libreria_Der_1", x=x_der - 0.40, y=-2.65, coleccion=col, rot_z_deg=90.0, ancho=1.85, alto=2.55, color_madera="#5C2D16", semilla=0)
    construir_estanteria_interior("Mansion_Libreria_Der_2", x=x_der - 0.40, y=5.35, coleccion=col, rot_z_deg=90.0, ancho=1.85, alto=2.55, color_madera="#5C2D16", semilla=3)
    construir_estanteria_interior("Mansion_Libreria_Fondo_Izq", x=-7.45, y=y_norte - 0.42, coleccion=col, rot_z_deg=0.0, ancho=1.95, alto=2.55, color_madera="#5C2D16", semilla=5)
    construir_planta_maceta("Mansion_Planta_Fondo_Izq", x=-9.35, y=10.60, z_base=0.0, coleccion=col, escala=1.25, color_flor="#EC4899")
    construir_planta_maceta("Mansion_Planta_Fondo_Der", x=9.35, y=10.60, z_base=0.0, coleccion=col, escala=1.25, color_flor="#FACC15")

    # ZONA 3 (FONDO): Escalera imperial, galería de doble altura de 21.6 m y Cuadros monumentales
    _construir_escalera_y_galeria(y_norte, x_der - x_izq, mats, col)

    _construir_cuadro_monumental(
        "Cuadro_Principal_DobleAltura",
        x=-1.85,
        y=y_norte - 0.18,
        z=6.65,
        ancho=4.20,
        alto=2.35,
        mats=mats,
        coleccion=col,
    )
    _construir_cuadro_monumental(
        "Cuadro_Galeria_Izq",
        x=-7.20,
        y=y_norte - 0.18,
        z=6.45,
        ancho=2.85,
        alto=1.80,
        mats=mats,
        coleccion=col,
    )
    _construir_cuadro_monumental(
        "Cuadro_Salon_PB",
        x=-2.15,
        y=y_norte - 0.18,
        z=2.05,
        ancho=2.95,
        alto=1.60,
        mats=mats,
        coleccion=col,
    )
    _construir_cuadro_monumental(
        "Cuadro_Sobre_Chimenea",
        x=x_der - 0.20,
        y=1.15,
        z=4.45,
        ancho=2.45,
        alto=1.85,
        mats=mats,
        coleccion=col,
    )
    # Rotar el cuadro sobre la chimenea para adosarlo a la pared derecha
    for obj_ch in list(col.objects):
        if obj_ch.name.startswith("Cuadro_Sobre_Chimenea_"):
            dx_rel = obj_ch.location.x - (x_der - 0.20)
            dy_rel = obj_ch.location.y - 1.15
            obj_ch.location.x = (x_der - 0.20) + dy_rel
            obj_ch.location.y = 1.15 - dx_rel
            obj_ch.rotation_euler.z -= math.pi * 0.5

    # Cuadros señoriales en la pared sur para contraplanos abiertos
    for idx_cs, x_cs in enumerate((-5.80, 5.80)):
        construir_cuadro_pared(
            f"Mansion_Cuadro_Sur_{idx_cs}",
            x=x_cs,
            y=y_sur + 0.18,
            z=3.45,
            ancho=2.65,
            alto=1.75,
            coleccion=col,
            eje_pared="Y",
            signo_interior=-1.0,
            color_marco="#EAB308",
            color_fondo="#9F1239" if idx_cs == 0 else "#1E3A8A",
            color_acento="#FEF08A",
            sombra=False,
        )

    construir_puerta_interior(
        prefijo="Galeria_Puerta_Sup",
        x=5.65,
        y=y_norte - 0.16,
        coleccion=col,
        color_hoja="#5C2D16",
        color_marco="#EAB308",
        eje_pared="Y",
        signo_interior=1.0,
    )
    bpy.data.objects["Galeria_Puerta_Sup_Root"].location.z = 3.85

    # Luz cálida amplia de salón de doble altura (sin sombras adicionales en CPU)
    luz_salon = bpy.data.lights.new(name="Luz_Salon_Mansion", type="AREA")
    luz_salon.energy = 380.0
    luz_salon.color = (1.0, 0.94, 0.82)
    luz_salon.size = 10.2
    luz_salon.use_shadow = False
    luz_obj = bpy.data.objects.new("Luz_Salon_Mansion", luz_salon)
    luz_obj.location = (0.0, 0.0, z_techo - 0.55)
    col.objects.link(luz_obj)

    return {
        "modo_luz": "interior",
        "objetos": {},
        "camaras": CAMARAS_MANSION,
        "limites_camara": LIMITES_CAMARA_MANSION,
    }

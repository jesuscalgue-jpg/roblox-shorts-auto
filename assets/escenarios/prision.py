"""
prision.py
Escenario amplio 'prision' estilo Roblox low-poly:
- Primer plano: entrada blindada 'BLOQUE A', puesto de control del guardia con sirena y líneas de seguridad en el suelo.
- Plano medio: gran pasillo central con bloque de celdas a dos alturas (planta baja y pasarela superior) con barrotes, literas y lavabos a la izquierda, y zona de comedor con mesas metálicas, bandejas y ventanilla a la derecha.
- Fondo: gran portal enrejado abierto al patio exterior soleado con canasta de baloncesto, banco de pesas, muro perimetral y torre de vigilancia.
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
    crear_texto_3d,
)

LIMITES_CAMARA_PRISION = {
    "x": (-3.15, 4.15),
    "y_min": -7.55,
    "y_max": 12.50,
    "z_max": 5.45,
}

CAMARAS_PRISION = {
    "plano_general": {
        "posicion": (0.0, -6.85, 2.48),
        "objetivo": (-0.15, 3.60, 1.62),
        "lens": 24.0,
        "peso_enfoque": 0.35,
    },
    "entrada": {
        "posicion": (-0.75, -7.25, 1.68),
        "objetivo": (0.0, 3.20, 1.50),
        "lens": 27.5,
        "peso_enfoque": 0.45,
    },
    "pasillo_celdas": {
        "posicion": (1.85, -3.10, 1.55),
        "objetivo": (-3.65, 2.10, 1.52),
        "lens": 28.0,
        "peso_enfoque": 0.40,
    },
    "frontal_mostrador": {
        "posicion": (-1.65, -2.10, 1.56),
        "objetivo": (4.20, 1.40, 1.35),
        "lens": 29.0,
        "peso_enfoque": 0.40,
    },
    "comedor": {
        "posicion": (-1.65, -2.10, 1.56),
        "objetivo": (4.20, 1.40, 1.35),
        "lens": 29.0,
        "peso_enfoque": 0.40,
    },
    "patio": {
        "posicion": (0.0, 3.40, 1.62),
        "objetivo": (0.0, 14.50, 1.68),
        "lens": 28.0,
        "peso_enfoque": 0.35,
    },
    "contraplano": {
        "posicion": (0.35, 6.85, 1.86),
        "objetivo": (0.0, -1.60, 1.45),
        "lens": 26.5,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (3.75, -5.80, 4.55),
        "objetivo": (-0.65, 2.60, 1.42),
        "lens": 24.5,
        "peso_enfoque": 0.35,
    },
    "lateral_bajo": {
        "posicion": (-1.95, -1.85, 0.84),
        "objetivo": (0.35, 3.40, 1.55),
        "lens": 29.5,
        "peso_enfoque": 0.50,
    },
}


def _construir_tramo_barrotes(prefijo, x_frente, y_ini, y_fin, z_base, alto, mat_barrote, coleccion, puerta_abierta=False):
    """Construye un frente de celda con barrotes verticales y travesaños metálicos."""
    largo = y_fin - y_ini
    y_med = (y_ini + y_fin) * 0.5

    for idx_t, z_t in enumerate((z_base + 0.08, z_base + alto * 0.5, z_base + alto - 0.08)):
        crear_bloque(
            f"{prefijo}_Trav_{idx_t}",
            dims=(0.08, largo, 0.07),
            ubicacion=(x_frente, y_med, z_t),
            material=mat_barrote,
            coleccion=coleccion,
            bevel=0.01,
        )

    num_barras = max(4, int(round(largo / 0.24)))
    for i in range(num_barras + 1):
        yb = y_ini + (largo * i) / float(num_barras)
        # Si la puerta corredera de la celda está abierta, dejamos hueco de paso de 0.95m
        if puerta_abierta and (y_med - 0.15 <= yb <= y_med + 0.82):
            continue
        crear_cilindro_lowpoly(
            f"{prefijo}_Barra_{i}",
            radio_inf=0.026,
            radio_sup=0.026,
            alto=alto,
            ubicacion=(x_frente, yb, z_base + alto * 0.5),
            material=mat_barrote,
            coleccion=coleccion,
            segmentos=8,
            bevel=0.0,
        )


def _construir_interior_celda(prefijo, y_centro, z_base, mats, coleccion):
    """Litera metálica con colchones, ventana alta con barrotes y lavabo de acero."""
    # Litera pegada al fondo izquierdo de la celda (x = -5.65)
    for nivel, dz in enumerate((0.42, 1.38)):
        crear_bloque(
            f"{prefijo}_Bastidor_{nivel}",
            dims=(1.55, 0.88, 0.08),
            ubicacion=(-5.55, y_centro - 0.65, z_base + dz),
            material=mats["acero_oscuro"],
            coleccion=coleccion,
            bevel=0.012,
        )
        crear_bloque(
            f"{prefijo}_Colchon_{nivel}",
            dims=(1.46, 0.80, 0.12),
            ubicacion=(-5.55, y_centro - 0.65, z_base + dz + 0.09),
            material=mats["naranja_preso"] if nivel == 0 else mats["azul_gris"],
            coleccion=coleccion,
            bevel=0.025,
        )
        crear_bloque(
            f"{prefijo}_Almohada_{nivel}",
            dims=(0.32, 0.56, 0.09),
            ubicacion=(-6.05, y_centro - 0.65, z_base + dz + 0.17),
            material=mats["blanco"],
            coleccion=coleccion,
            bevel=0.02,
        )
    for idx_p, (dx, dy) in enumerate(((-6.25, -1.04), (-4.85, -1.04), (-6.25, -0.26), (-4.85, -0.26))):
        crear_bloque(
            f"{prefijo}_PosteLit_{idx_p}",
            dims=(0.06, 0.06, 1.72),
            ubicacion=(dx, y_centro + dy, z_base + 0.86),
            material=mats["acero_oscuro"],
            coleccion=coleccion,
            bevel=0.008,
        )
    # Lavabo / inodoro metálico al otro lado de la celda
    crear_bloque(
        f"{prefijo}_Lavabo",
        dims=(0.46, 0.44, 0.78),
        ubicacion=(-6.15, y_centro + 0.95, z_base + 0.39),
        material=mats["acero_claro"],
        coleccion=coleccion,
        bevel=0.02,
    )
    # Ventanuco luminoso alto en el muro exterior
    crear_bloque(
        f"{prefijo}_Ventanuco",
        dims=(0.06, 0.86, 0.48),
        ubicacion=(-6.44, y_centro + 0.35, z_base + 2.05),
        material=mats["luz_dia"],
        coleccion=coleccion,
        bevel=0.008,
    )


def _construir_mesa_comedor(prefijo, x, y, mats, coleccion):
    """Mesa metálica corrida de comedor penitenciario con taburetes y bandejas."""
    crear_bloque(
        f"{prefijo}_Tablero",
        dims=(1.05, 2.20, 0.07),
        ubicacion=(x, y, 0.76),
        material=mats["acero_claro"],
        coleccion=coleccion,
        bevel=0.015,
    )
    for dy_p in (-0.75, 0.75):
        crear_bloque(
            f"{prefijo}_Soporte_{dy_p}",
            dims=(0.85, 0.10, 0.74),
            ubicacion=(x, y + dy_p, 0.37),
            material=mats["acero_oscuro"],
            coleccion=coleccion,
            bevel=0.012,
        )
    for idx_b, (dx_b, dy_b) in enumerate((
        (-0.78, -0.65), (-0.78, 0.0), (-0.78, 0.65),
        (0.78, -0.65), (0.78, 0.0), (0.78, 0.65),
    )):
        crear_cilindro_lowpoly(
            f"{prefijo}_Taburete_{idx_b}",
            radio_inf=0.17,
            radio_sup=0.18,
            alto=0.06,
            ubicacion=(x + dx_b, y + dy_b, 0.45),
            material=mats["azul_gris"],
            coleccion=coleccion,
            segmentos=10,
            bevel=0.012,
        )
        crear_cilindro_lowpoly(
            f"{prefijo}_PieTab_{idx_b}",
            radio_inf=0.04,
            radio_sup=0.04,
            alto=0.43,
            ubicacion=(x + dx_b, y + dy_b, 0.215),
            material=mats["acero_oscuro"],
            coleccion=coleccion,
            segmentos=8,
            bevel=0.0,
        )
    # Bandejas naranjas sobre la mesa
    for idx_tr, (tx, ty) in enumerate(((-0.24, -0.55), (0.24, 0.10), (-0.22, 0.62))):
        crear_bloque(
            f"{prefijo}_Bandeja_{idx_tr}",
            dims=(0.34, 0.44, 0.03),
            ubicacion=(x + tx, y + ty, 0.81),
            material=mats["naranja_preso"],
            coleccion=coleccion,
            bevel=0.008,
        )


def construir_escenario_prision(frame_fin=72):
    col = bpy.data.collections.new("Escenario_Prision")
    bpy.context.scene.collection.children.link(col)

    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#E2E8F0"),
            (0.32, "#93C5FD"),
            (0.75, "#38BDF8"),
            (1.00, "#0284C7"),
        ],
        z_min=-0.08,
        z_max=0.52,
        intensidad=1.10,
    )

    mats = {
        "hormigon": crear_material_solido("mat_pris_horm", "#94A3B8", roughness=0.76),
        "hormigon_osc": crear_material_solido("mat_pris_horm_osc", "#64748B", roughness=0.80),
        "acero_oscuro": crear_material_solido("mat_pris_acero_osc", "#1E293B", roughness=0.44, metallic=0.72),
        "acero_claro": crear_material_solido("mat_pris_acero_cl", "#CBD5E1", roughness=0.36, metallic=0.68),
        "amarillo_aviso": crear_material_solido("mat_pris_amarillo", "#FACC15", roughness=0.50),
        "naranja_preso": crear_material_solido("mat_pris_naranja", "#F97316", roughness=0.55),
        "azul_gris": crear_material_solido("mat_pris_azul", "#334155", roughness=0.55),
        "blanco": crear_material_solido("mat_pris_blanco", "#F8FAFC", roughness=0.55),
        "arena_patio": crear_material_solido("mat_pris_patio", "#D6C7B2", roughness=0.84),
        "luz_dia": crear_material_solido(
            "mat_pris_luz_dia",
            "#BAE6FD",
            roughness=0.15,
            emission_hex="#E0F2FE",
            emission_strength=1.4,
        ),
        "luz_techo": crear_material_solido(
            "mat_pris_led",
            "#FEF9C3",
            roughness=0.15,
            emission_hex="#FEF08A",
            emission_strength=2.8,
        ),
        "alarma_roja": crear_material_solido(
            "mat_pris_alarma",
            "#EF4444",
            roughness=0.20,
            emission_hex="#EF4444",
            emission_strength=3.2,
        ),
    }

    # Suelo interior de hormigón pulido (z = 0.0)
    mat_suelo = crear_material_damero(
        "mat_pris_suelo",
        color_a="#94A3B8",
        color_b="#7E8FA6",
        escala_xy=(1.1, 1.1, 1.1),
        roughness=0.62,
    )
    crear_bloque(
        "Prision_Suelo_Interior",
        dims=(14.0, 19.0, 0.14),
        ubicacion=(0.0, 0.9, -0.07),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Franjas amarillas de seguridad delimitando el pasillo central despejado
    for signo, xf in (("Izq", -2.35), ("Der", 2.25)):
        crear_bloque(
            f"Prision_Linea_Seguridad_{signo}",
            dims=(0.16, 16.8, 0.008),
            ubicacion=(xf, 1.0, 0.004),
            material=mats["amarillo_aviso"],
            coleccion=col,
            bevel=0.002,
        )

    x_izq, x_der = -6.60, 6.60
    y_sur, y_norte = -8.20, 10.00
    z_techo = 6.10

    # Paredes exteriores izquierda y derecha del pabellón
    for nom_p, xp in (("Izq", x_izq), ("Der", x_der)):
        crear_bloque(
            f"Prision_Muro_{nom_p}",
            dims=(0.30, 18.6, 6.3),
            ubicacion=(xp, 0.9, 3.15),
            material=mats["hormigon"],
            coleccion=col,
            bevel=0.01,
        )

    # Techo industrial con vigas y luminarias enrejadas (sombra=False)
    crear_bloque(
        "Prision_Techo",
        dims=(13.6, 18.6, 0.22),
        ubicacion=(0.0, 0.9, z_techo + 0.11),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )
    for idx_v, y_v in enumerate((-4.5, -0.5, 3.5, 7.5)):
        crear_bloque(
            f"Prision_Viga_{idx_v}",
            dims=(13.0, 0.28, 0.26),
            ubicacion=(0.0, y_v, z_techo - 0.13),
            material=mats["acero_oscuro"],
            coleccion=col,
            bevel=0.015,
            sombra=False,
        )
        crear_bloque(
            f"Prision_Lampara_{idx_v}",
            dims=(1.35, 0.36, 0.08),
            ubicacion=(0.0, y_v, z_techo - 0.28),
            material=mats["luz_techo"],
            coleccion=col,
            bevel=0.012,
            sombra=False,
        )

    # ZONA IZQUIERDA (PLANO MEDIO): Bloque de celdas en 2 niveles con barrotes
    x_barrotes = -3.45
    tramos_y = ((-5.2, -1.2), (-1.2, 2.8), (2.8, 6.8))
    # Forjado intermedio de separación de celdas (z = 2.95) y pasarela metálica
    crear_bloque(
        "Celdas_Forjado_Nivel2",
        dims=(3.2, 12.6, 0.16),
        ubicacion=(-5.0, 0.8, 2.95),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.015,
    )
    crear_bloque(
        "Celdas_Pasarela_Metal",
        dims=(0.95, 13.4, 0.10),
        ubicacion=(-2.95, 1.2, 2.95),
        material=mats["acero_oscuro"],
        coleccion=col,
        bevel=0.015,
    )
    # Barandilla de la pasarela superior
    crear_bloque(
        "Pasarela_Pasamanos",
        dims=(0.07, 13.4, 0.07),
        ubicacion=(-2.52, 1.2, 3.92),
        material=mats["amarillo_aviso"],
        coleccion=col,
        bevel=0.012,
    )
    for idx_bp, y_bp in enumerate([i * 1.45 - 5.2 for i in range(10)]):
        crear_bloque(
            f"Pasarela_Poste_{idx_bp}",
            dims=(0.06, 0.06, 0.96),
            ubicacion=(-2.52, y_bp, 3.44),
            material=mats["acero_oscuro"],
            coleccion=col,
            bevel=0.008,
        )

    for idx_c, (yi, yf) in enumerate(tramos_y):
        # Tabiques divisorios entre celdas
        crear_bloque(
            f"Tabique_Celda_{idx_c}",
            dims=(3.1, 0.20, 5.9),
            ubicacion=(-5.0, yi, 2.95),
            material=mats["hormigon_osc"],
            coleccion=col,
            bevel=0.01,
        )
        abierta_pb = idx_c == 1
        _construir_tramo_barrotes(
            f"Celda_PB_{idx_c}", x_barrotes, yi + 0.1, yf - 0.1, 0.0, 2.88,
            mats["acero_oscuro"], col, puerta_abierta=abierta_pb,
        )
        _construir_tramo_barrotes(
            f"Celda_PA_{idx_c}", x_barrotes, yi + 0.1, yf - 0.1, 3.03, 2.82,
            mats["acero_oscuro"], col, puerta_abierta=False,
        )
        _construir_interior_celda(f"Int_PB_{idx_c}", (yi + yf) * 0.5, 0.0, mats, col)
        _construir_interior_celda(f"Int_PA_{idx_c}", (yi + yf) * 0.5, 3.03, mats, col)

    crear_bloque(
        "Tabique_Celda_Final",
        dims=(3.1, 0.20, 5.9),
        ubicacion=(-5.0, 6.8, 2.95),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.01,
    )

    # ZONA DERECHA (PRIMER PLANO Y PLANO MEDIO): Puesto de guardia + Comedor
    # Puesto de control del guardia en primer plano derecho
    crear_bloque(
        "Garita_Mostrador",
        dims=(2.10, 0.72, 1.04),
        ubicacion=(4.55, -5.20, 0.52),
        material=mats["azul_gris"],
        coleccion=col,
        bevel=0.024,
    )
    crear_bloque(
        "Garita_Sirena",
        dims=(0.24, 0.24, 0.28),
        ubicacion=(6.25, -5.20, 3.35),
        material=mats["alarma_roja"],
        coleccion=col,
        bevel=0.04,
    )

    # 3 Mesas metálicas de comedor con taburetes y bandejas + ventanilla de cocina
    for idx_m, ym in enumerate((-1.8, 1.8, 5.4)):
        _construir_mesa_comedor(f"Mesa_Comedor_{idx_m}", 4.35, ym, mats, col)

    crear_bloque(
        "Ventanilla_Cocina_Marco",
        dims=(0.18, 2.85, 1.35),
        ubicacion=(x_der - 0.14, 1.80, 1.62),
        material=mats["acero_claro"],
        coleccion=col,
        bevel=0.02,
    )
    crear_bloque(
        "Ventanilla_Cocina_Fondo",
        dims=(0.08, 2.55, 1.05),
        ubicacion=(x_der - 0.20, 1.80, 1.62),
        material=mats["luz_techo"],
        coleccion=col,
        bevel=0.01,
    )

    # ZONA SUR (ENTRADA, visible en contraplano, sombra=False)
    crear_bloque(
        "Prision_Muro_Sur_Izq",
        dims=(4.8, 0.26, 6.3),
        ubicacion=(-4.3, y_sur, 3.15),
        material=mats["hormigon"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Prision_Muro_Sur_Der",
        dims=(4.8, 0.26, 6.3),
        ubicacion=(4.3, y_sur, 3.15),
        material=mats["hormigon"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Prision_Muro_Sur_Sup",
        dims=(4.2, 0.26, 2.6),
        ubicacion=(0.0, y_sur, 5.0),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Prision_Puerta_Blindada_Sur",
        dims=(3.8, 0.14, 3.7),
        ubicacion=(0.0, y_sur + 0.06, 1.85),
        material=mats["azul_gris"],
        coleccion=col,
        bevel=0.02,
        sombra=False,
    )
    crear_texto_3d(
        "Prision_Texto_Bloque",
        "PRISION",
        tamano=0.42,
        ubicacion=(0.0, y_sur + 0.22, 4.35),
        material=mats["amarillo_aviso"],
        coleccion=col,
        rotacion=(math.radians(90.0), 0.0, math.pi),
        extrude=0.025,
    )

    # ZONA FONDO (MURO NORTE CON PORTAL ENREJADO ABIERTO AL PATIO EXTERIOR)
    for signo, x_mn in (("Izq", -4.55), ("Der", 4.55)):
        crear_bloque(
            f"Prision_Muro_Norte_{signo}",
            dims=(4.3, 0.30, 6.3),
            ubicacion=(x_mn, y_norte, 3.15),
            material=mats["hormigon"],
            coleccion=col,
            bevel=0.01,
        )
    crear_bloque(
        "Prision_Muro_Norte_Sup",
        dims=(5.0, 0.30, 2.3),
        ubicacion=(0.0, y_norte, 5.15),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.01,
    )
    crear_texto_3d(
        "Prision_Texto_Patio",
        "PATIO",
        tamano=0.38,
        ubicacion=(0.0, y_norte - 0.20, 4.45),
        material=mats["amarillo_aviso"],
        coleccion=col,
        extrude=0.025,
    )
    # Rejas laterales del gran portón abierto hacia el patio
    for signo, xr_p in (("Izq", -1.95), ("Der", 1.95)):
        _construir_tramo_barrotes(
            f"Porton_Patio_{signo}", xr_p, y_norte - 0.05, y_norte + 0.85, 0.0, 3.95,
            mats["acero_oscuro"], col,
        )

    # PATIO EXTERIOR SOLEADO AL FONDO (y de 10.0 a 24.0)
    crear_bloque(
        "Patio_Suelo",
        dims=(24.0, 16.0, 0.14),
        ubicacion=(0.0, 17.8, -0.08),
        material=mats["arena_patio"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )
    # Canasta de baloncesto en el patio
    crear_cilindro_lowpoly(
        "Patio_Poste_Basket",
        radio_inf=0.07,
        radio_sup=0.06,
        alto=3.15,
        ubicacion=(-1.35, 16.2, 1.575),
        material=mats["acero_oscuro"],
        coleccion=col,
        segmentos=8,
    )
    crear_bloque(
        "Patio_Tablero_Basket",
        dims=(1.25, 0.08, 0.85),
        ubicacion=(-1.35, 15.95, 3.05),
        material=mats["blanco"],
        coleccion=col,
        bevel=0.015,
    )
    crear_cilindro_lowpoly(
        "Patio_Aro_Basket",
        radio_inf=0.24,
        radio_sup=0.24,
        alto=0.05,
        ubicacion=(-1.35, 15.68, 2.78),
        material=mats["naranja_preso"],
        coleccion=col,
        segmentos=12,
    )
    # Banco de pesas en el patio
    crear_bloque(
        "Patio_Banco_Pesas",
        dims=(0.45, 1.35, 0.44),
        ubicacion=(1.65, 14.6, 0.22),
        material=mats["azul_gris"],
        coleccion=col,
        bevel=0.02,
    )
    crear_cilindro_lowpoly(
        "Patio_Barra_Pesas",
        radio_inf=0.03,
        radio_sup=0.03,
        alto=1.75,
        ubicacion=(1.65, 15.1, 0.78),
        material=mats["acero_claro"],
        coleccion=col,
        segmentos=8,
        rotacion=(0.0, math.radians(90.0), 0.0),
    )
    for signo, dx_d in (("Izq", -0.75), ("Der", 0.75)):
        crear_cilindro_lowpoly(
            f"Patio_Disco_Pesa_{signo}",
            radio_inf=0.26,
            radio_sup=0.26,
            alto=0.09,
            ubicacion=(1.65 + dx_d, 15.1, 0.78),
            material=mats["acero_oscuro"],
            coleccion=col,
            segmentos=12,
            rotacion=(0.0, math.radians(90.0), 0.0),
        )

    # Muro perimetral del patio y torre de vigilancia al fondo
    crear_bloque(
        "Patio_Muro_Fondo",
        dims=(24.0, 0.45, 4.2),
        ubicacion=(0.0, 22.5, 2.1),
        material=mats["hormigon"],
        coleccion=col,
        bevel=0.02,
    )
    crear_bloque(
        "Patio_Torre_Fuste",
        dims=(1.85, 1.85, 6.2),
        ubicacion=(3.4, 21.2, 3.1),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.03,
    )
    crear_bloque(
        "Patio_Torre_Cabina",
        dims=(2.45, 2.45, 1.65),
        ubicacion=(3.4, 21.2, 6.85),
        material=mats["azul_gris"],
        coleccion=col,
        bevel=0.03,
    )
    crear_nube_lowpoly("Patio_Nube_1", -1.5, 25.0, 8.2, escala=1.15, coleccion=col, frame_fin=frame_fin)

    # Luz interior suave del pabellón (sin sombras para máxima velocidad en CPU)
    luz_area = bpy.data.lights.new(name="Luz_Pabellon_Prision", type="AREA")
    luz_area.energy = 210.0
    luz_area.color = (0.94, 0.96, 1.0)
    luz_area.size = 6.0
    luz_area.use_shadow = False
    luz_obj = bpy.data.objects.new("Luz_Pabellon_Prision", luz_area)
    luz_obj.location = (0.0, 1.0, z_techo - 0.45)
    col.objects.link(luz_obj)

    return {
        "modo_luz": "interior",
        "objetos": {},
        "camaras": CAMARAS_PRISION,
        "limites_camara": LIMITES_CAMARA_PRISION,
    }

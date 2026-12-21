"""
prision.py
Escenario amplio 'prision' estilo Roblox low-poly (muy espacioso para planos generales 9:16):
- Gran pabellón interior (18.8 m de ancho x 25.6 m de largo x 7.9 m de techo) con pasillo central
  muy despejado para retroceder la cámara sin chocar con muros ni barrotes.
- Primer plano: entrada blindada 'PRISION', puesto de control del guardia con sirena, portátil, linterna,
  llave, perchero, estanterías de expedientes/cajas, alfombra de control y pósters de normas.
- Plano medio: bloque de 4 celdas por planta (2 niveles) a la izquierda con literas y lavabos, y gran zona
  de comedor/recreo a la derecha con 4 mesas metálicas, bandejas, pizzas, estantería de biblioteca,
  plantas resistentes y luminarias industriales colgantes.
- Fondo: gran portal enrejado abierto al patio exterior soleado con canasta de baloncesto, banco de pesas,
  muro perimetral y torre de vigilancia.
Reutiliza materiales compartidos para máximo rendimiento en CPU/EEVEE.
"""

import math
import bpy
from ..props import crear_prop
from .constructores import (
    configurar_cielo_gradiente,
    construir_alfombra,
    construir_cajas_madera,
    construir_cuadro_pared,
    construir_estanteria_interior,
    construir_lampara_colgante,
    construir_mesa_auxiliar,
    construir_papelera_urbana,
    construir_perchero_pie,
    construir_planta_maceta,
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


def _construir_interior_celda(prefijo, y_centro, z_base, mats, coleccion, x_fondo=-9.40):
    """Litera metálica con colchones, ventana alta con barrotes y lavabo de acero."""
    x_lit = x_fondo + 1.05
    for nivel, dz in enumerate((0.42, 1.38)):
        crear_bloque(
            f"{prefijo}_Bastidor_{nivel}",
            dims=(1.55, 0.88, 0.08),
            ubicacion=(x_lit, y_centro - 0.65, z_base + dz),
            material=mats["acero_oscuro"],
            coleccion=coleccion,
            bevel=0.012,
        )
        crear_bloque(
            f"{prefijo}_Colchon_{nivel}",
            dims=(1.46, 0.80, 0.12),
            ubicacion=(x_lit, y_centro - 0.65, z_base + dz + 0.09),
            material=mats["naranja_preso"] if nivel == 0 else mats["azul_gris"],
            coleccion=coleccion,
            bevel=0.025,
        )
        crear_bloque(
            f"{prefijo}_Almohada_{nivel}",
            dims=(0.32, 0.56, 0.09),
            ubicacion=(x_lit - 0.50, y_centro - 0.65, z_base + dz + 0.17),
            material=mats["blanco"],
            coleccion=coleccion,
            bevel=0.02,
        )
    for idx_p, (dx, dy) in enumerate(((x_lit - 0.70, -1.04), (x_lit + 0.70, -1.04), (x_lit - 0.70, -0.26), (x_lit + 0.70, -0.26))):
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
        ubicacion=(x_fondo + 0.45, y_centro + 0.95, z_base + 0.39),
        material=mats["acero_claro"],
        coleccion=coleccion,
        bevel=0.02,
    )
    # Ventanuco luminoso alto en el muro exterior
    crear_bloque(
        f"{prefijo}_Ventanuco",
        dims=(0.06, 0.86, 0.48),
        ubicacion=(x_fondo + 0.16, y_centro + 0.35, z_base + 2.05),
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

    # Dimensiones del pabellón interior muy ampliadas: X de -9.40 a +9.40 (18.8m), Y de -13.60 a +12.00 (25.6m), Z = 7.90m
    x_izq, x_der = -9.40, 9.40
    y_sur, y_norte = -13.60, 12.00
    z_techo = 7.90
    y_centro_pab = (y_sur + y_norte) * 0.5  # -0.80
    ancho_pab = x_der - x_izq + 0.40
    largo_pab = y_norte - y_sur + 0.40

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
        dims=(26.0, 32.0, 0.14),
        ubicacion=(0.0, y_centro_pab, -0.07),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Franjas amarillas de seguridad delimitando el gran pasillo central despejado + alfombras de control/lectura
    for signo, xf in (("Izq", -3.95), ("Der", 3.65)):
        crear_bloque(
            f"Prision_Linea_Seguridad_{signo}",
            dims=(0.18, largo_pab - 2.4, 0.008),
            ubicacion=(xf, y_centro_pab, 0.004),
            material=mats["amarillo_aviso"],
            coleccion=col,
            bevel=0.002,
        )
    construir_alfombra(
        "Prision_Alfombra_Entrada",
        x=0.0,
        y=-11.60,
        ancho=3.20,
        largo=1.90,
        coleccion=col,
        color_borde="#FACC15",
        color_centro="#334155",
    )
    construir_alfombra(
        "Prision_Alfombra_Biblioteca",
        x=6.85,
        y=9.40,
        ancho=2.80,
        largo=2.60,
        coleccion=col,
        color_borde="#CBD5E1",
        color_centro="#1E3A8A",
    )

    # Paredes exteriores izquierda y derecha del pabellón
    for nom_p, xp in (("Izq", x_izq), ("Der", x_der)):
        crear_bloque(
            f"Prision_Muro_{nom_p}",
            dims=(0.32, largo_pab, z_techo + 0.4),
            ubicacion=(xp, y_centro_pab, (z_techo + 0.4) * 0.5),
            material=mats["hormigon"],
            coleccion=col,
            bevel=0.01,
        )

    # Techo industrial alto (7.90 m) con vigas y luminarias colgantes enrejadas (sombra=False)
    crear_bloque(
        "Prision_Techo",
        dims=(ancho_pab + 0.2, largo_pab, 0.24),
        ubicacion=(0.0, y_centro_pab, z_techo + 0.12),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )
    for idx_v, y_v in enumerate((-10.5, -6.0, -1.5, 3.0, 7.5)):
        crear_bloque(
            f"Prision_Viga_{idx_v}",
            dims=(ancho_pab - 0.4, 0.30, 0.28),
            ubicacion=(0.0, y_v, z_techo - 0.14),
            material=mats["acero_oscuro"],
            coleccion=col,
            bevel=0.015,
            sombra=False,
        )
        crear_bloque(
            f"Prision_Lampara_{idx_v}",
            dims=(1.85, 0.40, 0.08),
            ubicacion=(0.0, y_v, z_techo - 0.30),
            material=mats["luz_techo"],
            coleccion=col,
            bevel=0.012,
            sombra=False,
        )
        construir_lampara_colgante(
            f"Prision_Foco_Comedor_{idx_v}",
            x=6.15,
            y=y_v,
            z_techo=z_techo,
            z_pantalla=5.65,
            color_pantalla="#334155",
            coleccion=col,
            con_luz=False,
        )

    # ZONA IZQUIERDA (PLANO MEDIO): Bloque de 4 celdas por planta (2 niveles) retranqueado a x = -5.85
    x_barrotes = -5.85
    tramos_y = ((-9.2, -5.2), (-5.2, -1.2), (-1.2, 2.8), (2.8, 6.8))
    y_med_celdas = -1.2
    largo_bloque_celdas = 16.4

    crear_bloque(
        "Celdas_Forjado_Nivel2",
        dims=(3.55, largo_bloque_celdas, 0.16),
        ubicacion=(-7.62, y_med_celdas, 3.05),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.015,
    )
    crear_bloque(
        "Celdas_Techo_Bloque",
        dims=(3.55, largo_bloque_celdas, 0.18),
        ubicacion=(-7.62, y_med_celdas, 6.10),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.015,
    )
    crear_bloque(
        "Celdas_Pasarela_Metal",
        dims=(1.15, largo_bloque_celdas + 0.8, 0.10),
        ubicacion=(-5.22, y_med_celdas, 3.05),
        material=mats["acero_oscuro"],
        coleccion=col,
        bevel=0.015,
    )
    crear_bloque(
        "Pasarela_Pasamanos",
        dims=(0.07, largo_bloque_celdas + 0.8, 0.07),
        ubicacion=(-4.68, y_med_celdas, 4.02),
        material=mats["amarillo_aviso"],
        coleccion=col,
        bevel=0.012,
    )
    for idx_bp, y_bp in enumerate([i * 1.45 - 9.4 for i in range(13)]):
        crear_bloque(
            f"Pasarela_Poste_{idx_bp}",
            dims=(0.06, 0.06, 0.96),
            ubicacion=(-4.68, y_bp, 3.54),
            material=mats["acero_oscuro"],
            coleccion=col,
            bevel=0.008,
        )

    for idx_c, (yi, yf) in enumerate(tramos_y):
        crear_bloque(
            f"Tabique_Celda_{idx_c}",
            dims=(3.45, 0.20, 6.10),
            ubicacion=(-7.62, yi, 3.05),
            material=mats["hormigon_osc"],
            coleccion=col,
            bevel=0.01,
        )
        abierta_pb = idx_c == 2
        _construir_tramo_barrotes(
            f"Celda_PB_{idx_c}", x_barrotes, yi + 0.1, yf - 0.1, 0.0, 2.98,
            mats["acero_oscuro"], col, puerta_abierta=abierta_pb,
        )
        _construir_tramo_barrotes(
            f"Celda_PA_{idx_c}", x_barrotes, yi + 0.1, yf - 0.1, 3.13, 2.90,
            mats["acero_oscuro"], col, puerta_abierta=False,
        )
        _construir_interior_celda(f"Int_PB_{idx_c}", (yi + yf) * 0.5, 0.0, mats, col, x_fondo=x_izq)
        _construir_interior_celda(f"Int_PA_{idx_c}", (yi + yf) * 0.5, 3.13, mats, col, x_fondo=x_izq)

    crear_bloque(
        "Tabique_Celda_Final",
        dims=(3.45, 0.20, 6.10),
        ubicacion=(-7.62, 6.8, 3.05),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.01,
    )

    # ZONA DERECHA (PRIMER PLANO Y PLANO MEDIO): Puesto de guardia equipado + Comedor amplio + Rincón de biblioteca
    crear_bloque(
        "Garita_Mostrador",
        dims=(2.45, 0.78, 1.06),
        ubicacion=(6.15, -6.20, 0.53),
        material=mats["azul_gris"],
        coleccion=col,
        bevel=0.024,
    )
    crear_bloque(
        "Garita_Sirena",
        dims=(0.26, 0.26, 0.30),
        ubicacion=(x_der - 0.35, -6.20, 3.65),
        material=mats["alarma_roja"],
        coleccion=col,
        bevel=0.04,
    )
    # Props reutilizados en el puesto de control del guardia (portátil, linterna, llave, silla)
    crear_prop("portatil", coleccion=col, ubicacion=(5.85, -6.18, 1.06), rotacion_z_deg=180.0, escala=0.95, prefijo_nombre="Pris_Prop_Portatil")
    crear_prop("linterna", coleccion=col, ubicacion=(6.55, -6.15, 1.06), rotacion_z_deg=35.0, escala=1.0, prefijo_nombre="Pris_Prop_Linterna")
    crear_prop("llave", coleccion=col, ubicacion=(6.95, -6.22, 1.06), rotacion_z_deg=-25.0, escala=1.0, prefijo_nombre="Pris_Prop_Llave")
    crear_prop("silla", coleccion=col, ubicacion=(6.15, -7.10, 0.0), rotacion_z_deg=0.0, escala=1.0, prefijo_nombre="Pris_Prop_SillaGuardia")

    construir_perchero_pie("Pris_Perchero_Guardia", x=8.25, y=-7.85, coleccion=col, color_madera="#334155", color_prenda="#1E3A8A")
    construir_estanteria_interior("Pris_Estanteria_Guardia", x=x_der - 0.38, y=-9.60, coleccion=col, rot_z_deg=90.0, ancho=1.65, alto=2.25, color_madera="#475569", semilla=0)
    construir_cajas_madera("Pris_Cajas_Suministros", x=8.10, y=-11.80, coleccion=col, rot_z_deg=16.0, cantidad=3)
    construir_papelera_urbana("Pris_Papelera_Guardia", x=4.65, y=-6.25, coleccion=col, color_cuerpo="#334155")

    # 4 Mesas metálicas de comedor con taburetes, bandejas y pizzas reutilizadas + ventanilla de cocina
    for idx_m, ym in enumerate((-2.8, 0.6, 4.0, 7.2)):
        _construir_mesa_comedor(f"Mesa_Comedor_{idx_m}", 6.25, ym, mats, col)
    crear_prop("pizza", coleccion=col, ubicacion=(6.25, 0.60, 0.80), escala=0.92, prefijo_nombre="Pris_Prop_Pizza_1")
    crear_prop("hamburguesa", coleccion=col, ubicacion=(6.25, 4.05, 0.80), escala=0.92, prefijo_nombre="Pris_Prop_Burger_1")

    crear_bloque(
        "Ventanilla_Cocina_Marco",
        dims=(0.18, 3.40, 1.45),
        ubicacion=(x_der - 0.14, 2.20, 1.68),
        material=mats["acero_claro"],
        coleccion=col,
        bevel=0.02,
    )
    crear_bloque(
        "Ventanilla_Cocina_Fondo",
        dims=(0.08, 3.10, 1.15),
        ubicacion=(x_der - 0.20, 2.20, 1.68),
        material=mats["luz_techo"],
        coleccion=col,
        bevel=0.01,
    )

    # Rincón de biblioteca/lectura y plantas resistentes en las esquinas amplias del pabellón
    construir_estanteria_interior("Pris_Estanteria_Biblioteca", x=7.45, y=y_norte - 0.40, coleccion=col, rot_z_deg=0.0, ancho=1.70, alto=2.25, color_madera="#64748B", semilla=3)
    construir_mesa_auxiliar("Pris_Mesa_Aux_Biblio", x=8.35, y=9.40, coleccion=col, rot_z_deg=-90.0, color_madera="#64748B")
    construir_planta_maceta("Pris_Planta_1", x=8.35, y=-4.20, z_base=0.0, coleccion=col, escala=1.10, color_flor="#FACC15")
    construir_planta_maceta("Pris_Planta_2", x=-4.85, y=10.80, z_base=0.0, coleccion=col, escala=1.12, color_flor="#F97316")

    # Pósters de reglamento / avisos en las paredes de hormigón
    for idx_cp, (xcp, ycp, zcp, eje_cp, sig_cp, som_cp) in enumerate((
        (x_der - 0.16, -2.20, 3.15, "X", -1.0, True),
        (x_der - 0.16, 6.40, 3.15, "X", -1.0, True),
        (-6.20, y_norte - 0.18, 3.20, "Y", 1.0, True),
        (-5.80, y_sur + 0.18, 3.10, "Y", -1.0, False),
        (5.80, y_sur + 0.18, 3.10, "Y", -1.0, False),
    )):
        construir_cuadro_pared(
            f"Pris_Cartel_Normas_{idx_cp}",
            x=xcp,
            y=ycp,
            z=zcp,
            ancho=1.65,
            alto=1.10,
            coleccion=col,
            eje_pared=eje_cp,
            signo_interior=sig_cp,
            color_marco="#1E293B",
            color_fondo="#FACC15" if idx_cp % 2 == 0 else "#334155",
            color_acento="#EF4444",
            sombra=som_cp,
        )

    # ZONA SUR (ENTRADA muy alejada, visible en contraplano, sombra=False)
    crear_bloque(
        "Prision_Muro_Sur_Izq",
        dims=(7.6, 0.28, z_techo + 0.4),
        ubicacion=(-5.8, y_sur, (z_techo + 0.4) * 0.5),
        material=mats["hormigon"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Prision_Muro_Sur_Der",
        dims=(7.6, 0.28, z_techo + 0.4),
        ubicacion=(5.8, y_sur, (z_techo + 0.4) * 0.5),
        material=mats["hormigon"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Prision_Muro_Sur_Sup",
        dims=(4.4, 0.28, z_techo - 3.60),
        ubicacion=(0.0, y_sur, 3.80 + (z_techo - 3.60) * 0.5),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Prision_Puerta_Blindada_Sur",
        dims=(4.0, 0.14, 3.8),
        ubicacion=(0.0, y_sur + 0.06, 1.90),
        material=mats["azul_gris"],
        coleccion=col,
        bevel=0.02,
        sombra=False,
    )
    crear_texto_3d(
        "Prision_Texto_Bloque",
        "PRISION",
        tamano=0.46,
        ubicacion=(0.0, y_sur + 0.22, 4.55),
        material=mats["amarillo_aviso"],
        coleccion=col,
        rotacion=(math.radians(90.0), 0.0, math.pi),
        extrude=0.025,
    )

    # ZONA FONDO (MURO NORTE CON PORTAL ENREJADO ABIERTO AL PATIO EXTERIOR)
    for signo, x_mn in (("Izq", -6.05), ("Der", 6.05)):
        crear_bloque(
            f"Prision_Muro_Norte_{signo}",
            dims=(7.1, 0.30, z_techo + 0.4),
            ubicacion=(x_mn, y_norte, (z_techo + 0.4) * 0.5),
            material=mats["hormigon"],
            coleccion=col,
            bevel=0.01,
        )
    crear_bloque(
        "Prision_Muro_Norte_Sup",
        dims=(5.4, 0.30, z_techo - 3.90),
        ubicacion=(0.0, y_norte, 4.05 + (z_techo - 3.90) * 0.5),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.01,
    )
    crear_texto_3d(
        "Prision_Texto_Patio",
        "PATIO",
        tamano=0.42,
        ubicacion=(0.0, y_norte - 0.20, 4.65),
        material=mats["amarillo_aviso"],
        coleccion=col,
        extrude=0.025,
    )
    for signo, xr_p in (("Izq", -2.45), ("Der", 2.45)):
        _construir_tramo_barrotes(
            f"Porton_Patio_{signo}", xr_p, y_norte - 0.05, y_norte + 0.85, 0.0, 4.05,
            mats["acero_oscuro"], col,
        )

    # PATIO EXTERIOR SOLEADO AL FONDO (y de 12.0 a 28.0)
    crear_bloque(
        "Patio_Suelo",
        dims=(30.0, 18.0, 0.14),
        ubicacion=(0.0, 20.5, -0.08),
        material=mats["arena_patio"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )
    crear_cilindro_lowpoly(
        "Patio_Poste_Basket",
        radio_inf=0.07,
        radio_sup=0.06,
        alto=3.15,
        ubicacion=(-1.55, 18.6, 1.575),
        material=mats["acero_oscuro"],
        coleccion=col,
        segmentos=8,
    )
    crear_bloque(
        "Patio_Tablero_Basket",
        dims=(1.25, 0.08, 0.85),
        ubicacion=(-1.55, 18.35, 3.05),
        material=mats["blanco"],
        coleccion=col,
        bevel=0.015,
    )
    crear_cilindro_lowpoly(
        "Patio_Aro_Basket",
        radio_inf=0.24,
        radio_sup=0.24,
        alto=0.05,
        ubicacion=(-1.55, 18.08, 2.78),
        material=mats["naranja_preso"],
        coleccion=col,
        segmentos=12,
    )
    crear_prop("pelota", coleccion=col, ubicacion=(-1.15, 17.30, 0.0), escala=1.05, prefijo_nombre="Patio_Prop_Pelota")

    crear_bloque(
        "Patio_Banco_Pesas",
        dims=(0.45, 1.35, 0.44),
        ubicacion=(1.85, 16.8, 0.22),
        material=mats["azul_gris"],
        coleccion=col,
        bevel=0.02,
    )
    crear_cilindro_lowpoly(
        "Patio_Barra_Pesas",
        radio_inf=0.03,
        radio_sup=0.03,
        alto=1.75,
        ubicacion=(1.85, 17.3, 0.78),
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
            ubicacion=(1.85 + dx_d, 17.3, 0.78),
            material=mats["acero_oscuro"],
            coleccion=col,
            segmentos=12,
            rotacion=(0.0, math.radians(90.0), 0.0),
        )

    crear_bloque(
        "Patio_Muro_Fondo",
        dims=(30.0, 0.45, 4.4),
        ubicacion=(0.0, 26.2, 2.2),
        material=mats["hormigon"],
        coleccion=col,
        bevel=0.02,
    )
    crear_bloque(
        "Patio_Torre_Fuste",
        dims=(1.85, 1.85, 6.4),
        ubicacion=(4.2, 24.8, 3.2),
        material=mats["hormigon_osc"],
        coleccion=col,
        bevel=0.03,
    )
    crear_bloque(
        "Patio_Torre_Cabina",
        dims=(2.45, 2.45, 1.65),
        ubicacion=(4.2, 24.8, 7.05),
        material=mats["azul_gris"],
        coleccion=col,
        bevel=0.03,
    )
    crear_nube_lowpoly("Patio_Nube_1", -1.5, 28.0, 8.8, escala=1.20, coleccion=col, frame_fin=frame_fin)

    # Luz interior suave del pabellón ampliado (sin sombras para máxima velocidad en CPU)
    luz_area = bpy.data.lights.new(name="Luz_Pabellon_Prision", type="AREA")
    luz_area.energy = 280.0
    luz_area.color = (0.94, 0.96, 1.0)
    luz_area.size = 8.8
    luz_area.use_shadow = False
    luz_obj = bpy.data.objects.new("Luz_Pabellon_Prision", luz_area)
    luz_obj.location = (0.0, 0.0, z_techo - 0.55)
    col.objects.link(luz_obj)

    return {
        "modo_luz": "interior",
        "objetos": {},
        "camaras": CAMARAS_PRISION,
        "limites_camara": LIMITES_CAMARA_PRISION,
    }

"""
parque.py
Escenario exterior amplio 'parque' estilo Roblox low-poly:
- Primer plano: paseo de entrada con pórtico 'PARQUE' al sur (para contraplano), parterres floridos, papeleras, bancos y farolas exteriores.
- Plano medio: cruce de caminos de piedra que desemboca en una gran plaza octogonal con Fuente Central monumental escalonada y agua turquesa, rodeada de bancos de madera/forja, farolas y carrito de helados.
- Fondo: avenida arbolada con árboles variados (frondosos, pinos bloque, cerezos rosas y otoñales), glorieta/quiosco blanco al fondo, colinas 360° y nubes animadas.
Reutiliza materiales compartidos para máximo rendimiento en CPU/EEVEE.
"""

import math
import bpy
from .constructores import (
    configurar_cielo_gradiente,
    construir_arbol_lowpoly,
    construir_arbusto,
    construir_farola,
    crear_bloque,
    crear_cilindro_lowpoly,
    crear_material_damero,
    crear_material_solido,
    crear_nube_lowpoly,
    crear_texto_3d,
)

CAMARAS_PARQUE = {
    "plano_general": {
        "posicion": (0.85, -7.85, 2.72),
        "objetivo": (-0.10, 3.85, 1.45),
        "lens": 25.0,
        "peso_enfoque": 0.35,
    },
    "entrada": {
        "posicion": (-1.35, -9.15, 1.72),
        "objetivo": (0.0, 3.40, 1.42),
        "lens": 28.0,
        "peso_enfoque": 0.45,
    },
    "fuente": {
        "posicion": (2.45, -1.75, 1.66),
        "objetivo": (0.0, 4.35, 1.38),
        "lens": 29.5,
        "peso_enfoque": 0.35,
    },
    "paseo_bancos": {
        "posicion": (-2.65, -3.45, 1.54),
        "objetivo": (-1.15, 2.60, 1.38),
        "lens": 31.0,
        "peso_enfoque": 0.45,
    },
    "contraplano": {
        "posicion": (1.35, 7.75, 1.92),
        "objetivo": (0.0, -0.45, 1.35),
        "lens": 27.5,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (5.20, -5.85, 4.55),
        "objetivo": (-0.20, 3.25, 1.32),
        "lens": 25.0,
        "peso_enfoque": 0.35,
    },
    "lateral_bajo": {
        "posicion": (-3.55, 0.15, 0.86),
        "objetivo": (0.35, 3.65, 1.44),
        "lens": 29.5,
        "peso_enfoque": 0.50,
    },
}


def _construir_banco_madera(prefijo, x, y, coleccion, rot_z_deg=0.0):
    """Banco de parque con listones de madera cálida biselados y patas de hierro forjado."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_madera = crear_material_solido("mat_banco_mad_parque", "#B46934", roughness=0.52)
    mat_hierro = crear_material_solido("mat_banco_fe_parque", "#1E293B", roughness=0.42, metallic=0.65)

    ancho_b = 1.56
    for idx_s, dy_s in enumerate((-0.16, 0.0, 0.16)):
        crear_bloque(
            f"{prefijo}_Liston_Asiento_{idx_s}",
            dims=(ancho_b, 0.13, 0.045),
            ubicacion=(0.0, dy_s, 0.44),
            material=mat_madera,
            coleccion=coleccion,
            bevel=0.012,
            padre=raiz,
        )
    for idx_r, (zr, yr) in enumerate(((0.66, 0.24), (0.82, 0.27))):
        crear_bloque(
            f"{prefijo}_Liston_Respaldo_{idx_r}",
            dims=(ancho_b, 0.045, 0.13),
            ubicacion=(0.0, yr, zr),
            material=mat_madera,
            coleccion=coleccion,
            bevel=0.012,
            rotacion=(math.radians(-12.0), 0.0, 0.0),
            padre=raiz,
        )

    for idx_l, dx_l in enumerate((-0.64, 0.64)):
        crear_bloque(
            f"{prefijo}_Pata_Del_{idx_l}",
            dims=(0.065, 0.075, 0.44),
            ubicacion=(dx_l, -0.17, 0.22),
            material=mat_hierro,
            coleccion=coleccion,
            bevel=0.014,
            padre=raiz,
        )
        crear_bloque(
            f"{prefijo}_Pata_Tras_{idx_l}",
            dims=(0.065, 0.075, 0.88),
            ubicacion=(dx_l, 0.23, 0.44),
            material=mat_hierro,
            coleccion=coleccion,
            bevel=0.014,
            rotacion=(math.radians(-6.0), 0.0, 0.0),
            padre=raiz,
        )
        crear_bloque(
            f"{prefijo}_Apoyabrazo_{idx_l}",
            dims=(0.07, 0.44, 0.055),
            ubicacion=(dx_l, 0.03, 0.60),
            material=mat_hierro,
            coleccion=coleccion,
            bevel=0.014,
            padre=raiz,
        )


def _construir_fuente_central(fx, fy, mats, coleccion):
    """Fuente monumental octogonal de 3 niveles con agua turquesa, chorros y espuma."""
    # Escalón perimetral y vaso principal octogonal
    crear_cilindro_lowpoly(
        "Fuente_Escalon_Base",
        radio_inf=2.18,
        radio_sup=2.12,
        alto=0.14,
        ubicacion=(fx, fy, 0.07),
        material=mats["piedra_clara"],
        coleccion=coleccion,
        segmentos=12,
        bevel=0.02,
    )
    crear_cilindro_lowpoly(
        "Fuente_Vaso_Exterior",
        radio_inf=1.92,
        radio_sup=1.96,
        alto=0.42,
        ubicacion=(fx, fy, 0.28),
        material=mats["piedra_media"],
        coleccion=coleccion,
        segmentos=12,
        bevel=0.025,
    )
    crear_cilindro_lowpoly(
        "Fuente_Agua_Principal",
        radio_inf=1.78,
        radio_sup=1.78,
        alto=0.10,
        ubicacion=(fx, fy, 0.48),
        material=mats["agua"],
        coleccion=coleccion,
        segmentos=12,
        bevel=0.005,
    )
    # Columna central y platos escalonados
    crear_cilindro_lowpoly(
        "Fuente_Pedestal_Inf",
        radio_inf=0.46,
        radio_sup=0.34,
        alto=0.85,
        ubicacion=(fx, fy, 0.85),
        material=mats["piedra_clara"],
        coleccion=coleccion,
        segmentos=10,
        bevel=0.02,
    )
    crear_cilindro_lowpoly(
        "Fuente_Plato_Medio",
        radio_inf=0.52,
        radio_sup=0.98,
        alto=0.22,
        ubicacion=(fx, fy, 1.32),
        material=mats["piedra_clara"],
        coleccion=coleccion,
        segmentos=12,
        bevel=0.02,
    )
    crear_cilindro_lowpoly(
        "Fuente_Agua_Media",
        radio_inf=0.86,
        radio_sup=0.86,
        alto=0.05,
        ubicacion=(fx, fy, 1.42),
        material=mats["agua"],
        coleccion=coleccion,
        segmentos=12,
    )
    crear_cilindro_lowpoly(
        "Fuente_Pedestal_Sup",
        radio_inf=0.26,
        radio_sup=0.20,
        alto=0.62,
        ubicacion=(fx, fy, 1.72),
        material=mats["piedra_clara"],
        coleccion=coleccion,
        segmentos=10,
    )
    crear_cilindro_lowpoly(
        "Fuente_Plato_Superior",
        radio_inf=0.30,
        radio_sup=0.54,
        alto=0.16,
        ubicacion=(fx, fy, 2.04),
        material=mats["piedra_clara"],
        coleccion=coleccion,
        segmentos=10,
        bevel=0.015,
    )
    crear_cilindro_lowpoly(
        "Fuente_Pinaculo_Oro",
        radio_inf=0.12,
        radio_sup=0.03,
        alto=0.34,
        ubicacion=(fx, fy, 2.28),
        material=mats["oro"],
        coleccion=coleccion,
        segmentos=8,
    )
    # Chorros de agua cristalinos cayendo entre platos
    crear_cilindro_lowpoly(
        "Fuente_Chorro_Cumbre",
        radio_inf=0.09,
        radio_sup=0.16,
        alto=0.52,
        ubicacion=(fx, fy, 2.52),
        material=mats["espuma_agua"],
        coleccion=coleccion,
        segmentos=8,
    )
    for k in range(6):
        ang = (k / 6.0) * 2.0 * math.pi
        crear_bloque(
            f"Fuente_Cascada_{k}",
            dims=(0.10, 0.08, 0.86),
            ubicacion=(fx + math.cos(ang) * 0.96, fy + math.sin(ang) * 0.96, 0.92),
            material=mats["espuma_agua"],
            coleccion=coleccion,
            bevel=0.02,
            rotacion=(0.0, 0.0, ang),
        )


def _construir_glorieta_fondo(gx, gy, mats, coleccion):
    """Quiosco / glorieta blanca con tejado hexagonal al fondo de la avenida del parque."""
    crear_cilindro_lowpoly(
        "Glorieta_Base",
        radio_inf=2.25,
        radio_sup=2.20,
        alto=0.22,
        ubicacion=(gx, gy, 0.11),
        material=mats["piedra_clara"],
        coleccion=coleccion,
        segmentos=8,
        bevel=0.02,
    )
    for k in range(6):
        ang = (k / 6.0) * 2.0 * math.pi
        crear_cilindro_lowpoly(
            f"Glorieta_Columna_{k}",
            radio_inf=0.10,
            radio_sup=0.09,
            alto=2.45,
            ubicacion=(gx + math.cos(ang) * 1.85, gy + math.sin(ang) * 1.85, 1.44),
            material=mats["blanco"],
            coleccion=coleccion,
            segmentos=8,
        )
    crear_cilindro_lowpoly(
        "Glorieta_Cupula",
        radio_inf=2.45,
        radio_sup=0.12,
        alto=1.15,
        ubicacion=(gx, gy, 3.22),
        material=mats["tejado_coral"],
        coleccion=coleccion,
        segmentos=8,
        bevel=0.03,
    )


def construir_escenario_parque(frame_fin=72):
    col = bpy.data.collections.new("Escenario_Parque")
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
        intensidad=1.16,
    )

    mats = {
        "arena_camino": crear_material_solido("mat_parque_arena", "#E7D8C9", roughness=0.80),
        "piedra_clara": crear_material_solido("mat_parque_piedra_cl", "#E2E8F0", roughness=0.62),
        "piedra_media": crear_material_solido("mat_parque_piedra_md", "#CBD5E1", roughness=0.66),
        "piedra_oscura": crear_material_solido("mat_parque_piedra_os", "#94A3B8", roughness=0.68),
        "colina_1": crear_material_solido("mat_parque_col1", "#4ADE80", roughness=0.85),
        "colina_2": crear_material_solido("mat_parque_col2", "#22C55E", roughness=0.85),
        "agua": crear_material_solido(
            "mat_parque_agua",
            "#38BDF8",
            roughness=0.16,
            emission_hex="#7DD3FC",
            emission_strength=0.35,
        ),
        "espuma_agua": crear_material_solido(
            "mat_parque_espuma",
            "#E0F2FE",
            roughness=0.25,
            emission_hex="#FFFFFF",
            emission_strength=0.55,
        ),
        "oro": crear_material_solido("mat_parque_oro", "#EAB308", roughness=0.34, metallic=0.78),
        "blanco": crear_material_solido("mat_parque_blanco", "#F8FAFC", roughness=0.48),
        "tejado_coral": crear_material_solido("mat_parque_coral", "#EF4444", roughness=0.50),
        "hierro": crear_material_solido("mat_parque_fe", "#1E293B", roughness=0.42, metallic=0.65),
    }

    # Pradera amplia de césped luminoso (72m x 72m)
    mat_cesped = crear_material_damero(
        "mat_cesped_parque",
        color_a="#52C447",
        color_b="#42B238",
        escala_xy=(0.9, 0.9, 0.9),
        roughness=0.82,
    )
    crear_bloque(
        "Parque_Cesped",
        dims=(74.0, 74.0, 0.16),
        ubicacion=(0.0, 4.0, -0.08),
        material=mat_cesped,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Colinas suaves tanto al norte (fondo) como al sur (para contraplano limpio)
    for idx_h, (hx, hy, aw, ah, mh) in enumerate([
        (-8.5, 22.0, 17.0, 3.2, mats["colina_1"]),
        (2.0, 23.5, 20.0, 3.8, mats["colina_2"]),
        (12.5, 21.5, 16.0, 3.0, mats["colina_1"]),
        (-7.0, -18.5, 18.0, 2.9, mats["colina_2"]),
        (6.5, -19.0, 19.0, 3.1, mats["colina_1"]),
    ]):
        crear_bloque(
            f"Parque_Colina_{idx_h}",
            dims=(aw, 6.2, ah),
            ubicacion=(hx, hy, ah * 0.34),
            material=mh,
            coleccion=col,
            bevel=0.90,
            segments=4,
        )

    # 1. CAMINOS AMPLIOS Y GRAN PLAZA CENTRAL (enrasados en z = 0.0)
    # Paseo transversal de primer plano, avenida norte-sur y plaza octogonal alrededor de (0, 4.35)
    crear_bloque(
        "Parque_Paseo_Transversal",
        dims=(28.0, 2.65, 0.04),
        ubicacion=(0.0, 0.0, -0.018),
        material=mats["arena_camino"],
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Parque_Avenida_Central",
        dims=(2.85, 25.0, 0.04),
        ubicacion=(0.0, 1.5, -0.018),
        material=mats["arena_camino"],
        coleccion=col,
        bevel=0.01,
    )
    crear_cilindro_lowpoly(
        "Parque_Plaza_Central",
        radio_inf=4.65,
        radio_sup=4.65,
        alto=0.042,
        ubicacion=(0.0, 4.35, -0.017),
        material=mats["piedra_clara"],
        coleccion=col,
        segmentos=16,
        bevel=0.01,
    )

    # Losas decorativas de piedra repartidas por los paseos
    mats_piedra = (mats["piedra_clara"], mats["piedra_media"], mats["piedra_oscura"])
    idx_losa = 0
    for x_p in [i * 1.05 for i in range(-10, 11)]:
        for fila_off, y_p in enumerate((-0.72, 0.0, 0.72)):
            crear_bloque(
                f"Parque_Losa_H_{idx_losa}",
                dims=(0.78, 0.62, 0.020),
                ubicacion=(x_p + (0.15 if fila_off == 1 else -0.10), y_p, 0.002),
                material=mats_piedra[(idx_losa + fila_off) % 3],
                coleccion=col,
                bevel=0.008,
            )
            idx_losa += 1

    for y_p in [-9.5 + i * 1.15 for i in range(19)]:
        if 1.0 <= y_p <= 7.8:
            continue  # La plaza circular ya tiene pavimento propio
        for fila_off, x_p in enumerate((-0.75, 0.0, 0.75)):
            crear_bloque(
                f"Parque_Losa_V_{idx_losa}",
                dims=(0.64, 0.82, 0.020),
                ubicacion=(x_p, y_p, 0.002),
                material=mats_piedra[(idx_losa + fila_off) % 3],
                coleccion=col,
                bevel=0.008,
            )
            idx_losa += 1

    # 2. FUENTE CENTRAL MONUMENTAL en el corazón de la plaza (0.0, 4.35)
    _construir_fuente_central(0.0, 4.35, mats, col)

    # 3. PRIMER PLANO Y SUR: Arco señorial de entrada 'PARQUE', papeleras y bancos exteriores
    y_arco_sur = -10.6
    for signo, xa_s in (("Izq", -2.15), ("Der", 2.15)):
        crear_bloque(
            f"Parque_Pilar_Entrada_{signo}",
            dims=(0.62, 0.62, 3.35),
            ubicacion=(xa_s, y_arco_sur, 1.675),
            material=mats["piedra_clara"],
            coleccion=col,
            bevel=0.03,
        )
    crear_bloque(
        "Parque_Dintel_Entrada",
        dims=(5.10, 0.36, 0.58),
        ubicacion=(0.0, y_arco_sur, 3.55),
        material=mats["hierro"],
        coleccion=col,
        bevel=0.025,
    )
    crear_texto_3d(
        "Parque_Texto_Entrada",
        "PARQUE",
        tamano=0.36,
        ubicacion=(0.0, y_arco_sur + 0.22, 3.55),
        material=mats["oro"],
        coleccion=col,
        rotacion=(math.radians(90.0), 0.0, math.pi),
        extrude=0.025,
    )

    # Papeleras verdes/hierro junto al paseo
    for signo, xp_pap in (("Izq", -2.95), ("Der", 2.95)):
        crear_cilindro_lowpoly(
            f"Parque_Papelera_{signo}",
            radio_inf=0.18,
            radio_sup=0.22,
            alto=0.68,
            ubicacion=(xp_pap, -1.65, 0.34),
            material=mats["hierro"],
            coleccion=col,
            segmentos=10,
            bevel=0.015,
        )

    # 4. PLANO MEDIO: Bancos de madera y farolas rodeando la plaza de la fuente + carrito de helados
    bancos_cfg = [
        ("Banco_Plaza_SO", -3.35, 1.95, -35.0),
        ("Banco_Plaza_SE", 3.35, 1.95, 35.0),
        ("Banco_Plaza_NO", -3.55, 6.55, -135.0),
        ("Banco_Plaza_NE", 3.55, 6.55, 135.0),
        ("Banco_Paseo_Izq", -5.20, 1.45, 0.0),
        ("Banco_Paseo_Der", 5.20, 1.45, 0.0),
    ]
    for nom_b, bx, by, brot in bancos_cfg:
        _construir_banco_madera(nom_b, x=bx, y=by, coleccion=col, rot_z_deg=brot)

    # Carrito colorido de helados junto a la plaza izquierda
    cx_h, cy_h = -4.95, 4.35
    crear_bloque(
        "Carrito_Cuerpo",
        dims=(0.86, 1.35, 0.88),
        ubicacion=(cx_h, cy_h, 0.62),
        material=mats["blanco"],
        coleccion=col,
        bevel=0.03,
    )
    crear_bloque(
        "Carrito_Franja",
        dims=(0.88, 1.37, 0.24),
        ubicacion=(cx_h, cy_h, 0.56),
        material=mats["tejado_coral"],
        coleccion=col,
        bevel=0.02,
    )
    crear_bloque(
        "Carrito_Toldo",
        dims=(1.05, 1.55, 0.14),
        ubicacion=(cx_h, cy_h, 1.88),
        material=mats["tejado_coral"],
        coleccion=col,
        bevel=0.03,
    )
    for dy_r in (-0.42, 0.42):
        crear_cilindro_lowpoly(
            f"Carrito_Rueda_{dy_r}",
            radio_inf=0.24,
            radio_sup=0.24,
            alto=0.08,
            ubicacion=(cx_h + 0.46, cy_h + dy_r, 0.24),
            material=mats["hierro"],
            coleccion=col,
            segmentos=12,
            rotacion=(0.0, math.radians(90.0), 0.0),
        )

    # Farolas clásicas (solo 2 con luz puntual para mantener sombras ligeras en CPU)
    farolas_cfg = [
        ("Parque_Farola_1", -4.15, 1.45, (0.3, -1.0), True),
        ("Parque_Farola_2", 4.15, 1.45, (-0.3, -1.0), True),
        ("Parque_Farola_3", -4.35, 7.20, (0.5, -0.5), False),
        ("Parque_Farola_4", 4.35, 7.20, (-0.5, -0.5), False),
        ("Parque_Farola_Sur_1", -2.20, -6.20, (1.0, 0.0), False),
        ("Parque_Farola_Sur_2", 2.20, -6.20, (-1.0, 0.0), False),
    ]
    for nom_f, fx, fy, dbrazo, cluz in farolas_cfg:
        construir_farola(nom_f, x=fx, y=fy, z_base=0.0, coleccion=col, dir_brazo=dbrazo, con_luz=cluz)

    # 5. FONDO Y FLANCOS: Glorieta monumental + Árboles variados (frondosos, pinos, cerezos y otoñales)
    _construir_glorieta_fondo(0.0, 14.2, mats, col)

    arboles_cfg = [
        ("Parque_Arbol_1", -6.40, 3.20, 1.18, True, "frondoso"),
        ("Parque_Arbol_2", -5.20, 8.20, 1.15, False, "cerezo"),
        ("Parque_Arbol_3", 5.20, 8.20, 1.16, False, "otonal"),
        ("Parque_Arbol_4", 6.40, 3.20, 1.20, False, "pino_bloque"),
        ("Parque_Arbol_5", -3.40, 11.4, 1.25, False, "frondoso"),
        ("Parque_Arbol_6", 3.40, 11.4, 1.24, False, "cerezo"),
        ("Parque_Arbol_7", -6.80, 12.8, 1.32, False, "pino_bloque"),
        ("Parque_Arbol_8", 6.80, 12.8, 1.30, True, "frondoso"),
        ("Parque_Arbol_9", -4.20, 17.2, 1.34, False, "otonal"),
        ("Parque_Arbol_10", 4.20, 17.2, 1.34, False, "pino_bloque"),
        ("Parque_Arbol_Sur_1", -5.20, -5.80, 1.16, False, "cerezo"),
        ("Parque_Arbol_Sur_2", 5.20, -5.80, 1.18, True, "frondoso"),
        ("Parque_Arbol_Sur_3", -4.40, -12.5, 1.25, False, "pino_bloque"),
        ("Parque_Arbol_Sur_4", 4.40, -12.5, 1.25, False, "otonal"),
    ]
    for nom_a, ax, ay, esc, frutos, var in arboles_cfg:
        construir_arbol_lowpoly(
            nom_a,
            x=ax,
            y=ay,
            coleccion=col,
            escala=esc,
            con_frutos=frutos,
            variante=var,
        )

    # Arbustos floridos bordeando caminos y plaza
    for idx_ab, (abx, aby, esc_ab, col_fl) in enumerate([
        (-3.65, -1.65, 0.96, "#FF595E"),
        (3.65, -1.65, 0.96, "#FFCA3A"),
        (-2.25, 8.65, 0.94, "#EC4899"),
        (2.25, 8.65, 0.94, "#38BDF8"),
        (-5.80, 5.80, 0.98, "#F97316"),
        (5.80, 5.80, 0.98, "#A855F7"),
        (-2.45, -4.20, 0.90, "#FFCA3A"),
        (2.45, -4.20, 0.90, "#EC4899"),
    ]):
        construir_arbusto(
            f"Parque_Arbusto_{idx_ab}",
            x=abx,
            y=aby,
            z_base=0.0,
            coleccion=col,
            escala=esc_ab,
            color_flor=col_fl,
        )

    for nom_n, nx, ny, nz, esc_n in [
        ("Parque_Nube_1", -2.8, 16.0, 6.0, 1.05),
        ("Parque_Nube_2", 1.4, 18.5, 7.0, 1.22),
        ("Parque_Nube_3", 4.6, 16.5, 6.2, 0.98),
        ("Parque_Nube_4", -0.8, 20.5, 8.2, 1.12),
    ]:
        crear_nube_lowpoly(nom_n, nx, ny, nz, escala=esc_n, coleccion=col, frame_fin=frame_fin)

    return {
        "modo_luz": "exterior",
        "objetos": {},
        "camaras": CAMARAS_PARQUE,
        "limites_camara": None,
    }

"""
parque.py
Escenario exterior 'parque':
- Camino de piedra con losas low-poly biseladas y bordillos redondeados.
- Bancos de madera con estructura de forja oscura.
- Farolas clásicas con luz cálida.
- Árboles variados estilo low-poly/bloque (frondosos, frutales y pinos escalonados).
- Césped colorido, arbustos con flores, colinas y cielo degradado con nubes animadas.
"""

import math
import bpy
from .constructores import (
    configurar_cielo_gradiente,
    construir_arbol_lowpoly,
    construir_arbusto,
    construir_farola,
    crear_bloque,
    crear_material_damero,
    crear_material_solido,
    crear_nube_lowpoly,
)


def _construir_banco_madera(prefijo, x, y, coleccion, rot_z_deg=0.0):
    """Banco de parque con listones de madera cálida biselados y patas de hierro forjado."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_madera = crear_material_solido(f"mat_banco_mad_{prefijo}", "#B46934", roughness=0.52)
    mat_hierro = crear_material_solido(f"mat_banco_fe_{prefijo}", "#1E293B", roughness=0.38, metallic=0.68)

    ancho_b = 1.56
    # Listones del asiento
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
    # Listones del respaldo (en +Y local para mirar hacia -Y)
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

    # Costados y reposabrazos de hierro forjado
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
            f"{prefijo}_Trav_{idx_l}",
            dims=(0.065, 0.46, 0.06),
            ubicacion=(dx_l, 0.03, 0.40),
            material=mat_hierro,
            coleccion=coleccion,
            bevel=0.012,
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

    # Pradera de césped luminoso
    mat_cesped = crear_material_damero(
        "mat_cesped_parque",
        color_a="#52C447",
        color_b="#42B238",
        escala_xy=(0.9, 0.9, 0.9),
        roughness=0.82,
    )
    crear_bloque(
        "Parque_Cesped",
        dims=(56.0, 56.0, 0.14),
        ubicacion=(0.0, 5.0, -0.07),
        material=mat_cesped,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Colinas suaves al fondo
    mat_col_1 = crear_material_solido("mat_parque_col1", "#4ADE80", roughness=0.85)
    mat_col_2 = crear_material_solido("mat_parque_col2", "#22C55E", roughness=0.85)
    for idx_h, (hx, hy, aw, ah, mh) in enumerate([
        (-6.2, 16.0, 14.0, 2.8, mat_col_1),
        (2.4, 17.2, 16.5, 3.4, mat_col_2),
        (10.5, 15.8, 13.0, 2.6, mat_col_1),
    ]):
        crear_bloque(
            f"Parque_Colina_{idx_h}",
            dims=(aw, 5.8, ah),
            ubicacion=(hx, hy, ah * 0.34),
            material=mh,
            coleccion=col,
            bevel=0.90,
            segments=4,
        )

    # 1. CAMINO DE PIEDRA (paseo transversal + sendero en perspectiva hacia el fondo)
    mat_base_arena = crear_material_solido("mat_parque_arena", "#E7D8C9", roughness=0.82)
    mat_piedra_a = crear_material_solido("mat_parque_piedra_a", "#CBD5E1", roughness=0.68)
    mat_piedra_b = crear_material_solido("mat_parque_piedra_b", "#94A3B8", roughness=0.68)
    mat_piedra_c = crear_material_solido("mat_parque_piedra_c", "#E2E8F0", roughness=0.66)
    mats_piedra = (mat_piedra_a, mat_piedra_b, mat_piedra_c)

    # Lecho fino del camino (enrasado en z = 0.0 para apoyo limpio de personajes y perro)
    crear_bloque(
        "Parque_Sendero_Principal",
        dims=(20.0, 2.35, 0.04),
        ubicacion=(0.0, 0.0, -0.018),
        material=mat_base_arena,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Parque_Sendero_Fondo",
        dims=(2.25, 11.5, 0.04),
        ubicacion=(0.15, 6.4, -0.018),
        material=mat_base_arena,
        coleccion=col,
        bevel=0.01,
    )

    # Losas de piedra biseladas a lo largo del camino principal y del ramal norte
    idx_losa = 0
    for x_p in [i * 0.78 for i in range(-11, 12)]:
        for fila_off, y_p in enumerate((-0.68, 0.0, 0.68)):
            dx_j = 0.14 if fila_off == 1 else -0.08
            mat_p = mats_piedra[(idx_losa + fila_off) % 3]
            crear_bloque(
                f"Parque_Losa_H_{idx_losa}",
                dims=(0.64, 0.56, 0.022),
                ubicacion=(x_p + dx_j, y_p, 0.002),
                material=mat_p,
                coleccion=col,
                bevel=0.008,
                rotacion=(0.0, 0.0, math.radians(((idx_losa % 5) - 2) * 2.5)),
            )
            idx_losa += 1

    for y_p in [1.45 + i * 0.78 for i in range(13)]:
        for fila_off, x_p in enumerate((-0.58, 0.15, 0.86)):
            mat_p = mats_piedra[(idx_losa + fila_off) % 3]
            crear_bloque(
                f"Parque_Losa_V_{idx_losa}",
                dims=(0.58, 0.64, 0.022),
                ubicacion=(x_p, y_p, 0.002),
                material=mat_p,
                coleccion=col,
                bevel=0.008,
                rotacion=(0.0, 0.0, math.radians(((idx_losa % 4) - 1.5) * 3.0)),
            )
            idx_losa += 1

    # 2. BANCOS DE MADERA flanqueando el camino
    _construir_banco_madera("Banco_Izq", x=-1.95, y=1.62, coleccion=col, rot_z_deg=-10.0)
    _construir_banco_madera("Banco_Der", x=2.20, y=1.62, coleccion=col, rot_z_deg=10.0)
    _construir_banco_madera("Banco_Fondo", x=-1.55, y=4.85, coleccion=col, rot_z_deg=-75.0)

    # 3. FAROLAS clásicas junto a los bancos y el paseo
    construir_farola("Parque_Farola_Izq", x=-3.10, y=1.55, z_base=0.0, coleccion=col, dir_brazo=(0.3, -1.0))
    construir_farola("Parque_Farola_Der", x=3.35, y=1.55, z_base=0.0, coleccion=col, dir_brazo=(-0.3, -1.0))
    construir_farola("Parque_Farola_Fondo_1", x=-1.45, y=6.35, z_base=0.0, coleccion=col, dir_brazo=(1.0, 0.0), con_luz=False)
    construir_farola("Parque_Farola_Fondo_2", x=1.75, y=8.50, z_base=0.0, coleccion=col, dir_brazo=(-1.0, 0.0), con_luz=False)

    # 4. ÁRBOLES ESTILO LOW-POLY / BLOQUE en varias escalas y variantes
    arboles_cfg = [
        ("Parque_Arbol_1", -3.95, 2.95, 1.15, True, "frondoso"),
        ("Parque_Arbol_2", -1.95, 3.35, 1.05, False, "pino_bloque"),
        ("Parque_Arbol_3", 2.35, 3.40, 1.12, True, "frondoso"),
        ("Parque_Arbol_4", 4.25, 2.85, 1.18, False, "pino_bloque"),
        ("Parque_Arbol_5", -3.15, 7.20, 1.28, False, "frondoso"),
        ("Parque_Arbol_6", 2.85, 6.80, 1.24, True, "frondoso"),
        ("Parque_Arbol_7", -1.75, 10.2, 1.32, False, "pino_bloque"),
        ("Parque_Arbol_8", 2.10, 10.6, 1.26, False, "frondoso"),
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

    # Arbustos floridos bordeando el camino de piedra
    for idx_ab, (abx, aby, esc_ab, col_fl) in enumerate([
        (-2.85, 2.10, 0.95, "#FF595E"),
        (-1.05, 2.15, 0.85, "#FFCA3A"),
        (1.35, 2.15, 0.88, "#EC4899"),
        (3.05, 2.10, 0.96, "#38BDF8"),
        (-1.45, 3.90, 0.92, "#F97316"),
        (1.75, 4.65, 0.90, "#A855F7"),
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

    # Nubes low-poly animadas en la franja superior del encuadre 9:16
    for nom_n, nx, ny, nz, esc_n in [
        ("Parque_Nube_1", -2.4, 12.0, 5.5, 0.98),
        ("Parque_Nube_2", 1.1, 13.5, 6.5, 1.18),
        ("Parque_Nube_3", 4.0, 12.2, 5.7, 0.92),
        ("Parque_Nube_4", -0.7, 15.0, 7.8, 1.06),
    ]:
        crear_nube_lowpoly(nom_n, nx, ny, nz, escala=esc_n, coleccion=col, frame_fin=frame_fin)

    return {"modo_luz": "exterior", "objetos": {}}

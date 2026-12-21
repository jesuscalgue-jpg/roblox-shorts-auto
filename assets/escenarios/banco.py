"""
banco.py
Escenario interior monumental 'banco' estilo Roblox low-poly (muy amplio para planos abiertos 9:16):
- Gran vestíbulo (21.6 m de ancho x 28.0 m de largo x 8.4 m de techo) con amplio margen alrededor
  de los mostradores y la bóveda para alejar cámaras sin tocar paredes.
- Primer plano: entrada acristalada, 4 cajeros ATM, sala de espera VIP con sofás, alfombras, mesas auxiliares,
  lámparas de pie, plantas en maceta, perchero y postes con cordón rojo.
- Plano medio: nave central de mármol con alfombra imperial, 8 columnas clásicas, cuadros/retratos enmarcados,
  estanterías de archivo, lámparas colgantes y mostradores dobles con cristales de seguridad.
- Fondo: pórtico dorado 'BANCO', escritorios de dirección con portátiles/dinero/diamante y gran bóveda acorazada.
Reutiliza materiales compartidos y rugosidades optimizadas para CPU/EEVEE.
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
    construir_papelera_urbana,
    construir_perchero_pie,
    construir_planta_maceta,
    construir_ventana_detallada,
    crear_bloque,
    crear_cilindro_lowpoly,
    crear_material_damero,
    crear_material_solido,
    crear_texto_3d,
)

LIMITES_CAMARA_BANCO = {
    "x": (-4.35, 4.35),
    "y_min": -7.85,
    "y_max": 8.65,
    "z_max": 5.65,
}

CAMARAS_BANCO = {
    "plano_general": {
        "posicion": (0.0, -7.25, 2.60),
        "objetivo": (0.0, 3.40, 1.62),
        "lens": 24.0,
        "peso_enfoque": 0.35,
    },
    "entrada": {
        "posicion": (-1.45, -7.65, 1.75),
        "objetivo": (0.15, 2.80, 1.52),
        "lens": 27.0,
        "peso_enfoque": 0.45,
    },
    "frontal_mostrador": {
        "posicion": (-2.45, -0.85, 1.62),
        "objetivo": (-2.75, 3.65, 1.46),
        "lens": 31.0,
        "peso_enfoque": 0.40,
    },
    "boveda": {
        "posicion": (0.0, 2.15, 1.58),
        "objetivo": (0.0, 10.10, 1.72),
        "lens": 29.0,
        "peso_enfoque": 0.30,
    },
    "contraplano": {
        "posicion": (0.45, 4.85, 1.88),
        "objetivo": (0.0, -2.20, 1.42),
        "lens": 26.5,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (4.10, -6.10, 4.65),
        "objetivo": (-0.25, 2.85, 1.40),
        "lens": 24.5,
        "peso_enfoque": 0.35,
    },
    "lateral_bajo": {
        "posicion": (-3.55, -2.15, 0.86),
        "objetivo": (0.40, 3.20, 1.62),
        "lens": 29.0,
        "peso_enfoque": 0.50,
    },
}


def _construir_columna_banco(prefijo, x, y, alto_col, mat_marmol, mat_oro, mat_piedra, coleccion):
    crear_bloque(
        f"{prefijo}_Plinto",
        dims=(0.82, 0.82, 0.36),
        ubicacion=(x, y, 0.18),
        material=mat_piedra,
        coleccion=coleccion,
        bevel=0.025,
    )
    crear_bloque(
        f"{prefijo}_Anillo_Inf",
        dims=(0.72, 0.72, 0.10),
        ubicacion=(x, y, 0.41),
        material=mat_oro,
        coleccion=coleccion,
        bevel=0.02,
    )
    alto_fuste = alto_col - 0.92
    crear_cilindro_lowpoly(
        f"{prefijo}_Fuste",
        radio_inf=0.31,
        radio_sup=0.28,
        alto=alto_fuste,
        ubicacion=(x, y, 0.46 + alto_fuste * 0.5),
        material=mat_marmol,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.015,
    )
    crear_bloque(
        f"{prefijo}_Anillo_Sup",
        dims=(0.72, 0.72, 0.10),
        ubicacion=(x, y, alto_col - 0.41),
        material=mat_oro,
        coleccion=coleccion,
        bevel=0.02,
    )
    crear_bloque(
        f"{prefijo}_Capitel",
        dims=(0.88, 0.88, 0.36),
        ubicacion=(x, y, alto_col - 0.18),
        material=mat_piedra,
        coleccion=coleccion,
        bevel=0.025,
    )


def _construir_mostrador_cristal(prefijo, x_centro, y_centro, ancho, mats, coleccion):
    """Mostrador bancario con frontal noble, encimera, mampara de cristal con ventanillas y puestos traseros."""
    crear_bloque(
        f"{prefijo}_Base",
        dims=(ancho, 0.68, 1.02),
        ubicacion=(x_centro, y_centro, 0.51),
        material=mats["madera_oscura"],
        coleccion=coleccion,
        bevel=0.028,
    )
    crear_bloque(
        f"{prefijo}_Panel_Frontal",
        dims=(ancho - 0.24, 0.05, 0.66),
        ubicacion=(x_centro, y_centro - 0.34, 0.52),
        material=mats["piedra"],
        coleccion=coleccion,
        bevel=0.015,
    )
    crear_bloque(
        f"{prefijo}_Franja_Oro",
        dims=(ancho - 0.16, 0.06, 0.08),
        ubicacion=(x_centro, y_centro - 0.35, 0.92),
        material=mats["oro"],
        coleccion=coleccion,
        bevel=0.012,
    )
    crear_bloque(
        f"{prefijo}_Encimera",
        dims=(ancho + 0.12, 0.80, 0.08),
        ubicacion=(x_centro, y_centro, 1.06),
        material=mats["marmol_blanco"],
        coleccion=coleccion,
        bevel=0.02,
    )

    # Mampara de cristal blindado dividida en 2 ventanillas de atención
    for idx_v, dx in enumerate((-ancho * 0.25, ancho * 0.25)):
        xv = x_centro + dx
        ancho_v = ancho * 0.46
        # Cristal superior dejando hueco pasadocumentos inferior
        crear_bloque(
            f"{prefijo}_Cristal_{idx_v}",
            dims=(ancho_v, 0.035, 0.92),
            ubicacion=(xv, y_centro - 0.14, 1.66),
            material=mats["cristal"],
            coleccion=coleccion,
            bevel=0.006,
        )
        # Bandeja pasadocumentos metálica
        crear_bloque(
            f"{prefijo}_Bandeja_{idx_v}",
            dims=(0.36, 0.26, 0.03),
            ubicacion=(xv, y_centro - 0.14, 1.11),
            material=mats["acero"],
            coleccion=coleccion,
            bevel=0.008,
        )
        # Monitor y fajos de billetes detrás del cristal
        crear_bloque(
            f"{prefijo}_Monitor_{idx_v}",
            dims=(0.42, 0.06, 0.28),
            ubicacion=(xv + 0.18, y_centro + 0.14, 1.28),
            material=mats["metal_oscuro"],
            coleccion=coleccion,
            bevel=0.012,
            rotacion=(0.0, 0.0, math.radians(-12.0)),
        )
        crear_bloque(
            f"{prefijo}_Pantalla_{idx_v}",
            dims=(0.36, 0.02, 0.22),
            ubicacion=(xv + 0.18, y_centro + 0.175, 1.28),
            material=mats["pantalla_azul"],
            coleccion=coleccion,
            bevel=0.005,
            rotacion=(0.0, 0.0, math.radians(-12.0)),
        )
        crear_bloque(
            f"{prefijo}_Billetes_{idx_v}",
            dims=(0.20, 0.12, 0.09),
            ubicacion=(xv - 0.22, y_centro + 0.12, 1.145),
            material=mats["billete"],
            coleccion=coleccion,
            bevel=0.01,
        )

    # Montantes dorados de la mampara
    for idx_m, dx_m in enumerate((-ancho * 0.49, 0.0, ancho * 0.49)):
        crear_bloque(
            f"{prefijo}_Montante_{idx_m}",
            dims=(0.065, 0.075, 1.08),
            ubicacion=(x_centro + dx_m, y_centro - 0.14, 1.64),
            material=mats["oro"],
            coleccion=coleccion,
            bevel=0.012,
        )
    crear_bloque(
        f"{prefijo}_Travesano_Sup",
        dims=(ancho + 0.06, 0.08, 0.065),
        ubicacion=(x_centro, y_centro - 0.14, 2.16),
        material=mats["oro"],
        coleccion=coleccion,
        bevel=0.012,
    )


def _construir_boveda_fondo(y_muro, mats, coleccion):
    """Gran cámara acorazada al fondo con puerta circular de acero entreabierta y lingotes de oro."""
    # Cámara interior detrás de la pared del fondo (y de 10.1 a 12.8)
    crear_bloque(
        "Boveda_Suelo",
        dims=(4.4, 3.0, 0.14),
        ubicacion=(0.0, y_muro + 1.4, -0.05),
        material=mats["metal_oscuro"],
        coleccion=coleccion,
        bevel=0.0,
        suavizar=False,
    )
    crear_bloque(
        "Boveda_Techo",
        dims=(4.4, 3.0, 0.18),
        ubicacion=(0.0, y_muro + 1.4, 3.95),
        material=mats["metal_oscuro"],
        coleccion=coleccion,
        bevel=0.0,
        suavizar=False,
    )
    crear_bloque(
        "Boveda_Fondo_Interior",
        dims=(4.4, 0.24, 4.1),
        ubicacion=(0.0, y_muro + 2.8, 2.0),
        material=mats["acero"],
        coleccion=coleccion,
        bevel=0.015,
    )
    for signo, xb in (("Izq", -2.1), ("Der", 2.1)):
        crear_bloque(
            f"Boveda_Pared_{signo}",
            dims=(0.24, 3.0, 4.1),
            ubicacion=(xb, y_muro + 1.4, 2.0),
            material=mats["acero"],
            coleccion=coleccion,
            bevel=0.015,
        )
        # Cajas de seguridad en las paredes laterales de la bóveda
        for fila_z in (0.75, 1.45, 2.15, 2.85):
            for col_y in (y_muro + 0.85, y_muro + 1.85):
                crear_bloque(
                    f"Boveda_Caja_{signo}_{fila_z}_{col_y}",
                    dims=(0.08, 0.78, 0.56),
                    ubicacion=(xb + (-0.14 if xb > 0 else 0.14), col_y, fila_z),
                    material=mats["oro"],
                    coleccion=coleccion,
                    bevel=0.014,
                )

    # Estanterías y palés repletos de lingotes de oro brillantes en el centro de la bóveda
    crear_bloque(
        "Boveda_Pedestal_Oro",
        dims=(2.10, 1.25, 0.52),
        ubicacion=(0.15, y_muro + 1.65, 0.26),
        material=mats["metal_oscuro"],
        coleccion=coleccion,
        bevel=0.02,
    )
    for nivel in range(3):
        z_l = 0.58 + nivel * 0.17
        for ix, dx_l in enumerate((-0.62, -0.15, 0.32, 0.78)):
            for iy, dy_l in enumerate((-0.30, 0.20)):
                crear_bloque(
                    f"Boveda_Lingote_{nivel}_{ix}_{iy}",
                    dims=(0.36, 0.20, 0.15),
                    ubicacion=(dx_l, y_muro + 1.65 + dy_l, z_l),
                    material=mats["oro_brillante"],
                    coleccion=coleccion,
                    bevel=0.022,
                )
    # Fajos de billetes junto al oro
    for idx_b, (bx, bz) in enumerate(((-0.72, 1.10), (0.68, 1.10))):
        crear_bloque(
            f"Boveda_Fajo_{idx_b}",
            dims=(0.38, 0.28, 0.16),
            ubicacion=(bx, y_muro + 1.55, bz),
            material=mats["billete"],
            coleccion=coleccion,
            bevel=0.015,
        )

    # Luz cálida dorada interior de la bóveda (sin sombras para no penalizar CPU)
    ldata = bpy.data.lights.new(name="Luz_Interior_Boveda", type="POINT")
    ldata.energy = 140.0
    ldata.color = (1.0, 0.88, 0.45)
    ldata.use_shadow = False
    lobj = bpy.data.objects.new("Luz_Interior_Boveda", ldata)
    lobj.location = (0.0, y_muro + 1.45, 2.75)
    coleccion.objects.link(lobj)

    # Marco blindado monumental alrededor de la boca de la bóveda
    for signo, xm in (("Izq", -1.62), ("Der", 1.62)):
        crear_bloque(
            f"Boveda_Marco_{signo}",
            dims=(0.48, 0.44, 3.65),
            ubicacion=(xm, y_muro - 0.08, 1.825),
            material=mats["metal_oscuro"],
            coleccion=coleccion,
            bevel=0.03,
        )
    crear_bloque(
        "Boveda_Dintel",
        dims=(3.75, 0.48, 0.52),
        ubicacion=(0.0, y_muro - 0.08, 3.68),
        material=mats["metal_oscuro"],
        coleccion=coleccion,
        bevel=0.03,
    )

    # Puerta circular gigante de acero entreabierta hacia la izquierda
    pivote_puerta = bpy.data.objects.new("Boveda_Puerta_Root", None)
    pivote_puerta.location = (-1.38, y_muro - 0.24, 1.78)
    pivote_puerta.rotation_euler = (0.0, 0.0, math.radians(48.0))
    coleccion.objects.link(pivote_puerta)

    crear_cilindro_lowpoly(
        "Boveda_Disco_Acero",
        radio_inf=1.34,
        radio_sup=1.34,
        alto=0.32,
        ubicacion=(1.22, 0.0, 0.0),
        material=mats["acero"],
        coleccion=coleccion,
        segmentos=20,
        bevel=0.025,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=pivote_puerta,
    )
    crear_cilindro_lowpoly(
        "Boveda_Aro_Timon",
        radio_inf=0.52,
        radio_sup=0.52,
        alto=0.10,
        ubicacion=(1.22, -0.22, 0.0),
        material=mats["oro"],
        coleccion=coleccion,
        segmentos=16,
        bevel=0.015,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=pivote_puerta,
    )
    for k in range(6):
        ang = (k / 6.0) * math.pi
        crear_bloque(
            f"Boveda_Radio_Timon_{k}",
            dims=(0.98, 0.05, 0.06),
            ubicacion=(1.22, -0.25, 0.0),
            material=mats["metal_oscuro"],
            coleccion=coleccion,
            bevel=0.008,
            rotacion=(0.0, ang, 0.0),
            padre=pivote_puerta,
        )


def construir_escenario_banco(frame_fin=72):
    col = bpy.data.collections.new("Escenario_Banco")
    bpy.context.scene.collection.children.link(col)

    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#FDE68A"),
            (0.45, "#FFFBEB"),
            (1.00, "#E0F2FE"),
        ],
        z_min=-0.20,
        z_max=0.58,
        intensidad=1.08,
    )

    # Paleta compartida optimizada (pocos shaders únicos para compilación LLVM instantánea)
    mats = {
        "marmol_blanco": crear_material_solido("mat_banco_marmol", "#F8FAFC", roughness=0.42),
        "piedra": crear_material_solido("mat_banco_piedra", "#E2E8F0", roughness=0.56),
        "pared_noble": crear_material_solido("mat_banco_pared", "#FEF9EE", roughness=0.68),
        "pared_azul": crear_material_solido("mat_banco_azul", "#1E3A8A", roughness=0.55),
        "madera_oscura": crear_material_solido("mat_banco_madera", "#5C3A21", roughness=0.50),
        "oro": crear_material_solido("mat_banco_oro", "#EAB308", roughness=0.34, metallic=0.75),
        "oro_brillante": crear_material_solido(
            "mat_banco_oro_em",
            "#FACC15",
            roughness=0.26,
            metallic=0.85,
            emission_hex="#FEF08A",
            emission_strength=0.45,
        ),
        "acero": crear_material_solido("mat_banco_acero", "#94A3B8", roughness=0.34, metallic=0.78),
        "metal_oscuro": crear_material_solido("mat_banco_met_osc", "#1E293B", roughness=0.46, metallic=0.65),
        "cristal": crear_material_solido(
            "mat_banco_cristal",
            "#BAE6FD",
            roughness=0.14,
            emission_hex="#E0F2FE",
            emission_strength=0.22,
            reutilizar=False,
        ),
        "cristal_ventana": crear_material_solido(
            "mat_banco_vent",
            "#7DD3FC",
            roughness=0.12,
            emission_hex="#BAE6FD",
            emission_strength=1.05,
        ),
        "brillo": crear_material_solido(
            "mat_banco_brillo",
            "#FFFFFF",
            roughness=0.10,
            emission_hex="#FFFFFF",
            emission_strength=1.35,
        ),
        "alfombra_roja": crear_material_solido("mat_banco_alf", "#991B1B", roughness=0.78),
        "billete": crear_material_solido("mat_banco_billete", "#16A34A", roughness=0.58),
        "pantalla_azul": crear_material_solido(
            "mat_banco_scr",
            "#38BDF8",
            roughness=0.20,
            emission_hex="#38BDF8",
            emission_strength=1.6,
        ),
        "hoja_planta": crear_material_solido("mat_banco_planta", "#15803D", roughness=0.52),
    }

    # Hacer translúcido el cristal de los mostradores (Alpha Blend ligero, sin refracción costosa en CPU)
    mat_cr = mats["cristal"]
    if hasattr(mat_cr, "surface_render_method"):
        mat_cr.surface_render_method = "BLENDED"
    bsdf_cr = next((n for n in mat_cr.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf_cr and "Alpha" in bsdf_cr.inputs:
        bsdf_cr.inputs["Alpha"].default_value = 0.28

    # Suelo monumental de mármol damero en z = 0.0
    x_izq, x_der = -10.80, 10.80
    y_sur, y_norte = -14.80, 13.20
    z_techo = 8.40
    y_centro_sala = (y_sur + y_norte) * 0.5  # -0.80
    ancho_sala = x_der - x_izq + 0.40
    largo_sala = y_norte - y_sur + 0.40

    mat_suelo = crear_material_damero(
        "mat_banco_suelo_damero",
        color_a="#F8FAFC",
        color_b="#CBD5E1",
        escala_xy=(1.2, 1.2, 1.2),
        roughness=0.40,
    )
    crear_bloque(
        "Banco_Suelo",
        dims=(34.0, 38.0, 0.14),
        ubicacion=(0.0, 0.5, -0.07),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Alfombra imperial central larga desde la entrada hasta los mostradores + alfombras laterales VIP
    crear_bloque(
        "Banco_Alfombra_Borde",
        dims=(3.30, 16.6, 0.008),
        ubicacion=(0.0, -5.6, 0.004),
        material=mats["oro"],
        coleccion=col,
        bevel=0.003,
    )
    crear_bloque(
        "Banco_Alfombra_Roja",
        dims=(2.95, 16.2, 0.011),
        ubicacion=(0.0, -5.6, 0.006),
        material=mats["alfombra_roja"],
        coleccion=col,
        bevel=0.003,
    )
    construir_alfombra(
        "Banco_Alfombra_VIP_Izq",
        x=-8.10,
        y=-8.40,
        ancho=3.20,
        largo=4.20,
        coleccion=col,
        color_borde="#EAB308",
        color_centro="#1E3A8A",
    )
    construir_alfombra(
        "Banco_Alfombra_VIP_Der",
        x=8.10,
        y=-8.40,
        ancho=3.20,
        largo=4.20,
        coleccion=col,
        color_borde="#EAB308",
        color_centro="#1E3A8A",
    )

    # Paredes laterales monumentales con zócalo de piedra y 5 grandes ventanales luminosos por banda
    for nom_lat, xp, sig in (("Izq", x_izq, 1.0), ("Der", x_der, -1.0)):
        crear_bloque(
            f"Banco_Pared_{nom_lat}",
            dims=(0.30, largo_sala, z_techo + 0.4),
            ubicacion=(xp, y_centro_sala, (z_techo + 0.4) * 0.5),
            material=mats["pared_noble"],
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"Banco_Zocalo_{nom_lat}",
            dims=(0.36, largo_sala, 1.10),
            ubicacion=(xp + sig * 0.03, y_centro_sala, 0.55),
            material=mats["piedra"],
            coleccion=col,
            bevel=0.012,
        )
        for idx_v, yv in enumerate((-10.5, -5.2, 0.2, 5.4, 10.2)):
            construir_ventana_detallada(
                prefijo=f"Banco_Vent_{nom_lat}_{idx_v}",
                x=xp + sig * 0.15,
                y_frontal=yv,
                z=3.85,
                ancho=2.15,
                alto=3.20,
                mat_marco=mats["oro"],
                mat_cristal=mats["cristal_ventana"],
                mat_brillo=mats["brillo"],
                mat_alfeizar=mats["piedra"],
                coleccion=col,
                eje_pared="X",
                signo_interior=sig,
            )

    # Pared norte del fondo dividida para dejar abierta la gran boca de la bóveda (x de -1.4 a +1.4)
    for signo, x_seg in (("Izq", -6.15), ("Der", 6.15)):
        crear_bloque(
            f"Banco_Pared_Fondo_{signo}",
            dims=(9.5, 0.30, z_techo + 0.4),
            ubicacion=(x_seg, y_norte, (z_techo + 0.4) * 0.5),
            material=mats["pared_noble"],
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"Banco_Panel_Azul_{signo}",
            dims=(7.6, 0.34, 4.4),
            ubicacion=(x_seg, y_norte - 0.02, 3.4),
            material=mats["pared_azul"],
            coleccion=col,
            bevel=0.015,
        )
    crear_bloque(
        "Banco_Pared_Fondo_Sup",
        dims=(3.4, 0.30, z_techo - 3.70),
        ubicacion=(0.0, y_norte, 3.85 + (z_techo - 3.70) * 0.5),
        material=mats["pared_noble"],
        coleccion=col,
        bevel=0.01,
    )

    # Pared sur de entrada muy alejada (sombra=False para que la luz principal bañe todo el salón)
    crear_bloque(
        "Banco_Pared_Entrada_Izq",
        dims=(9.3, 0.28, z_techo + 0.4),
        ubicacion=(-6.25, y_sur, (z_techo + 0.4) * 0.5),
        material=mats["pared_noble"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Banco_Pared_Entrada_Der",
        dims=(9.3, 0.28, z_techo + 0.4),
        ubicacion=(6.25, y_sur, (z_techo + 0.4) * 0.5),
        material=mats["pared_noble"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Banco_Pared_Entrada_Sup",
        dims=(3.6, 0.28, z_techo - 3.50),
        ubicacion=(0.0, y_sur, 3.65 + (z_techo - 3.50) * 0.5),
        material=mats["pared_azul"],
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    for signo, xp_e in (("Izq", -0.86), ("Der", 0.86)):
        crear_bloque(
            f"Banco_Puerta_Entrada_{signo}",
            dims=(1.62, 0.08, 3.65),
            ubicacion=(xp_e, y_sur + 0.08, 1.825),
            material=mats["cristal_ventana"],
            coleccion=col,
            bevel=0.012,
            sombra=False,
        )
        crear_bloque(
            f"Banco_Tirador_Entrada_{signo}",
            dims=(0.08, 0.14, 0.65),
            ubicacion=(xp_e * 0.28, y_sur + 0.16, 1.35),
            material=mats["oro"],
            coleccion=col,
            bevel=0.015,
            sombra=False,
        )

    # Techo artesonado alto (8.40 m) con claraboyas luminosas y lámparas colgantes nobles
    crear_bloque(
        "Banco_Techo",
        dims=(ancho_sala + 0.2, largo_sala, 0.24),
        ubicacion=(0.0, y_centro_sala, z_techo + 0.12),
        material=mats["pared_noble"],
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )
    for idx_cl, y_cl in enumerate((-9.5, -3.5, 2.5, 8.5)):
        crear_bloque(
            f"Banco_Claraboya_Marco_{idx_cl}",
            dims=(6.2, 3.2, 0.14),
            ubicacion=(0.0, y_cl, z_techo - 0.04),
            material=mats["oro"],
            coleccion=col,
            bevel=0.02,
            sombra=False,
        )
        crear_bloque(
            f"Banco_Claraboya_Luz_{idx_cl}",
            dims=(5.7, 2.7, 0.08),
            ubicacion=(0.0, y_cl, z_techo - 0.06),
            material=mats["brillo"],
            coleccion=col,
            bevel=0.01,
            sombra=False,
        )

    for idx_lc, (xlc, ylc) in enumerate(((-4.2, -6.5), (4.2, -6.5), (-4.2, 0.5), (4.2, 0.5))):
        construir_lampara_colgante(
            f"Banco_Lampara_Colgante_{idx_lc}",
            x=xlc,
            y=ylc,
            z_techo=z_techo,
            z_pantalla=5.85,
            color_pantalla="#EAB308",
            coleccion=col,
            con_luz=False,
        )

    # 8 Columnas clásicas flanqueando la gran nave central
    for idx_c, yc in enumerate((-10.2, -4.4, 1.2, 7.2)):
        _construir_columna_banco(
            f"Banco_Col_Izq_{idx_c}", -6.85, yc, z_techo,
            mats["marmol_blanco"], mats["oro"], mats["piedra"], col,
        )
        _construir_columna_banco(
            f"Banco_Col_Der_{idx_c}", 6.85, yc, z_techo,
            mats["marmol_blanco"], mats["oro"], mats["piedra"], col,
        )

    # ZONA 1 (PRIMER PLANO): Postes con cordón VIP, 4 cajeros ATM, salas de espera con sofás y plantas
    for signo, xs in (("Izq", (-3.8, -2.2)), ("Der", (2.2, 3.8))):
        for ip, xp_post in enumerate(xs):
            for jp, yp_post in enumerate((-5.8, -2.2)):
                crear_cilindro_lowpoly(
                    f"Poste_VIP_{signo}_{ip}_{jp}",
                    radio_inf=0.14,
                    radio_sup=0.14,
                    alto=0.06,
                    ubicacion=(xp_post, yp_post, 0.03),
                    material=mats["oro"],
                    coleccion=col,
                    segmentos=10,
                    bevel=0.01,
                )
                crear_cilindro_lowpoly(
                    f"Mastil_VIP_{signo}_{ip}_{jp}",
                    radio_inf=0.035,
                    radio_sup=0.035,
                    alto=0.92,
                    ubicacion=(xp_post, yp_post, 0.49),
                    material=mats["oro"],
                    coleccion=col,
                    segmentos=8,
                    bevel=0.005,
                )
            crear_bloque(
                f"Cordon_VIP_Y_{signo}_{ip}",
                dims=(0.055, 3.60, 0.055),
                ubicacion=(xp_post, -4.0, 0.80),
                material=mats["alfombra_roja"],
                coleccion=col,
                bevel=0.02,
            )

    # 4 Cajeros automáticos ATM en la pared izquierda
    for idx_atm, y_atm in enumerate((-12.6, -7.8, -6.1, -2.6)):
        crear_bloque(
            f"ATM_Cuerpo_{idx_atm}",
            dims=(0.56, 1.12, 2.10),
            ubicacion=(x_izq + 0.44, y_atm, 1.05),
            material=mats["metal_oscuro"],
            coleccion=col,
            bevel=0.025,
        )
        crear_bloque(
            f"ATM_Pantalla_{idx_atm}",
            dims=(0.05, 0.58, 0.44),
            ubicacion=(x_izq + 0.73, y_atm, 1.40),
            material=mats["pantalla_azul"],
            coleccion=col,
            bevel=0.008,
        )
        crear_bloque(
            f"ATM_Ranura_{idx_atm}",
            dims=(0.06, 0.34, 0.06),
            ubicacion=(x_izq + 0.73, y_atm, 1.04),
            material=mats["billete"],
            coleccion=col,
            bevel=0.006,
        )

    # Salas de espera VIP laterales con sofás reutilizados, mesas auxiliares, bancos, lámparas de pie y plantas
    crear_prop("sofa", coleccion=col, ubicacion=(-9.15, -8.40, 0.0), rotacion_z_deg=-90.0, escala=1.10, prefijo_nombre="Banco_Prop_Sofa_Izq")
    crear_prop("sofa", coleccion=col, ubicacion=(9.15, -8.40, 0.0), rotacion_z_deg=90.0, escala=1.10, prefijo_nombre="Banco_Prop_Sofa_Der")
    construir_mesa_auxiliar("Banco_Mesa_VIP_Izq", x=-7.75, y=-8.40, coleccion=col, rot_z_deg=90.0, color_madera="#5C3A21")
    construir_mesa_auxiliar("Banco_Mesa_VIP_Der", x=7.75, y=-8.40, coleccion=col, rot_z_deg=-90.0, color_madera="#5C3A21")
    construir_lampara_pie("Banco_Lampara_VIP_Izq", x=-9.35, y=-6.45, coleccion=col, color_pantalla="#FEF08A")
    construir_lampara_pie("Banco_Lampara_VIP_Der", x=9.35, y=-6.45, coleccion=col, color_pantalla="#FEF08A")
    construir_perchero_pie("Banco_Perchero_VIP", x=9.55, y=-12.80, coleccion=col, color_madera="#5C3A21", color_prenda="#1E3A8A")
    construir_papelera_urbana("Banco_Papelera_Izq", x=-6.25, y=-4.95, coleccion=col, color_cuerpo="#1E293B")
    construir_papelera_urbana("Banco_Papelera_Der", x=6.25, y=-4.95, coleccion=col, color_cuerpo="#1E293B")

    for signo, xb_esp in (("Izq", -9.25), ("Der", 9.25)):
        crear_bloque(
            f"Banco_Espera_Asiento_{signo}",
            dims=(0.72, 2.40, 0.14),
            ubicacion=(xb_esp, -1.6, 0.46),
            material=mats["pared_azul"],
            coleccion=col,
            bevel=0.03,
        )
        crear_bloque(
            f"Banco_Espera_Patas_{signo}",
            dims=(0.56, 2.15, 0.38),
            ubicacion=(xb_esp, -1.6, 0.19),
            material=mats["acero"],
            coleccion=col,
            bevel=0.015,
        )
        crear_bloque(
            f"Banco_Macetero_{signo}",
            dims=(0.64, 0.64, 0.58),
            ubicacion=(xb_esp, 2.6, 0.29),
            material=mats["oro"],
            coleccion=col,
            bevel=0.025,
        )
        crear_bloque(
            f"Banco_Copa_Planta_{signo}",
            dims=(0.86, 0.86, 1.05),
            ubicacion=(xb_esp, 2.6, 1.04),
            material=mats["hoja_planta"],
            coleccion=col,
            bevel=0.18,
        )

    construir_planta_maceta("Banco_Planta_Entrada_Izq", x=-2.45, y=y_sur + 0.85, z_base=0.0, coleccion=col, escala=1.22, color_flor="#FACC15")
    construir_planta_maceta("Banco_Planta_Entrada_Der", x=2.45, y=y_sur + 0.85, z_base=0.0, coleccion=col, escala=1.22, color_flor="#FACC15")

    # Cuadros institucionales enmarcados en oro en las paredes del banco
    for idx_cb, (xcb, ycb, zcb, eje_cb, sig_cb, som_cb) in enumerate((
        (-6.15, y_norte - 0.22, 3.45, "Y", 1.0, True),
        (6.15, y_norte - 0.22, 3.45, "Y", 1.0, True),
        (x_der - 0.16, -7.8, 3.20, "X", -1.0, True),
        (x_der - 0.16, 2.8, 3.20, "X", -1.0, True),
        (-5.80, y_sur + 0.16, 3.25, "Y", -1.0, False),
        (5.80, y_sur + 0.16, 3.25, "Y", -1.0, False),
    )):
        construir_cuadro_pared(
            f"Banco_Cuadro_Noble_{idx_cb}",
            x=xcb,
            y=ycb,
            z=zcb,
            ancho=2.20,
            alto=1.45,
            coleccion=col,
            eje_pared=eje_cb,
            signo_interior=sig_cb,
            color_marco="#EAB308",
            color_fondo="#1E3A8A",
            color_acento="#FEF08A",
            sombra=som_cb,
        )

    # ZONA 2 (PLANO MEDIO): Mostradores dobles amplios con cristales y arco central despejado hacia la bóveda
    _construir_mostrador_cristal("Mostrador_Izq", -3.45, 3.60, 3.75, mats, col)
    _construir_mostrador_cristal("Mostrador_Der", 3.45, 3.60, 3.75, mats, col)

    # Pórtico central dorado entre mostradores con cartel 3D 'BANCO'
    for signo, xp_arc in (("Izq", -1.48), ("Der", 1.48)):
        crear_bloque(
            f"Portico_Pilar_{signo}",
            dims=(0.26, 0.36, 3.85),
            ubicacion=(xp_arc, 3.60, 1.925),
            material=mats["madera_oscura"],
            coleccion=col,
            bevel=0.02,
        )
    crear_bloque(
        "Portico_Dintel_Cartel",
        dims=(3.48, 0.38, 0.76),
        ubicacion=(0.0, 3.60, 3.96),
        material=mats["pared_azul"],
        coleccion=col,
        bevel=0.025,
    )
    crear_bloque(
        "Portico_Marco_Oro",
        dims=(3.58, 0.32, 0.84),
        ubicacion=(0.0, 3.62, 3.96),
        material=mats["oro"],
        coleccion=col,
        bevel=0.02,
    )
    crear_texto_3d(
        "Banco_Texto_3D",
        "BANCO",
        tamano=0.46,
        ubicacion=(0.0, 3.38, 3.96),
        material=mats["oro_brillante"],
        coleccion=col,
        extrude=0.03,
        bevel_depth=0.006,
    )

    # ZONA 3 (FONDO): Escritorios de oficina con props reutilizados (portátil, dinero, diamante, silla) + estanterías y Gran Bóveda
    for signo, xe in (("Izq", -4.65), ("Der", 4.65)):
        crear_bloque(
            f"Mesa_Oficina_Fondo_{signo}",
            dims=(2.20, 0.82, 0.76),
            ubicacion=(xe, 8.35, 0.38),
            material=mats["madera_oscura"],
            coleccion=col,
            bevel=0.022,
        )
        crear_bloque(
            f"Lingotes_Mesa_{signo}",
            dims=(0.38, 0.24, 0.14),
            ubicacion=(xe - 0.45, 8.35, 0.83),
            material=mats["oro_brillante"],
            coleccion=col,
            bevel=0.018,
        )
        crear_prop("portatil", coleccion=col, ubicacion=(xe + 0.35, 8.30, 0.76), rotacion_z_deg=0.0, escala=0.95, prefijo_nombre=f"Banco_Prop_Portatil_{signo}")
        crear_prop("dinero", coleccion=col, ubicacion=(xe - 0.05, 8.40, 0.76), rotacion_z_deg=20.0, escala=1.05, prefijo_nombre=f"Banco_Prop_Dinero_{signo}")
        crear_prop("silla", coleccion=col, ubicacion=(xe + 0.20, 9.25, 0.0), rotacion_z_deg=180.0, escala=1.0, prefijo_nombre=f"Banco_Prop_Silla_{signo}")

    crear_prop("diamante", coleccion=col, ubicacion=(4.15, 8.38, 0.76), escala=0.95, prefijo_nombre="Banco_Prop_Diamante")
    construir_estanteria_interior("Banco_Archivo_Izq", x=-8.85, y=y_norte - 0.42, coleccion=col, rot_z_deg=0.0, ancho=1.75, alto=2.45, color_madera="#5C3A21", semilla=1)
    construir_estanteria_interior("Banco_Archivo_Der", x=8.85, y=y_norte - 0.42, coleccion=col, rot_z_deg=0.0, ancho=1.75, alto=2.45, color_madera="#5C3A21", semilla=4)

    _construir_boveda_fondo(y_muro=y_norte, mats=mats, coleccion=col)

    # Luz cenital interior amplia para iluminar uniformemente todo el vestíbulo monumental
    luz_area = bpy.data.lights.new(name="Luz_Cenital_Banco", type="AREA")
    luz_area.energy = 340.0
    luz_area.color = (1.0, 0.96, 0.88)
    luz_area.size = 9.5
    luz_area.use_shadow = False
    luz_obj = bpy.data.objects.new("Luz_Cenital_Banco", luz_area)
    luz_obj.location = (0.0, 0.5, z_techo - 0.45)
    col.objects.link(luz_obj)

    return {
        "modo_luz": "interior",
        "objetos": {},
        "camaras": CAMARAS_BANCO,
        "limites_camara": LIMITES_CAMARA_BANCO,
    }

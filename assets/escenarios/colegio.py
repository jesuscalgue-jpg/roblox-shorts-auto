"""
colegio.py
Escenario interior 'colegio':
- Pupitres escolares con sillas y cuadernos organizados en filas.
- Pizarra verde con marco de madera, tizas, borrador y escritura 3D.
- Reloj de pared redondo con esfera, marcas horarias y agujas.
- Ventanas laterales luminosas con entrada de luz natural.
- Taquillas metálicas de colores con rejillas y tiradores.
"""

import math
import bpy
from .constructores import (
    configurar_cielo_gradiente,
    construir_ventana_detallada,
    crear_bloque,
    crear_cilindro_lowpoly,
    crear_material_damero,
    crear_material_solido,
    crear_texto_3d,
)

LIMITES_CAMARA_COLEGIO = {
    "x": (-2.65, 2.75),
    "y_min": -7.45,
    "y_max": 2.40,
    "z_max": 3.85,
}

CAMARAS_COLEGIO = {
    "plano_general": {
        "posicion": (0.05, -6.95, 2.28),
        "objetivo": (0.0, 1.15, 1.48),
        "lens": 26.5,
        "peso_enfoque": 0.35,
    },
    "entrada": {
        "posicion": (2.45, -5.85, 1.68),
        "objetivo": (-0.35, 1.25, 1.45),
        "lens": 28.0,
        "peso_enfoque": 0.45,
    },
    "pizarra": {
        "posicion": (0.85, -3.45, 1.58),
        "objetivo": (-0.35, 2.75, 1.62),
        "lens": 32.0,
        "peso_enfoque": 0.40,
    },
    "frontal_mostrador": {
        "posicion": (-0.45, -1.65, 1.52),
        "objetivo": (-1.65, 1.85, 1.38),
        "lens": 31.0,
        "peso_enfoque": 0.40,
    },
    "contraplano": {
        "posicion": (0.35, 2.25, 1.76),
        "objetivo": (0.0, -1.85, 1.28),
        "lens": 27.5,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (2.60, -5.65, 3.72),
        "objetivo": (-0.35, 0.85, 1.35),
        "lens": 25.5,
        "peso_enfoque": 0.35,
    },
    "lateral_bajo": {
        "posicion": (-2.55, -1.50, 0.96),
        "objetivo": (0.25, 1.45, 1.48),
        "lens": 29.5,
        "peso_enfoque": 0.50,
    },
}


def _construir_pupitre(prefijo, x, y, coleccion, color_cuaderno="#EF4444"):
    """Pupitre escolar con patas metálicas, tablero de madera, cuaderno y silla."""
    mat_metal = crear_material_solido(f"mat_pup_met_{prefijo}", "#475569", roughness=0.38, metallic=0.65)
    mat_madera = crear_material_solido(f"mat_pup_mad_{prefijo}", "#D4A373", roughness=0.48)
    mat_cuad = crear_material_solido(f"mat_pup_cuad_{prefijo}", color_cuaderno, roughness=0.45)
    mat_hojas = crear_material_solido(f"mat_pup_hoj_{prefijo}", "#FFFFFF", roughness=0.50)

    # Mesa en y, silla detrás (en y - 0.52 para mirar hacia la pizarra en +Y)
    crear_bloque(
        f"{prefijo}_Tablero",
        dims=(0.82, 0.52, 0.055),
        ubicacion=(x, y, 0.72),
        material=mat_madera,
        coleccion=coleccion,
        bevel=0.015,
    )
    crear_bloque(
        f"{prefijo}_Cajonera",
        dims=(0.72, 0.44, 0.11),
        ubicacion=(x, y, 0.63),
        material=mat_metal,
        coleccion=coleccion,
        bevel=0.012,
    )
    for idx_p, (dx, dy) in enumerate(((-0.35, -0.21), (0.35, -0.21), (-0.35, 0.21), (0.35, 0.21))):
        crear_cilindro_lowpoly(
            f"{prefijo}_PataMesa_{idx_p}",
            radio_inf=0.024,
            radio_sup=0.024,
            alto=0.70,
            ubicacion=(x + dx, y + dy, 0.35),
            material=mat_metal,
            coleccion=coleccion,
            segmentos=8,
            bevel=0.004,
        )

    # Cuaderno y lápiz sobre el pupitre
    crear_bloque(
        f"{prefijo}_Cuaderno",
        dims=(0.24, 0.30, 0.028),
        ubicacion=(x - 0.10, y + 0.02, 0.762),
        material=mat_cuad,
        coleccion=coleccion,
        bevel=0.006,
        rotacion=(0.0, 0.0, math.radians(8.0)),
    )
    crear_bloque(
        f"{prefijo}_Pagina",
        dims=(0.20, 0.26, 0.012),
        ubicacion=(x - 0.09, y + 0.02, 0.776),
        material=mat_hojas,
        coleccion=coleccion,
        bevel=0.003,
        rotacion=(0.0, 0.0, math.radians(8.0)),
    )

    # Silla del alumno
    ys = y - 0.48
    crear_bloque(
        f"{prefijo}_Asiento",
        dims=(0.44, 0.42, 0.05),
        ubicacion=(x, ys, 0.42),
        material=mat_madera,
        coleccion=coleccion,
        bevel=0.014,
    )
    crear_bloque(
        f"{prefijo}_Respaldo",
        dims=(0.44, 0.045, 0.26),
        ubicacion=(x, ys - 0.19, 0.66),
        material=mat_madera,
        coleccion=coleccion,
        bevel=0.014,
    )
    for idx_ps, (dx, dy) in enumerate(((-0.18, -0.17), (0.18, -0.17), (-0.18, 0.17), (0.18, 0.17))):
        alto_ps = 0.74 if dy < 0 else 0.41
        crear_cilindro_lowpoly(
            f"{prefijo}_PataSilla_{idx_ps}",
            radio_inf=0.020,
            radio_sup=0.020,
            alto=alto_ps,
            ubicacion=(x + dx, ys + dy, alto_ps * 0.5),
            material=mat_metal,
            coleccion=coleccion,
            segmentos=8,
            bevel=0.003,
        )


def _construir_taquilla(prefijo, x, y, coleccion, color_puerta, rot_z_deg=0.0):
    """Taquilla escolar metálica con rejillas de ventilación, placa y tirador."""
    raiz = bpy.data.objects.new(f"{prefijo}_Root", None)
    raiz.location = (x, y, 0.0)
    raiz.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    coleccion.objects.link(raiz)

    mat_cuerpo = crear_material_solido(f"mat_taq_cuerpo_{prefijo}", "#CBD5E1", roughness=0.38, metallic=0.45)
    mat_puerta = crear_material_solido(f"mat_taq_puerta_{prefijo}", color_puerta, roughness=0.34, metallic=0.35)
    mat_detalle = crear_material_solido(f"mat_taq_det_{prefijo}", "#1E293B", roughness=0.35, metallic=0.6)
    mat_placa = crear_material_solido(f"mat_taq_placa_{prefijo}", "#F8FAFC", roughness=0.3)

    crear_bloque(
        f"{prefijo}_Cuerpo",
        dims=(0.48, 0.44, 1.98),
        ubicacion=(0.0, 0.0, 0.99),
        material=mat_cuerpo,
        coleccion=coleccion,
        bevel=0.018,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Puerta",
        dims=(0.43, 0.04, 1.86),
        ubicacion=(0.0, -0.22, 1.00),
        material=mat_puerta,
        coleccion=coleccion,
        bevel=0.014,
        padre=raiz,
    )
    for idx_r, zr in enumerate((1.72, 1.65, 1.58, 0.34, 0.27)):
        crear_bloque(
            f"{prefijo}_Rejilla_{idx_r}",
            dims=(0.24, 0.02, 0.025),
            ubicacion=(0.0, -0.242, zr),
            material=mat_detalle,
            coleccion=coleccion,
            bevel=0.004,
            padre=raiz,
        )
    crear_bloque(
        f"{prefijo}_Placa",
        dims=(0.11, 0.02, 0.06),
        ubicacion=(0.0, -0.244, 1.82),
        material=mat_placa,
        coleccion=coleccion,
        bevel=0.005,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Tirador",
        dims=(0.035, 0.045, 0.13),
        ubicacion=(0.15, -0.25, 1.02),
        material=mat_detalle,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )


def construir_escenario_colegio(frame_fin=72):
    col = bpy.data.collections.new("Escenario_Colegio")
    bpy.context.scene.collection.children.link(col)

    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#FDE68A"),
            (0.50, "#FEF9C3"),
            (1.00, "#E0F2FE"),
        ],
        z_min=-0.20,
        z_max=0.58,
        intensidad=1.08,
    )

    # Suelo escolar de terrazo claro (top en z = 0.0)
    mat_suelo = crear_material_damero(
        "mat_suelo_colegio",
        color_a="#F1F5F9",
        color_b="#CBD5E1",
        escala_xy=(1.5, 1.5, 1.5),
        roughness=0.42,
    )
    crear_bloque(
        "Col_Suelo",
        dims=(20.0, 20.0, 0.12),
        ubicacion=(0.0, 0.5, -0.06),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Paredes bicolor alegres (crema superior + verde menta/azul suave inferior)
    mat_pared_sup = crear_material_solido("mat_col_pared_sup", "#FFFDF5", roughness=0.75)
    mat_pared_inf = crear_material_solido("mat_col_pared_inf", "#DCFCE7", roughness=0.70)
    mat_moldura = crear_material_solido("mat_col_moldura", "#84CC16", roughness=0.55)

    y_fondo = 2.95
    x_izq = -3.10
    x_der = 3.25
    z_techo = 4.35

    crear_bloque(
        "Col_Pared_Fondo",
        dims=(7.0, 0.24, 4.8),
        ubicacion=(0.08, y_fondo, 2.4),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Col_Zocalo_Alto_Fondo",
        dims=(7.0, 0.27, 1.10),
        ubicacion=(0.08, y_fondo - 0.015, 0.55),
        material=mat_pared_inf,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Col_Franja_Fondo",
        dims=(7.0, 0.29, 0.08),
        ubicacion=(0.08, y_fondo - 0.025, 1.12),
        material=mat_moldura,
        coleccion=col,
        bevel=0.01,
    )

    for nom_p, xp, sx in (("Col_Pared_Izq", x_izq, 0.02), ("Col_Pared_Der", x_der, -0.02)):
        crear_bloque(
            nom_p,
            dims=(0.24, 12.5, 4.8),
            ubicacion=(xp, -1.8, 2.4),
            material=mat_pared_sup,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"{nom_p}_Inf",
            dims=(0.27, 12.5, 1.10),
            ubicacion=(xp + sx, -1.8, 0.55),
            material=mat_pared_inf,
            coleccion=col,
            bevel=0.01,
        )

    crear_bloque(
        "Col_Techo",
        dims=(7.2, 12.5, 0.18),
        ubicacion=(0.08, -1.8, z_techo + 0.09),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Paneles LED luminosos en el techo del aula
    mat_led = crear_material_solido(
        "mat_col_led",
        "#FFFFFF",
        roughness=0.15,
        emission_hex="#FEFCE8",
        emission_strength=3.0,
    )
    for idx_l, (lx, ly) in enumerate(((-1.1, 1.1), (1.1, 1.1), (-1.1, -1.1), (1.1, -1.1))):
        crear_bloque(
            f"Col_Panel_LED_{idx_l}",
            dims=(1.15, 0.52, 0.05),
            ubicacion=(lx, ly, z_techo - 0.02),
            material=mat_led,
            coleccion=col,
            bevel=0.01,
        )

    # 1. PIZARRA VERDE con marco de madera, tizas, borrador y escritura
    mat_pizarra = crear_material_solido("mat_col_pizarra", "#14532D", roughness=0.62)
    mat_marco_piz = crear_material_solido("mat_col_marco_piz", "#B45309", roughness=0.50)
    mat_tiza_blanca = crear_material_solido(
        "mat_col_tiza_b",
        "#F8FAFC",
        roughness=0.70,
        emission_hex="#FFFFFF",
        emission_strength=0.25,
    )
    mat_tiza_amarilla = crear_material_solido("mat_col_tiza_a", "#FDE047", roughness=0.65)

    px, pz = -0.35, 1.76
    ancho_piz, alto_piz = 2.48, 1.24
    crear_bloque(
        "Pizarra_Marco",
        dims=(ancho_piz + 0.16, 0.08, alto_piz + 0.16),
        ubicacion=(px, y_fondo - 0.14, pz),
        material=mat_marco_piz,
        coleccion=col,
        bevel=0.018,
    )
    crear_bloque(
        "Pizarra_Superficie",
        dims=(ancho_piz, 0.05, alto_piz),
        ubicacion=(px, y_fondo - 0.17, pz),
        material=mat_pizarra,
        coleccion=col,
        bevel=0.008,
    )
    crear_bloque(
        "Pizarra_Repisa",
        dims=(ancho_piz + 0.18, 0.14, 0.05),
        ubicacion=(px, y_fondo - 0.21, pz - alto_piz * 0.5 - 0.05),
        material=mat_marco_piz,
        coleccion=col,
        bevel=0.012,
    )
    # Borrador y tizas
    crear_bloque(
        "Pizarra_Borrador",
        dims=(0.18, 0.08, 0.06),
        ubicacion=(px + 0.72, y_fondo - 0.22, pz - alto_piz * 0.5),
        material=mat_tiza_amarilla,
        coleccion=col,
        bevel=0.012,
    )
    for idx_tz, dx_tz in enumerate((-0.45, -0.30, 0.35)):
        crear_bloque(
            f"Pizarra_Tiza_{idx_tz}",
            dims=(0.09, 0.025, 0.025),
            ubicacion=(px + dx_tz, y_fondo - 0.22, pz - alto_piz * 0.5 - 0.012),
            material=mat_tiza_blanca,
            coleccion=col,
            bevel=0.005,
        )

    crear_texto_3d(
        "Pizarra_Texto_Sup",
        "2 + 2 = 4",
        tamano=0.28,
        ubicacion=(px, y_fondo - 0.20, pz + 0.20),
        material=mat_tiza_blanca,
        coleccion=col,
        extrude=0.012,
        bevel_depth=0.003,
    )
    crear_texto_3d(
        "Pizarra_Texto_Inf",
        "A B C",
        tamano=0.24,
        ubicacion=(px, y_fondo - 0.20, pz - 0.22),
        material=mat_tiza_amarilla,
        coleccion=col,
        extrude=0.012,
        bevel_depth=0.003,
    )

    # 2. RELOJ DE PARED redondo sobre la pizarra
    mat_reloj_aro = crear_material_solido("mat_col_reloj_aro", "#EF4444", roughness=0.35)
    mat_reloj_esfera = crear_material_solido("mat_col_reloj_esf", "#FFFFFF", roughness=0.30)
    mat_reloj_aguja = crear_material_solido("mat_col_reloj_ag", "#0F172A", roughness=0.35)

    rz = 2.86
    crear_cilindro_lowpoly(
        "Reloj_Aro",
        radio_inf=0.28,
        radio_sup=0.28,
        alto=0.07,
        ubicacion=(px, y_fondo - 0.15, rz),
        material=mat_reloj_aro,
        coleccion=col,
        segmentos=20,
        bevel=0.015,
        rotacion=(math.radians(90.0), 0.0, 0.0),
    )
    crear_cilindro_lowpoly(
        "Reloj_Esfera",
        radio_inf=0.23,
        radio_sup=0.23,
        alto=0.03,
        ubicacion=(px, y_fondo - 0.18, rz),
        material=mat_reloj_esfera,
        coleccion=col,
        segmentos=20,
        bevel=0.006,
        rotacion=(math.radians(90.0), 0.0, 0.0),
    )
    for h in range(12):
        ang = (h / 12.0) * 2.0 * math.pi
        crear_bloque(
            f"Reloj_Marca_{h}",
            dims=(0.022, 0.015, 0.042),
            ubicacion=(px + math.sin(ang) * 0.18, y_fondo - 0.20, rz + math.cos(ang) * 0.18),
            material=mat_reloj_aguja,
            coleccion=col,
            bevel=0.003,
            rotacion=(0.0, ang, 0.0),
        )
    # Agujas horaria y minutera (marcando las 10:10)
    crear_bloque(
        "Reloj_Aguja_Hora",
        dims=(0.026, 0.018, 0.12),
        ubicacion=(px - 0.04, y_fondo - 0.205, rz + 0.03),
        material=mat_reloj_aguja,
        coleccion=col,
        bevel=0.004,
        rotacion=(0.0, math.radians(-55.0), 0.0),
    )
    crear_bloque(
        "Reloj_Aguja_Minuto",
        dims=(0.020, 0.018, 0.17),
        ubicacion=(px + 0.055, y_fondo - 0.208, rz + 0.045),
        material=mat_reloj_aguja,
        coleccion=col,
        bevel=0.004,
        rotacion=(0.0, math.radians(55.0), 0.0),
    )

    # 3. TAQUILLAS coloridas al fondo-derecha y en el lateral derecho
    colores_taq = ("#2563EB", "#0EA5E9", "#F59E0B", "#EF4444")
    for idx_t, (tx, col_t) in enumerate(zip((1.35, 1.85, 2.35, 2.85), colores_taq)):
        _construir_taquilla(
            prefijo=f"Taquilla_Fondo_{idx_t}",
            x=tx,
            y=y_fondo - 0.35,
            coleccion=col,
            color_puerta=col_t,
            rot_z_deg=0.0,
        )
    for idx_tl, (ty, col_t) in enumerate(zip((1.15, 0.63, 0.11), colores_taq[:3])):
        _construir_taquilla(
            prefijo=f"Taquilla_Lat_{idx_tl}",
            x=x_der - 0.35,
            y=ty,
            coleccion=col,
            color_puerta=col_t,
            rot_z_deg=-90.0,
        )

    # 4. VENTANAS LATERALES con luz diurna intensa
    mat_vmarco = crear_material_solido("mat_col_vmarco", "#FFFFFF", roughness=0.40)
    mat_valf = crear_material_solido("mat_col_valf", "#94A3B8", roughness=0.50)
    mat_vcristal = crear_material_solido(
        "mat_col_vcristal",
        "#7DD3FC",
        roughness=0.08,
        emission_hex="#BAE6FD",
        emission_strength=1.15,
    )
    mat_vbrillo = crear_material_solido(
        "mat_col_vbrillo",
        "#FFFFFF",
        roughness=0.05,
        emission_hex="#FFFFFF",
        emission_strength=1.4,
    )
    for idx_v, vy in enumerate((1.55, 0.05, -1.45)):
        construir_ventana_detallada(
            prefijo=f"Col_Ventana_Lat_{idx_v}",
            x=x_izq + 0.12,
            y_frontal=vy,
            z=1.92,
            ancho=1.18,
            alto=1.22,
            mat_marco=mat_vmarco,
            mat_cristal=mat_vcristal,
            mat_brillo=mat_vbrillo,
            mat_alfeizar=mat_valf,
            coleccion=col,
            eje_pared="X",
            signo_interior=1.0,
        )

    # 5. PUPITRES EN FILAS (2 filas x 3 columnas, dejando libre la tarima frontal y=[-0.1..+2.1])
    paleta_cuadernos = ("#EF4444", "#3B82F6", "#10B981", "#F59E0B", "#8B5CF6", "#EC4899")
    idx_p = 0
    for fila_y in (-0.85, -2.20):
        for col_x in (-1.75, 0.0, 1.75):
            _construir_pupitre(
                prefijo=f"Pupitre_{idx_p}",
                x=col_x,
                y=fila_y,
                coleccion=col,
                color_cuaderno=paleta_cuadernos[idx_p % len(paleta_cuadernos)],
            )
            idx_p += 1

    # Mesa del profesor a la izquierda de la pizarra
    mat_mesa_prof = crear_material_solido("mat_col_mesa_prof", "#9A633E", roughness=0.48)
    crear_bloque(
        "Mesa_Profesor",
        dims=(1.15, 0.62, 0.76),
        ubicacion=(-1.92, 1.85, 0.38),
        material=mat_mesa_prof,
        coleccion=col,
        bevel=0.025,
    )

    # Cierre trasero del aula (sombra=False) con tablón de anuncios para planos en contraplano
    y_sur = -7.85
    crear_bloque(
        "Col_Pared_Sur",
        dims=(7.0, 0.24, 4.8),
        ubicacion=(0.08, y_sur, 2.4),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Col_Zocalo_Sur",
        dims=(7.0, 0.27, 1.10),
        ubicacion=(0.08, y_sur + 0.015, 0.55),
        material=mat_pared_inf,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Col_Tablon_Corcho_Sur",
        dims=(2.30, 0.06, 1.15),
        ubicacion=(0.0, y_sur + 0.16, 1.92),
        material=mat_marco_piz,
        coleccion=col,
        bevel=0.02,
        sombra=False,
    )

    return {
        "modo_luz": "interior",
        "objetos": {},
        "camaras": CAMARAS_COLEGIO,
        "limites_camara": LIMITES_CAMARA_COLEGIO,
    }

"""
colegio.py
Escenario interior amplio 'colegio':
- Gran aula escolar (13.4 m de ancho x 19.8 m de largo x 5.9 m de techo) con amplios pasillos laterales,
  tarima despejada delante de la pizarra y mucho espacio trasero para retroceder la cámara en 9:16.
- Pupitres escolares con sillas y cuadernos organizados en 3 filas x 4 columnas con amplios pasillos.
- Pizarra verde panorámica con marco de madera, tizas, borrador, escritura 3D y reloj de pared.
- Taquillas metálicas de colores, estanterías con libros y cajas, cuadros/pósters educativos,
  alfombras de lectura, plantas en maceta, mesa auxiliar con trofeo/portátil, perchero, papelera y luminarias de techo.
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

    # Dimensiones muy amplias: X de -6.50 a +6.70 (13.2m), Y de -13.90 a +5.90 (19.8m), Z techo = 5.90m
    x_izq, x_der = -6.50, 6.70
    y_sur, y_fondo = -13.90, 5.90
    z_techo = 5.90
    x_centro_sala = (x_izq + x_der) * 0.5  # 0.10
    y_centro_sala = (y_sur + y_fondo) * 0.5  # -4.00
    ancho_sala = x_der - x_izq + 0.40
    largo_sala = y_fondo - y_sur + 0.40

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
        dims=(30.0, 30.0, 0.12),
        ubicacion=(x_centro_sala, y_centro_sala, -0.06),
        material=mat_suelo,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # Alfombras coloridas para la zona del profesor y el rincón de lectura trasero
    construir_alfombra(
        "Col_Alfombra_Tarima",
        x=-0.35,
        y=2.65,
        ancho=4.20,
        largo=1.95,
        coleccion=col,
        color_borde="#FEF08A",
        color_centro="#16A34A",
    )
    construir_alfombra(
        "Col_Alfombra_Lectura",
        x=-4.45,
        y=-9.85,
        ancho=2.70,
        largo=3.10,
        coleccion=col,
        color_borde="#FEF3C7",
        color_centro="#2563EB",
    )

    # Paredes bicolor alegres (crema superior + verde menta inferior) y techo alto (5.90 m)
    mat_pared_sup = crear_material_solido("mat_col_pared_sup", "#FFFDF5", roughness=0.75)
    mat_pared_inf = crear_material_solido("mat_col_pared_inf", "#DCFCE7", roughness=0.70)
    mat_moldura = crear_material_solido("mat_col_moldura", "#84CC16", roughness=0.55)

    crear_bloque(
        "Col_Pared_Fondo",
        dims=(ancho_sala, 0.24, z_techo + 0.4),
        ubicacion=(x_centro_sala, y_fondo, (z_techo + 0.4) * 0.5),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Col_Zocalo_Alto_Fondo",
        dims=(ancho_sala, 0.27, 1.20),
        ubicacion=(x_centro_sala, y_fondo - 0.015, 0.60),
        material=mat_pared_inf,
        coleccion=col,
        bevel=0.01,
    )
    crear_bloque(
        "Col_Franja_Fondo",
        dims=(ancho_sala, 0.29, 0.08),
        ubicacion=(x_centro_sala, y_fondo - 0.025, 1.22),
        material=mat_moldura,
        coleccion=col,
        bevel=0.01,
    )

    for nom_p, xp, sx in (("Col_Pared_Izq", x_izq, 0.02), ("Col_Pared_Der", x_der, -0.02)):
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
            dims=(0.27, largo_sala, 1.20),
            ubicacion=(xp + sx, y_centro_sala, 0.60),
            material=mat_pared_inf,
            coleccion=col,
            bevel=0.01,
        )
        crear_bloque(
            f"{nom_p}_Franja",
            dims=(0.29, largo_sala, 0.08),
            ubicacion=(xp + sx * 1.4, y_centro_sala, 1.22),
            material=mat_moldura,
            coleccion=col,
            bevel=0.01,
        )

    crear_bloque(
        "Col_Techo",
        dims=(ancho_sala + 0.2, largo_sala, 0.18),
        ubicacion=(x_centro_sala, y_centro_sala, z_techo + 0.09),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
        sombra=False,
    )

    # Paneles LED luminosos en el techo amplio del aula (3x3 paneles)
    mat_led = crear_material_solido(
        "mat_col_led",
        "#FFFFFF",
        roughness=0.15,
        emission_hex="#FEFCE8",
        emission_strength=3.0,
    )
    idx_l = 0
    for ly in (2.8, -3.2, -9.2):
        for lx in (-3.6, 0.1, 3.8):
            crear_bloque(
                f"Col_Panel_LED_{idx_l}",
                dims=(1.45, 0.62, 0.05),
                ubicacion=(lx, ly, z_techo - 0.02),
                material=mat_led,
                coleccion=col,
                bevel=0.01,
                sombra=False,
            )
            idx_l += 1

    # 1. PIZARRA VERDE grande con marco de madera, tizas, borrador y escritura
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

    px, pz = -0.35, 2.02
    ancho_piz, alto_piz = 3.60, 1.48
    crear_bloque(
        "Pizarra_Marco",
        dims=(ancho_piz + 0.18, 0.08, alto_piz + 0.18),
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
        dims=(ancho_piz + 0.20, 0.14, 0.05),
        ubicacion=(px, y_fondo - 0.21, pz - alto_piz * 0.5 - 0.05),
        material=mat_marco_piz,
        coleccion=col,
        bevel=0.012,
    )
    crear_bloque(
        "Pizarra_Borrador",
        dims=(0.18, 0.08, 0.06),
        ubicacion=(px + 0.92, y_fondo - 0.22, pz - alto_piz * 0.5),
        material=mat_tiza_amarilla,
        coleccion=col,
        bevel=0.012,
    )
    for idx_tz, dx_tz in enumerate((-0.65, -0.45, 0.45)):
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
        tamano=0.34,
        ubicacion=(px, y_fondo - 0.20, pz + 0.25),
        material=mat_tiza_blanca,
        coleccion=col,
        extrude=0.012,
        bevel_depth=0.003,
    )
    crear_texto_3d(
        "Pizarra_Texto_Inf",
        "A B C  ROBLOX",
        tamano=0.28,
        ubicacion=(px, y_fondo - 0.20, pz - 0.26),
        material=mat_tiza_amarilla,
        coleccion=col,
        extrude=0.012,
        bevel_depth=0.003,
    )

    # 2. RELOJ DE PARED redondo sobre la pizarra
    mat_reloj_aro = crear_material_solido("mat_col_reloj_aro", "#EF4444", roughness=0.35)
    mat_reloj_esfera = crear_material_solido("mat_col_reloj_esf", "#FFFFFF", roughness=0.30)
    mat_reloj_aguja = crear_material_solido("mat_col_reloj_ag", "#0F172A", roughness=0.35)

    rz = 3.45
    crear_cilindro_lowpoly(
        "Reloj_Aro",
        radio_inf=0.32,
        radio_sup=0.32,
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
        radio_inf=0.26,
        radio_sup=0.26,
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
            dims=(0.024, 0.015, 0.046),
            ubicacion=(px + math.sin(ang) * 0.21, y_fondo - 0.20, rz + math.cos(ang) * 0.21),
            material=mat_reloj_aguja,
            coleccion=col,
            bevel=0.003,
            rotacion=(0.0, ang, 0.0),
        )
    crear_bloque(
        "Reloj_Aguja_Hora",
        dims=(0.028, 0.018, 0.14),
        ubicacion=(px - 0.045, y_fondo - 0.205, rz + 0.035),
        material=mat_reloj_aguja,
        coleccion=col,
        bevel=0.004,
        rotacion=(0.0, math.radians(-55.0), 0.0),
    )
    crear_bloque(
        "Reloj_Aguja_Minuto",
        dims=(0.022, 0.018, 0.19),
        ubicacion=(px + 0.060, y_fondo - 0.208, rz + 0.050),
        material=mat_reloj_aguja,
        coleccion=col,
        bevel=0.004,
        rotacion=(0.0, math.radians(55.0), 0.0),
    )

    # 3. TAQUILLAS coloridas al fondo-derecha y a lo largo del lateral derecho
    colores_taq = ("#2563EB", "#0EA5E9", "#F59E0B", "#EF4444", "#10B981", "#8B5CF6")
    for idx_t, (tx, col_t) in enumerate(zip((2.35, 2.88, 3.41, 3.94, 4.47, 5.00), colores_taq)):
        _construir_taquilla(
            prefijo=f"Taquilla_Fondo_{idx_t}",
            x=tx,
            y=y_fondo - 0.36,
            coleccion=col,
            color_puerta=col_t,
            rot_z_deg=0.0,
        )
    for idx_tl, (ty, col_t) in enumerate(zip((2.60, 2.06, 1.52, 0.98, 0.44), colores_taq[:5])):
        _construir_taquilla(
            prefijo=f"Taquilla_Lat_{idx_tl}",
            x=x_der - 0.36,
            y=ty,
            coleccion=col,
            color_puerta=col_t,
            rot_z_deg=-90.0,
        )

    # Puerta del aula en el lateral derecho
    construir_puerta_interior(
        prefijo="Col_Puerta_Aula",
        x=x_der - 0.12,
        y=-5.60,
        coleccion=col,
        color_hoja="#B45309",
        color_marco="#FFFFFF",
        eje_pared="X",
        signo_interior=-1.0,
        con_mirilla_cristal=True,
    )

    # 4. VENTANAS LATERALES grandes con luz diurna intensa en toda la pared izquierda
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
    for idx_v, vy in enumerate((3.10, 0.05, -3.00, -6.05, -9.10)):
        construir_ventana_detallada(
            prefijo=f"Col_Ventana_Lat_{idx_v}",
            x=x_izq + 0.12,
            y_frontal=vy,
            z=2.28,
            ancho=1.48,
            alto=1.55,
            mat_marco=mat_vmarco,
            mat_cristal=mat_vcristal,
            mat_brillo=mat_vbrillo,
            mat_alfeizar=mat_valf,
            coleccion=col,
            eje_pared="X",
            signo_interior=1.0,
        )

    # 5. PUPITRES EN FILAS ESPACIADAS (3 filas x 4 columnas con amplio pasillo central y margen trasero)
    paleta_cuadernos = ("#EF4444", "#3B82F6", "#10B981", "#F59E0B", "#8B5CF6", "#EC4899")
    idx_p = 0
    for fila_y in (-0.95, -2.75, -4.55):
        for col_x in (-3.20, -1.25, 1.35, 3.30):
            _construir_pupitre(
                prefijo=f"Pupitre_{idx_p}",
                x=col_x,
                y=fila_y,
                coleccion=col,
                color_cuaderno=paleta_cuadernos[idx_p % len(paleta_cuadernos)],
            )
            idx_p += 1

    # Mesa del profesor a la izquierda de la pizarra con silla, portátil y manzana/trofeo reutilizados
    mat_mesa_prof = crear_material_solido("mat_col_mesa_prof", "#9A633E", roughness=0.48)
    crear_bloque(
        "Mesa_Profesor",
        dims=(1.45, 0.72, 0.76),
        ubicacion=(-2.65, 2.85, 0.38),
        material=mat_mesa_prof,
        coleccion=col,
        bevel=0.025,
    )
    crear_prop("silla", coleccion=col, ubicacion=(-2.65, 3.70, 0.0), rotacion_z_deg=180.0, escala=1.0, prefijo_nombre="Col_Prop_SillaProf")
    crear_prop("portatil", coleccion=col, ubicacion=(-2.45, 2.82, 0.76), rotacion_z_deg=15.0, escala=0.92, prefijo_nombre="Col_Prop_PortatilProf")
    crear_prop("trofeo", coleccion=col, ubicacion=(-3.12, 2.88, 0.76), escala=0.82, prefijo_nombre="Col_Prop_TrofeoProf")

    # Decoración adicional en el aula ampliada: estanterías con libros/cajas, mochilas, cuadros, plantas, perchero y mesa auxiliar
    construir_estanteria_interior("Col_Estanteria_Fondo_Izq", x=-4.95, y=y_fondo - 0.36, coleccion=col, rot_z_deg=0.0, ancho=1.50, alto=2.25, color_madera="#9A633E", semilla=1)
    construir_estanteria_interior("Col_Estanteria_Der_Sur", x=x_der - 0.36, y=-8.40, coleccion=col, rot_z_deg=90.0, ancho=1.55, alto=2.25, color_madera="#9A633E", semilla=4)
    construir_estanteria_interior("Col_Estanteria_Lectura", x=x_izq + 0.36, y=-11.80, coleccion=col, rot_z_deg=-90.0, ancho=1.55, alto=2.25, color_madera="#9A633E", semilla=2)

    construir_mesa_auxiliar("Col_Mesa_Aux_Trofeos", x=5.55, y=-2.80, coleccion=col, rot_z_deg=-90.0, color_madera="#9A633E")
    crear_prop("mochila", coleccion=col, ubicacion=(5.65, 2.25, 0.0), rotacion_z_deg=-70.0, escala=0.95, color_hex="#F97316", prefijo_nombre="Col_Prop_Mochila_1")
    crear_prop("mochila", coleccion=col, ubicacion=(-3.75, -0.95, 0.0), rotacion_z_deg=35.0, escala=0.92, color_hex="#2563EB", prefijo_nombre="Col_Prop_Mochila_2")
    crear_prop("pelota", coleccion=col, ubicacion=(-4.65, -9.50, 0.0), escala=1.0, prefijo_nombre="Col_Prop_Pelota")

    construir_perchero_pie("Col_Perchero_Entrada", x=x_der - 0.72, y=-4.15, coleccion=col, color_prenda="#EF4444")
    construir_papelera_urbana("Col_Papelera_Prof", x=-1.65, y=3.05, coleccion=col, color_cuerpo="#0284C7")
    construir_lampara_pie("Col_Lampara_Lectura", x=-5.65, y=-10.35, coleccion=col, color_pantalla="#FDE68A")

    construir_planta_maceta("Col_Planta_1", x=-5.75, y=4.65, z_base=0.0, coleccion=col, escala=1.14, color_flor="#F43F5E")
    construir_planta_maceta("Col_Planta_2", x=5.85, y=4.65, z_base=0.0, coleccion=col, escala=1.12, color_flor="#FACC15")
    construir_planta_maceta("Col_Planta_3", x=5.75, y=-12.60, z_base=0.0, coleccion=col, escala=1.14, color_flor="#EC4899")

    # Mapas y pósters educativos enmarcados en las paredes
    for idx_ce, (cx_e, cy_e, cz_e, w_e, h_e, eje_e, sig_e, cf_e, ca_e) in enumerate((
        (-3.25, y_fondo - 0.14, 2.55, 1.45, 1.02, "Y", 1.0, "#38BDF8", "#22C55E"),
        (3.65, y_fondo - 0.14, 3.25, 1.65, 0.96, "Y", 1.0, "#F97316", "#FEF08A"),
        (x_der - 0.14, -2.55, 2.45, 1.55, 1.05, "X", -1.0, "#6366F1", "#FACC15"),
        (x_der - 0.14, -10.80, 2.45, 1.55, 1.05, "X", -1.0, "#10B981", "#FEF08A"),
    )):
        construir_cuadro_pared(
            f"Col_Poster_Educativo_{idx_ce}",
            x=cx_e,
            y=cy_e,
            z=cz_e,
            ancho=w_e,
            alto=h_e,
            coleccion=col,
            eje_pared=eje_e,
            signo_interior=sig_e,
            color_marco="#B45309",
            color_fondo=cf_e,
            color_acento=ca_e,
        )

    # Cierre trasero del aula muy alejado (sombra=False) con tablón de anuncios y pósters para contraplanos
    crear_bloque(
        "Col_Pared_Sur",
        dims=(ancho_sala, 0.24, z_techo + 0.4),
        ubicacion=(x_centro_sala, y_sur, (z_techo + 0.4) * 0.5),
        material=mat_pared_sup,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Col_Zocalo_Sur",
        dims=(ancho_sala, 0.27, 1.20),
        ubicacion=(x_centro_sala, y_sur + 0.015, 0.60),
        material=mat_pared_inf,
        coleccion=col,
        bevel=0.01,
        sombra=False,
    )
    crear_bloque(
        "Col_Tablon_Corcho_Sur",
        dims=(3.10, 0.06, 1.35),
        ubicacion=(0.10, y_sur + 0.16, 2.25),
        material=mat_marco_piz,
        coleccion=col,
        bevel=0.02,
        sombra=False,
    )
    for idx_ps, x_ps in enumerate((-3.85, 4.05)):
        construir_cuadro_pared(
            f"Col_Poster_Sur_{idx_ps}",
            x=x_ps,
            y=y_sur + 0.15,
            z=2.35,
            ancho=1.55,
            alto=1.05,
            coleccion=col,
            eje_pared="Y",
            signo_interior=-1.0,
            color_marco="#B45309",
            color_fondo="#0EA5E9" if idx_ps == 0 else "#FB7185",
            color_acento="#FEF08A",
            sombra=False,
        )

    return {
        "modo_luz": "interior",
        "objetos": {},
        "camaras": CAMARAS_COLEGIO,
        "limites_camara": LIMITES_CAMARA_COLEGIO,
    }

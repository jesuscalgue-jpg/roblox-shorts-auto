"""
campo_futbol.py
Escenario exterior 'campo_futbol':
- Césped con franjas verdes alternas y líneas blancas reglamentarias.
- Dos porterías con postes blancos biselados y red simple.
- Gradas básicas escalonadas en un lateral con asientos de colores.
- Focos altos de estadio con paneles LED luminosos.
- Objeto independiente 'pelota_futbol' (balón clásico blanco y negro animable desde el guion).
"""

import math
import bpy
import bmesh
from .constructores import (
    configurar_cielo_gradiente,
    crear_bloque,
    crear_cilindro_lowpoly,
    crear_material_solido,
    crear_nube_lowpoly,
)

CAMARAS_CAMPO_FUTBOL = {
    "plano_general": {
        "posicion": (2.55, -8.60, 3.25),
        "objetivo": (0.0, 1.80, 1.20),
        "lens": 24.5,
        "peso_enfoque": 0.35,
    },
    "entrada": {
        "posicion": (3.65, -5.20, 1.65),
        "objetivo": (0.0, 1.40, 1.25),
        "lens": 28.0,
        "peso_enfoque": 0.45,
    },
    "porteria": {
        "posicion": (-1.65, 1.80, 1.48),
        "objetivo": (0.0, 9.10, 1.25),
        "lens": 30.0,
        "peso_enfoque": 0.35,
    },
    "gradas": {
        "posicion": (3.55, 1.20, 1.55),
        "objetivo": (-3.20, 1.20, 1.35),
        "lens": 28.0,
        "peso_enfoque": 0.40,
    },
    "contraplano": {
        "posicion": (-1.45, 7.85, 1.95),
        "objetivo": (0.0, -0.80, 1.20),
        "lens": 27.0,
        "peso_enfoque": 0.50,
    },
    "esquina_alta": {
        "posicion": (4.20, -6.20, 4.75),
        "objetivo": (-0.40, 2.20, 1.10),
        "lens": 24.5,
        "peso_enfoque": 0.35,
    },
    "lateral_bajo": {
        "posicion": (3.20, -1.50, 0.78),
        "objetivo": (-0.30, 2.80, 1.25),
        "lens": 29.5,
        "peso_enfoque": 0.50,
    },
}


def _crear_pelota_futbol(coleccion, radio=0.17):
    """
    Crea el objeto independiente 'pelota_futbol' como un icosaedro truncado
    bicolor (pentágonos negros y hexágonos blancos) con Bevel suave.
    """
    mat_blanco = crear_material_solido("mat_pelota_blanco", "#F8FAFC", roughness=0.28)
    mat_negro = crear_material_solido("mat_pelota_negro", "#111827", roughness=0.32)

    mesh = bpy.data.meshes.new("pelota_futbol_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=radio * 1.18)

    try:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.verts),
            offset=33.3,
            offset_type="PERCENT",
            segments=1,
            profile=0.5,
            affect="VERTICES",
        )
    except TypeError:
        # Respaldo compatible si cambia la firma en alguna versión de Blender
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True)

    # Normalizar todos los vértices a una esfera de radio exacto para rodar con suavidad
    for v in bm.verts:
        if v.co.length > 1e-6:
            v.co = v.co.normalized() * radio

    for idx_f, face in enumerate(bm.faces):
        face.smooth = True
        if len(face.verts) == 5:
            face.material_index = 1
        elif len(face.verts) == 6:
            face.material_index = 0
        else:
            face.material_index = idx_f % 2

    bm.to_mesh(mesh)
    bm.free()

    pelota = bpy.data.objects.new("pelota_futbol", mesh)
    pelota.location = (0.0, 0.35, radio)
    pelota["radio"] = radio
    coleccion.objects.link(pelota)

    pelota.data.materials.append(mat_blanco)
    pelota.data.materials.append(mat_negro)

    mod = pelota.modifiers.new(name="Bevel", type="BEVEL")
    mod.width = 0.006
    mod.segments = 2
    if hasattr(mod, "limit_method"):
        mod.limit_method = "ANGLE"
    return pelota


def _construir_porteria(prefijo, y_linea, signo_fondo, coleccion):
    """
    Construye una portería con postes blancos biselados, larguero, soportes traseros y red simple.
    signo_fondo = +1.0 para portería norte (fondo hacia +Y), -1.0 para portería sur (fondo hacia -Y).
    """
    mat_poste = crear_material_solido(f"mat_port_poste_{prefijo}", "#FFFFFF", roughness=0.28)
    mat_red = crear_material_solido(f"mat_port_red_{prefijo}", "#E2E8F0", roughness=0.55)

    ancho_g = 3.10
    alto_g = 1.95
    prof_g = 0.95
    s = float(signo_fondo)

    # Postes frontales y larguero
    for signo_x, gx in (("Izq", -ancho_g * 0.5), ("Der", ancho_g * 0.5)):
        crear_cilindro_lowpoly(
            f"{prefijo}_Poste_{signo_x}",
            radio_inf=0.055,
            radio_sup=0.055,
            alto=alto_g,
            ubicacion=(gx, y_linea, alto_g * 0.5),
            material=mat_poste,
            coleccion=coleccion,
            segmentos=12,
            bevel=0.008,
        )
        # Arco/soporte trasero inferior y superior
        crear_cilindro_lowpoly(
            f"{prefijo}_BaseTras_{signo_x}",
            radio_inf=0.038,
            radio_sup=0.038,
            alto=prof_g,
            ubicacion=(gx, y_linea + s * prof_g * 0.5, 0.04),
            material=mat_poste,
            coleccion=coleccion,
            segmentos=10,
            bevel=0.005,
            rotacion=(math.radians(90.0), 0.0, 0.0),
        )
        crear_cilindro_lowpoly(
            f"{prefijo}_SoporteSup_{signo_x}",
            radio_inf=0.035,
            radio_sup=0.035,
            alto=prof_g * 0.72,
            ubicacion=(gx, y_linea + s * prof_g * 0.36, alto_g - 0.03),
            material=mat_poste,
            coleccion=coleccion,
            segmentos=10,
            bevel=0.005,
            rotacion=(math.radians(90.0), 0.0, 0.0),
        )
        crear_cilindro_lowpoly(
            f"{prefijo}_PosteTras_{signo_x}",
            radio_inf=0.035,
            radio_sup=0.035,
            alto=alto_g,
            ubicacion=(gx, y_linea + s * prof_g * 0.72, alto_g * 0.5),
            material=mat_poste,
            coleccion=coleccion,
            segmentos=10,
            bevel=0.005,
        )

    crear_cilindro_lowpoly(
        f"{prefijo}_Larguero",
        radio_inf=0.055,
        radio_sup=0.055,
        alto=ancho_g + 0.10,
        ubicacion=(0.0, y_linea, alto_g),
        material=mat_poste,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.008,
        rotacion=(0.0, math.radians(90.0), 0.0),
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_BarraTras",
        radio_inf=0.035,
        radio_sup=0.035,
        alto=ancho_g,
        ubicacion=(0.0, y_linea + s * prof_g * 0.72, 0.04),
        material=mat_poste,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.005,
        rotacion=(0.0, math.radians(90.0), 0.0),
    )

    # Red trasera y redes laterales simples (entramado limpio de cuerdas low-poly)
    y_red_tras = y_linea + s * prof_g * 0.72
    num_v = 11
    for i in range(num_v):
        xr = -ancho_g * 0.5 + (ancho_g * i) / float(num_v - 1)
        crear_bloque(
            f"{prefijo}_RedTras_V_{i}",
            dims=(0.016, 0.016, alto_g - 0.04),
            ubicacion=(xr, y_red_tras, alto_g * 0.5),
            material=mat_red,
            coleccion=coleccion,
            bevel=0.0,
            suavizar=False,
        )
        crear_bloque(
            f"{prefijo}_RedTecho_L_{i}",
            dims=(0.016, prof_g * 0.72, 0.016),
            ubicacion=(xr, y_linea + s * prof_g * 0.36, alto_g - 0.03),
            material=mat_red,
            coleccion=coleccion,
            bevel=0.0,
            suavizar=False,
        )
    num_h = 7
    for j in range(1, num_h):
        zr = (alto_g * j) / float(num_h)
        crear_bloque(
            f"{prefijo}_RedTras_H_{j}",
            dims=(ancho_g, 0.016, 0.016),
            ubicacion=(0.0, y_red_tras, zr),
            material=mat_red,
            coleccion=coleccion,
            bevel=0.0,
            suavizar=False,
        )
        for signo_x, gx in (("Izq", -ancho_g * 0.5), ("Der", ancho_g * 0.5)):
            crear_bloque(
                f"{prefijo}_RedLat_H_{signo_x}_{j}",
                dims=(0.016, prof_g * 0.72, 0.016),
                ubicacion=(gx, y_linea + s * prof_g * 0.36, zr),
                material=mat_red,
                coleccion=coleccion,
                bevel=0.0,
                suavizar=False,
            )


def _construir_foco_estadio(prefijo, x, y, coleccion, apuntar_a=(0.0, 1.5)):
    """Torre metálica alta con parrilla de focos LED brillantes."""
    mat_torre = crear_material_solido(f"mat_foco_torre_{prefijo}", "#334155", roughness=0.38, metallic=0.72)
    mat_led = crear_material_solido(
        f"mat_foco_led_{prefijo}",
        "#FFFFFF",
        roughness=0.10,
        emission_hex="#FEFCE8",
        emission_strength=6.5,
    )

    alto_t = 6.40
    crear_bloque(
        f"{prefijo}_Pedestal",
        dims=(0.55, 0.55, 0.45),
        ubicacion=(x, y, 0.225),
        material=mat_torre,
        coleccion=col if (col := coleccion) else coleccion,
        bevel=0.025,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Mastil",
        radio_inf=0.14,
        radio_sup=0.09,
        alto=alto_t,
        ubicacion=(x, y, alto_t * 0.5 + 0.20),
        material=mat_torre,
        coleccion=coleccion,
        segmentos=10,
        bevel=0.012,
    )

    ang_z = math.atan2(apuntar_a[1] - y, apuntar_a[0] - x) - math.pi * 0.5
    cabezal = bpy.data.objects.new(f"{prefijo}_Cabezal_Root", None)
    cabezal.location = (x, y, alto_t + 0.35)
    cabezal.rotation_euler = (math.radians(28.0), 0.0, ang_z)
    coleccion.objects.link(cabezal)

    crear_bloque(
        f"{prefijo}_Bastidor",
        dims=(1.28, 0.16, 0.78),
        ubicacion=(0.0, 0.0, 0.0),
        material=mat_torre,
        coleccion=coleccion,
        bevel=0.02,
        padre=cabezal,
    )
    for idx_f, (fx, fz) in enumerate([
        (-0.40, 0.18), (0.0, 0.18), (0.40, 0.18),
        (-0.40, -0.18), (0.0, -0.18), (0.40, -0.18),
    ]):
        crear_bloque(
            f"{prefijo}_Bombilla_{idx_f}",
            dims=(0.30, 0.06, 0.24),
            ubicacion=(fx, 0.08, fz),
            material=mat_led,
            coleccion=coleccion,
            bevel=0.012,
            padre=cabezal,
        )


def construir_escenario_campo_futbol(frame_fin=72):
    col = bpy.data.collections.new("Escenario_Campo_Futbol")
    bpy.context.scene.collection.children.link(col)

    configurar_cielo_gradiente(
        paradas_color=[
            (0.00, "#FEF3C7"),
            (0.25, "#99F6FF"),
            (0.60, "#38BDF8"),
            (1.00, "#0284C7"),
        ],
        z_min=-0.06,
        z_max=0.48,
        intensidad=1.16,
    )

    # Pradera exterior circundante
    mat_exterior = crear_material_solido("mat_fut_exterior", "#15803D", roughness=0.84)
    crear_bloque(
        "Fut_Terreno_Base",
        dims=(54.0, 54.0, 0.14),
        ubicacion=(0.0, 2.0, -0.09),
        material=mat_exterior,
        coleccion=col,
        bevel=0.0,
        suavizar=False,
    )

    # 1. CÉSPED CON FRANJAS VERDES Y LÍNEAS BLANCAS (superficie exacta en z = 0.0)
    mat_cesped_a = crear_material_solido("mat_fut_cesped_a", "#2EAD3B", roughness=0.78)
    mat_cesped_b = crear_material_solido("mat_fut_cesped_b", "#22912E", roughness=0.78)
    mat_linea = crear_material_solido("mat_fut_linea_blanca", "#F8FAFC", roughness=0.42)

    ancho_campo = 8.20
    y_sur = -6.80
    y_norte = 9.20
    num_franjas = 10
    largo_franja = (y_norte - y_sur) / float(num_franjas)

    for i in range(num_franjas):
        yf = y_sur + (i + 0.5) * largo_franja
        mat_f = mat_cesped_a if i % 2 == 0 else mat_cesped_b
        crear_bloque(
            f"Fut_Franja_Cesped_{i}",
            dims=(ancho_campo + 1.2, largo_franja + 0.01, 0.08),
            ubicacion=(0.0, yf, -0.04),
            material=mat_f,
            coleccion=col,
            bevel=0.0,
            suavizar=False,
        )

    y_centro = (y_sur + y_norte) * 0.5  # y = 1.20
    largo_campo = y_norte - y_sur       # 16.0
    z_lin = 0.005
    g_lin = 0.09

    # Bandas laterales, líneas de fondo y línea de medio campo
    for sx_nom, lx in (("Izq", -ancho_campo * 0.5), ("Der", ancho_campo * 0.5)):
        crear_bloque(
            f"Fut_Linea_Banda_{sx_nom}",
            dims=(g_lin, largo_campo, 0.010),
            ubicacion=(lx, y_centro, z_lin),
            material=mat_linea,
            coleccion=col,
            bevel=0.002,
        )
    for sy_nom, ly in (("Sur", y_sur), ("Norte", y_norte), ("Centro", y_centro)):
        crear_bloque(
            f"Fut_Linea_{sy_nom}",
            dims=(ancho_campo + g_lin, g_lin, 0.010),
            ubicacion=(0.0, ly, z_lin),
            material=mat_linea,
            coleccion=col,
            bevel=0.002,
        )

    # Círculo central y punto de saque
    num_seg_circ = 24
    radio_circ = 1.65
    largo_seg = (2.0 * math.pi * radio_circ) / num_seg_circ * 1.06
    for k in range(num_seg_circ):
        ang = (k / float(num_seg_circ)) * 2.0 * math.pi
        crear_bloque(
            f"Fut_Circulo_Central_{k}",
            dims=(largo_seg, g_lin, 0.010),
            ubicacion=(math.cos(ang) * radio_circ, y_centro + math.sin(ang) * radio_circ, z_lin),
            material=mat_linea,
            coleccion=col,
            bevel=0.002,
            rotacion=(0.0, 0.0, ang + math.pi * 0.5),
        )
    crear_cilindro_lowpoly(
        "Fut_Punto_Central",
        radio_inf=0.14,
        radio_sup=0.14,
        alto=0.012,
        ubicacion=(0.0, y_centro, z_lin),
        material=mat_linea,
        coleccion=col,
        segmentos=14,
        bevel=0.002,
    )

    # Áreas de penalti en ambas porterías
    ancho_area, prof_area = 5.20, 2.35
    for nom_a, y_base, s_dir in (("Norte", y_norte, -1.0), ("Sur", y_sur, 1.0)):
        crear_bloque(
            f"Fut_Area_Front_{nom_a}",
            dims=(ancho_area, g_lin, 0.010),
            ubicacion=(0.0, y_base + s_dir * prof_area, z_lin),
            material=mat_linea,
            coleccion=col,
            bevel=0.002,
        )
        for sx_a, xa in (("Izq", -ancho_area * 0.5), ("Der", ancho_area * 0.5)):
            crear_bloque(
                f"Fut_Area_Lat_{nom_a}_{sx_a}",
                dims=(g_lin, prof_area, 0.010),
                ubicacion=(xa, y_base + s_dir * prof_area * 0.5, z_lin),
                material=mat_linea,
                coleccion=col,
                bevel=0.002,
            )

    # 2. DOS PORTERÍAS CON RED SIMPLE
    _construir_porteria("Porteria_Norte", y_linea=y_norte, signo_fondo=1.0, coleccion=col)
    _construir_porteria("Porteria_Sur", y_linea=y_sur, signo_fondo=-1.0, coleccion=col)

    # 3. GRADAS BÁSICAS EN UN LATERAL (lateral izquierdo visible en encuadres 9:16) + vallas publicitarias
    mat_hormigon = crear_material_solido("mat_fut_grada_horm", "#CBD5E1", roughness=0.72)
    colores_asientos = ("#EF4444", "#2563EB", "#FACC15", "#10B981")

    x_base_grada = -4.65
    largo_grada = 13.8
    for nivel in range(4):
        xg = x_base_grada - nivel * 0.62
        alto_n = 0.44 * (nivel + 1)
        crear_bloque(
            f"Grada_Escalon_{nivel}",
            dims=(0.66, largo_grada, alto_n),
            ubicacion=(xg, y_centro, alto_n * 0.5 - 0.02),
            material=mat_hormigon,
            coleccion=col,
            bevel=0.022,
        )
        mat_asiento = crear_material_solido(
            f"mat_fut_asiento_{nivel}",
            colores_asientos[nivel % len(colores_asientos)],
            roughness=0.40,
        )
        for idx_as, ya in enumerate([y_centro - 5.6 + m * 0.95 for m in range(13)]):
            crear_bloque(
                f"Grada_Asiento_{nivel}_{idx_as}",
                dims=(0.34, 0.58, 0.12),
                ubicacion=(xg + 0.08, ya, alto_n + 0.04),
                material=mat_asiento,
                coleccion=col,
                bevel=0.025,
            )

    # Vallas publicitarias bajas de colores alrededor del fondo norte y banda derecha
    paleta_vallas = ("#1D4ED8", "#F97316", "#10B981", "#E11D48")
    for idx_vp, x_vp in enumerate((-3.5, 3.5)):
        mat_vp = crear_material_solido(f"mat_fut_valla_n_{idx_vp}", paleta_vallas[idx_vp], roughness=0.42)
        crear_bloque(
            f"Fut_Valla_Fondo_{idx_vp}",
            dims=(2.4, 0.12, 0.62),
            ubicacion=(x_vp, y_norte + 1.35, 0.31),
            material=mat_vp,
            coleccion=col,
            bevel=0.02,
        )
    for idx_vd in range(5):
        mat_vd = crear_material_solido(f"mat_fut_valla_d_{idx_vd}", paleta_vallas[idx_vd % 4], roughness=0.42)
        crear_bloque(
            f"Fut_Valla_Der_{idx_vd}",
            dims=(0.12, 2.55, 0.62),
            ubicacion=(5.35, -3.8 + idx_vd * 2.75, 0.31),
            material=mat_vd,
            coleccion=col,
            bevel=0.02,
        )

    # 4. FOCOS ALTOS DE ESTADIO en las 4 esquinas
    for nom_f, fx, fy in [
        ("Foco_NO", -4.65, y_norte + 1.15),
        ("Foco_NE", 4.65, y_norte + 1.15),
        ("Foco_SO", -4.65, y_sur - 1.15),
        ("Foco_SE", 4.65, y_sur - 1.15),
    ]:
        _construir_foco_estadio(nom_f, x=fx, y=fy, coleccion=col, apuntar_a=(0.0, y_centro))

    # Nubes low-poly animadas en el cielo
    for nom_n, nx, ny, nz, esc_n in [
        ("Fut_Nube_1", -2.6, 15.0, 6.2, 1.05),
        ("Fut_Nube_2", 1.5, 16.5, 7.2, 1.22),
        ("Fut_Nube_3", 4.4, 14.8, 6.0, 0.95),
    ]:
        crear_nube_lowpoly(nom_n, nx, ny, nz, escala=esc_n, coleccion=col, frame_fin=frame_fin)

    # 5. OBJETO INDEPENDIENTE 'pelota_futbol'
    pelota = _crear_pelota_futbol(coleccion=col, radio=0.17)

    return {
        "modo_luz": "exterior",
        "objetos": {"pelota_futbol": pelota},
        "camaras": CAMARAS_CAMPO_FUTBOL,
        "limites_camara": None,
    }

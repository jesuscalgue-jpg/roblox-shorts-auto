"""Catálogo de utilería low-poly. listar_props() funciona también sin Blender.

    foco = crear_prop("linterna", "Foco", luz="SPOT", potencia=35)
    acoplar_prop_mano(nino, foco, "izquierda")
    puerta = crear_prop("puerta", ubicacion=(2, 1, 0), angulo_apertura=85, frame=24)
    extras = poblar_escena_props(bpy.context.scene, "pueblo", semilla=4)

Las raíces se colocan por la base. Al acoplar se traslada el origen al agarre.
rotacion_z usa radianes como Blender. rotacion_z_deg y angulo_apertura usan grados.
"""

import math
import os
import random
from functools import lru_cache, partial
from importlib import import_module
from pathlib import Path
from types import FunctionType, SimpleNamespace

try:
    import bpy
    import bmesh
    from mathutils import Matrix, Vector
except ImportError:  # Permite importar catálogos y validadores desde generar_guion.py sin bpy
    bpy = None

_ORIGINALES = (
    "dinero",
    "movil",
    "mochila",
    "trofeo",
    "caja_misteriosa",
    "pizza",
    "hamburguesa",
    "linterna",
    "llave",
    "portatil",
    "regalo",
    "pelota",
    "silla",
    "sofa",
    "camara",
    "diamante",
    "cartel_texto",
)

ACCESORIOS_VALIDOS = (
    "gorra",
    "gafas",
    "corona",
    "auriculares",
)

ALIAS_PROPS = {
    "billetes": "dinero",
    "fajo": "dinero",
    "efectivo": "dinero",
    "telefono": "movil",
    "celular": "movil",
    "smartphone": "movil",
    "bolso": "mochila",
    "copa": "trofeo",
    "premio": "trofeo",
    "caja": "caja_misteriosa",
    "misterio": "caja_misteriosa",
    "burger": "hamburguesa",
    "comida": "hamburguesa",
    "antorcha": "linterna",
    "laptop": "portatil",
    "ordenador": "portatil",
    "computadora": "portatil",
    "obsequio": "regalo",
    "paquete": "regalo",
    "balon": "pelota",
    "bola": "pelota",
    "sillon": "sofa",
    "foto": "camara",
    "camara_fotos": "camara",
    "gema": "diamante",
    "joya": "diamante",
    "cartel": "cartel_texto",
    "letrero": "cartel_texto",
    "pancarta": "cartel_texto",
    "mesa_auxiliar": "mesa",
    "estanteria_interior": "estanteria",
    "planta_maceta": "maceta",
    "buzon_calle": "buzon",
    "banco_madera": "banco_parque",
    "papelera_urbana": "papelera",
    "senal_calle": "cartel_letrero",
    "valla_tramo": "valla_madera",
    "puerta_interior": "puerta",
    "perchero_pie": "perchero",
    "ventana_detallada": "ventana",
    "arbol_lowpoly": "arbol",
    "casa_orientable": "casa",
    "nube_lowpoly": "nube",
    "atm": "cajero",
    "billete": "billete_dinero",
    "balon_futbol": "pelota_futbol",
    "monitor": "pc_monitor",
    "monitor_ecg": "monitor_hospital",
    "mesa_centro_marmol": "mesa_centro",
    "fuente_central": "fuente",
    "cuadro_monumental": "cuadro_lujo",
    "cartel_tienda_detallado": "cartel_tienda",
    "sombrilla_y_tumbona": "sombrilla_tumbona",
    "cajas_madera": "caja_madera",
}

ALIAS_ACCESORIOS = {
    "gorro": "gorra",
    "sombrero": "gorra",
    "casco": "gorra",
    "lentes": "gafas",
    "gafas_de_sol": "gafas",
    "anteojos": "gafas",
    "rey": "corona",
    "tiara": "corona",
    "cascos": "auriculares",
    "headphones": "auriculares",
}


# Nombres de las piezas de cada decorado. Se selecciona un ejemplar de cada
# modelo (p. ej. el primer pupitre), no cada repetición ni paredes o pavimento.
# Un espacio separa prefijos de piezas del mismo modelo.
_INTEGRADOS = {
    "dormitorio": {
        "cama": "Cama_", "almohada": "Cama_Almohada_0", "cojin": "Cama_Cojin",
        "mesita_noche": "Mesita_", "lampara_mesa": "Lampara_Mesita_",
        "cortinas": "Dorm_Barra_Cortina Dorm_Cortina_", "armario": "Armario_",
        "escritorio": "Dorm_Escritorio_",
    },
    "colegio": {
        "pupitre": "Pupitre_0_", "silla_escolar": "Pupitre_0_Asiento Pupitre_0_Respaldo Pupitre_0_PataSilla",
        "cuaderno": "Pupitre_0_Cuaderno Pupitre_0_Pagina", "taquilla": "Taquilla_Fondo_0_",
        "pizarra": "Pizarra_", "borrador": "Pizarra_Borrador", "tiza": "Pizarra_Tiza_0",
        "reloj_pared": "Reloj_", "mesa_profesor": "Mesa_Profesor",
        "tablon_corcho": "Col_Tablon_Corcho_Sur", "panel_led": "Col_Panel_LED_0",
    },
    "hospital": {
        "camilla": "Camilla_", "gotero": "Gotero_", "bolsa_suero": "Gotero_Bolsa",
        "monitor_hospital": "Monitor_", "cortina_hospital": "Cortina_",
        "silla_acompanante": "Silla_", "mesa_consulta": "Hosp_Mesa_Consulta",
        "cartel_hospital": "Hosp_Cartel_ Hosp_Cruz_", "panel_clinico": "Hosp_Panel_Techo_0",
    },
    "mansion": {
        "sofa_lujo": "Sofa_", "mesa_centro": "Mesa_Centro_", "chimenea": "Chimenea_",
        "lampara_arana": "Arana_Salon_", "cuadro_lujo": "Cuadro_Salon_PB_",
        "pedestal": "Mansion_Pedestal_Izq_0", "anfora": "Mansion_Anfora_Izq_0",
        "maceta_lujo": "Mansion_Maceta_FG_Izq Mansion_Planta_FG_Izq",
        "alfombra_lujo": "Mansion_Alfombra_Oro Mansion_Alfombra_Burdeos Mansion_Alfombra_Centro",
        "cortina_lujo": "Mansion_Cortina_0_", "escalera": "Escalera_", "galeria": "Galeria_",
    },
    "banco": {
        "cajero": "ATM_Cuerpo_0 ATM_Pantalla_0 ATM_Ranura_0",
        "cordon_vip": "Poste_VIP_Izq_0_ Mastil_VIP_Izq_0_ Cordon_VIP_Y_Izq_0",
        "banco_espera": "Banco_Espera_Asiento_Izq Banco_Espera_Patas_Izq",
        "macetero_banco": "Banco_Macetero_Izq Banco_Copa_Planta_Izq",
        "columna": "Banco_Col_Izq_0_", "mostrador_banco": "Mostrador_Izq_",
        "pc_monitor": "Mostrador_Izq_Monitor_0 Mostrador_Izq_Pantalla_0",
        "bandeja_documentos": "Mostrador_Izq_Bandeja_0", "mesa_oficina": "Mesa_Oficina_Fondo_Izq",
        "lingote": "Lingotes_Mesa_Izq", "pila_oro": "Boveda_Pedestal_ Boveda_Lingote_ Boveda_Fajo_",
        "puerta_boveda": "Boveda_Disco_ Boveda_Aro_ Boveda_Radio_",
        "boveda": "Boveda_", "portico_banco": "Portico_ Banco_Texto_3D",
        "alfombra_imperial": "Banco_Alfombra_Borde Banco_Alfombra_Roja",
        "puerta_banco": "Banco_Puerta_Entrada_ Banco_Tirador_Entrada_",
        "claraboya": "Banco_Claraboya_Marco_0 Banco_Claraboya_Luz_0",
    },
    "prision": {
        "barrotes": "Celda_PB_0_", "litera": "Int_PB_0_Bastidor Int_PB_0_Colchon Int_PB_0_Almohada Int_PB_0_PosteLit",
        "lavabo": "Int_PB_0_Lavabo", "mesa_comedor": "Mesa_Comedor_0_",
        "taburete_comedor": "Mesa_Comedor_0_Taburete_0 Mesa_Comedor_0_PieTab_0",
        "bandeja": "Mesa_Comedor_0_Bandeja_0", "garita": "Garita_Mostrador",
        "sirena": "Garita_Sirena", "ventanilla_cocina": "Ventanilla_Cocina_",
        "puerta_blindada": "Prision_Puerta_Blindada_Sur Prision_Texto_Bloque",
        "porton_patio": "Porton_Patio_ Prision_Texto_Patio", "lampara_prision": "Prision_Lampara_0",
        "ventanuco": "Int_PB_0_Ventanuco", "pasarela": "Celdas_Pasarela_Metal Pasarela_",
        "canasta": "Patio_Poste_Basket Patio_Tablero_Basket Patio_Aro_Basket",
        "banco_pesas": "Patio_Banco_Pesas", "pesas": "Patio_Barra_Pesas Patio_Disco_Pesa",
        "torre_vigilancia": "Patio_Torre_",
    },
    "parque": {
        "banco_parque": "Banco_Plaza_SO_", "papelera_parque": "Parque_Papelera_Izq",
        "carrito_helados": "Carrito_", "fuente": "Fuente_", "glorieta": "Glorieta_",
        "arco_parque": "Parque_Pilar_Entrada Parque_Dintel_Entrada Parque_Texto_Entrada",
    },
    "campo_futbol": {
        "porteria": "Porteria_Norte_", "grada": "Grada_", "asiento_grada": "Grada_Asiento_0_0",
        "foco_estadio": "Foco_NO_", "valla_publicitaria": "Fut_Valla_Fondo_0",
    },
    "playa": {
        "palmera": "Palmera_Izq_1_", "coco": "Palmera_Izq_1_Coco_0",
        "sombrilla_tumbona": "Sombrilla_1_", "sombrilla": "Sombrilla_1_Mastil Sombrilla_1_Gajo",
        "tumbona": "Sombrilla_1_Tumbona Sombrilla_1_Toalla", "toalla": "Sombrilla_1_Toalla",
        "castillo_arena": "Castillo_", "tabla_surf": "Tabla_Surf_0", "velero": "Velero_",
        "chiringuito": "Chiringuito_", "barra_playa": "Chiringuito_Barra_",
        "taburete": "Chiringuito_Taburete_Pie_0 Chiringuito_Taburete_Asiento_0",
        "vaso": "Chiringuito_Vaso_0", "cartel_playa": "Chiringuito_Cartel_",
        "muelle": "Muelle_", "barandilla": "Paseo_Poste_Sur_ Paseo_Barandilla_Sur",
    },
    "tienda": {
        "mostrador": "Mostrador_", "caja_registradora": "Caja_Registradora Caja_Visor",
        "botella": "Producto_Botella_0_1 Producto_BotTapon_0_1",
        "tarro": "Producto_Tarro_0_2 Producto_TarroTapa_0_2",
        "caja_cereales": "Producto_Caja_0_0 Producto_CajaEtiq_0_0",
        "estanteria_productos": "Producto_",
    },
    "estanteria": {"libro": "Baldas_Libro_1_0", "caja_organizadora": "Baldas_CajaOrg_0"},
}

_FUENTES = {nombre: fuente for fuente, modelos in _INTEGRADOS.items() for nombre in modelos}
_RENDER = {"casa_detallada": "exterior", "lampara_tienda": "interior", "cartel_tienda": "interior"}
_COMUNES = {
    "interior": ("mesa", "estanteria", "lampara_pie", "alfombra", "cuadro_pared", "papelera",
                 "puerta", "lampara_colgante", "perchero", "ventana"),
    "exterior": ("farola", "banco_urbano", "buzon", "cartel_letrero", "valla_madera", "arbusto",
                 "maceta", "macetero_urbano", "caja_madera", "arbol", "casa", "nube"),
    "mano": ("fajo_dinero", "pelota_futbol"),
}
_NUEVOS = {
    "mano": ("billete_dinero", "taza", "radio", "carta_sobre", "reloj_mano", "bolsa_compra"),
    "interior": ("tv_mueble", "nevera", "microondas"),
    "exterior": ("cubo_basura", "semaforo", "roca", "pozo", "barril", "cono_trafico"),
}
_MANUALES = {"libro", "cuaderno", "botella", "tarro", "caja_cereales", "lingote", "vaso",
             "tiza", "borrador", "bandeja", "coco", "cojin", "almohada", "toalla", "bolsa_suero"}


def _inventario():
    for nombre in _ORIGINALES:
        yield nombre, "interior" if nombre in ("silla", "sofa") else "mano", "props"
    for categoria, nombres in _COMUNES.items():
        for nombre in nombres:
            origen = {"fajo_dinero": "dinero", "pelota_futbol": "campo_futbol"}.get(nombre, "constructores")
            yield nombre, categoria, origen
    for nombre, categoria in _RENDER.items():
        yield nombre, categoria, "render_blender"
    for nombre, fuente in _FUENTES.items():
        exterior = fuente in ("playa", "parque", "campo_futbol") or nombre in (
            "canasta", "banco_pesas", "pesas", "torre_vigilancia")
        categoria = "mano" if nombre in _MANUALES else "exterior" if exterior else "interior"
        yield nombre, categoria, fuente
    for categoria, nombres in _NUEVOS.items():
        for nombre in nombres:
            yield nombre, categoria, "nuevo"
    for nombre in ACCESORIOS_VALIDOS:
        yield nombre, "accesorio", "personaje_base.blend" if nombre == "gorra" else "props"
    yield "collar_perro", "accesorio", "perro_base.blend"


_CATALOGO = {n: (cat, origen) for n, cat, origen in _inventario()}
PROPS_VALIDOS = tuple(n for n, (c, _) in _CATALOGO.items() if c != "accesorio")
PROPS_MANO_VALIDOS = tuple(n for n, (c, _) in _CATALOGO.items() if c == "mano")


def listar_props():
    """Devuelve fichas independientes por nombre, con categoría, procedencia y alias."""
    return {
        n: {"categoria": categoria, "origen": "nuevo" if fuente == "nuevo" else "reutilizado",
            "reutilizado": fuente != "nuevo", "fuente": fuente,
            "alias": tuple(a for a, destino in (ALIAS_PROPS | ALIAS_ACCESORIOS).items() if destino == n)}
        for n, (categoria, fuente) in _CATALOGO.items()
    }


def normalizar_nombre_prop(nombre):
    """Normaliza un nombre de prop; devuelve None si no existe o está vacío."""
    if not nombre or not isinstance(nombre, str):
        return None
    limpio = nombre.strip().lower().replace(" ", "_")
    if limpio in ("ninguno", "none", "null", ""):
        return None
    if limpio in _CATALOGO:
        return limpio
    return ALIAS_PROPS.get(limpio)


def normalizar_nombre_accesorio(nombre):
    """Normaliza un nombre de accesorio; devuelve None si no aplica."""
    if not nombre or not isinstance(nombre, str):
        return None
    limpio = nombre.strip().lower().replace(" ", "_")
    if limpio in ("ninguno", "none", "null", "false", ""):
        return None
    if limpio in ACCESORIOS_VALIDOS:
        return limpio
    return ALIAS_ACCESORIOS.get(limpio)


# ---------------------------------------------------------------------------
# Constructores individuales de los 17 props low-poly (origen en base z = 0.0)
# ---------------------------------------------------------------------------

def _prop_dinero(prefijo, raiz, coleccion):
    mat_verde = crear_material_solido("mat_prop_billete", "#16A34A", roughness=0.55)
    mat_verde_cl = crear_material_solido("mat_prop_billete_cl", "#4ADE80", roughness=0.55)
    mat_faja = crear_material_solido("mat_prop_faja", "#FEF3C7", roughness=0.50)
    mat_oro = crear_material_solido("mat_prop_oro", "#FACC15", roughness=0.30, metallic=0.82)

    for i, dz in enumerate((0.03, 0.085)):
        crear_bloque(
            f"{prefijo}_Fajo_{i}",
            dims=(0.25, 0.14, 0.05),
            ubicacion=(0.0, 0.0, dz),
            material=mat_verde if i == 0 else mat_verde_cl,
            coleccion=coleccion,
            bevel=0.008,
            rotacion=(0.0, 0.0, math.radians(5.0 * i)),
            padre=raiz,
        )
    crear_bloque(
        f"{prefijo}_Banda",
        dims=(0.06, 0.148, 0.112),
        ubicacion=(0.0, 0.0, 0.058),
        material=mat_faja,
        coleccion=coleccion,
        bevel=0.005,
        padre=raiz,
    )
    for idx_m, (mx, my, mz) in enumerate(((0.08, -0.03, 0.125), (0.05, 0.03, 0.125))):
        crear_cilindro_lowpoly(
            f"{prefijo}_Moneda_{idx_m}",
            radio_inf=0.032,
            radio_sup=0.032,
            alto=0.018,
            ubicacion=(mx, my, mz),
            material=mat_oro,
            coleccion=coleccion,
            segmentos=10,
            bevel=0.003,
            padre=raiz,
        )


def _prop_movil(prefijo, raiz, coleccion):
    mat_cuerpo = crear_material_solido("mat_prop_movil_body", "#1E293B", roughness=0.38, metallic=0.65)
    mat_pantalla = crear_material_solido(
        "mat_prop_movil_scr",
        "#38BDF8",
        roughness=0.15,
        emission_hex="#38BDF8",
        emission_strength=1.5,
    )
    crear_bloque(
        f"{prefijo}_Carcasa",
        dims=(0.14, 0.026, 0.25),
        ubicacion=(0.0, 0.0, 0.125),
        material=mat_cuerpo,
        coleccion=coleccion,
        bevel=0.014,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Pantalla",
        dims=(0.118, 0.008, 0.215),
        ubicacion=(0.0, -0.012, 0.125),
        material=mat_pantalla,
        coleccion=coleccion,
        bevel=0.004,
        padre=raiz,
    )


def _prop_mochila(prefijo, raiz, coleccion, color_hex=None):
    mat_tela = crear_material_solido("mat_prop_mochila", color_hex or "#EF4444", roughness=0.60)
    mat_bolsillo = crear_material_solido("mat_prop_mochila_bol", "#1E293B", roughness=0.55)
    mat_crem = crear_material_solido("mat_prop_oro", "#FACC15", roughness=0.30, metallic=0.82)

    crear_bloque(
        f"{prefijo}_Cuerpo",
        dims=(0.48, 0.22, 0.54),
        ubicacion=(0.0, 0.0, 0.27),
        material=mat_tela,
        coleccion=coleccion,
        bevel=0.055,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Bolsillo",
        dims=(0.36, 0.08, 0.24),
        ubicacion=(0.0, 0.13, 0.17),
        material=mat_bolsillo,
        coleccion=coleccion,
        bevel=0.025,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Cremallera",
        dims=(0.30, 0.02, 0.025),
        ubicacion=(0.0, 0.172, 0.24),
        material=mat_crem,
        coleccion=coleccion,
        bevel=0.005,
        padre=raiz,
    )
    for signo, dx in (("Izq", -0.15), ("Der", 0.15)):
        crear_bloque(
            f"{prefijo}_Correa_{signo}",
            dims=(0.075, 0.06, 0.46),
            ubicacion=(dx, -0.11, 0.27),
            material=mat_bolsillo,
            coleccion=coleccion,
            bevel=0.015,
            padre=raiz,
        )


def _prop_trofeo(prefijo, raiz, coleccion):
    mat_base = crear_material_solido("mat_prop_pedestal", "#1E293B", roughness=0.45)
    mat_oro = crear_material_solido(
        "mat_prop_trofeo_oro",
        "#FACC15",
        roughness=0.25,
        metallic=0.88,
        emission_hex="#FEF08A",
        emission_strength=0.25,
    )
    crear_bloque(
        f"{prefijo}_Pedestal",
        dims=(0.18, 0.18, 0.10),
        ubicacion=(0.0, 0.0, 0.05),
        material=mat_base,
        coleccion=coleccion,
        bevel=0.015,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Tallo",
        radio_inf=0.055,
        radio_sup=0.035,
        alto=0.12,
        ubicacion=(0.0, 0.0, 0.16),
        material=mat_oro,
        coleccion=coleccion,
        segmentos=10,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Copa",
        radio_inf=0.065,
        radio_sup=0.145,
        alto=0.22,
        ubicacion=(0.0, 0.0, 0.32),
        material=mat_oro,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.014,
        padre=raiz,
    )
    for signo, dx in (("Izq", -0.145), ("Der", 0.145)):
        crear_bloque(
            f"{prefijo}_Asa_{signo}",
            dims=(0.065, 0.032, 0.14),
            ubicacion=(dx, 0.0, 0.33),
            material=mat_oro,
            coleccion=coleccion,
            bevel=0.016,
            padre=raiz,
        )


def _prop_caja_misteriosa(prefijo, raiz, coleccion):
    mat_caja = crear_material_solido("mat_prop_misterio", "#7C3AED", roughness=0.45)
    mat_borde = crear_material_solido("mat_prop_oro", "#FACC15", roughness=0.30, metallic=0.82)
    mat_txt = crear_material_solido(
        "mat_prop_interrogacion",
        "#FEF08A",
        roughness=0.20,
        emission_hex="#FACC15",
        emission_strength=1.2,
    )
    crear_bloque(
        f"{prefijo}_Cubo",
        dims=(0.44, 0.44, 0.44),
        ubicacion=(0.0, 0.0, 0.22),
        material=mat_caja,
        coleccion=coleccion,
        bevel=0.035,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Faja_H",
        dims=(0.455, 0.455, 0.07),
        ubicacion=(0.0, 0.0, 0.22),
        material=mat_borde,
        coleccion=coleccion,
        bevel=0.012,
        padre=raiz,
    )
    for nom_c, oy, rz in (("Frente", -0.23, 0.0), ("Atras", 0.23, math.pi)):
        crear_texto_3d(
            f"{prefijo}_Signo_{nom_c}",
            "?",
            tamano=0.28,
            ubicacion=(0.0, oy, 0.22),
            material=mat_txt,
            coleccion=coleccion,
            rotacion=(math.radians(90.0), 0.0, rz),
            extrude=0.018,
            padre=raiz,
        )


def _prop_pizza(prefijo, raiz, coleccion):
    mat_masa = crear_material_solido("mat_prop_masa", "#D97706", roughness=0.65)
    mat_queso = crear_material_solido("mat_prop_queso", "#FACC15", roughness=0.48)
    mat_pep = crear_material_solido("mat_prop_pepperoni", "#DC2626", roughness=0.45)

    crear_cilindro_lowpoly(
        f"{prefijo}_Borde_Masa",
        radio_inf=0.19,
        radio_sup=0.20,
        alto=0.042,
        ubicacion=(0.0, 0.0, 0.021),
        material=mat_masa,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.012,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Queso",
        radio_inf=0.165,
        radio_sup=0.165,
        alto=0.018,
        ubicacion=(0.0, 0.0, 0.044),
        material=mat_queso,
        coleccion=coleccion,
        segmentos=12,
        padre=raiz,
    )
    for idx_p, (px, py) in enumerate(((0.0, 0.0), (-0.075, -0.055), (0.075, -0.05), (-0.055, 0.075), (0.07, 0.065))):
        crear_cilindro_lowpoly(
            f"{prefijo}_Pepperoni_{idx_p}",
            radio_inf=0.028,
            radio_sup=0.028,
            alto=0.010,
            ubicacion=(px, py, 0.055),
            material=mat_pep,
            coleccion=coleccion,
            segmentos=8,
            padre=raiz,
        )


def _prop_hamburguesa(prefijo, raiz, coleccion):
    mat_pan = crear_material_solido("mat_prop_masa", "#D97706", roughness=0.65)
    mat_carne = crear_material_solido("mat_prop_carne", "#5C2D16", roughness=0.72)
    mat_queso = crear_material_solido("mat_prop_queso", "#FACC15", roughness=0.48)
    mat_lechuga = crear_material_solido("mat_prop_lechuga", "#22C55E", roughness=0.55)
    mat_tomate = crear_material_solido("mat_prop_pepperoni", "#DC2626", roughness=0.45)

    crear_cilindro_lowpoly(
        f"{prefijo}_Pan_Inf",
        radio_inf=0.135,
        radio_sup=0.145,
        alto=0.05,
        ubicacion=(0.0, 0.0, 0.025),
        material=mat_pan,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.014,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Carne",
        radio_inf=0.148,
        radio_sup=0.148,
        alto=0.045,
        ubicacion=(0.0, 0.0, 0.072),
        material=mat_carne,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.012,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Queso",
        dims=(0.23, 0.23, 0.014),
        ubicacion=(0.0, 0.0, 0.10),
        material=mat_queso,
        coleccion=coleccion,
        bevel=0.004,
        rotacion=(0.0, 0.0, math.radians(45.0)),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Lechuga",
        radio_inf=0.155,
        radio_sup=0.150,
        alto=0.020,
        ubicacion=(0.0, 0.0, 0.115),
        material=mat_lechuga,
        coleccion=coleccion,
        segmentos=10,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Tomate",
        radio_inf=0.125,
        radio_sup=0.125,
        alto=0.018,
        ubicacion=(0.0, 0.0, 0.132),
        material=mat_tomate,
        coleccion=coleccion,
        segmentos=10,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Pan_Sup",
        radio_inf=0.148,
        radio_sup=0.095,
        alto=0.075,
        ubicacion=(0.0, 0.0, 0.175),
        material=mat_pan,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.022,
        padre=raiz,
    )


def _prop_linterna(prefijo, raiz, coleccion):
    mat_metal = crear_material_solido("mat_prop_movil_body", "#1E293B", roughness=0.38, metallic=0.65)
    mat_boton = crear_material_solido("mat_prop_pepperoni", "#DC2626", roughness=0.45)
    mat_foco = crear_material_solido(
        "mat_prop_linterna_luz",
        "#FEF9C3",
        roughness=0.10,
        emission_hex="#FEF08A",
        emission_strength=3.6,
    )
    # Orientada apuntando su haz hacia -Y
    crear_cilindro_lowpoly(
        f"{prefijo}_Mango",
        radio_inf=0.042,
        radio_sup=0.042,
        alto=0.22,
        ubicacion=(0.0, 0.03, 0.06),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=10,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Cabezal",
        radio_inf=0.068,
        radio_sup=0.046,
        alto=0.085,
        ubicacion=(0.0, -0.115, 0.06),
        material=mat_metal,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.01,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Lente",
        radio_inf=0.056,
        radio_sup=0.056,
        alto=0.018,
        ubicacion=(0.0, -0.158, 0.06),
        material=mat_foco,
        coleccion=coleccion,
        segmentos=12,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Boton",
        dims=(0.025, 0.038, 0.018),
        ubicacion=(0.0, -0.02, 0.105),
        material=mat_boton,
        coleccion=coleccion,
        bevel=0.005,
        padre=raiz,
    )


def _prop_llave(prefijo, raiz, coleccion):
    mat_oro = crear_material_solido(
        "mat_prop_trofeo_oro",
        "#FACC15",
        roughness=0.25,
        metallic=0.88,
        emission_hex="#FEF08A",
        emission_strength=0.25,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Cabeza_Aro",
        radio_inf=0.085,
        radio_sup=0.085,
        alto=0.034,
        ubicacion=(0.0, 0.11, 0.085),
        material=mat_oro,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.008,
        rotacion=(0.0, math.radians(90.0), 0.0),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Tija",
        radio_inf=0.022,
        radio_sup=0.022,
        alto=0.24,
        ubicacion=(0.0, -0.05, 0.085),
        material=mat_oro,
        coleccion=coleccion,
        segmentos=8,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    for idx_d, yd in enumerate((-0.11, -0.155)):
        crear_bloque(
            f"{prefijo}_Diente_{idx_d}",
            dims=(0.028, 0.026, 0.065 - idx_d * 0.015),
            ubicacion=(0.0, yd, 0.048),
            material=mat_oro,
            coleccion=coleccion,
            bevel=0.005,
            padre=raiz,
        )


def _prop_portatil(prefijo, raiz, coleccion):
    mat_aluminio = crear_material_solido("mat_prop_aluminio", "#CBD5E1", roughness=0.36, metallic=0.65)
    mat_teclado = crear_material_solido("mat_prop_movil_body", "#1E293B", roughness=0.38, metallic=0.65)
    mat_pantalla = crear_material_solido(
        "mat_prop_movil_scr",
        "#38BDF8",
        roughness=0.15,
        emission_hex="#38BDF8",
        emission_strength=1.5,
    )
    crear_bloque(
        f"{prefijo}_Base",
        dims=(0.42, 0.29, 0.024),
        ubicacion=(0.0, 0.0, 0.012),
        material=mat_aluminio,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Teclado",
        dims=(0.36, 0.16, 0.008),
        ubicacion=(0.0, 0.03, 0.025),
        material=mat_teclado,
        coleccion=coleccion,
        bevel=0.003,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Tapa",
        dims=(0.42, 0.020, 0.27),
        ubicacion=(0.0, 0.165, 0.145),
        material=mat_aluminio,
        coleccion=coleccion,
        bevel=0.008,
        rotacion=(math.radians(-16.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Pantalla",
        dims=(0.38, 0.008, 0.225),
        ubicacion=(0.0, 0.153, 0.145),
        material=mat_pantalla,
        coleccion=coleccion,
        bevel=0.004,
        rotacion=(math.radians(-16.0), 0.0, 0.0),
        padre=raiz,
    )


def _prop_regalo(prefijo, raiz, coleccion):
    mat_caja = crear_material_solido("mat_prop_regalo_rojo", "#E11D48", roughness=0.48)
    mat_lazo = crear_material_solido("mat_prop_oro", "#FACC15", roughness=0.30, metallic=0.82)

    crear_bloque(
        f"{prefijo}_Caja",
        dims=(0.38, 0.38, 0.34),
        ubicacion=(0.0, 0.0, 0.17),
        material=mat_caja,
        coleccion=coleccion,
        bevel=0.022,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Tapa",
        dims=(0.405, 0.405, 0.075),
        ubicacion=(0.0, 0.0, 0.335),
        material=mat_caja,
        coleccion=coleccion,
        bevel=0.018,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Cinta_X",
        dims=(0.07, 0.415, 0.38),
        ubicacion=(0.0, 0.0, 0.19),
        material=mat_lazo,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Cinta_Y",
        dims=(0.415, 0.07, 0.38),
        ubicacion=(0.0, 0.0, 0.19),
        material=mat_lazo,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )
    for idx_m, rz in enumerate((25.0, -25.0)):
        crear_bloque(
            f"{prefijo}_Mono_{idx_m}",
            dims=(0.18, 0.06, 0.09),
            ubicacion=(0.0, 0.0, 0.41),
            material=mat_lazo,
            coleccion=coleccion,
            bevel=0.025,
            rotacion=(0.0, math.radians(18.0 if idx_m == 0 else -18.0), math.radians(rz)),
            padre=raiz,
        )


def _prop_pelota(prefijo, raiz, coleccion):
    mat_a = crear_material_solido("mat_prop_pelota_a", "#F97316", roughness=0.40)
    mat_b = crear_material_solido("mat_prop_faja", "#FEF3C7", roughness=0.50)
    radio = 0.17

    mesh = bpy.data.meshes.new(f"{prefijo}_Mesh")
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=radio)
    for idx_f, face in enumerate(bm.faces):
        face.smooth = True
        face.material_index = 0 if (face.calc_center_median().x * face.calc_center_median().z >= 0) else 1
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new(f"{prefijo}_Esfera", mesh)
    obj.location = (0.0, 0.0, radio)
    obj.parent = raiz
    coleccion.objects.link(obj)
    obj.data.materials.append(mat_a)
    obj.data.materials.append(mat_b)


def _prop_silla(prefijo, raiz, coleccion):
    mat_madera = crear_material_solido("mat_prop_silla_mad", "#B46934", roughness=0.52)
    mat_metal = crear_material_solido("mat_prop_movil_body", "#1E293B", roughness=0.38, metallic=0.65)

    crear_bloque(
        f"{prefijo}_Asiento",
        dims=(0.50, 0.48, 0.06),
        ubicacion=(0.0, 0.0, 0.45),
        material=mat_madera,
        coleccion=coleccion,
        bevel=0.016,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Respaldo",
        dims=(0.50, 0.06, 0.44),
        ubicacion=(0.0, 0.21, 0.72),
        material=mat_madera,
        coleccion=coleccion,
        bevel=0.016,
        rotacion=(math.radians(-6.0), 0.0, 0.0),
        padre=raiz,
    )
    for idx_p, (dx, dy) in enumerate(((-0.20, -0.19), (0.20, -0.19), (-0.20, 0.19), (0.20, 0.19))):
        crear_cilindro_lowpoly(
            f"{prefijo}_Pata_{idx_p}",
            radio_inf=0.025,
            radio_sup=0.025,
            alto=0.44,
            ubicacion=(dx, dy, 0.22),
            material=mat_metal,
            coleccion=coleccion,
            segmentos=8,
            padre=raiz,
        )


def _prop_sofa(prefijo, raiz, coleccion):
    mat_tapiz = crear_material_solido("mat_prop_sofa_azul", "#2563EB", roughness=0.62)
    mat_cojin = crear_material_solido("mat_prop_queso", "#FACC15", roughness=0.48)
    mat_patas = crear_material_solido("mat_prop_carne", "#5C2D16", roughness=0.72)

    crear_bloque(
        f"{prefijo}_Base",
        dims=(1.78, 0.82, 0.34),
        ubicacion=(0.0, 0.0, 0.25),
        material=mat_tapiz,
        coleccion=coleccion,
        bevel=0.04,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Respaldo",
        dims=(1.78, 0.22, 0.52),
        ubicacion=(0.0, 0.30, 0.62),
        material=mat_tapiz,
        coleccion=coleccion,
        bevel=0.04,
        padre=raiz,
    )
    for signo, dx in (("Izq", -0.80), ("Der", 0.80)):
        crear_bloque(
            f"{prefijo}_Brazo_{signo}",
            dims=(0.20, 0.82, 0.48),
            ubicacion=(dx, 0.0, 0.36),
            material=mat_tapiz,
            coleccion=coleccion,
            bevel=0.035,
            padre=raiz,
        )
    for idx_c, xc in enumerate((-0.45, 0.45)):
        crear_bloque(
            f"{prefijo}_Cojin_{idx_c}",
            dims=(0.30, 0.14, 0.28),
            ubicacion=(xc, 0.14, 0.55),
            material=mat_cojin,
            coleccion=coleccion,
            bevel=0.03,
            rotacion=(math.radians(-12.0), 0.0, 0.0),
            padre=raiz,
        )
    for idx_pt, (px, py) in enumerate(((-0.76, -0.32), (0.76, -0.32), (-0.76, 0.32), (0.76, 0.32))):
        crear_bloque(
            f"{prefijo}_Pata_{idx_pt}",
            dims=(0.09, 0.09, 0.10),
            ubicacion=(px, py, 0.05),
            material=mat_patas,
            coleccion=coleccion,
            bevel=0.012,
            padre=raiz,
        )


def _prop_camara(prefijo, raiz, coleccion):
    mat_cuerpo = crear_material_solido("mat_prop_movil_body", "#1E293B", roughness=0.38, metallic=0.65)
    mat_plata = crear_material_solido("mat_prop_aluminio", "#CBD5E1", roughness=0.36, metallic=0.65)
    mat_lente = crear_material_solido(
        "mat_prop_movil_scr",
        "#38BDF8",
        roughness=0.15,
        emission_hex="#38BDF8",
        emission_strength=1.5,
    )
    mat_rojo = crear_material_solido("mat_prop_pepperoni", "#DC2626", roughness=0.45)

    crear_bloque(
        f"{prefijo}_Cuerpo",
        dims=(0.24, 0.10, 0.15),
        ubicacion=(0.0, 0.0, 0.075),
        material=mat_cuerpo,
        coleccion=coleccion,
        bevel=0.018,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Top",
        dims=(0.23, 0.095, 0.032),
        ubicacion=(0.0, 0.0, 0.158),
        material=mat_plata,
        coleccion=coleccion,
        bevel=0.008,
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Objetivo",
        radio_inf=0.058,
        radio_sup=0.054,
        alto=0.075,
        ubicacion=(0.0, -0.075, 0.078),
        material=mat_plata,
        coleccion=coleccion,
        segmentos=12,
        bevel=0.008,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Cristal",
        radio_inf=0.044,
        radio_sup=0.044,
        alto=0.012,
        ubicacion=(0.0, -0.112, 0.078),
        material=mat_lente,
        coleccion=coleccion,
        segmentos=12,
        rotacion=(math.radians(90.0), 0.0, 0.0),
        padre=raiz,
    )
    crear_cilindro_lowpoly(
        f"{prefijo}_Disparador",
        radio_inf=0.018,
        radio_sup=0.018,
        alto=0.02,
        ubicacion=(0.075, 0.0, 0.178),
        material=mat_rojo,
        coleccion=coleccion,
        segmentos=8,
        padre=raiz,
    )


def _prop_diamante(prefijo, raiz, coleccion):
    mat_diam = crear_material_solido(
        "mat_prop_diamante",
        "#38BDF8",
        roughness=0.12,
        metallic=0.15,
        emission_hex="#7DD3FC",
        emission_strength=0.85,
    )
    # Talla brillante low-poly (punta inferior en z=0.02, cintura en z=0.22, tabla superior en z=0.31)
    n = 8
    r_cintura = 0.155
    r_tabla = 0.095
    verts = [(0.0, 0.0, 0.02)]  # idx 0: punta inferior
    for i in range(n):
        ang = (i / float(n)) * 2.0 * math.pi
        verts.append((math.cos(ang) * r_cintura, math.sin(ang) * r_cintura, 0.22))
    for i in range(n):
        ang = (i / float(n)) * 2.0 * math.pi
        verts.append((math.cos(ang) * r_tabla, math.sin(ang) * r_tabla, 0.31))

    faces = []
    for i in range(n):
        i_sig = (i + 1) % n
        faces.append((0, 1 + i_sig, 1 + i))
        faces.append((1 + i, 1 + i_sig, 1 + n + i_sig, 1 + n + i))
    faces.append(tuple(1 + n + i for i in range(n)))

    mesh = bpy.data.meshes.new(f"{prefijo}_Mesh")
    mesh.from_pydata(verts, [], faces)
    for poly in mesh.polygons:
        poly.use_smooth = False  # Facetas planas nítidas tipo cristal tallado
    mesh.update()

    obj = bpy.data.objects.new(f"{prefijo}_Gema", mesh)
    obj.parent = raiz
    coleccion.objects.link(obj)
    obj.data.materials.append(mat_diam)


def _prop_cartel_texto(prefijo, raiz, coleccion, texto="¡VIP!"):
    mat_palo = crear_material_solido("mat_prop_silla_mad", "#B46934", roughness=0.52)
    mat_panel = crear_material_solido("mat_prop_faja", "#FEF3C7", roughness=0.50)
    mat_marco = crear_material_solido("mat_prop_carne", "#5C2D16", roughness=0.72)
    mat_letra = crear_material_solido("mat_prop_regalo_rojo", "#E11D48", roughness=0.48)

    texto_limpio = (str(texto or "VIP").strip()[:16]) or "VIP"
    crear_cilindro_lowpoly(
        f"{prefijo}_Palo",
        radio_inf=0.024,
        radio_sup=0.024,
        alto=0.52,
        ubicacion=(0.0, 0.0, 0.26),
        material=mat_palo,
        coleccion=coleccion,
        segmentos=8,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Marco",
        dims=(0.66, 0.055, 0.36),
        ubicacion=(0.0, 0.0, 0.66),
        material=mat_marco,
        coleccion=coleccion,
        bevel=0.015,
        padre=raiz,
    )
    crear_bloque(
        f"{prefijo}_Tabla",
        dims=(0.60, 0.065, 0.30),
        ubicacion=(0.0, 0.0, 0.66),
        material=mat_panel,
        coleccion=coleccion,
        bevel=0.01,
        padre=raiz,
    )
    tam_fuente = max(0.085, min(0.16, 0.78 / max(4, len(texto_limpio))))
    crear_texto_3d(
        f"{prefijo}_Texto",
        texto_limpio,
        tamano=tam_fuente,
        ubicacion=(0.0, -0.04, 0.66),
        material=mat_letra,
        coleccion=coleccion,
        extrude=0.014,
        bevel_depth=0.003,
        padre=raiz,
    )


# ---------------------------------------------------------------------------
# Modelos adicionales. Todas las medidas son locales, en las mismas unidades
# del personaje. Los bloques y cilindros usan los biseles del proyecto.
# ---------------------------------------------------------------------------
_TINTA, _ACERO, _BLANCO = "#1E293B", "#94A3B8", "#F8FAFC"
_MADERA, _NOGAL, _MIEL = "#B46934", "#794429", "#D4A373"
_ROJO, _AMARILLO, _AZUL, _VERDE = "#EF4444", "#FACC15", "#2563EB", "#16A34A"
_FRENTE = (math.pi / 2, 0, 0)
_EJE_X = (0, math.pi / 2, 0)


def _mate(color, intensidad=0):
    return crear_material_solido("mat_prop_mate", color, roughness=.58, emission_strength=intensidad)


class _Modelo:
    def __init__(self, prefijo, grupo, opciones):
        self.prefijo, self.grupo, self.opciones = prefijo, grupo, opciones

    def color(self, defecto):
        return self.opciones.get("color_hex") or defecto

    def bloque(self, pieza, dims, centro, color, bisel=.016, rot=(0, 0, 0), brillo=0):
        return crear_bloque(f"{self.prefijo}_{pieza}", dims, centro, _mate(color, brillo),
                            self.grupo, bevel=min(bisel, min(dims)*.35), rotacion=rot)

    def cilindro(self, pieza, radio, alto, centro, color, superior=None, rot=(0, 0, 0),
                 lados=12, brillo=0):
        return crear_cilindro_lowpoly(
            f"{self.prefijo}_{pieza}", radio, radio if superior is None else superior,
            alto, centro, _mate(color, brillo), self.grupo, segmentos=lados,
            bevel=min(.012, radio*.16, alto*.23), rotacion=rot,
        )

    def asa(self, y, z, ancho, alto, grosor, color):
        for x in (-ancho/2, ancho/2):
            self.bloque("SoporteAsa", (grosor, grosor, alto), (x, y, z+alto/2), color)
        self.bloque("Asa", (ancho+grosor, grosor, grosor), (0, y, z+alto), color)

    def libro_abierto(self):
        """Lomo en el centro, páginas hacia +Y y tapas visibles desde la cámara."""
        tapa = self.color("#1946AA")
        oro = "#FFBC36"
        self.bloque("Lomo", (.059, .082, .455), (0, 0, .23), "#102962")
        self.bloque("Marcapaginas", (.038, .012, .16), (.065, -.018, .06), "#F44354")
        for lado in (-1, 1):
            giro = lado*.35

            def pieza(nombre, x, y, z, ancho, grueso, alto, color, angulo=0):
                centro = (lado*x*math.cos(giro)-y*math.sin(giro),
                          lado*x*math.sin(giro)+y*math.cos(giro), z)
                self.bloque(nombre, (ancho, grueso, alto), centro, color, .006, (0, angulo, giro))

            pieza("Cubierta", .195, 0, .23, .385, .024, .45, tapa)
            pieza("Hojas", .19, .038, .23, .36, .055, .42, "#FFF1C9")
            for z in (.055, .404):
                pieza("Filete", .19, -.014, z, .325, .006, .012, oro)
            for i in range(6):
                pieza("Linea", .19, .067, .12+.045*i, .215 if i % 3 == 0 else .27, .004, .008, "#84645C")
            if lado > 0:
                pieza("Estrella", .19, -.016, .23, .137, .01, .137, oro, math.pi/4)
                pieza("Centro", .19, -.022, .23, .077, .006, .077, tapa, math.pi/4)

    def billete_dinero(self):
        self.bloque("Papel", (.26, .135, .006), (0, 0, .003), "#16A34A")
        self.bloque("Orla", (.238, .115, .002), (0, 0, .0065), "#86EFAC")
        self.cilindro("Sello", .044, .003, (0, 0, .008), "#15803D")
        for x in (-.093, .093):
            self.bloque("Marca", (.018, .065, .002), (x, 0, .008), _VERDE)
        crear_texto_3d(self.prefijo+"_Valor", "$", .074, (0, 0, .010), _mate("#D1FAE5"),
                       self.grupo, rotacion=(0, 0, 0), extrude=.001, bevel_depth=.0005)

    def taza(self):
        color = self.color("#06B6D4")
        self.cilindro("Ceramica", .076, .17, (0, 0, .085), color, .095, lados=10)
        self.cilindro("Borde", .096, .018, (0, 0, .166), _BLANCO, lados=10)
        self.cilindro("Cafe", .080, .006, (0, 0, .174), "#633D2A", lados=10)
        for z in (.049, .133):
            self.bloque("Union", (.073, .03, .025), (.111, 0, z), color)
        self.bloque("Asa", (.025, .03, .11), (.148, 0, .091), color)

    def radio(self):
        self.bloque("Carcasa", (.40, .135, .225), (0, 0, .1125), self.color("#FB8500"), .025)
        self.asa(0, .22, .21, .075, .027, _TINTA)
        self.cilindro("Altavoz", .089, .016, (-.092, -.071, .111), _TINTA, rot=_FRENTE)
        for i in range(-2, 3):
            self.bloque("Rejilla", (.135-abs(i)*.017, .008, .008),
                        (-.092, -.081, .11+.024*i), "#475569")
        self.bloque("Dial", (.15, .014, .06), (.098, -.069, .155), _TINTA)
        self.bloque("Sintonizador", (.12, .008, .026), (.098, -.078, .155), "#A5F3FC")
        self.bloque("Aguja", (.008, .005, .04), (.122, -.084, .155), _ROJO)
        for x in (.06, .14):
            self.cilindro("Mando", .027, .028, (x, -.077, .064), _BLANCO, rot=_FRENTE)
        self.cilindro("Antena", .008, .255, (.189, .025, .34), _ACERO, rot=(0, .25, 0))

    def carta_sobre(self):
        self.bloque("Sobre", (.30, .018, .19), (0, 0, .095), self.color("#FFF7D6"))
        for signo in (-1, 1):
            self.bloque("Solapa", (.172, .005, .009), (.071*signo, -.01, .131),
                        _MIEL, rot=(0, -.60*signo, 0))
        self.cilindro("Lacre", .028, .009, (0, -.014, .083), _ROJO, rot=_FRENTE, lados=10)
        self.bloque("Sello", (.047, .004, .052), (.104, .01, .141), "#38BDF8")

    def reloj_mano(self):
        self.bloque("Correa", (.105, .042, .38), (0, 0, .19), self.color(_TINTA))
        self.bloque("Hebilla", (.12, .055, .025), (0, 0, .352), _ACERO)
        self.cilindro("Caja", .094, .061, (0, -.012, .19), _ACERO, rot=_FRENTE)
        self.cilindro("Esfera", .078, .012, (0, -.043, .19), _BLANCO, rot=_FRENTE)
        for ang, largo in ((-.95, .042), (.56, .06)):
            self.bloque("Aguja", (.009, .009, largo),
                        (.5*largo*math.sin(ang), -.052, .19+.5*largo*math.cos(ang)),
                        _TINTA, rot=(0, ang, 0))
        self.cilindro("Eje", .011, .013, (0, -.056, .19), _ROJO, rot=_FRENTE)

    def bolsa_compra(self):
        self.bloque("Bolsa", (.405, .20, .415), (0, 0, .2075), self.color("#EC4899"))
        self.bloque("Boca", (.365, .171, .01), (0, 0, .413), "#831843")
        for y in (-.07, .07):
            self.asa(y, .41, .18, .135, .025, _BLANCO)
        self.bloque("Franja", (.41, .205, .054), (0, 0, .086), _BLANCO)
        self.bloque("Emblema", (.104, .012, .104), (0, -.101, .26), _AMARILLO,
                    rot=(0, math.pi/4, 0))

    def tv_mueble(self):
        for x in (-.74, .74):
            for y in (-.155, .155):
                self.bloque("Pata", (.11, .11, .13), (x, y, .065), _NOGAL)
        self.bloque("Consola", (1.80, .47, .36), (0, 0, .29), self.color(_MADERA), .027)
        self.bloque("Hueco", (.64, .02, .25), (0, -.235, .29), _NOGAL)
        self.bloque("Reproductor", (.44, .06, .062), (0, -.22, .205), _TINTA)
        self.bloque("Piloto", (.024, .012, .015), (.18, -.251, .20), "#4ADE80", brillo=.6)
        for s in (-1, 1):
            self.bloque("Puerta", (.505, .04, .29), (s*.60, -.234, .29), _MIEL)
            self.bloque("Pomo", (.05, .044, .045), (s*.43, -.26, .29), _NOGAL)
            self.bloque("Pie", (.075, .24, .12), (s*.48, 0, .52), _TINTA)
        self.bloque("Televisor", (1.57, .091, .92), (0, 0, 1.025), _TINTA, .025)
        self.bloque("Pantalla", (1.47, .018, .82), (0, -.046, 1.025), "#24447A", brillo=.15)
        self.bloque("Reflejo", (.08, .008, .65), (-.46, -.057, 1.025), "#345992", rot=(0, .5, 0))

    def nevera(self):
        self.bloque("Zocalo", (.81, .70, .12), (0, 0, .06), _TINTA)
        self.bloque("Cuerpo", (.89, .72, 1.88), (0, .032, 1.01), _ACERO, .036)
        for altura, z in ((1.24, .71), (.586, 1.646)):
            self.bloque("Puerta", (.885, .11, altura), (0, -.37, z), self.color(_BLANCO), .032)
            self.bloque("Tirador", (.054, .075, altura*.46), (-.335, -.45, z), "#475569")
        self.bloque("Nota", (.205, .014, .255), (.15, -.43, 1.58), "#FEF08A", rot=(0, -.12, 0))
        self.cilindro("Iman", .038, .024, (.146, -.449, 1.682), _ROJO, rot=_FRENTE)

    def microondas(self):
        self.bloque("Carcasa", (.79, .475, .43), (0, 0, .215), self.color(_BLANCO), .026)
        self.bloque("Puerta", (.56, .034, .354), (-.076, -.235, .214), _TINTA)
        self.bloque("Visor", (.427, .012, .246), (-.104, -.251, .214), "#475569")
        self.bloque("Tirador", (.038, .055, .306), (.159, -.267, .214), _ACERO)
        self.bloque("Display", (.115, .017, .065), (.293, -.243, .336), _TINTA)
        crear_texto_3d(self.prefijo+"_Reloj", "0:30", .044, (.293, -.254, .336), _mate("#4ADE80", .65),
                       self.grupo, extrude=.001, bevel_depth=.0005)
        for z in (.102, .222):
            self.cilindro("Dial", .043, .04, (.293, -.25, z), _ACERO, rot=_FRENTE)

    def cubo_basura(self):
        color = self.color("#15803D")
        self.bloque("Contenedor", (.61, .545, .77), (0, 0, .45), color, .034)
        self.bloque("Tapa", (.685, .61, .092), (0, 0, .856), _TINTA, .026)
        self.asa(-.19, .90, .20, .04, .025, _TINTA)
        for signo in (-1, 1):
            self.cilindro("Rueda", .105, .064, (signo*.305, .187, .105), _TINTA, rot=_EJE_X)
            self.bloque("Nervio", (.045, .045, .536), (signo*.215, -.27, .432), color)
        self.bloque("Etiqueta", (.23, .017, .154), (0, -.274, .561), "#E2E8F0")

    def semaforo(self):
        self.cilindro("Pedestal", .176, .26, (0, 0, .13), _ACERO, .105)
        self.cilindro("Poste", .059, 1.65, (0, 0, 1.04), "#475569")
        self.bloque("Caja", (.45, .29, 1.07), (0, 0, 2.335), _TINTA, .046)
        estado = self.opciones.get("estado", "verde")
        for i, (nombre, color) in enumerate((("rojo", _ROJO), ("amarillo", _AMARILLO), ("verde", "#22C55E"))):
            z = 2.65-i*.32
            self.bloque("Visera", (.35, .19, .043), (0, -.21, z+.142), "#334155")
            self.cilindro(nombre, .123, .04, (0, -.15, z),
                          color if estado == nombre else "#475569", rot=_FRENTE,
                          brillo=1.5 if estado == nombre else 0)

    def roca(self):
        self.bloque("Roca", (.83, .654, .51), (0, 0, .255), self.color("#64748B"), .146,
                    rot=(0, 0, -.21))
        self.bloque("Cima", (.52, .47, .28), (.05, .025, .48), "#79899C", .092,
                    rot=(.07, .16, .08))
        self.bloque("Saliente", (.36, .37, .246), (.357, -.18, .123), _ACERO, .081)

    def pozo(self):
        for i in range(12):
            ang = i*math.pi/6
            for fila in range(3):
                a = ang+fila*math.pi/12
                self.bloque("Piedra", (.18, .36, .216), (.65*math.cos(a), .65*math.sin(a), .108+.212*fila),
                            "#8794A5" if (fila+i)%2 else _ACERO, .022, rot=(0, 0, a))
        self.cilindro("Agua", .592, .06, (0, 0, .416), "#0284C7")
        for s in (-1, 1):
            self.bloque("Poste", (.126, .126, 1.25), (.65*s, 0, 1.22), _MADERA)
            self.bloque("Tejado", (1.134, 1.4, .115), (.485*s, 0, 1.85),
                        self.color("#DC4738"), .021, rot=(0, .49*s, 0))
        self.cilindro("Eje", .066, 1.68, (0, 0, 1.33), _NOGAL, rot=_EJE_X)
        self.cilindro("Cuerda", .021, .464, (0, 0, 1.098), _MIEL, lados=8)
        self.cilindro("Cubo", .113, .228, (0, 0, .808), _NOGAL, .156, lados=10)
        self.cilindro("Aro", .164, .035, (0, 0, .912), _ACERO, lados=10)

    def barril(self):
        color = self.color(_MADERA)
        self.cilindro("DuelasInf", .295, .432, (0, 0, .216), color, .355)
        self.cilindro("DuelasSup", .355, .432, (0, 0, .648), color, .295)
        for z, radio in ((.09, .32), (.432, .364), (.774, .32)):
            self.cilindro("Aro", radio, .063, (0, 0, z), "#475569")
        self.cilindro("Tapa", .255, .018, (0, 0, .866), _MIEL)
        self.cilindro("Tapon", .047, .029, (.132, 0, .883), _NOGAL, lados=8)

    def cono_trafico(self):
        self.bloque("Base", (.495, .495, .062), (0, 0, .031), _TINTA, .019)
        for i, (z, alto, r1, r2) in enumerate(((0, .22, .203, .144), (.22, .145, .144, .105),
                                                (.365, .241, .105, .04))):
            self.cilindro("Tramo", r1, alto, (0, 0, .058+z+alto/2),
                          _BLANCO if i == 1 else self.color("#FF6B00"), r2, lados=10)


# ---------------------------------------------------------------------------
# Los decorados mezclan utilería con suelo, paredes, luces y cielo. Reproducir
# sus llamadas en memoria permite extraer las piezas elegidas sin crear escenas
# temporales ni mantener una segunda copia de las medidas.
# ---------------------------------------------------------------------------

class _Enlaces(list):
    """Recibe coleccion.objects.link de los constructores sin recorrer bpy.data."""

    @property
    def objects(self):
        return self

    def link(self, obj):
        self.append(obj)


def _ignorar(*args, **kwargs):
    return SimpleNamespace(children=())


def _material_pendiente(*args, **kwargs):
    crear = partial(crear_material_solido, *args, **kwargs)
    # El mostrador del banco ajusta el alfa de su cristal al crear la paleta.
    crear.node_tree = SimpleNamespace(nodes=())
    return crear


@lru_cache(maxsize=None)
def _recetas(fuente):
    """Captura las primitivas, sin cambiar los globales de ningún módulo.

    FunctionType enlaza el mismo código a un conjunto local de constructores
    de datos. No se lee ni modifica el código fuente del escenario.
    """
    if fuente == "tienda":
        modulo = import_module("render_blender")
    elif fuente == "estanteria":
        modulo = constructores
    else:
        modulo = import_module(f".escenarios.{fuente}", __package__)

    piezas = []

    def anotar(primitiva, nombre, *args, **datos):
        datos.pop("coleccion", None)
        padre = datos.pop("padre", None)
        piezas.append((nombre, primitiva, args, datos, padre))

    # Objetos de referencia para conservar los pivotes locales de subgrupos.
    enlaces = _Enlaces()
    class Objetos(dict):
        def new(self, nombre, datos):
            self[nombre] = SimpleNamespace(name=nombre, location=(0, 0, 0), rotation_euler=(0, 0, 0))
            return self[nombre]

    referencias = Objetos(Galeria_Puerta_Sup_Root=SimpleNamespace(location=Vector()))

    virtual = SimpleNamespace(
        data=SimpleNamespace(collections=SimpleNamespace(new=lambda nombre: enlaces),
                             objects=referencias, lights=SimpleNamespace(new=_ignorar)),
        context=SimpleNamespace(scene=SimpleNamespace(collection=SimpleNamespace(
            children=SimpleNamespace(link=_ignorar)))),
    )
    entorno = {n: v for n, v in vars(modulo).items() if n.isupper()}
    entorno.update(
        math=math, os=os, bpy=virtual, configurar_cielo_gradiente=_ignorar,
        crear_material_solido=_material_pendiente, crear_material_damero=_ignorar,
        crear_prop=_ignorar, crear_nube_lowpoly=_ignorar, _crear_pelota_futbol=_ignorar,
    )
    for nombre in ("crear_bloque", "crear_cilindro_lowpoly", "crear_texto_3d", "crear_tejado_prisma"):
        entorno[nombre] = partial(anotar, getattr(constructores, nombre))

    def enlazar(funcion):
        return FunctionType(funcion.__code__, entorno, funcion.__name__, funcion.__defaults__)

    for nombre, funcion in vars(modulo).items():
        if nombre.startswith("_construir_"):
            entorno[nombre] = enlazar(funcion)
        elif nombre.startswith("construir_"):
            entorno[nombre] = _ignorar

    if fuente == "estanteria":
        enlazar(modulo.construir_estanteria_interior)("Baldas", 0, 0, enlaces)
    else:
        if fuente == "tienda":
            # Sólo tienda hace imports locales de constructores de decorado.
            # Resolverlos aquí, sin parchear builtins ni sys.modules del proceso.
            def importar_decorado(nombre, globals, locals, fromlist, level=0):
                if nombre not in ("assets.props", "assets.escenarios.constructores"):
                    raise ImportError(nombre)
                return SimpleNamespace(**{n: _ignorar for n in fromlist})

            entorno["__builtins__"] = dict(vars(import_module("builtins")), __import__=importar_decorado)
            enlazar(modulo.construir_estanteria_productos)("Producto", 0, 0, enlaces)
        enlazar(getattr(modulo, "construir_escenario_" + fuente))()
    return tuple(piezas)


def _integrado(tipo, prefijo, grupo, opciones):
    fuente = _FUENTES[tipo]
    claves = tuple(_INTEGRADOS[fuente][tipo].split())
    piezas = [p for p in _recetas(fuente) if p[0].startswith(claves)]
    if not piezas:
        raise RuntimeError(f"No se encontró {tipo} en {fuente} ({claves})")
    # Si todas las piezas comparten un pivote, sus coordenadas ya son locales.
    # En conjuntos compuestos (foco, bóveda) conservar los pivotes internos.
    varios_padres = any(p[4] is not piezas[0][4] for p in piezas)
    padres = {}
    materiales = {}
    for nombre, construir, args, datos, padre in piezas:
        receta = datos["material"]
        if receta not in materiales:
            mat = receta()
            if receta.args[0] == "mat_banco_cristal":
                mat = mat.copy()
                mat.surface_render_method = "BLENDED"
                bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                bsdf.inputs["Alpha"].default_value = .28
            materiales[receta] = mat
        mat = materiales[receta]
        if opciones.get("color_hex") and tipo in ("libro", "cuaderno", "botella") and nombre == piezas[0][0]:
            mat = _mate(opciones["color_hex"])
        obj = construir(f"{prefijo}_{nombre}", *args, **dict(datos, material=mat, coleccion=grupo))
        if padre and varios_padres:
            if padre.name not in padres:
                pivote = bpy.data.objects.new(f"{prefijo}_{padre.name}", None)
                pivote.location, pivote.rotation_euler = padre.location, padre.rotation_euler
                grupo.link(pivote)
                padres[padre.name] = pivote
            obj.parent = padres[padre.name]
        if tipo == "pc_monitor":
            # La pantalla del banco mira al cajero (+Y). Mirar a -Y y añadir pie.
            obj.rotation_euler.z = 0
            obj.location.y *= -1
    if tipo == "pc_monitor":
        x, y, z = grupo[0].location
        crear_bloque(prefijo + "_Mastil", (.05, .04, .11), (x, y, z-.18), _mate(_TINTA), grupo, bevel=.006)
        crear_bloque(prefijo + "_Base", (.23, .15, .02), (x, y, z-.24), _mate(_TINTA), grupo, bevel=.006)
    elif tipo == "libro":
        # La librería solo deja ver el lomo. Hacer legibles las páginas al
        # sacarlo de la balda sin reconstruir el bloque de la cubierta.
        libro = grupo[0]
        x, y, z = libro.location
        ancho, fondo, alto = (2*max(v.co[i] for v in libro.data.vertices) for i in range(3))
        crear_bloque(prefijo+"_Hojas", (ancho*.72, fondo*.94, alto+.004),
                     (x, y+fondo*.04, z), _mate("#FFF7D6"), grupo, bevel=.003)
        for signo in (-1, 1):
            crear_bloque(prefijo+"_Filete", (ancho*.88, .007, .012),
                         (x, y-fondo/2, z+signo*alto*.31), _mate(_AMARILLO), grupo, bevel=.002)


def _accesorio_suelto(tipo, prefijo, grupo, opciones):
    if tipo in ("gorra", "collar_perro"):
        archivo, nombres = (("personaje_base.blend", ["Accesorio_Gorra"]) if tipo == "gorra"
                            else ("perro_base.blend", ["Perro_Collar", "Perro_Placa"]))
        ruta = Path(__file__).with_name(archivo)
        with bpy.data.libraries.load(str(ruta), link=False) as (_, destino):
            destino.objects = nombres
        padres = set()
        for obj in destino.objects:
            padre = obj.parent
            while padre:
                padres.add(padre)
                padre = padre.parent
            obj.parent = None
            obj.matrix_parent_inverse.identity()
            obj.hide_render = obj.hide_viewport = False
            obj.name = f"{prefijo}_{obj.name}"
            if "parte" in obj:
                del obj["parte"]
            grupo.link(obj)
        # Al anexar una malla Blender puede cargar también sus padres sin enlazar.
        _retirar([p for p in padres if not p.users_collection])
    else:
        adjuntar_accesorio_extra({"cabeza": None}, tipo, grupo, color_hex=opciones.get("color_hex"),
                                prefijo=prefijo, suelto=True)


def _puerta(prefijo, grupo, opciones):
    marco = constructores.construir_puerta_interior(
        prefijo, 0, 0, grupo, color_hoja=opciones.get("color_hex") or "#C27D38",
        con_mirilla_cristal=opciones.get("con_mirilla_cristal", False))
    # El marco del decorado es un bloque macizo. Mantener el material y bisel
    # y abrir el hueco para que la hoja pueda girar junto con el pomo y paneles.
    jamba, hoja = grupo[1:3]
    piezas = grupo[2:]
    ancho = max(v.co.x for v in hoja.data.vertices)*2
    alto = max(v.co.z for v in hoja.data.vertices)*2
    total = max(v.co.x for v in jamba.data.vertices)*2
    grosor = (total-ancho)/2
    jamba.data.transform(Matrix.Diagonal((grosor/total, 1, alto/(alto+grosor), 1)))
    jamba.location = (-(ancho+grosor)/2, -.02, alto/2)
    for nombre, dim, pos in (("Jamba", (grosor, .08, alto), ((ancho+grosor)/2, -.02, alto/2)),
                             ("Dintel", (total, .08, grosor), (0, -.02, alto+grosor/2))):
        crear_bloque(prefijo+"_"+nombre, dim, pos, jamba.active_material, grupo, bevel=.014, padre=marco)

    bisagra = bpy.data.objects.new(prefijo+"_Bisagra", None)
    grupo.link(bisagra)
    bisagra.parent = marco
    bisagra.location = (-ancho/2, -.075, 0)
    bisagra["bisagra"] = True
    for pieza in piezas:
        pieza.parent = bisagra
        pieza.location -= bisagra.location
    angulo = float(opciones.get("angulo_apertura", opciones.get("angulo", 0)))
    frame = opciones.get("frame", opciones.get("frame_apertura"))
    if frame is not None:
        inicio = int(opciones.get("frame_inicio", 1))
        if inicio < int(frame):
            bisagra.keyframe_insert(data_path="rotation_euler", index=2, frame=inicio)
    bisagra.rotation_euler.z = -math.radians(angulo)
    if frame is not None:
        bisagra.keyframe_insert(data_path="rotation_euler", index=2, frame=int(frame))


def _iluminar(tipo, prefijo, grupo, opciones):
    luz = opciones.get("luz", opciones.get("con_luz", opciones.get("encendida", opciones.get("tipo_luz"))))
    if tipo == "farola":
        if luz is None:
            luz = True
        constructores.construir_farola(prefijo, 0, 0, 0, grupo, dir_brazo=opciones.get("dir_brazo", (0, -1)),
                                        con_luz=bool(luz))
        if luz and "potencia" in opciones:
            grupo[-1].data.energy = float(opciones["potencia"])
    elif luz is None:
        # La linterna original tenía lente emisiva sin iluminar la escena.
        return
    if not luz:
        cristal = grupo[-1] if tipo == "farola" else grupo[2]
        cristal.active_material = _mate("#E2E8F0")
    elif tipo == "linterna":
        modo = luz if isinstance(luz, str) else opciones.get("tipo_luz", "SPOT")
        modo = {"PUNTUAL": "POINT"}.get(modo.upper(), modo.upper())
        if modo not in ("POINT", "SPOT"):
            raise ValueError("La linterna admite luz='POINT' o luz='SPOT'")
        potencia = float(opciones.get("potencia", 25))
        datos = bpy.data.lights.new(prefijo+"_Luz", modo)
        datos.energy = potencia
        datos.color = (1, .94, .78)
        datos.shadow_soft_size = .035
        if modo == "SPOT":
            datos.spot_size, datos.spot_blend = math.radians(46), .44
        haz = bpy.data.objects.new(prefijo+"_Haz", datos)
        grupo.link(haz)
        haz.location = (0, -.184, .06)
        haz.rotation_euler.x = -math.pi/2  # -Z local hacia -Y


def _construir(tipo, prefijo, raiz, grupo, opciones):
    c = constructores
    color = opciones.get("color_hex")
    texto = opciones.get("texto")
    if tipo == "libro" and opciones.get("abierto"):
        _Modelo(prefijo, grupo, opciones).libro_abierto()
        raiz["abierto"] = True
    elif tipo in _ORIGINALES or tipo == "fajo_dinero":
        original = "dinero" if tipo == "fajo_dinero" else tipo
        extras = {}
        if tipo == "mochila":
            extras["color_hex"] = color
        if tipo == "cartel_texto":
            extras["texto"] = texto or "¡VIP!"
        _MODELOS_BASE[original](prefijo, raiz, grupo, **extras)
        if tipo == "linterna":
            _iluminar(tipo, prefijo, grupo, opciones)
    elif tipo in _FUENTES:
        _integrado(tipo, prefijo, grupo, opciones)
    elif _CATALOGO[tipo][0] == "accesorio":
        _accesorio_suelto(tipo, prefijo, grupo, opciones)
    elif _CATALOGO[tipo][1] == "nuevo":
        getattr(_Modelo(prefijo, grupo, opciones), tipo)()
    elif tipo == "puerta":
        _puerta(prefijo, grupo, opciones)
    elif tipo == "farola":
        _iluminar(tipo, prefijo, grupo, opciones)
    elif tipo == "valla_madera":
        largo = max(.16, float(opciones.get("largo", 2.4)))
        c.construir_valla_tramo(prefijo, -largo/2, largo/2, 0, grupo, color_hex=color or "#FFFBEB")
    elif tipo == "alfombra":
        c.construir_alfombra(prefijo, 0, 0, opciones.get("ancho", 2.15), opciones.get("largo", 1.45),
                            grupo, color_centro=color or "#EF4444")
    elif tipo == "cuadro_pared":
        c.construir_cuadro_pared(prefijo, 0, 0, 0, opciones.get("ancho", 1.2), opciones.get("alto", .82),
                                grupo, color_fondo=color or "#38BDF8")
    elif tipo == "ventana":
        c.construir_ventana_detallada(prefijo, 0, 0, 0, 1.4, 1.2, _mate(_BLANCO), _mate("#7DD3FC"),
                                      _mate("#E0F2FE"), _mate(_MIEL), grupo)
    elif tipo == "casa":
        c.construir_casa_orientable(prefijo, 0, 0, color or "#FDE68A", "#DC4738", "#0284C7",
                                    grupo, pisos=opciones.get("pisos", 1))
    elif tipo == "nube":
        nube = c.crear_nube_lowpoly(prefijo, 0, 0, 0, 1, grupo, opciones.get("frame_fin", 72))
        nube.location = (0, 0, 0)
    elif tipo == "pelota_futbol":
        from .escenarios.campo_futbol import _crear_pelota_futbol
        pelota = _crear_pelota_futbol(grupo, radio=opciones.get("radio", .17))
        pelota.name = prefijo+"_Balon"
        pelota.location.y = 0
    elif tipo == "casa_detallada":
        import_module("render_blender").construir_casa_detallada(
            prefijo, 0, 0, color or "#FDE68A", "#DC4738", "#0284C7", grupo)
    elif tipo == "lampara_tienda":
        import_module("render_blender").construir_lampara_colgante(
            prefijo, 0, 0, 1.4, .25, color or "#FB8500", grupo)
    elif tipo == "cartel_tienda":
        import_module("render_blender").construir_cartel_tienda_detallado(0, 0, 0, grupo)
        for obj in grupo:
            obj.name = prefijo+"_"+obj.name
            if texto and obj.type == "FONT":
                obj.data.body = str(texto)[:10]
    elif tipo == "lampara_colgante":
        c.construir_lampara_colgante(prefijo, 0, 0, 1.4, .25, color or "#FDE68A", grupo,
                                     con_luz=opciones.get("con_luz", False))
    else:
        comunes = {
            "mesa": (c.construir_mesa_auxiliar, {"color_madera": color or "#A46B46"}),
            "estanteria": (c.construir_estanteria_interior, {"semilla": opciones.get("semilla", 0)}),
            "lampara_pie": (c.construir_lampara_pie, {"con_luz": opciones.get("con_luz", False)}),
            "perchero": (c.construir_perchero_pie, {"color_prenda": color or _ROJO}),
            "papelera": (c.construir_papelera_urbana, {"color_cuerpo": color or "#15803D"}),
            "banco_urbano": (c.construir_banco_urbano, {"color_madera": color or _MADERA}),
            "buzon": (c.construir_buzon_calle, {"color_buzon": color or _AZUL}),
            "cartel_letrero": (c.construir_senal_calle, {"texto": texto or "CALLE MAYOR"}),
            "arbusto": (c.construir_arbusto, {"z_base": 0, "color_flor": color or "#FFCA3A"}),
            "maceta": (c.construir_planta_maceta, {"z_base": 0, "color_flor": color or "#F43F5E"}),
            "macetero_urbano": (c.construir_macetero_urbano, {"largo": opciones.get("largo", 1.30)}),
            "caja_madera": (c.construir_cajas_madera, {"cantidad": opciones.get("cantidad", 1)}),
            "arbol": (c.construir_arbol_lowpoly, {"variante": opciones.get("variante", "frondoso"),
                                                "con_frutos": opciones.get("con_frutos", False)}),
        }
        construir, params = comunes[tipo]
        construir(prefijo, 0, 0, coleccion=grupo, **params)


_MODELOS_BASE = {nombre: globals()["_prop_"+nombre] for nombre in _ORIGINALES}


def _retirar(objetos):
    """Descarta solo piezas de esta construcción, sin purgar recursos de la escena."""
    datos = {o.data for o in objetos if o.data is not None and o.data.users == 1}
    acciones = {o.animation_data.action for o in objetos if o.animation_data and o.animation_data.action
                and o.animation_data.action.users == 1}
    if objetos:
        bpy.data.batch_remove(set(objetos) | datos | acciones)


def _extremos(puntos):
    ejes = tuple(zip(*puntos))
    return Vector(tuple(map(min, ejes))), Vector(tuple(map(max, ejes)))


def _apoyar(raiz, grupo, centrar):
    for obj in grupo:
        if obj.parent is None:
            obj.parent = raiz
    # En superficies horizontales el bisel conserva el apoyo. En las inclinadas
    # puede recortar la esquina inferior. Evaluar solo cuando pueda afectar a Z.
    puntos, inclinadas = [], []
    for obj in grupo:
        if obj.type != "MESH":
            continue
        matriz = obj.matrix_basis.copy()
        padre = obj.parent
        while padre != raiz:
            matriz = padre.matrix_basis @ matriz
            padre = padre.parent
        vertices = [matriz @ v.co for v in obj.data.vertices]
        puntos.extend(vertices)
        if obj.modifiers and abs(matriz[2][2]) < .999999:
            inclinadas.append(min(v.z for v in vertices))
    if not puntos:
        raise RuntimeError(f"El prop {raiz.name} no contiene mallas")
    bajo, alto = _extremos(puntos)
    if inclinadas and min(inclinadas) <= bajo.z + 1e-6 and raiz.users_scene:
        capa = raiz.users_scene[0].view_layers[0]
        capa.update()
        grafo = capa.depsgraph
        bajo.z = min((ev.matrix_world @ v.co).z for o in grupo if o.type == "MESH"
                     for ev in (o.evaluated_get(grafo),) for v in ev.data.vertices)
    ajuste = (bajo+alto)*.5 if centrar else Vector()
    ajuste.z = bajo.z
    for obj in grupo:
        if obj.parent == raiz:
            if obj.animation_data:
                obj.delta_location -= ajuste
            else:
                obj.location -= ajuste
    raiz["min_local"], raiz["max_local"] = tuple(bajo-ajuste), tuple(alto-ajuste)


def crear_prop(nombre_prop=None, nombre_objeto=None, ubicacion=(0, 0, 0), rotacion_z=0.0,
               escala=1.0, **opciones):
    """Devuelve un Empty con geometría local o None para un nombre desconocido.

    rotacion_z en radianes. Admite las llamadas del pipeline con tipo, coleccion,
    rotacion_z_deg, prefijo_nombre, texto y color_hex. La segunda posición también
    admite una colección de Blender (firma anterior, con rotación en grados).
    Opciones de linterna: luz=False, 'POINT' o 'SPOT', potencia en vatios.
    Farola: encendida=True/False. Puerta: angulo_apertura en grados hacia fuera,
    frame opcional de llegada y frame_inicio (1). Semáforo: estado='verde'.
    """
    nombre = nombre_prop or opciones.get("tipo")
    tipo = normalizar_nombre_prop(nombre) or normalizar_nombre_accesorio(nombre)
    if not tipo:
        return None
    if bpy is None:
        raise RuntimeError("crear_prop necesita el intérprete Python de Blender")
    coleccion = opciones.get("coleccion")
    if isinstance(nombre_objeto, bpy.types.Collection):
        coleccion, nombre_objeto = nombre_objeto, None
        rotacion_z = math.radians(rotacion_z)
    if coleccion is None:
        coleccion = bpy.context.scene.collection
    if "rotacion_z_deg" in opciones:
        rotacion_z = math.radians(float(opciones["rotacion_z_deg"]))
    s = float(escala)
    if not math.isfinite(s) or s <= 0:
        raise ValueError("escala debe ser positiva y finita")
    prefijo = opciones.get("prefijo_nombre") or nombre_objeto or f"Prop_{tipo}"
    raiz = bpy.data.objects.new(nombre_objeto or f"{prefijo}_Root", None)
    grupo = _Enlaces()
    try:
        raiz["tipo_prop"] = tipo
        _construir(tipo, prefijo, raiz, grupo, opciones)
        coleccion.objects.link(raiz)
        for obj in grupo:
            coleccion.objects.link(obj)
        _apoyar(raiz, grupo, tipo in _FUENTES or _CATALOGO[tipo][0] == "accesorio")
        raiz.location = ubicacion
        raiz.rotation_euler.z = float(rotacion_z)
        raiz.scale = (s, s, s)
    except Exception:
        _retirar([raiz, *grupo])
        raise
    return raiz


# Ajustes ergonómicos cuando el personaje sostiene el prop con el brazo adelantado (-62° en X)
_AJUSTES_PROP_MANO = {
    "dinero": {"escala": 0.92, "pos": (0.0, -0.20, -0.60), "rot": (62.0, 0.0, 0.0)},
    "movil": {"escala": 0.95, "pos": (0.0, -0.19, -0.60), "rot": (42.0, 0.0, 0.0)},
    "trofeo": {"escala": 0.85, "pos": (0.0, -0.22, -0.64), "rot": (62.0, 0.0, 0.0)},
    "caja_misteriosa": {"escala": 0.62, "pos": (-0.12, -0.26, -0.58), "rot": (62.0, 0.0, 0.0)},
    "pizza": {"escala": 0.90, "pos": (0.0, -0.24, -0.58), "rot": (62.0, 0.0, 0.0)},
    "hamburguesa": {"escala": 0.92, "pos": (0.0, -0.21, -0.60), "rot": (62.0, 0.0, 0.0)},
    "linterna": {"escala": 0.95, "pos": (0.0, -0.19, -0.60), "rot": (62.0, 0.0, 0.0)},
    "llave": {"escala": 0.95, "pos": (0.0, -0.21, -0.60), "rot": (62.0, 0.0, 0.0)},
    "portatil": {"escala": 0.78, "pos": (-0.08, -0.26, -0.58), "rot": (62.0, 0.0, 0.0)},
    "regalo": {"escala": 0.68, "pos": (-0.10, -0.25, -0.58), "rot": (62.0, 0.0, 0.0)},
    "pelota": {"escala": 0.82, "pos": (-0.06, -0.24, -0.62), "rot": (62.0, 0.0, 0.0)},
    "silla": {"escala": 0.55, "pos": (-0.10, -0.28, -0.64), "rot": (62.0, 0.0, 0.0)},
    "sofa": {"escala": 0.30, "pos": (-0.12, -0.30, -0.62), "rot": (62.0, 0.0, 0.0)},
    "camara": {"escala": 0.92, "pos": (-0.06, -0.21, -0.58), "rot": (62.0, 0.0, 0.0)},
    "diamante": {"escala": 0.90, "pos": (0.0, -0.21, -0.62), "rot": (62.0, 0.0, 0.0)},
    "cartel_texto": {"escala": 0.88, "pos": (0.0, -0.18, -0.64), "rot": (62.0, 0.0, 0.0)},
}


def _lado_mano(mano):
    lado = str(mano).strip().lower()
    if lado in ("derecha", "derecho", "der", "right"):
        return "der"
    if lado in ("izquierda", "izquierdo", "izq", "left"):
        return "izq"
    raise ValueError("mano debe ser 'derecha' o 'izquierda'")


def _origen_agarre(prop, tipo):
    if prop.get("en_agarre") or prop.get("abierto"):
        return
    bajo, alto = Vector(prop["min_local"]), Vector(prop["max_local"])
    # Los objetos pequeños descansan en la palma por el borde inferior trasero.
    # Para mangos y asas el punto de contacto está dentro del modelo.
    agarre = Vector({
        "movil": (0, .01, .05), "linterna": (0, .082, .066),
        "llave": (0, .11, .085), "taza": (.146, 0, .091),
        "bolsa_compra": (0, .07, .545), "radio": (0, 0, .295),
        "cartel_texto": (0, 0, .18), "mochila": (0, 0, .505),
        "botella": (0, .05, .09), "reloj_mano": (0, 0, .048),
        "pelota": (0, .08, .02), "pelota_futbol": (0, alto.y*.5, alto.z*.06),
    }.get(tipo, (0, alto.y*.62, 0)))
    for hijo in prop.children:
        hijo.location -= agarre
    prop["min_local"], prop["max_local"] = tuple(bajo-agarre), tuple(alto-agarre)
    prop["en_agarre"] = True


def acoplar_prop_mano(personaje, prop, mano="derecha"):
    """Coloca una instancia en la palma, conservando su escala local.

    Acepta el diccionario de cargar_personaje o la raíz del adulto/crear_nino.
    En PersonajeBase la mano es el tramo inferior del brazo, sin hueso separado.
    No se alteran las claves ni la pose del actor. El hijo hereda su escala.
    """
    lado = _lado_mano(mano)
    partes = personaje if isinstance(personaje, dict) else {
        obj.get("parte"): obj for obj in personaje.children_recursive if "parte" in obj
    }
    brazo = partes.get("brazo_"+lado)
    if brazo is None:
        raise ValueError(f"No se encontró brazo_{lado} en el personaje")
    tipo = prop.get("tipo_prop") if prop is not None else None
    if tipo not in PROPS_MANO_VALIDOS:
        raise ValueError(f"Se necesita un objeto de mano de crear_prop, recibido {tipo!r}")
    _origen_agarre(prop, tipo)
    prop.parent = brazo
    prop.matrix_parent_inverse = Matrix.Identity(4)
    # El pivote del brazo está en el hombro. La piel ocupa Z de -.70 a -.48.
    colgante = tipo in ("bolsa_compra", "mochila", "radio")
    prop.location = (0, -.04, -.69) if colgante else (0, -.164, -.59)
    rx = _AJUSTES_PROP_MANO.get(tipo, {}).get("rot", (62, 0, 0))[0]
    prop.rotation_euler = (math.radians(rx), 0, 0)
    partes["lleva_prop_mano"] = lado
    partes["prop_objeto"] = prop
    return prop


def adjuntar_prop_a_personaje(
    partes,
    tipo_prop,
    coleccion,
    mano="der",
    en_mano=False,
    texto=None,
    color_hex=None,
    prefijo="PropMano",
):
    """
    Acopla un prop a un personaje:
    - Si es 'mochila' y en_mano=False, se coloca automáticamente en la espalda ('torso').
    - El resto de props se acoplan a la mano derecha ('brazo_der') o izquierda ('brazo_izq')
      marcando partes['lleva_prop_mano'] = 'der' | 'izq' para que la animación mantenga el brazo alzado.
    """
    tipo_norm = normalizar_nombre_prop(tipo_prop)
    if tipo_norm not in (*PROPS_MANO_VALIDOS, "silla", "sofa") or not isinstance(partes, dict):
        return None

    if tipo_norm == "mochila" and not en_mano:
        torso = partes.get("torso")
        if torso is None:
            return None
        prop_obj = crear_prop(
            tipo_norm,
            coleccion=coleccion,
            escala=0.95,
            color_hex=color_hex,
            prefijo_nombre=f"{prefijo}_Mochila",
        )
        prop_obj.parent = torso
        prop_obj.location = (0.0, 0.30, 0.16)
        prop_obj.rotation_euler = (0.0, 0.0, 0.0)
        return prop_obj

    lado = "izq" if str(mano).strip().lower().startswith("izq") else "der"
    brazo = partes.get(f"brazo_{lado}")
    if brazo is None:
        return None

    ajuste = _AJUSTES_PROP_MANO.get(
        tipo_norm,
        {"escala": 0.85, "pos": (0.0, -0.20, -0.60), "rot": (62.0, 0.0, 0.0)},
    )
    prop_obj = crear_prop(
        tipo_norm,
        coleccion=coleccion,
        escala=ajuste["escala"],
        texto=texto,
        color_hex=color_hex,
        prefijo_nombre=f"{prefijo}_{tipo_norm}",
    )
    if tipo_norm not in _AJUSTES_PROP_MANO:
        return acoplar_prop_mano(partes, prop_obj, mano=lado)
    px, py, pz = ajuste["pos"]
    if lado == "izq":
        px = -px
    rx, ry, rz = ajuste["rot"]
    prop_obj.parent = brazo
    prop_obj.location = (px, py, pz)
    prop_obj.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    partes["lleva_prop_mano"] = lado
    return prop_obj


# ---------------------------------------------------------------------------
# Accesorios adicionales de personaje ('gafas', 'corona', 'auriculares')
# ('gorra' ya viene integrada en personaje_base.blend sobre slot_cabeza)
# ---------------------------------------------------------------------------

def adjuntar_accesorio_extra(partes, tipo_accesorio, coleccion, color_hex=None, mostrar_pelo=True, prefijo="Acc",
                             suelto=False):
    """
    Construye y emparenta proceduralmente 'gafas', 'corona' o 'auriculares' a la cabeza
    del personaje respetando si lleva pelo o no.
    """
    acc_norm = normalizar_nombre_accesorio(tipo_accesorio)
    if acc_norm in (None, "gorra") or not isinstance(partes, dict):
        return None

    cabeza = partes.get("cabeza")
    slot_cabeza = partes.get("slot_cabeza")
    if cabeza is None and not suelto:
        return None

    if acc_norm == "gafas":
        raiz = bpy.data.objects.new(f"{prefijo}_Gafas_Root", None)
        raiz.parent = cabeza
        raiz.location = (0.0, 0.0, 0.0)
        coleccion.objects.link(raiz)

        mat_montura = crear_material_solido("mat_acc_gafas_mont", color_hex or "#111827", roughness=0.32)
        mat_cristal = crear_material_solido("mat_acc_gafas_lente", "#0F172A", roughness=0.12, metallic=0.35)

        for signo, dx in (("Izq", -0.118), ("Der", 0.118)):
            crear_bloque(
                f"{prefijo}_Montura_{signo}",
                dims=(0.165, 0.028, 0.118),
                ubicacion=(dx, -0.264, 0.266),
                material=mat_montura,
                coleccion=coleccion,
                bevel=0.016,
                padre=raiz,
            )
            crear_bloque(
                f"{prefijo}_Cristal_{signo}",
                dims=(0.128, 0.018, 0.084),
                ubicacion=(dx, -0.273, 0.266),
                material=mat_cristal,
                coleccion=coleccion,
                bevel=0.010,
                padre=raiz,
            )
            crear_bloque(
                f"{prefijo}_Patilla_{signo}",
                dims=(0.024, 0.30, 0.026),
                ubicacion=(-0.262 if dx < 0 else 0.262, -0.12, 0.282),
                material=mat_montura,
                coleccion=coleccion,
                bevel=0.006,
                padre=raiz,
            )
        crear_bloque(
            f"{prefijo}_Puente_Gafas",
            dims=(0.085, 0.026, 0.026),
            ubicacion=(0.0, -0.265, 0.286),
            material=mat_montura,
            coleccion=coleccion,
            bevel=0.006,
            padre=raiz,
        )
        return raiz

    if acc_norm == "corona":
        ancla = slot_cabeza if slot_cabeza is not None else cabeza
        z_base = (0.145 if mostrar_pelo else 0.015) if slot_cabeza is not None else (0.645 if mostrar_pelo else 0.515)
        raiz = bpy.data.objects.new(f"{prefijo}_Corona_Root", None)
        raiz.parent = ancla
        raiz.location = (0.0, 0.0, z_base)
        coleccion.objects.link(raiz)

        mat_oro = crear_material_solido(
            "mat_acc_corona_oro",
            "#FACC15",
            roughness=0.24,
            metallic=0.88,
            emission_hex="#FEF08A",
            emission_strength=0.22,
        )
        mat_joya = crear_material_solido(
            "mat_acc_corona_rubi",
            color_hex or "#EF4444",
            roughness=0.16,
            emission_hex=color_hex or "#EF4444",
            emission_strength=0.65,
        )

        crear_cilindro_lowpoly(
            f"{prefijo}_Corona_Aro",
            radio_inf=0.21,
            radio_sup=0.23,
            alto=0.10,
            ubicacion=(0.0, 0.0, 0.05),
            material=mat_oro,
            coleccion=coleccion,
            segmentos=10,
            bevel=0.012,
            padre=raiz,
        )
        for k in range(6):
            ang = (k / 6.0) * 2.0 * math.pi
            rx = math.cos(ang) * 0.205
            ry = math.sin(ang) * 0.205
            crear_cilindro_lowpoly(
                f"{prefijo}_Corona_Punta_{k}",
                radio_inf=0.048,
                radio_sup=0.008,
                alto=0.11,
                ubicacion=(rx, ry, 0.145),
                material=mat_oro,
                coleccion=coleccion,
                segmentos=6,
                padre=raiz,
            )
            crear_bloque(
                f"{prefijo}_Corona_Joya_{k}",
                dims=(0.036, 0.036, 0.036),
                ubicacion=(math.cos(ang) * 0.225, math.sin(ang) * 0.225, 0.055),
                material=mat_joya,
                coleccion=coleccion,
                bevel=0.010,
                padre=raiz,
            )
        return raiz

    if acc_norm == "auriculares":
        raiz = bpy.data.objects.new(f"{prefijo}_Auriculares_Root", None)
        raiz.parent = cabeza
        raiz.location = (0.0, 0.0, 0.0)
        coleccion.objects.link(raiz)

        mat_acento = crear_material_solido("mat_acc_auri_col", color_hex or "#EF4444", roughness=0.36)
        mat_almohadilla = crear_material_solido("mat_acc_auri_negro", "#1E293B", roughness=0.55)

        z_arco = 0.645 if mostrar_pelo else 0.545
        for signo, dx in (("Izq", -0.292), ("Der", 0.292)):
            crear_cilindro_lowpoly(
                f"{prefijo}_Almohadilla_{signo}",
                radio_inf=0.115,
                radio_sup=0.115,
                alto=0.055,
                ubicacion=(dx, 0.0, 0.255),
                material=mat_almohadilla,
                coleccion=coleccion,
                segmentos=12,
                bevel=0.015,
                rotacion=(0.0, math.radians(90.0), 0.0),
                padre=raiz,
            )
            crear_cilindro_lowpoly(
                f"{prefijo}_CopaAuri_{signo}",
                radio_inf=0.098,
                radio_sup=0.088,
                alto=0.045,
                ubicacion=(dx + (-0.035 if dx < 0 else 0.035), 0.0, 0.255),
                material=mat_acento,
                coleccion=coleccion,
                segmentos=12,
                bevel=0.012,
                rotacion=(0.0, math.radians(90.0), 0.0),
                padre=raiz,
            )
            alto_brazo = z_arco - 0.255
            crear_bloque(
                f"{prefijo}_BrazoAuri_{signo}",
                dims=(0.032, 0.058, alto_brazo),
                ubicacion=(dx, 0.0, 0.255 + alto_brazo * 0.5),
                material=mat_acento,
                coleccion=coleccion,
                bevel=0.008,
                padre=raiz,
            )
        crear_bloque(
            f"{prefijo}_Diadema_Sup",
            dims=(0.615, 0.068, 0.045),
            ubicacion=(0.0, 0.0, z_arco),
            material=mat_acento,
            coleccion=coleccion,
            bevel=0.014,
            padre=raiz,
        )
        return raiz

    return None


# ---------------------------------------------------------------------------
# Ambientación. Los grupos alternan modelos de decorados poco utilizados con
# los nuevos. Evitar, p. ej., electrodomésticos en la calle o farolas en casa.
# ---------------------------------------------------------------------------

_AMBIENTE = {
    "pueblo": ("carrito_helados", "buzon", "banco_parque", "macetero_urbano", "cartel_letrero",
               "papelera", "farola", "valla_madera", "arbusto", "maceta", "arbol"),
    "gran_calle": ("buzon", "banco_urbano", "papelera", "cartel_letrero", "macetero_urbano",
                   "farola", "caja_madera", "carrito_helados", "arbusto"),
    "parque": ("carrito_helados", "papelera_parque", "macetero_urbano", "banco_parque",
               "arbusto", "maceta", "arbol", "farola", "valla_madera"),
    "playa": ("tabla_surf", "sombrilla_tumbona", "palmera", "toalla", "coco", "taburete",
              "castillo_arena", "pelota", "caja_madera", "tumbona"),
    "campo_futbol": ("pelota_futbol", "mochila", "banco_urbano", "papelera", "botella",
                     "valla_publicitaria", "pelota", "caja_madera"),
    "dormitorio": ("mesita_noche", "perchero", "cojin", "mochila", "lampara_pie", "maceta",
                   "caja_organizadora", "estanteria", "silla", "escritorio"),
    "tienda": ("estanteria_productos", "caja_cereales", "perchero", "caja_madera", "mesa",
               "maceta", "estanteria", "regalo", "caja_misteriosa", "papelera"),
    "colegio": ("taquilla", "pupitre", "silla_escolar", "mochila", "caja_organizadora",
                "papelera", "perchero", "maceta", "pelota"),
    "hospital": ("gotero", "silla_acompanante", "monitor_hospital", "camilla", "mesa_consulta",
                 "sofa", "maceta", "perchero", "papelera"),
    "prision": ("mesa_comedor", "taburete_comedor", "banco_pesas", "caja_madera", "estanteria",
                "pesas", "silla", "papelera"),
    "banco": ("cordon_vip", "cajero", "banco_espera", "macetero_banco", "mesa_oficina",
              "lampara_pie", "silla", "sofa", "papelera"),
    "mansion": ("sofa_lujo", "mesa_centro", "maceta_lujo", "pedestal", "anfora",
                "sofa", "lampara_pie", "perchero", "mesa"),
}
_AMBIENTE_NUEVO = {
    "pueblo": ("macetero_urbano", "arbusto", "arbol", "maceta"),
    "gran_calle": ("semaforo", "macetero_urbano", "arbol", "maceta"),
    "parque": ("roca", "arbusto", "arbol"),
    "playa": ("roca", "barril", "bolsa_compra", "radio"),
    "campo_futbol": ("cono_trafico", "cubo_basura", "radio"),
    "dormitorio": ("tv_mueble", "radio", "bolsa_compra"),
    "tienda": ("nevera", "bolsa_compra", "barril", "tv_mueble"),
    "colegio": ("tv_mueble", "radio", "bolsa_compra"),
    "hospital": ("tv_mueble", "nevera", "bolsa_compra"),
    "prision": ("barril", "cubo_basura", "cono_trafico"),
    "banco": ("bolsa_compra", "tv_mueble"),
    "mansion": ("tv_mueble", "bolsa_compra", "radio"),
}


def _zona_xy(zona):
    if isinstance(zona, dict):
        if "centro" in zona:
            zona = (*zona["centro"][:2], zona.get("radio", 1.5))
        elif "x" in zona and "y" in zona:
            if isinstance(zona["x"], (float, int)):
                zona = (zona["x"], zona["y"], zona.get("radio", 1.5))
            else:
                zona = (*zona["x"], *zona["y"])
        elif "xmin" in zona:
            zona = tuple(zona[k] for k in ("xmin", "xmax", "ymin", "ymax"))
        else:
            zona = tuple(zona[k] for k in ("x_min", "x_max", "y_min", "y_max"))
    if len(zona) == 2 and not isinstance(zona[0], (float, int)):
        (x1, y1), (x2, y2) = zona
        zona = (x1, x2, y1, y2)
    if len(zona) in (2, 3):
        x, y = zona[:2]
        radio = zona[2] if len(zona) == 3 else 1.5
        zona = (x-radio, x+radio, y-radio, y+radio)
    x1, x2, y1, y2 = map(float, zona)
    if not all(map(math.isfinite, (x1, x2, y1, y2))) or x1 > x2 or y1 > y2:
        raise ValueError("Se esperaba (x_min, x_max, y_min, y_max) en zona_personajes")
    return x1, x2, y1, y2


def _caja_mundo(obj, matriz):
    bajo, alto = _extremos(matriz @ Vector(v) for v in obj.bound_box)
    return (bajo.x, alto.x, bajo.y, alto.y), bajo.z, alto.z


def _interfiere(a, b, margen=.16):
    return (a[0] <= b[1]+margen and a[1] >= b[0]-margen and
            a[2] <= b[3]+margen and a[3] >= b[2]-margen)


def _envolvente(cajas):
    return (min(c[0] for c in cajas), max(c[1] for c in cajas),
            min(c[2] for c in cajas), max(c[3] for c in cajas))


def _pasillo(zona, camaras):
    """Ejes separadores del volumen XY entre todas las cámaras y la acción.

    Proteger la envolvente completa (incluyendo manos y huecos entre actores)
    también protege los segmentos cámara-actor usados por assets.camara.
    """
    from mathutils.geometry import convex_hull_2d

    puntos = [Vector((x, y)) for x in zona[:2] for y in zona[2:]]
    puntos.extend(Vector(p) for p in camaras)
    casco = [puntos[i] for i in convex_hull_2d(puntos)]
    ejes = [(1., 0.), (0., 1.)]
    for a, b in zip(casco, casco[1:]+casco[:1]):
        d = (b-a).normalized()
        if d.length:
            ejes.append((-d.y, d.x))
    planos = []
    for nx, ny in ejes:
        valores = [nx*p.x + ny*p.y for p in puntos]
        planos.append((nx, ny, min(valores)-.30, max(valores)+.30))
    return planos


def _invade_vista(caja, planos):
    for nx, ny, bajo, alto in planos:
        x1, x2, y1, y2 = caja
        if (min(nx*x1, nx*x2)+min(ny*y1, ny*y2) > alto or
                max(nx*x1, nx*x2)+max(ny*y1, ny*y2) < bajo):
            return False
    return True


def _espacio(escena, zona, centro):
    """Mide decorado y recorrido evaluado sin tocar las claves ni dejar otro frame."""
    capa = escena.view_layers[0]
    capa.update()
    familias = {o for o in escena.objects if o.get("parte") == "root"}
    actores = familias | {h for p in familias for h in p.children_recursive}
    figuras = {"MESH", "CURVE", "SURFACE", "FONT", "META", "VOLUME"}
    ocupadas, suelos = [], []
    for instancia in capa.depsgraph.object_instances:
        obj = instancia.object
        if (obj.original in actores or obj.type not in figuras or obj.hide_render
                or not instancia.show_self):
            continue
        caja, bajo, alto = _caja_mundo(obj, instancia.matrix_world)
        if -.15 <= alto <= .025 and bajo < alto:
            suelos.append((caja, alto))
        elif alto > .025 and bajo < 3.2:
            ocupadas.append(caja)

    zonas = [_zona_xy(zona)] if zona is not None else []
    posiciones, vistas = set(), []
    camara = escena.camera
    animada = any(o.animation_data or o.constraints for o in actores)
    if camara:
        animada |= bool(camara.animation_data or camara.constraints or camara.parent or camara.data.animation_data)
    actual, sub = escena.frame_current, escena.frame_subframe
    frames = range(escena.frame_start, escena.frame_end+1) if animada else [actual]
    try:
        for i, frame in enumerate(frames):
            if animada:
                escena.frame_set(frame)
            grafo = capa.depsgraph
            for actor in actores:
                if actor.type in figuras and not actor.hide_render:
                    obj = actor.evaluated_get(grafo)
                    zonas.append(_caja_mundo(obj, obj.matrix_world)[0])
            if camara:
                cam = camara.evaluated_get(grafo)
                matriz = cam.matrix_world.normalized()
                posiciones.add(tuple(matriz.translation.xy))
                if i in (0, len(frames)//2, len(frames)-1):
                    marco = cam.data.view_frame(scene=escena)
                    minimo, maximo = _extremos(marco)
                    vistas.append((matriz.inverted_safe(), minimo, maximo, cam.data.type))
    finally:
        if animada:
            escena.frame_set(actual, subframe=sub)
    if not zonas:
        zonas.append(_zona_xy((*centro[:2], 1.55)))
    zona = _envolvente(zonas)
    if not posiciones:
        # Convención del proyecto antes de configurar la cámara: frente hacia -Y.
        posiciones.add(((zona[0]+zona[1])*.5, zona[2]-12))
    return ocupadas, suelos, _pasillo(zona, posiciones), vistas, zona


def _visible_en_vistas(x, y, z, radio_xy, vistas):
    if not vistas:
        return True
    for inversa, bajo, alto, tipo in vistas:
        for dx, dy in ((0.0, 0.0), (-radio_xy, 0.0), (radio_xy, 0.0), (0.0, -radio_xy), (0.0, radio_xy)):
            punto = inversa @ Vector((x + dx, y + dy, z))
            if punto.z >= -0.05:
                continue
            if tipo != "ORTHO":
                punto *= bajo.z / punto.z
            u = (punto.x - bajo.x) / (alto.x - bajo.x)
            v = (punto.y - bajo.y) / (alto.y - bajo.y)
            if -0.18 <= u <= 1.18 and -0.18 <= v <= 1.18:
                return True
    return False


def _puntuacion(x, y, z, vistas, zona):
    # Favorecer el fondo visible y los laterales del encuadre vertical.
    cx, cy = (zona[0]+zona[1])*.5, (zona[2]+zona[3])*.5
    puntuacion = -.03*math.hypot(x-cx, y-cy)
    if not vistas:
        return puntuacion + (.5 if y >= cy else 0)
    for inversa, bajo, alto, tipo in vistas:
        punto = inversa @ Vector((x, y, z))
        if punto.z >= 0:
            continue
        if tipo != "ORTHO":
            punto *= bajo.z/punto.z
        u = (punto.x-bajo.x)/(alto.x-bajo.x)
        v = (punto.y-bajo.y)/(alto.y-bajo.y)
        if 0 < u < 1 and 0 < v < 1:
            puntuacion += 1.5 - abs(abs(u-.5)-.36) - .3*abs(v-.42)
    return puntuacion


def _franjas_mobiliario(tipo, limites):
    """Bandas transitables del decorado. Orientar bancos y letreros hacia la acción."""
    x0, x1, y0, y1 = limites
    if tipo == "pueblo":
        return [(x0, x1, -1.65, y1, 0), (x0, x1, y0, -7.05, math.pi)]
    if tipo == "gran_calle":
        return [(x0, -3.32, y0, y1, math.pi/2), (3.32, x1, y0, y1, -math.pi/2)]
    if tipo == "campo_futbol":
        return [(x0, -2.35, y0, y1, math.pi/2), (2.35, x1, y0, y1, -math.pi/2)]
    return [(*limites, None)]


def _elegir_sitio(prop, limites, espacio, azar, tipo=None):
    ocupadas, suelos, pasillo, vistas, zona = espacio
    bajo, alto = prop["min_local"], prop["max_local"]
    mejor, valor = None, -math.inf
    franjas = _franjas_mobiliario(tipo, limites)
    for i in range(160):
        x0, x1, y0, y1, orientacion = franjas[i % len(franjas)]
        giro = azar.uniform(-.45, .45) if orientacion is None else orientacion
        c, s = math.cos(giro), math.sin(giro)
        xs = [c*x-s*y for x in (bajo[0], alto[0]) for y in (bajo[1], alto[1])]
        ys = [s*x+c*y for x in (bajo[0], alto[0]) for y in (bajo[1], alto[1])]
        xmin, xmax = x0-min(xs), x1-max(xs)
        ymin, ymax = y0-min(ys), y1-max(ys)
        if xmin > xmax or ymin > ymax:
            continue
        x, y = azar.uniform(xmin, xmax), azar.uniform(ymin, ymax)
        caja = (x+min(xs), x+max(xs), y+min(ys), y+max(ys))
        if tipo == "pueblo" and any(caja[0] < paso+1.15 and caja[1] > paso-1.15 for paso in (.85, -11.5)):
            continue
        if tipo == "gran_calle":
            # Dejar despejado el paso de cebra. Un semáforo pertenece al cruce.
            if caja[2] < 1.65 and caja[3] > -.95:
                continue
            if prop["tipo_prop"] == "semaforo" and (abs(y-.35) > 2.85 or abs(x) > 4.1):
                continue
        if _invade_vista(caja, pasillo) or any(_interfiere(caja, otra) for otra in ocupadas):
            continue
        z = max((h for (a, b, d, e), h in suelos if a <= x <= b and d <= y <= e), default=0.)
        radio_pr = 0.5 * max(caja[1] - caja[0], caja[3] - caja[2], 0.5)
        if vistas and not _visible_en_vistas(x, y, z + alto[2] * .55, radio_pr, vistas):
            continue
        nota = _puntuacion(x, y, z+alto[2]*.55, vistas, zona) + azar.uniform(0, .35)
        if nota > valor:
            mejor, valor = ((x, y, z), giro, caja), nota
    return mejor


def poblar_escena_props(escena, tipo_escenario="pueblo", zona_personajes=None, cantidad=8, semilla=None):
    """Devuelve hasta cantidad raíces en zonas libres, con azar local reproducible.

    zona_personajes puede ser (xmin, xmax, ymin, ymax), (x, y, radio) o
    {'centro': (x, y), 'radio': r}. Se suma al recorrido de los personajes.
    Usar después de animar la cámara para proteger su trayectoria completa.
    Si no cabe todo, devuelve solo lo que se pudo colocar sin invadir la acción.
    """
    from .escenarios.metadatos import (
        LIMITES_SUELO_POR_ESCENARIO, OBSTACULOS_2D_POR_ESCENARIO,
        WAYPOINTS_POR_ESCENARIO, resolver_nombre_escenario,
    )

    cantidad = int(cantidad)
    if cantidad <= 0:
        return []
    tipo = resolver_nombre_escenario(tipo_escenario)
    limites = LIMITES_SUELO_POR_ESCENARIO[tipo]
    espacio = _espacio(escena, zona_personajes, WAYPOINTS_POR_ESCENARIO[tipo]["centro"])
    ocupadas = espacio[0]
    ocupadas.extend(OBSTACULOS_2D_POR_ESCENARIO[tipo])
    if any(a <= limites[0] and b >= limites[1] and c <= limites[2] and d >= limites[3]
           for a, b, c, d in (espacio[-1], *ocupadas)):
        return []

    azar = random.Random(semilla)
    creados = []
    usados = {o.get("tipo_prop") for o in escena.objects}
    while len(creados) < cantidad:
        previos = len(creados)
        existentes, nuevos = list(_AMBIENTE[tipo]), list(_AMBIENTE_NUEVO[tipo])
        for lista in (existentes, nuevos):
            azar.shuffle(lista)
            lista.sort(key=lambda nombre: nombre in usados)
        while existentes or nuevos:
            lista = nuevos if nuevos and (not existentes or len(creados)%3 == 1) else existentes
            nombre = lista.pop(0)
            opciones = {}
            if nombre == "arbol":
                opciones["variante"] = azar.choice(("frondoso", "cerezo", "pino_bloque"))
            if nombre in ("arbusto", "maceta"):
                opciones["color_hex"] = azar.choice(("#FFCA3A", "#FA6389", "#FFFBDB"))
            prop = crear_prop(nombre, coleccion=escena.collection, encendida=False, **opciones)
            sitio = _elegir_sitio(prop, limites, espacio, azar, tipo)
            if sitio is None:
                _retirar([prop, *prop.children_recursive])
                continue
            prop.location, prop.rotation_euler.z, caja = sitio
            ocupadas.append(caja)
            creados.append(prop)
            usados.add(nombre)
            if len(creados) == cantidad:
                break
        if len(creados) == previos:
            break
    escena.view_layers[0].update()
    return creados


# Importar después de definir crear_prop. Los módulos de escenarios lo importan
# a su vez, y generar_guion consulta el catálogo sin disponer de bpy.
if bpy is not None:
    from .escenarios import constructores
    from .escenarios.constructores import (
        crear_bloque, crear_cilindro_lowpoly, crear_material_solido, crear_texto_3d,
    )

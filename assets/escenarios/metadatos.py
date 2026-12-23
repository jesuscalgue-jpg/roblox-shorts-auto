"""
assets/escenarios/metadatos.py
Catálogo puro en Python (sin dependencia de bpy) con:
- Los 12 escenarios canónicos y sus alias.
- Puntos clave transitables (waypoints) verificados libres de colisiones por escenario.
- Cajas 2D de obstáculos (AABB) para esquivar mostradores, fuentes, camas o mesas al caminar/correr.
- Límites seguros de suelo y listado de puntos de vista de cámara válidos por escenario.
Compartido entre render_blender.py (Blender) y generar_guion.py (Python estándar en CI).
"""

import math

ESCENARIOS_CANONICOS = (
    "pueblo",
    "tienda",
    "dormitorio",
    "colegio",
    "parque",
    "hospital",
    "campo_futbol",
    "gran_calle",
    "banco",
    "prision",
    "playa",
    "mansion",
)

ALIAS_ESCENARIOS = {
    "plaza": "pueblo",
    "tienda": "tienda",
    "pueblo": "pueblo",
    "calle": "gran_calle",
    "gran_calle": "gran_calle",
    "campo_de_futbol": "campo_futbol",
    "campo_futbol": "campo_futbol",
    "futbol": "campo_futbol",
    "escuela": "colegio",
    "colegio": "colegio",
    "clase": "colegio",
    "hospital": "hospital",
    "clinica": "hospital",
    "habitacion": "dormitorio",
    "dormitorio": "dormitorio",
    "cuarto": "dormitorio",
    "banco": "banco",
    "parque": "parque",
    "prision": "prision",
    "carcel": "prision",
    "playa": "playa",
    "mansion": "mansion",
}

# Clave interna de navegación. Los slugs del proveedor nunca se registran como
# escenarios canónicos ni modifican los diccionarios globales entre guiones.
PLANTA_MODULAR = "_modular"

# Límites transitables seguros (x_min, x_max, y_min, y_max) en z = 0.0
LIMITES_SUELO_POR_ESCENARIO = {
    PLANTA_MODULAR: (-5.4, 5.4, -5.0, 4.4),
    "pueblo": (-14.50, 16.50, -9.20, 3.20),
    "tienda": (-5.40, 6.20, -12.60, 4.30),
    "dormitorio": (-4.40, 4.40, -10.20, 3.60),
    "colegio": (-5.40, 5.40, -12.40, 4.60),
    "parque": (-3.80, 3.80, -5.50, 8.60),
    "hospital": (-5.00, 5.00, -11.40, 4.20),
    "campo_futbol": (-3.20, 3.20, -4.80, 8.60),
    "gran_calle": (-6.10, 6.10, -14.50, 28.50),
    "banco": (-9.40, 9.40, -13.20, 12.20),
    "prision": (-7.80, 7.60, -12.20, 19.50),
    "playa": (-3.20, 5.65, -6.20, 6.20),
    "mansion": (-8.80, 8.80, -12.60, 10.60),
}

# Waypoints transitables por escenario: nombre -> [x, y, z]
WAYPOINTS_POR_ESCENARIO = {
    PLANTA_MODULAR: {
        "entrada": [0.0, -4.4, 0.0],
        "centro": [0.0, 0.0, 0.0],
        "fondo": [0.0, 4.0, 0.0],
        "izquierda": [-2.6, 0.6, 0.0],
        "derecha": [2.6, 0.6, 0.0],
        "lateral_izq": [-4.7, 3.8, 0.0],
        "lateral_der": [4.7, 3.8, 0.0],
    },
    "pueblo": {
        "entrada": [-2.40, -0.45, 0.0],
        "centro": [0.20, 0.65, 0.0],
        "fondo": [0.85, 2.75, 0.0],
        "izquierda": [-3.60, 1.40, 0.0],
        "derecha": [4.20, 1.40, 0.0],
        "paso_cebra": [0.85, -1.65, 0.0],
    },
    "tienda": {
        "entrada": [0.45, -7.80, 0.0],
        "centro": [-0.45, -1.85, 0.0],
        "fondo": [-1.85, 3.60, 0.0],
        "mostrador": [1.50, -1.55, 0.0],
        "tras_mostrador": [1.50, 1.45, 0.0],
        "estanteria": [-1.95, 3.85, 0.0],
        "izquierda": [-3.40, -1.85, 0.0],
        "derecha": [4.20, -1.85, 0.0],
    },
    "dormitorio": {
        "entrada": [4.20, 0.35, 0.0],
        "centro": [0.35, -0.65, 0.0],
        "fondo": [0.95, 3.20, 0.0],
        "cama": [-0.25, 2.15, 0.0],
        "armario": [3.45, 3.45, 0.0],
        "izquierda": [-2.85, -1.25, 0.0],
        "derecha": [2.85, -1.25, 0.0],
    },
    "colegio": {
        "entrada": [5.10, -5.60, 0.0],
        "centro": [0.0, 0.85, 0.0],
        "fondo": [0.65, 4.10, 0.0],
        "pizarra": [-0.35, 4.35, 0.0],
        "mostrador": [-2.45, 1.85, 0.0],
        "mesa_profesor": [-2.45, 1.85, 0.0],
        "taquillas": [3.40, 4.45, 0.0],
        "pasillo_pupitres": [0.05, -2.75, 0.0],
        "izquierda": [-2.10, 0.85, 0.0],
        "derecha": [2.25, 0.85, 0.0],
    },
    "parque": {
        "entrada": [0.0, -4.80, 0.0],
        "centro": [0.0, 0.45, 0.0],
        "fondo": [2.85, 8.10, 0.0],
        "fuente": [-0.75, 1.55, 0.0],
        "banco_izq": [-2.35, 1.20, 0.0],
        "banco_der": [2.35, 1.20, 0.0],
        "carrito": [-3.45, 3.85, 0.0],
        "izquierda": [-2.40, 0.0, 0.0],
        "derecha": [2.40, 0.0, 0.0],
    },
    "hospital": {
        "entrada": [-2.60, 4.10, 0.0],
        "centro": [0.0, -1.25, 0.0],
        "fondo": [-1.85, 2.85, 0.0],
        "camilla": [-0.75, 0.55, 0.0],
        "cama": [-0.75, 0.55, 0.0],
        "monitor": [1.45, 0.45, 0.0],
        "izquierda": [-2.85, -1.25, 0.0],
        "derecha": [2.65, -1.25, 0.0],
    },
    "campo_futbol": {
        "entrada": [3.05, -2.20, 0.0],
        "centro": [0.0, 1.20, 0.0],
        "fondo": [0.0, 6.20, 0.0],
        "porteria": [0.0, 8.25, 0.0],
        "punto_penalti": [0.0, 5.80, 0.0],
        "banda_gradas": [-2.85, 1.20, 0.0],
        "izquierda": [-2.20, 0.20, 0.0],
        "derecha": [2.20, 0.20, 0.0],
    },
    "gran_calle": {
        "entrada": [0.0, -4.20, 0.0],
        "centro": [0.0, 1.60, 0.0],
        "fondo": [0.0, 14.50, 0.0],
        "paso_cebra": [-1.20, 0.35, 0.0],
        "acera_izq": [-4.45, 3.20, 0.0],
        "acera_der": [4.45, 3.20, 0.0],
        "izquierda": [-4.25, 0.80, 0.0],
        "derecha": [4.25, 0.80, 0.0],
    },
    "banco": {
        "entrada": [0.0, -9.20, 0.0],
        "centro": [0.0, 0.20, 0.0],
        "fondo": [0.0, 8.20, 0.0],
        "mostrador": [-3.15, 2.15, 0.0],
        "mostrador_der": [3.15, 2.15, 0.0],
        "tras_mostrador": [-3.35, 5.15, 0.0],
        "boveda": [0.15, 11.45, 0.0],
        "cajeros": [-9.20, -6.10, 0.0],
        "izquierda": [-2.65, -0.80, 0.0],
        "derecha": [2.65, -0.80, 0.0],
    },
    "prision": {
        "entrada": [0.0, -8.80, 0.0],
        "centro": [0.0, 0.80, 0.0],
        "fondo": [0.0, 9.20, 0.0],
        "celdas": [-4.20, 0.80, 0.0],
        "interior_celda": [-7.10, 0.95, 0.0],
        "comedor": [4.25, 1.80, 0.0],
        "mostrador": [4.35, -5.80, 0.0],
        "garita": [4.35, -5.80, 0.0],
        "patio": [0.0, 15.80, 0.0],
        "izquierda": [-2.45, -1.00, 0.0],
        "derecha": [2.45, -1.00, 0.0],
    },
    "playa": {
        "entrada": [0.0, -5.60, 0.0],
        "centro": [0.15, 0.65, 0.0],
        "fondo": [0.25, 4.10, 0.0],
        "orilla": [0.35, 4.65, 0.0],
        "mostrador": [-1.55, 0.75, 0.0],
        "chiringuito": [-1.55, 0.75, 0.0],
        "sombrillas": [2.10, 1.35, 0.0],
        "muelle": [5.65, 6.00, 0.49],
        "izquierda": [-1.75, -1.10, 0.0],
        "derecha": [1.85, -0.90, 0.0],
    },
    "mansion": {
        "entrada": [0.0, -8.60, 0.0],
        "centro": [0.15, 0.75, 0.0],
        "fondo": [-1.15, 6.60, 0.0],
        "sofa": [-1.45, 0.75, 0.0],
        "chimenea": [8.40, 1.15, 0.0],
        "escalera": [3.25, 3.85, 0.0],
        "galeria": [-1.15, 10.60, 3.85],
        "cuadro": [-2.15, 7.20, 0.0],
        "izquierda": [-1.55, -2.40, 0.0],
        "derecha": [3.10, -2.10, 0.0],
    },
}

# Cajas 2D (xmin, xmax, ymin, ymax) de muebles/estructuras principales para rodeo automático
OBSTACULOS_2D_POR_ESCENARIO = {
    PLANTA_MODULAR: [],
    "pueblo": [],
    "tienda": [
        (0.25, 2.75, -0.75, 0.15),   # Mostrador
    ],
    "dormitorio": [
        (-2.45, -0.85, 1.20, 3.50),  # Cama
    ],
    "colegio": [
        (-3.45, -1.85, 2.40, 3.30),  # Mesa del profesor
    ],
    "parque": [
        (-2.35, 2.35, 2.00, 6.70),   # Fuente central octogonal
    ],
    "hospital": [
        (-0.30, 1.85, 0.75, 2.95),   # Camilla + monitor
    ],
    "campo_futbol": [],
    "gran_calle": [],
    "banco": [
        (-5.45, -1.45, 3.05, 4.15),  # Mostrador izquierdo
        (1.45, 5.45, 3.05, 4.15),    # Mostrador derecho
    ],
    "prision": [
        (5.25, 7.25, -4.10, 8.50),   # Mesas del comedor derecho
    ],
    "playa": [
        (-5.10, -1.65, 0.90, 4.10),  # Chiringuito
    ],
    "mansion": [
        (-5.05, -1.85, -0.95, 2.75), # Sofá grande en L + mesa de centro
    ],
}

# Catálogo de puntos de vista disponibles por escenario (precalculados + presets dinámicos)
CAMARAS_DISPONIBLES_POR_ESCENARIO = {
    PLANTA_MODULAR: ("plano_general", "entrada", "contraplano", "esquina_alta", "lateral_bajo",
                     "general", "medio", "primer_plano", "espalda"),
    "pueblo": ("plano_general", "entrada", "paso_cebra", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "tienda": ("plano_general", "entrada", "frontal_mostrador", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "dormitorio": ("plano_general", "entrada", "cama", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "colegio": ("plano_general", "entrada", "pizarra", "frontal_mostrador", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "parque": ("plano_general", "entrada", "fuente", "paseo_bancos", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "hospital": ("plano_general", "entrada", "camilla", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "campo_futbol": ("plano_general", "entrada", "porteria", "gradas", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "gran_calle": ("plano_general", "entrada", "acera", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "banco": ("plano_general", "entrada", "frontal_mostrador", "boveda", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "prision": ("plano_general", "entrada", "pasillo_celdas", "frontal_mostrador", "comedor", "patio", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "playa": ("plano_general", "entrada", "frontal_mostrador", "chiringuito", "orilla_mar", "contraplano", "esquina_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
    "mansion": ("plano_general", "entrada", "escalera", "salon_sofa", "contraplano", "esquina_alta", "galeria_alta", "lateral_bajo", "general", "medio", "primer_plano", "espalda"),
}


def resolver_nombre_escenario(nombre, respaldo="pueblo"):
    """Normaliza cualquier nombre o alias de escenario a uno de los 12 canónicos."""
    if not nombre or not isinstance(nombre, str):
        return respaldo
    clave = nombre.strip().lower().replace(" ", "_")
    canon = ALIAS_ESCENARIOS.get(clave, clave)
    return canon if canon in ESCENARIOS_CANONICOS else respaldo


def resolver_waypoint_escenario(escenario, valor, respaldo_clave="centro"):
    """
    Convierte un nombre de waypoint (ej. 'entrada', 'mostrador', 'boveda') o una lista
    [x, y, z] en coordenadas [x, y, z] válidas del escenario sin atravesar obstáculos.
    """
    esc = PLANTA_MODULAR if escenario == PLANTA_MODULAR else resolver_nombre_escenario(escenario)
    tabla = WAYPOINTS_POR_ESCENARIO.get(esc, WAYPOINTS_POR_ESCENARIO["pueblo"])

    if isinstance(valor, str):
        clave = valor.strip().lower().replace(" ", "_")
        if clave in tabla:
            return list(tabla[clave])
        # Alias frecuentes entre escenarios
        alias_wp = {
            "inicio": "entrada",
            "puerta": "entrada",
            "medio": "centro",
            "atras": "fondo",
            "barra": "mostrador",
            "caja": "mostrador",
            "arco": "porteria",
            "celda": "celdas",
            "agua": "orilla",
            "balcon": "galeria",
        }
        alt = alias_wp.get(clave)
        if alt and alt in tabla:
            return list(tabla[alt])

    if isinstance(valor, (list, tuple)) and len(valor) >= 2:
        try:
            x = float(valor[0])
            y = float(valor[1])
            z = float(valor[2]) if len(valor) >= 3 else 0.0
            xmin, xmax, ymin, ymax = LIMITES_SUELO_POR_ESCENARIO[esc]
            x = round(max(xmin, min(xmax, x)), 2)
            y = round(max(ymin, min(ymax, y)), 2)
            # Empujar fuera si cae dentro de algún obstáculo 2D
            for ox0, ox1, oy0, oy1 in OBSTACULOS_2D_POR_ESCENARIO.get(esc, ()):
                if ox0 < x < ox1 and oy0 < y < oy1:
                    dists = [
                        (abs(x - ox0), ox0 - 0.15, y),
                        (abs(ox1 - x), ox1 + 0.15, y),
                        (abs(y - oy0), x, oy0 - 0.15),
                        (abs(oy1 - y), x, oy1 + 0.15),
                    ]
                    _, x, y = min(dists, key=lambda t: t[0])
            return [round(x, 2), round(y, 2), round(z, 2)]
        except (TypeError, ValueError):
            pass

    if respaldo_clave in tabla:
        return list(tabla[respaldo_clave])
    return list(tabla["centro"])


def _segmento_corta_caja(p0, p1, caja):
    """Test Liang-Barsky rápido en 2D para saber si el segmento p0->p1 atraviesa una caja AABB."""
    xmin, xmax, ymin, ymax = caja
    dx = p1[0] - p0[0]
    dy = p1[1] - p0[1]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, p0[0] - xmin), (dx, xmax - p0[0]), (-dy, p0[1] - ymin), (dy, ymax - p0[1])):
        if abs(p) < 1e-8:
            if q < 0.0:
                return False
        else:
            r = q / p
            if p < 0.0:
                if r > t1:
                    return False
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return False
                if r < t1:
                    t1 = r
    return t0 < t1 and (t1 - t0) > 0.02


def calcular_ruta_segura_2d(escenario, pos_ini, pos_fin):
    """
    Devuelve una lista de puntos [x, y, z] desde pos_ini hasta pos_fin.
    Si el segmento recto cruza un obstáculo principal del escenario (ej. fuente, mostrador,
    cama o mesa), inserta automáticamente una esquina intermedia despejada para rodearlo.
    """
    esc = PLANTA_MODULAR if escenario == PLANTA_MODULAR else resolver_nombre_escenario(escenario)
    p0 = [float(pos_ini[0]), float(pos_ini[1]), float(pos_ini[2]) if len(pos_ini) > 2 else 0.0]
    p1 = [float(pos_fin[0]), float(pos_fin[1]), float(pos_fin[2]) if len(pos_fin) > 2 else 0.0]

    if math.hypot(p1[0] - p0[0], p1[1] - p0[1]) < 0.05:
        return [p0, p1]

    for caja in OBSTACULOS_2D_POR_ESCENARIO.get(esc, ()):
        if _segmento_corta_caja(p0, p1, caja):
            xmin, xmax, ymin, ymax = caja
            margen = 0.32
            esquinas = [
                [xmin - margen, ymin - margen, p0[2]],
                [xmax + margen, ymin - margen, p0[2]],
                [xmin - margen, ymax + margen, p1[2]],
                [xmax + margen, ymax + margen, p1[2]],
            ]
            xmin_s, xmax_s, ymin_s, ymax_s = LIMITES_SUELO_POR_ESCENARIO[esc]
            candidatas = [
                e for e in esquinas
                if (xmin_s - 0.8 <= e[0] <= xmax_s + 0.8) and (ymin_s - 0.8 <= e[1] <= ymax_s + 0.8)
            ] or esquinas
            mejor = min(
                candidatas,
                key=lambda c: math.hypot(c[0] - p0[0], c[1] - p0[1]) + math.hypot(p1[0] - c[0], p1[1] - c[1]),
            )
            return [p0, mejor, p1]

    return [p0, p1]

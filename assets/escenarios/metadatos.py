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

# Límites transitables seguros (x_min, x_max, y_min, y_max) en z = 0.0
LIMITES_SUELO_POR_ESCENARIO = {
    "pueblo": (-2.40, 2.60, -1.80, 2.10),
    "tienda": (-2.10, 2.65, -3.80, 1.15),
    "dormitorio": (-1.20, 2.05, -2.40, 1.40),
    "colegio": (-2.10, 2.45, -3.40, 2.20),
    "parque": (-3.80, 3.80, -5.50, 8.60),
    "hospital": (-2.10, 1.55, -2.60, 1.95),
    "campo_futbol": (-3.20, 3.20, -4.80, 8.60),
    "gran_calle": (-2.65, 2.65, -2.80, 8.20),
    "banco": (-5.40, 5.40, -5.80, 8.50),
    "prision": (-4.50, 2.85, -5.80, 13.50),
    "playa": (-3.20, 5.65, -6.20, 6.20),
    "mansion": (-1.85, 4.95, -5.80, 7.90),
}

# Waypoints transitables por escenario: nombre -> [x, y, z]
WAYPOINTS_POR_ESCENARIO = {
    "pueblo": {
        "entrada": [-1.60, -0.45, 0.0],
        "centro": [0.20, 0.45, 0.0],
        "fondo": [0.65, 1.85, 0.0],
        "izquierda": [-1.45, 1.20, 0.0],
        "derecha": [2.30, 1.20, 0.0],
        "paso_cebra": [0.85, -1.55, 0.0],
    },
    "tienda": {
        "entrada": [-0.35, -3.40, 0.0],
        "centro": [-0.45, -1.15, 0.0],
        "fondo": [-0.95, 0.90, 0.0],
        "mostrador": [1.35, -1.25, 0.0],
        "tras_mostrador": [1.50, 0.55, 0.0],
        "estanteria": [-1.05, 0.85, 0.0],
        "izquierda": [-1.75, -0.90, 0.0],
        "derecha": [2.55, -1.35, 0.0],
    },
    "dormitorio": {
        "entrada": [1.85, 0.25, 0.0],
        "centro": [0.35, -0.45, 0.0],
        "fondo": [0.55, 1.20, 0.0],
        "cama": [-0.35, 0.95, 0.0],
        "armario": [1.45, 1.05, 0.0],
        "izquierda": [-1.15, -0.85, 0.0],
        "derecha": [1.65, -0.85, 0.0],
    },
    "colegio": {
        "entrada": [2.35, -3.10, 0.0],
        "centro": [0.0, 0.55, 0.0],
        "fondo": [0.65, 1.95, 0.0],
        "pizarra": [-0.35, 2.05, 0.0],
        "mostrador": [-1.60, 1.00, 0.0],
        "mesa_profesor": [-1.60, 1.00, 0.0],
        "taquillas": [2.05, 1.75, 0.0],
        "pasillo_pupitres": [0.88, -1.50, 0.0],
        "izquierda": [-1.20, 0.45, 0.0],
        "derecha": [1.35, 0.55, 0.0],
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
        "entrada": [-1.75, 1.85, 0.0],
        "centro": [0.0, -0.90, 0.0],
        "fondo": [-1.45, 0.85, 0.0],
        "camilla": [-0.70, 0.10, 0.0],
        "cama": [-0.70, 0.10, 0.0],
        "monitor": [1.15, 0.25, 0.0],
        "izquierda": [-1.75, -0.80, 0.0],
        "derecha": [1.40, -1.10, 0.0],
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
        "entrada": [0.0, -2.20, 0.0],
        "centro": [0.0, 1.20, 0.0],
        "fondo": [0.0, 6.80, 0.0],
        "paso_cebra": [-0.85, 0.35, 0.0],
        "acera_izq": [-2.45, 2.20, 0.0],
        "acera_der": [2.45, 2.20, 0.0],
        "izquierda": [-2.35, 0.40, 0.0],
        "derecha": [2.35, 0.40, 0.0],
    },
    "banco": {
        "entrada": [0.0, -5.20, 0.0],
        "centro": [0.0, 0.40, 0.0],
        "fondo": [0.0, 6.40, 0.0],
        "mostrador": [-2.45, 2.40, 0.0],
        "mostrador_der": [2.45, 2.40, 0.0],
        "tras_mostrador": [-2.65, 4.55, 0.0],
        "boveda": [0.15, 8.35, 0.0],
        "cajeros": [-5.20, -4.40, 0.0],
        "izquierda": [-1.55, -0.60, 0.0],
        "derecha": [1.55, -0.60, 0.0],
    },
    "prision": {
        "entrada": [0.0, -5.20, 0.0],
        "centro": [0.0, 0.80, 0.0],
        "fondo": [0.0, 7.60, 0.0],
        "celdas": [-2.10, 1.10, 0.0],
        "interior_celda": [-4.45, 1.25, 0.0],
        "comedor": [2.50, 1.80, 0.0],
        "mostrador": [2.45, -4.55, 0.0],
        "garita": [2.45, -4.55, 0.0],
        "patio": [0.0, 12.80, 0.0],
        "izquierda": [-1.45, -0.80, 0.0],
        "derecha": [1.45, -0.80, 0.0],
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
        "entrada": [0.0, -5.40, 0.0],
        "centro": [0.15, 0.65, 0.0],
        "fondo": [-0.85, 4.80, 0.0],
        "sofa": [-0.95, 0.65, 0.0],
        "chimenea": [4.85, 1.15, 0.0],
        "escalera": [2.65, 2.65, 0.0],
        "galeria": [-0.85, 7.85, 3.35],
        "cuadro": [-1.65, 4.65, 0.0],
        "izquierda": [-1.20, -1.80, 0.0],
        "derecha": [2.35, -1.40, 0.0],
    },
}

# Cajas 2D (xmin, xmax, ymin, ymax) de muebles/estructuras principales para rodeo automático
OBSTACULOS_2D_POR_ESCENARIO = {
    "pueblo": [],
    "tienda": [
        (0.32, 2.68, -0.82, 0.18),  # Mostrador
    ],
    "dormitorio": [
        (-2.25, -0.75, 0.25, 2.45),  # Cama
    ],
    "colegio": [
        (-2.60, -1.25, 1.45, 2.25),  # Mesa del profesor
    ],
    "parque": [
        (-2.35, 2.35, 2.00, 6.70),   # Fuente central octogonal
    ],
    "hospital": [
        (-0.45, 1.45, 0.40, 2.50),   # Camilla + monitor
    ],
    "campo_futbol": [],
    "gran_calle": [],
    "banco": [
        (-4.60, -1.30, 3.05, 4.15),  # Mostrador izquierdo
        (1.30, 4.60, 3.05, 4.15),    # Mostrador derecho
    ],
    "prision": [
        (3.55, 5.20, -3.10, 6.70),   # Mesas del comedor derecho
    ],
    "playa": [
        (-5.10, -1.65, 0.90, 4.10),  # Chiringuito
    ],
    "mansion": [
        (-4.35, -1.40, -0.80, 2.55), # Sofá grande en L + mesa de centro
    ],
}

# Catálogo de puntos de vista disponibles por escenario (precalculados + presets dinámicos)
CAMARAS_DISPONIBLES_POR_ESCENARIO = {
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
    esc = resolver_nombre_escenario(escenario)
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
    esc = resolver_nombre_escenario(escenario)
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

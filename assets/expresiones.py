"""Poses locales de PersonajeBase. No requiere operadores ni selección activa."""

from collections.abc import Mapping
from math import radians


# Cada fila describe cejas (desplazamiento Z en milésimas, grados hacia
# el centro), ojos (apertura Z, tamaño de pupila), boca (ancho, apertura,
# grados de sonrisa). Una pareja dentro de un campo distingue izq y der.
_POSES = {
    "neutral":         ((0, 0),             (1, 1),           (1, 1, 0)),
    "sonrisa_suave":   ((7, -6),            (.95, 1),         (1.04, .70, 18)),
    "feliz_abierta":   ((16, -11),          (.90, 1),         (1.16, 1.55, 26)),
    "risa_carcajada":  ((12, -14),          (.09, 1),         (1.32, 2.38, 34)),
    "guino":           (((-9, 17), (8,-9)), ((.08, 1), 1),    (1.05, .86, (30, 9))),
    "emocionado":      ((28, -9),           (1.16, 1.16),     (1.10, 1.82, 30)),
    "triste":          ((4, -19),           (.80, .96),       (.94, .72, -24)),
    "llorando":        ((-4, -26),          (.12, 1),         (1.08, 1.95, -30)),
    "enfadado":        ((-14, 22),          (.76, .94),       (1.04, .78, -16)),
    "furioso":         ((-17, 29),          (.58, .78),       (1.25, 1.72, -22)),
    "asustado":        ((23, -18),          (1.12, .78),      (.80, 1.45, -15)),
    "aterrorizado":    ((34, -22),          (1.24, .52),      (1.03, 2.52, -19)),
    "preocupado":      (((9, 15), -16),     (.92, .95),       (.85, .69, (-17, -8))),
    "nervioso":        (((20, 6), -10),     (1.04, .80),      (1.16, .55, (12, -9))),
    "sorprendido":     ((30, -13),          (1.18, .90),      (.68, 1.67, 0)),
    "shock":           ((36, -4),           (1.25, .42),      (.76, 2.34, 0)),
    "sospecha":        (((19,-14), (-9,18)), ((.82,.52), .92), (.88, .53, (-9, 0))),
    "confundido":      (((-7, 26), (14,-15)), ((.71,1.08), 1), (.78, .93, (-19, 13))),
    "aburrido":        ((-16, 0),           (.46, .96),       (.91, .49, -4)),
    "dormido":         ((-19, -5),          (.07, 1),         (.48, .78, 0)),
    "mareado":         (((14, -4), (-20,12)), ((1.08,.72), .68), (.94, 1, (20,-23))),
    "pensativo":       (((4, 21), (6,-11)), (.86, .98),       (.60, .59, (0, 12))),
}

# Desplazamientos en el espacio del ojo, antes de su escala.
_MIRADAS = {
    "triste": (0, -8), "preocupado": (-7, -4), "nervioso": (12, 0),
    "sospecha": (-10, 0), "aburrido": (0, 11), "pensativo": (9, 10),
    "mareado": ((15, -15), (15, -14)),
}


def listar_expresiones():
    """Devuelve una lista independiente con los nombres admitidos."""
    return list(_POSES)


def _lado(valor, indice):
    return valor[indice] if isinstance(valor, tuple) else valor


def _objetivos(nombre, receta=None):
    if receta is None:
        pose, mirada = _POSES[nombre], _MIRADAS.get(nombre, (0, 0))
    else:
        from .generador_expresiones import pose_facial
        pose, mirada = pose_facial(receta)
    cejas, ojos, (ancho, apertura, sonrisa) = pose
    # Mantener el borde superior bajo los ojos al abrir la boca.
    z = .148 - .012 * max(0, apertura - 1)
    yield "boca", "location", (0, -.253, z)
    yield "boca", "scale", (ancho, 1, apertura)
    for i, sufijo in enumerate(("_izq", "_der")):
        signo = 1 if i == 0 else -1
        dz, grados = (_lado(v, i) for v in cejas)
        alto, pupila = (_lado(v, i) for v in ojos)
        dx, dz_p = (_lado(v, i) for v in mirada)
        yield "ceja" + sufijo, "location", (-signo * .105, -.255, .352 + dz / 1000)
        yield "ceja" + sufijo, "rotation_euler", (0, signo * radians(grados), 0)
        grosor = 1.16 if nombre == "furioso" else 1
        yield "ceja" + sufijo, "scale", (1, 1, grosor)
        yield "ojo" + sufijo, "scale", (1 + .5 * max(0, alto - 1), 1, alto)
        yield "pupila" + sufijo, "location", (
            signo * .004 + dx / 1000, -.006, -.003 + dz_p / 1000)
        yield "pupila" + sufijo, "scale", (pupila, 1, pupila)

        # Las comisuras son hermanas de Boca. Solapar sus extremos internos
        # con el centro incluso al estrechar la boca en forma de O.
        angulo = _lado(sonrisa, i)
        redonda = nombre in ("sorprendido", "shock", "dormido")
        x = (.040 if redonda else .058) * ancho
        extremo = "comisura" + sufijo
        yield extremo, "location", (-signo * x, -.253, z + .0007 * angulo)
        yield extremo, "rotation_euler", (0, signo * radians(angulo), 0)
        yield extremo, "scale", (
            .62 if redonda else ancho, 1, min(1.25, apertura * (.68 if redonda else 1)))


def _curvas(obj):
    """Blender 5.3 guarda las curvas por slot dentro de la acción."""
    from bpy_extras.anim_utils import action_get_channelbag_for_slot

    anim = obj.animation_data
    if anim and anim.action and anim.action_slot:
        bolsa = action_get_channelbag_for_slot(anim.action, anim.action_slot)
        if bolsa:
            return {(c.data_path, c.array_index): c for c in bolsa.fcurves}
    return {}


def _animar(obj, canales, inicio, fin):
    # Evaluar solo las curvas del personaje sin mover el cursor de la escena.
    curvas = _curvas(obj)
    for ruta, destino in canales.items():
        origen = list(getattr(obj, ruta))
        for i in range(3):
            curva = curvas.get((ruta, i))
            if curva is not None:
                origen[i] = curva.evaluate(inicio)
        setattr(obj, ruta, origen)
        obj.keyframe_insert(data_path=ruta, frame=inicio)
        setattr(obj, ruta, destino)
        obj.keyframe_insert(data_path=ruta, frame=fin)

    for (ruta, _), curva in _curvas(obj).items():
        if ruta not in canales:
            continue
        for punto in curva.keyframe_points:
            if punto.co.x in (inicio, fin):
                punto.interpolation = 'BEZIER'
                punto.handle_left_type = punto.handle_right_type = 'AUTO_CLAMPED'
        curva.update()


def aplicar_expresion(personaje, nombre_expresion, frame=None, duracion_transicion=4, *, receta=None):
    """Acepta el diccionario de cargar_personaje o la raíz de adulto o niño.

    Sin frame cambia la pose actual sin insertar ni borrar claves. Con frame
    empieza ahí y llega al destino en frame + duracion_transicion. Con cero
    cambia de un fotograma al siguiente. Usar en tramos libres de animación
    facial del pipeline, que escribe claves propias en los mismos canales.
    """
    if receta is None and nombre_expresion not in _POSES:
        raise ValueError(f"Expresión desconocida: {nombre_expresion!r}")
    if frame is not None and not isinstance(frame, int):
        raise TypeError("frame debe ser entero o None")
    if not isinstance(duracion_transicion, int) or duracion_transicion < 0:
        raise ValueError("duracion_transicion debe ser un entero no negativo")

    if isinstance(personaje, Mapping):
        partes = personaje
    else:
        partes = {o.get("parte"): o for o in personaje.children_recursive}
    poses = {}
    for parte, ruta, valor in _objetivos(nombre_expresion, receta):
        poses.setdefault(parte, {})[ruta] = valor
    faltan = poses.keys() - partes.keys()
    if faltan:
        raise ValueError("Faltan piezas faciales: " + ", ".join(sorted(faltan)))

    for parte, canales in poses.items():
        obj = partes[parte]
        if frame is None:
            for ruta, valor in canales.items():
                setattr(obj, ruta, valor)
        else:
            fin = frame + duracion_transicion
            _animar(obj, canales, frame if duracion_transicion else frame - 1, fin)

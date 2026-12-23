"""Cámara de perspectiva para planos animados de PersonajeBase en Blender 5.3.

Después de animar a los actores y configurar la resolución de la escena:

    info = posicionar_camara(cam, [partes_adulto, raiz_nino], frame_fin=72)

Para continuar el render aunque haya que cambiar de plano, usar
posicionar_camara_segura con los mismos argumentos.

No necesita selección, ventana 3D ni operadores. Las distancias se expresan
en unidades de mundo. Las cajas de los decorados se consideran sólidas.
"""

import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from itertools import product
from math import atan2, cos, isfinite, pi, radians, sin, sqrt


@dataclass(frozen=True)
class _Plano:
    descripcion: str
    ocupacion: float     # fracción máxima de cada dimensión de la imagen
    inclinacion: float   # grados por encima del horizonte
    corte: float = 0.0   # altura relativa desde los pies
    angulo: float = 0.0


TIPOS_PLANO = ("primer_plano", "detalle", "plano_medio", "plano_entero", "plano_general", "picado")


def dirigir_escenas(escenas):
    """Planifica después de los recortes. También admite guiones antiguos."""
    anterior = None
    ultimo_picado = -10
    alternar = {"primer_plano": "detalle", "detalle": "primer_plano",
                "plano_medio": "primer_plano", "plano_entero": "plano_general",
                "plano_general": "plano_entero"}
    for i, e in enumerate(escenas):
        actores = e.get("personajes") or []
        texto = str(e.get("texto", "")).lower()
        pedido = e.get("tipo_plano") or e.get("plano")
        if not pedido and e.get("camara") in ("primer_plano", "cara", "close_up", "medio"):
            pedido = e["camara"]
        foco = e.get("objetivo_camara") or e.get("enfoque")
        props = [p if isinstance(p, dict) else {"tipo": p} for p in e.get("props_escena") or []]
        for actor in actores:
            mano = actor.get("prop_mano")
            if mano and mano != "ninguno":
                props.append(mano if isinstance(mano, dict) else {"tipo": mano})
        objetos = {p["tipo"]: p["tipo"] for p in props if p.get("tipo")}
        objetos.update({p["id"]: p["tipo"] for p in props if p.get("id") and p.get("tipo")})
        if e.get("escenario") == "campo_futbol":
            objetos["pelota_futbol"] = "pelota_futbol"
        if e.get("mascotas"):
            objetos["perro"] = "perro"
            objetos.update({m["nombre"]: "perro" for m in e["mascotas"] if m.get("nombre")})
        objetos = {"_".join(str(k).lower().split()): v for k, v in objetos.items()}
        if not e.get("objetivo_camara") and re.search(r"\b(muestra|mostrar|mira|mirad|enseña|lee|enfoca|aparece)\b", texto):
            foco = next((k for k, tipo in objetos.items() if tipo and tipo.split("_")[0] in texto), foco)
        foco = foco or e.get("hablante") or (actores[0].get("nombre") if actores else "")
        foco = "_".join(str(foco).lower().split())
        vecinos = e.get("vecinos")
        reparto = actores + (vecinos if isinstance(vecinos, list) else [])
        sujeto = next((a for a in reparto if isinstance(a, dict) and a.get("nombre") == foco),
                      actores[0] if actores else {})
        accion = str(sujeto.get("animacion") or sujeto.get("accion") or "")
        cuerpo = (re.search("caminar|correr|pino|saltar|caer|desmayar|perseguir|patear|retroceder|espiar_sigilo", accion)
                  or re.search(r"\b(camina|corre|salta|cae|pino|caída)\b", texto))
        reaccion = re.search(r"\b(expresión|reacción|gesto|rostro|ojos|sonríe|sorprendido|asustado|frase clave|susurra)\b", texto)
        colectivo = re.search(r"\b(multitud|todo el pueblo|todos los vecinos|plaza llena)\b", texto)
        cerrado = e.get("escenario") in ("tienda", "hospital", "dormitorio", "banco", "colegio", "prision", "mansion")
        if foco in objetos:
            plano = pedido if pedido in ("primer_plano", "detalle") else "detalle"
        elif pedido in ("primer_plano", "detalle", "cara", "close_up"):
            plano = "detalle" if pedido == "detalle" else "primer_plano"
        elif accion.startswith(("senalar", "saludar", "aplaudir")) and not colectivo:
            plano = "detalle"
        elif reaccion:
            plano = "primer_plano"
        elif (pedido == "picado" and i - ultimo_picado >= 10 and
              str(e.get("justificacion_picado") or "").strip() and (cerrado or e.get("fondo_cerrado") is True)):
            plano = "picado"
            ultimo_picado = i
        elif pedido in TIPOS_PLANO and pedido != "picado" and not (cuerpo and pedido == "plano_medio"):
            plano = pedido
        elif colectivo or len(actores) >= 8 or (not cuerpo and pedido in ("plano_general_amplio", "plano_elevado")):
            plano = "plano_general"
        elif cuerpo:
            plano = "plano_entero"
        elif e.get("conversacion_entre") or e.get("tipo_voz") == "personaje" or pedido in ("medio", "plano_medio_amplio"):
            plano = "plano_medio"
        else:
            cantidad = len(vecinos) if isinstance(vecinos, list) else int(vecinos or e.get("cantidad_vecinos") or 0)
            plano = "plano_general" if i == 0 or len(actores) > 2 or cantidad >= 8 else "plano_medio"
        if plano == anterior:
            plano = alternar[plano]
        e.update(tipo_plano=plano, plano=plano, objetivo_camara=foco, enfoque=foco)
        anterior = plano


_PLANOS = {
    "detalle": _Plano("Objeto o gesto en primer término.", .91, 0),
    "plano_medio": _Plano("Diálogo a la altura de los interlocutores.", .92, 0, .41),
    "plano_entero": _Plano("Acción de pies a cabeza.", .83, 3),
    "plano_general": _Plano("Entorno y grupo completo.", .76, 6),
    "picado": _Plano("Vista superior justificada.", .77, 32),
    "plano_general_amplio": _Plano("Grupo completo y amplio contexto del escenario.", .49, 11),
    "plano_abierto": _Plano("Cuerpos enteros con aire lateral y superior.", .77, 5),
    "plano_americano": _Plano("Diálogo desde los muslos, conservando las manos.", .87, 3, .26),
    "plano_medio_amplio": _Plano("Torso, rostro y gestos de los brazos.", .92, 2, .41),
    "plano_accion_3_4": _Plano("Seguimiento de cuerpo entero en tres cuartos.", .71, 6, angulo=34),
    "plano_lateral": _Plano("Perfil del grupo a cuerpo entero.", .74, 6, angulo=90),
    "plano_contrapicado": _Plano("Vista baja hacia arriba.", .74, -5, angulo=20),
    "plano_elevado": _Plano("Vista alta de la multitud en tres cuartos.", .73, 28, angulo=34),
    "primer_plano": _Plano("Rostro para una reacción o susto puntual.", .83, 0, .70),
}
_GEOMETRIA = {"MESH", "CURVE", "SURFACE", "FONT", "META", "VOLUME"}
_RESPALDOS = ("plano_general_amplio", "plano_abierto", "plano_medio_amplio",
              "plano_accion_3_4", "plano_lateral",
              "plano_contrapicado", "plano_americano")


class _SinTrayectoria(RuntimeError):
    """Fallo de planificación recuperable, previo a la escritura de claves."""

    def __init__(self, detalle, muestras):
        super().__init__(f"No se encontró un recorrido despejado para todo el plano: {detalle}")
        self.muestras = muestras


def listar_planos():
    """Devuelve un diccionario independiente de nombres y descripciones."""
    return {nombre: plano.descripcion for nombre, plano in _PLANOS.items()}


def _familia(objeto):
    if isinstance(objeto, Mapping):
        objeto = objeto["root"]
    return (objeto, *objeto.children_recursive)


def _limites(puntos):
    from mathutils import Vector

    ejes = tuple(zip(*puntos))
    return Vector(tuple(map(min, ejes))), Vector(tuple(map(max, ejes)))


def _frente(objeto):
    # La segunda columna de la matriz es +Y local en coordenadas mundiales.
    direccion = -objeto.matrix_world.col[1].xyz
    direccion.z = 0
    return direccion.normalized()


@dataclass
class _Muestra:
    puntos: list = field(default_factory=list)    # esquinas a proyectar
    caras: list = field(default_factory=list)     # centro de cabeza y frente
    destinos: list = field(default_factory=list)  # personaje y punto de visibilidad
    cajas: list = field(default_factory=list)     # extremos, nombre y dueño (-1 = decorado)
    barridos: list = field(default_factory=list)  # volumen de obstáculos móviles entre claves


def _actor(muestra, indice, familia, grafo, plano, multitud=False):
    from mathutils import Vector

    raiz = familia[0].evaluated_get(grafo)
    piezas = {}
    puntos = []
    for original in familia:
        obj = original.evaluated_get(grafo)
        if obj.type not in _GEOMETRIA or obj.hide_render or not obj.visible_camera:
            continue
        esquinas = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
        puntos.extend(esquinas)
        pieza = obj.get("parte", obj.name)
        piezas[pieza] = (obj, esquinas)
        muestra.cajas.append((*_limites(esquinas), obj.name, indice))
    if not puntos:
        raise ValueError(f"{raiz.name} no tiene geometría visible en el fotograma actual")

    bajo, alto = _limites(puntos)
    centro = (bajo + alto) * .5
    altura = alto.z - bajo.z
    corte = bajo.z + plano.corte * altura
    objetivos = []
    cara = centro.copy()
    cara.z = bajo.z + .85 * altura
    frente = _frente(raiz)
    retrato = plano in (_PLANOS["primer_plano"], _PLANOS["detalle"]) and "torso" in piezas and "cabeza" in piezas
    for parte, (obj, esquinas) in piezas.items():
        # El pivote de la cabeza está en el cuello y el del brazo en el hombro.
        medio = (esquinas[0] + esquinas[6]) * .5
        if parte == "cabeza":
            cara = medio
            mirada = _frente(obj)
            if mirada.length:
                frente = mirada
        if parte == "cabeza" or (parte == "torso" and not retrato):
            objetivos.append(obj.matrix_world.translation.copy())
        if parte.startswith("ojo_") or parte == "boca":
            objetivos.append(medio)
        if retrato:
            if plano is _PLANOS["detalle"] and parte.startswith(("brazo", "mano")) and medio.z >= centro.z:
                muestra.puntos.extend(esquinas)
                objetivos.append(medio)
            elif parte in ("cabeza", "pelo", "accesorio") or medio.z >= corte:
                muestra.puntos.extend(esquinas)
            continue
        if parte in ("torso", "cuerpo") or parte.startswith(("mano", "brazo")):
            objetivos.append(medio)
        if parte.startswith("brazo") or (not plano.corte and parte.startswith("pierna")):
            # Centro del extremo inferior en espacio local, incluso al alzar el brazo.
            extremo = (esquinas[0] + esquinas[7]) * .5
            objetivos.append(medio.lerp(extremo, .72))

    if not retrato or "cabeza" not in piezas:
        for punto in puntos:
            if plano.corte and "torso" in piezas and punto.z < corte:
                punto = Vector((punto.x, punto.y, corte))
            muestra.puntos.append(punto)
    if not retrato and "torso" not in piezas:
        objetivos.append(centro)
    muestra.caras.append((cara, frente))
    # En multitudes exigir caras libres, sin vetar un plano por cada
    # mano o pierna que se cruce. Las siluetas completas siguen en puntos.
    if multitud:
        objetivos = []
    muestra.destinos.extend((indice, p) for p in [cara, *objetivos])
    muestra.puntos.extend(objetivos)


def _muestrear(escena, capa, frames, familias, excluir, plano):
    from mathutils import Vector

    muestras, anteriores = [], {}
    for frame in frames:
        escena.frame_set(frame)
        grafo = capa.depsgraph
        muestra, actuales = _Muestra(), {}
        for i, familia in enumerate(familias):
            _actor(muestra, i, familia, grafo, plano, len(familias) >= 3)
        if len(familias) == 2:
            bajo, alto = _limites(muestra.puntos)
            # Comprobar el hueco de la acción entre actores, solo contra decorado.
            muestra.destinos.append((None, (bajo + alto) * .5))
        for instancia in grafo.object_instances:
            obj = instancia.object
            if (obj.type not in _GEOMETRIA or not instancia.show_self or
                    obj.hide_render or not obj.visible_camera or obj.original in excluir):
                continue
            matriz = instancia.matrix_world
            caja = _limites(matriz @ Vector(v) for v in obj.bound_box)
            muestra.cajas.append((*caja, obj.name, -1))
            clave = (obj.name, tuple(instancia.persistent_id)) if instancia.is_instance else obj.name
            previa = anteriores.get(clave)
            if previa and previa != caja:
                muestra.barridos.append((*_limites((*previa, *caja)), obj.name))
            actuales[clave] = caja
        anteriores = actuales
        muestras.append(muestra)
    return muestras


def _interseca(a, b, bajo, alto, margen):
    """Recorta el segmento [a,b] contra los tres pares de caras de una caja."""
    entrada, salida = 0., 1.
    for eje in range(3):
        delta = b[eje] - a[eje]
        minimo = bajo[eje] - margen - a[eje]
        maximo = alto[eje] + margen - a[eje]
        if abs(delta) < 1e-9:
            if minimo > 0 or maximo < 0:
                return False
            continue
        t0, t1 = minimo / delta, maximo / delta
        if t0 > t1:
            t0, t1 = t1, t0
        entrada, salida = max(entrada, t0), min(salida, t1)
        if entrada > salida:
            return False
    return True


def _solapan(bajo, alto, minimo, maximo):
    return (bajo.x <= maximo.x and alto.x >= minimo.x and
            bajo.y <= maximo.y and alto.y >= minimo.y and
            bajo.z <= maximo.z and alto.z >= minimo.z)


def _interferencias(muestra, posicion, anterior, radio, margen):
    """Produce (objeto, índice de rayo). None indica colisión con la cámara."""
    from mathutils import Vector

    # La cámara ocupa un volumen que incluye las cuatro esquinas del plano
    # cercano. La envolvente incluye el recorrido Bézier con tangentes acotadas.
    borde = Vector((radio,) * 3)
    inicio, fin = _limites((anterior, posicion))
    inicio -= borde
    fin += borde
    for bajo, alto, nombre in muestra.barridos:
        if _solapan(bajo, alto, inicio, fin):
            yield nombre, None
    minimo, maximo = _limites([inicio, fin, *(p for _, p in muestra.destinos)])
    borde = Vector((margen,) * 3)
    minimo -= borde
    maximo += borde
    for bajo, alto, nombre, dueno in muestra.cajas:
        if not _solapan(bajo, alto, minimo, maximo):
            continue
        if _solapan(bajo, alto, inicio, fin):
            yield nombre, None
        # Solo el propio actor puede interceptar sus rayos. Otro actor
        # delante de su cara o de una mano sí cuenta como oclusión.
        for indice, (actor, punto) in enumerate(muestra.destinos):
            if actor == dueno or (actor is None and dueno != -1):
                continue
            if _interseca(posicion, punto, bajo, alto, margen):
                yield nombre, indice


def _bloqueo(muestra, posicion, anterior, radio, margen):
    interferencias = _interferencias(muestra, posicion, anterior, radio, margen)
    return next(interferencias, (None, None))[0]


def _filtrar(valores, radio):
    """Media triangular centrada para seguir el recorrido sin retrasar la cámara."""
    for i in range(len(valores)):
        total, suma = 0, valores[i] * 0.
        for j in range(max(0, i-radio), min(len(valores), i+radio+1)):
            peso = radio + 1 - abs(i-j)
            suma += valores[j] * peso
            total += peso
        yield suma / total


def _cara_a_cara(caras):
    return len(caras) == 2 and caras[0][1].dot(caras[1][1]) < -.6


def _rumbo(caras, previo):
    from mathutils import Vector

    frente = sum((v for _, v in caras), Vector()) / len(caras)
    if _cara_a_cara(caras):
        # En un diálogo casi de perfil, la suma cambia de signo con un gesto.
        # Elegir la normal a la diferencia que conserva el lado del plano.
        eje = caras[0][1] - caras[1][1]
        normal = Vector((-eje.y, eje.x, 0))
        referencia = frente if previo is None else Vector((sin(previo), -cos(previo), 0))
        frente = -normal if referencia.dot(normal) < 0 else normal
    elif frente.length < .05:
        return previo if previo is not None else atan2(caras[0][1].x, -caras[0][1].y)
    giro = atan2(frente.x, -frente.y)
    if previo is None:
        return giro
    return previo + (giro - previo + pi) % (2*pi) - pi


def _seguimiento(muestras, fps, movimiento, shake):
    from mathutils import Vector

    centros, giros, alturas = [], [], []
    for muestra in muestras:
        bajo, alto = _limites(muestra.puntos)
        centros.append((bajo + alto) * .5)
        alturas.append(alto.z - bajo.z)
        giros.append(0. if len(muestra.caras) >= 8 else _rumbo(muestra.caras, giros[-1] if giros else None))

    escala = max(alturas)
    radio = max(1, round(fps * .23))
    recorrido = []
    for i, (centro, giro) in enumerate(zip(_filtrar(centros, radio), _filtrar(giros, radio))):
        u = i / max(1, len(muestras)-1)
        suave = u*u*(3 - 2*u)
        avance = 1 - suave if movimiento == "dolly_out" else suave
        amplitud_dolly = {"suave": .045, "seguimiento": .02}.get(movimiento, .075)
        dolly = 1 + amplitud_dolly * (1 - avance)
        giro += radians(1.25) * (2*suave - 1)
        centro.z += escala * (.024 + .012 * sin(pi*u))
        amplitud = .008 * escala * shake * sin(pi*u)
        centro += amplitud * Vector((sin(1.73*i), cos(2.07*i), sin(2.41*i)))
        recorrido.append((centro, giro, dolly))
    return recorrido, escala


def _optica(datos, escena):
    """Pendientes del frustum real, incluidos sensor_fit, píxel y shift."""
    esquinas = datos.view_frame(scene=escena)
    x, y = zip(*[(p.x / -p.z, p.y / -p.z) for p in esquinas])
    return ((max(x) - min(x)) / 2, (max(y) - min(y)) / 2,
            (max(x) + min(x)) / 2, (max(y) + min(y)) / 2)


def _trayectoria(muestras, recorrido, plano, optica, azimut, elevacion, focal, datos):
    from mathutils import Euler

    hx, hy, sx, sy = (valor / focal for valor in optica)
    cerca, lejos = datos.clip_start * 1.1, datos.clip_end
    radio = datos.clip_start * sqrt(1 + (hx + abs(sx))**2 + (hy + abs(sy))**2)
    ancho, alto = hx * plano.ocupacion, hy * plano.ocupacion
    distancia, tope = 0., float("inf")
    bases = []
    for muestra, (centro, giro, dolly) in zip(muestras, recorrido):
        rot = Euler((pi/2 - elevacion, 0, giro + azimut))
        derecha, arriba, atras = rot.to_matrix().col
        eje = atras - sx*derecha - sy*arriba
        bases.append((centro, eje, rot, dolly))
        # Cada esquina exige una distancia distinta por su profundidad z.
        # Se conserva la mayor del plano para evitar zoom con cada paso.
        for punto in muestra.puntos:
            v = punto - centro
            z = v.dot(atras)
            dx = abs(v.dot(derecha) + sx*z) / ancho
            dy = abs(v.dot(arriba) + sy*z) / alto
            distancia = max(distancia, (z + max(dx, dy, cerca)) / dolly)
            tope = min(tope, (lejos + z) / dolly)
    return bases, distancia, tope, radio


def _candidatos(plano, lens, dialogo):
    # Coste creciente: preferir el frente (o 3/4 en acción) y la focal
    # original. Acortar la focal permite entrar entre una pared y el grupo.
    opciones = []
    minima = min(1., 10/lens)
    focales = {max(minima, f) for f in (1., .85, .7, .55, .4, .3, .2, 0.)}
    for angulo in (0, 10, 20, 30, 34, 40, 50, 60, 72, 90):
        for lado in ((1, -1) if angulo else (1,)):
            alturas = (0, 2, 3, 4) if plano.inclinacion < 0 else (0, 4, -3)
            if plano in (_PLANOS["primer_plano"], _PLANOS["detalle"]):
                alturas = (0, -3)
            for altura in alturas:
                for focal in focales:
                    coste = abs(angulo - plano.angulo) + 1.4*abs(altura) + 65*(1-focal)
                    opciones.append((coste, lado*angulo, altura, focal))
                    if dialogo and angulo <= 20:
                        opciones.append((coste + 1, 180 + lado*angulo, altura, focal))
    return sorted(opciones)


def _buscar(muestras, recorrido, escala, plano, datos, escena):
    optica = _optica(datos, escena)
    evitados = set()
    dialogo = all(_cara_a_cara(m.caras) for m in muestras)
    # En un grupo no se puede exigir que todos miren al objetivo a la vez.
    grupo = len(muestras[0].caras) >= 8
    coseno_objetivo = -1. if grupo or plano.angulo == 90 else (0. if dialogo else .55)

    def evaluar(angulo, altura, focal):
        bases, distancia, tope, radio = _trayectoria(
            muestras, recorrido, plano, optica, radians(angulo),
            radians(plano.inclinacion + altura), focal, datos)
        for factor in (1., 1.12):
            if distancia * factor >= tope:
                break
            ruta, frontal = [], 1.
            for muestra, (centro, eje, rot, dolly) in zip(muestras, bases):
                pos = centro + eje * (distancia * dolly * factor)
                # Con grupos anchos, incluso 5 grados pueden dejar la lente bajo tierra.
                if plano.inclinacion < 0 and pos.z < radio:
                    break
                anterior = ruta[-1][0] if ruta else pos
                bloqueo = _bloqueo(muestra, pos, anterior, max(radio, .04*escala), .006*escala)
                if bloqueo:
                    evitados.add(bloqueo)
                    break
                for cara, frente in muestra.caras:
                    direccion = pos - cara
                    direccion.z = 0
                    frontal = min(frontal, frente.dot(direccion.normalized()))
                ruta.append((pos, rot))
            else:
                penalizacion = 80*(factor-1) + 160*max(0., coseno_objetivo-frontal)
                return ruta, frontal, penalizacion
        return None

    mejor, precio = None, float("inf")
    for coste, angulo, altura, focal in _candidatos(plano, datos.lens, dialogo):
        if coste >= precio:
            break
        prueba = evaluar(angulo, altura, focal)
        if prueba and coste + prueba[2] < precio:
            precio = coste + prueba[2]
            mejor = (prueba[0], prueba[1], angulo, altura, focal)
    if mejor is None:
        detalle = ", ".join(sorted(evitados)) or "límites de recorte de la cámara"
        raise _SinTrayectoria(detalle, muestras)

    ruta, frontal, angulo, altura, focal = mejor
    if focal < 1:
        # Recuperar tanta distancia y focal como permita el obstáculo,
        # sin sobrepasar la última combinación validada en todos los frames.
        superior = min(1., focal + .15)
        for _ in range(5):
            media = (focal + superior) / 2
            prueba = evaluar(angulo, altura, media)
            if prueba and prueba[1] >= min(coseno_objetivo, frontal):
                ruta, frontal, focal = prueba[0], prueba[1], media
            else:
                superior = media
    return ruta, datos.lens*focal, frontal, angulo, sorted(evitados)


def _objetivo_track(camara):
    """Admite también el Track To a un Empty usado por render_blender."""
    activas = [c for c in camara.constraints if not c.mute and c.influence > 0]
    if camara.parent is not None:
        raise ValueError("Se necesita una cámara independiente en coordenadas mundiales")
    if not activas:
        return None
    c = activas[0]
    if (len(activas) == 1 and c.type == "TRACK_TO" and c.influence == 1
            and c.track_axis == "TRACK_NEGATIVE_Z" and c.up_axis == "UP_Y"
            and c.target and c.target.type == "EMPTY" and not c.target.parent):
        return c.target
    raise ValueError("Usa una cámara libre o con un único Track To (-Z, Y) a un Empty libre")


def _suavizar(bloque, canales, frames):
    """Limita los manejadores de las claves propias, incluso al reutilizar cámaras."""
    anim = bloque.animation_data
    for capa in anim.action.layers:
        for tira in capa.strips:
            bolsa = tira.channelbag(anim.action_slot)
            if not bolsa:
                continue
            for curva in bolsa.fcurves:
                if curva.data_path not in canales:
                    continue
                for clave in curva.keyframe_points:
                    if clave.co.x.is_integer() and int(clave.co.x) in frames:
                        clave.interpolation = "BEZIER"
                        clave.handle_left_type = clave.handle_right_type = "AUTO_CLAMPED"
                curva.update()


def _animar(camara, objetivo, frames, ruta, lente):
    from mathutils import Vector

    anterior = None
    canales = {"location"}
    for frame, (pos, rot) in zip(frames, ruta):
        camara.location = pos
        camara.keyframe_insert(data_path="location", frame=frame)
        if objetivo:
            objetivo.location = pos + rot.to_matrix() @ Vector((0, 0, -1))
            objetivo.keyframe_insert(data_path="location", frame=frame)
        elif camara.rotation_mode == "QUATERNION":
            q = rot.to_quaternion()
            if anterior is not None and q.dot(anterior) < 0:
                q.negate()
            camara.rotation_quaternion = anterior = q
            camara.keyframe_insert(data_path="rotation_quaternion", frame=frame)
            canales.add("rotation_quaternion")
        else:
            euler = rot.to_matrix().to_euler(camara.rotation_mode)
            if anterior is not None:
                euler.make_compatible(anterior)
            camara.rotation_euler = anterior = euler
            camara.keyframe_insert(data_path="rotation_euler", frame=frame)
            canales.add("rotation_euler")
        camara.data.lens = lente
        camara.data.keyframe_insert(data_path="lens", frame=frame)
    _suavizar(camara, canales, frames)
    _suavizar(camara.data, {"lens"}, frames)
    if objetivo:
        _suavizar(objetivo, {"location"}, frames)


def _aplicar(escena, camara, objetivo, frames, tipo_plano, plan):
    ruta, lente, frontal, angulo, evitados = plan
    _animar(camara, objetivo, frames, ruta, lente)
    escena.camera = camara
    return {
        "tipo_plano": tipo_plano,
        "posicion": tuple(ruta[0][0]),
        "posicion_final": tuple(ruta[-1][0]),
        "lens": lente,
        "angulo_relativo": angulo,
        "coseno_frontal_minimo": frontal,
        "obstaculo_evitado": bool(evitados),
        "obstaculos_evitados": evitados,
        "frames_verificados": len(ruta),
    }


def posicionar_camara(camara, personajes, tipo_plano="plano_abierto", frame_inicio=1,
                      frame_fin=60, escena=None, objetos_ignorar=None, movimiento="suave",
                      intensidad_shake=0.0):
    """Planifica y anima una cámara perspectiva. Conserva el frame del usuario.

    personajes admite una lista de raíces o diccionarios de cargar_personaje.
    objetos_ignorar excluye objetos y sus descendientes del decorado. La cámara
    debe estar libre o llevar el Track To del pipeline. Se animan su posición,
    orientación (o el Empty de enfoque) y focal dentro del intervalo inclusivo.

    Movimientos: suave, seguimiento, dolly_in y dolly_out. El temblor es
    determinista, con intensidad de 0 a 1. Usa la resolución actual y la
    focal inicial, que puede reducir en espacios estrechos. Devuelve las
    posiciones extremas, la focal en mm, el ángulo relativo en grados, el
    peor coseno frontal horizontal y los obstáculos de las rutas descartadas.
    Si no encuentra una ruta, lanza RuntimeError antes de insertar claves.
    """
    import bpy

    if tipo_plano not in _PLANOS:
        raise ValueError(f"Plano desconocido: {tipo_plano}")
    if movimiento not in ("suave", "seguimiento", "dolly_in", "dolly_out"):
        raise ValueError(f"Movimiento desconocido: {movimiento}")
    if not isfinite(intensidad_shake) or not 0 <= intensidad_shake <= 1:
        raise ValueError("intensidad_shake debe estar entre 0 y 1")
    if not isinstance(frame_inicio, int) or not isinstance(frame_fin, int) or frame_fin < frame_inicio:
        raise ValueError("Se necesita un intervalo entero con frame_inicio <= frame_fin")
    if camara.type != "CAMERA" or camara.data.type != "PERSP" or camara.rotation_mode == "AXIS_ANGLE":
        raise ValueError("Se necesita una cámara perspectiva con rotación Euler o cuaternión")
    objetivo = _objetivo_track(camara)
    if isinstance(personajes, (Mapping, bpy.types.Object)):
        personajes = [personajes]
    familias = [_familia(p) for p in personajes]
    if not familias or objetivo in [familia[0] for familia in familias]:
        raise ValueError("Se necesitan personajes independientes del objetivo de cámara")
    excluir = {obj for familia in familias for obj in familia}
    for objeto in objetos_ignorar or ():
        excluir.update(_familia(objeto))

    escena = escena or bpy.context.scene
    capa = bpy.context.view_layer if escena == bpy.context.scene else escena.view_layers[0]
    frames = range(frame_inicio, frame_fin+1)
    cursor = escena.frame_current, escena.frame_subframe
    plano = _PLANOS[tipo_plano]
    try:
        muestras = _muestrear(escena, capa, frames, familias, excluir, plano)
        escena.frame_set(frame_inicio)
        fps = escena.render.fps / escena.render.fps_base
        recorrido, escala = _seguimiento(muestras, fps, movimiento, intensidad_shake)
        plan = _buscar(muestras, recorrido, escala, plano, camara.data, escena)
        return _aplicar(escena, camara, objetivo, frames, tipo_plano, plan)
    finally:
        escena.frame_set(cursor[0], subframe=cursor[1])


def _medir_estatica(muestras, pos, radio, margen):
    """Descarta colisiones y cuenta cada rayo tapado una vez por fotograma."""
    tapados, objetos = set(), set()
    frontal = 1.
    for frame, muestra in enumerate(muestras):
        for nombre, indice in _interferencias(muestra, pos, pos, radio, margen):
            if indice is None:
                return None
            tapados.add((frame, indice))
            objetos.add(nombre)
        for cara, frente in muestra.caras:
            direccion = pos - cara
            direccion.z = 0
            frontal = min(frontal, frente.dot(direccion.normalized()))
    return len(tapados), frontal, sorted(objetos)


def _respaldo_estatico(escena, camara, frames, tipo_plano, muestras):
    from mathutils import Vector

    # Una sola caja cubre el desplazamiento completo de los personajes.
    bajo, alto = _limites(p for m in muestras for p in m.puntos)
    caja = _Muestra(puntos=[Vector(v) for v in product(*zip(bajo, alto))])
    giro = _rumbo(muestras[len(muestras)//2].caras, None)
    recorrido = [((bajo + alto) * .5, giro, 1.)]
    escala = alto.z - bajo.z
    plano = _PLANOS[tipo_plano]
    datos = camara.data
    optica = _optica(datos, escena)
    mejor = None
    focales = {1., .55, min(1., 10/datos.lens)}
    for coste, angulo, altura, focal in _candidatos(plano, datos.lens, False):
        if abs(angulo) not in (0, 34, 60, 90) or altura not in (0, 4, 15) or focal not in focales:
            continue
        bases, distancia, tope, radio = _trayectoria(
            [caja], recorrido, plano, optica, radians(angulo),
            radians(plano.inclinacion + altura), focal, datos)
        centro, eje, rot, _ = bases[0]
        # Si la cámara cae dentro de geometría, buscar espacio más atrás.
        while distancia < tope:
            pos = centro + eje * distancia
            if plano.inclinacion < 0 and pos.z < radio:
                break
            medida = _medir_estatica(muestras, pos, max(radio, .04*escala), .006*escala)
            if medida is not None:
                tapados, frontal, objetos = medida
                precio = (tapados, coste if plano.angulo == 90 else coste + 160*max(0., .55-frontal))
                if mejor is None or precio < mejor[0]:
                    ruta = [(pos, rot)] * len(frames)
                    mejor = (precio, (ruta, datos.lens*focal, frontal, angulo, []), objetos)
                break
            distancia *= 1.5
        if mejor and mejor[0] == (0, 0):
            break

    if mejor is None:
        # Ni siquiera cabe la cámara dentro del intervalo de recorte.
        print("[Cámara] AVISO: no hay posición física libre. Se conserva la cámara actual.")
        escena.camera = camara
        return dict(tipo_plano="camara_actual", posicion=tuple(camara.matrix_world.translation),
                    posicion_final=None, lens=datos.lens, angulo_relativo=None,
                    coseno_frontal_minimo=None, obstaculo_evitado=False, obstaculos_evitados=[],
                    frames_verificados=0, trayectoria_despejada=False, movimiento_usado="existente")

    (tapados, _), plan, objetos = mejor
    resultado = _aplicar(escena, camara, _objetivo_track(camara), frames, tipo_plano, plan)
    if tapados:
        print(f"[Cámara] AVISO: el render continúa con {tipo_plano} estático. "
              f"Quedan {tapados} rayos obstruidos por {', '.join(objetos)}.")
    resultado.update(trayectoria_despejada=not tapados, movimiento_usado="estatico",
                     rayos_obstruidos=tapados, obstaculos_restantes=objetos)
    return resultado


def posicionar_camara_segura(camara, personajes, tipo_plano="plano_abierto", frame_inicio=1,
                             frame_fin=60, escena=None, objetos_ignorar=None, movimiento="suave",
                             intensidad_shake=0.0, orden_respaldo=None):
    """Prueba el plano pedido y los respaldos en orden, sin repetirlos.

    Un orden vacío pasa directamente al último intento estático sin temblor.
    Solo se recuperan fallos de trayectoria. El resultado añade plano_usado,
    uso_fallback, movimiento_usado y trayectoria_despejada. Esta última es
    falsa si persisten oclusiones o se tuvo que conservar la cámara actual.
    """
    # Permitir generadores que se consumirían en el primer intento.
    if isinstance(personajes, Iterator):
        personajes = tuple(personajes)
    if isinstance(objetos_ignorar, Iterator):
        objetos_ignorar = tuple(objetos_ignorar)
    respaldos = _RESPALDOS if orden_respaldo is None else orden_respaldo
    if tipo_plano in ("primer_plano", "detalle"):
        respaldos = ()
    if isinstance(respaldos, str):
        respaldos = (respaldos,)
    for nombre in dict.fromkeys((tipo_plano, *respaldos)):
        try:
            resultado = posicionar_camara(
                camara, personajes, tipo_plano=nombre, frame_inicio=frame_inicio,
                frame_fin=frame_fin, escena=escena, objetos_ignorar=objetos_ignorar,
                movimiento=movimiento, intensidad_shake=intensidad_shake)
        except _SinTrayectoria as error:
            if nombre == tipo_plano:
                muestras = error.muestras
            continue
        resultado.update(plano_usado=nombre, uso_fallback=nombre != tipo_plano,
                         movimiento_usado=movimiento, trayectoria_despejada=True)
        return resultado

    import bpy

    print(f"[Cámara] AVISO: ningún plano encontró una trayectoria libre. "
          f"Se intenta {tipo_plano} estático sin temblor.")
    escena = escena or bpy.context.scene
    cursor = escena.frame_current, escena.frame_subframe
    try:
        escena.frame_set(frame_inicio)
        resultado = _respaldo_estatico(escena, camara, range(frame_inicio, frame_fin+1),
                                       tipo_plano, muestras)
        resultado.update(plano_usado=resultado["tipo_plano"], uso_fallback=True)
        return resultado
    finally:
        escena.frame_set(cursor[0], subframe=cursor[1])

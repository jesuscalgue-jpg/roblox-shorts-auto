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
from math import atan2, cos, exp, isfinite, pi, radians, sin, sqrt


@dataclass(frozen=True)
class _Plano:
    descripcion: str
    ocupacion: float     # fracción máxima de cada dimensión de la imagen
    inclinacion: float   # grados por encima del horizonte
    corte: float = 0.0   # altura relativa desde los pies
    angulo: float = 0.0


TIPOS_PLANO = ("primer_plano", "detalle", "plano_medio", "plano_entero", "plano_general",
               "picado", "contrapicado", "espalda")
MOVIMIENTOS = ("fijo", "suave", "seguimiento", "estatica_handheld", "dolly_in", "dolly_out",
               "zoom_rapido", "orbita_suave", "paneo_revelacion", "whip_pan", "camera_shake", "dutch_angle")
ENFOQUES = ("personaje", "rostro", "prop", "multitud", "escenario")
_ALIAS = {"zoom_in": "dolly_in", "zoom_out": "dolly_out", "zoom_dramatico": "zoom_rapido",
          "follow": "seguimiento", "paneo_rapido": "whip_pan", "shake": "camera_shake",
          "paneo_izq": "paneo_revelacion", "paneo_der": "paneo_revelacion"}


def _clave(nombre):
    return "_".join(str(nombre or "").lower().split())


def movimiento_escena(escena):
    """La indicación nueva prevalece sobre el movimiento de guiones antiguos."""
    for valor in (escena.get("camara"), escena.get("movimiento")):
        clave = _clave(valor)
        nombre = _ALIAS.get(clave, clave)
        if nombre in MOVIMIENTOS:
            return nombre
    texto = str(escena.get("texto", "")).lower()
    if escena.get("eventos_visuales"):
        return "dolly_in"
    if escena.get("enfoque") in ("multitud", "escenario"):
        return "paneo_revelacion"
    if re.search(r"de repente|sorpresa|resulta que|¡pum|explosión", texto):
        return "zoom_rapido"
    if re.search(r"revel|descubr|misterio|secreto|entonces", texto):
        return "dolly_in"
    if escena.get("tipo_plano") == "plano_general":
        return "paneo_revelacion"
    if escena.get("conversacion_entre") or escena.get("tipo_voz") == "personaje":
        return "estatica_handheld"
    return "seguimiento" if escena.get("tipo_plano") == "plano_entero" else "suave"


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
        camara = _clave(e.get("camara"))
        pedido = _clave(e.get("tipo_plano") or e.get("plano"))
        if camara in (*TIPOS_PLANO, "cara", "close_up", "medio") and not pedido:
            pedido = camara
        indicacion = _clave(e.get("enfoque") or e.get("objetivo_camara"))
        foco = indicacion
        props = [p if isinstance(p, dict) else {"tipo": p}
                 for p in e.get("props_escena") or e.get("props") or []]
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
        vecinos = e.get("vecinos")
        reparto = actores + (vecinos if isinstance(vecinos, list) else [])
        nombres = {_clave(a[k]): a for a in reparto if isinstance(a, dict)
                   for k in ("nombre", "id") if a.get(k)}
        if foco == "prop" or (not foco and re.search(r"\b(muestra|mostrar|mira|mirad|enseña|lee|enfoca|aparece)\b", texto)):
            foco = next((k for k, tipo in objetos.items() if tipo.split("_")[0] in texto),
                        next(iter(objetos), "") if foco == "prop" else "")
        if foco not in nombres and foco not in objetos:
            objetivo = _clave(e.get("objetivo_camara"))
            foco = objetivo if objetivo in nombres else _clave(e.get("hablante"))
            if foco not in nombres:
                foco = next(iter(nombres), next(iter(objetos), ""))
        sujeto = nombres.get(foco, actores[0] if actores else {})
        accion = str(sujeto.get("animacion") or sujeto.get("accion") or "")
        cuerpo = (re.search("caminar|correr|pino|saltar|caer|desmayar|perseguir|patear|retroceder|espiar_sigilo", accion)
                  or re.search(r"\b(camina|corre|salta|cae|pino|caída)\b", texto))
        reaccion = re.search(r"\b(expresión|reacción|gesto|rostro|ojos|sonríe|sorprendido|asustado|frase clave|susurra)\b", texto)
        cantidad = len(vecinos) if isinstance(vecinos, list) else int(vecinos or e.get("cantidad_vecinos") or 0)
        dialogo = e.get("conversacion_entre") or e.get("tipo_voz") == "personaje"
        # El guionista añade figurantes automáticos en exteriores. Su presencia
        # no debe convertir cada réplica o seguimiento en una panorámica.
        colectivo = (indicacion in ("multitud", "escenario") or
                     (len(actores) + cantidad >= 8 and not (indicacion or dialogo or cuerpo or reaccion)) or
                     re.search(r"\b(multitud|todo el pueblo|todos los vecinos|plaza llena)\b", texto))
        cerrado = e.get("escenario") in ("tienda", "hospital", "dormitorio", "banco", "colegio", "prision", "mansion")
        if indicacion in ("multitud", "escenario"):
            plano = "plano_general"
        elif indicacion == "rostro":
            plano = "primer_plano"
        elif pedido in ("espalda", "contrapicado") or (pedido == "picado" and camara == "picado"):
            plano = pedido
        elif foco in objetos:
            plano = pedido if pedido in ("primer_plano", "detalle") else "detalle"
        elif pedido in ("primer_plano", "detalle", "cara", "close_up"):
            plano = "detalle" if pedido == "detalle" else "primer_plano"
        elif pedido in TIPOS_PLANO and pedido != "picado" and not (cuerpo and pedido == "plano_medio"):
            plano = pedido
        elif colectivo and pedido != "picado":
            plano = "plano_general"
        elif accion.startswith(("senalar", "saludar", "aplaudir")) and not colectivo:
            plano = "detalle"
        elif reaccion:
            plano = "primer_plano"
        elif (pedido == "picado" and i - ultimo_picado >= 10 and
              str(e.get("justificacion_picado") or "").strip() and (cerrado or e.get("fondo_cerrado") is True)):
            plano = "picado"
            ultimo_picado = i
        elif colectivo or (not cuerpo and pedido in ("plano_general_amplio", "plano_elevado")):
            plano = "plano_general"
        elif re.search(r"\b(espalda|detrás de (?:él|ella)|mochila)\b", texto):
            plano = "espalda"
        elif cuerpo:
            plano = "plano_entero"
        elif dialogo or pedido in ("medio", "plano_medio_amplio"):
            plano = "plano_medio"
        else:
            plano = "plano_general" if len(actores) > 2 or (i == 0 and not indicacion) else "plano_medio"
        if (plano == anterior and plano in alternar and not pedido and not colectivo
                and not cuerpo and not indicacion and not e.get("eventos_visuales")):
            plano = alternar[plano]
        e.update(tipo_plano=plano, plano=plano, objetivo_camara=foco,
                 enfoque=indicacion if indicacion in ENFOQUES else foco)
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
    "contrapicado": _Plano("Vista baja hacia arriba.", .79, -7, angulo=20),
    "espalda": _Plano("Tres cuartos desde atrás.", .84, 6, angulo=20),
    "interaccion": _Plano("Cuerpo y objeto a tres cuartos.", .88, 14, angulo=24),
    "dialogo": _Plano("Dos interlocutores en tres cuartos.", .91, 3, .37, 34),
    "multitud": _Plano("Filas escalonadas con caras visibles.", .91, 22),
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
    focos: list = field(default_factory=list)     # ojos y centro del objeto en el mundo


def _actor(muestra, indice, familia, grafo, plano, multitud=False, props=None):
    from mathutils import Vector

    raiz = familia[0].evaluated_get(grafo)
    piezas = {}
    puntos = []
    objetos = {}
    for original in familia:
        obj = original.evaluated_get(grafo)
        if obj.type not in _GEOMETRIA or obj.hide_render or not obj.visible_camera:
            continue
        esquinas = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
        puntos.extend(esquinas)
        if props and original in props:
            objetos.setdefault(props[original], []).extend(esquinas)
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
    ojos = []
    retrato = plano in (_PLANOS["primer_plano"], _PLANOS["detalle"]) and "torso" in piezas and "cabeza" in piezas
    for parte, (obj, esquinas) in piezas.items():
        # El pivote de la cabeza está en el cuello y el del brazo en el hombro.
        medio = (esquinas[0] + esquinas[6]) * .5
        if parte == "cabeza":
            cara = medio
            mirada = _frente(obj)
            if mirada.length and retrato:
                frente = mirada
        if parte == "cabeza" or (parte == "torso" and not retrato):
            objetivos.append(obj.matrix_world.translation.copy())
        if parte.startswith("ojo_") or parte == "boca":
            objetivos.append(medio)
            if parte.startswith("ojo_"):
                ojos.append(medio)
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

    if multitud and not plano.corte:
        # La envolvente individual conserva la silueta y reduce el coste de
        # probar focales en grupos con cientos de piezas por persona.
        muestra.puntos.extend(Vector(v) for v in product(*zip(bajo, alto)))
    elif not retrato or "cabeza" not in piezas:
        for punto in puntos:
            if plano.corte and "torso" in piezas and punto.z < corte:
                punto = Vector((punto.x, punto.y, corte))
            muestra.puntos.append(punto)
    if not retrato and "torso" not in piezas:
        objetivos.append(centro)
    for vertices in objetos.values():
        a, b = _limites(vertices)
        prop = (a+b)*.5
        muestra.destinos.append((indice, prop))
        muestra.focos.append(prop)
        muestra.puntos.extend(vertices)
    if "cabeza" in piezas or not objetos:
        muestra.caras.append((cara, frente))
        muestra.focos.append(sum(ojos, Vector()) / len(ojos) if ojos else
                             (cara if "cabeza" in piezas else centro))
    else:
        # Un objeto independiente no debe hacer girar la cámara con su asa.
        return
    # En multitudes exigir caras libres, sin vetar un plano por cada
    # mano o pierna que se cruce. Las siluetas completas siguen en puntos.
    if multitud:
        objetivos = []
    muestra.destinos.extend((indice, p) for p in [cara, *objetivos])
    muestra.puntos.extend(objetivos)


def _muestrear(escena, capa, frames, familias, excluir, plano, props):
    from mathutils import Vector

    muestras, anteriores = [], {}
    for frame in frames:
        escena.frame_set(frame)
        grafo = capa.depsgraph
        muestra, actuales = _Muestra(), {}
        for i, familia in enumerate(familias):
            # Un prop recogido con COPY_TRANSFORMS sigue siendo una raíz aparte.
            # Permitir el contacto entre su superficie y la mano del protagonista.
            propietario = 0 if familia[0] in props else i
            _actor(muestra, propietario, familia, grafo, plano, len(familias) >= 3, props)
        if len(muestra.caras) == 2:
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

    if not caras:
        return 0.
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


def _suave(u):
    u = min(1., max(0., u))
    return u*u*(3 - 2*u)


@dataclass
class _Paso:
    centro: object
    giro: float
    dolly: float = 1.
    zoom: float = 1.
    roll: float = 0.
    paneo: float = 0.


def _seguimiento(muestras, fps, movimiento, shake, acentos=(), impactos=(), lado=1):
    """Tiempos relativos al primer frame. El desplazamiento y la óptica se validan juntos."""
    from mathutils import Vector

    centros, giros, alturas = [], [], []
    for muestra in muestras:
        bajo, alto = _limites(muestra.puntos)
        centro = (bajo + alto) * .5
        if len(muestra.caras) == 1 and len(muestra.focos) > 1:
            # Al levantar un libro, el extremo de la mano no arrastra el plano.
            cara = muestra.caras[0][0]
            centro.x += .85*(cara.x-centro.x)
            centro.y += .85*(cara.y-centro.y)
        centros.append(centro)
        alturas.append(alto.z - bajo.z)
        giros.append(0. if len(muestra.caras) >= 8 else _rumbo(muestra.caras, giros[-1] if giros else None))

    escala = max(alturas)
    if movimiento == "fijo" and not acentos and not impactos and not shake:
        # Encuadrar el recorrido completo sin orbitar por cada giro de cabeza.
        bajo, alto = _limites(p for m in muestras for p in m.puntos)
        centro = (bajo + alto)*.5
        centro.z += .024*escala
        return [_Paso(centro, sum(giros)/len(giros))] * len(muestras), escala
    radio = max(1, round(fps * .24))
    # La media quita el vaivén de los pasos. El filtro causal retarda al operador ~80 ms.
    respuesta = 1 - exp(-1 / (fps*.10))
    ultimo = len(muestras)-1
    marcas = acentos or impactos or (ultimo//2,)
    if movimiento == "camera_shake" or shake:
        impactos = impactos or marcas
    estabilizado = movimiento in ("estatica_handheld", "fijo")
    if estabilizado:
        a, b = _limites(p for m in muestras for p in m.puntos)
        centros = [(a+b)*.5] * len(muestras)
        giros = [sum(giros)/len(giros)] * len(muestras)
    recorrido = []
    for i, (ideal, rumbo) in enumerate(zip(_filtrar(centros, radio), _filtrar(giros, 2*radio))):
        if not i:
            ancla, angulo = ideal, rumbo
        ancla = ancla.lerp(ideal, respuesta)
        angulo += respuesta * (rumbo-angulo)
        u, t = i / max(1, ultimo), i / fps
        avance = _suave(u)
        centro = ancla.copy()
        centro.z += escala * .022
        giro = angulo + radians(1.3)*(2*avance-1) * (not estabilizado)
        centro += escala * Vector((.003*sin(2.3*t), .002*cos(1.7*t), .0026*sin(3.2*t+.8)))
        roll = radians(.105*sin(2.14*t) + .045*sin(3.8*t))
        dolly = 1 + {"suave": .052, "seguimiento": .025, "dolly_in": .14,
                     "orbita_suave": .065}.get(movimiento, 0.) * (1-avance)
        zoom, paneo = 1., 0.
        if movimiento == "dolly_out":
            dolly = 1 + .16*avance
        elif movimiento == "orbita_suave":
            giro += radians(14)*lado*(2*avance-1)
        elif movimiento == "dutch_angle":
            roll += radians(4.5)*lado*(.35+.65*avance)
        elif movimiento in ("paneo_revelacion", "whip_pan"):
            barrido = _suave(.5 + (i-marcas[0])/(fps*.36)) if movimiento == "whip_pan" else avance
            paneo = lado * (.26 if movimiento == "whip_pan" else .15) * (2*barrido-1)
        # El punto de máxima focal coincide con la acción. El rebote se amortigua
        # y un segundo acento no multiplica indefinidamente la distancia focal.
        if movimiento == "zoom_rapido" or acentos:
            rapido = movimiento in ("zoom_rapido", "fijo")
            tiempos = [(i-m)/fps for m in marcas]
            empuje = max(_suave(1+s/(.27 if rapido else .72)) - .24*_suave(s/.27)
                         + .055*_suave((s-.27)/.23) - .815*_suave((s-.5)/1.8) for s in tiempos)
            if rapido:
                zoom += .115*empuje
                dolly *= 1 + .055*(1-_suave(i/max(1, marcas[0])))
            else:
                dolly *= 1 - .074*empuje
        for impacto in impactos:
            s = (i-impacto)/fps
            if 0 <= s < .35:
                fuerza = (shake or .62) * exp(-10*s) * (1-_suave(s/.35))
                centro += escala*fuerza*Vector((.008*cos(39*s), 0, -.006*cos(46*s)))
                roll += radians(.43)*fuerza*cos(39*s)
        if movimiento == "fijo":
            # Respetar la posición bloqueada de los guiones anteriores. El
            # impacto se percibe mediante la óptica y el roll local.
            centro = ancla.copy()
            centro.z += .022*escala
            dolly = 1.
        recorrido.append(_Paso(centro, giro, dolly, zoom, roll, paneo))
    return recorrido, escala


def _optica(datos, escena):
    """Pendientes del frustum real, incluidos sensor_fit, píxel y shift."""
    esquinas = datos.view_frame(scene=escena)
    x, y = zip(*[(p.x / -p.z, p.y / -p.z) for p in esquinas])
    return ((max(x) - min(x)) / 2, (max(y) - min(y)) / 2,
            (max(x) + min(x)) / 2, (max(y) + min(y)) / 2)


def _trayectoria(muestras, recorrido, plano, optica, azimut, elevacion, focal, datos):
    from mathutils import Euler, Matrix

    cerca, lejos = datos.clip_start * 1.1, datos.clip_end
    radio, distancia, tope = 0., 0., float("inf")
    bases = []
    for muestra, paso in zip(muestras, recorrido):
        centro, dolly = paso.centro, paso.dolly
        hx, hy, sx, sy = (v / (focal*paso.zoom) for v in optica)
        radio = max(radio, datos.clip_start * sqrt(1 + (hx + abs(sx))**2 + (hy + abs(sy))**2))
        ancho, alto = hx * plano.ocupacion, hy * plano.ocupacion
        matriz = Euler((pi/2 - elevacion, 0, paso.giro + azimut)).to_matrix()
        # Roll local, no una rotación respecto al eje vertical del mundo.
        pan = paso.paneo*hx
        matriz @= Matrix.Rotation(paso.roll, 3, 'Z')
        matriz @= Matrix.Rotation(atan2(pan, 1.), 3, 'Y')
        derecha, arriba, atras = matriz.col
        eje = atras - (sx+pan)*derecha - sy*arriba
        bases.append((centro, eje, matriz.to_euler(), dolly, paso.zoom))
        # Cada esquina exige una distancia distinta por su profundidad z.
        # Se conserva la mayor del plano para evitar zoom con cada paso.
        for punto in muestra.puntos:
            v = punto - centro
            z = v.dot(atras)
            x = v.dot(derecha) + (sx+pan)*z
            dx = max(x/(ancho-pan), -x/(ancho+pan))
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
    for angulo in (0, 10, 20, 24, 30, 34, 40, 50, 60, 72, 90):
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


def _dentro(pos, radio, limites):
    if pos.z < radio:
        return False
    if not limites:
        return True
    return (limites["x"][0] <= pos.x <= limites["x"][1] and
            limites.get("y_min", -float("inf")) <= pos.y <= limites.get("y_max", float("inf")) and
            limites.get("z_min", .35) <= pos.z <= limites["z_max"])


def _buscar(muestras, recorrido, escala, plano, datos, escena, limites, lado):
    optica = _optica(datos, escena)
    evitados = set()
    dialogo = all(_cara_a_cara(m.caras) for m in muestras)
    # En un grupo no se puede exigir que todos miren al objetivo a la vez.
    grupo = len(muestras[0].caras) >= 8
    trasero = plano is _PLANOS["espalda"]
    replica = dialogo and plano is _PLANOS["dialogo"]
    coseno_objetivo = -1. if grupo or plano.angulo == 90 or trasero else (0. if dialogo and not replica else .55)

    def evaluar(angulo, altura, focal):
        bases, distancia, tope, radio = _trayectoria(
            muestras, recorrido, plano, optica, radians(angulo + (180 if trasero else 0)),
            radians(plano.inclinacion + altura), focal, datos)
        for factor in (1., 1.12):
            if distancia * factor >= tope:
                break
            ruta, frontal = [], 1.
            for muestra, (centro, eje, rot, dolly, zoom) in zip(muestras, bases):
                pos = centro + eje * (distancia * dolly * factor)
                # Con grupos anchos, incluso 5 grados pueden dejar la lente bajo tierra.
                if not _dentro(pos, radio, limites):
                    break
                anterior = ruta[-1][0] if ruta else pos
                bloqueo = _bloqueo(muestra, pos, anterior, max(radio, .04*escala), .006*escala)
                if bloqueo:
                    evitados.add(bloqueo)
                    break
                # El hablante ocupa el primer lugar de la pareja. Mantener al
                # oyente en contracampo sin obligar a ambos a quedar de perfil.
                for cara, frente in (muestra.caras[:1] if replica else muestra.caras):
                    direccion = pos - cara
                    direccion.z = 0
                    frontal = min(frontal, frente.dot(direccion.normalized()))
                foco = muestra.focos[0] if replica else sum(muestra.focos, centro*0.) / len(muestra.focos)
                profundidad = (pos-foco).dot(rot.to_matrix().col[2])
                ruta.append((pos, rot, datos.lens*focal*zoom, profundidad))
            else:
                penalizacion = 80*(factor-1) + 160*max(0., coseno_objetivo-frontal)
                return ruta, frontal, penalizacion
        return None

    mejor, precio = None, float("inf")
    for coste, angulo, altura, focal in _candidatos(plano, datos.lens, dialogo):
        if coste >= precio:
            break
        angulo *= lado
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


def animar_trayectoria(camara, frames, ruta, objetivo=None):
    """Escribe (posición, rotación, focal, profundidad) en las dos rutas del render."""
    from mathutils import Vector

    anterior = None
    canales = {"location"}
    datos = camara.data
    datos.dof.use_dof = True
    datos.dof.focus_object = None
    datos.dof.aperture_fstop = 1.6
    profundidades = _filtrar([p[3] for p in ruta], 3)
    for frame, (pos, rot, lente, _), profundidad in zip(frames, ruta, profundidades):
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
        datos.lens = lente
        datos.dof.focus_distance = max(datos.clip_start, profundidad)
        datos.keyframe_insert(data_path="lens", frame=frame)
        datos.keyframe_insert(data_path="dof.focus_distance", frame=frame)
    _suavizar(camara, canales, frames)
    _suavizar(datos, {"lens", "dof.focus_distance"}, frames)
    if objetivo:
        _suavizar(objetivo, {"location"}, frames)


def _aplicar(escena, camara, objetivo, frames, tipo_plano, plan):
    ruta, lente, frontal, angulo, evitados = plan
    animar_trayectoria(camara, frames, ruta, objetivo)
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
                      intensidad_shake=0.0, *, acentos=(), impactos=(), props=(), limites=None, lado=1):
    """Planifica y anima una cámara perspectiva. Conserva el frame del usuario.

    personajes admite una lista de raíces o diccionarios de cargar_personaje.
    objetos_ignorar excluye objetos y sus descendientes del decorado. La cámara
    debe estar libre o llevar el Track To del pipeline. Se animan su posición,
    orientación (o el Empty de enfoque) y focal dentro del intervalo inclusivo.

    MOVIMIENTOS recoge los nombres admitidos. Acentos e impactos son fotogramas
    absolutos. Props contiene las raíces de los objetos de interés. El temblor es
    determinista, con intensidad de 0 a 1. Usa la resolución actual y la
    focal inicial, que puede reducir en espacios estrechos. Devuelve las
    posiciones extremas, la focal en mm, el ángulo relativo en grados, el
    peor coseno frontal horizontal y los obstáculos de las rutas descartadas.
    Si no encuentra una ruta, lanza RuntimeError antes de insertar claves.
    """
    import bpy

    if tipo_plano not in _PLANOS:
        raise ValueError(f"Plano desconocido: {tipo_plano}")
    if movimiento not in MOVIMIENTOS:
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
    geometria_props = {}
    for prop in props:
        familia = _familia(prop)
        geometria_props.update(dict.fromkeys(familia, prop))
        if familia[0] not in excluir:
            familias.append(familia)
            excluir.update(familia)
    for objeto in objetos_ignorar or ():
        excluir.update(_familia(objeto))

    escena = escena or bpy.context.scene
    capa = bpy.context.view_layer if escena == bpy.context.scene else escena.view_layers[0]
    frames = range(frame_inicio, frame_fin+1)
    cursor = escena.frame_current, escena.frame_subframe
    plano = _PLANOS[tipo_plano]
    try:
        muestras = _muestrear(escena, capa, frames, familias, excluir, plano, geometria_props)
        escena.frame_set(frame_inicio)
        fps = escena.render.fps / escena.render.fps_base
        marcas = sorted({f-frame_inicio for f in acentos if f in frames})
        golpes = sorted({f-frame_inicio for f in impactos if f in frames})
        recorrido, escala = _seguimiento(muestras, fps, movimiento, intensidad_shake, marcas, golpes, lado)
        plan = _buscar(muestras, recorrido, escala, plano, camara.data, escena, limites, lado)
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


def _respaldo_estatico(escena, camara, frames, tipo_plano, muestras, limites):
    from mathutils import Vector

    # Una sola caja cubre el desplazamiento completo de los personajes.
    bajo, alto = _limites(p for m in muestras for p in m.puntos)
    caja = _Muestra(puntos=[Vector(v) for v in product(*zip(bajo, alto))])
    giro = _rumbo(muestras[len(muestras)//2].caras, None)
    recorrido = [_Paso((bajo + alto) * .5, giro + (pi if tipo_plano == "espalda" else 0))]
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
        centro, eje, rot, _, _ = bases[0]
        # Si la cámara cae dentro de geometría, buscar espacio más atrás.
        while 0 < distancia < tope:
            pos = centro + eje * distancia
            if not _dentro(pos, radio, limites):
                break
            medida = _medir_estatica(muestras, pos, max(radio, .04*escala), .006*escala)
            if medida is not None:
                tapados, frontal, objetos = medida
                precio = (tapados, coste if plano.angulo == 90 else coste + 160*max(0., .55-frontal))
                if mejor is None or precio < mejor[0]:
                    eje_focal = rot.to_matrix().col[2]
                    ruta = [(pos, rot, datos.lens*focal,
                             (pos - sum(m.focos, Vector())/len(m.focos)).dot(eje_focal))
                            for m in muestras]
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
                             intensidad_shake=0.0, orden_respaldo=None, *, acentos=(), impactos=(),
                             props=(), limites=None, lado=1):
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
    props, acentos, impactos = tuple(props), tuple(acentos), tuple(impactos)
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
                movimiento=movimiento, intensidad_shake=intensidad_shake, acentos=acentos,
                impactos=impactos, props=props, limites=limites, lado=lado)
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
                                       tipo_plano, muestras, limites)
        resultado.update(plano_usado=resultado["tipo_plano"], uso_fallback=True)
        return resultado
    finally:
        escena.frame_set(cursor[0], subframe=cursor[1])

"""Animación corporal de PersonajeBase en Blender 5.3.

    aplicar_animacion(adulto, "caminar", 1, 48)
    aplicar_animacion(adulto, "saludar", 49, 96)
    resolver_colisiones_personajes([adulto, nino], 1, 96)

Usar en tramos libres de otras claves corporales. Para varias trayectorias,
animar primero a todos y resolver el intervalo completo al final. Las raíces
son independientes, con escala uniforme positiva y frente local -Y.
"""
from collections.abc import Mapping
from itertools import combinations
from .sfx import HUSH, duracion_efecto
from math import atan2, asin, cos, sin, pi, tau, radians, isfinite, hypot

ANIMACIONES_PERRO = {
    "quieto": "Permanece en su sitio.",
    "caminar": "Camina a cuatro patas.",
    "mover_cola": "Menea la cola.",
    "hacer_el_pino_perro": "Bucle continuo sobre las patas delanteras, con traseras y cola en alto.",
    "andar_haciendo_el_pino_perro": "Bucle continuo de pasos sobre las patas delanteras, con las traseras en alto.",
}

# Duraciones de referencia a 24 fps. Se ajustan a ciclos completos por tramo.
_CATALOGO = {
    "hacer_el_pino": (48, "Bucle continuo en equilibrio boca abajo sobre ambas manos, pies en alto."),
    "andar_haciendo_el_pino": (24, "Bucle continuo de avance boca abajo alternando las manos, con balanceo de piernas."),
    HUSH: (None, "Sacude ambos brazos, pausa y repite al ritmo del sonido hush hush hush."),
    "caminar_de_lado": (26, "Avanza de costado con el torso y la mirada a 90 grados del recorrido."),
    "caminar_hacia_atras": (24, "Camina marcha atrás sin darse la vuelta."),
    "caminar_agachado": (32, "Avanza a escondidas con la cadera baja y el torso inclinado."),
    "caminar": (24, "Paso alterno con balanceo de brazos."),
    "correr": (14, "Zancada rápida con el torso adelantado."),
    "correr_panico": (11, "Carrera con aspavientos y miradas nerviosas."),
    "correr_en_panico": (9, "Corre a toda velocidad agitando ambos brazos por encima de la cabeza."),
    "saltar_en_un_pie": (12, "Da saltitos rápidos sobre un pie y balancea los brazos para equilibrarse."),
    "celebrar_saltando": (18, "Encadena saltos de alegría con ambos brazos siempre en alto."),
    "saltar": (25, "Impulso, vuelo y amortiguación."),
    "saltar_alegria": (21, "Salto abierto con brazos en V."),
    "retroceder_miedo": (19, "Pasos atrás con los brazos en guardia."),
    "caer_suelo": (40, "Tropiezo hacia delante con los brazos extendidos."),
    "hablar_normal": (32, "Gesticula alternando los brazos."),
    "hablar_alterado": (18, "Enfatiza con ambos brazos y la cabeza."),
    "senalar_frente": (41, "Indica el frente con el brazo derecho."),
    "senalar_arriba": (42, "Levanta el brazo y sigue la dirección con la vista."),
    "saludar": (18, "Agita el brazo derecho levantado."),
    "negar_cabeza": (20, "Gira la cabeza de lado a lado."),
    "asentir": (17, "Inclina la cabeza en señal de acuerdo."),
    "encogerse_hombros": (32, "Levanta los hombros y abre los brazos."),
    "pensar_barbilla": (56, "Acerca el brazo al mentón e inclina la cabeza."),
    "rascarse_cabeza": (10, "Inclina la cabeza y se rasca la sien con el brazo derecho."),
    "aplaudir": (12, "Junta y separa los brazos rítmicamente delante del pecho."),
    "reverencia": (42, "Dobla el torso hacia delante, hace una pausa y se endereza."),
    "llamar_mano": (18, "Hace señas hacia sí con un brazo."),
    "celebrar_brazos_arriba": (20, "Eleva y bombea ambos brazos."),
    "susto_salto": (28, "Da un respingo hacia arriba y se protege."),
    "temblar_miedo": (7, "Tiembla con los brazos recogidos."),
    "taparse_cara": (40, "Cruza los brazos ante los ojos."),
    "taparse_ojos": (24, "Mantiene ambos brazos juntos delante de los ojos para no ver."),
    "mirar_atras_asustado": (36, "Da un respingo y gira la cabeza y el torso para mirar atrás."),
    "enfadarse_puno": (22, "Sacude un brazo como un puño cerrado."),
    "reirse_fuerte": (16, "Sacude el torso y echa la cabeza atrás."),
    "desmayarse": (48, "Cae bruscamente de espaldas y queda inmóvil en el suelo."),
    "congelarse": (24, "Permanece rígido e inmóvil desde el primer fotograma."),
    "mirar_lados": (46, "Inspecciona ambos lados con una pausa."),
    "espiar_sigilo": (34, "Avanza despacio, inclinado y vigilante."),
    "idle_respirar": (72, "Respiración suave en reposo."),
    "sentado_esperar": (60, "Se sienta en el suelo con las piernas al frente."),
    "agacharse_esconderse": (50, "Baja la cadera y protege la cabeza."),
}
# Distancia local por ciclo. El signo positivo corresponde al frente.
_PASO = {"caminar_de_lado": 1.15, "caminar": 1.45, "correr": 2.45, "correr_panico": 2.65,
         "retroceder_miedo": -1.05, "espiar_sigilo": .74,
         "caminar_hacia_atras": -1.45, "caminar_agachado": .85, "correr_en_panico": 2.8}
_CAIDAS = ("caer_suelo", "desmayarse")
_PIEZAS = ("torso", "cabeza", "brazo_izq", "brazo_der", "pierna_izq", "pierna_der")


def normalizar_animacion(nombre):
    clave = str(nombre or "").strip().lower()
    return {"andar_pino": "andar_haciendo_el_pino", "andar": "caminar",
            "caminar_pino": "andar_haciendo_el_pino"}.get(clave, clave)


def distancia_animacion(nombre, duracion, fps, escala, receta=None):
    """Distancia natural según el mismo número de ciclos que se hornea."""
    if receta is not None:
        return receta["velocidad_aprox"] * duracion / fps * escala if receta["es_desplazamiento"] else 0
    paso = .8 if nombre == "andar_haciendo_el_pino" else _PASO.get(nombre, 0)
    if not paso:
        return 0
    return paso * escala * max(1, round(duracion / (_CATALOGO[nombre][0]*fps/24)))


def listar_animaciones():
    """Devuelve pares (nombre, descripción) en orden de categoría."""
    return [(nombre, datos[1]) for nombre, datos in _CATALOGO.items()]


def participantes_conversacion(referencias, personajes):
    """Resuelve nombres o IDs a índices del reparto, en orden de colocación."""
    if not referencias:
        return []
    if not isinstance(referencias, list):
        raise ValueError("conversacion_entre debe ser una lista de nombres o IDs")

    def clave(valor):
        return "_".join(valor.lower().split()) if isinstance(valor, str) else ""

    indices = []
    for ref in referencias:
        nombre = clave(ref)
        candidatos = [i for i, p in enumerate(personajes) if nombre and
                      nombre in (clave(p.get("nombre")), clave(p.get("id")))]
        if len(candidatos) != 1 or candidatos[0] in indices:
            raise ValueError(f"Participante inexistente, ambiguo o repetido en conversacion_entre: {ref!r}")
        indices.append(candidatos[0])
    if len(indices) < 2:
        raise ValueError("conversacion_entre requiere al menos dos personajes")
    return indices


def _raiz(personaje):
    obj = personaje["root"] if isinstance(personaje, Mapping) else personaje
    if obj.get("parte") != "root" or obj.parent is not None:
        raise ValueError("Se necesita la raíz independiente de PersonajeBase")
    return obj


def _rango(inicio, fin):
    if not isinstance(inicio, int) or not isinstance(fin, int) or fin < inicio:
        raise ValueError("Se requiere un intervalo entero con inicio <= fin")
    return range(inicio, fin + 1)


def _suave(x):
    x = max(0., min(1., x))
    return x*x*(3 - 2*x)


_TRANSFORMACIONES = {"location", "rotation_euler", "rotation_quaternion", "scale",
                      "delta_location", "delta_rotation_euler", "delta_scale"}


def curvas_objeto(obj):
    from bpy_extras.anim_utils import action_get_channelbag_for_slot

    anim = obj.animation_data
    if not anim or not anim.action or not anim.action_slot:
        return ()
    bolsa = action_get_channelbag_for_slot(anim.action, anim.action_slot)
    return bolsa.fcurves if bolsa else ()


def suavizar_curvas(objetos, inicio, fin):
    """También tras colisiones y eventos. Las banderas de visibilidad son discretas."""
    for obj in objetos:
        for curva in curvas_objeto(obj):
            if curva.data_path not in _TRANSFORMACIONES:
                continue
            for punto in curva.keyframe_points:
                if inicio <= punto.co.x <= fin:
                    punto.interpolation = 'BEZIER'
                    punto.handle_left_type = punto.handle_right_type = 'AUTO_CLAMPED'
            curva.update()


def aplicar_gesto_modelo(raiz, partes, receta):
    """Animar solo los pivotes internos. Dejar libre la raíz para eventos y agarre."""
    import bpy

    escena = bpy.context.scene
    inicio, fin = escena.frame_start, escena.frame_end
    fps = escena.render.fps / escena.render.fps_base
    duracion = max(1, fin - inicio)
    control = partes["raiz"]
    altura, giro = raiz.get("flotar", 0), radians(raiz.get("giro", 0))
    pistas = {p["parte"]: p for p in receta["pistas"]} if receta else {}
    ciclos = max(1, round(duracion/(fps*receta["duracion_ciclo"]))) if receta and receta["bucle"] else 1
    # Cinco poses no equidistantes. La curva frena al cambiar de dirección.
    perfil = ((0., 0.), (.18, -.19), (.46, 1.), (.75, -.105), (1., 0.))
    activos = {control, *(partes[k] for k in pistas)}
    try:
        for nombre, obj in partes.items():
            pista = pistas.get(nombre)
            if not pista and obj != control:
                continue
            retraso = (pista["desfase"] if pista else 0) * duracion / ciclos
            periodo = (duracion - retraso) / ciclos
            if pista or giro:
                claves = [(inicio, 0.)]
                if pista:
                    for n in range(ciclos):
                        for fase, peso in perfil:
                            claves.append((inicio + retraso + (n + fase)*periodo, peso))
                else:
                    claves.append((fin, 0.))
                for f, peso in claves:
                    xyz = [radians(a)*peso for a in pista["grados"]] if pista else [0., 0., 0.]
                    if obj == control:
                        xyz[2] += giro * (f - inicio) / fps
                    obj.rotation_euler = xyz
                    obj.keyframe_insert(data_path="rotation_euler", frame=f)
        if altura:
            pulsos = max(1, round(duracion/(1.7*fps)))
            for i in range(4*pulsos + 1):
                control.location.z = altura * (1 - .24*cos(i*pi/2))
                control.keyframe_insert(data_path="location", index=2, frame=inicio + duracion*i/(4*pulsos))
        suavizar_curvas(activos, inicio, fin)
    except Exception:
        # Son objetos recién creados y exclusivos del modelo.
        for obj in activos:
            obj.animation_data_clear()
            obj.rotation_euler = (0, 0, 0)
        control.location.z = 0
        raise


def _ritmo(t, rampa, fuerte):
    """Pequeño contramovimiento y amortiguación antes de fijar la pose."""
    u = t / max(.001, rampa)
    if not fuerte or rampa < 5:
        return _suave(u)
    if u < .22:
        return -.055*_suave(u/.22)
    if u < .8:
        return -.055 + 1.095*_suave((u-.22)/.58)
    return 1 + .04*(1-_suave((u-.8)/.2))


def _secundario(frame, fps, semilla):
    """Tiempo global para que la respiración no se reinicie al cambiar de gesto."""
    t = frame / fps
    aire = tau*t/3.15 + semilla
    balance = tau*t/4.7 + 1.7*semilla
    return ((1.15*sin(aire), .58*sin(balance), .5*cos(balance)),
            (-.68*sin(aire-.25), 1.3*sin(balance-.31), 1.65*sin(1.47*balance)),
            (2.1*sin(aire-.4), 1.2*cos(balance), .45*sin(balance)),
            (-1.9*sin(aire-.62), -1.05*cos(balance-.2), .48*cos(balance)),
            (0, 0, 0), (0, 0, 0)), .012*sin(aire-.18)


def _semilla(root):
    return sum((i+1)*ord(c) for i, c in enumerate(root.name)) % 97 * tau/97


def refinar_accion_clasica(partes, inicio, fin, fps, fuerte=False):
    """Recomponer los gestos antiguos de render_blender sin tocar su ruta ni sus apoyos."""
    semilla = _semilla(partes["root"])
    for i, retraso in enumerate((0, 2, 3, 4)):
        obj = partes.get(_PIEZAS[i])
        if obj is None:
            continue
        curvas = {c.array_index: c for c in curvas_objeto(obj) if c.data_path == "rotation_euler"}
        previa = [c.evaluate(inicio-1) if c and c.range()[0] < inicio else 0
                  for c in (curvas.get(e) for e in range(3))]
        muestras = []
        for f in range(inicio, fin+1):
            t = f-inicio
            origen = max(inicio, f-retraso*_suave((fin-f)/6))
            vida, _ = _secundario(f, fps, semilla)
            peso = _ritmo(t-retraso, min(8, (fin-inicio)*.35), fuerte)
            muestras.append(tuple(previa[e]*(1-peso) + (curvas[e].evaluate(origen)*peso if e in curvas else 0)
                                  + radians(vida[i][e])*_suave(t/5) for e in range(3)))
        for f, rot in enumerate(muestras, inicio):
            obj.rotation_euler = rot
            obj.keyframe_insert(data_path="rotation_euler", frame=f)
    raiz = partes["root"]
    suavizar_curvas([raiz, *raiz.children_recursive], inicio, fin)


def _verificar_curvas(piezas, inicio, fin):
    """Comprobar las claves antes de publicar una receta en la caché."""
    for obj in piezas:
        ejes = set()
        for curva in curvas_objeto(obj):
            if curva.data_path != "rotation_euler":
                continue
            claves = [p for p in curva.keyframe_points if inicio <= p.co.x <= fin]
            if len(claves) != fin - inicio + 1:
                raise RuntimeError(f"Claves incompletas en {obj.name}, eje {curva.array_index}")
            ejes.add(curva.array_index)
        if ejes != {0, 1, 2}:
            raise RuntimeError(f"Faltan curvas de rotación en {obj.name}")


def _pose(nombre, fase, bucle):
    """Ángulos XYZ en grados. X negativa adelanta extremidades, Y abre
    lateralmente y Z dirige el gesto. Piernas relativas al suelo salvo caídas.
    """
    s, c = sin(tau*fase), cos(tau*fase)
    pulso = (1 - c)/2
    doble = sin(2*tau*fase)
    torso = cabeza = izq = der = pi = pd = (0, 0, 0)
    vuelo = hombros = 0.

    if nombre == "caminar_de_lado":
        # El torso arrastra cabeza y caderas. Las piernas se expresan en
        # coordenadas de la raíz antes de compensar el giro del torso.
        torso = (0, 3*s, 90)
        cabeza = (2*doble, 0, -4*s)
        pi, pd = (0, 10+9*s, 90), (0, -10-9*s, 90)
        izq, der = (8*s, 13, 0), (-8*s, -13, 0)
    elif nombre == "caminar_hacia_atras":
        return _pose("caminar", 1-fase, bucle)
    elif nombre == "caminar_agachado":
        torso, cabeza = (36, 4*c, 5*s), (-27, 0, -5*s)
        pi, pd = (-44-14*s, 9, 0), (-44+14*s, -9, 0)
        izq, der = (-65+20*s, 12, 0), (-65-20*s, -12, 0)
    elif nombre == "correr_en_panico":
        torso, cabeza = (16, 5*c, 8*s), (-24, 0, -9*s)
        pi, pd = (-55*s, 0, 0), (55*s, 0, 0)
        izq, der = (-164+15*s, -27+16*c, 0), (-164-15*s, 27+16*c, 0)
        vuelo = .12*s*s
    elif nombre in _PASO:
        amplitud, balanceo, inclinacion = {
            "caminar": (26, 22, 4), "correr": (45, 54, 14),
            "correr_panico": (51, 60, 17), "retroceder_miedo": (-20, 12, -9),
            "espiar_sigilo": (17, 18, 24),
        }[nombre]
        paso = amplitud*s
        torso = (inclinacion, 2*c, 5*s)
        cabeza = (-.6*inclinacion + 2*doble, 0, -4*s)
        pi, pd = (-paso, 0, 0), (paso, 0, 0)
        izq, der = (balanceo*s, 5, 0), (-balanceo*s, -5, 0)
        if nombre == "correr_panico":
            izq, der = (-150+28*s, -26, 0), (-150-28*s, 26, 0)
            cabeza = (-23, 5*s, 22*c)
        elif nombre == "retroceder_miedo":
            izq, der = (-86+6*c, 0, 12), (-86-6*c, 0, -12)
            cabeza = (7, 0, 12*s)
        elif nombre == "espiar_sigilo":
            cabeza = (-15, 6, 32*c)
            izq, der = (-64+18*s, 0, 10), (-64-18*s, 0, -10)
    elif nombre == "saltar_en_un_pie":
        torso, cabeza = (8, -9+3*s, 0), (-5, 6, 0)
        pi, pd = (-12*c, 0, 0), (60+10*s, -12, 0)
        izq, der = (-22+37*s, 40, 0), (-22-37*s, -40, 0)
        vuelo = .24*pulso
    elif nombre == "celebrar_saltando":
        torso, cabeza = (10-18*pulso, 0, 0), (-8, 0, 0)
        pi, pd = (-21*c, 20*pulso, 0), (-21*c, -20*pulso, 0)
        izq, der = (-148-21*pulso, -28, 0), (-148-21*pulso, 28, 0)
        vuelo = .65*pulso
    elif nombre in ("saltar", "saltar_alegria", "susto_salto"):
        u = max(0., min(1., (fase-.2)/.6))
        arco = 4*u*(1-u)
        flex = sin(tau*2.5*min(fase, 1-fase))**2 if not 0 < u < 1 else 0
        altura, brazo, apertura = {
            "saltar": (.54, 88, 8), "saltar_alegria": (.76, 158, 32),
            "susto_salto": (.32, 113, 19),
        }[nombre]
        vuelo = altura*arco
        torso = (26*flex - (17 if nombre == "susto_salto" else 4)*arco, 0, 0)
        cabeza = (-12*arco, 0, 0)
        pi, pd = (-38*flex, apertura*arco, 0), (-38*flex, -apertura*arco, 0)
        izq, der = (32*flex-brazo*arco, -20*arco, 0), (32*flex-brazo*arco, 20*arco, 0)
    elif nombre in _CAIDAS:
        frente = nombre == "caer_suelo"
        giro = _suave((fase-.12)/(.42 if frente else .26))
        if bucle:
            giro *= 1-_suave((fase-.76)/.24)
        torso = ((90 if frente else -90)*giro, 0 if frente else 12*s*(1-giro), 0)
        cabeza = (0, 0, 65*giro)
        izq, der = (0, (156 if frente else 47)*giro, 0), (0, -(156 if frente else 47)*giro, 0)
        pi = pd = (torso[0], 0, 0)
    elif nombre == "hablar_normal":
        cabeza, torso = (5*doble, 2*c, 6*s), (3, 0, 4*s)
        izq, der = (-32+24*s, 8, 8), (-32-24*s, -8, -8)
    elif nombre == "hablar_alterado":
        torso, cabeza = (7+9*pulso, 0, 8*s), (9*doble, 0, -12*s)
        izq, der = (-75+33*s, 12, -18), (-75-33*s, -12, 18)
    elif nombre == "senalar_frente":
        der, cabeza = (-92+3*s, 0, -9), (3, 0, 6)
    elif nombre == "senalar_arriba":
        der, cabeza = (-163+4*s, 18, 0), (-30, 0, 15)
    elif nombre == "saludar":
        der, cabeza = (-166, 25+23*s, 0), (2, -6, 4*s)
    elif nombre == "negar_cabeza":
        cabeza = (3, 2*c, 32*s)
    elif nombre == "asentir":
        cabeza = (6+15*s, 0, 0)
    elif nombre == "encogerse_hombros":
        hombros = .095*pulso
        izq, der = (-28, 54*pulso, 0), (-28, -54*pulso, 0)
        cabeza = (9*pulso, 8*s, 0)
    elif nombre == "pensar_barbilla":
        der, cabeza = (-100, 0, -48), (9+4*s, 8, 10)
        izq = (-34, 0, 27)
    elif nombre == "rascarse_cabeza":
        cabeza, der = (5, 9, 0), (-166+6*s, -13+2*c, -12)
    elif nombre == "taparse_ojos":
        izq, der = (-122, 0, 39), (-122, 0, -39)
        hombros = .025
    elif nombre == "aplaudir":
        cierre = 8+32*min(1., 1.15*pulso)
        izq, der = (-88, 0, cierre), (-88, 0, -cierre)
        cabeza = (5*pulso, 0, 0)
    elif nombre == "reverencia":
        arco = _suave(min(fase, 1-fase)/.38)
        torso, cabeza = (73*arco, 0, 0), (12*arco, 0, 0)
        izq, der = (-55*arco, 8, 0), (-55*arco, -8, 0)
    elif nombre == "mirar_atras_asustado":
        giro = _suave((fase-.06)/.19)*(1-_suave((fase-.65)/.35))
        salto = max(0., 1-((fase-.22)/.16)**2)
        torso, cabeza = (-12*salto, 0, 84*giro), (-6*giro, 0, 76*giro)
        izq, der = (-88*giro, 18*giro, 0), (-68*giro, -18*giro, 0)
        vuelo = .22*salto
    elif nombre == "congelarse":
        izq, der = (0, 6, 0), (0, -6, 0)
    elif nombre == "llamar_mano":
        der, cabeza = (-92-49*pulso, 0, -17), (9*pulso, 0, 6)
    elif nombre == "celebrar_brazos_arriba":
        izq, der = (-158, -35+19*s, 0), (-158, 35-19*s, 0)
        torso, cabeza = (-6, 8*s, 0), (-10, 0, 0)
    elif nombre == "temblar_miedo":
        torso, cabeza = (11, 3*s, 3*c), (-8, -5*s, -5*c)
        izq, der = (-96+5*s, 0, 29), (-96-5*s, 0, -29)
    elif nombre == "taparse_cara":
        izq, der = (-120+2*s, 0, 42), (-120-2*s, 0, -42)
        cabeza = (9, 0, 0)
    elif nombre == "enfadarse_puno":
        torso, cabeza = (11, 0, 6*s), (6, 0, -6*s)
        der, izq = (-126+27*s, 0, -17), (12, 16, 0)
    elif nombre == "reirse_fuerte":
        torso, cabeza = (4+13*s, 4*c, 0), (-20+7*doble, 0, 0)
        izq, der = (-48, 0, 34), (-48, 0, -34)
    elif nombre == "mirar_lados":
        cabeza = (0, 0, 58*sin(1.55*s))
        torso = (0, 0, 11*s)
    # idle_respirar usa únicamente la capa continua, independiente de la duración.
    elif nombre == "sentado_esperar":
        pi = pd = (-90, 0, 0)
        torso, cabeza = (-6+3*s, 0, 0), (7, 0, 15*s)
        izq, der = (-16, 9, 0), (-16, -9, 0)
    elif nombre == "agacharse_esconderse":
        pi, pd = (-64, 13, 0), (-64, -13, 0)
        torso, cabeza = (42, 0, 0), (-19, 0, 16*s)
        izq, der = (-123, 0, 28), (-123, 0, -28)
    return (torso, cabeza, izq, der, pi, pd), vuelo, hombros

def hush_hush_hush(brazos, frames, fps, intensidad=1.0):
    """Un solo gesto, con cambios de fase en el primer frame de cada tercio."""
    tercio = duracion_efecto(HUSH) / 3
    for frame in frames:
        segundos = (frame - frames.start) / fps
        angulo = 0.0
        if segundos < tercio or 2 * tercio <= segundos < 3 * tercio:
            local = segundos if segundos < tercio else segundos - 2 * tercio
            angulo = radians(-75 * (1 - cos(tau * 3 * local / tercio))) * intensidad
        for brazo in brazos:
            brazo.rotation_euler = (angulo, 0, 0)
            brazo.keyframe_insert(data_path="rotation_euler", frame=frame)


def _apoyo(piezas, grafo, incluir_raiz=False):
    # Vértices con bisel evaluado. La cabeza, el pelo y los brazos también
    # pueden tocar el suelo durante una caída. Coordenadas relativas a la raíz.
    from mathutils import Matrix
    torso = piezas[0]
    objetos = [torso, *torso.children_recursive]
    vertices = {}
    for obj in objetos:
        if obj.type == "MESH" and not obj.hide_render:
            mesh = obj.evaluated_get(grafo).data
            vertices[obj] = [v.co.copy() for v in mesh.vertices]

    def altura():
        raiz = torso.parent
        matrices = {raiz: raiz.matrix_basis.copy() if incluir_raiz else Matrix.Identity(4)}
        def matriz(obj):
            if obj not in matrices:
                matrices[obj] = matriz(obj.parent) @ obj.matrix_parent_inverse @ obj.matrix_basis
            return matrices[obj]

        minimo = 0.
        for obj, puntos in vertices.items():
            fila = matriz(obj)[2].copy()
            eje = fila.xyz
            minimo = min(minimo, fila.w + min(map(eje.dot, puntos), default=0.))
        return -minimo
    return altura


def _paso_pino(fase, longitud, zancada):
    """En apoyo compensa el avance de la raíz. En el retorno despega y adelanta."""
    t = fase % 1
    retorno = max(0., 2*t-1)
    desplazamiento = zancada * (t - .25 - _suave(retorno))
    return asin(desplazamiento / longitud), sin(pi*retorno)**2


def _animar_pino(root, cuerpo, apoyos, piernas, frames, ciclos, paso, fuerza, *,
                 en_sitio=False, cabeza=None, cola=None):
    """Invierte sobre Y para mantener el frente -Y. El perro pivota sobre X."""
    import bpy

    perro = cola is not None
    origen = root.location.copy()
    rumbo = root.rotation_euler.z
    previo = not perro and any(c.range()[0] < frames.start for c in curvas_objeto(cuerpo))
    inicial = {o: tuple(o.rotation_euler) for o in (root, cuerpo, *apoyos, *piernas)}
    escalas_ini = [o.scale.z for o in apoyos]
    rampa = max(1, min(len(frames)*.45, bpy.context.scene.render.fps*.62))
    root.rotation_euler = (0, 0 if perro else pi, rumbo)
    altura = _apoyo([cuerpo], bpy.context.evaluated_depsgraph_get(), incluir_raiz=True)
    inclinacion = radians(64) if perro else 0
    cuerpo.rotation_euler = (inclinacion, 0, 0)
    if perro:
        cabeza.rotation_euler = (-inclinacion, 0, 0)
    else:
        # Dejar espacio bajo el pelo y los sombreros incluso al cambiar de mano.
        root.location.z = 0
        # Medir la cabeza con los brazos a los lados, sin incluir su extensión.
        for brazo in apoyos:
            brazo.rotation_euler = (0, 0, 0)
        alcance = altura()/root.scale.z - cuerpo.location.z - apoyos[0].location.z
        for brazo in apoyos:
            if previo:
                brazo.keyframe_insert(data_path="scale", index=2, frame=frames.start-1)
            brazo.scale.z = max(1., (alcance + .06)/.70)

    escalas = [obj.scale.z for obj in apoyos]
    longitud = .36 if perro else .70  # Del pivote a la zarpa o a la mano.
    for f in frames:
        fase = ciclos*(f-frames.start)/max(1, len(frames)-1)
        onda = sin(tau*(fase-3*ciclos/max(1, len(frames)-1)))*fuerza
        balance = onda*(1 if paso else .35)
        peso = _suave((f-frames.start)/rampa) if previo else 1.

        def inclinar(obj, destino):
            obj.rotation_euler = tuple(a+(b-a)*peso for a, b in zip(inicial[obj], destino))
            obj.keyframe_insert(data_path="rotation_euler", frame=f)

        inclinar(root, (0, 0 if perro else pi, rumbo))
        inclinar(cuerpo, (inclinacion, radians(1.7)*balance, 0))
        if perro:
            cola.rotation_euler = (radians(-42), radians(9)*onda, 0)
            cola.keyframe_insert(data_path="rotation_euler", frame=f)
        for i, (apoyo, pierna, escala) in enumerate(zip(apoyos, piernas, escalas)):
            angulo, levantar = _paso_pino(fase+i*.5, longitud*escala, paso)
            inclinar(apoyo, (angulo-inclinacion, 0 if perro else pi, 0))
            meta = escala*(1 - .13*levantar if paso else 1)
            apoyo.scale.z = escalas_ini[i] + (meta-escalas_ini[i])*peso
            apoyo.keyframe_insert(data_path="scale", index=2, frame=f)
            signo = 1 if i else -1
            inclinar(pierna, (radians((72 if perro else 0) + signo*10*onda),
                               radians(signo*7 + 6*balance), 0))
        avance = 0 if en_sitio else fase*paso*root.scale.y
        lateral = (.023 if perro else .065)*balance*root.scale.x if paso and not en_sitio else 0
        root.location = (origen.x + avance*sin(rumbo) + lateral*cos(rumbo),
                         origen.y - avance*cos(rumbo) + lateral*sin(rumbo), 0)
        root.location.z = altura()
        root.keyframe_insert(data_path="location", frame=f)
        if perro:
            cabeza.keyframe_insert(data_path="rotation_euler", frame=f)
    suavizar_curvas([root, *root.children_recursive], frames.start, frames.stop-1)


def animar_pino_perro(partes, nombre, inicio, fin, fps):
    frames = _rango(inicio, fin)
    andar = nombre == "andar_haciendo_el_pino_perro"
    ciclos = max(1, round((fin-inicio)/(fps*(.8 if andar else 1.6))))
    _animar_pino(partes["root"], partes["cuerpo"],
                 (partes["pata_del_izq"], partes["pata_del_der"]),
                 (partes["pata_tras_izq"], partes["pata_tras_der"]),
                 frames, ciclos, .36 if andar else 0, 1.,
                 cabeza=partes["cabeza"], cola=partes["cola"])


def aplicar_animacion(personaje, nombre_animacion, frame_inicio=1, frame_fin=60,
                      intensidad=1.0, bucle=None, personajes_escena=None, en_sitio=False, destino_xy=None,
                      *, receta=None):
    """Crea claves absolutas por frame para el diccionario del adulto o un Empty.

    bucle repite el gesto según los fps sin reiniciar el desplazamiento.
    Sin bucle las caídas terminan en el suelo. El desmayo no se repite por defecto.
    La intensidad se limita a 1.25 para proteger los pivotes y a 1 para recetas.
    """
    import bpy
    from mathutils import Euler

    nombre_animacion = normalizar_animacion(nombre_animacion)
    if receta is not None:
        from .generador_animaciones import compilar_ciclo, LIMITES
        ciclo = compilar_ciclo(receta)
        if nombre_animacion in _CATALOGO:
            raise ValueError("Una receta no puede sustituir una animación integrada")
        bucle = receta.get("bucle", True)
        if not receta["es_desplazamiento"] or en_sitio:
            destino_xy = None
    elif nombre_animacion not in _CATALOGO:
        raise ValueError(f"Animación desconocida: {nombre_animacion}")
    if not isfinite(intensidad) or intensidad < 0:
        raise ValueError("intensidad debe ser finita y no negativa")
    fuerza = min(1.0 if receta is not None else 1.25, intensidad)
    frames = _rango(frame_inicio, frame_fin)
    root = _raiz(personaje)
    partes = {o.get("parte"): o for o in root.children_recursive}
    partes["root"] = root
    piezas = [partes[k] for k in _PIEZAS]
    torso = piezas[0]
    escena = bpy.context.scene
    cursor = escena.frame_current, escena.frame_subframe
    duracion = max(1, frame_fin-frame_inicio)
    fps = escena.render.fps / escena.render.fps_base
    if nombre_animacion == HUSH:
        hush_hush_hush(piezas[2:4], frames, fps, fuerza)
        refinar_accion_clasica(partes, frame_inicio, frame_fin, fps)
        escena.frame_set(cursor[0], subframe=cursor[1])
        if personajes_escena is not None:
            resolver_colisiones_personajes([root, *personajes_escena], frame_inicio, frame_fin)
        return
    if nombre_animacion in _PASO or nombre_animacion == "andar_haciendo_el_pino":
        bucle = True
    if bucle is None:
        bucle = nombre_animacion != "desmayarse"
    periodo = receta["duracion_ciclo"]*fps if receta is not None else _CATALOGO[nombre_animacion][0]*fps/24
    ciclos = max(1, round(duracion/periodo)) if bucle else 1
    rampa = min(duracion*.22, fps*.2)
    caida = nombre_animacion in _CAIDAS
    locomocion = nombre_animacion in _PASO or (receta is not None and receta["es_desplazamiento"])
    fuerte = nombre_animacion.startswith(("saltar", "susto", "celebrar", "enfadarse", "senalar",
                                          "saludar", "hablar_alterado")) or receta is not None
    congelado = nombre_animacion == "congelarse"
    # Los dos pies comparten reloj, al igual que las manos al aplaudir.
    # En carreras rápidas limitar el retardo para conservar el contrabalanceo.
    retrasos = (0, 2, 3, 3 if nombre_animacion == "aplaudir" else 4, 2, 2)
    if locomocion:
        retrasos = (2, 4, 3, 3, 0, 0)
    elif caida:
        retrasos = (0, 2, 3, 4, 0, 0)
    if receta and receta.get("desfases"):
        retrasos = [receta["desfases"].get(k, d/fps)*fps for k, d in zip(_PIEZAS, retrasos)]
    retrasos = [min(d, duracion*.12, duracion/ciclos*.18) for d in retrasos]
    ultimo = max(retrasos)
    semilla = _semilla(root)
    try:
        escena.frame_set(frame_inicio)
        orientacion_inicial = root.rotation_euler.z
        anterior = any(c.range()[0] < frame_inicio for c in curvas_objeto(torso))
        recorrido = None
        if destino_xy is not None:
            dx, dy = destino_xy[0]-root.location.x, destino_xy[1]-root.location.y
            recorrido = hypot(dx, dy)
            # La marcha atrás conserva el frente opuesto al sentido de avance.
            if _PASO.get(nombre_animacion, 1) < 0:
                recorrido = -recorrido
                dx, dy = -dx, -dy
            if recorrido:
                root.rotation_euler.z = atan2(dx, -dy)
            en_sitio = False
        if nombre_animacion in ("hacer_el_pino", "andar_haciendo_el_pino"):
            paso = .8*fuerza if nombre_animacion == "andar_haciendo_el_pino" else 0
            if paso and recorrido is not None:
                paso = recorrido / (ciclos * root.scale.y)
            _animar_pino(root, torso, piezas[2:4], piezas[4:], frames, ciclos,
                         paso, fuerza, en_sitio=en_sitio)
            if personajes_escena is not None:
                resolver_colisiones_personajes([root, *personajes_escena], frame_inicio, frame_fin)
            return
        origen = root.location.copy()
        rumbo = root.rotation_euler.z
        avance = 0 if en_sitio else _PASO.get(nombre_animacion, 0)*root.scale.x*fuerza*ciclos
        if receta is not None and not en_sitio:
            avance = distancia_animacion(nombre_animacion, duracion, fps, root.scale.x, receta)
        if recorrido is not None:
            avance = recorrido
        inicial = [p.rotation_euler.copy() for p in piezas]
        if anterior:
            rumbo = orientacion_inicial + (rumbo-orientacion_inicial+pi) % tau - pi
            if receta is None:
                for i in (4, 5):
                    inicial[i] = (inicial[0].to_matrix() @ inicial[i].to_matrix()).to_euler('XYZ')
        hombros_ini = [p.location.z-.72 for p in piezas[2:4]]
        altura = _apoyo(piezas, bpy.context.evaluated_depsgraph_get())
        invertido = root.rotation_euler.y if anterior else 0.
        mezcla = min(fps*(.62 if invertido else .38), duracion*.45)
        if invertido:
            apoyo_mundial = _apoyo(piezas, bpy.context.evaluated_depsgraph_get(), incluir_raiz=True)
            escalas_ini = [o.scale.z for o in piezas[2:4]]
        for f in frames:
            t = f-frame_inicio
            u = t/duracion
            fases = [((t-d)*ciclos/duracion) % 1 if bucle else max(0, (t-d)/(duracion-d))
                     for d in retrasos]
            if receta is not None:
                angulos, vuelo, hombros = ciclo(fases)
            else:
                poses = {fase: _pose(nombre_animacion, fase, bucle) for fase in set(fases)}
                angulos = [poses[fase][0][i] for i, fase in enumerate(fases)]
                _, vuelo, hombros = poses[fases[0]]
            vida, respiracion = _secundario(f, fps, semilla)
            actividad = 0 if congelado or caida else fuerza * (.45 if locomocion else 1.)
            if anterior:
                actividad *= _suave(t/mezcla)
            pesos = []
            objetivo = []
            # Limitar los giros de contacto para no sobrepasar el suelo
            # ni cruzar los brazos en los gestos cerrados.
            amplitud = min(fuerza, 1.) if caida or nombre_animacion in (
                "sentado_esperar", "aplaudir", "taparse_cara", "pensar_barbilla",
                "taparse_ojos", "rascarse_cabeza", "mirar_atras_asustado"
            ) else fuerza
            for i, (antes, xyz, d) in enumerate(zip(inicial, angulos, retrasos)):
                rebote = fuerte and not locomocion and not invertido
                entrada = _ritmo(t-d, mezcla, rebote)
                salida = 1 if caida and not bucle else _ritmo(duracion-t-(ultimo-d), mezcla*.8, rebote)
                if congelado:
                    entrada, salida = (entrada if anterior else 1), 1
                peso = entrada*salida
                pesos.append(peso)
                giro = [b*amplitud*peso + micro*actividad for b, micro in zip(xyz, vida[i])]
                if receta is not None:
                    giro = [max(lo, min(hi, valor)) for valor, (lo, hi) in zip(giro, LIMITES[_PIEZAS[i]])]
                objetivo.append(Euler(tuple((1-entrada)*a + radians(b) for a, b in zip(antes, giro))))
            # Las recetas ya expresan las piernas en el espacio local de la cadera.
            if receta is None:
                inversa = objetivo[0].to_matrix().transposed()
                for i in (4, 5):
                    objetivo[i] = (inversa @ objetivo[i].to_matrix()).to_euler('XYZ')
            for obj, pose in zip(piezas, objetivo):
                obj.rotation_euler = pose
                obj.keyframe_insert(data_path="rotation_euler", frame=f)
            for brazo, dz, peso in zip(piezas[2:4], hombros_ini, pesos[2:4]):
                brazo.location.z = (.72 + dz*(1-_suave(t/mezcla)) + hombros*peso*fuerza
                                    + respiracion*actividad)
                brazo.keyframe_insert(data_path="location", index=2, frame=f)
            torso.location.z = 0
            torso.location.z = altura() + vuelo*max(0., min(1., pesos[0]))*fuerza
            torso.keyframe_insert(data_path="location", index=2, frame=f)
            # Velocidad constante en el centro y aceleración suave en los extremos.
            a = rampa/duracion
            progreso = (u*u/(2*a) if u < a else
                        1-a-(1-u)**2/(2*a) if u > 1-a else u-a/2)
            d = avance*progreso/(1-a)
            root.location = (origen.x + d*sin(rumbo), origen.y - d*cos(rumbo), 0)
            giro = orientacion_inicial + (rumbo-orientacion_inicial)*_suave(t/mezcla) if anterior else rumbo
            root.rotation_euler = (0, invertido*(1-_suave(t/mezcla)), giro)
            if invertido:
                for brazo, escala in zip(piezas[2:4], escalas_ini):
                    brazo.scale.z = escala + (1-escala)*_suave(t/mezcla)
                    brazo.keyframe_insert(data_path="scale", index=2, frame=f)
                root.location.z = apoyo_mundial()
            root.keyframe_insert(data_path="location", frame=f)
            root.keyframe_insert(data_path="rotation_euler", frame=f)
        suavizar_curvas([root, *piezas], frame_inicio, frame_fin)
        if receta is not None:
            _verificar_curvas(piezas, frame_inicio, frame_fin)
        if personajes_escena is not None:
            resolver_colisiones_personajes([root, *personajes_escena], frame_inicio, frame_fin)
    finally:
        escena.frame_set(cursor[0], subframe=cursor[1])

def _radio(root, mallas):
    """Disco centrado en los pies que contiene las cajas de la pose mundial."""
    from mathutils import Vector

    centro = root.matrix_world.translation
    radio = 0.
    for obj in mallas:
        if obj.hide_render:
            continue
        matriz = obj.matrix_world
        for esquina in obj.bound_box:
            p = matriz @ Vector(esquina)
            radio = max(radio, hypot(p.x-centro.x, p.y-centro.y))
    return radio


def _separar(pos, limites, anterior, fijos=()):
    """Proyección simétrica iterativa. En cruces, conservar un plano de
    separación común entre muestras para que no intercambien lados de golpe.
    """
    from mathutils import Vector

    for _ in range(max(80, 12*len(pos)**2)):
        error = 0.
        for (i, j), minimo in limites.items():
            delta = pos[j] - pos[i]
            eje = delta
            if anterior is not None:
                previo = anterior[j] - anterior[i]
                cambio = delta - previo
                if cambio.length_squared > 1e-12:
                    t = max(0., min(1., -previo.dot(cambio)/cambio.length_squared))
                    eje = previo + t*cambio
                    # Cuando el destino coincide exactamente con el otro
                    # centro, incluso t=1 necesita el sentido anterior.
                    if eje.length < 1e-6 or (eje.length < minimo-1e-6 and t < 1):
                        eje = previo
            normal = eje.normalized() if eje.length > 1e-7 else Vector((1., 0.))
            falta = minimo - delta.dot(normal)
            if falta > 1e-6:
                ajuste = normal*((falta+1e-5)/(1 if i in fijos or j in fijos else 2))
                if i not in fijos:
                    pos[i] -= ajuste
                if j not in fijos:
                    pos[j] += ajuste
                error = max(error, falta)
        if error < 1e-5:
            return
    if any((pos[j]-pos[i]).length < m-1e-5 for (i, j), m in limites.items()):
        raise RuntimeError("No se pudo separar el grupo en el plano XY")


def resolver_colisiones_personajes(personajes, frame_inicio=1, frame_fin=None,
                                   distancia_minima=None, margen_brazos=0.25, fijos=()):
    """Separa raíces en XY. Por defecto suma los radios animados y el margen
    mundial. Una distancia explícita reemplaza ese cálculo. Conserva la Z
    animada para no perder el apoyo del pino. Los actores
    fijos conservan su formación y solo desplazan al resto del reparto.
    """
    import bpy

    escena = bpy.context.scene
    frames = _rango(frame_inicio, escena.frame_end if frame_fin is None else frame_fin)
    if distancia_minima is not None and (not isfinite(distancia_minima) or distancia_minima <= 0):
        raise ValueError("distancia_minima debe ser positiva y finita")
    if not isfinite(margen_brazos) or margen_brazos < 0:
        raise ValueError("margen_brazos debe ser finito y no negativo")
    roots = list(dict.fromkeys(_raiz(p) for p in personajes))
    if len(roots) < 2:
        return
    anclados = {roots.index(_raiz(p)) for p in fijos}
    pares = [(i, j) for i, j in combinations(range(len(roots)), 2)
             if i not in anclados or j not in anclados]
    if not pares:
        return
    mallas = [[o for o in r.children_recursive if o.type == "MESH"] for r in roots]
    cursor = escena.frame_current, escena.frame_subframe
    originales, radios = [], []
    try:
        # Leer el tramo completo antes de insertar claves para no contaminar
        # la interpolación de las trayectorias todavía sin evaluar.
        for f in frames:
            escena.frame_set(f)
            originales.append([r.location.xy.copy() for r in roots])
            if distancia_minima is None:
                radios.append([_radio(r, grupo) for r, grupo in zip(roots, mallas)])

        limites = []
        correcciones = []
        previo = None
        for k, puntos in enumerate(originales):
            # Anticipar extensiones rápidas de brazos a ambos lados del frame.
            ventana = radios[max(0, k-2):k+3]
            dist = {(i, j): distancia_minima if distancia_minima is not None else
                    max(fila[i]+fila[j] for fila in ventana)+margen_brazos
                    for i, j in pares}
            limites.append(dist)
            pos = [p.copy() for p in puntos]
            _separar(pos, dist, previo, anclados)
            correcciones.append([q-p for p, q in zip(puntos, pos)])
            previo = pos

        # Suavizar solamente la corrección. Volver a proyectar porque el
        # filtrado temporal puede reintroducir solapes en cambios de dirección.
        previo = None
        for k, f in enumerate(frames):
            vecinos = range(max(0, k-4), min(len(frames), k+5))
            pesos = [5-abs(k-h) for h in vecinos]
            total = sum(pesos)
            pos = [p.copy() for p in originales[k]]
            for h, peso in zip(vecinos, pesos):
                for punto, ajuste in zip(pos, correcciones[h]):
                    punto += ajuste*(peso/total)
            _separar(pos, limites[k], previo, anclados)
            for root, punto in zip(roots, pos):
                for eje in (0, 1):
                    root.location[eje] = punto[eje]
                    root.keyframe_insert(data_path="location", index=eje, frame=f)
            previo = pos

        suavizar_curvas(roots, frames.start, frames.stop-1)
    finally:
        escena.frame_set(cursor[0], subframe=cursor[1])

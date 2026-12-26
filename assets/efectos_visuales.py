"""Compilador Blender de los eventos ya validados en eventos_visuales.

Se prepara la coreografía antes de medir la cámara. Solo después se hace
invisible al sujeto, para que el plano conserve el encuadre y el fondo.
"""
from collections import defaultdict
from math import cos, radians, sin, tau

import bpy
from mathutils import Euler, Vector

from .animaciones import _suave, curvas_objeto, suavizar_curvas
from .escenarios.constructores import crear_material_solido, parsear_color
from .eventos_visuales import OBJETIVO_ENTORNO, fotograma
from .props import acoplar_prop_mano, PROPS_MANO_VALIDOS


def _tramo(centro, duracion, inicio, fin):
    ancho = min(fin-inicio, max(1, duracion))
    a = max(inicio, min(fin-ancho, centro-ancho//2))
    return a, a+ancho


def tramo_evento(e, centro, inicio, fin, fps):
    """Ventana común a la animación, el obturador y los acentos de cámara."""
    tipo = e["tipo"]
    visibilidad = tipo in ("desaparecer", "aparecer")
    defecto = .38 if visibilidad else .65
    minimo = 5 if tipo == "teletransportar" else (2 if visibilidad else 1)
    ancho = max(minimo, round(fps*e.get("duracion", defecto)))
    return _tramo(centro, ancho, inicio, fin)


def _leer_vector(obj, canal, frames):
    """Primero leer toda la acción, después escribir: no realimentar la interpolación."""
    curvas = {c.array_index: c for c in curvas_objeto(obj) if c.data_path == canal}
    base = tuple(getattr(obj, canal))
    return {f: Vector(tuple(curvas[i].evaluate(f) if i in curvas else valor
                            for i, valor in enumerate(base))) for f in frames}


def _clave(obj, canal, f, valor):
    setattr(obj, canal, valor)
    obj.keyframe_insert(data_path=canal, frame=f)


def _posar(partes, lado, libro, desde, hasta, fin, fps):
    """Mezcla la intención de las manos y la mirada con la acción de base."""
    signo = 1 if lado == "der" else -1
    posturas = {"brazo_"+lado: (-61, 0, -signo*23), "cabeza": (21, -2*signo, signo*14)}
    if libro:
        posturas = {"brazo_der": (-62, 0, -28), "brazo_izq": (-62, 0, 28), "cabeza": (26, 0, 0)}
    rampa = max(1, min(round(fps*.36), (hasta-desde)//2))
    for parte, destino in posturas.items():
        obj = partes[parte]
        demora = min(3, rampa//2) if parte == "cabeza" else int(parte == "brazo_izq")
        frames = range(desde, min(fin, hasta+rampa+demora)+1)
        for f, base in _leer_vector(obj, "rotation_euler", frames).items():
            peso = _suave((f-desde-demora)/rampa)*(1-_suave((f-hasta-demora)/rampa))
            ritmo = (f-desde-demora)/fps
            pose = Vector(tuple(map(radians, destino)))
            pose.x += radians(1.6*sin(3.1*ritmo))
            if parte == "cabeza":
                pose.z += radians(5*sin(4*ritmo))
            _clave(obj, "rotation_euler", f, base.lerp(pose, peso))


def _anclar(partes, prop, lado):
    brazo = partes["brazo_"+lado]
    if prop.get("tipo_prop") in PROPS_MANO_VALIDOS:
        acoplar_prop_mano(dict(partes), prop, lado)
    else:
        prop.parent = brazo
        prop.rotation_euler = (radians(62), 0, 0)
        prop.location = Vector((0, -.164, -.59)) - prop.rotation_euler.to_matrix() @ Vector(
            (0, prop["max_local"][1]*.62, 0))
    if prop.get("abierto"):
        signo = 1 if lado == "der" else -1
        mano = Euler((radians(-62), 0, radians(-28*signo))).to_matrix()
        giro = mano.transposed() @ Euler((radians(32), 0, 0)).to_matrix()
        prop.rotation_euler = giro.to_euler()
        prop.location = Vector((0, -.164, -.59)) - giro @ Vector((.29*signo, .11, .10))


def _interaccion(partes, prop, lado, desde, hasta, inicio, fin, fps):
    """Padre directo para toda la escena, anclaje animable para recoger y soltar."""
    en_mano = prop.parent is not None
    if en_mano and prop.parent not in (partes["brazo_der"], partes["brazo_izq"]):
        raise ValueError("El objeto pertenece a otro actor")
    escena = bpy.context.scene
    escena.frame_set(inicio)
    origen = prop.matrix_world.copy()
    bajo_original = Vector(prop.get("min_local", (0, 0, 0)))
    _anclar(partes, prop, lado)
    _posar(partes, lado, prop.get("abierto"), desde, hasta, fin, fps)
    if en_mano and hasta == fin:
        return
    # El parentesco de Blender no se puede animar directamente. Copiar el
    # transform mundial de una referencia en la palma permite variar el peso.
    palma = bpy.data.objects.new("Palma_"+prop.name, None)
    escena.collection.objects.link(palma)
    palma.parent, palma.matrix_basis = prop.parent, prop.matrix_basis.copy()
    prop.parent = None
    # acoplar_prop_mano desplaza el pivote del suelo al asa o borde del objeto.
    # Conservar la posición de las mallas hasta que la mano inicie su recorrido.
    origen.translation = origen @ (bajo_original - Vector(prop.get("min_local", bajo_original)))
    prop.matrix_world = origen
    agarre = prop.constraints.new("COPY_TRANSFORMS")
    agarre.target = palma
    contacto = min(hasta, desde + max(1, round(fps*.36)))
    if not en_mano:
        _clave(agarre, "influence", desde, 0.)
    _clave(agarre, "influence", contacto if not en_mano else inicio, 1.)
    if hasta < fin:
        for canal in ("location", "rotation_euler", "scale"):
            prop.keyframe_insert(data_path=canal, frame=contacto if not en_mano else inicio)
        _clave(agarre, "influence", hasta, 1.)
        escena.frame_set(hasta)
        mundo = palma.matrix_world.copy()
        _clave(agarre, "influence", hasta+1, 0.)
        # Congelar la pose mundial al soltar. El objeto cae por su cuenta.
        prop.matrix_world = mundo
        for canal in ("rotation_euler", "scale"):
            prop.keyframe_insert(data_path=canal, frame=hasta)
        suelo = mundo.translation.copy()
        bajo = min((o.matrix_world @ Vector(v)).z for o in prop.children_recursive
                   if o.type == "MESH" for v in o.bound_box)
        suelo.z -= bajo
        impacto = min(fin, hasta+max(2, round(fps*(2*max(0., bajo)/9.81)**.5)))
        for f in range(hasta, impacto+1):
            u = (f-hasta)/(impacto-hasta)
            _clave(prop, "location", f, mundo.translation.lerp(suelo, u*u))
        if impacto+3 < fin:
            _clave(prop, "location", impacto+2, suelo+Vector((0, 0, .04)))
            _clave(prop, "location", impacto+4, suelo)
    escena.frame_set(inicio)


def _materiales(obj):
    """Copias por objeto para no colorear instancias que comparten un shader."""
    copias = {}
    for pieza in (obj, *obj.children_recursive):
        for slot in pieza.material_slots:
            mat = slot.material
            if mat is None or not mat.node_tree:
                continue
            if mat not in copias:
                copias[mat] = mat.copy()
            slot.link = 'OBJECT'
            slot.material = copias[mat]
    return [n for mat in copias.values() for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED']


def _color(nodos, e, a, b):
    color = parsear_color(e.get("color", "#FFE76D"))
    for nodo in nodos:
        if e["tipo"] == "cambiar_color":
            entrada = nodo.inputs["Base Color"]
            entrada.keyframe_insert(data_path="default_value", frame=a)
            _clave(entrada, "default_value", b, color)
        else:
            emision = nodo.inputs["Emission Color"]
            fuerza = nodo.inputs["Emission Strength"]
            previo, nivel = tuple(emision.default_value), fuerza.default_value
            for f, luz, potencia in ((a, previo, nivel), ((a+b)//2, color, 3.2), (b, previo, nivel)):
                _clave(emision, "default_value", f, luz)
                _clave(fuerza, "default_value", f, potencia)


def _destello(centro, radio, instante, inicio, fin, fps):
    """Estrellas low-poly en expansión, sin simuladores ni recursos externos."""
    a, b = _tramo(instante, round(fps*.48), inicio, fin)
    # La cámara ya está animada y evaluada en el impacto. Reservar un margen
    # lateral durante la expansión sin alejar la cámara del sujeto.
    escena = bpy.context.scene
    camara = escena.camera
    if camara and camara.data.type == "PERSP":
        local = camara.matrix_world.inverted() @ centro
        bordes = [v.x * local.z / v.z for v in camara.data.view_frame(scene=escena)]
        espacio = min(local.x-min(bordes), max(bordes)-local.x)
        if espacio > 0:
            radio = min(radio, espacio*.73)
    luz = crear_material_solido("Destello", "#FFE78A", emission_strength=4)
    for i in range(10):
        angulo = tau*i/10
        direccion = Vector((cos(angulo), .28*sin(angulo*3), sin(angulo)))
        malla = bpy.data.meshes.new("Chispa")
        puntos = [(cos(j*tau/8)*(.65 if j%2 == 0 else .19), 0,
                   sin(j*tau/8)*(1 if j%2 == 0 else .19)) for j in range(8)]
        malla.from_pydata(puntos, [], [tuple(range(8))])
        estrella = bpy.data.objects.new("Destello", malla)
        bpy.context.scene.collection.objects.link(estrella)
        malla.materials.append(luz)
        estrella.visible_shadow = False
        for f, r, escala in ((a, .18, 0.), ((a+b)//2, .8, .14 if i%2 else .09), (b, 1.24, 0.)):
            _clave(estrella, "location", f, centro+direccion*radio*r)
            _clave(estrella, "scale", f, (radio*escala,)*3)


def _movimiento(obj, eventos, inicio, fin, fps):
    frames = range(inicio, fin+1)
    posiciones = _leer_vector(obj, "location", frames)
    escalas = _leer_vector(obj, "scale", frames)
    mover = escalar = False
    nodos = None
    for centro, e in eventos:
        tipo = e["tipo"]
        a, b = tramo_evento(e, centro, inicio, fin, fps)
        if tipo in ("brillar", "cambiar_color"):
            if nodos is None:
                nodos = _materiales(obj)
            _color(nodos, e, a, b)
        elif tipo == "teletransportar":
            cambio = (a+b)//2+1
            if cambio <= fin:
                delta = Vector(e["destino"])-posiciones[cambio]
                for f in range(cambio, fin+1):
                    posiciones[f] += delta
                mover = True
        elif tipo in ("encoger", "agrandar"):
            escalar = True
            factor = e.get("factor", .48 if tipo == "encoger" else 1.55)
            for f in range(a, fin+1):
                u = (f-a)/max(1, b-a)
                avance = 1.065*_suave(u/.75) - .065*_suave((u-.75)/.25)
                escalas[f] *= 1 + (factor-1)*avance
        elif tipo in ("flotar", "caer"):
            mover = True
            if tipo == "flotar":
                delta = e.get("altura", 1.1)
            else:
                # Si el personaje aún no está en el aire, mostrar la altura de partida.
                altura = max(0., posiciones[a].z)
                delta = -altura
                if altura < .01:
                    delta = -e.get("altura", 1.1)
                    for f in frames:
                        posiciones[f].z -= delta
            for f in range(a, fin+1):
                u = (f-a)/max(1, b-a)
                posiciones[f].z += delta*_suave(u if tipo == "flotar" else u**1.65)
        elif tipo == "temblar":
            mover = True
            for f in range(a, b+1):
                t = (f-a)/fps
                amp = .055*sin(tau*.5*(f-a)/max(1, b-a))
                posiciones[f] += Vector((sin(tau*6*t), cos(tau*5*t)*.55, 0))*amp
    for f in frames:
        if mover:
            _clave(obj, "location", f, posiciones[f])
        if escalar:
            _clave(obj, "scale", f, escalas[f])


def _visibilidad(obj, eventos, inicio, fin, fps, ocultos):
    frames = range(inicio, fin+1)
    escala = _leer_vector(obj, "scale", frames)
    valores = dict.fromkeys(frames, 0. if eventos[0][1]["tipo"] == "aparecer" else 1.)
    for centro, e in eventos:
        tipo = e["tipo"]
        salto = tipo == "teletransportar"
        a, b = tramo_evento(e, centro, inicio, fin, fps)
        m = (a+b)//2
        if salto or e.get("destello"):
            for f in ((m, min(b, m+1)) if salto else (m,)):
                bpy.context.scene.frame_set(f)
                matriz = obj.matrix_world
                radio = .48 if obj.get("tipo_prop") else 1.
                _destello(matriz @ Vector((0, 0, radio)), radio*matriz.to_scale().x, f, inicio, fin, fps)
        for f in range(a, fin+1):
            if tipo == "desaparecer" or (salto and f <= m):
                u = (f-a)/max(1, (m if salto else b)-a)
                valores[f] = 1+.06*_suave(u/.22)-1.06*_suave((u-.22)/.78)
            else:
                comienzo = m+1 if salto else a
                u = (f-comienzo)/max(1, b-comienzo)
                valores[f] = 1.09*_suave(u/.72)-.09*_suave((u-.72)/.28)
    familia = [o for o in (obj, *obj.children_recursive) if not o.hide_render]
    for f, valor in valores.items():
        _clave(obj, "scale", f, escala[f]*max(0., valor))
        if valor < .00001:
            for pieza in familia:
                ocultos[pieza].add(f)


def _animar_entorno(eventos, centro_destello, inicio, fin, fps):
    """Anima cambios de luz/ambiente, destellos (flash) y sacudidas sobre el entorno de la escena."""
    escena = bpy.context.scene
    luces = [o.data for o in escena.objects if o.type == "LIGHT" and o.data is not None]
    nodo_bg = None
    nodos_rampa = []
    if escena.world and escena.world.node_tree:
        for nodo in escena.world.node_tree.nodes:
            if nodo.type == "BACKGROUND":
                nodo_bg = nodo
            elif nodo.type == "VALTORGB":
                nodos_rampa.append(nodo)

    for centro, e in eventos:
        tipo = e["tipo"]
        a, b = tramo_evento(e, centro, inicio, fin, fps)
        m = (a + b) // 2
        if tipo == "cambiar_color":
            rgba = parsear_color(e.get("color", "#7C3AED"))
            rgb = (rgba[0], rgba[1], rgba[2])
            luminancia = 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]
            factor_energia = 0.42 if luminancia < 0.08 else 1.0
            for luz in luces:
                col_ini = tuple(luz.color)
                en_ini = float(luz.energy)
                _clave(luz, "color", a, col_ini)
                _clave(luz, "color", b, tuple(0.35 * c0 + 0.65 * c1 for c0, c1 in zip(col_ini, rgb)))
                if factor_energia < 1.0:
                    _clave(luz, "energy", a, en_ini)
                    _clave(luz, "energy", b, en_ini * factor_energia)
            if nodo_bg is not None:
                fuerza_bg = nodo_bg.inputs["Strength"]
                st_ini = float(fuerza_bg.default_value)
                if factor_energia < 1.0:
                    _clave(fuerza_bg, "default_value", a, st_ini)
                    _clave(fuerza_bg, "default_value", b, st_ini * 0.48)
                if not nodos_rampa:
                    col_bg = nodo_bg.inputs["Color"]
                    prev_bg = tuple(col_bg.default_value)
                    _clave(col_bg, "default_value", a, prev_bg)
                    _clave(col_bg, "default_value", b, rgba)
            for rampa in nodos_rampa:
                for elem in rampa.color_ramp.elements:
                    try:
                        prev_el = tuple(elem.color)
                        mezcla = tuple(0.30 * c0 + 0.70 * c1 for c0, c1 in zip(prev_el[:3], rgb)) + (1.0,)
                        _clave(elem, "color", a, prev_el)
                        _clave(elem, "color", b, mezcla)
                    except Exception:
                        pass
        elif tipo == "brillar":
            rgba = parsear_color(e.get("color", "#FFE76D"))
            rgb = (rgba[0], rgba[1], rgba[2])
            for luz in luces:
                col_ini = tuple(luz.color)
                en_ini = float(luz.energy)
                mezcla = tuple(0.45 * c0 + 0.55 * c1 for c0, c1 in zip(col_ini, rgb))
                for f, col_f, en_f in ((a, col_ini, en_ini), (m, mezcla, en_ini * 2.15), (b, col_ini, en_ini)):
                    _clave(luz, "color", f, col_f)
                    _clave(luz, "energy", f, en_f)
            if nodo_bg is not None:
                fuerza_bg = nodo_bg.inputs["Strength"]
                st_ini = float(fuerza_bg.default_value)
                for f, st_f in ((a, st_ini), (m, st_ini * 1.75), (b, st_ini)):
                    _clave(fuerza_bg, "default_value", f, st_f)
            _destello(centro_destello, 1.35, m, inicio, fin, fps)
        elif tipo == "temblar":
            for luz in luces:
                en_ini = float(luz.energy)
                for f in range(a, b + 1):
                    pulso = 1.0 + 0.24 * sin(tau * 5.0 * (f - a) / max(1.0, fps))
                    _clave(luz, "energy", f, en_ini * pulso)
            _clave_fin = b + 1 if b < fin else b
            for luz in luces:
                if _clave_fin <= fin:
                    _clave(luz, "energy", _clave_fin, float(luz.energy))


def coreografiar_eventos(cfg, objetivos, inicio, fin, fps):
    """Resolver IDs locales, animar contactos y reservar los cambios de visibilidad."""
    grupos, interacciones = defaultdict(list), defaultdict(list)
    para_ocultar = defaultdict(list)
    eventos_entorno = []
    for e in cfg.get("eventos_visuales", []):
        if e.get("objetivo") == OBJETIVO_ENTORNO:
            eventos_entorno.append((fotograma(e, cfg, inicio, fin, fps), e))
            continue
        info = objetivos.get(e["objetivo"])
        if not info:
            print("[Eventos] Objetivo ausente:", e["objetivo"])
            continue
        actor = info.get("partes")
        obj = actor["root"] if actor else info["objeto"]
        f = fotograma(e, cfg, inicio, fin, fps)
        if e["tipo"] == "interactuar_prop":
            prop = actor.get("prop_objeto") if actor else None
            if prop is None or prop.get("tipo_prop") != e["prop"]:
                prop = objetivos.get(e["prop"], {}).get("objeto")
            if prop and actor:
                interacciones[obj, prop].append((f, e, actor))
            else:
                print("[Eventos] No se encontró el prop:", e["prop"])
        else:
            if e["tipo"] in ("aparecer", "desaparecer", "teletransportar"):
                para_ocultar[obj].append((f, e))
            if e["tipo"] not in ("aparecer", "desaparecer"):
                grupos[obj].append((f, e))
    for obj, eventos in grupos.items():
        try:
            _movimiento(obj, sorted(eventos, key=lambda x: x[0]), inicio, fin, fps)
        except Exception as exc:
            print(f"[Eventos] Se conserva la acción base de {obj.name}: {exc}")
    for (obj, prop), acciones in interacciones.items():
        acciones.sort(key=lambda x: x[0])
        desde, e, actor = acciones[0]
        hasta = min(fin, desde+round(e["duracion"]*fps)) if "duracion" in e else fin
        for f, accion, _ in acciones:
            if accion.get("accion") == "soltar":
                hasta = f
                break
        if e.get("accion") == "soltar":
            desde = inicio
        elif hasta == fin:
            desde = min(desde, max(inicio, fin-round(.45*fps)))
        try:
            lado = e.get("mano", actor.get("lleva_prop_mano", "der"))
            _interaccion(actor, prop, lado, desde, hasta, inicio, fin, fps)
        except Exception as exc:
            print(f"[Eventos] Interacción omitida para {obj.name}: {exc}")
    if eventos_entorno:
        centro_env = Vector((0.0, 0.0, 1.6))
        for info in objetivos.values():
            actor = info.get("partes")
            if actor and actor.get("root") is not None:
                centro_env = actor["root"].matrix_world.translation + Vector((0.0, -0.35, 1.45))
                break
        try:
            _animar_entorno(sorted(eventos_entorno, key=lambda x: x[0]), centro_env, inicio, fin, fps)
        except Exception as exc:
            print(f"[Eventos] Efecto de entorno omitido: {exc}")
    bpy.context.scene.frame_set(inicio)
    return para_ocultar


def terminar_eventos(para_ocultar, inicio, fin, fps):
    ocultos = defaultdict(set)
    for obj, eventos in para_ocultar.items():
        try:
            _visibilidad(obj, sorted(eventos, key=lambda x: x[0]), inicio, fin, fps, ocultos)
        except Exception as exc:
            print(f"[Eventos] Visibilidad omitida para {obj.name}: {exc}")
    for pieza, frames in ocultos.items():
        for f in range(inicio, fin+1):
            if f == inicio or ((f in frames) != (f-1 in frames)):
                _clave(pieza, "hide_render", f, f in frames)
    escena = bpy.context.scene
    suavizar_curvas(escena.objects, inicio, fin)
    escena.frame_set(inicio)

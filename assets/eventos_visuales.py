"""Contrato JSON compartido por el guionista y Blender. Sin dependencias de bpy."""
import re

from .escenarios.metadatos import (
    ALIAS_ESCENARIOS,
    ESCENARIOS_CANONICOS,
    PLANTA_MODULAR,
    WAYPOINTS_POR_ESCENARIO,
    resolver_waypoint_escenario,
)
from .generador_modelos import (
    _color_por_nombre,
    clasificar_entidad_visual,
    listar_generados,
    normalizar_slug_entidad,
)
from .props import PROPS_MANO_VALIDOS, normalizar_nombre_prop
from .recetas import claves, color_hex, numero


CAMPOS = {
    "desaparecer": ("destello",), "aparecer": ("destello",),
    "teletransportar": ("destino",), "encoger": ("factor",), "agrandar": ("factor",),
    "flotar": ("altura",), "caer": ("altura",), "temblar": (),
    "brillar": ("color",), "cambiar_color": ("color",),
    "interactuar_prop": ("prop", "mano", "accion"),
}
OBJETIVO_ENTORNO = "entorno"
TIPOS_ENTORNO = ("brillar", "cambiar_color", "temblar")
MOMENTOS = {"inicio": 0., "mitad": .5, "final": 1.}
MAX_EVENTOS = 16
_CONSECUENCIAS = {
    "desapareces": "desaparecer", "apareces": "aparecer", "flotas": "flotar",
    "vuelas": "flotar", "caes": "caer", "tiemblas": "temblar", "brillas": "brillar",
    "encoges": "encoger", "agrandas": "agrandar",
}


def _nombre(valor):
    if not isinstance(valor, str) or not 1 <= len(valor.strip()) <= 96:
        raise ValueError("Nombre de objetivo o prop inválido")
    return "_".join(valor.lower().split())


def _validar(raw, escenario, actores, props, modelos):
    if not isinstance(raw, dict) or not isinstance(raw.get("tipo"), str) or raw["tipo"] not in CAMPOS:
        raise ValueError("Tipo de evento desconocido")
    tipo = raw["tipo"]
    claves(raw, ("tipo", "objetivo"), ("momento", "duracion", "palabra", *CAMPOS[tipo]))
    objetivo = _nombre(raw["objetivo"])
    es_entorno = objetivo == OBJETIVO_ENTORNO and tipo in TIPOS_ENTORNO
    if not es_entorno and objetivo not in actores and objetivo not in props:
        raise ValueError(f"Objetivo ausente: {objetivo}")
    evento = dict(raw, objetivo=objetivo)
    momento = raw.get("momento", "mitad")
    if not isinstance(momento, str) or momento not in MOMENTOS:
        numero(momento, 0, 1, "momento")
    if "palabra" in raw and (not isinstance(raw["palabra"], str) or not re.fullmatch(r"\w{1,40}", raw["palabra"])):
        raise ValueError("palabra requiere una sola palabra")
    if "duracion" in raw:
        numero(raw["duracion"], .05, 30, "duracion")
    if "destello" in raw and type(raw["destello"]) is not bool:
        raise ValueError("destello debe ser booleano")
    if "color" in raw or tipo == "cambiar_color":
        color_hex(raw.get("color"), "color")
    if "factor" in raw:
        limites = (.05, .99) if tipo == "encoger" else (1.01, 4)
        numero(raw["factor"], *limites, "factor")
    if "altura" in raw:
        numero(raw["altura"], .05, 6, "altura")
    if tipo == "teletransportar":
        destino = raw.get("destino")
        if isinstance(destino, str):
            destino = _nombre(destino)
            if destino not in WAYPOINTS_POR_ESCENARIO.get(escenario, {}):
                raise ValueError("Waypoint de destino desconocido")
        elif isinstance(destino, list) and len(destino) in (2, 3):
            for coord in destino[:2]:
                numero(coord, -100, 100, "destino")
            if len(destino) == 3:
                numero(destino[2], 0, 6, "destino.z")
        else:
            raise ValueError("Falta destino del teletransporte")
        evento["destino"] = resolver_waypoint_escenario(escenario, destino)
    if tipo == "interactuar_prop":
        if objetivo not in actores:
            raise ValueError("La interacción requiere un personaje")
        prop = _nombre(raw.get("prop"))
        prop = normalizar_nombre_prop(prop) or prop
        if raw.get("accion") == "soltar" and prop not in props:
            raise ValueError(f"No se puede soltar un objeto ausente: {prop}")
        nombre = props.get(prop, prop)
        if nombre not in PROPS_MANO_VALIDOS and nombre not in modelos:
            raise ValueError("El prop no es de mano ni tiene ficha")
        if raw.get("mano", "der") not in ("izq", "der") or raw.get("accion", "sostener") not in (
                "acercar", "sostener", "soltar"):
            raise ValueError("Mano o acción de prop inválida")
        evento["prop"] = prop
    return evento


_VERBOS_VISUALES = {
    "aparece": "aparecer", "apareció": "aparecer",
    "desaparece": "desaparecer", "desapareció": "desaparecer",
    "flota": "flotar", "flotó": "flotar", "voló": "flotar",
    "cae": "caer", "cayó": "caer", "tiembla": "temblar", "tembló": "temblar",
    "brilla": "brillar", "brilló": "brillar", "encogió": "encoger",
    "agrandó": "agrandar", "creció": "agrandar",
}


def _efecto_explicito(texto, eventos, actores, props):
    """Solo sujeto local + verbo inequívoco. Nunca crear un objetivo desde el texto."""
    import unicodedata

    def simple(s):
        return "".join(c for c in unicodedata.normalize("NFD", s.casefold()) if not unicodedata.combining(c))

    nombres = {simple(k.replace("_", " ")): k for k in (*actores, *props)}
    if not nombres or re.search(r"\b(si|cuando|quizás|podría|ojalá)\b|[¿?]", texto, re.I):
        return
    verbos = {simple(k): v for k, v in _VERBOS_VISUALES.items()}
    patron = (r"\b(" + "|".join(map(re.escape, sorted(nombres, key=len, reverse=True)))
              + r")\s+(?:se\s+)?(" + "|".join(verbos) + r")\b")
    for m in re.finditer(patron, simple(texto)):
        objetivo, tipo = nombres[m[1]], verbos[m[2]]
        if any(e["tipo"] == tipo for e in eventos):
            continue
        eventos.append(dict(tipo=tipo, objetivo=objetivo, palabra=texto[m.start(2):m.end(2)], momento="mitad"))


def _completar_regla(escena, eventos, actores, props):
    """Completar omisiones claras. Las acciones explícitas tienen prioridad."""
    texto = str(escena.get("texto") or "")
    if re.search(r"\b(no|nunca|sin|jamás)\b", texto, re.I):
        return
    leer = re.search(r"\b(?:leer|lee[ns]?|le[íi]a|leyó|leyendo) (?:un |el |este |ese |mi |su )?libro\b",
                     texto, re.I)
    consecuencia = None
    # Solo el resultado de una condición, no el desencadenante ("si caes, ...").
    condicion = re.search(r"\b(?:si|cada vez que)\s+\S+.*", texto.casefold())
    if condicion:
        final = condicion.group().split(",")[-1].split()
        if "," in condicion.group() or len(final) >= 3:
            ultima = final[-1].strip(".…!?") if final else ""
            if ultima in _CONSECUENCIAS:
                consecuencia = ultima
    if not leer and not consecuencia:
        _efecto_explicito(texto, eventos, actores, props)
        return
    lectores = [e for e in eventos if e["tipo"] == "interactuar_prop"
                and props.get(e["prop"], e["prop"]) == "libro"]
    bajas = [e for e in eventos if e["tipo"] == "desaparecer" and e["objetivo"] in actores]
    candidatos = (lectores or bajas) if leer else []
    objetivo = candidatos[0]["objetivo"] if candidatos else None
    if not objetivo:
        nombres = [n for n, p in actores.items() if (leer and p.get("prop_mano") == "libro")
                   or re.search(r"\b"+re.escape(n.replace("_", " "))+r"\b", texto, re.I)]
        nombres.extend((escena.get("hablante"), escena.get("objetivo_camara")))
        objetivo = next((n for n in nombres if n in actores), next(iter(actores), None))
    if not objetivo:
        return
    if leer and not lectores:
        eventos.append(dict(tipo="interactuar_prop", prop="libro", objetivo=objetivo, momento="inicio"))
    verbo = re.search(r"\bdesaparec(?:e[sn]?|er|ió|erás?)\b", texto, re.I)
    if leer and verbo and not bajas and not consecuencia:
        consecuencia = verbo.group().casefold()
    if consecuencia:
        tipo = _CONSECUENCIAS.get(consecuencia, "desaparecer")
        if not any(e["tipo"] == tipo for e in eventos):
            e = dict(tipo=tipo, objetivo=objetivo, momento="final", palabra=consecuencia)
            if tipo == "desaparecer":
                e["destello"] = True
            eventos.append(e)


def preparar_eventos(escena, escenario, modelos=(), *, estricto=False):
    """Validar cada evento por separado. Un fallo no debe descartar los demás."""
    actores, props = {}, {}
    vecinos = escena.get("vecinos")
    for p in [*(escena.get("personajes") or []), *(vecinos if isinstance(vecinos, list) else [])]:
        if not isinstance(p, dict):
            continue
        for nombre in (p.get("nombre"), p.get("id")):
            if isinstance(nombre, str) and 0 < len(nombre.strip()) <= 96:
                actores[_nombre(nombre)] = p
        mano = p.get("prop_mano")
        if isinstance(mano, dict):
            mano = mano.get("tipo")
        if isinstance(mano, str) and 0 < len(mano.strip()) <= 96 and mano != "ninguno":
            props[_nombre(mano)] = normalizar_nombre_prop(mano) or _nombre(mano)
    for p in escena.get("props_escena") or escena.get("objetos_escena") or escena.get("props") or []:
        if isinstance(p, str):
            p = {"tipo": p}
        if isinstance(p, dict) and isinstance(p.get("tipo"), str) and 0 < len(p["tipo"].strip()) <= 96:
            tipo = normalizar_nombre_prop(p["tipo"]) or _nombre(p["tipo"])
            props[tipo] = tipo
            if isinstance(p.get("id"), str) and 0 < len(p["id"].strip()) <= 96:
                props[_nombre(p["id"])] = tipo
    mascotas = escena.get("mascotas")
    if isinstance(mascotas, list) and mascotas:
        props.setdefault("perro", "perro")
        for m in mascotas:
            if isinstance(m, dict) and isinstance(m.get("nombre"), str) and 0 < len(m["nombre"].strip()) <= 96:
                nom_m = _nombre(m["nombre"])
                props[nom_m] = nom_m
    if escenario == "campo_futbol":
        props["pelota_futbol"] = "pelota_futbol"

    def aviso(error):
        mensaje = f"eventos_visuales en {escena.get('id', 'escena')}: {error}"
        if estricto:
            raise RuntimeError(mensaje)
        print("[Aviso]", mensaje)

    entradas = escena.get("eventos_visuales", [])
    if not isinstance(entradas, list) or len(entradas) > MAX_EVENTOS:
        aviso(f"Se requiere una lista de hasta {MAX_EVENTOS} eventos")
        entradas = entradas[:MAX_EVENTOS] if isinstance(entradas, list) else []
    eventos = {}
    # Permitir que otra acción apunte al objeto solicitado por una interacción.
    def es_interaccion(item):
        return isinstance(item, dict) and item.get("tipo") == "interactuar_prop"

    def vincular(evento):
        actor, prop = actores[evento["objetivo"]], evento["prop"]
        if prop not in props and evento.get("accion") != "soltar":
            if actor.get("prop_mano") in (None, "", "ninguno"):
                actor["prop_mano"] = prop
            else:
                escena.setdefault("props_escena", []).append({"tipo": prop, "waypoint": "centro"})
            props[prop] = prop
        if actor.get("prop_mano") == prop and "mano" in evento:
            actor["mano_prop"] = evento["mano"]

    for i, raw in sorted(enumerate(entradas), key=lambda par: not es_interaccion(par[1])):
        try:
            evento = _validar(raw, escenario, actores, props, modelos)
        except ValueError as exc:
            aviso(exc)
            continue
        if es_interaccion(evento):
            vincular(evento)
        eventos[i] = evento
    eventos = [eventos[i] for i in sorted(eventos)]
    declarados = len(eventos)
    _completar_regla(escena, eventos, actores, props)
    eventos = eventos[:MAX_EVENTOS]
    for evento in eventos[declarados:]:
        if es_interaccion(evento):
            vincular(evento)
    if eventos:
        escena["eventos_visuales"] = eventos
    else:
        escena.pop("eventos_visuales", None)
    return eventos


def guardar_marcas(escena, palabras, inicio_pausa, pausa):
    """Conservar solo las marcas de voz pedidas por los eventos de esta escena."""
    escena.pop("marcas_visuales", None)
    eventos = escena.get("eventos_visuales")
    if not isinstance(eventos, list):
        return
    claves = {e["palabra"].casefold() for e in eventos
              if isinstance(e, dict) and isinstance(e.get("palabra"), str)}
    for token in palabras:
        texto = re.findall(r"\w+", token["texto"].casefold())
        if len(texto) == 1 and texto[0] in claves:
            t = token["inicio"]
            marca = t + (pausa if t >= inicio_pausa else 0)
            escena.setdefault("marcas_visuales", {}).setdefault(texto[0], round(marca, 4))


def fotograma(evento, escena, inicio, fin, fps):
    """Prioridad: marca de voz, estimación por subtítulo, fracción de escena."""
    palabra = evento.get("palabra")
    if palabra:
        marcas = escena.get("marcas_visuales")
        t = marcas.get(palabra.casefold()) if isinstance(marcas, dict) else None
        if type(t) in (float, int) and 0 <= t <= 3600:
            return min(fin, inicio+round(t*fps))
        for bloque in escena.get("subtitulos") or []:
            if not isinstance(bloque, dict):
                continue
            palabras = re.findall(r"\w+", str(bloque.get("texto", "")).casefold())
            a, b = bloque.get("inicio"), bloque.get("fin")
            if (palabra.casefold() in palabras and type(a) in (int, float)
                    and type(b) in (int, float) and 0 <= a < b <= 3600):
                t = a + (b-a)*palabras.index(palabra.casefold())/len(palabras)
                return min(fin, inicio+round(t*fps))
    momento = evento.get("momento", "mitad")
    return inicio + round((fin-inicio)*MOMENTOS.get(momento, momento))


_COLORES_NOMBRE_HEX = {
    "rojo": "#E63946",
    "azul": "#1D4ED8",
    "verde": "#16A34A",
    "amarillo": "#FACC15",
    "naranja": "#FB8500",
    "morado": "#8B5CF6",
    "violeta": "#8B5CF6",
    "purpura": "#9333EA",
    "rosa": "#EC4899",
    "negro": "#111827",
    "blanco": "#F8FAFC",
    "gris": "#64748B",
    "marron": "#5C3A21",
    "dorado": "#EAB308",
    "oro": "#EAB308",
    "plata": "#CBD5E1",
    "cian": "#06B6D4",
    "turquesa": "#14B8A6",
    "celeste": "#38BDF8",
}

_OBJETIVOS_TRANSICION = {
    "otro_mundo",
    "otra_dimension",
    "dimension",
    "nueva_dimension",
    "dimension_oscura",
    "dimension_alterna",
    "mundo_alterno",
    "mundo_paralelo",
    "mundo_oculto",
    "mundo_espejo",
    "mundo_invertido",
    "inframundo",
    "mas_alla",
    "abismo",
    "vacio",
    "reino_sombra",
    "universo_paralelo",
}

_OBJETIVOS_AMBIENTE = {
    "cielo",
    "sol",
    "luna",
    "luz",
    "luces",
    "iluminacion",
    "ambiente",
    "atmosfera",
    "clima",
    "noche",
    "dia",
    "atardecer",
    "oscuridad",
    "tinieblas",
    "tormenta",
    "relampago",
    "trueno",
    "niebla",
    "escenario",
    "entorno",
    "fondo",
    "suelo",
    "tierra",
    "piso",
    "calle",
    "plaza",
    "ciudad",
    "mundo",
    "universo",
    "realidad",
    "habitacion",
    "cuarto",
    "aula",
    "escuela",
    "clase",
    "carcel",
    "clinica",
    *ESCENARIOS_CANONICOS,
    *ALIAS_ESCENARIOS.keys(),
}

_ALIAS_WAYPOINT = {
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
    "izq": "izquierda",
    "der": "derecha",
}


def _normalizar_color_evento(valor):
    if not isinstance(valor, str):
        return None
    limpio = valor.strip().lower()
    if limpio in _COLORES_NOMBRE_HEX:
        return _COLORES_NOMBRE_HEX[limpio]
    slug = normalizar_slug_entidad(limpio)
    if slug in _COLORES_NOMBRE_HEX:
        return _COLORES_NOMBRE_HEX[slug]
    if re.fullmatch(r"#[0-9a-f]{6}", limpio):
        return limpio.upper()
    if re.fullmatch(r"[0-9a-f]{6}", limpio):
        return "#" + limpio.upper()
    return None


def _clasificar_objetivo_ambiental(objetivo_raw, escena):
    slug = normalizar_slug_entidad(objetivo_raw)
    if not slug:
        return None
    slug_sin_art = re.sub(r"^(?:todo_el|toda_la|el|la|los|las)_", "", slug)
    for cand in (slug, slug_sin_art):
        if cand in _OBJETIVOS_TRANSICION or re.match(r"^(?:otro_mundo|otra_dimension|inframundo|mundo_alterno)\b", cand):
            return "transicion"
    esc_slug = normalizar_slug_entidad(escena.get("escenario"))
    for cand in (slug, slug_sin_art):
        if (
            cand in _OBJETIVOS_AMBIENTE
            or (esc_slug and cand == esc_slug)
            or cand.startswith(("cielo_", "luz_", "luces_", "ambiente_", "escenario_", "entorno_", "atmosfera_"))
        ):
            return "entorno"
    return None


def materializar_eventos_visuales(entradas, escena, escenario, modelos=None):
    """
    Normaliza claves (ej. 'actor' -> 'objetivo'), redirige objetivos ambientales
    ('cielo', 'escenario', 'dormitorio', 'otro_mundo') a efectos de entorno o portales,
    y auto-registra objetivos desconocidos en props_escena / props_nuevos para que
    generador_modelos.py los construya y Blender los renderice.
    """
    if not isinstance(entradas, list):
        return entradas

    escena_id = escena.get("id", "escena")
    esc_key = PLANTA_MODULAR if escenario == PLANTA_MODULAR else (
        escenario if escenario in WAYPOINTS_POR_ESCENARIO else "pueblo"
    )
    waypoints_esc = WAYPOINTS_POR_ESCENARIO.get(esc_key, WAYPOINTS_POR_ESCENARIO["pueblo"])

    actores_map = {}
    props_map = {}
    ocupadas_xy = []
    personajes_principales = [p for p in (escena.get("personajes") or []) if isinstance(p, dict)]
    vecinos = escena.get("vecinos")

    def _registrar_alias_actor(clave, canon, actor_dict):
        if not clave:
            return
        actores_map[clave] = (canon, actor_dict)
        slug_c = normalizar_slug_entidad(clave)
        if slug_c:
            actores_map.setdefault(slug_c, (canon, actor_dict))

    def _registrar_alias_prop(clave, canon):
        if not clave:
            return
        props_map[clave] = canon
        slug_c = normalizar_slug_entidad(clave)
        if slug_c:
            props_map.setdefault(slug_c, canon)

    for p in [*personajes_principales, *(vecinos if isinstance(vecinos, list) else [])]:
        if not isinstance(p, dict):
            continue
        pos_p = p.get("posicion") or p.get("waypoint")
        if pos_p is not None:
            coords = resolver_waypoint_escenario(esc_key, pos_p)
            ocupadas_xy.append((coords[0], coords[1]))
        for nombre in (p.get("nombre"), p.get("id")):
            if isinstance(nombre, str) and 0 < len(nombre.strip()) <= 96:
                canon = "_".join(nombre.lower().split())
                _registrar_alias_actor(canon, canon, p)
        mano = p.get("prop_mano")
        if isinstance(mano, dict):
            mano = mano.get("tipo")
        if isinstance(mano, str) and 0 < len(mano.strip()) <= 96 and mano != "ninguno":
            norm_mano = "_".join(mano.lower().split())
            canon_mano = normalizar_nombre_prop(mano) or norm_mano
            _registrar_alias_prop(norm_mano, canon_mano)
            _registrar_alias_prop(canon_mano, canon_mano)

    for p in escena.get("props_escena") or escena.get("objetos_escena") or escena.get("props") or []:
        if isinstance(p, str):
            p = {"tipo": p}
        if isinstance(p, dict) and isinstance(p.get("tipo"), str) and 0 < len(p["tipo"].strip()) <= 96:
            pos_pr = p.get("posicion") or p.get("waypoint")
            if pos_pr is not None:
                coords = resolver_waypoint_escenario(esc_key, pos_pr)
                ocupadas_xy.append((coords[0], coords[1]))
            norm_tipo = "_".join(p["tipo"].lower().split())
            canon_tipo = normalizar_nombre_prop(p["tipo"]) or norm_tipo
            _registrar_alias_prop(norm_tipo, canon_tipo)
            _registrar_alias_prop(canon_tipo, canon_tipo)
            if isinstance(p.get("id"), str) and 0 < len(p["id"].strip()) <= 96:
                id_norm = "_".join(p["id"].lower().split())
                _registrar_alias_prop(id_norm, id_norm)

    mascotas = escena.get("mascotas")
    if isinstance(mascotas, list) and mascotas:
        _registrar_alias_prop("perro", "perro")
        for m in mascotas:
            if isinstance(m, dict):
                if m.get("posicion") is not None:
                    coords = resolver_waypoint_escenario(esc_key, m["posicion"])
                    ocupadas_xy.append((coords[0], coords[1]))
                if isinstance(m.get("nombre"), str) and 0 < len(m["nombre"].strip()) <= 96:
                    nom_m = "_".join(m["nombre"].lower().split())
                    _registrar_alias_prop(nom_m, nom_m)

    if esc_key == "campo_futbol":
        _registrar_alias_prop("pelota_futbol", "pelota_futbol")

    conocidos_disco = set(listar_generados())

    def _resolver_actor(valor):
        if not isinstance(valor, str) or not 1 <= len(valor.strip()) <= 96:
            return None, None
        clave = "_".join(valor.lower().split())
        if clave in actores_map:
            return actores_map[clave]
        slug = normalizar_slug_entidad(valor)
        if slug and slug in actores_map:
            return actores_map[slug]
        return None, None

    def _resolver_prop(valor):
        if not isinstance(valor, str) or not 1 <= len(valor.strip()) <= 96:
            return None
        clave = "_".join(valor.lower().split())
        if clave in props_map:
            return props_map[clave]
        slug = normalizar_slug_entidad(valor)
        if slug and slug in props_map:
            return props_map[slug]
        cat = normalizar_nombre_prop(valor)
        if cat and cat in props_map:
            return props_map[cat]
        return None

    def _elegir_waypoint_libre(preferido=None, evitar=None):
        orden = []
        if preferido and preferido in waypoints_esc:
            orden.append(preferido)
        for cand in ("derecha", "izquierda", "fondo", "centro", "entrada", *waypoints_esc.keys()):
            if cand in waypoints_esc and cand not in orden and cand != evitar:
                orden.append(cand)
        if not orden:
            orden = list(waypoints_esc.keys()) or ["derecha"]
        mejor_wp = orden[0]
        mejor_dist = -1.0
        for wp in orden:
            cx, cy, _ = waypoints_esc[wp]
            dist = min(((cx - ox) ** 2 + (cy - oy) ** 2) ** 0.5 for ox, oy in ocupadas_xy) if ocupadas_xy else 99.0
            if dist >= 1.25:
                return wp
            if dist > mejor_dist:
                mejor_dist = dist
                mejor_wp = wp
        return mejor_wp

    def _registrar_prop_escena(slug_tipo, preferido=None, evitar=None):
        existente = _resolver_prop(slug_tipo)
        if existente:
            return existente
        wp = _elegir_waypoint_libre(preferido=preferido, evitar=evitar)
        coords = resolver_waypoint_escenario(esc_key, wp)
        lista_actual = list(escena.get("props_escena") or escena.get("objetos_escena") or escena.get("props") or [])
        lista_actual.append({
            "tipo": slug_tipo,
            "id": slug_tipo,
            "waypoint": wp,
            "posicion": coords,
            "rotacion_z": 0.0,
        })
        escena["props_escena"] = lista_actual
        ocupadas_xy.append((coords[0], coords[1]))
        _registrar_alias_prop(slug_tipo, slug_tipo)
        return slug_tipo

    def _asegurar_ficha_modelo(slug, ubicacion="suelo", contexto_extra=""):
        if not slug or normalizar_nombre_prop(slug):
            return "prop_catalogo", None
        ctx = f"{contexto_extra} {escena.get('texto', '')}".strip()
        categoria, ficha = clasificar_entidad_visual(slug, contexto=ctx, ubicacion=ubicacion)
        if not ficha:
            return None, None
        nuevos_actuales = [d for d in (escena.get("props_nuevos") or []) if isinstance(d, dict)]
        ya_en_escena = any(
            normalizar_slug_entidad(d.get("nombre_slug") or d.get("slug")) == slug for d in nuevos_actuales
        )
        ya_en_modelos = modelos is not None and slug in modelos
        if not ya_en_escena and not ya_en_modelos and slug not in conocidos_disco:
            nuevos_actuales.append(ficha)
            escena["props_nuevos"] = nuevos_actuales
        if modelos is not None:
            modelos.setdefault(slug, ficha)
        return categoria, ficha

    def _actor_respaldo():
        hab = escena.get("hablante")
        canon_h, dict_h = _resolver_actor(hab) if isinstance(hab, str) else (None, None)
        if canon_h:
            return canon_h, dict_h
        if personajes_principales:
            nom = str(personajes_principales[0].get("nombre") or "protagonista")
            canon_p = "_".join(nom.lower().split())
            _registrar_alias_actor(canon_p, canon_p, personajes_principales[0])
            return canon_p, personajes_principales[0]
        return None, None

    def _extraer_tiempos(ev_dict):
        return {k: ev_dict[k] for k in ("momento", "duracion", "palabra") if k in ev_dict}

    # Pre-registrar props de mano solicitados por interactuar_prop en esta escena
    # para que otros eventos sobre el mismo prop usen la instancia de mano (0.35 m) sin duplicarla en suelo.
    for ev_pre in entradas:
        if not isinstance(ev_pre, dict) or ev_pre.get("tipo") != "interactuar_prop":
            continue
        if ev_pre.get("accion") == "soltar":
            continue
        prop_pre = ev_pre.get("prop")
        if not (isinstance(prop_pre, str) and prop_pre.strip()):
            act_pre = ev_pre.get("actor")
            obj_pre = ev_pre.get("objetivo")
            if isinstance(act_pre, str) and act_pre.strip() and isinstance(obj_pre, str) and obj_pre.strip():
                if _resolver_actor(act_pre)[0] and not _resolver_actor(obj_pre)[0]:
                    prop_pre = obj_pre
        if not (isinstance(prop_pre, str) and 0 < len(prop_pre.strip()) <= 96):
            continue
        if _resolver_prop(prop_pre):
            continue
        cat_pre = normalizar_nombre_prop(prop_pre)
        if cat_pre:
            if cat_pre in PROPS_MANO_VALIDOS:
                _registrar_alias_prop(cat_pre, cat_pre)
        else:
            slug_pre = normalizar_slug_entidad(prop_pre)
            if slug_pre:
                _asegurar_ficha_modelo(slug_pre, ubicacion="mano")
                _registrar_alias_prop(slug_pre, slug_pre)

    limpios = []
    for ev_in in entradas:
        if not isinstance(ev_in, dict):
            limpios.append(ev_in)
            continue
        tipo = ev_in.get("tipo")
        if not isinstance(tipo, str) or tipo not in CAMPOS:
            # Dejar tipos desconocidos para que preparar_eventos gestione aviso/autorreparación
            limpios.append(ev_in)
            continue

        ev = dict(ev_in)

        # 1. Normalizar clave 'actor' -> 'objetivo' antes de limpiar claves desconocidas
        actor_raw = ev.pop("actor", None)
        obj_actual = ev.get("objetivo")
        tiene_obj = isinstance(obj_actual, str) and bool(obj_actual.strip())
        if isinstance(actor_raw, str) and actor_raw.strip():
            if not tiene_obj:
                ev["objetivo"] = actor_raw
            elif tipo == "interactuar_prop":
                canon_actor, _ = _resolver_actor(actor_raw)
                canon_obj_actor, _ = _resolver_actor(obj_actual)
                if canon_actor and not canon_obj_actor:
                    if not (isinstance(ev.get("prop"), str) and ev["prop"].strip()):
                        ev["prop"] = obj_actual
                    ev["objetivo"] = actor_raw

        permitidas = {"tipo", "objetivo", "momento", "duracion", "palabra", *CAMPOS[tipo]}
        desconocidas = sorted(k for k in ev.keys() if k not in permitidas)
        if desconocidas:
            ev = {k: v for k, v in ev.items() if k in permitidas}
            print(
                f"[Aviso] eventos_visuales en {escena_id}: eliminadas claves desconocidas "
                f"{desconocidas} del evento '{tipo}'."
            )

        # Normalizar campos auxiliares para evitar descartes por formato menor
        if isinstance(ev.get("momento"), str):
            mom_norm = ev["momento"].strip().lower()
            alias_mom = {
                "principio": "inicio",
                "arranque": "inicio",
                "medio": "mitad",
                "centro": "mitad",
                "fin": "final",
                "ultimo": "final",
                "tras_frase": "final",
            }
            if mom_norm in alias_mom:
                ev["momento"] = alias_mom[mom_norm]
        if "palabra" in ev:
            if isinstance(ev["palabra"], str):
                tokens_pal = re.findall(r"\w{1,40}", ev["palabra"])
                if tokens_pal:
                    ev["palabra"] = tokens_pal[-1]
                else:
                    ev.pop("palabra", None)
        if "destello" in ev and type(ev["destello"]) is not bool:
            if str(ev["destello"]).strip().lower() in ("true", "1", "si", "sí"):
                ev["destello"] = True
            elif str(ev["destello"]).strip().lower() in ("false", "0", "no"):
                ev["destello"] = False
        if "color" in ev:
            col_norm = _normalizar_color_evento(ev["color"])
            if col_norm:
                ev["color"] = col_norm
            elif tipo == "brillar":
                ev.pop("color", None)
        if tipo == "cambiar_color" and not _normalizar_color_evento(ev.get("color")):
            sugerido = _color_por_nombre(f"{ev.get('objetivo', '')} {escena.get('texto', '')}".lower())
            ev["color"] = sugerido if sugerido != "#5577CC" else "#FFE76D"

        objetivo_raw = ev.get("objetivo")
        if (
            not isinstance(objetivo_raw, str)
            or not 1 <= len(objetivo_raw.strip()) <= 96
            or "_".join(objetivo_raw.lower().split()) in ("ninguno", "none", "null")
        ):
            if tipo == "interactuar_prop":
                canon_resp, _ = _actor_respaldo()
                if canon_resp:
                    objetivo_raw = canon_resp
                    ev["objetivo"] = canon_resp
            if (
                not isinstance(objetivo_raw, str)
                or not 1 <= len(objetivo_raw.strip()) <= 96
                or "_".join(objetivo_raw.lower().split()) in ("ninguno", "none", "null")
            ):
                print(
                    f"[Aviso] eventos_visuales en {escena_id}: omitido evento '{tipo}' "
                    f"por objetivo ausente o inválido ({objetivo_raw!r})."
                )
                continue

        canon_actor, actor_dict = _resolver_actor(objetivo_raw)
        canon_prop = None if canon_actor else _resolver_prop(objetivo_raw)

        # 2. Redirigir objetivos ambientales si no coinciden con un actor o prop ya existente
        if not canon_actor and not canon_prop:
            modo_amb = _clasificar_objetivo_ambiental(objetivo_raw, escena)
            if modo_amb == "transicion" or (modo_amb == "entorno" and tipo == "teletransportar"):
                slug_portal = "portal_transicion"
                _asegurar_ficha_modelo(
                    slug_portal,
                    ubicacion="suelo",
                    contexto_extra=f"portal dimensional hacia {objetivo_raw}",
                )
                _registrar_prop_escena(slug_portal, preferido="fondo")
                tiempos = _extraer_tiempos(ev)
                if tipo in ("teletransportar", "interactuar_prop", "aparecer"):
                    ev = {"tipo": "aparecer", "objetivo": slug_portal, "destello": True, **tiempos}
                else:
                    ev["objetivo"] = slug_portal
                print(
                    f"[Entorno] eventos_visuales en {escena_id}: objetivo ambiental "
                    f"{objetivo_raw!r} redirigido a '{slug_portal}' ({ev['tipo']})."
                )
                limpios.append(ev)
                continue
            if modo_amb == "entorno":
                tiempos = _extraer_tiempos(ev)
                slug_amb = normalizar_slug_entidad(objetivo_raw) or "entorno"
                if tipo == "cambiar_color":
                    col_amb = _normalizar_color_evento(ev.get("color")) or _color_por_nombre(
                        f"{slug_amb} {escena.get('texto', '')}".lower()
                    )
                    if col_amb == "#5577CC":
                        col_amb = "#7C3AED"
                    ev_amb = {"tipo": "cambiar_color", "objetivo": OBJETIVO_ENTORNO, "color": col_amb, **tiempos}
                elif tipo in ("desaparecer", "encoger") or slug_amb in ("oscuridad", "tinieblas", "noche"):
                    col_osc = _normalizar_color_evento(ev.get("color")) or "#1E293B"
                    ev_amb = {"tipo": "cambiar_color", "objetivo": OBJETIVO_ENTORNO, "color": col_osc, **tiempos}
                elif tipo in ("temblar", "caer"):
                    ev_amb = {"tipo": "temblar", "objetivo": OBJETIVO_ENTORNO, **tiempos}
                else:
                    col_flash = _normalizar_color_evento(ev.get("color"))
                    ev_amb = {
                        "tipo": "brillar",
                        "objetivo": OBJETIVO_ENTORNO,
                        **({"color": col_flash} if col_flash else {}),
                        **tiempos,
                    }
                print(
                    f"[Entorno] eventos_visuales en {escena_id}: objetivo ambiental "
                    f"{objetivo_raw!r} redirigido a efecto de entorno '{ev_amb['tipo']}'."
                )
                limpios.append(ev_amb)
                continue

        # 3. Resolver o auto-registrar entidades desconocidas para que se creen y rendericen
        if tipo == "interactuar_prop":
            if not canon_actor:
                # Si apuntó a un objeto en lugar de al actor, reasignar al protagonista y conservar el prop
                if not (isinstance(ev.get("prop"), str) and ev["prop"].strip()):
                    ev["prop"] = canon_prop or objetivo_raw
                canon_actor, actor_dict = _actor_respaldo()
                if not canon_actor:
                    # Escena sin personajes: convertir interacción en aparición del objeto
                    prop_fallback = normalizar_nombre_prop(ev.get("prop")) or normalizar_slug_entidad(ev.get("prop"))
                    if prop_fallback:
                        _asegurar_ficha_modelo(prop_fallback, ubicacion="suelo")
                        _registrar_prop_escena(prop_fallback)
                        limpios.append({"tipo": "aparecer", "objetivo": prop_fallback, **_extraer_tiempos(ev)})
                    continue

            prop_raw = ev.get("prop")
            if not isinstance(prop_raw, str) or not prop_raw.strip():
                mano_act = actor_dict.get("prop_mano") if isinstance(actor_dict, dict) else None
                if isinstance(mano_act, dict):
                    mano_act = mano_act.get("tipo")
                prop_raw = mano_act if (isinstance(mano_act, str) and mano_act != "ninguno") else "caja_misteriosa"

            prop_existente = _resolver_prop(prop_raw)
            prop_catalogo = normalizar_nombre_prop(prop_raw)
            if prop_catalogo and prop_catalogo not in PROPS_MANO_VALIDOS and prop_catalogo not in (modelos or {}):
                # Objeto pesado de escenario (ej. mesa, barril): colocarlo en suelo y destacarlo
                _registrar_prop_escena(prop_catalogo)
                limpios.append({"tipo": "brillar", "objetivo": prop_catalogo, **_extraer_tiempos(ev)})
                continue

            if prop_existente:
                prop_final = prop_existente
                tipo_real_prop = props_map.get(prop_final, prop_final)
                if tipo_real_prop not in PROPS_MANO_VALIDOS and not normalizar_nombre_prop(tipo_real_prop):
                    _asegurar_ficha_modelo(tipo_real_prop, ubicacion="mano")
            elif prop_catalogo:
                prop_final = prop_catalogo
                _registrar_alias_prop(prop_final, prop_final)
            else:
                prop_final = normalizar_slug_entidad(prop_raw)
                if not prop_final:
                    print(
                        f"[Aviso] eventos_visuales en {escena_id}: omitido 'interactuar_prop' "
                        f"por prop inválido ({prop_raw!r})."
                    )
                    continue
                cat_p, _ = _asegurar_ficha_modelo(prop_final, ubicacion="mano")
                _registrar_alias_prop(prop_final, prop_final)
                print(
                    f"[Auto-registro] eventos_visuales en {escena_id}: materializado prop de mano "
                    f"'{prop_final}' ({cat_p})."
                )

            if ev.get("mano") is not None and ev.get("mano") not in ("izq", "der"):
                ev["mano"] = "izq" if str(ev["mano"]).strip().lower().startswith(("i", "l")) else "der"
            if ev.get("accion") is not None and ev.get("accion") not in ("acercar", "sostener", "soltar"):
                ev["accion"] = "sostener"
            if ev.get("accion") == "soltar" and prop_final not in props_map:
                _registrar_prop_escena(prop_final)
            elif ev.get("accion") == "soltar" and isinstance(actor_dict, dict):
                if actor_dict.get("prop_mano") in (None, "", "ninguno") and not any(
                    (p.get("id") == prop_final or p.get("tipo") == prop_final)
                    for p in (escena.get("props_escena") or [])
                    if isinstance(p, dict)
                ):
                    actor_dict["prop_mano"] = prop_final

            ev["objetivo"] = canon_actor
            ev["prop"] = prop_final
            limpios.append(ev)
            continue

        # Eventos generales sobre actores, mascotas o props (aparecer, desaparecer, flotar, temblar, brillar, etc.)
        if canon_actor:
            objetivo_norm = canon_actor
        elif canon_prop:
            objetivo_norm = canon_prop
        else:
            dest_evitar = None
            if tipo == "teletransportar" and isinstance(ev.get("destino"), str):
                dest_cand = "_".join(ev["destino"].lower().split())
                dest_evitar = _ALIAS_WAYPOINT.get(dest_cand, dest_cand)

            prop_cat = normalizar_nombre_prop(objetivo_raw)
            if prop_cat:
                objetivo_norm = _registrar_prop_escena(prop_cat, evitar=dest_evitar)
                print(
                    f"[Auto-registro] eventos_visuales en {escena_id}: añadido prop '{objetivo_norm}' "
                    f"a props_escena para '{tipo}'."
                )
            else:
                slug_nuevo = normalizar_slug_entidad(objetivo_raw)
                if not slug_nuevo:
                    print(
                        f"[Aviso] eventos_visuales en {escena_id}: omitido evento '{tipo}' "
                        f"por objetivo inválido ({objetivo_raw!r})."
                    )
                    continue
                cat_ent, _ = _asegurar_ficha_modelo(slug_nuevo, ubicacion="suelo")
                wp_pref = "fondo" if cat_ent == "portal" else None
                objetivo_norm = _registrar_prop_escena(slug_nuevo, preferido=wp_pref, evitar=dest_evitar)
                print(
                    f"[Auto-registro] eventos_visuales en {escena_id}: materializado '{objetivo_norm}' "
                    f"({cat_ent}) para '{tipo}'."
                )

        if tipo == "teletransportar":
            destino_raw = ev.get("destino")
            if destino_raw is None or (isinstance(destino_raw, str) and not destino_raw.strip()):
                ev["destino"] = "fondo" if "fondo" in waypoints_esc else next(iter(waypoints_esc))
            elif isinstance(destino_raw, str):
                dest_key = "_".join(destino_raw.lower().split())
                if dest_key not in waypoints_esc:
                    if _clasificar_objetivo_ambiental(destino_raw, escena) == "transicion":
                        _asegurar_ficha_modelo("portal_transicion", ubicacion="suelo")
                        _registrar_prop_escena("portal_transicion", preferido="fondo")
                        ev["destino"] = "fondo" if "fondo" in waypoints_esc else next(iter(waypoints_esc))
                    elif _ALIAS_WAYPOINT.get(dest_key) in waypoints_esc:
                        ev["destino"] = _ALIAS_WAYPOINT[dest_key]
                    else:
                        ev["destino"] = "fondo" if "fondo" in waypoints_esc else next(iter(waypoints_esc))

        ev["objetivo"] = objetivo_norm
        limpios.append(ev)

    return limpios

"""Contrato JSON compartido por el guionista y Blender. Sin dependencias de bpy."""
import re

from .escenarios.metadatos import WAYPOINTS_POR_ESCENARIO, resolver_waypoint_escenario
from .props import PROPS_MANO_VALIDOS, normalizar_nombre_prop
from .recetas import claves, color_hex, numero


CAMPOS = {
    "desaparecer": ("destello",), "aparecer": ("destello",),
    "teletransportar": ("destino",), "encoger": ("factor",), "agrandar": ("factor",),
    "flotar": ("altura",), "caer": ("altura",), "temblar": (),
    "brillar": ("color",), "cambiar_color": ("color",),
    "interactuar_prop": ("prop", "mano", "accion"),
}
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
    if objetivo not in actores and objetivo not in props:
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

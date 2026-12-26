"""Dirección y colocación determinista de figurantes, sin depender de Blender."""
import math
import re

from .escenarios.metadatos import LIMITES_SUELO_POR_ESCENARIO, PLANTA_MODULAR, resolver_waypoint_escenario


_GESTOS = {
    "peligro": (("temblar_miedo", "asustado"), ("susto_salto", "shock"),
                ("taparse_cara", "aterrorizado"), ("idle_respirar", "preocupado")),
    "fiesta": (("aplaudir", "feliz_abierta"), ("celebrar_brazos_arriba", "emocionado"),
               ("asentir", "sonrisa_suave"), ("aplaudir", "emocionado")),
    "asombro": (("senalar_frente", "sorprendido"), ("idle_respirar", "shock"),
                ("pensar_barbilla", "confundido"), ("idle_respirar", "sorprendido")),
    "atencion": (("idle_respirar", "neutral"), ("pensar_barbilla", "pensativo"),
                 ("asentir", "neutral"), ("idle_respirar", "pensativo")),
}


def es_multitud(escena):
    return (escena.get("enfoque") == "multitud" or escena.get("tipo_plano") == "multitud"
            or bool(re.search(r"\b(multitud|todo el pueblo|todos los vecinos|plaza llena|gentío|gradas llenas)\b",
                              str(escena.get("texto", "")).lower())))


def _situacion(escena):
    texto = str(escena.get("texto", "")).lower()
    eventos = escena.get("eventos_visuales") or []
    evento = next((e for e in eventos if e["tipo"] != "interactuar_prop"), None)
    if (re.search(r"\b(pánico|terror|miedo|peligro|huyen|huyeron|atac\w*|asust\w*|explosi\w*|terremoto)\b", texto)
            or any(p.get("accion") == "asustarse" for p in escena.get("personajes") or ())
            or evento and evento["tipo"] in ("temblar", "caer", "desaparecer")):
        return "peligro", evento
    if (re.search(r"\b(aplaud\w*|celebr\w*|victoria|ganó|ganaron|gol|campe[oó]n\w*)\b", texto)
            or any(p.get("accion") == "celebrar" for p in escena.get("personajes") or ())):
        return "fiesta", evento
    if evento or re.search(r"\b(apareci\w*|increíble|sorprend\w*|asombr\w*|flotaba)\b", texto):
        return "asombro", evento
    return "atencion", None


def _cantidad(escena, info, nombre, alto):
    pedido = escena.get("vecinos")
    numero = escena.get("cantidad_vecinos")
    fichas = [p for p in pedido if isinstance(p, dict)] if isinstance(pedido, list) else []
    if pedido is False or (not fichas and (pedido == 0 or (pedido in (None, []) and numero == 0))):
        return 0, []
    exterior = nombre in ("pueblo", "gran_calle", "playa", "parque", "campo_futbol") or (
        nombre == PLANTA_MODULAR and info.get("modo_luz") == "exterior")
    cantidad = max(len(fichas), int(numero) if isinstance(numero, (int, float)) else 0)
    if isinstance(pedido, (int, float)):
        cantidad = max(cantidad, 6 if pedido is True else int(pedido))
    texto = str(escena.get("texto", "")).lower()
    if es_multitud(escena):
        cantidad = max(cantidad, (16 if alto else 14) if exterior else 8)
    elif pedido is None and numero is None and exterior and escena.get("personajes"):
        if re.search(r"\b(sin (?:gente|nadie|testigos)|no había nadie|a solas|desiert[oa]|"
                     r"(?:estaba|quedó|andaba|caminaba) sol[oa]|(?:calle|plaza) vacía)\b", texto):
            return 0, []
        if info.get("ambiente") in ("bosque", "mistico"):
            cantidad = 4 if re.search(r"\b(vecinos|aldeanos|testigos|viajeros|público)\b", texto) else 0
        elif nombre in ("parque", "campo_futbol", "playa"):
            cantidad = 4
        else:
            cantidad = 9 if alto or info.get("ambiente") == "mercado" else 6
    return min(18, cantidad), fichas


def planificar_vecinos(escena, info, nombre, plantillas, alto=False):
    cantidad, fichas = _cantidad(escena, info, nombre, alto)
    if not cantidad:
        return []
    principales = escena.get("personajes") or []
    situacion, evento = _situacion(escena)
    xmin, xmax, ymin, ymax = LIMITES_SUELO_POR_ESCENARIO[nombre]

    def posicion(p):
        dato = p.get("waypoint") or p.get("inicio") or p.get("posicion") or p.get("ubicacion")
        return resolver_waypoint_escenario(nombre, dato)

    actores = [posicion(p) for p in principales]
    centro = [sum(p[j] for p in actores)/len(actores) for j in (0, 1)] if actores else [0, 0]
    protegidos = actores.copy()
    objetivos = {}
    props = escena.get("props_escena") or escena.get("objetos_escena") or escena.get("props") or []
    for p in [*principales, *(escena.get("mascotas") or []), *props]:
        if isinstance(p, str):
            p = {"tipo": p}
        if not isinstance(p, dict):
            continue
        punto = posicion(p)
        if punto not in protegidos:
            protegidos.append(punto)
        for campo in ("id", "nombre", "rol", "tipo"):
            if p.get(campo):
                objetivos["_".join(str(p[campo]).lower().split())] = punto
    for e in escena.get("eventos_visuales") or ():
        if e.get("destino"):
            protegidos.append(resolver_waypoint_escenario(nombre, e["destino"]))
    referencia = (evento or {}).get("objetivo") or escena.get("hablante") or escena.get("objetivo_camara")
    referencia = "_".join(str(referencia or "").lower().split())
    foco = objetivos.get(referencia, centro)
    ocupados = protegidos.copy()
    nombres = {str(p.get("nombre") or p.get("rol")).lower() for p in principales}
    cajas = info.get("obstaculos_2d", ())

    def transitable(p):
        x, y = p[:2]
        if not (xmin <= x <= xmax and ymin <= y <= ymax):
            return False
        if any(a-.78 < x < b+.78 and c-.78 < y < d+.78 for a, b, c, d in cajas):
            return False
        return not any(y <= q[1] and abs(x-q[0]) < 1.75 for q in protegidos)

    # Dos filas alternas detrás del foco. El resto de plazas ocupa los flancos,
    # evitando el carril de cámara y los extremos lejanos de las avenidas.
    cx, cy = centro
    candidatos = [posicion(p) for p in plantillas]
    for fila in range(-4, 6):
        y = min(cy+2.05, ymax) + fila*1.83
        for columna in range(-7, 7):
            x = cx+(columna+.5+.45*(fila%2))*1.91
            candidatos.append([round(x, 2), round(y, 2), 0.])
    candidatos = [p for p in candidatos if transitable(p)]
    multitud = es_multitud(escena) or cantidad >= 10

    def prioridad(p):
        x, y = p[:2]
        coste = math.hypot((x-cx)*1.1, y-cy-1.6)
        if y < cy+.8:
            coste += 2.4
        if nombre == "pueblo" and -6.85 < y < -1.85:
            coste += 9
        if not multitud:
            if nombre == "gran_calle" and abs(x) < 3.65:
                coste += 8
            if nombre == "campo_futbol" and abs(x) < 2.45:
                coste += 6
        return coste

    candidatos.sort(key=prioridad)
    resultado = []
    for i in range(cantidad):
        ficha = fichas[i] if i < len(fichas) else {}
        origen = posicion(ficha) if any(ficha.get(k) for k in ("waypoint", "inicio", "posicion")) else None
        sitios = [origen, *candidatos] if origen and transitable(origen) else candidatos
        punto = next((p for p in sitios if all(math.dist(p[:2], q[:2]) >= 1.72 for q in ocupados)), None)
        if punto is None:
            break  # Una sala pequeña puede admitir menos figurantes que los solicitados.
        ocupados.append(punto)
        base = plantillas[i % len(plantillas)] if plantillas else {}
        vecino = {**base, "accion": "idle", "emocion": "neutral", **ficha, "posicion": punto}
        for k in ("inicio", "waypoint"):
            vecino.pop(k, None)
        vecino["materiales"] = {**base.get("materiales", {}), **ficha.get("materiales", {})}
        vecino["materiales"].setdefault("mat_piel", ("#E7B181", "#B87551", "#FFDCB7", "#965D42")[i%4])
        colores = ("#1E8997", "#F5AB38", "#745AA4", "#45845F", "#3B6ABC", "#DB6784", "#BD5832")
        vecino["materiales"].setdefault("mat_camiseta", colores[i % len(colores)])
        if not ficha and not vecino.get("accesorio"):
            accesorio = (None, "chaqueta_abierta", "gafas_normales", None, "corbata", "chaleco")[i%6]
            if accesorio:
                vecino["accesorios"] = [{"nombre": accesorio}]
        identidad = str(vecino.get("nombre") or f"vecino_{i+1}")
        while identidad.lower() in nombres:
            identidad += f"_{i+1}"
        vecino["nombre"] = identidad
        nombres.add(identidad.lower())
        if "rotacion_z" not in ficha:
            vecino["rotacion_z"] = math.degrees(math.atan2(foco[0]-punto[0], punto[1]-foco[1]))
        gesto, cara = _GESTOS[situacion][i%len(_GESTOS[situacion])]
        if not ficha.get("animacion") and ficha.get("accion") in (None, "idle"):
            vecino["animacion"] = gesto
            if evento:
                vecino["_reaccion"] = evento
                if "rotacion_z" not in ficha:
                    vecino["_mirar_evento"] = referencia
        if not ficha.get("expresion") and not ficha.get("emocion"):
            vecino["expresion"] = cara
            if evento:
                vecino["_reaccion_cara"] = evento
        resultado.append(vecino)
    # En una conversación privada, los peatones próximos entre sí conversan
    # por parejas. No apartar la mirada de un suceso ni alterar fichas del guion.
    if (situacion == "atencion" and not multitud and not fichas and not escena.get("eventos_visuales")
            and escena.get("conversacion_entre")):
        libres = list(resultado)
        while len(libres) >= 2:
            a = libres.pop()
            b = min(libres, key=lambda p: math.dist(a["posicion"], p["posicion"]))
            if math.dist(a["posicion"], b["posicion"]) > 2.8:
                continue
            libres.remove(b)
            for quien, otro, gesto in ((a, b, "hablar_normal"), (b, a, "asentir")):
                x, y = quien["posicion"][:2]
                dx, dy = otro["posicion"][:2]
                quien.update(animacion=gesto, expresion="sonrisa_suave",
                             rotacion_z=math.degrees(math.atan2(dx-x, y-dy)))
    return resultado

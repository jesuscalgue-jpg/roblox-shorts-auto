"""Contrato de escenarios sin bpy. Del proveedor solo se admiten datos JSON."""
import json
from pathlib import Path
import re

from .escenarios.metadatos import ALIAS_ESCENARIOS, ESCENARIOS_CANONICOS
from .recetas import CatalogoRecetas, claves, numero
from .generador_modelos import motivo_paisaje, slug_valido, validar_modelo


DIRECTORIO = Path(__file__).resolve().parent / "escenarios_generados"
# También evitar dispositivos de Windows en archivos generados desde Linux.
RESERVADOS = (set(ESCENARIOS_CANONICOS) | set(ALIAS_ESCENARIOS) | {"con", "aux", "prn", "nul"}
              | {f"{prefijo}{i}" for prefijo in ("com", "lpt") for i in range(1, 10)})
RESPALDOS = {"interior": "tienda", "exterior": "pueblo"}
LUZ = {"dia": ("#FFF0D6", 2.5, 4.5), "atardecer": ("#FFAC62", 1.6, 3.2),
       "noche": ("#95BEFF", .55, 1.5)}
PALETA = ("cielo", "horizonte", "suelo", "acera", "fachada", "secundaria", "techo", "marco", "acento")
LADOS = ("fondo", "izquierda", "derecha")
ESTILOS = ("toldos", "jardineras", "industrial", "galeria", "libreria")
AMBIENTES = ("urbano", "mercado", "bosque", "mistico", "galeria", "biblioteca", "laboratorio")
# Cota conservadora del adulto con pelo. El mínimo se aplica a la fachada sin cubierta.
ALTURA_PERSONAJE = 2.5
ALTURA_MINIMA = 2.5 * ALTURA_PERSONAJE
# Ancho, profundidad y altura en metros.
MEDIDAS = {
    "hito": ((1, 8), (.3, 5), (1, 12)),
    "casa": ((4.8, 8), (3, 5), (ALTURA_MINIMA, 9)),
    "edificio": ((4.8, 8), (3, 5), (ALTURA_MINIMA, 10)),
    "muro": ((2, 8), (.2, .8), (2, 5)),
    "valla": ((2, 7), (.1, .3), (.8, 1.6)),
    "columna": ((.45, 1.2), (.45, 1.2), (3, 6)),
    "mostrador": ((2, 6), (.6, 1.2), (.95, 1.35)),
}
DISTANCIAS = {"exterior": (9.5, 10.5), "interior": (8, 8.5)}
ZONA_LIBRE = (-6.5, 6.5, -14, 5.5)

INSTRUCCIONES = f"""Diseña un escenario Roblox cuidado. Solo los siguientes campos:
tipo y momento_dia iguales a la ficha.
paleta: objeto con colores #RRGGBB para {', '.join(PALETA)}. Usa tonos armónicos, sin grises
en cielo, horizonte, suelo o acera. Contrasta cielo/horizonte, suelo/acera, fachada/secundaria,
techo/marco (diferencia mínima de 28 en algún canal). De noche cielo y horizonte azules
oscuros, al atardecer horizonte anaranjado. De día usa cielo azul luminoso.
iluminacion: objeto con color e intensidad. Usa el color recomendado y un número entre el mínimo
y el máximo de la franja correspondiente: {json.dumps(LUZ)}.
estilo: elige uno de {', '.join(ESTILOS)} según la función del lugar.
ambiente: {', '.join(AMBIENTES)}. Respeta el de la ficha si existe. Determina suelo, luces y horizonte.
arquitectura: 3 a 10 objetos sin solapar. Prefiere 5 a 7 en tres lados, alturas variadas,
un hito o fachada distintiva al fondo y dos piezas laterales que enmarquen la acción. Ejemplo:
{{"pieza":"edificio","lado":"fondo","centro":0,"distancia":10,"ancho":6,"fondo":4,"alto":7,"rotulo":"MERCADO"}}.
Solo rotulo es opcional, de 1 a 18 letras españolas, espacios o dígitos. Usa el nombre del lugar.
En exterior incluye casas, edificios o hitos, al menos uno al fondo. En interior no uses casas ni
edificios, hay paredes automáticas. Usa al menos una pieza al fondo y reparte otras a los lados.
Rangos inclusivos de [ancho,fondo,alto] por pieza en metros: {json.dumps(MEDIDAS)}.
distancia es la separación del origen a la cara delantera, siempre positiva:
{json.dumps(DISTANCIAS)}. El constructor orienta la fachada hacia dentro.
lado fondo: centro es X, todo el ancho debe caber entre -10 y 10.
lado izquierda o derecha: centro es Y, todo el ancho debe caber entre -13 y 6.
Deja al menos 0.4 m de separación entre bordes del mismo lado. Usa centros como -6,0,6
para anchos de 5.5 o centros -4,3 para dos de 6. Para interiores puedes combinar dos columnas
con centro -5 y 5 y un mostrador central de ancho 4, distancia 8 y fondo 1.
En un bosque usa hitos de árboles con ramas y copas, peñas o ruinas, evita casas y rótulos.
Para castillos, laboratorios o mundos mágicos crea hitos a medida de 6 a 12 partes con
base, silueta y detalles a contraste. Combina columnas, pórticos, cristales o maquinaria
según la descripción. Deja los elementos pequeños y el fondo al constructor.
En cada pieza hito añade "motivo":slug y en raíz "motivos":{{slug:[2..16 piezas de geometría]}}.
Reutiliza motivos con distintas dimensiones. Cada geometría en espacio común de -10..10:
{{"id":"roca","padre":"raiz","forma":"gema","centro":[0,0,1],"medidas":[1,1,2],"color":"#55EEAA"}}.
id único, formas caja|cilindro|cono|gema|aro|esfera, giro opcional XYZ grados y emision 0..10.
Se ajustará al volumen del hito. Omite motivos cuando no uses hitos."""


def _ficha(dato):
    claves(dato, ("slug", "tipo", "descripcion", "momento_dia"), ("ambiente",))
    if dato["tipo"] not in tuple(RESPALDOS) or dato["momento_dia"] not in tuple(LUZ):
        raise ValueError("tipo o momento_dia desconocido")
    if not isinstance(dato["descripcion"], str) or not dato["descripcion"].strip():
        raise ValueError("Se necesita una descripción del lugar")
    if "ambiente" in dato and dato["ambiente"] not in AMBIENTES:
        raise ValueError(f"ambiente debe ser uno de {AMBIENTES}")
    return {k: dato[k] for k in ("tipo", "momento_dia", "ambiente") if k in dato}


def _rgb(campo, valor):
    if not isinstance(valor, str) or not re.fullmatch(r"#[a-fA-F0-9]{6}", valor):
        raise ValueError(f"{campo}: se esperaba #RRGGBB, recibido {valor!r}")
    return tuple(bytes.fromhex(valor[1:]))


def _validar_color(receta):
    paleta = receta["paleta"]
    claves(paleta, PALETA)
    rgb = {k: _rgb(k, v) for k, v in paleta.items()}
    for k in ("cielo", "horizonte", "suelo", "acera"):
        if max(rgb[k]) - min(rgb[k]) < 12:
            raise ValueError(f"paleta.{k}: evita grises, separa al menos 12 niveles los canales RGB")
    for a, b in (("cielo", "horizonte"), ("suelo", "acera"), ("fachada", "secundaria"), ("techo", "marco")):
        if max(abs(x-y) for x, y in zip(rgb[a], rgb[b])) < 28:
            raise ValueError(f"paleta.{a} y {b} necesitan contraste de al menos 28 en algún canal RGB")
    luz, momento = receta["iluminacion"], receta["momento_dia"]
    claves(luz, ("color", "intensidad"))
    ejemplo, minimo, maximo = LUZ[momento]
    numero(luz["intensidad"], minimo, maximo, "iluminacion.intensidad")
    r, g, b = _rgb("iluminacion.color", luz["color"])
    if momento == "noche":
        valida = b >= 210 and r < g < b and b-r >= 40 and r >= 80
        for campo in ("cielo", "horizonte"):
            rojo, verde, azul = rgb[campo]
            if not max(rojo, verde) < azul <= 180:
                raise ValueError(f"paleta.{campo}: de noche usa azul dominante hasta 180")
    elif momento == "atardecer":
        valida = r >= 230 and 120 <= g <= 205 and b < g and g-b >= 30
        rojo, verde, azul = rgb["horizonte"]
        if not (rojo >= 200 and rojo > verde > azul):
            raise ValueError("paleta.horizonte: al atardecer usa naranja, p. ej. #FFAF72")
    else:
        valida = r >= 230 and r >= g >= 205 and g >= b >= 155 and r > b
        rojo, verde, azul = rgb["cielo"]
        if azul < 170 or azul <= rojo or verde < 110:
            raise ValueError("paleta.cielo: de día usa un azul luminoso, p. ej. #4AA9F8")
    if not valida:
        raise ValueError(f"iluminacion.color incompatible con {momento}, usa {ejemplo}")


def validar_escenario(receta):
    claves(receta, ("tipo", "momento_dia", "paleta", "iluminacion", "arquitectura"),
           ("estilo", "motivos", "ambiente"))
    tipo = receta["tipo"]
    if tipo not in tuple(RESPALDOS) or receta["momento_dia"] not in tuple(LUZ):
        raise ValueError("tipo o momento_dia desconocido")
    if "estilo" in receta and receta["estilo"] not in ESTILOS:
        raise ValueError(f"estilo debe ser uno de {ESTILOS}")
    if "ambiente" in receta and receta["ambiente"] not in AMBIENTES:
        raise ValueError(f"ambiente debe ser uno de {AMBIENTES}")
    _validar_color(receta)
    motivos = receta.get("motivos", {})
    if not isinstance(motivos, dict) or len(motivos) > 4:
        raise ValueError("Se admiten hasta cuatro motivos")
    for slug, geometria in motivos.items():
        if not slug or slug_valido(slug) != slug or not isinstance(geometria, list) or len(geometria) > 16:
            raise ValueError("Motivo inválido o demasiado complejo")
        validar_modelo(dict(clase="prop", tamano_aprox_metros=1, piezas=geometria))
    piezas = receta["arquitectura"]
    if not isinstance(piezas, list) or not 3 <= len(piezas) <= 10:
        raise ValueError("arquitectura debe contener entre 3 y 10 piezas")
    franjas = {lado: [] for lado in LADOS}
    hay_fondo = False
    for i, p in enumerate(piezas):
        campo = f"arquitectura[{i}]"
        claves(p, ("pieza", "lado", "centro", "distancia", "ancho", "fondo", "alto"), ("rotulo", "motivo"))
        pieza, lado = p["pieza"], p["lado"]
        if pieza not in tuple(MEDIDAS) or lado not in LADOS:
            raise ValueError(f"{campo}: pieza o lado desconocido")
        edificio = pieza in ("casa", "edificio")
        if pieza == "hito":
            if not isinstance(p.get("motivo"), str) or p["motivo"] not in motivos:
                raise ValueError(f"{campo}: referencia de motivo ausente")
        elif "motivo" in p:
            raise ValueError(f"{campo}: motivo solo se usa en hitos")
        if tipo == "interior" and edificio:
            raise ValueError(f"{campo}: {pieza} solo se admite en exterior")
        if "rotulo" in p and (not isinstance(p["rotulo"], str) or not p["rotulo"].strip()
                              or not re.fullmatch(r"[a-zA-Z0-9áéíóúÁÉÍÓÚüÜñÑ ]{1,18}", p["rotulo"])):
            raise ValueError(f"{campo}.rotulo: usa de 1 a 18 letras, espacios o dígitos")
        for k, limites in zip(("ancho", "fondo", "alto"), MEDIDAS[pieza]):
            numero(p[k], *limites, f"{campo}.{k}")
        numero(p["centro"], -13, 10, f"{campo}.centro")
        # La distancia se mide hasta la cara más próxima. Reservar también el vuelo del toldo.
        numero(p["distancia"], 0, 20, f"{campo}.distancia")
        if p["distancia"] - .9 <= (ZONA_LIBRE[3] if lado == "fondo" else ZONA_LIBRE[1]):
            raise ValueError(f"{campo} invade la zona central {ZONA_LIBRE}")
        numero(p["distancia"], *DISTANCIAS[tipo], f"{campo}.distancia")
        a, b = p["centro"] - p["ancho"]/2, p["centro"] + p["ancho"]/2
        limites = (-10, 10) if lado == "fondo" else (-13, 6)
        if a < limites[0] or b > limites[1]:
            raise ValueError(f"{campo}: el ancho [{a}, {b}] sale de {limites} en {lado}")
        for x, y, j in franjas[lado]:
            if a < y + .4 - 1e-8 and b > x - .4 + 1e-8:
                raise ValueError(f"{campo} debe separarse al menos 0.4 m de arquitectura[{j}]")
        franjas[lado].append((a, b, i))
        hay_fondo |= lado == "fondo" and (tipo == "interior" or edificio or pieza == "hito")
    if not hay_fondo:
        raise ValueError("Falta una pieza al fondo (casa, edificio o hito en exterior)")


def ambiente_escenario(receta, slug="", descripcion=""):
    """Compatibilidad con recetas guardadas sin ambiente, incluso las de un solo motivo."""
    if "ambiente" in receta:
        return receta["ambiente"]
    piezas = receta.get("arquitectura", ())
    edificado = any(p["pieza"] in ("casa", "edificio") for p in piezas)
    motivos = () if edificado else receta.get("motivos", {})
    texto = " ".join((slug, descripcion, *motivos)).lower().replace("_", " ")
    interior = receta["tipo"] == "interior"
    if re.search(r"biblioteca|librer[ií]a|archivo", texto) or receta.get("estilo") == "libreria":
        return "biblioteca"
    if re.search(r"laboratorio|taller|f[aá]brica|maquinaria", texto):
        return "laboratorio"
    if not interior and (re.search(r"mercado|bazar|feria|florista", texto) or receta.get("estilo") == "toldos"):
        return "mercado"
    if edificado and re.search(r"\b(plaza|pueblo|calle|ciudad|avenida|barrio)\b", texto):
        return "urbano"
    if re.search(r"m[áa]gic|encantad|m[ií]tic|portal|runa|santuario|templo|hechiz|cuarzo|cristal|arcano", texto):
        return "mistico"
    if interior:
        return "galeria"
    if re.search(r"bosque|selva|arboleda|jungla|pinar|monta[ñn]a|valle", texto):
        return "bosque"
    if not edificado and any(p["pieza"] == "hito" for p in piezas):
        return "mistico" if any(p.get("emision") for grupo in receta["motivos"].values()
                                for p in grupo) else "bosque"
    return "urbano"


def receta_local(ficha):
    """Rescate temático sin caché para lugares que perderían su identidad en pueblo o tienda."""
    tema = ambiente_escenario(ficha, ficha["slug"], ficha["descripcion"])
    interior = ficha["tipo"] == "interior"
    if tema == "galeria":
        return None
    magico = tema == "mistico"
    momento = ficha["momento_dia"]
    cielo, horizonte = {"dia": ("#55B9F5", "#D5F9FF"), "atardecer": ("#9356CA", "#FFB06E"),
                        "noche": ("#0F1846", "#534498")}[momento]
    color, minimo, maximo = LUZ[momento]
    paleta = dict(cielo=cielo, horizonte=horizonte, suelo="#4D5283" if magico else "#90765E",
                  acera="#ACABCA", fachada="#395678", secundaria="#C38B61", techo="#272747",
                  marco="#F7E5BC", acento="#50FFE0" if magico else "#EFAB46")
    receta = dict(tipo=ficha["tipo"], momento_dia=momento, paleta=paleta, ambiente=tema,
                  iluminacion=dict(color=color, intensidad=(minimo+maximo)*.5))
    if interior:
        receta["arquitectura"] = [
            dict(pieza="mostrador", lado="fondo", centro=0, distancia=8, ancho=4, fondo=1, alto=1.2),
            *(dict(pieza="columna", lado="fondo", centro=s*4.4, distancia=8, ancho=.7, fondo=.7, alto=6)
              for s in (-1, 1))]
    elif tema in ("urbano", "mercado", "laboratorio", "biblioteca"):
        receta["arquitectura"] = [
            dict(pieza="edificio" if i == 0 else "casa", lado=lado, centro=x, distancia=10,
                 ancho=5.8, fondo=4, alto=alto)
            for i, (lado, x, alto) in enumerate((("fondo", 0, 8), ("fondo", -6.4, 7),
                ("fondo", 6.4, 6.5), ("izquierda", -2, 8), ("derecha", 2, 7)))]
        if tema != "urbano":
            receta["arquitectura"][0]["rotulo"] = tema.capitalize()
    else:
        central = "portal" if magico else "arbol"
        receta["motivos"] = {"arbol": motivo_paisaje("arbol", "#499B68")}
        if magico:
            receta["motivos"]["portal"] = motivo_paisaje("portal", paleta["acento"])
        receta["arquitectura"] = [
            dict(pieza="hito", motivo=central if i == 0 else "arbol", lado=lado, centro=x,
                 distancia=10, ancho=5.6, fondo=2 if magico and i == 0 else 4, alto=alto)
            for i, (lado, x, alto) in enumerate((("fondo", 0, 7), ("fondo", -6.4, 9.5),
                ("fondo", 6.4, 8.5), ("izquierda", -2, 8), ("derecha", 2, 9)))]
    return receta


def _respaldo(dato):
    # Una ficha o caché dañada solo puede decidir entre estos dos constructores locales.
    tipo = "interior" if isinstance(dato, dict) and dato.get("tipo") == "interior" else "exterior"
    return RESPALDOS[tipo]


def catalogo_escenarios(escenas=(), cabecera=None):
    return CatalogoRecetas("escenarios", RESERVADOS, validar_escenario, INSTRUCCIONES, _ficha,
                           escenas, cabecera, directorio=DIRECTORIO, campo_fichas="escenarios_nuevos",
                           campos_fijos=("tipo", "momento_dia", "ambiente"), respaldo=_respaldo)

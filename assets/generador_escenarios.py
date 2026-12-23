"""Contrato de escenarios sin bpy. Del proveedor solo se admiten datos JSON."""
import json
from pathlib import Path
import re

from .escenarios.metadatos import ALIAS_ESCENARIOS, ESCENARIOS_CANONICOS
from .recetas import CatalogoRecetas, claves, numero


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
# Cota conservadora del adulto con pelo. El mínimo se aplica a la fachada sin cubierta.
ALTURA_PERSONAJE = 2.5
ALTURA_MINIMA = 2.5 * ALTURA_PERSONAJE
# Ancho, profundidad y altura en metros.
MEDIDAS = {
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
arquitectura: 3 a 10 objetos sin solapar. Ejemplo de una pieza exterior:
{{"pieza":"edificio","lado":"fondo","centro":0,"distancia":10,"ancho":6,"fondo":4,"alto":7,"rotulo":"MERCADO"}}.
Solo rotulo es opcional, de 1 a 18 letras españolas, espacios o dígitos. Usa el nombre del lugar.
En exterior incluye casas o edificios, al menos uno al fondo. En interior no uses casas ni
edificios, hay paredes automáticas. Usa al menos una pieza al fondo y reparte otras a los lados.
Rangos inclusivos de [ancho,fondo,alto] por pieza en metros: {json.dumps(MEDIDAS)}.
distancia es la separación del origen a la cara delantera, siempre positiva:
{json.dumps(DISTANCIAS)}. El constructor orienta la fachada hacia dentro.
lado fondo: centro es X, todo el ancho debe caber entre -10 y 10.
lado izquierda o derecha: centro es Y, todo el ancho debe caber entre -13 y 6.
Deja al menos 0.4 m de separación entre bordes del mismo lado. Usa centros como -6,0,6
para anchos de 5.5 o centros -4,3 para dos de 6. Para interiores puedes combinar dos columnas
con centro -5 y 5 y un mostrador central de ancho 4, distancia 8 y fondo 1. No añadas otras claves."""


def _ficha(dato):
    claves(dato, ("slug", "tipo", "descripcion", "momento_dia"))
    if dato["tipo"] not in tuple(RESPALDOS) or dato["momento_dia"] not in tuple(LUZ):
        raise ValueError("tipo o momento_dia desconocido")
    if not isinstance(dato["descripcion"], str) or not dato["descripcion"].strip():
        raise ValueError("Se necesita una descripción del lugar")
    return {"tipo": dato["tipo"], "momento_dia": dato["momento_dia"]}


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
    claves(receta, ("tipo", "momento_dia", "paleta", "iluminacion", "arquitectura"), ("estilo",))
    tipo = receta["tipo"]
    if tipo not in tuple(RESPALDOS) or receta["momento_dia"] not in tuple(LUZ):
        raise ValueError("tipo o momento_dia desconocido")
    if "estilo" in receta and receta["estilo"] not in ESTILOS:
        raise ValueError(f"estilo debe ser uno de {ESTILOS}")
    _validar_color(receta)
    piezas = receta["arquitectura"]
    if not isinstance(piezas, list) or not 3 <= len(piezas) <= 10:
        raise ValueError("arquitectura debe contener entre 3 y 10 piezas")
    franjas = {lado: [] for lado in LADOS}
    hay_fondo = False
    for i, p in enumerate(piezas):
        campo = f"arquitectura[{i}]"
        claves(p, ("pieza", "lado", "centro", "distancia", "ancho", "fondo", "alto"), ("rotulo",))
        pieza, lado = p["pieza"], p["lado"]
        if pieza not in tuple(MEDIDAS) or lado not in LADOS:
            raise ValueError(f"{campo}: pieza o lado desconocido")
        edificio = pieza in ("casa", "edificio")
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
        hay_fondo |= lado == "fondo" and (tipo == "interior" or edificio)
    if not hay_fondo:
        raise ValueError("Falta una pieza al fondo (casa o edificio en exterior)")


def _respaldo(dato):
    # Una ficha o caché dañada solo puede decidir entre estos dos constructores locales.
    tipo = "interior" if isinstance(dato, dict) and dato.get("tipo") == "interior" else "exterior"
    return RESPALDOS[tipo]


def catalogo_escenarios(escenas=(), cabecera=None):
    return CatalogoRecetas("escenarios", RESERVADOS, validar_escenario, INSTRUCCIONES, _ficha,
                           escenas, cabecera, directorio=DIRECTORIO, campo_fichas="escenarios_nuevos",
                           campos_fijos=("tipo", "momento_dia"), respaldo=_respaldo)

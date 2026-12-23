"""Accesorios declarativos, dimensionados en el espacio local de PersonajeBase."""
import json
from math import cos, radians, sin
from pathlib import Path
import re

from .accesorios import listar_accesorios
from .generador_modelos import slug_valido
from .recetas import CatalogoRecetas, DISPOSITIVOS, claves, color_hex, numero


DIRECTORIO = Path(__file__).resolve().parent / "accesorios_generados"
FORMAS = ("cubo", "cilindro", "esfera", "cono", "toro", "cinta")
SLOTS = {n: slot for slot, nombres in listar_accesorios().items() for n in nombres}
# Parte, origen local y caja permitida respecto al origen (metros, frente -Y).
ANCLAJES = {
    "cabeza": ("cabeza", (0, 0, .5), ((-.46, .46), (-.43, .43), (-.51, .49))),
    "espalda": ("torso", (0, .19, .40), ((-.50, .50), (-.08, .42), (-1.20, .39))),
    "cuello": ("torso", (0, 0, .75), ((-.43, .43), (-.34, .32), (-.67, .115))),
    "cintura": ("torso", (0, 0, .11), ((-.46, .46), (-.32, .32), (-.19, .18))),
}
for lado in ("izq", "der"):
    ANCLAJES["ojo_"+lado] = ("ojo_"+lado, (0, -.046, 0), ((-.10, .10), (-.065, .04), (-.10, .105)))
    ANCLAJES["hombro_"+lado] = ("brazo_"+lado, (0, 0, .08), ((-.22, .22), (-.24, .24), (-.23, .20)))
    ANCLAJES["mano_"+lado] = ("brazo_"+lado, (0, 0, -.59), ((-.23, .23), (-.26, .26), (-.22, .23)))

# La caja exterior deja sitio para copas, adornos y capas largas. Al menos una
# pieza debe alcanzar el cuerpo, con holgura para el pelo, la ropa y los biseles.
CONTACTO = {
    "cabeza": ((-.32, .32), (-.32, .32), (-.5, .08)),
    "espalda": ((-.39, .39), (-.08, .06), (-.4, .39)),
    "ojo": ((-.07, .07), (-.025, .04), (-.07, .07)),
    "cuello": ((-.40, .40), (-.28, .28), (-.10, .085)),
    "cintura": ((-.41, .41), (-.23, .23), (-.11, .11)),
    "hombro": ((-.19, .19), (-.19, .19), (-.14, .06)),
    "mano": ((-.19, .19), (-.19, .19), (-.13, .13)),
}


def _ficha(dato):
    claves(dato, ("slug", "descripcion", "punto_anclaje"))
    punto = dato["punto_anclaje"]
    if not isinstance(punto, str) or punto not in ANCLAJES:
        raise ValueError("punto_anclaje desconocido")
    if not isinstance(dato["descripcion"], str) or not dato["descripcion"].strip():
        raise ValueError("Falta la descripción del accesorio")
    ficha = {"punto_anclaje": punto}
    if punto == "cabeza":
        texto = (dato["slug"] + " " + dato["descripcion"][:500]).lower().replace("_", " ")
        ficha["cubre_rostro"] = bool(re.search(r"\b(casco|m[áa]scara)\b", texto))
    return ficha


def _instrucciones(ficha):
    punto = ficha["punto_anclaje"]
    zona = punto.split("_")[0]
    guia = {
        "cabeza": ("Origen en la coronilla. Cabeza de 0.50 m por lado, ojos en (±0.105,-0.295,-0.235). "
                   "Copia también el booleano cubre_rostro de la ficha. Cuando es falso, por delante "
                   "de Y=-0.20 deja todo por encima de Z=-0.325 para no tapar la boca."),
        "espalda": "Origen en el centro de la superficie trasera. Una mochila ocupa Y=0 a 0.25, Z=-0.30 a 0.30.",
        "ojo": "Origen delante de la pupila. Parche típico de 0.165 x 0.035 x 0.14 centrado en cero.",
        "cuello": "Origen entre los hombros. Cuello sobre un torso de 0.78 de ancho y 0.38 de fondo.",
        "cintura": "Origen dentro de la cintura. El torso mide 0.78 de ancho y 0.38 de fondo.",
        "hombro": "Origen en el borde superior del brazo de 0.34 de ancho y fondo.",
        "mano": "Origen en el centro de la mano de 0.34 de ancho y fondo y 0.22 de alto.",
    }[zona]
    return f"""Diseña un accesorio low-poly. Copia punto_anclaje de la ficha y añade piezas,
lista de 1 a 24 objetos con estas claves exactas, sin código ni campos extra:
{{"forma":"cubo","posicion":[0,0,0],"rotacion":[0,0,0],"escala":[0.08,0.02,0.07],
"color":"#234567","rugosidad":0.55}}. Formas: {', '.join(FORMAS)}. Toro y cinta son aros en XY.
Color #RRGGBB, rugosidad 0.1 a 0.95. Posición del centro en metros, rotación XYZ en grados
entre -180 y 180, escala = dimensiones completas XYZ en metros, mínimo 0.004 cada una.
Z arriba, frente -Y. Incluso giradas, las piezas deben caber por completo en estos intervalos
de X,Y,Z: {json.dumps(ANCLAJES[punto][2])}. {guia} Al menos una debe tocar esta caja de anclaje
XYZ: {json.dumps(CONTACTO[zona])}. Evita piezas flotantes o totalmente ocultas."""


def _caja(pieza):
    # Semiextensiones de la caja rotada: |Rz Ry Rx| por las semidimensiones.
    x, y, z = map(radians, pieza["rotacion"])
    cx, cy, cz = cos(x), cos(y), cos(z)
    sx, sy, sz = sin(x), sin(y), sin(z)
    filas = ((cz*cy, cz*sy*sx-sz*cx, cz*sy*cx+sz*sx),
             (sz*cy, sz*sy*sx+cz*cx, sz*sy*cx-cz*sx),
             (-sy, cy*sx, cy*cx))
    for centro, fila in zip(pieza["posicion"], filas):
        radio = .5 * sum(abs(coef)*d for coef, d in zip(fila, pieza["escala"]))
        yield centro-radio, centro+radio


def validar_accesorio(receta):
    claves(receta, ("punto_anclaje", "piezas"), ("cubre_rostro",))
    punto = receta["punto_anclaje"]
    if not isinstance(punto, str) or punto not in ANCLAJES:
        raise ValueError("punto_anclaje desconocido")
    if "cubre_rostro" in receta and (punto != "cabeza" or type(receta["cubre_rostro"]) is not bool):
        raise ValueError("cubre_rostro solo admite un booleano en cabeza")
    piezas = receta["piezas"]
    if not isinstance(piezas, list) or not 1 <= len(piezas) <= 24:
        raise ValueError("Se requieren de 1 a 24 piezas")
    contacto = CONTACTO[punto.split("_")[0]]
    toca_anclaje = False
    for i, p in enumerate(piezas):
        claves(p, ("forma", "posicion", "rotacion", "escala", "color", "rugosidad"))
        if p["forma"] not in FORMAS:
            raise ValueError(f"piezas[{i}].forma debe ser una de {FORMAS}")
        color_hex(p["color"], f"piezas[{i}].color")
        numero(p["rugosidad"], .1, .95, f"piezas[{i}].rugosidad")
        for campo, minimo, maximo in (("posicion", -1.2, 1.2), ("rotacion", -180, 180), ("escala", .004, 1.59)):
            vector = p[campo]
            if not isinstance(vector, list) or len(vector) != 3:
                raise ValueError(f"piezas[{i}].{campo} requiere tres números XYZ")
            for v in vector:
                numero(v, minimo, maximo, f"piezas[{i}].{campo}")
        caja = list(_caja(p))
        if all(b >= bajo and a <= alto for (a, b), (bajo, alto) in zip(caja, contacto)):
            toca_anclaje = True
        for eje, (a, b), (minimo, maximo) in zip("XYZ", caja, ANCLAJES[punto][2]):
            if a < minimo-1e-6 or b > maximo+1e-6:
                raise ValueError(f"piezas[{i}] ocupa {eje}=[{a:.3f},{b:.3f}], límite [{minimo},{maximo}]")
        if (punto == "cabeza" and not receta.get("cubre_rostro")
                and caja[1][0] < -.20 and caja[2][0] < -.325):
            raise ValueError(f"piezas[{i}] invade la zona reservada a la boca")
    if not toca_anclaje:
        raise ValueError(f"Ninguna pieza alcanza la zona de contacto de {punto}")


def catalogo_accesorios(escenas=(), cabecera=None):
    # El campo singular heredado 'accesorio' conserva su propio catálogo.
    return CatalogoRecetas("accesorios", DISPOSITIVOS.union(SLOTS),
                           validar_accesorio, _instrucciones, _ficha, escenas, cabecera,
                           directorio=DIRECTORIO, campo_fichas="accesorios_nuevos",
                           campos_fijos=("punto_anclaje", "cubre_rostro"))


def seleccionar_accesorios(lista, catalogo):
    """Un accesorio por slot, tanto para guiones sanitizados como para JSON manual."""
    prendas = {}
    for item in lista if isinstance(lista, list) else ():
        if isinstance(item, str):
            item = {"nombre": item}
        if not isinstance(item, dict):
            continue
        slug = slug_valido(item.get("nombre") or item.get("tipo") or item.get("slug"))
        slot = SLOTS.get(slug)
        if not slot and catalogo and slug not in catalogo.fallidas:
            datos = catalogo.datos(slug)
            if datos:
                slot = datos["punto_anclaje"]
        if slot == "ojos" and ("ojo_izq" in prendas or "ojo_der" in prendas):
            continue
        if slot in ("ojo_izq", "ojo_der") and "ojos" in prendas:
            continue
        if slot and slot not in prendas:
            prenda = prendas[slot] = {"nombre": slug}
            if slug in SLOTS and item.get("color"):
                prenda["color"] = item["color"]
    return prendas


def _construir(partes, slug, receta):
    from .vestuario import Prenda

    punto = receta["punto_anclaje"]
    padre, origen, _ = ANCLAJES[punto]
    with Prenda(partes, slug) as prenda:
        raiz = prenda.objeto("Acc_" + slug, partes[padre], origen)
        raiz["accesorio"] = slug
        raiz["punto_anclaje"] = punto
        raiz.empty_display_size = .035
        if punto.startswith("ojo_"):
            # El parpadeo escala el ojo. Conservar la escala mundial de la cabeza.
            raiz.constraints.new("COPY_SCALE").target = partes["cabeza"]
        for i, pieza in enumerate(receta["piezas"]):
            prenda.pieza(raiz, f"{slug}_{i}", **pieza)


def aplicar_accesorio_generado(partes, slug, catalogo):
    return catalogo.aplicar(slug, lambda receta: _construir(partes, slug, receta))

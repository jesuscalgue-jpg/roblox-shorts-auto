"""Completar fichas desde referencias de instancia antes de filtrar los catálogos."""
import re

from .animaciones import listar_animaciones, normalizar_animacion
from .escenarios.metadatos import ALIAS_ESCENARIOS, ESCENARIOS_CANONICOS
from .expresiones import listar_expresiones
from .generador_modelos import listar_generados, slug_valido
from .props import normalizar_nombre_prop


def _lista(valor):
    return valor if isinstance(valor, list) else []


def _separar_criaturas(escena):
    """Un monstruo descrito en el reparto tampoco debe acabar con rig humano o de perro."""
    criaturas = list(_lista(escena.pop("criaturas", None)))
    for campo in ("personajes", "mascotas"):
        otros = []
        for p in _lista(escena.get(campo)):
            if isinstance(p, dict) and (p.get("clase") or p.get("tipo")) in ("criatura", "monstruo"):
                criaturas.append(p)
            else:
                otros.append(p)
        if criaturas and campo in escena:
            escena[campo] = otros
    if not criaturas:
        return
    suelo = list(_lista(escena.get("props_escena") or escena.get("props") or escena.get("objetos_escena")))
    for p in criaturas:
        if not isinstance(p, dict):
            continue
        tipo = p.get("tipo") if p.get("tipo") not in ("criatura", "monstruo") else None
        slug = slug_valido(p.get("nombre_slug") or p.get("slug") or tipo or p.get("nombre"))
        if slug:
            suelo.append(dict(p, tipo=slug, clase="criatura", id=p.get("id") or p.get("nombre") or slug))
    escena["props_escena"] = suelo


def completar_fichas(escenas, cabecera=None, *, inferir_lugares=True):
    """No inventar instancias desde un objetivo huérfano. Solo referencias de tipo/acción."""
    cabecera = dict(cabecera or {})
    fuentes = [cabecera, *escenas]
    campos = ("props_nuevos", "animaciones_nuevas", "expresiones_nuevas", "escenarios_nuevos")
    existentes = {}
    for campo in campos:
        cabecera[campo] = list(_lista(cabecera.get(campo)))
        existentes[campo] = {slug_valido(d.get("nombre_slug") or d.get("slug")): d
                             for origen in fuentes for d in _lista(origen.get(campo)) if isinstance(d, dict)}
    modelos, gestos, caras, _ = (existentes[c] for c in campos)
    conocidos = set(listar_generados())
    animaciones = dict(listar_animaciones())
    expresiones = listar_expresiones()

    def declarar(campo, slug, **datos):
        if not slug or slug in existentes[campo]:
            return
        clave = "nombre_slug" if campo == "props_nuevos" else "slug"
        ficha = {clave: slug, "descripcion": f"{slug.replace('_', ' ')}. {contexto}", **datos}
        cabecera[campo].append(ficha)
        existentes[campo][slug] = ficha

    def modelo(nombre, ubicacion, datos):
        slug = slug_valido(nombre)
        if not slug or normalizar_nombre_prop(slug) or slug in modelos or slug in conocidos:
            return
        opciones = {k: datos[k] for k in ("clase", "color_principal", "tamano_aprox_metros", "descripcion")
                    if k in datos}
        declarar("props_nuevos", slug, ubicacion=ubicacion, **opciones)

    for escena in escenas:
        _separar_criaturas(escena)
        contexto = str(escena.get("texto") or "")[:180]
        lugar = slug_valido(escena.get("escenario"))
        if inferir_lugares and lugar and lugar not in ALIAS_ESCENARIOS and lugar not in ESCENARIOS_CANONICOS:
            interior = re.search("cueva|laboratorio|sala|interior|cripta|tunel|bunker|biblioteca|libreria|taller", lugar)
            declarar("escenarios_nuevos", lugar, tipo="interior" if interior else "exterior",
                     momento_dia="noche" if "noche" in lugar or interior else "dia")
        nombres = set()
        for actor in _lista(escena.get("personajes")) + _lista(escena.get("vecinos")):
            if not isinstance(actor, dict):
                continue
            nombres.update(slug_valido(actor.get(k)) for k in ("id", "nombre"))
            mano = actor.get("prop_mano")
            modelo(mano.get("tipo") if isinstance(mano, dict) else mano, "mano", {})
            gesto = slug_valido(normalizar_animacion(actor.get("animacion")))
            if gesto and gesto not in animaciones and gesto not in gestos:
                avanza = bool(actor.get("destino")) and actor.get("accion") != "girar_hacia"
                declarar("animaciones_nuevas", gesto, es_desplazamiento=avanza, velocidad_aprox=1.2 if avanza else 0)
            cara = slug_valido(actor.get("expresion"))
            if cara and cara not in expresiones and cara not in caras:
                declarar("expresiones_nuevas", cara, uso=contexto)
        ids = set()
        for p in _lista(escena.get("props_escena") or escena.get("props") or escena.get("objetos_escena")):
            if isinstance(p, str):
                modelo(p, "suelo", {})
            elif isinstance(p, dict):
                ids.add(slug_valido(p.get("id")))
                modelo(p.get("tipo"), "suelo", p)
                gesto = slug_valido(p.get("animacion"))
                if gesto and gesto in gestos:
                    p.setdefault("descripcion_animacion", gestos[gesto].get("descripcion", ""))
        for e in _lista(escena.get("eventos_visuales")) or [escena.get("evento_visual")]:
            if not isinstance(e, dict):
                continue
            actor = slug_valido(e.get("objetivo") or e.get("actor"))
            if (e.get("tipo") == "interactuar_prop" and e.get("accion") != "soltar"
                    and actor and actor in nombres and slug_valido(e.get("prop")) not in ids):
                modelo(e.get("prop"), "mano", {})
    return cabecera

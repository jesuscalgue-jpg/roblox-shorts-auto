"""Modelos reutilizables. La lectura del catálogo no requiere Blender ni SDK externos."""
import ast
import json
import math
import os
from pathlib import Path
import re
import tempfile
import time
import unicodedata
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from .presupuesto_groq import VENTANA, espera_429, limitar_salida


DIRECTORIO = Path(__file__).resolve().parent / "generados"
_FALLIDOS = set()


def slug_valido(valor):
    if not isinstance(valor, str):
        return None
    slug = valor.strip().lower().replace(" ", "_").replace("-", "_")
    if (re.fullmatch(r"[a-z][a-z0-9_]{0,63}", slug) and slug not in ("ninguno", "none", "null")
            and not re.fullmatch(r"con|aux|prn|nul|(?:com|lpt)[1-9]", slug)):
        return slug
    return None


def listar_generados():
    if DIRECTORIO.resolve() != DIRECTORIO:
        return []
    return sorted({p.stem for p in DIRECTORIO.glob("*") if p.suffix in (".json", ".py")
                   and p.is_file() and not p.is_symlink() and slug_valido(p.stem) == p.stem})


def normalizar_slug_entidad(valor):
    """Convierte nombres con tildes, espacios o signos (ej. 'dragón_luz') a un slug ASCII válido."""
    if not isinstance(valor, str):
        return None
    limpio = valor.strip().lower()
    if not 1 <= len(limpio) <= 96:
        return None
    sin_tildes = "".join(
        c for c in unicodedata.normalize("NFD", limpio) if not unicodedata.combining(c)
    )
    slug = re.sub(r"[^a-z0-9]+", "_", sin_tildes).strip("_")
    if not slug or slug in ("ninguno", "none", "null"):
        return None
    if not slug[0].isalpha():
        slug = f"entidad_{slug}"
    slug = slug[:64].rstrip("_")
    if re.fullmatch(r"con|aux|prn|nul|(?:com|lpt)[1-9]", slug):
        slug = f"prop_{slug}"
    return slug_valido(slug)


_PATRON_PORTAL = re.compile(
    r"\b(portal\w*|umbral\w*|vortice\w*|brecha\w*|grieta\w*|fisura\w*|agujero_negro)\b"
)
_PATRON_CRIATURA = re.compile(
    r"\b(criatura\w*|monstruo\w*|drag[oó]?n\w*|bestia\w*|tit[aá]?n\w*|gigante\w*|coloso\w*|"
    r"g[oó]?lem\w*|serpiente\w*|alien\w*|kraken\w*|dinosaurio\w*|lobo\w*|ara[nñ]a\w*|"
    r"demonio\w*|espectro\w*|fantasma\w*|f[eé]?nix\w*|hidra\w*|ogro\w*|troll\w*|"
    r"guardi[aá]?n\w*|mutante\w*|leviat[aá]?n\w*|quimera\w*|minotauro\w*|gusano\w*)\b"
)
_PATRON_RELIQUIA = re.compile(
    r"\b(reliquia\w*|amuleto\w*|talism[aá]?n\w*|orbe\w*|cristal\w*|runa\w*|cetro\w*|"
    r"artefacto\w*|t[oó]?tem\w*|altar\w*|gema\w*|grimorio\w*|grial\w*|hechiz\w*|"
    r"m[aá]gic\w*|m[ií]tic\w*|encantad\w*|maldit\w*|sagrad\w*|arcan\w*|estelar\w*|"
    r"lunar\w*|solar\w*|divin\w*)\b"
)
_COLORES_TEMATICOS = (
    (r"fuego|inferno|infierno|lava|llama|magma|ascua|volcan|piro|rojo|sangre", "#FF4500"),
    (r"luz|oro|dorad|sol|solar|divin|celest|estrella|rayo|relampago|ambar", "#FFD43B"),
    (r"hielo|agua|mar|lunar|luna|azul|cristal|aurora|glacial|escarcha|diamante", "#38BDF8"),
    (r"sombra|oscur|abismo|vacio|noche|negro|portal|dimensional|espectro|maldit|arcano", "#8B5CF6"),
    (r"bosque|selva|veneno|esmeralda|verde|musgo|planta|arbol|jade", "#22C55E"),
    (r"piedra|roca|hierro|acero|metal|golem|titan|plata|gris", "#94A3B8"),
)


def _color_por_nombre(texto):
    for patron, color in _COLORES_TEMATICOS:
        if re.search(patron, texto):
            return color
    return "#5577CC"


def clase_modelo(datos):
    clase = datos.get("clase")
    if clase in ("monstruo", "ser_vivo"):
        return "criatura"
    if clase in ("magico", "objeto_mitico", "portal", "reliquia"):
        return "mitico"
    if clase in ("criatura", "mitico", "prop"):
        return clase
    slug_txt = str(datos.get("nombre_slug") or "").lower().replace("_", " ")
    desc_txt = str(datos.get("descripcion", "")).split(". ")[0].lower().replace("_", " ")
    texto = f"{slug_txt} {desc_txt}".strip()
    if _PATRON_PORTAL.search(slug_txt) or (not _PATRON_CRIATURA.search(slug_txt) and _PATRON_RELIQUIA.search(slug_txt)):
        return "mitico"
    if _PATRON_CRIATURA.search(texto):
        return "criatura"
    return "mitico" if (_PATRON_PORTAL.search(texto) or _PATRON_RELIQUIA.search(texto)) else "prop"


def clasificar_entidad_visual(nombre, contexto="", ubicacion="suelo"):
    """Clasifica un objetivo nuevo (criatura, portal, reliquia o prop) y genera su ficha procedural."""
    slug = normalizar_slug_entidad(nombre)
    if not slug:
        return None, None
    palabras = slug.replace("_", " ")
    ctx = " ".join(str(contexto or "").split())[:180]
    color = _color_por_nombre(f"{palabras} {ctx.lower()}")
    ubic = "mano" if ubicacion == "mano" else "suelo"

    if _PATRON_PORTAL.search(palabras):
        categoria = "portal"
        clase = "mitico"
        tamano = 0.45 if ubic == "mano" else 3.2
        desc = f"Portal dimensional {palabras} con anillo energético emisivo, marco y runas brillantes"
    elif _PATRON_CRIATURA.search(palabras):
        categoria = "criatura"
        clase = "criatura"
        es_coloso = bool(re.search(r"\b(gigante\w*|coloso\w*|tit[aá]?n\w*|kraken\w*|leviat[aá]?n\w*)\b", palabras))
        tamano = 0.45 if ubic == "mano" else (4.2 if es_coloso else 3.4)
        desc = f"Criatura {palabras} articulada con cuerpo, cabeza, ojos brillantes y extremidades"
    elif _PATRON_RELIQUIA.search(palabras):
        categoria = "reliquia"
        clase = "mitico"
        tamano = 0.35 if ubic == "mano" else 1.15
        desc = f"Objeto mítico {palabras} con núcleo emisivo brillante y ornamentos mágicos"
    else:
        categoria = "prop"
        clase = "prop"
        tamano = 0.32 if ubic == "mano" else 1.05
        desc = f"Objeto 3D {palabras} con estructura definida y detalles reconocibles"

    if ctx:
        desc = f"{desc}. {ctx}"
    ficha = normalizar_ficha({
        "nombre_slug": slug,
        "clase": clase,
        "descripcion": desc,
        "tamano_aprox_metros": tamano,
        "color_principal": color,
        "ubicacion": ubic,
    })
    return categoria, ficha


def normalizar_ficha(datos):
    slug = slug_valido(datos.get("nombre_slug") or datos.get("slug")) if isinstance(datos, dict) else None
    if not slug:
        return None
    ubicacion = "mano" if datos.get("ubicacion") == "mano" else "suelo"
    try:
        tamano = float(datos.get("tamano_aprox_metros"))
    except (ValueError, TypeError, OverflowError):
        tamano = 0
    if not math.isfinite(tamano) or tamano <= 0:
        tamano = 0.35 if ubicacion == "mano" else 3.5 if clase_modelo(datos) == "criatura" else 1.0
    color = str(datos.get("color_principal", "")).strip()
    return {
        "nombre_slug": slug,
        "clase": clase_modelo(dict(datos, nombre_slug=slug)),
        "animacion": slug_valido(datos.get("animacion")) or "",
        "descripcion_animacion": str(datos.get("descripcion_animacion") or "")[:240],
        "descripcion": str(datos.get("descripcion") or slug.replace("_", " "))[:600],
        "tamano_aprox_metros": max(0.001, min(tamano, 100.0)),
        "color_principal": color if re.fullmatch(r"#[a-fA-F0-9]{6}", color) else "#5577CC",
        "ubicacion": ubicacion,
    }


def catalogo_modelos(escenas, cabecera=None):
    """Normaliza las fichas y permite citar el mismo slug en otros planos."""
    modelos = {}
    for escena in (cabecera or {}, *escenas):
        nuevos = escena.get("props_nuevos")
        if not isinstance(nuevos, list):
            escena.pop("props_nuevos", None)
            continue
        fichas = {}
        for datos in nuevos:
            ficha = normalizar_ficha(datos)
            if ficha:
                slug = ficha["nombre_slug"]
                fichas[slug] = ficha
                modelos.setdefault(slug, ficha)
        if escena is not cabecera:
            escena["props_nuevos"] = list(fichas.values())
    for slug in listar_generados():
        modelos.setdefault(slug, {"nombre_slug": slug})
    return modelos


def vincular_props(escena):
    """Completa referencias omitidas sin duplicar una instancia ya colocada."""
    actores = escena.get("personajes") or []
    suelo = escena.get("props_escena") or escena.get("objetos_escena") or escena.get("props") or []
    for ficha in escena.get("props_nuevos") or []:
        slug = ficha["nombre_slug"]
        manos = [p.get("prop_mano") or p.get("objeto_mano") or p.get("prop") for p in actores]
        if any((m.get("tipo") if isinstance(m, dict) else m) == slug for m in [*manos, *suelo]):
            continue
        if ficha["ubicacion"] == "mano":
            libre = next((p for p, m in zip(actores, manos) if not m or m == "ninguno"), None)
            if libre is not None:
                libre["prop_mano"] = slug
                continue
        # Si no quedan manos libres, conservar el objeto en el plano.
        suelo.append({"tipo": slug, "waypoint": "derecha"})
        escena["props_escena"] = suelo


def pedir_texto(prompt, *, formato_json=False):
    """Groq y Gemini por REST, también en el Python embebido de Blender."""
    errores = []
    for proveedor in ("GROQ", "GEMINI"):
        clave = os.getenv(proveedor + "_API_KEY", "").strip()
        if not clave:
            continue
        if proveedor == "GROQ":
            url = "https://api.groq.com/openai/v1/chat/completions"
            headers = {"Authorization": "Bearer " + clave}
            datos = {"model": os.getenv("GROQ_MODEL") or "openai/gpt-oss-120b",
                     "messages": [{"role": "user", "content": prompt}], "temperature": 0.2}
            if formato_json:
                datos["response_format"] = {"type": "json_object"}
        else:
            modelo = os.getenv("GEMINI_MODEL") or "gemini-3.1-flash-lite"
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent"
            headers = {"x-goog-api-key": clave}
            datos = {"contents": [{"parts": [{"text": prompt}]}]}
            if formato_json:
                datos["generationConfig"] = {"responseMimeType": "application/json"}
        try:
            headers["Content-Type"] = "application/json"
            if proveedor == "GROQ":
                entrada, salida = limitar_salida(datos["messages"], 3600, minimo=1300)
                datos["max_completion_tokens"] = salida
                if "gpt-oss" in datos["model"]:
                    datos["reasoning_effort"] = "low"
            for intento in range(3):
                if proveedor == "GROQ":
                    VENTANA.esperar(entrada + salida)
                try:
                    with urlopen(Request(url, json.dumps(datos).encode(), headers), timeout=60) as resp:
                        resultado = json.load(resp)
                    if proveedor == "GROQ":
                        VENTANA.registrar(resultado, entrada + salida)
                    break
                except HTTPError as exc:
                    if proveedor != "GROQ" or exc.code != 429 or intento == 2:
                        raise
                    espera = espera_429(exc, exc.read(512).decode(errors="replace"))
                    if espera is None:
                        espera = 12 * (intento + 1)
                    if espera > float(os.getenv("GROQ_MAX_429_WAIT_SEC", "45")):
                        raise
                    time.sleep(max(1, espera))
            if proveedor == "GROQ":
                texto = resultado["choices"][0]["message"]["content"]
            else:
                texto = "".join(p.get("text", "") for p in resultado["candidates"][0]["content"]["parts"]
                                if not p.get("thought"))
            if texto.strip():
                return texto.strip()
            raise ValueError("respuesta vacía")
        except Exception as exc:
            errores.append(f"{proveedor}: {type(exc).__name__} {getattr(exc, 'code', '')}")
    raise ConnectionError(", ".join(errores) or "faltan GROQ_API_KEY y GEMINI_API_KEY")




def _plantilla(slug, tamano, piezas):
    return (f'def crear_{slug}(coleccion, nombre="{slug}"):\n'
            '    from assets.generador_modelos import construir_modelo\n'
            f'    return construir_modelo(coleccion, nombre, {tamano!r}, {piezas!r})\n')


INSTRUCCIONES = """Modelo 3D elegante low-poly, frente -Y, arriba Z, simetría y detalles de contraste.
Objeto raíz {clase,tamano_aprox_metros,piezas} (primeros dos iguales a ficha), opcionales
flotar (altura en metros 0..2) y giro (grados/s -180..180). Entre 2 y 64 piezas, ejemplo:
{"id":"cabeza","padre":"cuerpo","forma":"esfera","centro":[0,-0.5,1],"medidas":[1,1,1],
"color":"#55AAFF","pivote":[0,0,0.7],"giro":[0,0,0],"emision":0,"metal":0}.
id snake_case único, padre anterior o raiz, forma caja|cono|cilindro|esfera|aro (en XY)|gema,
centro, medidas positivas XYZ y color #RRGGBB obligatorios. Opcionales pivote (articulación,
por defecto centro), giro Euler XYZ grados, emision 0..10, metal 0..1. Todo en el MISMO espacio
de reposo, máximo 10 unidades, se normaliza al tamaño pedido. Una pieza principal hija de raiz.
Criatura: cuerpo, cabeza hija, ojos ojo_izq y ojo_der hijos de cabeza, extremidades articuladas,
cola, alas y cuernos según especie. Pivotes en las uniones. Mítico: núcleo emisivo y ornamentos.
En arquitectura y mobiliario diferencia soporte, cuerpo y remate, con juntas, marcos, herrajes
y un detalle reconocible desde la calle. Reserva la emisión para focos y runas.
Diseña piezas móviles para el gesto pedido. Omite campos opcionales nulos, usa JSON compacto."""


def _compilar(codigo, slug, tamano_pedido=None):
    # Las fichas antiguas tienen sintaxis Python. Extraer solo los datos y
    # conservar el formato de la caché sin ejecutar ni siquiera la plantilla.
    if len(codigo) > 32000:
        raise ValueError("La función supera 32000 caracteres")
    arbol = ast.parse(codigo, filename=slug + ".py")
    patron = ast.parse(_plantilla(slug, 1, []))
    try:
        llamada = arbol.body[0].body[1].value
        tamano, piezas = map(ast.literal_eval, llamada.args[2:])
        llamada.args[2:] = patron.body[0].body[1].value.args[2:]
    except (AttributeError, IndexError, ValueError, TypeError) as exc:
        raise ValueError(f"Se esperaba la plantilla con dos argumentos literales: {exc}") from exc
    if ast.dump(arbol) != ast.dump(patron):
        raise ValueError("La función debe respetar exactamente la firma, import y return de la plantilla")
    if type(tamano) not in (int, float) or not 0.001 <= tamano <= 100:
        raise ValueError("Tamaño inválido")
    if not isinstance(piezas, list) or not 1 <= len(piezas) <= 64:
        raise ValueError("Se requieren de 1 a 64 piezas")
    medida = tamano_pedido or tamano

    def crear(coleccion, nombre=slug):
        return construir_modelo(coleccion, nombre, medida, piezas)

    return crear, _plantilla(slug, medida, piezas)


def _crear_pieza(malla, forma, centro, medidas, giro):
    import bmesh
    from mathutils import Euler, Matrix

    for vector in (centro, medidas, giro):
        if (not isinstance(vector, (list, tuple)) or len(vector) != 3
                or not all(type(v) in (int, float) and abs(v) <= 10000 for v in vector)):
            raise ValueError(f"Vector inválido: {vector!r}")
    if min(medidas) <= 0:
        raise ValueError(f"Dimensiones no positivas: {medidas!r}")
    bm = bmesh.new()
    try:
        if forma == "caja":
            bmesh.ops.create_cube(bm, size=1)
        elif forma in ("cilindro", "cono"):
            bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.5,
                                  radius2=0.5 if forma == "cilindro" else 0, depth=1)
        elif forma in ("esfera", "gema"):
            bmesh.ops.create_icosphere(bm, subdivisions=2 if forma == "esfera" else 1, radius=0.5)
        elif forma == "aro":
            # 24 secciones, ocho caras por sección. Diámetro exterior y alto unitarios.
            anillos = []
            for i in range(24):
                a = math.tau*i/24
                anillos.append([bm.verts.new(((.43+.07*math.cos(b))*math.cos(a),
                                              (.43+.07*math.cos(b))*math.sin(a), .5*math.sin(b)))
                                for b in (math.tau*j/8 for j in range(8))])
            for ant, sig in zip(anillos[-1:] + anillos[:-1], anillos):
                for j in range(8):
                    bm.faces.new((ant[j-1], sig[j-1], sig[j], ant[j]))
        else:
            raise ValueError(f"Forma desconocida: {forma!r}")
        bm.transform(Matrix.LocRotScale(centro, Euler(tuple(map(math.radians, giro))), medidas))
        bm.to_mesh(malla)
    finally:
        bm.free()


def validar_modelo(receta):
    from .recetas import claves, color_hex, numero

    if isinstance(receta, dict):
        receta.pop("nombre_slug", None)
    claves(receta, ("clase", "tamano_aprox_metros", "piezas"), ("flotar", "giro"))
    if receta["clase"] not in ("prop", "criatura", "mitico"):
        raise ValueError("clase desconocida")
    numero(receta["tamano_aprox_metros"], .001, 100, "tamano_aprox_metros")
    numero(receta.get("flotar", 0), 0, 2, "flotar")
    numero(receta.get("giro", 0), -180, 180, "giro")
    piezas = receta["piezas"]
    if not isinstance(piezas, list) or not 2 <= len(piezas) <= 64:
        raise ValueError("Se requieren 2..64 piezas")
    padres = {"raiz": None}
    for pieza in piezas:
        claves(pieza, ("id", "padre", "forma", "centro", "medidas", "color"),
               ("pivote", "giro", "metal", "emision"))
        nombre, padre = pieza["id"], pieza["padre"]
        if not nombre or slug_valido(nombre) != nombre or nombre in padres:
            raise ValueError(f"id inválido o duplicado: {nombre}")
        if not isinstance(padre, str) or padre not in padres:
            raise ValueError(f"{nombre}: padre inexistente o posterior")
        padres[nombre] = padre
        if pieza["forma"] not in ("caja", "cilindro", "cono", "esfera", "gema", "aro"):
            raise ValueError(f"{nombre}: forma desconocida")
        color_hex(pieza["color"], nombre)
        numero(pieza.get("metal", 0), 0, 1, "metal")
        numero(pieza.get("emision", 0), 0, 10, "emision")
        for campo, minimo, maximo in (("centro", -10, 10), ("medidas", .001, 10),
                                       ("pivote", -10, 10), ("giro", -360, 360)):
            if campo not in pieza:
                continue
            vector = pieza[campo]
            if not isinstance(vector, list) or len(vector) != 3:
                raise ValueError(f"{nombre}.{campo} requiere tres números")
            for x in vector:
                numero(x, minimo, maximo, f"{nombre}.{campo}")
    if receta["clase"] == "criatura":
        if (padres.get("cuerpo") != "raiz" or padres.get("cabeza") != "cuerpo"
                or not any(k.startswith("ojo") and v == "cabeza" for k, v in padres.items())
                or not any(v == "cuerpo" and k != "cabeza" for k, v in padres.items())):
            raise ValueError("Se necesita raiz > cuerpo > cabeza > ojo y un apéndice unido al cuerpo")
    if receta["clase"] == "mitico" and not any(p.get("emision") for p in piezas):
        raise ValueError("Falta un núcleo emisivo")


def construir_modelo(coleccion, nombre, tamano, piezas):
    """Adaptador para las antiguas plantillas de datos .py."""
    datos = [dict(id=f"pieza_{i}", padre="raiz", forma=f, centro=c, medidas=m, color=color, giro=g)
             for i, (f, c, m, color, g) in enumerate(piezas)]
    return _construir(coleccion, nombre, tamano, datos)


def _construir(coleccion, nombre, tamano, piezas):
    """Normaliza el volumen una sola vez. Las mallas giran en sus pivotes locales."""
    import bpy
    from mathutils import Color, Vector

    raiz = bpy.data.objects.new(nombre, None)
    objetos, mallas, materiales, mats_nuevos = [raiz], [], {}, []
    try:
        control = bpy.data.objects.new(nombre + "_movimiento", None)
        objetos.append(control)
        control.parent = raiz
        control["articulacion"] = "raiz"
        for p in piezas:
            color = p["color"]
            if not re.fullmatch(r"#[a-fA-F0-9]{6}", color):
                raise ValueError(f"Color inválido: {color!r}")
            clave = color.upper(), round(float(p.get("emision", 0)), 2), round(float(p.get("metal", 0)), 2)
            if clave not in materiales:
                firma = f"mat_gen_shared_{clave[0][1:]}_{int(round(clave[1] * 20))}_{int(round(clave[2] * 10))}"
                mat = bpy.data.materials.get(firma)
                if mat is None:
                    mat = bpy.data.materials.new(firma)
                    mat.use_nodes = True
                    rgb = Color(tuple(int(color[i:i+2], 16) / 255 for i in (1, 3, 5)))
                    mat.diffuse_color = (*rgb.from_srgb_to_scene_linear(), 1)
                    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                    bsdf.inputs["Base Color"].default_value = mat.diffuse_color
                    bsdf.inputs["Metallic"].default_value = clave[2]
                    bsdf.inputs["Roughness"].default_value = .46 - .28*clave[2]
                    bsdf.inputs["Emission Color"].default_value = mat.diffuse_color
                    bsdf.inputs["Emission Strength"].default_value = clave[1]
                    mat["_compartido"] = True
                    mats_nuevos.append(mat)
                materiales[clave] = mat
            malla = bpy.data.meshes.new(nombre)
            mallas.append(malla)
            _crear_pieza(malla, p["forma"], p["centro"], p["medidas"], p.get("giro", (0, 0, 0)))
            malla.materials.append(materiales[clave])
        vertices = [v for m in mallas for v in m.vertices]
        if not vertices or not all(math.isfinite(x) for v in vertices for x in v.co):
            raise ValueError("Geometría vacía o con coordenadas no finitas")
        bajo, alto = [Vector(tuple(fn(v.co[i] for v in vertices) for i in range(3))) for fn in (min, max)]
        if min(alto - bajo) <= 0:
            raise ValueError("Geometría sin volumen")
        origen = (alto + bajo) * .5
        origen.z = bajo.z
        escala = tamano / max(alto - bajo)
        pivotes = {"raiz": (control, origen)}
        for p, malla in zip(piezas, mallas):
            padre, base = pivotes[p["padre"]]
            pivote = Vector(p.get("pivote", p["centro"]))
            if (pivote - origen).length * escala > 2 * tamano:
                raise ValueError(f"Pivote remoto en {p['id']}")
            for v in malla.vertices:
                v.co = (v.co - pivote) * escala
            malla.update()
            if malla.validate() or not malla.polygons or any(p.area <= 0 for p in malla.polygons):
                raise ValueError("Malla con caras degeneradas")
            obj = bpy.data.objects.new(nombre + "_" + p["id"], malla)
            objetos.append(obj)
            obj.parent = padre
            obj.location = (pivote - base) * escala
            obj["articulacion"] = p["id"]
            pivotes[p["id"]] = obj, pivote
        raiz["min_local"] = tuple((bajo - origen) * escala)
        raiz["max_local"] = tuple((alto - origen) * escala)
        raiz["tipo_prop"] = nombre
        raiz["generado"] = True
        for obj in objetos:
            coleccion.objects.link(obj)
        return raiz
    except Exception:
        for obj in reversed(objetos):
            bpy.data.objects.remove(obj, do_unlink=True)
        for malla in mallas:
            bpy.data.meshes.remove(malla)
        for mat in mats_nuevos:
            if not mat.users:
                bpy.data.materials.remove(mat)
        raise


def guardar_atomico(ruta, fuente):
    ruta.parent.mkdir(parents=True, exist_ok=True)
    temporal = tempfile.NamedTemporaryFile(dir=ruta.parent, delete=False, mode="w", encoding="utf-8")
    try:
        with temporal as f:
            f.write(fuente)
        os.replace(temporal.name, ruta)
    finally:
        Path(temporal.name).unlink(missing_ok=True)


def motivo_paisaje(tipo, color):
    """Geometría compartida por hitos de paisaje y props estáticos sin proveedor."""
    piezas = []

    def pieza(nombre, forma, centro, medidas, tono, **opciones):
        piezas.append(dict(id=nombre, padre="raiz", forma=forma, centro=centro,
                           medidas=medidas, color=tono, **opciones))

    if tipo == "arbol":
        pieza("tronco", "cilindro", [0, 0, 1.65], [.7, .7, 3.3], "#674234")
        for i, s in enumerate((-1, 1)):
            pieza(f"rama_{i}", "cilindro", [s*.53, 0, 2.45], [.32, .32, 1.7],
                  "#87503A", giro=[0, s*48, 0])
            pieza(f"copa_{i}", "esfera", [s*1.14, 0, 3.45+i*.36], [2.4, 2.6, 2.2],
                  ("#287A58", color)[i])
            pieza(f"raiz_{i}", "gema", [s*.41, -.15, .26], [1.32, .65, .56], "#774635")
        pieza("corona", "esfera", [0, .1, 4.65], [3.05, 2.9, 2.65], color)
        pieza("brote", "gema", [-.32, -.3, 5.37], [2.42, 2.22, 1.72], "#93CD5E")
    elif tipo == "portal":
        for i in range(3):
            pieza(f"escalon_{i}", "caja", [0, 0, .14+i*.28], [5.4-i*.38, 1.9-i*.24, .28],
                  ("#302B59", "#9584B8", "#40366B")[i])
        for i, s in enumerate((-1, 1)):
            pieza(f"pilar_{i}", "cilindro", [s*2, 0, 2.32], [.66, .66, 3.1], "#494173")
            pieza(f"capitel_{i}", "caja", [s*2, 0, 3.82], [.87, .87, .26], "#EAAF54", metal=.55)
            pieza(f"aguja_{i}", "gema", [s*2, 0, 4.53], [.75, .75, 1.32], color, emision=1.6)
        for i, (diametro, tono) in enumerate(((4.18, "#E4A84A"), (3.64, color))):
            pieza(f"arco_{i}", "aro", [0, -.12, 2.72], [diametro, diametro, .48],
                  tono, giro=[90, 0, 0], emision=1.65*i, metal=.55)
        pieza("clave", "gema", [0, -.34, 4.76], [.82, .72, 1.37], color, emision=1.4)
    else:
        raise ValueError(f"Motivo desconocido: {tipo}")
    return piezas


def modelo_local(ficha):
    """Rescate reproducible por clase y rasgos. No publicar como receta definitiva."""
    piezas = []
    color = ficha["color_principal"]
    clase = ficha["clase"]
    texto = (ficha["nombre_slug"] + " " + ficha["descripcion"]).lower()
    receta = dict(clase=clase, tamano_aprox_metros=ficha["tamano_aprox_metros"], piezas=piezas)

    def agregar(nombre, padre, forma, centro, medidas, tono=color, **opciones):
        piezas.append(dict(id=nombre, padre=padre, forma=forma, centro=centro,
                           medidas=medidas, color=tono, **opciones))

    oro, luz, oscuro = "#FFA937", "#55FFF5", "#151238"
    if clase == "prop" and ficha.get("ubicacion") == "suelo" and "arbol" in ficha["nombre_slug"].split("_"):
        receta["piezas"] = motivo_paisaje("arbol", color)
    elif clase == "criatura":
        agregar("cuerpo", "raiz", "esfera", [0, 0, 1.08], [1.32, 1.32, 1.52])
        agregar("pecho", "cuerpo", "esfera", [0, -.26, 1], [1.06, 1, 1.24], "#FFF1C3")
        agregar("cabeza", "cuerpo", "esfera", [0, -.24, 2], [1.8, 1.32, 1.38], pivote=[0, 0, 1.6])
        agregar("hocico", "cabeza", "esfera", [0, -.8, 1.8], [1.05, .72, .52], "#FFF1C3")
        agregar("cola", "cuerpo", "cono", [0, 1, .84], [.62, .68, 1.6],
                pivote=[0, .35, .78], giro=[-72, 0, 0])
        for lado, s in (("izq", -1), ("der", 1)):
            agregar("pata_"+lado, "cuerpo", "esfera", [s*.41, -.15, .34], [.66, .91, .68],
                    pivote=[s*.4, 0, .65])
            agregar("brazo_"+lado, "cuerpo", "esfera", [s*.68, -.28, 1.04], [.45, .48, .85],
                    pivote=[s*.54, 0, 1.32], giro=[-30, -s*18, 0])
            agregar("ojo_"+lado, "cabeza", "esfera", [s*.39, -.78, 2.13], [.4, .27, .49], oscuro)
            agregar("chispa_"+lado, "ojo_"+lado, "esfera", [s*.39-.06, -.9, 2.22], [.13]*3, luz, emision=2)
            agregar("narina_"+lado, "hocico", "esfera", [s*.21, -1.12, 1.88], [.09, .06, .12], oscuro)
            if re.search("drag|cuerno|demon|bestia", texto):
                agregar("cuerno_"+lado, "cabeza", "cono", [s*.58, -.12, 2.65], [.42, .4, .91],
                        oro, giro=[-12, s*19, 0], metal=.45)
            if re.search("ala|drag|volad|vuela|ave|murci", texto):
                agregar("ala_"+lado, "cuerpo", "gema", [s*1.12, .33, 1.44], [1.74, .19, .93],
                        "#AC78FF", pivote=[s*.4, .25, 1.13], giro=[0, -s*32, 0])
                for i in range(3):
                    agregar(f"pluma_{lado}_{i}", "ala_"+lado, "cono",
                            [s*(.87+.34*i), .31, 1.51+.16*i], [.44, .21, 1.12-.08*i],
                            "#6D49C7", giro=[0, s*(20+12*i), 0])
    elif clase == "mitico":
        portal = "portal" in texto
        agregar("nucleo", "raiz", "aro" if portal else "gema", [0, 0, 1], [1.9, 1.9, .18] if portal
                else [.85, .85, 1.64], color, emision=1.6, giro=[90, 0, 0] if portal else [0]*3)
        agregar("halo", "nucleo", "aro", [0, 0, 1], [2, 2, .14], oro, giro=[90, 0, 0], metal=.85)
        for i in range(8):
            a = math.tau*i/8
            agregar(f"runa_{i}", "halo", "gema", [.93*math.cos(a), -.1, 1+.93*math.sin(a)], [.19]*3,
                    luz, emision=2)
        if not portal and ficha["ubicacion"] == "suelo":
            receta.update(flotar=.25, giro=40)
    else:
        forma = "cilindro" if re.search("reloj|rueda|motor|botella|torre|cilindro", texto) else "caja"
        agregar("base", "raiz", forma, [0, 0, .42], [1.1, .8, .84], color, metal=.3)
        agregar("tapa", "base", forma, [0, 0, .94], [1.16, .86, .22], oscuro, pivote=[0, .4, .86])
        agregar("sello", "tapa", "gema", [0, -.46, .84], [.22, .09, .34], oro, metal=.65)
    return receta


def crear_prop_generado(coleccion, datos, *, instancia=None):
    """Caché JSON por modelo. La caché .py histórica solo se lee como literales."""
    from .recetas import aplicar_individual
    from .generador_animaciones import animar_modelo

    ficha = normalizar_ficha(datos)
    if not ficha:
        raise ValueError("nombre_slug inválido")
    if instancia and slug_valido(instancia.get("animacion")):
        # Pedir la anatomía necesaria antes de construir el rig del primer plano.
        ficha["animacion"] = slug_valido(instancia["animacion"])
        if instancia.get("descripcion_animacion"):
            ficha["descripcion_animacion"] = str(instancia["descripcion_animacion"])[:240]
    slug = ficha["nombre_slug"]
    ruta = DIRECTORIO / (slug + ".json")
    antigua = ruta.with_suffix(".py")
    raiz = None
    if (not ruta.exists() and DIRECTORIO.resolve() == DIRECTORIO and antigua.is_file()
            and not antigua.is_symlink()):
        try:
            with antigua.open(encoding="utf-8") as f:
                crear, _ = _compilar(f.read(32001), slug)
            raiz = crear(coleccion)
        except Exception as exc:
            print(f"[Props] Caché antigua inválida para {slug}: {exc}")

    def construir(receta):
        nonlocal raiz
        validar_modelo(receta)
        if not ruta.exists() and (receta["clase"] != ficha["clase"]
                                  or receta["tamano_aprox_metros"] != ficha["tamano_aprox_metros"]):
            raise ValueError("Respeta clase y tamano_aprox_metros de la ficha")
        tamano = (ficha["tamano_aprox_metros"] if "tamano_aprox_metros" in datos
                  else receta["tamano_aprox_metros"])
        raiz = _construir(coleccion, slug, tamano, receta["piezas"])
        raiz["clase"] = receta["clase"]
        raiz["flotar"] = receta.get("flotar", 0.)
        raiz["giro"] = receta.get("giro", 0.)

    if raiz is None and not aplicar_individual(ruta, "Modelos", ficha, INSTRUCCIONES, construir, _FALLIDOS):
        print(f"[Props] {slug}: diseño local de emergencia, sin guardar.")
        construir(modelo_local(ficha))
    animar_modelo(raiz, ficha, DIRECTORIO / "gestos")
    return raiz

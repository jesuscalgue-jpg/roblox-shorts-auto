"""Atuendos de PersonajeBase. El proveedor solo elige colores y detalles predefinidos."""
from pathlib import Path

from .accesorios import listar_accesorios
from .recetas import CatalogoRecetas, DISPOSITIVOS, claves, color_hex, numero


DIRECTORIO = Path(__file__).resolve().parent / "ropa_generada"
ATUENDOS = listar_accesorios()["torso"]
PATRONES = ("liso", "rayas_horizontales", "rayas_verticales", "chaleco", "chaqueta")
INSTRUCCIONES = f"""Diseña un atuendo Roblox. Respeta este esquema exacto y los tipos del ejemplo:
{{"torso":{{"color_base":"#A82030","color_secundario":"#FFF5DD","patron":"rayas_horizontales",
"tiene_cinturon":true,"color_cinturon":"#573624","tiene_botones":true,"color_botones":"#EFBA46"}},
"brazos":{{"color_mangas":"#A82030","manga_corta":false}},
"piernas":{{"color_pantalon":"#243652","botas":true,"color_botas":"#442212"}},"rugosidad":0.65}}
Todos los colores son #RRGGBB. Solo patron es opcional, elige entre {', '.join(PATRONES)}.
Contrasta las rayas o los paneles con la base. Rugosidad de 0.1 a 0.95
(metal 0.2, cuero 0.45, tela 0.7). Sin otros campos."""


def _ficha(dato):
    claves(dato, ("slug", "descripcion", "estilo", "colores_sugeridos"))
    for campo in ("descripcion", "estilo"):
        if not isinstance(dato[campo], str) or not dato[campo].strip():
            raise ValueError(f"{campo} debe ser un texto no vacío")
    colores = dato["colores_sugeridos"]
    if not isinstance(colores, list) or len(colores) > 10:
        raise ValueError("colores_sugeridos debe ser una lista de hasta 10 colores")
    for color in colores:
        color_hex(color, "colores_sugeridos")
    return {"estilo": dato["estilo"][:120], "colores_sugeridos": colores}


def validar_ropa(receta):
    claves(receta, ("torso", "brazos", "piernas", "rugosidad"))
    numero(receta["rugosidad"], .1, .95, "rugosidad")
    for zona, colores, opciones in (
        ("torso", ("color_base", "color_secundario", "color_cinturon", "color_botones"),
         ("tiene_cinturon", "tiene_botones")),
        ("brazos", ("color_mangas",), ("manga_corta",)),
        ("piernas", ("color_pantalon", "color_botas"), ("botas",)),
    ):
        datos = receta[zona]
        claves(datos, (*colores, *opciones), ("patron",) if zona == "torso" else ())
        for campo in colores:
            color_hex(datos[campo], f"{zona}.{campo}")
        for campo in opciones:
            if type(datos[campo]) is not bool:
                raise ValueError(f"{zona}.{campo} debe ser booleano")
    if receta["torso"].get("patron", "liso") not in PATRONES:
        raise ValueError(f"patron debe ser uno de {PATRONES}")


def catalogo_ropa(escenas=(), cabecera=None):
    return CatalogoRecetas("ropa", DISPOSITIVOS.union(ATUENDOS), validar_ropa, INSTRUCCIONES,
                           _ficha, escenas, cabecera, directorio=DIRECTORIO,
                           campo_fichas="ropa_nueva", campos_fijos=())


def _rayas(malla, secundario, horizontal):
    """Dividir la propia camiseta evita solapamientos y conserva los biseles del rig."""
    import bmesh

    malla.materials.append(secundario)
    eje = 2 if horizontal else 0
    normal = (0, 0, 1) if horizontal else (1, 0, 0)
    inicio, paso = (0, .1) if horizontal else (-.39, .0975)
    bm = bmesh.new()
    try:
        bm.from_mesh(malla)
        for i in range(1, 8):
            punto = tuple(c*(inicio+i*paso) for c in normal)
            bmesh.ops.bisect_plane(bm, geom=[*bm.verts, *bm.edges, *bm.faces],
                                   plane_co=punto, plane_no=normal, dist=.00001)
        for cara in bm.faces:
            banda = int((cara.calc_center_median()[eje]-inicio)/paso)
            cara.material_index = min(7, banda) % 2
        bm.to_mesh(malla)
    finally:
        bm.free()


def _vestir(partes, slug, receta):
    from .vestuario import Prenda

    torso = partes["torso"]
    t, b, p = receta["torso"], receta["brazos"], receta["piernas"]
    r = receta["rugosidad"]
    with Prenda(partes, slug) as ropa:
        camiseta = ropa.vestir(torso, t["color_base"], r)
        patron = t.get("patron", "liso")
        secundario = t["color_secundario"]
        if patron.startswith("rayas_"):
            _rayas(camiseta, ropa.material(secundario, r), patron == "rayas_horizontales")
        elif patron in ("chaleco", "chaqueta"):
            ancho = .23 if patron == "chaleco" else .315
            for signo in (-1, 1):
                x = signo*(.368-ancho/2)
                ropa.pieza(torso, "Panel", (x, -.195, .4), (ancho, .038, .74), secundario, r)
                ropa.pieza(torso, "Solapa", (signo*.12, -.219, .611), (.076, .026, .32),
                           secundario, r, rotacion=(0, signo*29, 0))
        if t["tiene_cinturon"]:
            ropa.pieza(torso, "Cinturon", (0, 0, .108), (.81, .453, .103),
                       t["color_cinturon"], min(r, .5), bisel=.032)
            ropa.pieza(torso, "Hebilla", (0, -.23, .108), (.14, .032, .095), t["color_botones"], .24)
            ropa.pieza(torso, "InteriorHebilla", (0, -.248, .108), (.092, .01, .048),
                       t["color_cinturon"], r)
        if t["tiene_botones"]:
            for z in (.25, .385, .52, .655):
                ropa.pieza(torso, "Boton", (0, -.201, z), (.045, .045, .025), t["color_botones"],
                           min(.35, r), forma="cilindro", rotacion=(90, 0, 0))
        for lado in ("izq", "der"):
            brazo = ropa.vestir(partes["brazo_" + lado], b["color_mangas"], r)
            if b["manga_corta"]:
                # Desplazar solo la costura manga/piel del brazo bicolor, nunca el pivote.
                for v in brazo.vertices:
                    if abs(v.co.z + .48) < .001:
                        v.co.z = -.205
                brazo.update()
            pierna = partes["pierna_" + lado]
            ropa.vestir(pierna, p["color_pantalon"], r)
            if p["botas"]:
                cuero = p["color_botas"], min(.5, r)
                ropa.pieza(pierna, "Bota", (0, 0, -.687), (.375, .4, .322), *cuero, bisel=.035)
                ropa.pieza(pierna, "VueltaBota", (0, 0, -.544), (.39, .42, .061), *cuero)
                ropa.pieza(pierna, "Puntera", (0, -.048, -.776), (.38, .447, .148), *cuero, bisel=.043)


def aplicar_ropa(partes, slug, catalogo):
    return catalogo.aplicar(slug, lambda receta: _vestir(partes, slug, receta))

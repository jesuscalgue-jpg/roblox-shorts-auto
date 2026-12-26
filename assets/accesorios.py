"""Ropa y accesorios en coordenadas locales de PersonajeBase (Blender 5.3).

    from assets.accesorios import aplicar_accesorio, quitar_accesorios

    aplicar_accesorio(adulto, "gafas_sol")
    aplicar_accesorio(nino, "gorro_lana", "rojo")
    aplicar_accesorio(nino, "mochila_espalda", "#0369A1")
    quitar_accesorios(nino, "cabeza")

El catálogo se puede consultar desde Python sin cargar Blender. Cada accesorio
tiene un Empty propio. No se usa la selección ni se cambia el fotograma.
"""

from collections.abc import Mapping
from math import isclose, isfinite, pi

try:
    import bpy
except ImportError:
    bpy = None

if bpy is not None:
    from crear_modelo_base import agregar_bevel_suave, crear_caja_mesh, crear_material
    from .pelos import COLORES_PELO


# RGB lineal, como COLORES_PELO. Se pueden añadir colores antes de vestir al actor.
COLORES_ACCESORIOS = {
    "negro": (.016, .012, .010),
    "blanco": (.91, .94, 1.0),
    "crema": (.96, .82, .60),
    "gris": (.34, .38, .44),
    "grafito": (.035, .047, .072),
    "azul": (.10, .22, .58),
    "azul_marino": (.025, .060, .16),
    "celeste": (.20, .64, .93),
    "turquesa": (.02, .54, .52),
    "verde": (.044, .38, .17),
    "rojo": (.78, .046, .066),
    "granate": (.33, .022, .055),
    "rosa": (.94, .18, .42),
    "morado": (.36, .088, .66),
    "naranja": (.97, .25, .038),
    "amarillo": (.99, .70, .062),
    "dorado": (.96, .56, .075),
    "marron": (.26, .112, .046),
}

# slot -> (anclaje real, prendas y sus colores predeterminados)
_SLOTS = {
    "cabeza": ("slot_cabeza", {
        "sombrero_elegante": "grafito", "gorro_lana": "rojo",
        "gorra_atras": "azul", "corona": "dorado",
    }),
    "ojos": ("cabeza", {
        "gafas_normales": "marron", "gafas_sol": "grafito", "venda_ojo": "negro",
    }),
    "orejas": ("cabeza", {"auriculares": "morado"}),
    "boca": ("cabeza", {"mascarilla": "celeste"}),
    "espalda": ("torso", {"mochila_espalda": "azul", "capa": "rojo"}),
    "cuello": ("torso", {"bufanda": "turquesa", "corbata": "granate"}),
    "torso": ("torso", {"chaleco": "verde", "chaqueta_abierta": "azul_marino"}),
}
_CATALOGO = {nombre: (slot, padre, color) for slot, (padre, prendas) in _SLOTS.items()
             for nombre, color in prendas.items()}
_MARCA = "accesorio_modular"
_GORRA = "visibilidad_gorra_base"


def listar_accesorios():
    """Devuelve un diccionario independiente de slots y nombres disponibles."""
    return {slot: tuple(prendas) for slot, (_, prendas) in _SLOTS.items()}


def _rgb(color):
    if isinstance(color, str):
        nombre = color.strip().lower()
        if nombre in COLORES_ACCESORIOS:
            color = COLORES_ACCESORIOS[nombre]
        elif bpy is not None and nombre in COLORES_PELO:
            color = COLORES_PELO[nombre]
        elif nombre.startswith("#") and len(nombre) == 7:
            # Entrada web sRGB, como en los constructores del escenario.
            rgb = (int(nombre[i:i+2], 16)/255 for i in (1, 3, 5))
            color = tuple(v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb)
        else:
            raise ValueError(f"Color desconocido: {color!r}")
    if not isinstance(color, (tuple, list)) or len(color) not in (3, 4):
        raise ValueError("Usa un nombre, #RRGGBB o una tupla RGB lineal")
    valores = tuple(float(v) for v in color[:3])
    if not all(isfinite(v) and 0 <= v <= 1 for v in valores):
        raise ValueError("Los canales RGB deben estar entre 0 y 1")
    return valores


def _partes(personaje):
    if bpy is None:
        raise RuntimeError("Para vestir a un personaje se necesita Blender")
    raiz = personaje.get("root") if isinstance(personaje, Mapping) else personaje
    if isinstance(raiz, bpy.types.Collection):
        raiz = next((o for o in raiz.all_objects if o.get("parte") == "root"), None)
    if not isinstance(raiz, bpy.types.Object):
        raise ValueError("Se necesita la raíz o las partes de PersonajeBase")
    descendientes = raiz.children_recursive
    partes = {o["parte"]: o for o in descendientes if "parte" in o}
    for pieza, superior in (("torso", raiz), ("cabeza", partes.get("torso")),
                            ("slot_cabeza", partes.get("cabeza"))):
        if pieza not in partes or partes[pieza].parent != superior:
            raise ValueError(f"Falta el anclaje de PersonajeBase para {pieza}")
    prendas = [o for o in descendientes if o.get(_MARCA) == "raiz"]
    return partes, prendas


def _seguir_pelo(obj, eje, pelo, expresion, **rutas):
    """Drivers simples de Blender. El pelo puede cambiar de malla después.

    Las coordenadas de bound_box son locales a Slot_Cabeza. El escalado del
    niño ya está en los padres. No hacen falta callbacks ni scripts de escena.
    """
    if pelo is None:
        return
    canal, indice = eje
    driver = obj.driver_add(canal, indice).driver
    for nombre, ruta in dict(rutas, oculto="hide_render").items():
        variable = driver.variables.new()
        variable.name = nombre
        variable.type = "SINGLE_PROP"
        variable.targets[0].id = pelo
        variable.targets[0].data_path = ruta
    driver.expression = expresion


def _ajustar_cabeza(raiz, pelo, base=0.0):
    # Slot_Cabeza coincide con la coronilla. Hundir el borde en el pelo,
    # especialmente en peinados altos, sin escalar otra vez al niño.
    raiz.location.z = base - .025
    raiz.scale = (1.025, 1.025, .94)
    _seguir_pelo(raiz, ("location", 2), pelo,
                 f"{base} + (-0.025 if oculto else max(-0.025, cima * 0.65 - 0.035))",
                 cima="bound_box[6][2]")
    for i in (0, 1):
        _seguir_pelo(raiz, ("scale", i), pelo,
                     "1.025 if oculto else min(1.20, max(1.025, ancho / 0.275))",
                     ancho="bound_box[6][0]")


def ajustar_gorra_base(gorra, pelo):
    # La copa de la gorra integrada empieza en Z=-0.025.
    _ajustar_cabeza(gorra, pelo, base=.025)


class _Prenda:
    """Geometría en el espacio del anclaje. Usa los constructores del adulto."""

    def __init__(self, nombre, slot, ancla, color):
        self.coleccion = ancla.users_collection[0]
        self.color = color
        self.materiales = {}
        self.raiz = bpy.data.objects.new("Acc_"+nombre, None)
        self.raiz.empty_display_type = "PLAIN_AXES"
        self.raiz.empty_display_size = .06
        self.raiz[_MARCA] = "raiz"
        self.raiz["accesorio"] = nombre
        self.raiz["slot"] = slot
        self.raiz.parent = ancla
        self.coleccion.objects.link(self.raiz)

    def material(self, color=None, rugosidad=.52):
        rgb = self.color if color is None else _rgb(color)
        clave = (rgb, rugosidad)
        if clave not in self.materiales:
            firma = (
                f"mat_acc_shared_"
                f"{int(round(rgb[0] * 200))}_{int(round(rgb[1] * 200))}_{int(round(rgb[2] * 200))}_"
                f"r{int(round(rugosidad * 10))}"
            )
            mat = bpy.data.materials.get(firma)
            if mat is None:
                mat = crear_material(firma, (*rgb, 1), roughness=rugosidad, metallic=0)
                mat[_MARCA] = True
                mat["_compartido"] = True
            self.materiales[clave] = mat
        return self.materiales[clave]

    def tono(self, factor):
        return tuple(min(1., v*factor) for v in self.color)

    def bloque(self, pieza, dimensiones, centro, color=None, bisel=.012, giro=(0, 0, 0),
               rugosidad=.52):
        # El bisel se calcula antes del escalado de los padres, como en el .blend.
        obj = crear_caja_mesh(
            self.raiz.name+"_"+pieza, dimensiones, ubicacion=centro,
            material=self.material(color, rugosidad), padre=self.raiz, coleccion=self.coleccion,
            bevel_width=min(bisel, .42*min(dimensiones)), bevel_segments=3 if bisel < .04 else 4,
        )
        obj[_MARCA] = "pieza"
        obj.rotation_euler = giro
        return obj

    def panel(self, pieza, contorno, y, fondo, color=None, bisel=.008):
        """Recorta una silueta XZ con espesor para solapas, picos y corbata."""
        n = len(contorno)
        vertices = [(x, y+dy, z) for dy in (-fondo/2, fondo/2) for x, z in contorno]
        caras = [tuple(range(n)), tuple(reversed(range(n, 2*n)))]
        for i in range(n):
            j = (i+1) % n
            caras.append((i, i+n, j+n, j))
        malla = bpy.data.meshes.new(self.raiz.name+"_"+pieza)
        malla.from_pydata(vertices, [], caras)
        malla.update()
        for cara in malla.polygons:
            cara.use_smooth = True
        obj = bpy.data.objects.new(malla.name, malla)
        obj[_MARCA] = "pieza"
        obj.parent = self.raiz
        self.coleccion.objects.link(obj)
        malla.materials.append(self.material(color))
        agregar_bevel_suave(obj, width=bisel, segments=3)
        return obj

    # Cabeza. Z=0 coincide con la cara inferior de cada modelo.
    def sombrero_elegante(self):
        self.bloque("Ala", (.735, .682, .054), (0, 0, .027), bisel=.021)
        self.bloque("Copa", (.544, .498, .249), (0, .012, .156), bisel=.052)
        self.bloque("Cinta", (.558, .514, .068), (0, .012, .098), "granate", .023)
        self.bloque("Hebilla", (.092, .021, .068), (.138, -.248, .098), "dorado")
        self.bloque("Hueco", (.053, .012, .035), (.138, -.26, .098), "granate")

    def gorro_lana(self):
        self.bloque("Punto", (.571, .567, .215), (0, 0, .163), bisel=.074, rugosidad=.62)
        self.bloque("Dobladillo", (.61, .606, .114), (0, 0, .057), self.tono(.77),
                    .037, rugosidad=.62)
        for i in range(-4, 5):
            self.bloque("Canale", (.029, .016, .075), (.057*i, -.302, .058),
                        bisel=.007, rugosidad=.62)
        self.bloque("Etiqueta", (.085, .022, .064), (.15, -.314, .059), "crema")
        self.bloque("Pompón", (.144, .144, .133), (0, 0, .324), "crema", .048, rugosidad=.62)

    def gorra_atras(self, original):
        # Conservar la visera, la insignia y los modificadores de Accesorio_Gorra.
        # Copiar también la malla evita recolorear la gorra del personaje.
        gorra = original.copy()
        gorra.name = self.raiz.name+"_Visera"
        gorra.data = original.data.copy()
        del gorra["parte"]
        if _GORRA in gorra:
            del gorra[_GORRA]
        gorra[_MARCA] = "pieza"
        gorra.parent = self.raiz
        gorra.animation_data_clear()
        self.coleccion.objects.link(gorra)
        gorra.hide_viewport = gorra.hide_render = False
        gorra.rotation_euler.z = pi
        gorra.location.z = -min(v.co.z for v in gorra.data.vertices)
        gorra.data.materials[0] = self.material()
        gorra.data.materials[1] = self.material("dorado")
        self.bloque("Ajustador", (.24, .034, .051), (0, -.284, .056), self.tono(.62))
        for x in (-.048, 0, .048):
            self.bloque("Ojal", (.017, .008, .016), (x, -.303, .056), "grafito")

    def corona(self):
        self.bloque("Diadema", (.503, .489, .09), (0, 0, .045), bisel=.027)
        self.bloque("Ribete", (.517, .502, .025), (0, 0, .024), self.tono(.78))
        for lado in (-1, 1):
            for i, x in enumerate((-.163, 0, .163)):
                z = .248 if i == 1 else .199
                self.panel("Punta", [(x-.082, .073), (x+.082, .073), (x, z)],
                           .206*lado, .064)
                self.bloque("Gema", (.058, .031, .058), (x, .244*lado, .1),
                            "rojo" if i == 1 else "turquesa", .009, (0, pi/4, 0))
            self.bloque("PuntaLateral", (.055, .113, .113), (.217*lado, 0, .109),
                        giro=(pi/4, 0, 0))

    # Cara. Las pupilas y sus brillos alcanzan Y=-.28. La montura normal
    # es hueca para que el parpadeo y las miradas sigan siendo visibles.
    def _patillas(self, z):
        for s in (-1, 1):
            self.bloque("Bisagra", (.059, .022, .026), (s*.212, -.294, z))
            self.bloque("Patilla", (.022, .115, .022), (s*.238, -.245, z))

    def gafas(self, sol):
        self._patillas(.278)
        self.bloque("Puente", (.058, .025, .023), (0, -.299, .276))
        for s in (-1, 1):
            x = s*.105
            for borde in (-1, 1):
                self.bloque("Aro", (.175, .024, .019), (x, -.30, .265+borde*.064))
                self.bloque("Lateral", (.020, .024, .122), (x+borde*.078, -.30, .265))
            if sol:
                self.bloque("Lente", (.148, .017, .115), (x, -.297, .265),
                            "azul_marino", .008)
                for dx, altura in ((-.036, .081), (-.011, .046)):
                    self.bloque("Reflejo", (.012, .006, altura), (x+dx, -.307, .276),
                                (.14, .26, .39), .002, (0, .44, 0))
            else:
                self.bloque("Remache", (.018, .008, .015), (s*.203, -.306, .278), "dorado")

    def venda_ojo(self):
        self._patillas(.292)
        self.bloque("Parche", (.175, .04, .142), (-.105, -.298, .265), bisel=.017)
        self.bloque("Costura", (.11, .012, .016), (-.105, -.32, .235), self.tono(2.2))
        self.bloque("Banda", (.31, .019, .025), (.049, -.29, .316), giro=(0, -.20, 0))
        self.bloque("Extremo", (.023, .021, .06), (.198, -.288, .32))

    def mascarilla(self):
        self.bloque("Tela", (.333, .051, .132), (0, -.282, .121), bisel=.021, rugosidad=.62)
        for z in (.094, .128, .162):
            self.bloque("Pliegue", (.27, .01, .010), (0, -.309, z), self.tono(.74))
        for s in (-1, 1):
            for z in (.079, .16):
                self.bloque("Elastico", (.129, .017, .014), (s*.195, -.235, z), "blanco",
                            giro=(0, 0, s*.78))

    def auriculares(self, pelo):
        # La diadema va por la nuca, por debajo de la coleta. Así queda libre
        # la coronilla para un gorro o corona incluso con el peinado afro.
        for s in (-1, 1):
            self.bloque("Almohadilla", (.061, .197, .208), (s*.283, 0, .24),
                        "grafito", .025, rugosidad=.62)
            self.bloque("Copa", (.058, .178, .177), (s*.333, 0, .24), bisel=.024)
            self.bloque("Insignia", (.017, .072, .072), (s*.366, 0, .24), "crema",
                        giro=(pi/4, 0, 0))
            self.bloque("Brazo", (.043, .30, .042), (s*.283, .173, .162), self.tono(.66),
                        giro=(-.21, 0, 0))
        self.bloque("Nuca", (.605, .046, .044), (0, .323, .132), self.tono(.66))
        _seguir_pelo(self.raiz, ("scale", 0), pelo,
                     "1 if oculto or base > -0.15 else min(1.23, max(1, ancho / 0.25))",
                     base="bound_box[0][2]", ancho="bound_box[6][0]")

    # Torso local: frente en -.19, espalda en +.19, hombro en Z=.80.
    # Reservar la zona superior al pelo largo de la cabeza infantil.
    def mochila_espalda(self):
        self.bloque("Bolsa", (.505, .221, .555), (0, .318, .395), bisel=.054, rugosidad=.62)
        self.bloque("Bolsillo", (.402, .084, .231), (0, .451, .28), self.tono(.69), .031)
        self.bloque("Cremallera", (.333, .018, .021), (0, .495, .341), "crema")
        self.bloque("Tirador", (.023, .017, .05), (-.128, .504, .323), "dorado")
        self.bloque("Parche", (.089, .018, .089), (0, .43, .535), "crema",
                    giro=(0, pi/4, 0))
        for s in (-1, 1):
            self.bloque("Correa", (.077, .063, .49), (s*.18, .211, .406), "grafito")
            self.bloque("Asa", (.031, .031, .084), (s*.079, .277, .695), "grafito")
        self.bloque("Agarre", (.19, .035, .034), (0, .277, .736), "grafito")

    def capa(self):
        self.bloque("Canesu", (.716, .072, .129), (0, .225, .676), self.tono(.73), .023)
        # Cinco paños con distinta inclinación y un borde de color en el bajo.
        for i in range(-2, 3):
            y = .358 + .019*(i % 2)
            z = .097 + .019*abs(i)
            giro = (.23, -.052*i, 0)
            self.bloque("Pliegue", (.196, .052, 1.174), (i*.161, y, z),
                        self.tono(.81 if i % 2 else 1), .019, giro, .62)
            self.bloque("Bajo", (.197, .059, .048), (i*.161+.028*i, y+.127, z-.53),
                        "dorado", .01, giro)

    def bufanda(self):
        self.bloque("Vuelta", (.793, .121, .119), (0, -.251, .698), bisel=.037, rugosidad=.62)
        for s in (-1, 1):
            self.bloque("Costado", (.021, .405, .093), (s*.393, -.045, .705), bisel=.009)
        self.bloque("Nudo", (.144, .085, .132), (.135, -.31, .678), self.tono(.77), .034)
        self.bloque("Cola", (.142, .052, .367), (.155, -.284, .459), bisel=.018,
                    giro=(0, -.12, 0), rugosidad=.62)
        for z in (.312, .348):
            self.bloque("Raya", (.144, .012, .018), (.155-(z-.459)*.12, -.311, z), "crema",
                        giro=(0, -.12, 0))

    def corbata(self):
        self.panel("Pala", [(0, .114), (.079, .2), (.033, .63), (-.033, .63), (-.079, .2)],
                   -.21, .036)
        self.panel("Nudo", [(-.036, .595), (.036, .595), (.066, .709), (-.066, .709)],
                   -.221, .056, self.tono(.77))
        for z in (.247, .298):
            self.bloque("Raya", (.121, .011, .018), (0, -.23, z), "crema",
                        giro=(0, -.32, 0))

    def chaleco(self):
        for s in (-1, 1):
            self.bloque("Frente", (.372, .054, .49), (s*.189, -.205, .294), bisel=.021)
            self.bloque("Tirante", (.182, .054, .264), (s*.242, -.205, .621),
                        bisel=.02, giro=(0, .22*s, 0))
            self.bloque("Bolsillo", (.203, .035, .145), (s*.196, -.238, .258), self.tono(.74))
            self.bloque("Solapa", (.211, .024, .044), (s*.196, -.255, .318), self.tono(1.17))
            self.bloque("Hebilla", (.044, .017, .024), (s*.196, -.274, .309), "crema")
        self.bloque("Cierre", (.029, .028, .48), (0, -.238, .292), "grafito")

    def chaqueta_abierta(self):
        for s in (-1, 1):
            self.bloque("Frente", (.263, .068, .71), (s*.248, -.205, .389), bisel=.025)
            solapa = [(.108*s, .399), (.285*s, .642), (.197*s, .756), (.11*s, .678)]
            self.panel("Solapa", solapa if s > 0 else solapa[::-1], -.251, .035, self.tono(1.65))
            self.bloque("Bolsillo", (.164, .025, .032), (s*.246, -.247, .228), self.tono(1.65),
                        giro=(0, -.20*s, 0))
            self.bloque("Bajo", (.26, .074, .059), (s*.248, -.205, .065), self.tono(.67))
        for z in (.172, .29, .408):
            self.bloque("Boton", (.031, .018, .031), (-.148, -.246, z), "dorado")


_MODELOS = {
    "gafas_normales": lambda prenda, partes: prenda.gafas(False),
    "gafas_sol": lambda prenda, partes: prenda.gafas(True),
    "gorra_atras": lambda prenda, partes: prenda.gorra_atras(partes["accesorio"]),
    "auriculares": lambda prenda, partes: prenda.auriculares(partes.get("pelo")),
}

def _eliminar(raices):
    """Retira únicamente geometría marcada por este módulo en el actor elegido."""
    for raiz in raices:
        piezas = [o for o in raiz.children if o.get(_MARCA) == "pieza"]
        mallas = {o.data for o in piezas}
        materiales = {mat for m in mallas for mat in m.materials if mat and mat.get(_MARCA)}
        for pieza in piezas:
            bpy.data.objects.remove(pieza, do_unlink=True)
        bpy.data.objects.remove(raiz, do_unlink=True)
        for malla in mallas:
            if not malla.users:
                bpy.data.meshes.remove(malla)
        for material in materiales:
            if not material.users and not material.get("_protegido_escena"):
                bpy.data.materials.remove(material)


def _ajustar_capas(partes, prendas):
    """Conservar la gorra integrada y ajustar el cuello al grosor de la ropa."""
    slots = {p["slot"] for p in prendas}
    gorra = partes.get("accesorio")
    if gorra is not None:
        if "cabeza" in slots:
            if _GORRA not in gorra:
                gorra[_GORRA] = (int(gorra.hide_render), int(gorra.hide_viewport))
            gorra.hide_render = gorra.hide_viewport = True
        elif _GORRA in gorra:
            gorra.hide_render, gorra.hide_viewport = map(bool, gorra[_GORRA])
            del gorra[_GORRA]
    for prenda in prendas:
        if prenda["slot"] == "cuello":
            prenda.location.y = -.082 if "torso" in slots else 0


def aplicar_accesorio(personaje, nombre_accesorio, color=None, es_nino=False, *, exclusivo=True):
    """Viste a un adulto o niño y devuelve el Empty del accesorio.

    Acepta las partes de cargar_personaje, la raíz de crear_nino o la colección
    PersonajeBase. Por defecto reemplaza solo el mismo slot. exclusivo=False
    permite superponer intencionadamente prendas del mismo slot.

    color admite nombres de las dos paletas, #RRGGBB o una tupla RGB lineal.
    La escala general y la de la cabeza se heredan del rig. es_nino permite
    indicar proporciones infantiles en personajes personalizados.
    """
    if nombre_accesorio not in _CATALOGO:
        raise ValueError(f"Accesorio desconocido: {nombre_accesorio!r}")
    slot, padre, defecto = _CATALOGO[nombre_accesorio]
    rgb = _rgb(defecto if color is None else color)
    partes, prendas = _partes(personaje)
    if nombre_accesorio == "gorra_atras" and "accesorio" not in partes:
        raise ValueError("No se encontró la gorra original de PersonajeBase")
    infantil = es_nino or all(isclose(s, 1.2, abs_tol=1e-5) for s in partes["cabeza"].scale)
    nueva = _Prenda(nombre_accesorio, slot, partes[padre], rgb)
    try:
        if nombre_accesorio in _MODELOS:
            _MODELOS[nombre_accesorio](nueva, partes)
        else:
            getattr(nueva, nombre_accesorio)()
        if slot == "cabeza":
            _ajustar_cabeza(nueva.raiz, partes.get("pelo"))
        elif infantil and slot in ("espalda", "cuello"):
            # Dejar espacio bajo la nuca del niño al inclinar la cabeza.
            nueva.raiz.location.z -= .028
    except Exception:
        _eliminar([nueva.raiz])
        raise

    # Solo después de construir con éxito se sustituye la prenda anterior.
    if exclusivo:
        anteriores = [p for p in prendas if p["slot"] == slot]
        prendas = [p for p in prendas if p["slot"] != slot]
        _eliminar(anteriores)
    _ajustar_capas(partes, [*prendas, nueva.raiz])
    return nueva.raiz


def quitar_accesorios(personaje, slot=None):
    """Quita un slot, 'cara' (ojos, orejas y boca) o todo y devuelve la cantidad.

    No elimina peinados, props de mano ni accesorios externos al módulo.
    """
    if slot is None:
        elegidos = set(_SLOTS)
    elif slot == "cara":
        elegidos = {"ojos", "orejas", "boca"}
    elif slot in _SLOTS:
        elegidos = {slot}
    else:
        raise ValueError(f"Slot desconocido: {slot!r}")
    partes, prendas = _partes(personaje)
    retirar = [p for p in prendas if p["slot"] in elegidos]
    conservar = [p for p in prendas if p["slot"] not in elegidos]
    _eliminar(retirar)
    _ajustar_capas(partes, conservar)
    return len(retirar)

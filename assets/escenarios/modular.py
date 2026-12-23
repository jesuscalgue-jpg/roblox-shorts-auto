"""Construcción determinista de las piezas permitidas. Las fachadas miran hacia -Y local."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from ..generador_escenarios import ALTURA_MINIMA, ZONA_LIBRE, validar_escenario
from .constructores import (
    construir_arbol_lowpoly, construir_arbusto, construir_banco_urbano, construir_farola,
    construir_lampara_colgante, construir_macetero_urbano, construir_planta_maceta,
    crear_material_solido, crear_tejado_prisma, crear_texto_3d, parsear_color,
)


def _materiales(receta):
    p = receta["paleta"]
    noche = receta["momento_dia"] == "noche"
    materiales = {}

    def mat(nombre, color, rugosidad, metal=0, brillo=0):
        materiales[nombre] = crear_material_solido(
            "Mod_" + nombre, color, roughness=rugosidad, metallic=metal,
            emission_strength=brillo, reutilizar=False)

    for k in ("suelo", "acera", "fachada", "secundaria", "techo", "marco", "acento"):
        mat(k, p[k], .78 if k in ("suelo", "acera") else .55)
    for k, factor in (("losa_clara", 1.16), ("losa_oscura", .86)):
        mat(k, tuple(min(c*factor, 1) for c in parsear_color(p["suelo"])[:3]), .71)
    mat("piedra", "#EEE2CA", .8)
    mat("madera", "#995130", .5)
    mat("metal", "#243850", .3, .64)
    mat("laton", "#FFBF53", .27, .5)
    mat("hierba", "#60B779", .89)
    mat("hoja", "#238167", .61)
    mat("colina", "#55AA88", .9)
    mat("monte", "#5795AB", .9)
    mat("flor", "#FF6387", .48)
    mat("cristal", "#FFBC64" if noche else "#5CA2CD", .14, .18, 1.65 if noche else .12)
    mat("vidrio", "#E1814A" if noche else "#3A79AC", .17, .24, .65 if noche else .05)
    mat("reflejo", "#FFE6A5" if noche else "#B8EEFF", .12, .08, 1.2 if noche else .24)
    mat("luz", "#FFD48A", .28, brillo=2.2 if noche else .5)
    return materiales


def _transformacion(lado, centro, distancia):
    return {
        "fondo": ((centro, distancia, 0), 0),
        "izquierda": ((-distancia, centro, 0), math.pi/2),
        "derecha": ((distancia, centro, 0), -math.pi/2),
        "frente": ((centro, -distancia, 0), math.pi),
    }[lado]


class _Modulo:
    """Unir detalles contiguos para que la cámara no evalúe cientos de cajas por fotograma."""

    def __init__(self, col, mats, nombre, lado="fondo", centro=0, distancia=0):
        self.col, self.mats, self.nombre = col, mats, nombre
        self.origen, self.giro = _transformacion(lado, centro, distancia)
        self.partes = {}

    def bloque(self, grupo, material, tam, pos, giro_x=0):
        self.partes.setdefault(grupo, []).append((material, tam, pos, giro_x))

    def rotulo(self, texto, ancho, z, y=-.2):
        if not texto:
            return
        self.bloque("Cartel", "laton", (ancho, .11, .65), (0, y, z))
        self.bloque("Cartel", "metal", (ancho-.08, .08, .56), (0, y-.05, z))
        posicion = Vector(self.origen) + Matrix.Rotation(self.giro, 3, 'Z') @ Vector((0, y-.1, z))
        crear_texto_3d(self.nombre + "_Rotulo", texto.upper(), min(.41, ancho/(len(texto)+1)),
                      posicion, self.mats["luz"], self.col, rotacion=(math.pi/2, 0, self.giro),
                      extrude=.007, bevel_depth=.002)

    def crear(self, bisel=.018):
        for grupo, piezas in self.partes.items():
            nombre = self.nombre + "_" + grupo
            mesh = bpy.data.meshes.new(nombre)
            indices = {}
            bm = bmesh.new()
            try:
                for mat, tam, pos, giro in piezas:
                    if mat not in indices:
                        indices[mat] = len(indices)
                        mesh.materials.append(self.mats[mat])
                    matriz = Matrix.Translation(pos) @ Matrix.Rotation(giro, 4, 'X') @ Matrix.Diagonal((*tam, 1))
                    verts = bmesh.ops.create_cube(bm, size=1, matrix=matriz)["verts"]
                    for cara in {f for v in verts for f in v.link_faces}:
                        cara.material_index = indices[mat]
                bm.to_mesh(mesh)
            finally:
                bm.free()
            obj = bpy.data.objects.new(nombre, mesh)
            obj.location = self.origen
            obj.rotation_euler.z = self.giro
            self.col.objects.link(obj)
            if bisel:
                mod = obj.modifiers.new("Cantos", "BEVEL")
                mod.width, mod.segments = bisel, 1


def _ventana(m, x, z, ancho, alto, jardin=False):
    b = m.bloque
    b("Ventanas", "marco", (ancho+.18, .16, alto+.18), (x, -.075, z))
    b("Ventanas", "vidrio" if x < 0 else "cristal", (ancho, .05, alto), (x, -.16, z))
    b("Ventanas", "reflejo", (ancho-.04, .02, alto*.16), (x, -.187, z+alto*.4))
    b("Ventanas", "marco", (.065, .07, alto), (x, -.195, z))
    b("Ventanas", "marco", (ancho, .065, .065), (x, -.195, z+alto*.15))
    base = z-alto/2-.1
    b("Ventanas", "piedra", (ancho+.34, .33, .12), (x, -.15, base))
    if jardin:
        b("Jardineras", "madera", (ancho+.1, .41, .26), (x, -.34, base+.12))
        b("Jardineras", "hoja", (ancho, .35, .18), (x, -.35, base+.3))
        for i in range(5):
            b("Jardineras", "flor" if i%2 else "laton", (.13, .14, .13),
              (x+(i-2)*ancho*.2, -.47, base+.42-.06*(i%2)))


def _puerta(m):
    b = m.bloque
    b("Puerta", "marco", (1.72, .24, 2.82), (0, -.12, 1.41))
    b("Puerta", "madera", (1.42, .1, 2.66), (0, -.235, 1.33))
    b("Puerta", "cristal", (1.13, .04, 1.32), (0, -.29, 1.75))
    b("Puerta", "acento", (1.13, .05, .58), (0, -.29, .6))
    b("Puerta", "laton", (.1, .1, .42), (.53, -.36, 1.14))
    b("Dintel", "techo", (2.02, .44, .16), (0, -.2, 2.85))


def _edificio(m, p, color, estilo, lejano=False):
    w, d, h = p["ancho"], p["fondo"], p["alto"]
    b = m.bloque
    b("Cuerpo", color, (w, d, h), (0, d/2, h/2))
    b("Zocalo", "piedra", (w+.06, d+.18, .4), (0, d/2, .2))
    b("Cornisa", "marco", (w+.16, d+.28, .18), (0, d/2, h-.2))
    b("Cornisa", "techo", (w+.32, d+.44, .22), (0, d/2, h))
    if p["pieza"] == "casa":
        pos = Vector(m.origen) + Matrix.Rotation(m.giro, 3, 'Z') @ Vector((0, d/2, h+.1))
        tejado = crear_tejado_prisma(m.nombre + "_Tejado", w+.36, d+.5, 1.25, pos, m.mats["techo"], m.col)
        tejado.rotation_euler.z = m.giro
        b("Chimenea", "secundaria", (.52, .55, 1.45), (.3*w, d*.72, h+.68))
        b("Chimenea", "marco", (.67, .7, .14), (.3*w, d*.72, h+1.4))
    _puerta(m)
    for s in (-1, 1):
        _ventana(m, s*w*.31, 1.68, w*.235, 1.58, estilo == "jardineras")
        b("Pilastras", "marco", (.18, .16, h-.56), (s*(w/2-.12), -.045, h/2-.02))
    niveles = 2 if h >= 8.6 else 1
    for piso in range(niveles):
        z = 3.6 + (piso+.5)*(h-3.85)/niveles
        for x in (-w*.31, 0, w*.31):
            _ventana(m, x, z, w*.19, 1.32, estilo in ("jardineras", "toldos") and x != 0)
    b("Friso", "marco", (w+.08, .3, .15), (0, -.12, 3.57))
    m.rotulo(p.get("rotulo"), w*.72, 3.24, -.35)
    if estilo in ("toldos", "industrial"):
        for i in range(13):
            material = ("acento" if i%2 else "piedra") if estilo == "toldos" else ("metal" if i%2 else "laton")
            x = (i-6)*w/13
            b("Toldo", material, (w/13, .8, .09), (x, -.44, 2.75), .27)
            b("Toldo", material, (w/13, .08, .17), (x, -.81, 2.57))
    m.crear(0 if lejano else .018)


def _pieza(m, p, color, estilo):
    if p["pieza"] in ("casa", "edificio"):
        _edificio(m, p, color, estilo)
        return
    w, d, h = p["ancho"], p["fondo"], p["alto"]
    b = m.bloque
    if p["pieza"] == "valla":
        for z in (.24*h, .74*h):
            b("Travesanos", "madera", (w, d/2, .09), (0, d*.75, z))
        n = round(w/.35)
        for i in range(n):
            b("Tablas", "marco", (.16, d/2, h), ((i-(n-1)/2)*w/n, d/4, h/2))
    else:
        b("Cuerpo", color, (w, d, h), (0, d/2, h/2))
        b("Zocalo", "techo", (w+.08, d+.12, .16), (0, d/2, .08))
        b("Remate", "madera" if p["pieza"] == "mostrador" else "marco",
          (w+.24, d+.28, .14), (0, d/2, h-.03))
        b("Filete", "laton", (w+.04, d+.05, .06), (0, d/2, h-.21))
        if p["pieza"] == "muro":
            _panel(m, 0, h*.44, w*.74, h*.55, estilo)
        elif p["pieza"] == "mostrador":
            for s in (-1, 1):
                b("Caja", "metal", (.44, .3, .16), (s*w*.34, d*.5, h+.12))
                b("Caja", "cristal", (.38, .08, .29), (s*w*.34, d*.5, h+.31), -.22)
    m.rotulo(p.get("rotulo"), min(w*.91, 4), h*.54 if p["pieza"] == "mostrador" else h+.39, -.22)
    m.crear()


def _panel(m, x, z, w, h, estilo):
    b = m.bloque
    b("Panel", "madera", (w, .16, h), (x, -.08, z))
    b("Panel", "techo", (w-.14, .04, h-.14), (x, -.17, z))
    if estilo == "libreria":
        for j in range(3):
            base = z-h*.45+j*h*.3
            b("Baldas", "madera", (w, .52, .07), (x, -.26, base))
            for i in range(12):
                alto = h*(.15+.032*((i+j)%4))
                mat = ("secundaria", "acento", "piedra", "laton", "hoja")[(i+2*j)%5]
                b("Libros", mat, (w*.065, .24, alto), (x+(i-5.5)*w*.074, -.32, base+.03+alto/2))
    else:
        for i, mat in enumerate(("secundaria", "acento", "laton", "marco", "fachada")):
            b("Relieve", mat, (w*.15, .12, h*(.4+.11*((i+2)%4))), (x+(i-2)*w*.17, -.23, z))


def _suelo(col, mats, exterior):
    m = _Modulo(col, mats, "Suelo")
    b = m.bloque
    b("Base", "hierba" if exterior else "suelo", (180, 180, .2), (0, 0, -.125))
    b("Acera", "acera", (32, 58, .08), (0, -13, -.052))
    # Juntas finas y losas a matajunta. No hay relieves que interfieran con los pies.
    b("Juntas", "techo", (12, 47, .04), (0, -17.5, -.029))
    for j in range(47):
        y = 5.5-j
        for i in range(8):
            x = -5.25+1.5*i
            if j%2:
                x += .75
                if i == 0:
                    b("Losas", "suelo", (.735, .984, .04), (-5.625, y, -.02))
                if i == 7:
                    b("Losas", "suelo", (.735, .984, .04), (5.625, y, -.02))
                    continue
            tono = (i*3+j*5+i*j)%11
            mat = "losa_clara" if tono < 3 else "losa_oscura" if tono > 8 else "suelo"
            b("Losas", mat, (1.485, .984, .04), (x, y, -.02))
    # Mosaicos transversales en los accesos, por fuera de la acción principal.
    for y in (5.45, -6.55, -15.55, -24.55):
        for dy in (-.43, .43):
            b("Mosaico", "piedra", (10.95, .11, .018), (0, y+dy, -.004))
        for i in range(-9, 10):
            b("Mosaico", ("techo", "acera", "acento", "acera")[i%4],
              (.54, .58, .018), (i*.575, y, -.004))
    for s in (-1, 1):
        b("Cenefa", "piedra", (.16, 47, .02), (s*5.7, -17.5, -.005))
        b("Cenefa", "acento", (.055, 47, .02), (s*5.52, -17.5, -.005))
        if exterior:
            b(f"Cesped_{s}", "hierba", (1.4, 48, .09), (s*7.9, -17, .01))
        for i in range(24):
            b(f"Bordillos_{s}", "piedra" if i%2 else "acera", (.28, 1.975, .12), (s*6.8, 6-i*2, .02))
    for j in range(8):
        for i in range(20):
            b("Paseo", "acera" if (i+j)%3 else "piedra", (1.3, 1.04, .05),
              ((i-9.5)*1.32, 6.55+j*1.065, -.025))
    m.crear(0)


def _barrio(col, mats):
    # Cada hilera cubre hasta las esquinas de las contiguas. El lado de cámara
    # se cierra lejos para que quepan también las tomas de multitud en vertical.
    for lado, distancia, inicio, n in (("fondo", 16, -12, 5), ("frente", 40, -12, 5),
                                       ("izquierda", 16, -36, 7), ("derecha", 16, -36, 7)):
        for i in range(n):
            m = _Modulo(col, mats, f"Fondo_{lado}_{i}", lado, inicio+i*8, distancia)
            p = {"pieza": "edificio", "ancho": 8, "fondo": 4, "alto": (8.35, 9.8, 7.6, 9.2)[i%4]}
            _edificio(m, p, ("secundaria", "fachada", "acera")[i%3], "galeria", lejano=True)
    # Colinas facetadas escalonadas detrás de la segunda fila para las tomas altas.
    for i, x in enumerate(range(-48, 49, 12)):
        mesh = bpy.data.meshes.new("Colina")
        bm = bmesh.new()
        try:
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1)
            bm.to_mesh(mesh)
        finally:
            bm.free()
        mesh.materials.append(mats["monte" if i%2 else "colina"])
        obj = bpy.data.objects.new("Colina", mesh)
        obj.location = (x, 30+9*(i%2), 0)
        obj.scale = (14, 9, (11, 16, 13, 18)[i%4])
        col.objects.link(obj)


def _sala(col, mats, estilo):
    for lado, dist, centro, ancho in (("fondo", 10.5, 0, 21), ("frente", 34, 0, 21),
                                      ("izquierda", 10.5, -11.75, 44.5), ("derecha", 10.5, -11.75, 44.5)):
        m = _Modulo(col, mats, "Sala_" + lado, lado, centro, dist)
        b = m.bloque
        b("Pared", "fachada", (ancho, .36, 7.5), (0, .18, 3.75))
        b("Arrimadero", "secundaria", (ancho, .19, 1.25), (0, -.04, .625))
        for z, mat, alto in ((.1, "techo", .2), (1.26, "marco", .1), (6.6, "techo", .28),
                             (6.82, "luz", .09), (7.28, "marco", .42)):
            b("Molduras", mat, (ancho, .42, alto), (0, -.1, z))
        cantidad = 5 if lado in ("fondo", "frente") else 9
        for i in range(cantidad):
            x = (i-cantidad//2)*ancho/cantidad
            if i == cantidad//2 and lado in ("fondo", "frente"):
                _puerta(m)
                _ventana(m, 0, 4.77, 2.85, 2.1)
            elif i%2:
                _ventana(m, x, 3.64, 2.55, 3.46, estilo == "jardineras")
            else:
                _panel(m, x, 3.55, 3, 3.56, estilo)
            b("Pilastras", "marco", (.32, .36, 6.4), (x+ancho/cantidad*.48, -.07, 3.2))
        m.crear()
    # Techo perimetral abierto sobre los actores para no bloquear los picados.
    m = _Modulo(col, mats, "Techo")
    m.bloque("Galeria", "secundaria", (21, 4.65, .25), (0, 8.22, 7.4))
    for s in (-1, 1):
        m.bloque(f"Lateral_{s}", "secundaria", (3.5, 40, .25), (s*8.75, -14, 7.4))
    for i in range(-4, 5):
        m.bloque("Vigas", "madera", (.16, 4.65, .21), (i*2.35, 8.22, 7.21))
    m.crear()


def _decorar(col, receta):
    exterior = receta["tipo"] == "exterior"
    noche = receta["momento_dia"] == "noche"
    acento = receta["paleta"]["acento"]
    for s in (-1, 1):
        if exterior:
            for i, y in enumerate((-10, -3.2, 4.45)):
                variante = "pino_bloque" if receta["estilo"] == "industrial" else "frondoso"
                construir_arbol_lowpoly(f"Arbol_{s}_{i}", s*7.92, y, col, escala=1.48+.12*(i%2),
                                        con_frutos=i == 2, variante=variante)
            for i, (x, y) in enumerate(((7.8, -6.4), (4.1, 6.95))):
                construir_farola(f"Farola_{s}_{i}", s*x, y, 0, col, con_luz=noche)
            construir_banco_urbano(f"Banco_{s}", s*7.36, .12, col, rot_z_deg=-90*s)
            construir_macetero_urbano(f"Jardinera_{s}", s*2.46, 7.24, col, largo=1.65, color_flor=acento)
            for i, x in enumerate((5.25, 6.35)):
                construir_arbusto(f"Arbusto_{s}_{i}", s*x, 7.46, 0, col, escala=1.28, color_flor=acento)
            for i, y in enumerate((-1.55, 1.6, -8.26)):
                construir_arbusto(f"Seto_{s}_{i}", s*7.88, y, .05, col, escala=1.18, color_flor=acento)
        else:
            construir_lampara_colgante(f"Lampara_{s}", s*2.35, 6.28, 7.15, 5.18, acento, col, con_luz=True)
            for i, y in enumerate((-8.2, -2.7, 3.8)):
                construir_planta_maceta(f"Maceta_{s}_{i}", s*7.28, y, 0, col, escala=1.62, color_flor=acento)
            construir_planta_maceta(f"Flores_{s}", s*3.25, 6.65, 0, col, escala=1.87, color_flor=acento)
            construir_banco_urbano(f"Banco_{s}", s*7.26, 0, col, rot_z_deg=-90*s)
    for obj in col.objects:
        if obj.type == "LIGHT":
            obj.data.energy = 185 if exterior else 440
            obj.data.color = (1, .57, .25)
            obj.data.use_shadow = False


def _comprobar_geometria(col):
    bpy.context.view_layer.update()
    xmin, xmax, ymin, ymax = ZONA_LIBRE
    for obj in col.objects:
        if obj.type not in ("MESH", "FONT"):
            continue
        xs, ys, zs = zip(*(obj.matrix_world @ Vector(v) for v in obj.bound_box))
        if max(zs) > .02 and min(xs) < xmax and max(xs) > xmin and min(ys) < ymax and max(ys) > ymin:
            raise ValueError(f"{obj.name} invade la zona central en Blender")
        if obj.name.startswith(("Casa_", "Edificio_", "Fondo_")) and obj.name.endswith("_Cuerpo"):
            if max(zs)-min(zs) < ALTURA_MINIMA-.001:
                raise ValueError(f"{obj.name} mide menos de {ALTURA_MINIMA} metros")


def construir_modular(receta):
    validar_escenario(receta)
    if "estilo" not in receta:
        receta = dict(receta, estilo="jardineras" if receta["tipo"] == "exterior" else "galeria")
    col = bpy.data.collections.new("Escenario_Modular")
    bpy.context.scene.collection.children.link(col)
    mats = _materiales(receta)
    exterior = receta["tipo"] == "exterior"
    _suelo(col, mats, exterior)
    if exterior:
        _barrio(col, mats)
    else:
        _sala(col, mats, receta["estilo"])
    anteriores = {}
    for i, p in enumerate(sorted(receta["arquitectura"], key=lambda a: (a["lado"], a["centro"]))):
        lado = p["lado"]
        m = _Modulo(col, mats, f"{p['pieza'].capitalize()}_{i}", lado, p["centro"], p["distancia"])
        if p["pieza"] in ("edificio", "casa"):
            previo = anteriores.get(lado, 0)
            if abs(previo-p["alto"]) < .3:
                p = dict(p, alto=previo+.5 if previo < 8.5 else previo-.5)
            anteriores[lado] = p["alto"]
        _pieza(m, p, "fachada" if i%2 == 0 else "secundaria", receta["estilo"])
    _decorar(col, receta)
    _comprobar_geometria(col)
    return col

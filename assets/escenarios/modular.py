"""Construcción determinista de las piezas permitidas. Las fachadas miran hacia -Y local."""
import math
import random

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from ..generador_escenarios import ALTURA_MINIMA, ZONA_LIBRE, ambiente_escenario, validar_escenario
from ..generador_modelos import _construir
from .constructores import (
    construir_arbol_lowpoly, construir_arbusto, construir_banco_urbano, construir_farola,
    construir_lampara_colgante, construir_macetero_urbano, construir_planta_maceta,
    construir_valla_tramo, crear_material_solido, crear_tejado_prisma, crear_texto_3d, parsear_color,
)


def _materiales(receta):
    p = receta["paleta"]
    noche = receta["momento_dia"] != "dia"
    magico = receta["ambiente"] == "mistico"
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
    mat("hierba", "#3A637D" if magico else "#65A65B", .89)
    mat("hoja", "#27838A" if magico else "#238157", .61)
    mat("colina", "#6F60AC" if magico else "#55AA88", .9)
    mat("monte", "#595594" if magico else "#5795AB", .9)
    mat("pino", "#184A66" if magico else "#195344", .78)
    mat("brote", "#79DEC5" if magico else "#97CA59", .8)
    mat("roca", "#50507B" if magico else "#776E6A", .82)
    mat("cuarzo", "#AC72FF", .28, .18, .75)
    mat("aura", "#55FFED", .23, .12, 2.1 if noche else 1.15)
    mat("flor", "#FF6387", .48)
    mat("cristal", "#FFBC64" if noche else "#5CA2CD", .14, .18, 1.65 if noche else .12)
    mat("vidrio", "#E1814A" if noche else "#3A79AC", .17, .24, .65 if noche else .05)
    mat("reflejo", "#FFE6A5" if noche else "#B8EEFF", .12, .08, 1.2 if noche else .24)
    mat("luz", "#FFD48A", .28, brillo=2.2 if noche else .5)
    mat("nube", "#FFD6AE" if noche else "#F5FAFF", .92, brillo=.35)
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

    def bloque(self, grupo, material, tam, pos, giro_x=0, *, giro_y=0, giro_z=0, forma="caja"):
        self.partes.setdefault(grupo, []).append((material, tam, pos, (giro_x, giro_y, giro_z), forma))

    def rotulo(self, texto, ancho, z, y=-.2):
        if not texto:
            return
        self.bloque("Cartel", "laton", (ancho, .11, .65), (0, y, z))
        self.bloque("Cartel", "metal", (ancho-.08, .08, .56), (0, y-.05, z))
        posicion = Vector(self.origen) + Matrix.Rotation(self.giro, 3, 'Z') @ Vector((0, y-.1, z))
        crear_texto_3d(self.nombre + "_Rotulo", texto.upper(), min(.41, ancho/(len(texto)+1)),
                      posicion, self.mats["luz"], self.col, rotacion=(math.pi/2, 0, self.giro),
                      extrude=.007, bevel_depth=.002)

    def crear(self, bisel=.018, padre=None):
        for grupo, piezas in self.partes.items():
            nombre = self.nombre + "_" + grupo
            mesh = bpy.data.meshes.new(nombre)
            indices = {}
            bm = bmesh.new()
            try:
                for mat, tam, pos, giro, forma in piezas:
                    if mat not in indices:
                        indices[mat] = len(indices)
                        mesh.materials.append(self.mats[mat])
                    matriz = Matrix.LocRotScale(pos, Euler(giro), tam)
                    if forma == "caja":
                        verts = bmesh.ops.create_cube(bm, size=1, matrix=matriz)["verts"]
                    elif forma == "cono":
                        verts = bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=.5,
                                                      radius2=0, depth=1, matrix=matriz)["verts"]
                    else:
                        verts = bmesh.ops.create_icosphere(bm, subdivisions=2 if forma == "esfera" else 1,
                                                           radius=.5, matrix=matriz)["verts"]
                    for cara in {f for v in verts for f in v.link_faces}:
                        cara.material_index = indices[mat]
                bm.to_mesh(mesh)
            finally:
                bm.free()
            obj = bpy.data.objects.new(nombre, mesh)
            obj.parent = padre
            obj.location = self.origen
            obj.rotation_euler.z = self.giro
            self.col.objects.link(obj)
            if bisel:
                mod = obj.modifiers.new("Cantos", "BEVEL")
                mod.width, mod.segments = bisel, 1


def detallar_casa(raiz, escala):
    """Añadir contraventanas y flores a las casas orientables de las dos calles."""
    nombre = raiz.name.removesuffix("_Root")
    mats = {"persiana": bpy.data.objects[nombre+"_Tejado"].data.materials[0]}
    for k, color in (("borde", "#343659"), ("filete", "#FFEBC4"), ("caja", "#A45632"),
                     ("verde", "#228B65"), ("flor", "#FC527E"), ("oro", "#FFC841")):
        mats[k] = crear_material_solido(k, color)
    m = _Modulo(raiz.users_collection[0], mats, nombre, distancia=-1.15*escala)

    def pieza(grupo, mat, tam, pos):
        m.bloque(grupo, mat, tuple(d*escala for d in tam), tuple(v*escala for v in pos))

    pieza("Revestimiento", "borde", (.79, .068, 1.37), (0, -.01, .685))
    pieza("Revestimiento", "oro", (.22, .025, .04), (0, -.081, .4))
    for z in (1.97, 3.36):
        pieza("Molduras", "filete", (2.76, .13, .094), (0, -.03, z))
        pieza("Molduras", "borde", (2.71, .105, .036), (0, -.025, z-.059))
    for s in (-1, 1):
        x = s*.76
        grupo = f"Jardin_{s}"
        for z in (1.36, 2.62):
            for dx in (-.365, .365):
                pieza("Persianas", "persiana", (.135, .062, .61), (x+dx, -.03, z))
                for j in (-1, 1):
                    pieza("Persianas", "borde", (.14, .03, .028), (x+dx, -.065, z+j*.19))
        pieza(grupo, "caja", (.76, .21, .16), (x, -.09, .94))
        pieza(grupo, "filete", (.79, .23, .046), (x, -.1, 1))
        pieza(grupo, "verde", (.74, .19, .092), (x, -.12, 1.06))
        for i in range(-2, 3):
            pieza(grupo, "flor" if i%2 else "oro", (.078, .08, .078), (x+i*.135, -.19, 1.12-.04*(i%2)))
    m.crear(.008, padre=raiz)


def _ventana(m, x, z, ancho, alto, jardin=False):
    b = m.bloque
    b("Ventanas", "metal", (ancho+.26, .12, alto+.27), (x, -.04, z))
    b("Ventanas", "marco", (ancho+.18, .16, alto+.18), (x, -.08, z))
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
    b("Puerta", "metal", (1.87, .15, 2.93), (0, -.07, 1.465))
    b("Puerta", "marco", (1.72, .24, 2.82), (0, -.12, 1.41))
    b("Puerta", "madera", (1.42, .1, 2.66), (0, -.235, 1.33))
    b("Puerta", "cristal", (1.13, .04, 1.32), (0, -.29, 1.75))
    b("Puerta", "acento", (1.13, .05, .58), (0, -.29, .6))
    b("Puerta", "laton", (.1, .1, .42), (.53, -.36, 1.14))
    for z in (1.4, 2.15):
        b("Puerta", "madera", (1.14, .06, .055), (0, -.31, z))
    b("Puerta", "laton", (.53, .07, .065), (0, -.32, .68))
    b("Dintel", "techo", (2.02, .44, .16), (0, -.2, 2.85))


def _reloj(m, z):
    b = m.bloque
    b("Torre", "secundaria", (2.65, 2.45, 2.86), (0, 1.48, z+1.42))
    for dz, mat, ancho in ((.28, "marco", 2.84), (2.83, "piedra", 2.88), (3.02, "techo", 3.07)):
        b("Torre", mat, (ancho, ancho-.12, .21), (0, 1.48, z+dz))
    for i in range(5):
        ancho = 2.86-i*.48
        b("Aguja", "techo", (ancho, ancho-.12, .32), (0, 1.48, z+3.26+i*.31))
    b("Aguja", "laton", (.32, .32, .82), (0, 1.48, z+4.88), forma="gema")
    for r, y, mat in ((2.18, .19, "metal"), (2.03, .11, "laton"), (1.85, .045, "piedra")):
        b("Reloj", mat, (r, .18, r), (0, y, z+1.55), forma="esfera")
    for i in range(12):
        a = i*math.pi/6
        b("Reloj", "metal", (.06, .04, .16), (.75*math.sin(a), -.03, z+1.55+.75*math.cos(a)), giro_y=a)
    for a, r in ((-1, .52), (.95, .7)):
        b("Reloj", "metal", (.085, .06, r), (.5*r*math.sin(a), -.085, z+1.55+.5*r*math.cos(a)), giro_y=a)
    b("Reloj", "laton", (.18, .1, .18), (0, -.13, z+1.55), forma="gema")


def _edificio(m, p, color, estilo, lejano=False):
    w, d, h = p["ancho"], p["fondo"], p["alto"]
    b = m.bloque
    b("Cuerpo", color, (w, d, h), (0, d/2, h/2))
    b("Zocalo", "piedra", (w+.06, d+.18, .4), (0, d/2, .2))
    b("Cornisa", "marco", (w+.16, d+.28, .18), (0, d/2, h-.2))
    b("Cornisa", "techo", (w+.32, d+.44, .22), (0, d/2, h))
    if not lejano and estilo == "toldos" and p["lado"] == "fondo" and abs(p["centro"]) < w/2:
        _reloj(m, h)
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
        if not lejano and piso == 0:
            base = z-.85
            b("Balcon", "piedra", (w*.37, .82, .14), (0, -.38, base))
            for s in (-1, 1):
                b("Balcon", "metal", (.07, .67, .065), (s*w*.17, -.44, base+.61))
            for i in range(-4, 5):
                b("Balcon", "metal", (.046, .046, .61), (w*.0425*i, -.76, base+.31))
            b("Balcon", "laton", (w*.36, .075, .075), (0, -.76, base+.61))
    b("Friso", "marco", (w+.08, .3, .15), (0, -.12, 3.57))
    m.rotulo(p.get("rotulo"), w*.72, 3.24, -.35)
    if not lejano:
        for s in (-1, 1):
            x = s*(w/2-.17)
            for z, tam, mat in ((1.88, .08, "metal"), (2.12, .4, "luz"), (2.36, .09, "metal")):
                b("Apliques", mat, (.23, .23, tam), (x, -.22, z))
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
                b("Lomos", "laton" if i%2 else "piedra", (w*.065, .017, .045),
                  (x+(i-5.5)*w*.074, -.443, base+alto*.76))
    elif estilo == "industrial":
        b("Display", "metal", (w*.93, .12, h*.93), (x, -.2, z))
        for j in range(5):
            b("Reticula", "vidrio", (w*.85, .022, .025), (x, -.265, z+(j-2)*h*.18))
        for j in range(20):
            fase = j % 10
            y = (0, 0, 0, .08, -.12, .33, -.23, 0, 0, 0)[fase]
            b("Pulso", "aura", (w*.041, .04, h*.039), (x+(j-9.5)*w*.042, -.28, z+h*y))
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


def _sendero(col, mats, magico):
    """La hojarasca y las incrustaciones tienen menos de un centímetro de relieve."""
    azar = random.Random(72)
    m = _Modulo(col, mats, "Suelo")
    b = m.bloque
    b("Pradera", "hierba", (180, 180, .2), (0, 0, -.1))
    for i in range(-10, 7):
        x = .58*math.sin(i*.65)
        b("Sendero", "suelo", (5.4+.54*math.cos(i), 3.65, .025), (x, i*1.6, -.009),
          giro_z=azar.uniform(-.26, .26), forma="esfera")
        for s in (-1, 1):
            for j in range(10):
                u, v = s*azar.uniform(1.75, 7.5)+x, i*1.6+azar.random()*1.6
                b("Hojas", azar.choice(("hoja", "brote", "colina", "suelo")),
                  (azar.uniform(.15, .55), .11, .018), (u, v, -.001), giro_z=azar.random()*3, forma="gema")
    if magico:
        for radio, ancho in ((2.93, .052), (3.4, .11), (3.63, .042)):
            for i in range(48):
                a = math.tau*i/48
                b("Circulo", "aura" if radio < 3 else "laton", (ancho, radio*.129, .01),
                  (radio*math.cos(a), radio*math.sin(a), .006), giro_z=a)
                if i%3 == 0 and radio < 3:
                    b("Sellos", "aura", (.24, .24, .01), (3.17*math.cos(a), 3.17*math.sin(a), .007),
                      giro_z=a+math.pi/4)
    m.crear(0)


def _paisaje(col, mats, magico):
    """Cerrar los cuatro lados por separado para mantener libres los rayos de cámara."""
    azar = random.Random(71)
    for lado, distancia, centro, n in (("izquierda", 17, -8, 15), ("derecha", 17, -8, 15),
                                       ("fondo", 17, 0, 11), ("frente", 31, 0, 11)):
        m = _Modulo(col, mats, "Horizonte_"+lado, lado, centro, distancia)
        b = m.bloque
        for i in range(-4, 5):
            alto = azar.uniform(18, 35)
            b("Cumbres", "monte" if i%2 else "colina", (22, 16, alto), (10*i, 17+i%2*4, 1),
              forma="esfera")
            b("Lomas", "pino", (16, 11, azar.uniform(8, 13)), (i*8, 7, 0), forma="esfera")
        for fila in range(2):
            for i in range(n):
                x = (i-n//2)*3.9+azar.uniform(-.65, .65)+fila*1.8
                y, h = fila*4+azar.random()*1.35, azar.uniform(5.2, 10.8)+fila*3
                b("Troncos", "madera", (.58, .62, h*.55), (x, y, h*.275))
                for j, mat in enumerate(("pino", "hoja", "colina" if fila else "brote")):
                    b("Copas", mat, (4.8-j*.8, 4.5-j*.8, h*.5), (x, y, h*(.42+.18*j)),
                      giro_z=i*.45, forma="cono")
        m.crear(0)
    for lado, dist, n in (("fondo", 7.7, 11), ("izquierda", 8.18, 13), ("derecha", 8.18, 13)):
        m = _Modulo(col, mats, "Sotobosque_"+lado, lado, 0 if lado == "fondo" else -4, dist)
        b = m.bloque
        for i in range(n):
            x = (i-n//2)*1.48
            if lado == "fondo" and abs(x) < 1.8:
                continue
            h = azar.uniform(.5, 1.45)
            b("Piedras", "roca", (2.1, 1.7, h), (x, .1, h*.33), giro_z=x, forma="gema")
            b("Musgo", "hoja", (1.65, 1.33, h*.63), (x, .06, h*.58), forma="esfera")
            if i%3 == 1 and lado != "fondo":
                b("Tronco", "madera", (.56, .57, 4), (x, 0, 2))
                for j, mat in enumerate(("pino", "hoja", "brote")):
                    b("Arbol", mat, (3.8-j*.43, 2.85-j*.32, 2.7), (x, 0, 3.9+j*1.06), forma="esfera")
            for j in range(6):
                u = x+(j-2.5)*.24
                z = azar.uniform(.38, .94)
                b("Helechos", "brote" if j%2 else "hoja", (.3, .26, z),
                  (u, -.84, z*.41), giro_y=(j-2.5)*.31, forma="gema")
                if j%3 == 1:
                    b("Flores", "aura" if magico else "flor", (.19, .2, .19), (u, -.84, z*.79), forma="gema")
            if magico:
                for j in range(3):
                    altura = h*(1.9 if j == 1 else 1.38)
                    b("Prismas", "aura" if j == 1 else "cuarzo", (.45, .46, altura),
                      (x+(j-1)*.43, -.35, altura*.6), giro_y=(j-1)*.34, forma="gema")
                for j in range(5):
                    b("Chispas", "luz", (.055, .055, .09),
                      (x+azar.uniform(-.7, .7), -1.14, azar.uniform(.9, 5.6)), forma="gema")
        m.crear(0)
    if magico:
        for s in (-1, 1):
            m = _Modulo(col, mats, f"Ruinas_{s}", "fondo", s*3.9, 6.05)
            b = m.bloque
            for ancho, z, alto, mat in ((1, .16, .32, "roca"), (.83, .4, .18, "laton"),
                    (.65, 2.24, 3.55, "techo"), (.85, 4, .18, "laton"), (1, 4.2, .24, "roca")):
                b("Pilar", mat, (ancho, ancho, alto), (0, .34, z))
            for j in range(3):
                b("Runas", "aura", (.18, .04, .18), (0, 0, 2.65+j*.37), giro_y=math.pi/4)
            b("Fuego", "aura", (.62, .62, 1.36), (0, .34, 4.98), forma="gema")
            m.crear()
            luz = bpy.data.lights.new(f"Fuego_{s}", "POINT")
            luz.color, luz.energy, luz.shadow_soft_size = (.18, .93, 1), 340, 1
            luz.use_shadow = False
            obj = bpy.data.objects.new(luz.name, luz)
            obj.location = (s*3.9, 6, 4.8)
            col.objects.link(obj)


def _cielo(col, mats, momento):
    azar = random.Random(24)
    for lado in ("fondo", "izquierda", "derecha", "frente"):
        m = _Modulo(col, mats, "Cielo_"+lado, lado, 0, 54 if lado == "frente" else 32)
        if momento == "noche":
            for i in range(112):
                largo = azar.uniform(.055, .23)
                m.bloque("Estrellas", "luz" if i%3 else "aura", (largo, largo, largo*1.35),
                         (azar.uniform(-34, 34), azar.random()*5, azar.uniform(9, 35)), forma="gema")
        else:
            for i in range(-3, 4):
                z = 16.8+(i%3)*3.2
                x = i*10+4
                for j in range(5):
                    m.bloque("Nubes", "nube", (4.1, 3.4, azar.uniform(1.75, 4.65)),
                             (x+(j-2)*1.48, i%2*4, z-.52*abs(j-2)), forma="esfera")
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
            if estilo == "libreria" and lado == "fondo" and abs(x) < 5:
                for j in range(2):
                    _panel(m, x, 2.56+j*2.52, 3.84, 2.52, estilo)
                b("Remates", "laton", (3.95, .52, .13), (x, -.26, 6.32))
            elif estilo == "industrial" and lado == "fondo" and i == cantidad//2:
                _panel(m, 0, 3.94, 3.8, 3.4, estilo)
            elif i == cantidad//2 and lado in ("fondo", "frente"):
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


def _mercado(col, mats):
    """Puestos con toldos y cajas de fruta a ambos lados de la entrada."""
    for s in (-1, 1):
        m = _Modulo(col, mats, f"Puesto_{s}", "fondo", s*5.96, 7.12)
        b = m.bloque
        b("Mostrador", "madera", (2.68, 1.04, .92), (0, 0, .46))
        for j in range(9):
            x = (j-4)*.3
            b("Tablas", "secundaria" if j%2 else "fachada", (.277, .07, .78), (x, -.54, .45))
        for x in (-1.24, 1.24):
            b("Postes", "madera", (.11, .13, 2.67), (x, .38, 1.34))
            b("Postes", "laton", (.13, .15, .16), (x, .38, 2.3))
        for j in range(11):
            mat = "piedra" if j%2 else ("acento" if s < 0 else "hoja")
            x = (j-5)*.27
            b("Lona", mat, (.27, 1.72, .09), (x, 0, 2.61), .22)
            b("Lona", mat, (.27, .075, .23), (x, -.825, 2.34))
        for j, mat in enumerate(("flor", "brote", "laton")):
            x = (j-1)*.84
            b("Cajas", "piedra", (.8, .88, .18), (x, 0, 1), .16)
            for k in range(12):
                y = (k//4-1)*.24
                b("Fruta", mat, (.21, .24, .23), (x+(k%4-1.5)*.19, y, 1.18+y*.2), forma="esfera")
        m.crear(.012)
    m = _Modulo(col, mats, "Guirnalda", "fondo", 0, 7.94)
    b = m.bloque
    for s in (-1, 1):
        b("Postes", "madera", (.115, .115, 5.18), (s*7.2, 0, 2.59))
        b("Remates", "laton", (.26, .26, .28), (s*7.2, 0, 5.2), forma="gema")
    for i in range(-12, 12):
        x = i*.6+.3
        z = 4.12+.017*x*x
        b("Cable", "metal", (.626, .028, .028), (x, 0, z), giro_y=-.034*x)
        b("Banderines", ("acento", "luz", "hoja", "laton")[i%4], (.42, .05, .46),
          (x, 0, z-.22), math.pi, forma="cono")
        b("Bombillas", "luz", (.11, .11, .135), (x-.3, 0, z-.055-.01*x), forma="esfera")
    m.crear(0)


def _detalles_sala(col, mats, tema):
    m = _Modulo(col, mats, "Alfombra")
    b = m.bloque
    for i, mat in enumerate(("techo", "laton", "acento" if tema != "laboratorio" else "metal")):
        b("Tapiz", mat, (4.8-.22*i, 12-.22*i, .006), (0, -.5, .004+i*.003))
    for s in (-1, 1):
        for i in range(26):
            b("Cenefa", "marco", (.15, .15, .005), (s*1.95, .4*i-5.5, .014), giro_z=math.pi/4)
    m.crear(0)
    for s in (-1, 1):
        m = _Modulo(col, mats, f"Vitrina_{s}", "fondo", s*5.62, 7.22)
        b = m.bloque
        b("Base", "techo", (2.34, .84, .32), (0, 0, .16))
        if tema == "biblioteca":
            _panel(m, 0, 2.08, 2.24, 3.64, "libreria")
            for x in (-1.13, 1.13):
                b("Laterales", "madera", (.13, .59, 3.65), (x, -.25, 2.08))
            b("Remate", "laton", (2.42, .68, .12), (0, -.24, 3.92))
        elif tema == "laboratorio":
            b("Consola", "metal", (2.23, .79, 1), (0, 0, .8))
            b("Monitor", "marco", (2.22, .18, 1.55), (0, .12, 2.04))
            b("Monitor", "techo", (2.04, .11, 1.36), (0, .03, 2.04))
            for j in range(14):
                x = (j-6.5)*.132
                b("Datos", "aura", (.084, .06, .48+.34*math.sin(5*x)), (x, -.04, 1.98))
                b("Teclas", "luz" if j%3 else "acento", (.09, .12, .05), (x, -.28, 1.32))
        else:
            b("Peana", "secundaria", (1.55, .74, 1.14), (0, 0, .83))
            b("Peana", "laton", (1.86, .88, .12), (0, 0, 1.43))
            for j in range(3):
                b("Escultura", ("cuarzo" if tema == "mistico" else "acento") if j == 1 else "laton",
                  (.62, .68, 2.56 if j == 1 else 1.72), ((j-1)*.53, 0, 2.35),
                  giro_y=(j-1)*.4, forma="gema")
        m.crear(.014)


def _decorar(col, receta, mats):
    exterior = receta["tipo"] == "exterior"
    noche = receta["momento_dia"] != "dia"
    acento = receta["paleta"]["acento"]
    mercado = receta["ambiente"] == "mercado"
    if not exterior:
        _detalles_sala(col, mats, receta["ambiente"])
    elif mercado:
        _mercado(col, mats)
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
            for i, x in enumerate((8.32, 9.46) if mercado else (5.25, 6.35)):
                construir_arbusto(f"Arbusto_{s}_{i}", s*x, 7.46, 0, col, escala=1.28, color_flor=acento)
            construir_valla_tramo(f"Valla_{s}", s*8.64, s*8.64, -5.8, col, y_fin=4.78)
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
    tema = ambiente_escenario(receta)
    estilo = {"biblioteca": "libreria", "laboratorio": "industrial", "mercado": "toldos"}.get(
        tema, "jardineras" if receta["tipo"] == "exterior" else "galeria")
    receta = dict(receta, ambiente=tema, estilo=receta.get("estilo", estilo))
    col = bpy.data.collections.new("Escenario_Modular")
    bpy.context.scene.collection.children.link(col)
    mats = _materiales(receta)
    exterior = receta["tipo"] == "exterior"
    if exterior:
        _cielo(col, mats, receta["momento_dia"])
    paisaje = exterior and tema in ("bosque", "mistico")
    if paisaje:
        _sendero(col, mats, tema == "mistico")
        _paisaje(col, mats, tema == "mistico")
    else:
        _suelo(col, mats, exterior)
        _decorar(col, receta, mats)
    if exterior and not paisaje:
        _barrio(col, mats)
    elif not exterior:
        _sala(col, mats, estilo if tema in ("biblioteca", "laboratorio") else receta["estilo"])
    anteriores = {}
    for i, p in enumerate(sorted(receta["arquitectura"], key=lambda a: (a["lado"], a["centro"]))):
        lado = p["lado"]
        m = _Modulo(col, mats, f"{p['pieza'].capitalize()}_{i}", lado, p["centro"], p["distancia"])
        if p["pieza"] == "hito":
            obj = _construir(col, m.nombre, 1, receta["motivos"][p["motivo"]])
            dimensiones = Vector(obj["max_local"]) - Vector(obj["min_local"])
            obj.scale = tuple(p[k] / d for k, d in zip(("ancho", "fondo", "alto"), dimensiones))
            obj.location, obj.rotation_euler.z = _transformacion(lado, p["centro"], p["distancia"] + p["fondo"]/2)
            if p.get("rotulo"):
                m.rotulo(p["rotulo"], min(p["ancho"], 4), p["alto"]*.6)
                m.crear()
            continue
        if p["pieza"] in ("edificio", "casa"):
            previo = anteriores.get(lado, 0)
            if abs(previo-p["alto"]) < .3:
                p = dict(p, alto=previo+.5 if previo < 8.5 else previo-.5)
            anteriores[lado] = p["alto"]
        _pieza(m, p, "fachada" if i%2 == 0 else "secundaria", receta["estilo"])
    _comprobar_geometria(col)
    return col

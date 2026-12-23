"""Construcción local en Blender. Cada intento conserva el rig original hasta terminar."""
from math import cos, radians, sin, tau

import bpy

from crear_modelo_base import agregar_bevel_suave, crear_material
from .accesorios import _rgb
from .generador_modelos import _crear_pieza


def _aro(malla, escala, cinta):
    # Aro en XY con hueco central. La cinta tiene sección rectangular.
    perfil = [(.5, -.5), (.5, .5), (.44, .5), (.44, -.5)] if cinta else [
        (.43 + .07*cos(tau*j/8), .5*sin(tau*j/8)) for j in range(8)]
    x, y, z = escala
    vertices = [(x*r*cos(tau*i/24), y*r*sin(tau*i/24), z*h)
                for i in range(24) for r, h in perfil]
    n = len(perfil)
    caras = []
    for i in range(24):
        a, b = i*n, (i+1) % 24*n
        for j in range(n):
            k = (j+1) % n
            caras.append((a+j, b+j, b+k, a+k))
    malla.from_pydata(vertices, [], caras)


class Prenda:
    def __init__(self, partes, slug):
        self.coleccion = partes["coleccion"]
        self.slug = slug
        self.materiales = {}
        self.objetos = []
        self.mallas = []
        self.originales = {}

    def __enter__(self):
        return self

    def __exit__(self, error, *args):
        if error is None:
            for original in self.originales.values():
                if not original.users:
                    bpy.data.meshes.remove(original)
            return
        for parte, original in self.originales.items():
            parte.data = original
        for objeto in reversed(self.objetos):
            bpy.data.objects.remove(objeto, do_unlink=True)
        for malla in self.mallas:
            if not malla.users:
                bpy.data.meshes.remove(malla)
        for mat in self.materiales.values():
            if not mat.users:
                bpy.data.materials.remove(mat)

    def material(self, color, rugosidad):
        clave = color, rugosidad
        if clave not in self.materiales:
            self.materiales[clave] = crear_material(self.slug + color, (*_rgb(color), 1),
                                                     roughness=rugosidad)
        return self.materiales[clave]

    def vestir(self, parte, color, rugosidad):
        self.originales[parte] = parte.data
        copia = parte.data.copy()
        self.mallas.append(copia)
        copia.materials[0] = self.material(color, rugosidad)
        parte.data = copia
        return copia

    def objeto(self, nombre, padre, posicion, malla=None):
        obj = bpy.data.objects.new(nombre, malla)
        self.objetos.append(obj)
        obj.parent = padre
        obj.location = posicion
        self.coleccion.objects.link(obj)
        return obj

    def pieza(self, padre, nombre, posicion, escala, color, rugosidad,
              forma="cubo", rotacion=(0, 0, 0), bisel=.012):
        malla = bpy.data.meshes.new(nombre)
        self.mallas.append(malla)
        if forma in ("toro", "cinta"):
            _aro(malla, escala, forma == "cinta")
        else:
            _crear_pieza(malla, "caja" if forma == "cubo" else forma, (0, 0, 0), escala, (0, 0, 0))
        malla.update()
        if malla.validate() or not malla.polygons or any(p.area <= 0 for p in malla.polygons):
            raise ValueError(f"{nombre}: geometría degenerada")
        malla.materials.append(self.material(color, rugosidad))
        obj = self.objeto(nombre, padre, posicion, malla)
        obj.rotation_euler = tuple(map(radians, rotacion))
        if forma in ("cubo", "cilindro"):
            agregar_bevel_suave(obj, width=min(bisel, .35*min(escala)), segments=3)
        elif forma in ("esfera", "toro"):
            for cara in malla.polygons:
                cara.use_smooth = True
        return obj

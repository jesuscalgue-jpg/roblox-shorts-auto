"""Variante infantil de PersonajeBase para Blender."""

from pathlib import Path

import bpy


def crear_nino(nombre="nino", ubicacion=(0, 0, 0), escala=1.0):
    """Añade un niño mirando hacia -Y y devuelve el Empty situado a sus pies."""
    ruta = Path(__file__).with_name("personaje_base.blend")
    # Cada carga local conserva la jerarquía, los modificadores y los materiales
    # del adulto sin compartir las piezas animadas con otras instancias.
    with bpy.data.libraries.load(str(ruta), link=False) as (origen, destino):
        if "PersonajeBase" not in origen.collections:
            raise ValueError(f"Falta la colección PersonajeBase en {ruta}")
        destino.collections = ["PersonajeBase"]

    coleccion = destino.collections[0]
    coleccion.name = f"Instancia_{nombre}"
    partes = {obj["parte"]: obj for obj in coleccion.objects if "parte" in obj}
    raiz = partes["root"]
    raiz.name = nombre
    raiz.location = ubicacion

    # El animador fija la cadera en Z local 0.85. Escalar desde los pies
    # mantiene esa referencia y los pivotes de hombros, piernas y cuello.
    raiz.scale = (0.70 * escala,) * 3
    partes["cabeza"].scale = (1.20,) * 3

    # Apariencia predeterminada de cargar_personaje, con la gorra disponible.
    partes["pelo"].hide_render = partes["pelo"].hide_viewport = False
    partes["accesorio"].hide_render = partes["accesorio"].hide_viewport = True
    bpy.context.scene.collection.children.link(coleccion)
    return raiz


if __name__ == "__main__":
    crear_nino()

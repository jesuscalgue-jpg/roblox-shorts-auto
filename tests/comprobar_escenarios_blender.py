"""blender -b --factory-startup --python-exit-code 1 -P tests/comprobar_escenarios_blender.py"""
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch
from uuid import uuid4

import bpy
from mathutils import Vector

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
import render_blender as render
from assets import generador_escenarios as gen
from test_escenarios import FICHA, mercado, sala


def comprobar_exterior():
    objetos = bpy.data.collections["Escenario_Modular"].objects
    nombres = {o.name for o in objetos}
    edificios = [o for o in objetos if o.name.endswith("_Cuerpo") and
                 o.name.startswith(("Edificio_", "Casa_", "Fondo_"))]
    assert len(edificios) >= 5
    for obj in edificios:
        assert obj.dimensions.z >= gen.ALTURA_MINIMA - .001
        prefijo = obj.name[:-len("Cuerpo")]
        for parte in ("Zocalo", "Puerta", "Dintel", "Ventanas", "Cornisa"):
            assert prefijo+parte in nombres, (prefijo, parte)
        assert "Mod_cristal" in objetos[prefijo+"Ventanas"].data.materials
    assert any(n.startswith("Casa_") and n.endswith("_Tejado") for n in nombres)
    for prefijo in ("Farola_", "Arbol_", "Banco_", "Arbusto_", "Suelo_Bordillos"):
        assert any(n.startswith(prefijo) for n in nombres), prefijo
    x0, x1, y0, y1 = gen.ZONA_LIBRE
    for o in objetos:
        if o.type not in ("MESH", "FONT"):
            continue
        x, y, z = zip(*(o.matrix_world @ Vector(v) for v in o.bound_box))
        assert max(z) < .02 or max(x) <= x0 or min(x) >= x1 or max(y) <= y0 or min(y) >= y1, o.name
    # Verificar el cierre sin contar adornos ni edificios de primera fila.
    for lado, inicio, fin in (("fondo", -16, 16), ("izquierda", -40, 16), ("derecha", -40, 16)):
        rangos = []
        for obj in edificios:
            if obj.name.startswith("Fondo_"+lado+"_"):
                eje = 0 if lado == "fondo" else 1
                coords = [(obj.matrix_world @ Vector(v))[eje] for v in obj.bound_box]
                rangos.append((min(coords), max(coords)))
        for a, b in sorted(rangos):
            assert a <= inicio+.001
            inicio = b
        assert inicio >= fin-.001
    minimo = min(o.dimensions.z for o in edificios)
    print(f"Exterior: {len(edificios)} fachadas, mínimo {minimo:.2f} m")
    return minimo


def prueba():
    slug = "prueba_" + uuid4().hex
    ficha = dict(FICHA, slug=slug)
    ruta = gen.DIRECTORIO / (slug+".json")
    assert not ruta.exists()
    salida = RAIZ / "output" / "prueba_escenarios"
    salida.mkdir(parents=True, exist_ok=True)
    try:
        render.limpiar_escena()
        with patch("assets.recetas.pedir_texto", return_value=json.dumps(mercado())) as pedir:
            lugares = gen.catalogo_escenarios([dict(escenarios_nuevos=[ficha])])
            assert render.construir_escenario(slug, lugares=lugares)[:2] == ("exterior", slug)
            comprobar_exterior()
            assert json.loads(ruta.read_text(encoding="utf-8")) == mercado()
            print("Guardado verificado:", ruta)
            render.limpiar_escena()
            assert render.construir_escenario(slug)[:2] == ("exterior", slug)
            minimo = comprobar_exterior()
            pedir.assert_called_once()

        render.cargar_personaje(str(RAIZ / "assets" / "personaje_base.blend"),
                               dict(nombre="leo", pelo="flequillo", tipo="adulto"), 1,
                               esc_canonico=render.PLANTA_MODULAR)
        bpy.context.view_layer.update()
        z = [(o.matrix_world @ Vector(v)).z for o in bpy.context.scene.objects
             if o.type == "MESH" and not o.hide_render and o.name not in bpy.data.collections["Escenario_Modular"].objects
             for v in o.bound_box]
        assert minimo >= 2.5 * (max(z)-min(z))
        print(f"Altura del adulto: {max(z)-min(z):.3f} m")

        # Fallo después de crear mallas. No contaminar los reintentos ni el escenario base.
        fallo = dict(ficha, slug=slug+"_fallo", tipo="interior", momento_dia="noche")
        lugares = gen.catalogo_escenarios(cabecera=dict(escenarios_nuevos=[fallo]))
        render.limpiar_escena()
        with patch("assets.recetas.pedir_texto", return_value=json.dumps(sala())) as pedir, \
                patch.object(render, "configurar_iluminacion", side_effect=ValueError("fallo de luz intencionado")):
            assert render.construir_escenario(fallo["slug"], lugares=lugares)[:2] == ("interior", "tienda")
            assert pedir.call_count == 3 and "fallo de luz intencionado" in pedir.call_args.args[0]
            assert not (gen.DIRECTORIO / (fallo["slug"]+".json")).exists()
            assert not any(c.name.startswith("Escenario_Modular") for c in bpy.data.collections)

        # Pasar por las mismas cámaras, actores y render de fotograma que el workflow.
        def escena(nombre, lugar, plano, vecinos=False):
            return dict(id=nombre, escenario=lugar, tipo_plano=plano, duracion=.4, vecinos=vecinos,
                        justificacion_picado="Ver la distribución", fondo_cerrado=True,
                        personajes=[dict(nombre="leo", waypoint="centro", accion="idle", emocion="feliz")])

        escenas = [escena("mercado", slug, "plano_general"),
                   escena("picado", slug, "picado", 12),
                   dict(escena("respaldo", fallo["slug"], "plano_entero"), escenarios_nuevos=[fallo])]
        guion = salida / "guion_prueba.json"
        guion.write_text(json.dumps(escenas), encoding="utf-8")
        opciones = dict(guion=str(guion), salida_dir=str(salida), frame_unico=1)
        with patch.dict(os.environ, GITHUB_ACTIONS="true"), \
                patch.object(render, "parsear_argumentos_cli", return_value=opciones), \
                patch("assets.recetas.pedir_texto", return_value='{"codigo":"rechazar"}') as pedir:
            render.renderizar_guion()
            assert pedir.call_count == 3
            assert "Escenario_Tienda" in bpy.data.collections
            assert all((salida / (e["id"]+".png")).stat().st_size > 1000 for e in escenas)
    finally:
        ruta.unlink(missing_ok=True)
    print("OK: geometría, persistencia, caché y respaldo renderizado")


if __name__ == "__main__":
    prueba()

"""blender -b --factory-startup --python-exit-code 1 -P tests/comprobar_vestuario_blender.py"""
import json
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import bpy
from mathutils import Vector

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "tests")]
import render_blender as render
from assets import generador_accesorios as acc, generador_ropa as ropa
from assets.accesorios import _rgb
from assets.vestuario import Prenda
from test_vestuario import BOLSA, FICHAS, MOCHILA, OJO, PIRATA, TRAJE, pieza


MODELO = str(RAIZ / "assets" / "personaje_base.blend")
ACTOR = dict(nombre="leo", tipo="adulto", atuendo="pirata", pelo="flequillo",
             accesorios=[{"nombre": "parche_ojo"}, "mochila"], emocion="feliz", animacion="hablar_normal")


def comprobar_atuendo(partes):
    torso = partes["torso"]
    assert {p.material_index for p in torso.data.polygons} == {0, 1}
    for objeto, color in (("torso", "#B91C30"), ("brazo_izq", "#862038"), ("brazo_der", "#862038"),
                          ("pierna_izq", "#24325C"), ("pierna_der", "#24325C")):
        mat = partes[objeto].data.materials[0]
        assert (Vector(mat.diffuse_color[:3]) - Vector(_rgb(color))).length < 1e-5, objeto
        bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        assert abs(bsdf.inputs["Roughness"].default_value - .68) < .001
    for lado in ("izq", "der"):
        assert any(abs(v.co.z+.205) < .001 for v in partes["brazo_"+lado].data.vertices)
        assert any(o.name.startswith("Bota") for o in partes["pierna_"+lado].children)
    assert any(o.name.startswith("Cinturon") for o in torso.children)
    assert sum(o.name.startswith("Boton") for o in torso.children) == 4
    accesorios = {o["accesorio"]: o for o in partes["coleccion"].objects if "punto_anclaje" in o}
    parche, mochila = accesorios["parche_ojo"], accesorios["mochila"]
    assert parche.parent == partes["ojo_izq"] and mochila.parent == torso
    assert len(parche.children) == len(OJO["piezas"]) and len(mochila.children) == len(BOLSA["piezas"])
    return parche, mochila


def comprobar_movimiento(partes, animacion):
    parche, mochila = comprobar_atuendo(partes)
    render.aplicar_animacion(partes, animacion, 1, 25)
    ojo, cabeza, torso = partes["ojo_izq"], partes["cabeza"], partes["torso"]
    for frame in (1, 6, 14, 21, 25):
        bpy.context.scene.frame_set(frame)
        ojo.scale.z = .07 if frame == 6 else 1
        bpy.context.view_layer.update()
        for obj in (parche, mochila):
            esperado = obj.parent.matrix_world @ Vector(acc.ANCLAJES[obj["punto_anclaje"]][1])
            assert (obj.matrix_world.translation - esperado).length < 1e-5
            for hijo in obj.children:
                pos = obj.matrix_world @ hijo.location
                assert (hijo.matrix_world.translation - pos).length < 1e-5
        assert (parche.matrix_world.to_scale()-cabeza.matrix_world.to_scale()).length < 1e-5
        assert (mochila.matrix_world.to_scale()-torso.matrix_world.to_scale()).length < 1e-5
        if animacion == "hacer_el_pino":
            assert parche.matrix_world.translation.z < mochila.matrix_world.translation.z
    print("OK anclajes y parpadeo", animacion)


def comprobar_cache():
    render.limpiar_escena()
    with patch("assets.recetas.pedir_texto", side_effect=map(json.dumps, (TRAJE, OJO, BOLSA))) as pedir:
        partes = render.cargar_personaje(MODELO, ACTOR, 1, ropa=ropa.catalogo_ropa([FICHAS]),
                                         vestibles=acc.catalogo_accesorios([FICHAS]))
        for directorio, slug, receta in ((ropa.DIRECTORIO, "pirata", TRAJE), (acc.DIRECTORIO, "parche_ojo", OJO),
                                         (acc.DIRECTORIO, "mochila", BOLSA)):
            ruta = directorio / (slug+".json")
            assert ruta.is_file(), ruta
            assert json.loads(ruta.read_text()) == receta
        assert pedir.call_count == 3
        comprobar_movimiento(partes, "caminar")
        for animacion in ("hablar_normal", "correr", "hacer_el_pino"):
            render.limpiar_escena()
            partes = render.cargar_personaje(MODELO, dict(ACTOR, tipo="nino"), 2)
            comprobar_movimiento(partes, animacion)
        assert pedir.call_count == 3
        print("OK una petición por receta y reutilización desde disco")


def comprobar_anclajes():
    render.limpiar_escena()
    partes = render.cargar_personaje(MODELO, dict(nombre="ana"), 1)
    for i, (punto, (padre, _, _)) in enumerate(acc.ANCLAJES.items()):
        forma = acc.FORMAS[i % len(acc.FORMAS)]
        receta = dict(punto_anclaje=punto, piezas=[pieza((.04, .04, .04), forma=forma)])
        if punto == "cabeza":
            receta["cubre_rostro"] = False
        ficha = dict(MOCHILA, slug="prueba_"+punto, punto_anclaje=punto)
        with patch("assets.recetas.pedir_texto", return_value=json.dumps(receta)):
            cat = acc.catalogo_accesorios([dict(accesorios_nuevos=[ficha])])
            assert acc.aplicar_accesorio_generado(partes, ficha["slug"], cat)
        obj = next(o for o in partes["coleccion"].objects if o.get("punto_anclaje") == punto)
        assert obj.parent == partes[padre] and obj.children[0].data.polygons
    print("OK los diez anclajes y todas las primitivas")


def comprobar_patrones():
    render.limpiar_escena()
    for i, patron in enumerate(ropa.PATRONES):
        slug = "traje_" + patron
        fichas = dict(ropa_nueva=[dict(PIRATA, slug=slug)])
        receta = dict(TRAJE, torso=dict(TRAJE["torso"], patron=patron, tiene_cinturon=False,
                                        tiene_botones=False), brazos=dict(TRAJE["brazos"], manga_corta=False),
                      piernas=dict(TRAJE["piernas"], botas=False))
        with patch("assets.recetas.pedir_texto", return_value=json.dumps(receta)) as pedir:
            cfg = dict(ACTOR, atuendo=slug, accesorios=["corona", "mochila"])
            partes = render.cargar_personaje(MODELO, cfg, i, ropa=ropa.catalogo_ropa([fichas]))
            pedir.assert_called_once()
        torso = partes["torso"]
        assert len(torso.data.materials) == (2 if patron.startswith("rayas") else 1)
        assert any(o.name.startswith("Panel") for o in torso.children) == (patron in ("chaleco", "chaqueta"))
        assert not any(o.name.startswith(("Bota", "Cinturon", "Boton")) for o in torso.children_recursive)
        assert {"corona", "mochila"} <= {o.get("accesorio") for o in torso.children_recursive}
        assert (ropa.DIRECTORIO / (slug+".json")).is_file()
    print("OK los cinco patrones, combinando accesorios integrados y generados")


def comprobar_limpieza():
    render.limpiar_escena()
    partes = render.cargar_personaje(MODELO, dict(nombre="ana"), 1)
    originales = {p: p.data for p in partes["coleccion"].objects if p.type == "MESH"}
    cantidades = lambda: (len(bpy.data.objects), len(bpy.data.meshes), len(bpy.data.materials))
    antes = cantidades()
    crear = Prenda.pieza

    def romper(self, padre, nombre, *args, **kwargs):
        obj = crear(self, padre, nombre, *args, **kwargs)
        if nombre in ("Bota", "rota_1"):
            raise RuntimeError("fallo intencionado tras crear mallas")
        return obj

    fichas = dict(ropa_nueva=[dict(PIRATA, slug="roto")], accesorios_nuevos=[dict(MOCHILA, slug="rota")])
    with patch.object(Prenda, "pieza", romper), patch("assets.recetas.pedir_texto") as pedir:
        pedir.side_effect = map(json.dumps, [TRAJE]*3 + [BOLSA]*3)
        assert not ropa.aplicar_ropa(partes, "roto", ropa.catalogo_ropa([fichas]))
        assert not acc.aplicar_accesorio_generado(partes, "rota", acc.catalogo_accesorios([fichas]))
        assert pedir.call_count == 6 and "fallo intencionado" in pedir.call_args.args[0]
    assert not (ropa.DIRECTORIO / "roto.json").exists()
    assert not (acc.DIRECTORIO / "rota.json").exists()
    assert cantidades() == antes and all(obj.data == malla for obj, malla in originales.items())
    print("OK restauración de mallas y materiales sin restos de intentos fallidos")


def comprobar_render():
    salida = RAIZ / "output" / "prueba_vestuario"
    salida.mkdir(parents=True, exist_ok=True)
    fallo = dict(ACTOR, nombre="ana", atuendo="fallo", accesorios=["fallida"], waypoint="centro")
    escenas = [
        dict(id="pirata", escenario="playa", vecinos=False, personajes=[ACTOR]),
        dict(id="respaldo", escenario="tienda", vecinos=[dict(ACTOR, tipo="nino")], personajes=[fallo],
             ropa_nueva=[dict(PIRATA, slug="fallo")], accesorios_nuevos=[dict(MOCHILA, slug="fallida")]),
    ]
    for escena in escenas:
        escena.update(duracion=.5, tipo_plano="plano_entero", objetivo_camara=escena["personajes"][0]["nombre"])
    guion = salida / "guion_prueba.json"
    guion.write_text(json.dumps(escenas), encoding="utf-8")
    opciones = dict(guion=str(guion), salida_dir=str(salida), frame_unico=4)
    with patch.dict(os.environ, GITHUB_ACTIONS="true"), \
            patch.object(render, "parsear_argumentos_cli", return_value=opciones), \
            patch("assets.recetas.pedir_texto", return_value='{"codigo":"rechazar"}') as pedir:
        # La cámara automática siempre encuadra la cara. Tomar también la vista trasera
        # del mismo personaje antes de que el render limpie la escena para el siguiente plano.
        limpiar = render.limpiar_escena

        def limpiar_con_vista_trasera():
            escena = bpy.context.scene
            if escena.render.filepath == str(salida / "pirata.png"):
                mochila = next(o for o in escena.objects if o.get("accesorio") == "mochila")
                camara = escena.camera
                camara.animation_data_clear()
                camara.constraints.clear()
                camara.data.lens = 60
                foco = mochila.matrix_world.translation
                camara.location = foco + Vector((-.98, 3.4, .55))
                camara.rotation_euler = (foco - camara.location).to_track_quat("-Z", "Y").to_euler()
                escena.render.filepath = str(salida / "mochila.png")
                bpy.ops.render.render(animation=False, write_still=True)
            limpiar()

        with patch.object(render, "limpiar_escena", limpiar_con_vista_trasera):
            render.renderizar_guion()
        assert pedir.call_count == 6
    assert not (ropa.DIRECTORIO / "fallo.json").exists()
    assert not (acc.DIRECTORIO / "fallida.json").exists()
    assert all((salida / (nombre+".png")).stat().st_size > 1000 for nombre in ("pirata", "mochila", "respaldo"))
    torso_base = next(o for o in bpy.data.objects if o.get("parte") == "torso" and o.parent.scale.x > .9)
    assert len(torso_base.data.materials) == 1
    assert not any(o.get("punto_anclaje") for o in torso_base.children_recursive)
    vecino = next(o for o in bpy.data.objects if o.get("parte") == "torso" and o.parent.scale.x < .9)
    assert len(vecino.data.materials) == 2
    assert {o.get("accesorio") for o in vecino.children_recursive if o.get("punto_anclaje")} == {"parche_ojo", "mochila"}
    print("OK render de protagonista, vecino infantil y respaldo")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as tmp, \
            patch.object(ropa, "DIRECTORIO", Path(tmp).resolve() / ropa.DIRECTORIO.name), \
            patch.object(acc, "DIRECTORIO", Path(tmp).resolve() / acc.DIRECTORIO.name):
        comprobar_cache()
        comprobar_anclajes()
        comprobar_patrones()
        comprobar_limpieza()
        comprobar_render()

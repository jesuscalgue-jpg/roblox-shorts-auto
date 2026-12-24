"""blender -b --factory-startup --python-exit-code 1 -P tests/comprobar_fluidez_blender.py"""
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import bpy
from mathutils import Vector

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import render_blender as render
from assets.animaciones import aplicar_animacion, curvas_objeto, resolver_colisiones_personajes
from assets.generador_animaciones import catalogo_animaciones, FASES, LIMITES
from assets.eventos_visuales import preparar_eventos
from assets.efectos_visuales import coreografiar_eventos, terminar_eventos

SALIDA = RAIZ / "output" / "prueba_fluidez"
MODELO = str(RAIZ / "assets" / "personaje_base.blend")
ACTOR = dict(nombre="leo", id="lector", tipo="adulto", pelo="flequillo", color_pelo="castano_oscuro",
             posicion=[0, 0, 0], accesorios=["gafas"], expresion="sonrisa_suave",
             materiales=dict(mat_camiseta="#EF612D", mat_pantalon="#15325F", mat_piel="#EAB17F"))
FICHA = dict(slug="balanceo_prueba", descripcion="Inclina el cuerpo y adelanta los brazos",
             es_desplazamiento=False, velocidad_aprox=0)


def comprobar_curvas(objetos):
    canales = 0
    for obj in objetos:
        for c in curvas_objeto(obj):
            if c.data_path in ("location", "rotation_euler", "scale", "rotation_quaternion"):
                for k in c.keyframe_points:
                    assert k.interpolation == "BEZIER", (obj.name, c.data_path, k.co.x)
                    assert k.handle_left_type == k.handle_right_type == "AUTO_CLAMPED", obj.name
                canales += 1
    assert canales >= 18, canales
    print("OK curvas BEZIER / AUTO_CLAMPED:", canales)


def comprobar_lectura():
    SALIDA.mkdir(parents=True, exist_ok=True)
    escena = dict(id="antes", texto="En este pueblo, si lees un libro desapareces.",
                  escenario="pueblo", duracion=4, tipo_plano="plano_entero", movimiento="fijo",
                  objetivo_camara="leo", vecinos=False,
                  personajes=[dict(ACTOR, animacion="idle_respirar", prop_mano="libro")],
                  eventos_visuales=[
                      dict(tipo="interactuar_prop", prop="libro", objetivo="lector", momento="inicio"),
                      dict(tipo="desaparecer", objetivo="leo", momento="mitad", destello=True)])
    guion = SALIDA / "guion_prueba.json"
    guion.write_text(json.dumps([escena], ensure_ascii=False, indent=2), encoding="utf-8")
    opciones = dict(guion=str(guion), salida_dir=str(SALIDA), frame_unico=30)
    with patch.dict(os.environ, GITHUB_ACTIONS="true", BLENDER_TAA_SAMPLES="8"), \
            patch.object(render, "parsear_argumentos_cli", return_value=opciones), \
            patch("assets.recetas.pedir_texto", side_effect=AssertionError("No debería consultar la red")):
        render.renderizar_guion()
    scene = bpy.context.scene
    libro = next(o for o in scene.objects if o.get("tipo_prop") == "libro" and o.get("abierto"))
    brazo = libro.parent
    assert brazo.get("parte") == "brazo_der"
    torso, cabeza = brazo.parent, next(o for o in brazo.parent.children if o.get("parte") == "cabeza")
    raiz = torso.parent
    assert not raiz.hide_render and not libro.hide_render and not torso.hide_render
    assert cabeza.rotation_euler.x > .3 and brazo.rotation_euler.x < -.85
    assert (libro.matrix_world.translation - brazo.matrix_world @ libro.location).length < .0001
    comprobar_curvas(scene.objects)
    for obj in (torso, cabeza, brazo):
        muestras = []
        for f in range(15, 42):
            scene.frame_set(f)
            muestras.append(Vector(obj.rotation_euler))
        pasos = [(a-b).length for a, b in zip(muestras, muestras[1:])]
        assert min(pasos) > 1e-7 and max(pasos) < .04, (obj.name, min(pasos), max(pasos))
    posicion_camara = scene.camera.location.copy()
    for f, nombre in ((50, "durante"), (65, "despues")):
        scene.frame_set(f)
        assert (posicion_camara-scene.camera.location).length < 1e-5
        if f == 50:
            assert .05 < raiz.scale.x < .95 and not raiz.hide_render, raiz.scale[:]
        else:
            assert raiz.scale.length < 1e-6
            assert all(p.hide_render for p in (raiz, *raiz.children_recursive)), raiz.name
        scene.render.filepath = str(SALIDA / (nombre+".png"))
        bpy.ops.render.render(animation=False, write_still=True)
    for nombre in ("antes", "durante", "despues"):
        assert (SALIDA / (nombre+".png")).stat().st_size > 10000
    scene.frame_set(30)
    assert not torso.hide_render and not libro.hide_render
    print("OK respiración continua, lectura, desaparición y tres PNG")
    if "--video" in sys.argv:
        scene.render.image_settings.media_type = "VIDEO"
        scene.render.image_settings.file_format = "FFMPEG"
        scene.render.filepath = str(SALIDA / "lectura.mp4")
        bpy.ops.render.render(animation=True)
        assert (SALIDA / "lectura.mp4").stat().st_size > 10000


def comprobar_receta():
    render.limpiar_escena()
    actor = render.cargar_personaje(MODELO, ACTOR, 1)
    poses = []
    for t, x in zip(FASES, (0, 24, 0, -16, 0)):
        poses.append(dict(t=t, **{parte: [x, 0, 0] for parte in LIMITES}))
    receta = dict(duracion_ciclo=2, poses=poses, es_desplazamiento=False, velocidad_aprox=0)
    with tempfile.TemporaryDirectory() as tmp:
        cat = catalogo_animaciones([dict(animaciones_nuevas=[FICHA])], directorio=Path(tmp).resolve())
        with patch("assets.recetas.pedir_texto", side_effect=["{}", '{"codigo":"rechazar"}', json.dumps(receta)]) as pedir:
            assert cat.aplicar(FICHA["slug"], lambda r: aplicar_animacion(actor, FICHA["slug"], 1, 97, receta=r))
            assert pedir.call_count == 3
            assert catalogo_animaciones(directorio=Path(tmp).resolve()).cache[FICHA["slug"]] == receta
    otro = render.cargar_personaje(MODELO, dict(ACTOR, nombre="ana", posicion=[2, 0, 0]), 2)
    aplicar_animacion(otro, "hablar_normal", 1, 48)
    aplicar_animacion(otro, "saludar", 49, 97)
    resolver_colisiones_personajes([actor, otro], 1, 97)
    comprobar_curvas(bpy.context.scene.objects)
    picos = {}
    for nombre in LIMITES:
        curva = next(c for c in curvas_objeto(actor[nombre]) if c.data_path == "rotation_euler" and c.array_index == 0)
        assert len(curva.keyframe_points) == 97
        picos[nombre] = max(range(54, 72), key=curva.evaluate)
        for c in curvas_objeto(otro[nombre]):
            if c.data_path == "rotation_euler":
                assert abs(c.evaluate(49)-c.evaluate(48)) < .01, (nombre, c.data_path)
    for parte in ("cabeza", "brazo_izq", "brazo_der", "pierna_der"):
        assert 2 <= picos[parte]-picos["torso"] <= 4, picos
    print("OK desfases, colisiones y transición:", picos)


def comprobar_estados():
    render.limpiar_escena()
    scene = bpy.context.scene
    escena = dict(personajes=[ACTOR], props_escena=[dict(tipo="taza", id="cafe")])
    actor = render.cargar_personaje(MODELO, ACTOR, 1)
    taza = render.crear_prop("taza", ubicacion=(.4, -.6, 0))
    control = render.crear_prop("taza", ubicacion=(-2, 0, 0))
    aplicar_animacion(actor, "hablar_normal", 1, 121)
    objetivos = {"leo": dict(partes=actor), "cafe": dict(objeto=taza)}
    root = actor["root"]
    ocultas = [obj for obj in root.children_recursive if obj.hide_render]
    eventos = [
        dict(tipo="aparecer", momento=.08),
        dict(tipo="encoger", factor=.5, momento=.2),
        dict(tipo="agrandar", factor=2, momento=.35),
        dict(tipo="flotar", altura=1.5, momento=.4),
        dict(tipo="temblar", momento=.5),
        dict(tipo="caer", momento=.6),
        dict(tipo="teletransportar", destino=[2, 1, 0], momento=.8),
        dict(tipo="interactuar_prop", prop="cafe", accion="acercar", momento=.2),
        dict(tipo="interactuar_prop", prop="cafe", accion="soltar", momento=.45),
        dict(tipo="brillar", objetivo="cafe", momento=.7, color="#00FF00"),
        dict(tipo="cambiar_color", objetivo="cafe", momento=.85, color="#FF0000"),
        dict(tipo="desaparecer", objetivo="cafe", momento="final"),
    ]
    escena["eventos_visuales"] = [dict({"objetivo": "leo", "duracion": .4}, **e) for e in eventos]
    preparar_eventos(escena, "pueblo", estricto=True)
    ocultar = coreografiar_eventos(escena, objetivos, 1, 121, 24)
    terminar_eventos(ocultar, 1, 121, 24)
    comprobar_curvas(scene.objects)
    scene.frame_set(1)
    assert root.hide_render and actor["torso"].hide_render
    assert abs(taza.matrix_world.translation.z+taza["min_local"][2]) < 1e-4
    assert abs(taza.matrix_world.translation.x+taza["min_local"][0]-control["min_local"][0]-.4) < 1e-4
    scene.frame_set(33)
    assert abs(root.scale.x-.5) < 1e-5 and not root.hide_render
    assert all(obj.hide_render for obj in ocultas)
    scene.frame_set(40)
    assert taza.constraints[0].influence == 1 and taza.matrix_world.translation.z > .5
    assert (taza.matrix_world.translation-taza.constraints[0].target.matrix_world.translation).length < 1e-4
    scene.frame_set(60)
    assert taza.constraints[0].influence == 0
    assert abs(root.scale.x-1) < 1e-5 and abs(root.location.z-1.5) < 1e-5
    temblor = []
    for frame in range(56, 67):
        scene.frame_set(frame)
        temblor.append(root.location.x)
    assert max(temblor) > .03 and min(temblor) < -.03, temblor
    scene.frame_set(85)
    assert abs(root.location.z) < 1e-5
    assert taza.matrix_world.translation.z < .25, taza.matrix_world.translation[:]

    def bsdf(obj):
        mat = next(o for o in obj.children if o.type == "MESH").material_slots[0].material
        return next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs

    assert bsdf(taza)["Emission Strength"].default_value > 3
    assert bsdf(control)["Emission Strength"].default_value < .1
    scene.frame_set(97)
    assert root.hide_render and actor["cabeza"].hide_render
    scene.frame_set(110)
    assert not root.hide_render and (root.location-Vector((2, 1, 0))).length < .001
    assert tuple(bsdf(taza)["Base Color"].default_value) == (1, 0, 0, 1)
    assert bsdf(taza)["Emission Strength"].default_value < .1
    scene.frame_set(121)
    assert not root.hide_render and all(o.hide_render for o in taza.children_recursive)
    print("OK aparición, escalas, vuelo, caída, temblor, teletransporte, agarre, suelta y materiales aislados")


def comprobar_catalogo():
    render.limpiar_escena()
    actor = render.cargar_personaje(MODELO, ACTOR, 1)
    objetos = [actor["root"], *(actor[n] for n in LIMITES)]
    reposo = {obj: obj.matrix_basis.copy() for obj in objetos}
    for nombre in render.CATALOGO_ANIMACIONES:
        for obj in objetos:
            obj.animation_data_clear()
            obj.matrix_basis = reposo[obj]
        with patch("assets.animaciones.duracion_efecto", return_value=2.):
            aplicar_animacion(actor, nombre, 1, 49, bucle=nombre not in render._SIN_BUCLE)
        for obj in objetos:
            for curva in curvas_objeto(obj):
                for clave in curva.keyframe_points:
                    assert math.isfinite(clave.co.y), nombre
                    assert clave.interpolation == "BEZIER", nombre
                    assert clave.handle_left_type == clave.handle_right_type == "AUTO_CLAMPED", nombre
    print("OK catálogo completo:", len(render.CATALOGO_ANIMACIONES))
    for obj in objetos:
        obj.animation_data_clear()
        obj.matrix_basis = reposo[obj]
    aplicar_animacion(actor, "hablar_normal", 1, 36)
    aplicar_animacion(actor, "hacer_el_pino", 37, 84)
    aplicar_animacion(actor, "idle_respirar", 85, 120)
    for frame in (37, 85):
        for obj in objetos:
            for curva in curvas_objeto(obj):
                salto = abs(curva.evaluate(frame)-curva.evaluate(frame-1))
                assert salto < .02, (obj.name, curva.data_path, frame, salto)
    bpy.context.scene.frame_set(120)
    assert abs(actor["root"].location.z) < .001 and actor["brazo_der"].scale.z == 1.
    print("OK entrar y salir del pino sin cortes")


if __name__ == "__main__":
    if "--sin-render" not in sys.argv:
        comprobar_lectura()
    comprobar_receta()
    comprobar_estados()
    comprobar_catalogo()

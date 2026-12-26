"""blender -b --factory-startup --python-exit-code 1 -P tests/comprobar_camara_blender.py -- --video --hd

Sin opciones genera solo PNG. --sin-render prueba movimientos y límites sin GPU.
"""
import json
import os
from pathlib import Path
import sys
from unittest.mock import patch

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
sys.path.insert(0, str(RAIZ / "tests"))
import render_blender as render
from assets.animaciones import curvas_objeto
from assets.camara import (
    MAX_PLANOS_ALTOS, MOVIMIENTOS, es_plano_alto,
    dirigir_escenas, movimiento_escena, posicionar_camara_segura,
)
from comprobar_fluidez_blender import ACTOR

SALIDA = RAIZ / "output" / "prueba_camara"


def comprobar_movimientos():
    render.limpiar_escena()
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.resolution_x, scene.render.resolution_y = 1080, 1920

    def caja(posicion, escala):
        bpy.ops.mesh.primitive_cube_add(location=posicion)
        obj = bpy.context.object
        obj.scale = escala
        return obj

    actor = caja((0, 0, 1), (.43, .22, 1))
    caja((0, 0, -.1), (6, 6, .1))
    caja((0, -4.8, 2), (6, .1, 2))
    limites = dict(x=(-3, 3), y_min=-4.5, y_max=4.5, z_max=3.8)
    cam = bpy.data.objects.new("Prueba", bpy.data.cameras.new("Prueba"))
    scene.collection.objects.link(cam)

    def recorrido(mov):
        cam.animation_data_clear()
        cam.data.animation_data_clear()
        cam.data.lens = 45
        info = posicionar_camara_segura(cam, [actor], "plano_entero", 1, 49, limites=limites,
                                       movimiento=mov, orden_respaldo=())
        assert info["trayectoria_despejada"] and info["movimiento_usado"] == mov, info
        distancias, giros = [], []
        lentes_mov = []
        for f in range(1, 50):
            scene.frame_set(f)
            x, y, z = cam.location
            assert abs(x) <= 3 and -4.5 <= y <= 4.5 and .35 <= z <= 3.8, (mov, f, cam.location)
            for v in actor.bound_box:
                u, v, d = world_to_camera_view(scene, cam, actor.matrix_world @ Vector(v))
                assert .06 < u < .94 and .06 < v < .94 and d > .1, (mov, f, u, v)
            distancias.append((actor.location-cam.location).length)
            giros.append(cam.rotation_euler.copy())
            lentes_mov.append(cam.data.lens)
        if mov == "dolly_in":
            assert distancias[0] > distancias[-1]*1.25 and lentes_mov[-1] > lentes_mov[0]*1.10
        if mov == "dolly_out":
            assert distancias[0]*1.25 < distancias[-1] and lentes_mov[0] > lentes_mov[-1]*1.08
        if mov == "zoom_rapido":
            assert max(lentes_mov) > lentes_mov[0]*1.28 and distancias[0] > distancias[-1]*1.18
        if mov == "orbita_suave":
            assert abs(giros[-1].z-giros[0].z) > .75
        if mov == "dutch_angle":
            assert abs(giros[-1].y) > .18
        if mov == "whip_pan":
            assert abs(giros[27].z-giros[21].z) > .22
        if mov == "camera_shake":
            saltos = [(giros[k].y - giros[k-1].y) for k in range(1, len(giros))]
            assert max(abs(s) for s in saltos) > .012
        return info

    for mov in MOVIMIENTOS:
        recorrido(mov)
    for frame, x in ((1, -.65), (49, .65)):
        actor.location.x = x
        actor.keyframe_insert(data_path="location", frame=frame)
    recorrido("seguimiento")
    scene.frame_set(25)
    assert 0.02 < actor.location.x-cam.location.x < .2
    actor.animation_data_clear()
    actor.location.x = 0.
    obstaculo = caja((0, -2.2, 1), (.25, .1, 1))
    info = recorrido("dolly_in")
    assert obstaculo.name in info["obstaculos_evitados"], info
    print("OK movimientos, paredes y obstáculo:", len(MOVIMIENTOS))

    escenas = [dict(camara="inventada", enfoque="multitud"), dict(enfoque="rostro"),
               dict(camara="picado"), dict(texto="De repente"), dict(enfoque="prop", props_escena=["libro"])]
    for e in escenas:
        e["personajes"] = [dict(nombre="Leo")]
    dirigir_escenas(escenas)
    assert movimiento_escena(escenas[0]) == "paneo_revelacion"
    assert escenas[1]["tipo_plano"] == "primer_plano" and escenas[2]["tipo_plano"] == "picado"
    assert movimiento_escena(escenas[3]) == "zoom_rapido" and escenas[4]["objetivo_camara"] == "libro"

    # Límite estricto: máximo 1 plano alto por vídeo, eligiendo la escena poblada (nunca descampado vacío),
    # y cámara adaptativa a pie de calle en eventos visuales, props y conversaciones.
    lote = [
        dict(camara="picado", vecinos=False, personajes=[dict(nombre="Leo")], texto="Descampado vacío"),
        dict(camara="picado", vecinos=12, props_escena=["banco_urbano", "farola"],
             personajes=[dict(nombre="Leo"), dict(nombre="Ana")], texto="Plaza llena"),
        dict(tipo_plano="plano_elevado", vecinos=11, personajes=[dict(nombre="Leo")], texto="Otro plano alto"),
        dict(camara="esquina_alta", planos_camara=[dict(camara="esquina_alta", t=0), dict(camara="cenital", t=.5)],
             vecinos=11, personajes=[dict(nombre="Leo")], texto="Tercer intento alto"),
        dict(camara="picado", vecinos=11, personajes=[dict(nombre="Leo")],
             eventos_visuales=[dict(tipo="teletransportar", objetivo="leo", destino=[1, 1, 0])],
             texto="Se teletransporta"),
        dict(vecinos=11, tipo_voz="personaje", conversacion_entre=["Leo", "Ana"],
             personajes=[dict(nombre="Leo"), dict(nombre="Ana")], texto="¡Mira esto!"),
    ]
    dirigir_escenas(lote)
    altos = [i for i, esc in enumerate(lote) if es_plano_alto(esc["tipo_plano"])]
    assert MAX_PLANOS_ALTOS == 1 and altos == [1], (altos, [e["tipo_plano"] for e in lote])
    assert all(not es_plano_alto(p["camara"]) for p in lote[3]["planos_camara"])
    assert lote[4]["tipo_plano"] == "plano_entero" and lote[5]["tipo_plano"] == "plano_medio"
    print("OK límite estricto de 1 plano alto poblado y cámara adaptativa a pie de calle")

    # Hospital + puerta_hospital en escena_4 (interaccion) y último recurso centrado sin abortar
    from assets import generador_modelos as gmod
    render.limpiar_escena()
    scene = bpy.context.scene
    scene.render.fps = 24
    scene.render.resolution_x, scene.render.resolution_y = 1080, 1920
    _, _, info_hosp = render.construir_escenario("hospital", frame_fin=24)
    render.configurar_iluminacion(modo="hospital")
    ruta_base = str(RAIZ / "assets" / "personaje_base.blend")
    render.asegurar_modelo_base(ruta_base)
    partes_h = render.cargar_personaje(
        ruta_base,
        dict(ACTOR, posicion=[-2.60, 4.10, 0.0], rotacion_z=180.0),
        1,
        esc_canonico="hospital",
    )
    _, ficha_puerta = gmod.clasificar_entidad_visual("puerta_hospital", ubicacion="suelo")
    ficha_puerta["tamano_aprox_metros"] = 2.4
    with patch("assets.recetas.pedir_texto", side_effect=ConnectionError("local")):
        obj_puerta = gmod.crear_prop_generado(scene.collection, ficha_puerta)
    obj_puerta.location = (2.65, -1.25, 0.0)
    objetivos_h = {
        "leo": {"tipo": "personaje", "partes": partes_h},
        "lector": {"tipo": "personaje", "partes": partes_h},
        "puerta_hospital": {"tipo": "objeto", "objeto": obj_puerta},
    }
    cfg_h = dict(
        id="escena_4",
        escenario="hospital",
        tipo_plano="plano_americano",
        objetivo_camara="leo",
        texto="Leo abre la puerta del hospital.",
        eventos_visuales=[dict(tipo="brillar", objetivo="puerta_hospital", momento="mitad")],
    )
    res_h = render.configurar_plano_seguro(
        cfg_h, [partes_h], objetivos_h, 1, 24, limites=info_hosp["limites_camara"], indice=4
    )
    assert res_h["plano_usado"] != "camara_actual" and scene.camera is not None, res_h
    lx0, lx1 = info_hosp["limites_camara"]["x"]
    assert lx0 - 1e-4 <= scene.camera.location.x <= lx1 + 1e-4, scene.camera.location
    print("OK hospital + puerta_hospital en interaccion:", res_h["plano_usado"])


def comprobar_toma(scene):
    cam = scene.camera
    dof = cam.data.dof
    assert scene.render.use_motion_blur and dof.use_dof and 1.4 <= dof.aperture_fstop <= 5.6
    curvas = [c for obj in (cam, cam.data) for c in curvas_objeto(obj)]
    assert {c.data_path for c in curvas} >= {"location", "rotation_euler", "lens", "dof.focus_distance"}
    for curva in curvas:
        for k in curva.keyframe_points:
            assert k.interpolation == "BEZIER"
            assert k.handle_left_type == k.handle_right_type == "AUTO_CLAMPED"
    libro = next(o for o in scene.objects if o.get("tipo_prop") == "libro" and o.get("abierto"))
    raiz = libro.parent.parent.parent
    familia = set(raiz.children_recursive)
    paginas = set(libro.children_recursive)
    ojos = [o for o in familia if o.get("parte") in ("ojo_izq", "ojo_der")]
    assert len(ojos) == 2 and paginas
    estrellas = [o for o in scene.objects if o.name.startswith("Destello")]
    assert len(estrellas) == 10
    lentes, posiciones, rotaciones = {}, {}, {}
    margen, error_foco = 1., 0.
    for f in range(1, 97):
        scene.frame_set(f)
        lentes[f] = cam.data.lens
        posiciones[f] = cam.location.copy()
        rotaciones[f] = cam.rotation_euler.to_quaternion()
        grafo = bpy.context.evaluated_depsgraph_get()
        assert cam.location.z > cam.data.clip_start
        if f > 1:
            delta = cam.location-posiciones[f-1]
            assert not scene.ray_cast(grafo, posiciones[f-1], delta.normalized(), distance=delta.length)[0]
            assert delta.length < .06, (f, delta)
            assert rotaciones[f].rotation_difference(rotaciones[f-1]).angle < .012, f
            assert abs(lentes[f]-lentes[f-1]) < 2., f
        if f == 40:
            assert .35 <= scene.render.motion_blur_shutter <= .5
        if f == 24:
            assert .08 <= scene.render.motion_blur_shutter <= .15
        for estrella in estrellas:
            if estrella.scale.x > .001:
                for v in estrella.bound_box:
                    x, y, _ = world_to_camera_view(scene, cam, estrella.matrix_world @ Vector(v))
                    assert 0 < x < 1 and 0 < y < 1, (f, estrella.name, x, y)
        if f == 67:
            assert .05 < raiz.scale.x < .95 and scene.render.motion_blur_shutter < .1
        if f >= 72:
            assert raiz.hide_render and libro.hide_render
            continue
        # Proyectar también el objeto y las extremidades tras aplicar la escala final.
        puntos = {o: [o.matrix_world @ Vector(v) for v in o.bound_box]
                  for o in familia if o.type == "MESH" and not o.hide_render}
        assert paginas.intersection(puntos) and not raiz.hide_render, f
        for vertices in puntos.values():
            for v in vertices:
                x, y, z = world_to_camera_view(scene, cam, v)
                margen = min(margen, x, 1-x, y, 1-y)
                assert margen > .012 and z > cam.data.clip_start, (f, x, y, z)
        if f <= 66:
            # El promedio de ambas cubiertas de un libro abierto cae en el aire.
            lomo = next(o for o in paginas if "Lomo" in o.name)
            centro_libro = sum(puntos[lomo], Vector()) / 8
            destinos = [(centro_libro, paginas)] + [(o.matrix_world.translation, familia-paginas) for o in ojos]
            for objetivo, validos in destinos:
                direccion = objetivo-cam.location
                hit, _, _, _, pieza, _ = scene.ray_cast(grafo, cam.location, direccion.normalized(),
                                                        distance=direccion.length+.05)
                assert hit and pieza in validos, (f, pieza, objetivo)
                distancia = -direccion.dot(cam.matrix_world.col[2].xyz)
                error_foco = max(error_foco, abs(dof.focus_distance-distancia))
    assert error_foco < .65, error_foco
    assert max(lentes, key=lentes.get) == 67 and lentes[67] > lentes[30]*1.09
    assert lentes[74] < lentes[67] and lentes[80] > lentes[74]
    pasos = {f: (posiciones[f]-posiciones[f-1]).length for f in range(2, 97)}
    assert max(pasos, key=pasos.get) == 67 and pasos[67] > 4*pasos[76], pasos
    assert min(pasos.values()) > 1e-6
    print(f"OK 96 frames, Bézier, DoF, rayos, margen mínimo {margen:.2%}, "
          f"error focal máximo {error_foco:.3f} m, zoom y sacudida en 67.")


def lectura():
    SALIDA.mkdir(parents=True, exist_ok=True)
    escena = dict(id="030_lectura", texto="En este pueblo, si lees un libro desapareces.",
                  escenario="pueblo", duracion=4, camara="zoom_rapido", enfoque="libro", vecinos=False,
                  personajes=[dict(ACTOR, animacion="idle_respirar", prop_mano="libro")],
                  marcas_visuales={"lees": .75, "desapareces": 2.75},
                  eventos_visuales=[
                      dict(tipo="interactuar_prop", prop="libro", objetivo="lector", momento="inicio", palabra="lees"),
                      dict(tipo="desaparecer", objetivo="leo", momento="mitad", palabra="desapareces", destello=True)])
    guion = SALIDA / "guion_prueba.json"
    guion.write_text(json.dumps([escena], ensure_ascii=False, indent=2), encoding="utf-8")
    opciones = dict(guion=str(guion), salida_dir=str(SALIDA), frame_unico=30)
    hd = "--hd" in sys.argv
    with patch.dict(os.environ, GITHUB_ACTIONS="true", BLENDER_TAA_SAMPLES="24" if hd else "12",
                    BLENDER_CI_FPS="24", BLENDER_CI_RES_PCT="100" if hd else "60", BLENDER_MOTION_BLUR="1"), \
            patch.object(render, "parsear_argumentos_cli", return_value=opciones), \
            patch("assets.recetas.pedir_texto", side_effect=AssertionError("Sin red")):
        render.renderizar_guion()
    scene = bpy.context.scene
    for f, nombre in ((1, "inicio"), (24, "gesto"), (63, "antes"), (67, "impacto"), (69, "durante"), (82, "despues")):
        scene.frame_set(f)
        scene.render.filepath = str(SALIDA / f"{f:03}_{nombre}.png")
        bpy.ops.render.render(animation=False, write_still=True)
    comprobar_toma(scene)
    if "--video" in sys.argv:
        scene.render.image_settings.media_type = "VIDEO"
        scene.render.image_settings.file_format = "FFMPEG"
        scene.render.filepath = str(SALIDA / "lectura.mp4")
        bpy.ops.render.render(animation=True)


if __name__ == "__main__":
    comprobar_movimientos()
    if "--sin-render" not in sys.argv:
        lectura()

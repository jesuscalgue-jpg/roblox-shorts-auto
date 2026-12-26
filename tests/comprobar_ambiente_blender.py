"""blender -b --factory-startup --python-exit-code 1 -P tests/comprobar_ambiente_blender.py"""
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
from assets import generador_escenarios as gen
from assets.camara import _interseca, _limites
from test_escenarios import FICHA, mercado


SALIDA = RAIZ / "output" / "prueba_escenario"


def escena(nombre, lugar, plano, **otros):
    leo = dict(nombre="leo", waypoint="centro", atuendo="chaqueta_abierta", pelo="flequillo",
               color_pelo="castano_oscuro",
               materiales=dict(mat_camiseta="#F04038", mat_pantalon="#254791", mat_piel="#EAAF7E"),
               animacion="idle_respirar", expresion="sonrisa_suave")
    if lugar == "gran_calle":
        leo.update(expresion="asustado", animacion="temblar_miedo")
    return dict(id=nombre, escenario=lugar, tipo_plano=plano, duracion=1, objetivo_camara="leo",
                personajes=[leo], **otros)


def comprobar_toma(cfg, actores, *args, **kwargs):
    resultado = plano_seguro(cfg, actores, *args, **kwargs)
    scene = bpy.context.scene
    print("Plano", cfg["id"], resultado["plano_usado"], flush=True)
    assert resultado["trayectoria_despejada"], resultado
    raices = [o for o in scene.objects if o.get("parte") == "root"]
    if cfg["id"].startswith("mercado"):
        assert len(raices) >= 15, len(raices)
        assert any(o.name.startswith("Puesto_") for o in scene.objects)
    if cfg["escenario"] not in ("pueblo", "gran_calle"):
        assert "Escenario_Modular" in bpy.data.collections
        comprobar_recorrido(scene)
    return resultado


def poblar_y_comprobar(scene, *args, **kwargs):
    elementos = poblar(scene, *args, **kwargs)
    print(f"{len(elementos)} props ambientales adicionales", flush=True)
    comprobar_recorrido(scene)
    return elementos


def comprobar_recorrido(scene):
    raices = [o for o in scene.objects if o.get("parte") == "root"]
    protagonista = raices[0]
    familia = set(protagonista.children_recursive)
    ojos = [o for o in familia if o.get("parte", "").startswith("ojo_")]
    assert ojos
    anterior = None
    alturas = []
    for frame in range(scene.frame_start, scene.frame_end+1):
        scene.frame_set(frame)
        cam = scene.camera
        pos = cam.matrix_world.translation.copy()
        alturas.append(pos.z)
        radio = max(v.length for v in cam.data.view_frame(scene=scene))
        radio *= cam.data.clip_start / abs(cam.data.view_frame(scene=scene)[0].z)
        for obj in scene.objects:
            if obj.type not in ("MESH", "FONT", "CURVE") or obj.hide_render:
                continue
            a, b = _limites(obj.matrix_world @ Vector(v) for v in obj.bound_box)
            assert not _interseca(anterior if anterior is not None else pos, pos, a, b, radio), (frame, obj.name)
        for ojo in ojos:
            rayo = ojo.matrix_world.translation - pos
            hit, _, _, _, pieza, _ = scene.ray_cast(bpy.context.evaluated_depsgraph_get(),
                                                    pos, rayo.normalized(), distance=rayo.length+.05)
            assert hit and pieza in familia, (frame, ojo.name, pieza)
        anterior = pos
    print(f"{len(raices)} personajes, cámara a {min(alturas):.2f}..{max(alturas):.2f} m, "
          f"{len(alturas)} fotogramas sin colisión y ojos visibles", flush=True)
    scene.frame_set(scene.frame_start)


plano_seguro = render.configurar_plano_seguro
poblar = render.poblar_escena_props


def prueba():
    SALIDA.mkdir(parents=True, exist_ok=True)
    fichas = [FICHA,
              dict(FICHA, slug="bosque_de_pinos", descripcion="Bosque entre montañas"),
              dict(FICHA, slug="santuario_lunar", descripcion="Templo mágico", momento_dia="noche"),
              dict(FICHA, slug="biblioteca_del_reloj", tipo="interior", descripcion="Biblioteca", momento_dia="atardecer"),
              dict(FICHA, slug="laboratorio_central", tipo="interior", descripcion="Laboratorio de robótica")]
    escenas = [
        escena("mercado_calle", FICHA["slug"], "plano_general", enfoque="multitud",
               texto="Todo el pueblo aplaudió la victoria de Leo."),
        escena("mercado_contrapicado", FICHA["slug"], "contrapicado", vecinos=14,
               texto="Los vecinos vieron cómo Leo empezó a brillar.",
               eventos_visuales=[dict(tipo="brillar", objetivo="leo", momento=.22, color="#FFD271")]),
        escena("bosque", "bosque_de_pinos", "plano_entero"),
        escena("santuario", "santuario_lunar", "contrapicado"),
        escena("biblioteca", "biblioteca_del_reloj", "plano_entero"),
        escena("laboratorio", "laboratorio_central", "plano_accion_3_4"),
        escena("pueblo", "pueblo", "plano_entero", texto="Los vecinos escucharon a Leo."),
        escena("avenida", "gran_calle", "contrapicado", texto="Un terremoto asustó a los vecinos."),
        escena("santuario_grupo", "santuario_lunar", "picado", vecinos=8,
               texto="Los viajeros se asombraron ante el templo.", justificacion_picado="Mostrar la plaza"),
    ]
    if "--" in sys.argv:
        escenas = [e for e in escenas if e["id"] in sys.argv[sys.argv.index("--")+1:]]
    with tempfile.TemporaryDirectory() as carpeta:
        guion = Path(carpeta).resolve() / "prueba.json"
        guion.write_text(json.dumps(dict(escenas=escenas, escenarios_nuevos=fichas)), encoding="utf-8")
        opciones = dict(guion=str(guion), salida_dir=str(SALIDA), frame_unico=16)

        def proveedor(prompt, **kwargs):
            if FICHA["slug"] in prompt:
                return json.dumps(mercado())
            raise ConnectionError("prueba local sin red")

        with patch.object(gen, "DIRECTORIO", guion.parent / "recetas"), \
                patch("assets.recetas.pedir_texto", side_effect=proveedor), \
                patch.object(render, "configurar_plano_seguro", comprobar_toma), \
                patch.object(render, "poblar_escena_props", poblar_y_comprobar), \
                patch.object(render, "parsear_argumentos_cli", return_value=opciones), \
                patch.dict(os.environ, GITHUB_ACTIONS="true", BLENDER_CI_RES_PCT="60",
                           BLENDER_TAA_SAMPLES="12", BLENDER_CI_FPS="24", BLENDER_MOTION_BLUR="0"):
            render.renderizar_guion()
        for e in escenas:
            assert (SALIDA / (e["id"]+".png")).stat().st_size > 10000


if __name__ == "__main__":
    prueba()

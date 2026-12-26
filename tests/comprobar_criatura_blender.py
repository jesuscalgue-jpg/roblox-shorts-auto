"""blender -b --factory-startup --python-exit-code 1 -P tests/comprobar_criatura_blender.py"""
import json
import math
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

import bpy

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
import render_blender as render
from assets import generador_modelos as modelos
from assets import generador_escenarios as lugares
from assets.animaciones import curvas_objeto
from assets.generador_animaciones import FASES, LIMITES, catalogo_animaciones

SALIDA = RAIZ / "output" / "prueba_criatura"
FICHA = dict(nombre_slug="draco_boreal", clase="criatura", tamano_aprox_metros=3.1,
             color_principal="#16C8B2", ubicacion="suelo", descripcion="Dragón turquesa de alas ámbar y corona lunar")
INSTANCIA = dict(tipo="draco_boreal", id="bruma", posicion=[.91, .6, 0], rotacion_z=-5,
                 animacion="abrir_aurora", descripcion_animacion="Anticipa con la cabeza, abre alas y barre la cola")
GESTO = dict(duracion_ciclo=1.5, bucle=False, pistas=[
    dict(parte="cabeza", grados=[-13, 0, -9], desfase=.025),
    dict(parte="ala_izq", grados=[0, 40, -12], desfase=.08),
    dict(parte="ala_der", grados=[0, -40, 12], desfase=.1),
    dict(parte="cola", grados=[4, 0, 46], desfase=.2),
])


def draco():
    piezas = []

    def p(nombre, padre, forma, pos, medida, color, **otros):
        piezas.append(dict(id=nombre, padre=padre, forma=forma, centro=pos, medidas=medida, color=color, **otros))

    turquesa, crema, tinta, oro = "#16C8B2", "#FFF4CD", "#170C35", "#FFA321"
    p("cuerpo", "raiz", "esfera", [0, 0, 1], [1.32, 1.12, 1.6], turquesa)
    p("vientre", "cuerpo", "esfera", [0, -.28, .96], [1.08, .74, 1.34], crema)
    p("cabeza", "cuerpo", "esfera", [0, -.2, 1.96], [1.86, 1.54, 1.49], turquesa, pivote=[0, 0, 1.57])
    p("hocico", "cabeza", "esfera", [0, -.92, 1.78], [1.05, .72, .58], crema)
    p("cola", "cuerpo", "cono", [0, .87, .62], [.65, .6, 1.62], turquesa,
      pivote=[0, .38, .52], giro=[-73, 0, 0])
    p("corona", "cabeza", "aro", [0, -.21, 2.98], [1.25, 1.25, .085], oro, emision=2, metal=.7)
    for lado, s in (("izq", -1), ("der", 1)):
        p("ala_"+lado, "cuerpo", "gema", [s*1.11, .26, 1.48], [1.61, .24, .98], "#FF683D",
          giro=[0, -s*5, 0], pivote=[s*.45, .2, 1.45])
        for i in range(3):
            p(f"rayo_{lado}_{i}", "ala_"+lado, "cono", [s*(1.18-.08*i), .13, 1.64-.24*i],
              [.32, .19, 1.32-.09*i], oro, giro=[0, s*(62+i*18), 0], metal=.15)
        p("ojo_"+lado, "cabeza", "esfera", [s*.41, -.845, 2.11], [.41, .32, .57], tinta)
        p("luz_"+lado, "ojo_"+lado, "esfera", [s*.41-.05, -.994, 2.2], [.14]*3, crema, emision=2)
        p("nariz_"+lado, "hocico", "esfera", [s*.2, -1.226, 1.89], [.115, .09, .12], tinta)
        p("cuerno_"+lado, "cabeza", "cono", [s*.66, -.12, 2.56], [.43, .43, .9],
          oro, giro=[-9, s*27, 0], metal=.55)
        p("pata_"+lado, "cuerpo", "esfera", [s*.41, -.23, .29], [.68, 1.02, .61], "#088684")
        p("brazo_"+lado, "cuerpo", "esfera", [s*.63, -.38, 1], [.43, .52, .81],
          turquesa, giro=[-28, -s*22, 0], pivote=[s*.53, -.13, 1.28])
    return dict(clase="criatura", tamano_aprox_metros=3.1, piezas=piezas, flotar=.24)


def santuario():
    cristales = [
        dict(id="basalto", padre="raiz", forma="gema", centro=[0, 0, 1], medidas=[3, 3, 3], color="#343367"),
        dict(id="prisma", padre="raiz", forma="gema", centro=[0, 0, 3], medidas=[1.6, 1.6, 6],
             color="#7045EF", emision=.45),
        dict(id="punta", padre="raiz", forma="gema", centro=[-.8, -.4, 2.5], medidas=[1.2, 1.3, 4],
             giro=[0, -25, 0], color="#299CD6", emision=.45),
        dict(id="cuarzo", padre="raiz", forma="gema", centro=[.82, -.4, 2], medidas=[1.1, 1, 3],
             giro=[0, 21, 0], color="#E65AE4", emision=.75),
    ]
    return dict(tipo="exterior", momento_dia="noche", estilo="galeria",
                paleta=dict(cielo="#111744", horizonte="#534694", suelo="#456899", acera="#807DCE",
                            fachada="#332D78", secundaria="#6861FA", techo="#392C77", marco="#DFCFFF",
                            acento="#2CFFDC"),
                iluminacion=dict(color="#95BEFF", intensidad=1.5), motivos={"cristales": cristales},
                arquitectura=[dict(pieza="hito", motivo="cristales", lado=lado, centro=x, distancia=10,
                                   ancho=5.6, fondo=4, alto=h)
                              for lado in ("fondo", "izquierda", "derecha")
                              for x, h in ((-6, 11), (0, 7), (6, 9)) if lado == "fondo" or x <= 0])


def invocacion():
    poses = []
    for t, fuerza in zip(FASES, (0, -.16, 1, .34, 0)):
        pose = {parte: [0, 0, 0] for parte in LIMITES}
        pose.update(t=t, cabeza=[-14*fuerza, 4*fuerza, 21*fuerza],
                    torso=[-8*fuerza, 0, 8*fuerza], brazo_izq=[-116*fuerza, 36*fuerza, 0],
                    brazo_der=[-65*fuerza, -22*fuerza, 0])
        poses.append(pose)
    return dict(es_desplazamiento=False, velocidad_aprox=0, duracion_ciclo=1.5, poses=poses,
                bucle=False, desfases=dict(cabeza=.03, brazo_izq=.06, brazo_der=.15))


def prueba():
    SALIDA.mkdir(parents=True, exist_ok=True)
    escena = dict(id="aurora", escenario="santuario_aurora", tipo_plano="plano_entero", duracion=1.5,
                  escenarios_nuevos=[dict(slug="santuario_aurora", tipo="exterior", momento_dia="noche",
                                          descripcion="Templo de cuarzo a cielo abierto")],
                  objetivo_camara="leo", vecinos=False, texto="Bruma abrió las alas y encendió el cielo.",
                  personajes=[dict(nombre="leo", tipo="adulto", pelo="flequillo", color_pelo="castano_oscuro",
                                   materiales=dict(mat_camiseta="#F72E58", mat_pantalon="#263875", mat_piel="#EAB17F"),
                                   posicion=[-.88, -.5, 0], rotacion_z=12, animacion="invocar_bruma",
                                   expresion="sorprendido")],
                  props_nuevos=[FICHA], props_escena=[INSTANCIA],
                  eventos_visuales=[dict(tipo="brillar", objetivo="bruma", momento=.83, color="#51EEFF")])
    guion = SALIDA / "guion_prueba.json"
    guion.write_text(json.dumps([escena]), encoding="utf-8")
    opciones = dict(guion=str(guion), salida_dir=str(SALIDA), frame_unico=19)
    with tempfile.TemporaryDirectory() as carpeta, patch.object(modelos, "DIRECTORIO", Path(carpeta).resolve()), \
            patch.object(lugares, "DIRECTORIO", modelos.DIRECTORIO / "lugares"), \
            patch.object(render, "catalogo_animaciones", lambda *args: catalogo_animaciones(
                *args, directorio=modelos.DIRECTORIO / "humanos")), \
            patch.dict(os.environ, GITHUB_ACTIONS="true", BLENDER_CI_RES_PCT="60", BLENDER_TAA_SAMPLES="12",
                       BLENDER_CI_FPS="24", BLENDER_MOTION_BLUR="0"), \
            patch.object(render, "parsear_argumentos_cli", return_value=opciones), \
            patch("assets.recetas.pedir_texto", side_effect=[json.dumps(santuario()), '{"piezas":[]}', json.dumps(draco()),
                  json.dumps(dict(GESTO, pistas=[dict(GESTO["pistas"][0], parte="ausente")])), json.dumps(GESTO),
                  json.dumps(invocacion())]) as pedir:
        render.renderizar_guion()
        assert pedir.call_count == 6 and "ausente" in pedir.call_args_list[4].args[0]
        assert (modelos.DIRECTORIO / "humanos" / "invocar_bruma.json").exists()
        assert (lugares.DIRECTORIO / "santuario_aurora.json").exists()
        assert (modelos.DIRECTORIO / "draco_boreal.json").exists()
        assert len(list((modelos.DIRECTORIO / "gestos").glob("*.json"))) == 1
        escena_b = bpy.context.scene
        assert any(o.get("parte") == "torso" for o in escena_b.objects)
        raiz = next(o for o in escena_b.objects if o.get("tipo_prop") == "draco_boreal")
        partes = {o["articulacion"]: o for o in raiz.children_recursive}
        assert partes["cabeza"].parent == partes["cuerpo"] and partes["ojo_der"].parent == partes["cabeza"]
        for pista in GESTO["pistas"]:
            obj = partes[pista["parte"]]
            curvas = list(curvas_objeto(obj))
            assert len(curvas) == 3 and not obj.hide_render
            for curva in curvas:
                for k in curva.keyframe_points:
                    assert k.interpolation == "BEZIER" and k.handle_left_type == k.handle_right_type == "AUTO_CLAMPED"
        ala = partes["ala_der"]
        assert abs(ala.rotation_euler.y) > math.radians(30)
        escena_b.frame_set(9)
        assert ala.rotation_euler.y > 0
        escena_b.render.filepath = str(SALIDA / "anticipacion.png")
        bpy.ops.render.render(animation=False, write_still=True)
        for nombre in ("aurora", "anticipacion"):
            assert (SALIDA / (nombre + ".png")).stat().st_size > 10000
        if "--video" in sys.argv:
            escena_b.render.image_settings.media_type = "VIDEO"
            escena_b.render.image_settings.file_format = "FFMPEG"
            escena_b.render.filepath = str(SALIDA / "aurora.mp4")
            assert "FINISHED" in bpy.ops.render.render(animation=True)
        copia = modelos.crear_prop_generado(escena_b.collection, FICHA, instancia=INSTANCIA)
        assert pedir.call_count == 6 and len(copia.children_recursive) == len(partes)
        # Si el proveedor se agota, conservar una pieza mítica sin contaminar la caché.
        pedir.side_effect = ConnectionError("prueba sin proveedor")
        talisman = modelos.crear_prop_generado(escena_b.collection, dict(
            nombre_slug="orbe_estelar", clase="mitico", ubicacion="suelo"))
        assert talisman["clase"] == "mitico" and not (modelos.DIRECTORIO / "orbe_estelar.json").exists()
        assert {c.data_path for c in curvas_objeto(talisman.children[0])} == {"location", "rotation_euler"}
        print("OK: creación desde cero, dos reparaciones, caché, pivotes, gestos, evento, renders y respaldo mítico")


if __name__ == "__main__":
    prueba()

"""Contratos del guion, límites de red y recetas. Sin credenciales ni Blender."""
import json
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch
from urllib.error import HTTPError

import generar_guion as g
from assets import generador_modelos as modelos
from assets import presupuesto_groq as cuota
from assets.eventos_visuales import preparar_eventos
from assets.generador_animaciones import validar_gesto
from assets.generador_escenarios import validar_escenario
from assets.recetas import aplicar_individual


if __package__:
    from .test_escenarios import mercado
else:
    from test_escenarios import mercado


def respuesta():
    escenas = [["El guardián del bosque custodiaba un volcán lleno de estrellas.",
                ("pueblo", "tienda", "bosque_invertido", "laboratorio")[i//6],
                [["leo", "senalar_arriba", "sorprendido"]]] for i in range(24)]
    escenas[0][0] = "En este pueblo el cielo persigue a quien se detiene."
    escenas[2][2][0] = ["leo", "invocar_aurora", "mirada_electrica", "centro", "cetro_mitico"]
    escenas[2].append(dict(props_escena=[dict(tipo="dragon_lunar", id="bruma", animacion="extender_alas")],
                           eventos_visuales=[dict(tipo="aparecer", objetivo="bruma", ignorar=True),
                                             dict(tipo="brillar", objetivo="cetro_mitico"),
                                             dict(tipo="temblar", objetivo="portal_inferno"),
                                             dict(tipo="aparecer", objetivo="")]))
    escenas[4].append(dict(props_escena=["dragon_lunar"]))
    return dict(title="El último guardián de las estrellas", escenas=escenas, reparto={"leo": dict(tipo="nino")})


class Procedural(unittest.TestCase):
    def test_fuentes_y_referencias(self):
        youtube = [f"Vídeo {i} (500 vistas)" for i in range(10)]
        web = ["En este mundo hay portales — Una idea"]
        with patch.object(g, "buscar_con_ytdlp", return_value=youtube), \
                patch.object(g, "buscar_con_duckduckgo", return_value=web):
            referencias = g.investigar_historias_virales()
        self.assertEqual(len(referencias), 6)
        self.assertEqual(referencias[:3], youtube[:2] + web)
        self.assertIn(referencias[3], g.FALLBACK_TENDENCIAS_VIRALES)

    def test_criatura_en_reparto_y_prop_sin_ficha(self):
        datos = respuesta()
        datos["escenas"][1][2].append(dict(nombre="brote", tipo="monstruo", animacion="abrir_petalo"))
        datos["escenas"][1].append(dict(eventos_visuales=[
            dict(tipo="temblar", objetivo="brote"),
            dict(tipo="interactuar_prop", prop="varita_estelar", objetivo="leo")]))
        plano = g._procesar_respuesta_guion(json.dumps(datos), "simulado", 0, "A")["escenas"][1]
        self.assertEqual(len(plano["personajes"]), 1)
        self.assertEqual(plano["personajes"][0]["prop_mano"], "varita_estelar")
        self.assertEqual(plano["props_escena"][0]["animacion"], "abrir_petalo")
        self.assertEqual(plano["props_escena"][0]["id"], "brote")
        self.assertEqual(len(plano["eventos_visuales"]), 2)
        self.assertEqual({f["nombre_slug"] for f in plano["props_nuevos"]}, {"brote", "varita_estelar"})
        self.assertNotIn("animaciones_nuevas", plano)

    def test_solicitudes_y_eventos(self):
        datos = respuesta()
        limpio = g._procesar_respuesta_guion(json.dumps(datos), "simulado", 0, "A")["escenas"]
        self.assertEqual(len({e["escenario"] for e in limpio}), 4)
        self.assertEqual(limpio[12]["escenarios_nuevos"][0]["slug"], "bosque_invertido")
        self.assertEqual(limpio[18]["escenarios_nuevos"][0]["tipo"], "interior")
        plano = limpio[2]
        self.assertEqual(plano["personajes"][0]["tipo"], "nino")
        self.assertEqual(plano["animaciones_nuevas"][0]["slug"], "invocar_aurora")
        self.assertEqual(plano["expresiones_nuevas"][0]["slug"], "mirada_electrica")
        self.assertEqual(plano["props_escena"][0]["animacion"], "extender_alas")
        self.assertEqual({f["clase"] for f in plano["props_nuevos"]}, {"mitico", "criatura"})
        self.assertIn("portal_inferno", {f["nombre_slug"] for f in plano["props_nuevos"]})
        self.assertIn("portal_inferno", {p["tipo"] for p in plano["props_escena"]})
        self.assertNotIn("props_nuevos", limpio[4])
        self.assertEqual(plano["eventos_visuales"], [dict(tipo="aparecer", objetivo="bruma"),
                                                     dict(tipo="brillar", objetivo="cetro_mitico"),
                                                     dict(tipo="temblar", objetivo="portal_inferno")])
        self.assertNotIn("vecinos", plano)
        for escena in datos["escenas"]:
            escena[1] = "pueblo"
        with self.assertRaisesRegex(RuntimeError, "escenarios distintos"):
            g._procesar_respuesta_guion(json.dumps(datos), "simulado", 0, "B")

    def test_objetivo_explicito_y_soltar(self):
        escena = dict(texto="El dragón lunar se agrandó.", personajes=[dict(nombre="leo")],
                      props_escena=[dict(tipo="dragon_lunar")])
        evento, = preparar_eventos(escena, "pueblo")
        self.assertEqual(evento, dict(tipo="agrandar", objetivo="dragon_lunar", palabra="agrandó", momento="mitad"))
        escena.update(texto="El dragón lunar no se agrandó.", eventos_visuales=[
            dict(tipo="interactuar_prop", objetivo="leo", prop="libro", accion="soltar")])
        self.assertEqual(preparar_eventos(escena, "pueblo"), [])

    def test_partes_y_gestos_seguros(self):
        for clase in ("criatura", "mitico", "prop"):
            ficha = modelos.normalizar_ficha(dict(nombre_slug="dragon_alado", clase=clase))
            receta = modelos.modelo_local(ficha)
            modelos.validar_modelo(receta)
            for cambio in (dict(padre="ausente"), dict(id="raiz"), dict(centro=[0, float("nan"), 0]),
                           dict(codigo="pass"), dict(emision=11), dict(forma="script"), dict(metal=True)):
                mala = dict(receta, piezas=[dict(receta["piezas"][0], **cambio), *receta["piezas"][1:]])
                with self.assertRaises(ValueError):
                    modelos.validar_modelo(mala)
        self.assertIsNone(modelos.normalizar_ficha({"nombre_slug": "con"}))
        pista = dict(parte="ala_der", grados=[0, 40, 0], desfase=.12)
        gesto = dict(bucle=False, duracion_ciclo=2, pistas=[pista])
        validar_gesto(gesto, {"ala_der"})
        for pistas in ([pista, pista], [dict(pista, desfase=1)], [dict(pista, grados=[0]*3)],
                       [dict(pista, parte="cola")], [dict(pista, grados=[0, -180, 0])]):
            with self.assertRaises(ValueError):
                validar_gesto(dict(gesto, pistas=pistas), {"ala_der"})

    def test_cache_invalida_y_reparacion(self):
        ficha = modelos.normalizar_ficha(dict(nombre_slug="portal_lunar"))
        buena = modelos.modelo_local(ficha)
        with tempfile.TemporaryDirectory() as carpeta, patch("assets.recetas.pedir_texto") as pedir:
            ruta = Path(carpeta).resolve() / "portal_lunar.json"
            pedir.side_effect = ['{"x":1,"x":2}', json.dumps(buena)]
            args = (ruta, "modelo", ficha, "prueba", modelos.validar_modelo, set())
            self.assertTrue(aplicar_individual(*args))
            self.assertIn("duplicadas", pedir.call_args.args[0])
            self.assertTrue(aplicar_individual(*args))
            self.assertEqual(pedir.call_count, 2)
            ruta.write_text("mal", encoding="utf-8")
            pedir.side_effect = ConnectionError("sin proveedor")
            self.assertFalse(aplicar_individual(*args))
            self.assertFalse(aplicar_individual(*args))
            self.assertEqual(ruta.read_text(), "mal")
            self.assertEqual(pedir.call_count, 3)

    def test_nombre_slug_en_receta_no_desperdicia_reintentos(self):
        with tempfile.TemporaryDirectory() as carpeta, patch("assets.recetas.pedir_texto") as pedir:
            for idx, slug in enumerate(("ley_gravedad", "reliquia_viva", "puerta_hospital"), start=1):
                _, ficha = modelos.clasificar_entidad_visual(slug)
                receta_con_slug = dict(modelos.modelo_local(ficha), nombre_slug=slug)
                pedir.return_value = json.dumps(receta_con_slug)
                ruta = Path(carpeta).resolve() / f"{slug}.json"
                self.assertTrue(aplicar_individual(ruta, "Modelos", ficha, "prueba", modelos.validar_modelo, set()))
                self.assertEqual(pedir.call_count, idx)
                guardada = json.loads(ruta.read_text(encoding="utf-8"))
                self.assertNotIn("nombre_slug", guardada)
            with self.assertRaises(ValueError):
                modelos.validar_modelo(dict(modelos.modelo_local(ficha), clave_desconocida=123))

    def test_hito_sin_edificios(self):
        receta = mercado()
        ficha = modelos.normalizar_ficha(dict(nombre_slug="portal_mitico"))
        piezas = modelos.modelo_local(ficha)["piezas"]
        receta["motivos"] = {"portal": piezas}
        for p in receta["arquitectura"]:
            p.update(pieza="hito", motivo="portal")
        validar_escenario(receta)
        piezas[-1]["padre"] = "inexistente"
        with self.assertRaisesRegex(ValueError, "padre"):
            validar_escenario(receta)

    def test_groq_con_429_y_presupuesto(self):
        historial = [{"titulo": "Último misterio"*20}]*35
        ok = Mock(ok=True)
        ok.json.return_value = {"choices": [{"message": {"content": json.dumps(respuesta())}}],
                                "usage": {"total_tokens": 3920}}
        error = Mock(ok=False, status_code=429, headers={"retry-after": "3.5"}, text="limite")
        with patch.object(g.requests, "post", side_effect=[error, ok]) as post, \
                patch.object(g.time, "sleep") as pausa, patch.object(g, "VENTANA", cuota.Ventana()), \
                patch.dict(g.os.environ, GROQ_API_KEY="simulada"):
            g.generar_contenido("", ["Inspiración "*30]*8, historial)
        pausa.assert_called_once_with(3.5)
        self.assertEqual(post.call_count, 2)
        for llamada in post.call_args_list:
            payload = llamada.kwargs["json"]
            texto = " ".join(m["content"] for m in payload["messages"])
            self.assertIn("escenarios_nuevos", texto)
            self.assertIn("nombres de objetivo claros y descriptivos", texto)
            self.assertTrue(all(k in texto for k in g.CAMPOS))
            entrada = sum(len(m["content"].encode()) for m in payload["messages"]) + cuota.MARGEN
            self.assertLessEqual(entrada + payload["max_completion_tokens"], 8000)
            self.assertGreaterEqual(payload["max_completion_tokens"], 2800)
        with self.assertRaises(ValueError):
            cuota.limitar_salida([dict(content="🚀"*3000)], 2000)

    def test_ventana_movil(self):
        v = cuota.Ventana()
        with patch.object(cuota.time, "monotonic", side_effect=[0, 10, 23, 71]), \
                patch.object(cuota.time, "sleep") as pausa:
            v.registrar({"usage": {"total_tokens": 2000}}, 6000)
            v.registrar({}, 3000)
            v.esperar(4700)
            pausa.assert_called_once_with(37.1)
            v.esperar(8000)
            self.assertEqual(pausa.call_count, 1)

    def test_receta_rest_429_y_saldo_entre_procesos(self):
        respuesta = MagicMock()
        respuesta.__enter__.return_value.read.return_value = json.dumps({
            "choices": [{"message": {"content": "{}"}}], "usage": {"total_tokens": 2300}})
        error = HTTPError("https://example.invalid", 429, "límite", {"retry-after-ms": "2200"}, io.BytesIO())
        with tempfile.TemporaryDirectory() as carpeta:
            ruta = Path(carpeta).resolve() / "saldo.json"
            with patch.dict(os.environ, GROQ_API_KEY="simulada", GEMINI_API_KEY=""), \
                    patch.object(modelos, "VENTANA", cuota.Ventana(ruta)), \
                    patch.object(modelos, "urlopen", side_effect=[error, respuesta]) as solicitar, \
                    patch.object(cuota.time, "sleep") as pausa:
                self.assertEqual(modelos.pedir_texto("modelo" * 800, formato_json=True), "{}")
                pausa.assert_called_once_with(2.2)
                carga = json.loads(solicitar.call_args.args[0].data)
                self.assertEqual(carga["max_completion_tokens"], 2800)
                self.assertNotIn("simulada", ruta.read_text())
                cuota.Ventana(ruta).esperar(6000)
                self.assertEqual(pausa.call_count, 2)

    def test_auto_materializacion_actor_y_objetivos_ambientales(self):
        datos = respuesta()
        datos["escenas"][5].append(dict(eventos_visuales=[
            dict(tipo="aparecer", objetivo="gigante_fuego", momento="inicio"),
            dict(tipo="flotar", objetivo="dragón_luz", altura=1.4),
            dict(tipo="brillar", objetivo="portal_inferno"),
            dict(tipo="aparecer", objetivo="llave"),
            dict(tipo="interactuar_prop", actor="leo", prop="reliquia_viva", extra_invalida=1),
        ]))
        datos["escenas"][7].append(dict(eventos_visuales=[
            dict(tipo="cambiar_color", objetivo="cielo", color="#FF2200"),
            dict(tipo="temblar", objetivo="escenario"),
            dict(tipo="brillar", objetivo="dormitorio"),
            dict(tipo="aparecer", objetivo="otro_mundo"),
        ]))
        procesado = g._procesar_respuesta_guion(json.dumps(datos), "simulado", 0, "A")
        esc_entidades = procesado["escenas"][5]
        fichas_5 = {f["nombre_slug"]: f for f in esc_entidades.get("props_nuevos", [])}
        self.assertEqual(fichas_5["gigante_fuego"]["clase"], "criatura")
        self.assertEqual(fichas_5["dragon_luz"]["clase"], "criatura")
        self.assertEqual(fichas_5["reliquia_viva"]["clase"], "mitico")
        self.assertEqual(fichas_5["reliquia_viva"]["ubicacion"], "mano")
        self.assertNotIn("llave", fichas_5)

        tipos_props_5 = {p["tipo"] for p in esc_entidades["props_escena"]}
        self.assertTrue({"gigante_fuego", "dragon_luz", "portal_inferno", "llave"}.issubset(tipos_props_5))
        self.assertEqual(esc_entidades["personajes"][0]["prop_mano"], "reliquia_viva")
        self.assertEqual(
            [(e["tipo"], e["objetivo"]) for e in esc_entidades["eventos_visuales"]],
            [
                ("aparecer", "gigante_fuego"),
                ("flotar", "dragon_luz"),
                ("brillar", "portal_inferno"),
                ("aparecer", "llave"),
                ("interactuar_prop", "leo"),
            ],
        )

        # Comprobar que cada ficha auto-registrada dispara y valida el generador procedural
        catalogo_total = modelos.catalogo_modelos(procesado["escenas"])
        for slug in ("gigante_fuego", "dragon_luz", "portal_inferno", "reliquia_viva"):
            self.assertIn(slug, catalogo_total)
            receta_proc = modelos.modelo_local(catalogo_total[slug])
            modelos.validar_modelo(receta_proc)

        # Comprobar redirección de objetivos ambientales sin descartar eventos
        esc_amb = procesado["escenas"][7]
        self.assertEqual(
            [(e["tipo"], e["objetivo"]) for e in esc_amb["eventos_visuales"]],
            [
                ("cambiar_color", "entorno"),
                ("temblar", "entorno"),
                ("brillar", "entorno"),
                ("aparecer", "portal_transicion"),
            ],
        )
        self.assertIn("portal_transicion", {p["tipo"] for p in esc_amb["props_escena"]})
        self.assertIn("portal_transicion", catalogo_total)
        modelos.validar_modelo(modelos.modelo_local(catalogo_total["portal_transicion"]))

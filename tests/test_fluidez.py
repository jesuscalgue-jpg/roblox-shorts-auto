"""Validación y sincronización sin Blender, red ni cambios en la caché del proyecto."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from assets.eventos_visuales import fotograma, guardar_marcas, preparar_eventos
from assets import generador_modelos
from assets.generador_animaciones import FASES, LIMITES, catalogo_animaciones, compilar_ciclo


class Fluidez(unittest.TestCase):
    def setUp(self):
        self.escena = dict(personajes=[dict(nombre="Leo", id="lector")])

    def test_curva_periodica_sin_parada_entre_poses(self):
        poses = [dict(t=t, **{k: [x, 0, 0] for k in LIMITES})
                 for t, x in zip(FASES, (0, 10, 20, -10, 0))]
        receta = dict(duracion_ciclo=2, es_desplazamiento=False, velocidad_aprox=0, poses=poses)
        ciclo = compilar_ciclo(receta)

        def valor(f):
            return ciclo([f]*6)[0][0][0]

        self.assertAlmostEqual(valor(.25), 10)
        self.assertGreater(valor(.251)-valor(.249), .07)
        self.assertAlmostEqual(valor(-.1), valor(.9))
        self.assertTrue(all(-10 <= valor(i/1000) <= 20 for i in range(1001)))
        with self.assertRaises(ValueError):
            compilar_ciclo(dict(receta, python="pass"))
        poses[1]["torso"][0] = 90
        with self.assertRaises(ValueError):
            compilar_ciclo(receta)

    def test_receta_invalida_no_se_publica(self):
        ficha = dict(slug="mala", descripcion="Prueba", es_desplazamiento=False, velocidad_aprox=0)
        with tempfile.TemporaryDirectory() as carpeta, patch("assets.recetas.pedir_texto", return_value='{"codigo":"pass"}') as pedir:
            cat = catalogo_animaciones([dict(animaciones_nuevas=[ficha])], directorio=Path(carpeta).resolve())
            for _ in range(2):
                self.assertFalse(cat.aplicar("mala", lambda r: self.fail("Receta insegura")))
            self.assertEqual(pedir.call_count, 3)
            self.assertFalse(list(Path(carpeta).iterdir()))

    def test_prop_cargado_solo_como_datos(self):
        piezas = [("caja", (0, 0, 0), (1, 1, 1), "#225577", (0, 0, 0))]
        texto = generador_modelos._plantilla("diario", .2, piezas)
        with patch.object(generador_modelos, "construir_modelo") as construir:
            crear, cache = generador_modelos._compilar(texto, "diario")
            self.assertEqual(cache, texto)
            crear("coleccion")
            construir.assert_called_once_with("coleccion", "diario", .2, piezas)
        with self.assertRaises(ValueError):
            generador_modelos._compilar(texto+"print(42)\n", "diario")

    def test_tiempos_y_subtitulos(self):
        for momento, esperado in (("inicio", 1), ("mitad", 49), ("final", 97), (.25, 25)):
            self.assertEqual(fotograma(dict(momento=momento), {}, 1, 97, 24), esperado)
        self.escena["subtitulos"] = [dict(inicio=2, fin=3, texto="y desapareces.")]
        self.assertEqual(fotograma(dict(momento="final", palabra="desapareces"), self.escena, 1, 97, 24), 61)
        self.assertEqual(fotograma(dict(momento="final", palabra="ausente"), self.escena, 1, 97, 24), 97)
        evento = dict(tipo="desaparecer", objetivo="leo", palabra="Desapareces")
        self.escena["eventos_visuales"] = [evento]
        guardar_marcas(self.escena, [dict(texto="desapareces.", inicio=2.125)], 1, .5)
        self.assertEqual(fotograma(evento, self.escena, 1, 97, 24), 64)

    def test_lectura_omitida_y_negacion(self):
        self.escena["texto"] = "En este pueblo si lees un libro desapareces"
        eventos = preparar_eventos(self.escena, "pueblo")
        self.assertEqual(self.escena["personajes"][0]["prop_mano"], "libro")
        self.assertEqual([e["tipo"] for e in eventos], ["interactuar_prop", "desaparecer"])
        self.assertEqual(preparar_eventos(self.escena, "pueblo"), eventos)
        self.assertEqual(preparar_eventos(dict(texto="No lees un libro y no desapareces.",
                                              personajes=[dict(nombre="Leo")]), "pueblo"), [])

    def test_rechazar_entradas_aisladas(self):
        validos = [dict(tipo="temblar", objetivo="leo"), dict(tipo="brillar", objetivo="lector")]
        for malo in [None, [], {"tipo": []}, dict(tipo="brillar", codigo="pass"),
                     dict(tipo="aparecer", objetivo="ausente"), dict(tipo="caer", altura=float("nan")),
                     dict(tipo="agrandar", factor=True), dict(tipo="teletransportar", destino=[0, "x"]),
                     dict(tipo="teletransportar", destino="inventado"), dict(tipo="cambiar_color", color="azul"),
                     dict(tipo="interactuar_prop", prop="../archivo"), dict(tipo="brillar", momento=2)]:
            if isinstance(malo, dict):
                malo.setdefault("objetivo", "leo")
            with self.subTest(malo=malo):
                self.escena["eventos_visuales"] = [validos[0], malo, validos[1]]
                with self.assertRaisesRegex(RuntimeError, "eventos_visuales"):
                    preparar_eventos(self.escena, "pueblo", estricto=True)
                self.assertEqual(preparar_eventos(self.escena, "pueblo"), validos)

    def test_objeto_por_id_sin_duplicar(self):
        self.escena.update(props_escena=[dict(tipo="libro", id="diario")],
                           texto="Leo lee un libro.",
                           eventos_visuales=[dict(tipo="interactuar_prop", prop="diario", objetivo="lector"),
                                             dict(tipo="teletransportar", destino="centro", objetivo="diario")])
        eventos = preparar_eventos(self.escena, "pueblo", estricto=True)
        self.assertEqual(len(eventos), 2)
        self.assertEqual(len(eventos[1]["destino"]), 3)
        self.assertNotIn("prop_mano", self.escena["personajes"][0])

    def test_regla_con_otro_efecto(self):
        self.escena["texto"] = "En este pueblo cada vez que saltas, te encoges."
        eventos = preparar_eventos(self.escena, "pueblo")
        self.assertEqual(eventos, [dict(tipo="encoger", objetivo="leo", momento="final", palabra="encoges")])

    def test_guion_y_dos_reparaciones_sin_red(self):
        import generar_guion as g

        escenas = [dict(escenario="pueblo", texto="Los vecinos miraron al vendedor y se echaron a reír.",
                        personajes=[dict(nombre="Leo", id="lector", waypoint="derecha")]) for _ in range(24)]
        escenas[0].update(texto="En este pueblo si lees un libro desapareces.", eventos_visuales=[
            dict(tipo="desaparecer", momento="mitad", objetivo="lector"),
            dict(tipo="inventado", objetivo="leo")])
        salida = json.dumps(dict(escenas=escenas, title="¿Por qué nadie abre los libros del pueblo?"))
        with patch.object(g.requests, "post") as post, patch.object(g.time, "sleep"), \
                patch.object(g, "VENTANA"):
            post.return_value.json.return_value = {"choices": [{"message": {"content": salida}}]}
            guion = g.generar_contenido_con_groq("simulada", "Prueba", "Prueba")
            self.assertEqual(post.call_count, 3)
            self.assertIn("eventos_visuales", post.call_args.kwargs["json"]["messages"][1]["content"])
        escena = guion["escenas"][0]
        self.assertEqual(escena["personajes"][0]["id"], "lector")
        self.assertEqual(escena["personajes"][0]["prop_mano"], "libro")
        self.assertEqual([e["tipo"] for e in escena["eventos_visuales"]], ["desaparecer", "interactuar_prop"])
        self.assertEqual(escena["eventos_visuales"][0]["momento"], "mitad")
